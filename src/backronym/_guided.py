"""Guide an open-weight model through words that can spell an acronym.

A beam holds alternative beginnings of a title. The writer sees the project.
This module sees the spelling and scores each next token with the *unmasked*
language model distribution. Otherwise even a very unlikely word can look
certain when it is the only one left that fits.
"""

from dataclasses import dataclass, field
from functools import lru_cache
from heapq import nlargest
from math import isfinite
import re

from .align import _CONNECTORS
from .types import Request


# Search settings, independent of the user-visible spelling and ranking scores.
_WIDTH = 6
_COUNT = 3
_LENGTH_EXPONENT = 0.72


@dataclass(frozen=True, order=True)
class State:
    """One way to spell a prefix with the words generated so far."""

    progress: int
    internal: int = 0
    extra: int = 0

    @property
    def bonus(self) -> float:
        return 2.6 * self.progress - 0.65 * self.internal - self.extra


def _matches(word: str, target: str, start: int, budget: int):
    """Emit how many letters one word supplies and their minimum internal cost.

    Selecting the earliest occurrence never leaves fewer options in the suffix.
    The decoder explores early letters only. A separate, unrestricted aligner
    checks the finished phrase.
    """
    letters = word[:5].upper()
    at = used = 0
    for i in range(start, min(start + budget + 1, len(target))):
        found = letters.find(target[i], at)
        if found < 0 or (i == 0 and found != 0):
            return
        used += int(found > 0)
        if used > budget:
            return
        yield i - start + 1, used
        at = found + 1


def advance(states: tuple[State, ...], word: str, target: str, cap: int, skips: int) -> tuple[State, ...]:
    """Keep alternate alignments, including a word that contributes no letter."""
    options = set()
    connector = word in _CONNECTORS
    for state in states:
        if state.progress and (state.extra < skips or connector):
            options.add(State(state.progress, state.internal, state.extra + int(not connector)))
        for taken, cost in _matches(word, target, state.progress, cap - state.internal):
            options.add(State(state.progress + taken, state.internal + cost, state.extra))

    # At equal progress, a cheaper path that spent no more skips or internal
    # letters preserves every possible continuation of the more expensive path.
    return tuple(sorted(p for p in options if not any(
        q != p and q.progress == p.progress and q.internal <= p.internal and q.extra <= p.extra
        for q in options
    )))


@dataclass(slots=True, eq=False)
class _Node:
    """A token prefix, possibly both a complete word and the start of another."""

    children: dict[int, "_Node"] = field(default_factory=dict)
    bonus: float = float("-inf")
    states: tuple[State, ...] = ()
    word: str = ""


class Lexicon:
    """Construct token paths only for spelling states reached within this request."""

    def __init__(self, model, req: Request, words: list[str]):
        self.target = req.target
        if not re.fullmatch("[A-Z]{2,16}", self.target):
            raise ValueError("Expected an uppercase English acronym.")
        cap = req.max_internal if req.max_internal is not None else 2
        self.cap = min(2, len(self.target) - 1, cap)
        self.skips = min(3, max(1, len(self.target) // 2))
        self.vocabulary = []
        for word in words:
            if not re.fullmatch("[A-Za-z]{1,24}", word):
                raise ValueError("Expected plain vocabulary words.")
            # A word can have different tokenizations with and without a leading space.
            first = ()
            if word[0].upper() == self.target[0] and word not in _CONNECTORS:
                first = model.tokenize(word.encode("ascii"), add_bos=False, special=False)
            middle = model.tokenize((" " + word).encode("ascii"), add_bos=False, special=False)
            self.vocabulary.append((word, first, middle))

    def start(self, states: tuple[State, ...], after_connector: bool) -> _Node:
        root = _Node()
        for word, first, middle in self.vocabulary:
            if after_connector and word in _CONNECTORS:
                continue
            path = first if not states[0].progress else middle
            if not path:
                continue
            endings = advance(states, word, self.target, self.cap, self.skips)
            if not endings:
                continue
            bonus = max(s.bonus for s in endings)
            node = root
            for token in path:
                if token not in node.children:
                    node.children[token] = _Node()
                node = node.children[token]
                node.bonus = max(node.bonus, bonus)
            if node.word and node.word != word:
                raise ValueError("The tokenizer cannot distinguish the supplied words.")
            node.word, node.states = word, endings
        return root


@dataclass(frozen=True, slots=True)
class _Path:
    words: tuple[str, ...]
    node: _Node
    logp: float


def _log_probabilities(logits):
    """Normalize before consulting spelling or applying any search bonus."""
    import numpy as np

    if not np.isfinite(logits).all():
        raise ValueError("The writer returned invalid token scores.")
    try:
        with np.errstate(over="raise", invalid="raise", under="ignore"):
            shifted = logits - logits.max()
            normalizer = float(np.log(np.exp(shifted).sum()))
    except FloatingPointError as exc:
        raise ValueError("The writer returned invalid token scores.") from exc
    return lambda token: float(shifted[token]) - normalizer


def _repeat(word: str, prior: set[str]) -> bool:
    return word.casefold() in prior and word not in _CONNECTORS


def _branches(parent, words, index, logp, probability):
    seen = {w.casefold() for w in words}
    for token, child in parent.children.items():
        # A repeated word may still be a prefix of a different longer word.
        if child.word and not child.children and _repeat(child.word, seen):
            continue
        value = logp + probability(token)
        yield value + child.bonus, index, token, _Path(words, child, value)


def search(runner, prompt_ids, lexicon, end, width, limit, count=_COUNT):
    """Follow one batch of continuations and return at most three actual completions."""
    # Keep only this call's token paths. Never reuse prompts or vocabulary across projects.
    start = lru_cache(maxsize=16)(lexicon.start)
    scores = runner.begin(prompt_ids)
    beams = [_Path((), start((State(0),), False), 0.0)]
    complete: dict[str, tuple[float, str]] = {}
    for depth in range(limit + 1):
        proposals = []
        for index, (path, logits) in enumerate(zip(beams, scores, strict=True)):
            probability = _log_probabilities(logits)
            node, words = path.node, path.words
            if depth < limit:
                proposals.extend(_branches(node, words, index, path.logp, probability))
            if not node.word or _repeat(node.word, {w.casefold() for w in words}):
                continue
            words += (node.word,)
            connector = node.word in _CONNECTORS
            if not connector and any(s.progress == len(lexicon.target) for s in node.states):
                name = " ".join(words)
                # Completed names compete on length-normalized probability including
                # the stop token. The progress bonus never enters the final ranking.
                value = (path.logp + probability(end)) / (depth + 1) ** _LENGTH_EXPONENT
                key = name.casefold()
                if len(name) <= 256 and isfinite(value) and (key not in complete or complete[key][0] < value):
                    complete[key] = value, name
            if depth < limit:
                root = start(node.states, connector)
                proposals.extend(_branches(root, words, index, path.logp, probability))
        if not proposals:
            break
        best = nlargest(width, proposals, key=lambda item: item[0])
        beams = [item[-1] for item in best]
        if len(complete) >= count:
            cutoff = nlargest(count, complete.values())[-1][0]
            # Log probabilities never increase. Even the most favorable possible
            # length normalization cannot bring the remaining candidates back.
            if max(b.logp for b in beams) / (limit + 1) ** _LENGTH_EXPONENT <= cutoff:
                break
        scores = runner.step([(i, token) for _, i, token, _ in best])
    return [name for _, name in nlargest(count, complete.values(), key=lambda item: item[0])]


def generate(model, req: Request, words: list[str], prompt: str) -> list[str]:
    """Use the target in the search, leaving the model free to focus on the science."""
    from ._branches import Parallel

    ids = model.tokenize(prompt.encode(), add_bos=False, special=True)
    end = model.tokenize(b"<|im_end|>", add_bos=False, special=True)
    if len(end) != 1:
        raise ValueError("Use a compatible Qwen3 model.")
    limit = len(req.target) * 4 + 8
    if len(ids) + _WIDTH * limit > model.n_ctx():
        raise ValueError("Shorten the brief for local generation.")
    lexicon = Lexicon(model, req, words)
    with Parallel(model, _WIDTH) as runner:
        return search(runner, ids, lexicon, end[0], _WIDTH, limit)
