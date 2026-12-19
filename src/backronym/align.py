"""Spelling and phrase-constraint checks for candidate names."""

import re

from .types import Alignment


_TARGET = re.compile(r"[A-Za-z]{2,16}")
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
_CONNECTORS = frozenset(
    "a an and as at by for from in into of on or the to via with".split()
)
_INTERNAL_COST = 4
_GAP_COST = 5
_LEGACY_SKIP_COST = 30
_CREATION_SKIP_COST = 5

# A partial path ordered by cost, then by earliest original offsets.
_Path = tuple[int, tuple[int, ...]]


def _cheaper(best: _Path | None, candidate: _Path) -> _Path:
    if best is None or candidate < best:
        return candidate
    return best


def align(
    target: str, phrase: str, max_internal: int | None = None, *,
    fewest_internal: bool = False, allow_skips: bool = False,
) -> Alignment | None:
    """Find the lowest-cost ordered spelling of a 2–16 letter ASCII target.

    The spelling must begin at the first word's initial. Words consist of
    alphanumeric characters and joining apostrophes, so hyphens and spaces
    both create new initials. Each selected non-initial costs 4. Entering a
    word at a non-initial or jumping within a word costs 5 plus the number
    of intervening characters. A skipped content word costs 5 for new names
    (30 in legacy mode), and
    unselected connectors (such as "and", "of", and "for") are free. Suffixes
    of selected words are free.

    At zero internal letters, the legacy policy requires every content initial.
    With allow_skips=True, skipped words always cost points instead.
    None removes the internal-letter limit. Ties favor fewer internal
    letters and then earlier offsets. For relaxation hints, fewest_internal
    prioritizes the number of internal letters over cost. Return None for invalid targets,
    negative budgets, or phrases with no permitted spelling.
    """
    if not _TARGET.fullmatch(target) or (max_internal is not None and max_internal < 0):
        return None

    letters = tuple(character.upper() for character in phrase)
    target = target.upper()
    words = list(_WORD.finditer(phrase))
    if not words or letters[words[0].start()] != target[0]:
        return None

    budget = len(target) - 1 if max_internal is None else max_internal
    require_all = budget == 0 and not allow_skips
    penalty = _CREATION_SKIP_COST if allow_skips else _LEGACY_SKIP_COST
    skip_prefix = [0]
    for word in words:
        skip_cost = 0 if word.group().casefold() in _CONNECTORS else penalty
        skip_prefix.append(skip_prefix[-1] + skip_cost)

    first = words[0].start()
    paths: dict[int, dict[int, _Path]] = {0: {first: (0, (first,))}}
    for wanted in target[1:]:
        next_paths: dict[int, dict[int, _Path]] = {}
        for used, endings in paths.items():
            earlier_words: _Path | None = None
            for index, word in enumerate(words):
                start, end = word.span()
                skipped_before, skipped_through = skip_prefix[index : index + 2]
                after_word = earlier_words
                if require_all and skipped_before != skipped_through:
                    after_word = None

                # Store minima with the predecessor's offset or prefix cost
                # subtracted. Adding the destination's component below gives
                # the exact jump cost without scanning predecessors again.
                nonadjacent: _Path | None = None
                for position in range(start, end):
                    ending = endings.get(position)
                    if ending is not None:
                        cost, offsets = ending
                        after_word = _cheaper(after_word, (cost - skipped_through, offsets))

                    if position >= start + 2 and position - 2 in endings:
                        cost, offsets = endings[position - 2]
                        nonadjacent = _cheaper(nonadjacent, (cost - (position - 2), offsets))

                    internal = position != start
                    if letters[position] != wanted or used + internal > budget:
                        continue

                    best = endings.get(position - 1) if internal else None
                    if nonadjacent is not None:
                        cost, offsets = nonadjacent
                        best = _cheaper(best, (cost + _GAP_COST + position - 1, offsets))
                    if earlier_words is not None:
                        cost, offsets = earlier_words
                        entry_cost = _GAP_COST + position - start if internal else 0
                        best = _cheaper(best, (cost + skipped_before + entry_cost, offsets))
                    if best is not None:
                        cost, offsets = best
                        group = next_paths.setdefault(used + internal, {})
                        group[position] = (
                            cost + _INTERNAL_COST * internal,
                            offsets + (position,),
                        )

                earlier_words = after_word

        if not next_paths:
            return None
        paths = next_paths

    if fewest_internal:
        # Each group contains complete spellings with the same internal count.
        # Only strict mode can disqualify one for skipping a trailing word.
        minimum = min(paths)
        paths = {minimum: paths[minimum]}
    best_result: tuple[int, int, tuple[int, ...]] | None = None
    for index, word in enumerate(words):
        trailing_cost = skip_prefix[-1] - skip_prefix[index + 1]
        if require_all and trailing_cost:
            continue
        for used, endings in paths.items():
            for position in range(*word.span()):
                if position in endings:
                    cost, offsets = endings[position]
                    result = (cost + trailing_cost, used, offsets)
                    if best_result is None or result < best_result:
                        best_result = result

    if best_result is None:
        return None
    cost, internal, offsets = best_result
    return Alignment(positions=offsets, internal=internal, cost=cost)


def matches_constraints(
    phrase: str, locks: tuple[str, ...], banned: tuple[str, ...]
) -> bool:
    """Check literal whole-word constraints, folding case and whitespace.

    Consecutive words in a constraint must be separated by whitespace in
    the candidate. Punctuation specified by the constraint matches exactly.
    """
    normalized = " ".join(phrase.casefold().split())

    def contains(term: str) -> bool:
        term = " ".join(term.casefold().split())
        if not term:
            return False
        return re.search(
            rf"(?<![^\W_])(?<![^\W_]['’]){re.escape(term)}(?![^\W_]|['’][^\W_])",
            normalized,
        ) is not None

    return all(contains(lock) for lock in locks) and not any(contains(term) for term in banned)
