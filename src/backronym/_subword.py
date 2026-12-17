"""Draft names from Qwen3 token pieces while tracking acronym spellings.

The model can extend a word one token at a time. Revisit the last word after
each extension so even a late letter can advance the spelling. The shared
creation pipeline independently checks every returned draft.
"""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from stat import S_ISREG

from . import _guided
from .align import _CONNECTORS, _WORD
from .types import Request


# Qwen3-1.7B tokenizer.json. The search uses the exact token IDs in this file.
PIN = "aeb13307a71acd8fe81861d94ad54ab689df773318809eed3cbe794b4492dae4"
_MAX_TOKENIZER_BYTES = 11_422_654
_END = 151645
PIECE = re.compile(r"[A-Za-z0-9 :,+'?;-]+")
_BAD_PREFIX = re.compile(r"  |[,:;?]\S|[-'][-']|[?].")
WIDTH = 6
COUNT = 3


def _numpy():
    try:
        import numpy as np
    except (ImportError, OSError, RuntimeError):
        raise RuntimeError("Install the local-v2 extra with NumPy for local generation.") from None
    return np


def top(logits, ids, n: int):
    """Select up to n IDs, resolving ties at the cutoff by smaller token ID."""
    if len(ids) <= n:
        return ids
    np = _numpy()
    values = logits[ids]
    threshold = np.partition(values, len(values) - n)[-n]
    # Include every tie before sorting. A partial sort alone can drop a lower ID.
    eligible = np.flatnonzero(values >= threshold)
    order = np.lexsort((ids[eligible], -values[eligible]))
    return ids[eligible[order[:n]]]


class Pieces:
    """Index printable title tokens by their first letter and leading space."""

    def __init__(self, token_dict: dict[int, str]):
        np = _numpy()
        self.text = token_dict
        start = defaultdict(list)
        middle = defaultdict(list)
        for token, text in token_dict.items():
            if text[0].isalpha():
                start[text[0].upper()].append(token)
            if text.startswith(" ") and len(text) > 1 and text[1].isalpha():
                middle[text[1].upper()].append(token)

        def vector(ids):
            return np.asarray(sorted(ids), dtype=np.int32)

        self.start = {letter: vector(ids) for letter, ids in start.items()}
        self.middle = {letter: vector(ids) for letter, ids in middle.items()}
        self.open = vector(token_dict)

    @classmethod
    def load(cls, path: Path) -> "Pieces":
        """Check the exact bytes to be parsed, with a bounded read even if the file grows."""
        try:
            info = path.stat()
            if not S_ISREG(info.st_mode) or info.st_size > _MAX_TOKENIZER_BYTES:
                raise ValueError
            with path.open("rb") as stream:
                data = stream.read(_MAX_TOKENIZER_BYTES + 1)
            if len(data) > _MAX_TOKENIZER_BYTES or sha256(data).hexdigest() != PIN:
                raise ValueError
        except (OSError, ValueError):
            raise ValueError("Supply the original Qwen3-1.7B tokenizer.json file.") from None

        vocab = json.loads(data)["model"]["vocab"]
        pieces = {}
        for piece, token in vocab.items():
            text = piece.replace("Ġ", " ")
            if PIECE.fullmatch(text):
                pieces[token] = text
        return cls(pieces)

    def candidates(self, logits, target: str, n: int, text: str) -> list[int]:
        """Allow natural continuations plus a few choices for the next initial."""
        if not text:
            return [int(i) for i in top(logits, self.start.get(target[0], ()), 24)]
        result = set(top(logits, self.open, 24))
        if n < len(target):
            index = self.middle if text[-1].isalnum() else self.start
            result.update(top(logits, index.get(target[n], ()), 8))
        return sorted(map(int, result))


def prefix_ok(text: str, first: str) -> bool:
    """Apply the title alphabet and spacing rules before pruning the beam."""
    return (
        0 < len(text) <= 256 and text[0].upper() == first
        and PIECE.fullmatch(text) is not None and not _BAD_PREFIX.search(text)
    )


def end_ok(text: str) -> bool:
    if not text or not (text[-1].isalnum() or text[-1] in "+?"):
        return False
    words = _WORD.findall(text)
    return bool(words) and words[-1].casefold() not in _CONNECTORS


# Each state records letters matched, internal letters used and skipped content words.
_State = tuple[int, int, int]


def at_word(states: tuple[_State, ...], word: str, target: str, cap: int) -> tuple[_State, ...]:
    """Keep the fewest skips for each reachable prefix length and internal cost."""
    options: dict[tuple[int, int], int] = {}
    upper = word.upper()
    skip_cost = int(word.casefold() not in _CONNECTORS)

    def accept(progress, internal, skipped):
        key = progress, internal
        if key not in options or skipped < options[key]:
            options[key] = skipped

    for progress, internal, skipped in states:
        if progress:
            accept(progress, internal, skipped + skip_cost)
        # The earliest possible match leaves the longest suffix for later letters.
        pos = 0
        while progress < len(target):
            found = upper.find(target[progress], pos)
            if found < 0 or (progress == 0 and found != 0):
                break
            internal += int(found != 0)
            if internal > cap:
                break
            progress += 1
            pos = found + 1
            accept(progress, internal, skipped)
    return tuple((n, used, skipped) for (n, used), skipped in options.items())


def _bonus(state: _State) -> float:
    progress, internal, skipped = state
    return 2.6 * progress - 0.65 * internal - 0.60 * skipped


class Progress:
    """Share spelling work across token paths within a single request."""

    def __init__(self, req: Request):
        target = req.target
        if not re.fullmatch("[A-Z]{2,16}", target):
            raise ValueError("Expected an uppercase English acronym.")
        self.target = target
        budget = req.max_internal if req.max_internal is not None else 2
        cap = min(2, len(target) - 1, budget)

        @lru_cache(maxsize=4096)
        def words(parts: tuple[str, ...]) -> tuple[_State, ...]:
            if not parts:
                return ((0, 0, 0),)
            return at_word(words(parts[:-1]), parts[-1], target, cap)

        self.words = words

    def evaluate(self, text: str) -> tuple[int, float, bool] | None:
        if not prefix_ok(text, self.target[0]):
            return None
        parts = tuple(_WORD.findall(text))
        states = self.words(parts)
        if not states:
            return None
        best = max(states, key=_bonus)
        content = [w.lower() for w in parts if w.lower() not in _CONNECTORS]
        repeated = len(content) - len(set(content))
        # A lower-scoring alignment may already spell the entire target.
        complete = any(n == len(self.target) for n, _, _ in states)
        return best[0], _bonus(best) - 3 * repeated, complete


def limit(target: str) -> int:
    return 4 * len(target) + 8


@dataclass(frozen=True, slots=True)
class PathState:
    text: str
    ids: tuple[int, ...]
    probability: float  # Cumulative log probability before the stop token.
    pos: int
    finished: bool


def select(branches, width: int):
    """Keep distinct partial strings even when a word has several tokenizations."""
    chosen = []
    seen = set()
    for _, parent, token, path in sorted(branches, key=lambda b: (-b[0], b[1], b[2])):
        key = path.text.casefold()
        if key in seen:
            continue
        chosen.append((parent, token, path))
        seen.add(key)
        if len(chosen) == width:
            break
    return chosen


def explore(req: Request, runner, prompt, index: Pieces, stop: int,
            width: int = WIDTH, count: int = COUNT) -> list[PathState]:
    """Use spelling bonuses for pruning and model likelihood for completed drafts."""
    guide = Progress(req)
    frontier = [PathState("", (), 0.0, 0, False)]
    scores = runner.begin(prompt)
    finished: dict[str, tuple[float, PathState]] = {}
    cap = limit(req.target)
    for depth in range(cap + 1):
        branches = []
        for parent, (path, logits) in enumerate(zip(frontier, scores, strict=True)):
            logp = _guided._log_probabilities(logits)
            if path.finished and end_ok(path.text):
                # Closing now competes with continuing the same phrase.
                score = (path.probability + logp(stop)) / (depth + 1) ** _guided._LENGTH_EXPONENT
                key = path.text.casefold()
                if key not in finished or finished[key][0] < score:
                    finished[key] = score, path
            if depth == cap:
                continue
            for token in index.candidates(logits, req.target, path.pos, path.text):
                text = path.text + index.text[token]
                result = guide.evaluate(text)
                if result is None:
                    continue
                pos, bonus, complete = result
                value = path.probability + logp(token)
                child = PathState(text, path.ids + (token,), value, pos, complete)
                branches.append((value + bonus, parent, token, child))

        chosen = select(branches, width)
        if not chosen:
            break
        frontier = [path for _, _, path in chosen]
        if len(finished) >= count:
            cutoff = sorted((s for s, _ in finished.values()), reverse=True)[count - 1]
            # Even with no further loss, normalization can help only up to the cap.
            best = max(path.probability for path in frontier)
            if best / (cap + 1) ** _guided._LENGTH_EXPONENT <= cutoff:
                break
        scores = runner.step([(parent, token) for parent, token, _ in chosen])

    ranked = sorted(finished.values(), key=lambda item: (-item[0], item[1].ids))
    return [path for _, path in ranked[:count]]


def generate(model, req: Request, prompt: str, pieces: Pieces) -> list[str]:
    """Return raw drafts for the shared spelling check using an open Llama model."""
    from ._branches import Parallel

    ids = model.tokenize(prompt.encode(), add_bos=False, special=True)
    stop = model.tokenize(b"<|im_end|>", add_bos=False, special=True)
    vocab = model.n_vocab()
    if list(stop) != [_END] or _END >= vocab or (len(pieces.open) and pieces.open[-1] >= vocab):
        raise ValueError("Use a Qwen3 base with the matching tokenizer.")
    if len(ids) + WIDTH * limit(req.target) > model.n_ctx():
        raise ValueError("Shorten the brief for local generation.")
    with Parallel(model, WIDTH) as runner:
        results = explore(req, runner, ids, pieces, _END)
    for path in results:
        if model.detokenize(list(path.ids)) != path.text.encode():
            raise ValueError("The model and tokenizer disagree on the generated text.")
    return [path.text for path in results]
