"""Count first-batch outcomes from saved drafts, grades and two blind votes."""

from collections import Counter, defaultdict
from itertools import combinations
import json
import re
import sys

from backronym import Request
from backronym.align import _WORD, align
from backronym.review import _unique_keys
from backronym.shortlist import rank, specification, validate_names


OUTCOMES = {(1, 0): "left_only", (1, 1): "both", (0, 1): "right_only", (0, 0): "neither"}


def _votes(votes: dict, detailed: bool) -> dict[str, str | None]:
    if not isinstance(votes, dict):
        raise ValueError("Expected votes keyed by name.")
    decisions = {}
    for name, pair in votes.items():
        if not isinstance(name, str) or name.casefold() in decisions:
            raise ValueError("Supply each name only once in votes.")
        if detailed:
            if not isinstance(pair, str) or not re.fullmatch("[YMNV]{2}", pair):
                raise ValueError("Each name needs two verdict letters from Y, M, N and V.")
            decisions[name.casefold()] = pair
        else:
            if not isinstance(pair, list) or len(pair) != 2 or any(type(v) is not bool for v in pair):
                raise ValueError("Each name needs two boolean votes.")
            # A negative vote gives no reason for rejecting the name.
            decisions[name.casefold()] = "YY" if all(pair) else None
    return decisions


def _echo(target: str, phrase: str) -> bool:
    """Reproduce the development check on the displayed wording, independent of alignment."""
    words = [word.upper() for word in re.findall("[A-Za-z]+", phrase)]
    letters = list(target)
    return target in words or any(
        words[start:start + len(letters)] == letters for start in range(len(words))
    )


def _checked_batch(req: Request, batch: dict) -> tuple[bool, list, int, tuple[str, ...], list]:
    """Validate saved drafts and grades identically before and after independent reading."""
    if not isinstance(batch, dict):
        raise ValueError("Expected a batch for each system.")
    failed = batch.keys() in ({"failed"}, {"failed", "drafts"}) and batch["failed"] is True
    if failed:
        drafts = batch.get("drafts", [])
    elif batch.keys() == {"drafts", "grades"}:
        drafts, grades = batch["drafts"], batch["grades"]
    else:
        raise ValueError("Supply drafts and grades or mark the attempt as failed.")

    passed, names = validate_names(req, drafts)
    ranked = [] if failed else rank(req, names, grades)
    return failed, drafts, passed, names, ranked


def _batch(req: Request, batch: dict, useful: set[str],
           flagged: set[str] | None) -> tuple[set[str], dict]:
    failed, drafts, passed, names, ranked = _checked_batch(req, batch)
    valid = {name.casefold() for name in names}
    displayed = [item["phrase"] for item in ranked[:req.limit]]
    shown = [phrase.casefold() for phrase in displayed]
    useful_valid = len(valid & useful)
    accepted = [phrase for phrase in displayed if phrase.casefold() in useful]
    # Zero internal letters in strict mode requires all content initials.
    # Count the original spelling. Case folding can expand a Unicode character.
    fits = [(align(req.target, phrase, 0) is not None, len(_WORD.findall(phrase)) <= 8)
            for phrase in accepted]
    counts = dict(
        failed=int(failed), empty=int(not failed and not drafts),
        returned=len(drafts), passed=passed, distinct=len(valid), ranked=len(ranked), shown=len(shown),
        useful_valid=useful_valid, useful_shown=len(accepted),
        has_valid=int(bool(valid)), has_shown=int(bool(shown)),
        has_useful_valid=int(useful_valid > 0), covered=int(bool(accepted)),
        first_kept=int(bool(shown) and shown[0] in useful),
        covered_initials=int(any(initials for initials, short in fits)),
        covered_short=int(any(short for initials, short in fits)),
        covered_short_initials=int(any(initials and short for initials, short in fits)),
    )
    if flagged is not None:
        # Count the same distinct name once, regardless of how often it was drafted.
        before = len(valid & flagged)
        after = sum(name in flagged for name in shown)
        echoes = {phrase for phrase in displayed if _echo(req.target, phrase)}
        counts.update(
            science_flags_valid=before, science_flags_shown=after,
            has_science_flag_valid=int(before > 0), has_science_flag_shown=int(after > 0),
            first_science_flag=int(bool(shown) and shown[0] in flagged),
            echoes_shown=len(echoes),
            covered_without_echo=int(any(phrase not in echoes for phrase in accepted)),
        )
    return valid, counts


def _inputs(row: dict, field: str) -> tuple[Request, dict]:
    if not isinstance(row, dict) or row.keys() != {"id", "target", "max_internal", "systems", field}:
        raise ValueError(f"Supply id, target, max_internal, systems and {field} on every request.")
    if not isinstance(row["id"], str) or not row["id"].strip():
        raise ValueError("Expected a nonempty request ID.")
    systems = row["systems"]
    if not isinstance(systems, dict) or not systems or any(
        not isinstance(s, str) or not s.strip() for s in systems
    ):
        raise ValueError("Expected named systems.")

    brief = row.get("description", "Already assessed")
    return specification(Request(row["target"], brief, max_internal=row["max_internal"])), systems


def _request(row: dict, detailed: bool) -> dict:
    field = "verdicts" if detailed else "votes"
    req, systems = _inputs(row, field)
    votes = _votes(row[field], detailed)
    useful = {name for name, pair in votes.items() if pair == "YY"}
    flagged = {name for name, pair in votes.items() if pair == "MM"} if detailed else None
    expected = set()
    results = {}
    for system, batch in systems.items():
        valid, results[system] = _batch(req, batch, useful, flagged)
        expected.update(valid)
    if votes.keys() != expected:
        raise ValueError("Vote on exactly the distinct valid names across all systems.")
    return results


def _comparison(detailed: bool) -> dict:
    metrics = ("has_useful_valid", "covered", "first_kept",
               "covered_initials", "covered_short", "covered_short_initials")
    if detailed:
        metrics += ("has_science_flag_valid", "has_science_flag_shown",
                    "first_science_flag", "covered_without_echo")
    return {metric: dict.fromkeys(OUTCOMES.values(), 0) for metric in metrics}


def _stages(systems: dict, results: dict, writers: dict[str, str]) -> dict:
    """Count shared generation once per writer and separate review outcomes per system."""
    if not isinstance(writers, dict) or writers.keys() != systems.keys() or any(
        not isinstance(label, str) or not label.strip() for label in writers.values()
    ):
        raise ValueError("Supply one writer label for every system.")

    seen = {}
    generated = {}
    for system, counts in results.items():
        writer = writers[system]
        # No drafts field means generation failed. An empty list is a completed response.
        drafts = systems[system].get("drafts")
        review_failed = bool(counts["failed"]) and drafts is not None
        counts.update(
            review_failed=int(review_failed),
            unrated=counts["distinct"] if review_failed else 0,
            review_rejected=0 if review_failed else counts["distinct"] - counts["ranked"],
            below_limit=counts["ranked"] - counts["shown"],
        )
        # Compare before normalization, even for discarded drafts. JSON distinguishes true and 1.
        try:
            raw = json.dumps(drafts, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError, RecursionError):
            raise ValueError("Use JSON values for saved drafts.") from None
        if writer in seen:
            if seen[writer] != raw:
                raise ValueError("A shared writer must have identical drafts in the same order.")
            continue
        seen[writer] = raw
        generated[writer] = dict(
            failed=int(drafts is None), empty=int(drafts == []), returned=counts["returned"],
            validation_rejected=counts["returned"] - counts["passed"],
            duplicates=counts["passed"] - counts["distinct"], distinct=counts["distinct"],
        )
    return generated


def report(rows: list[dict], *, writers: dict[str, str] | None = None) -> dict:
    """Count all requests. Optionally map each system to the writer whose batch it reused."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of requests.")
    detailed = isinstance(rows[0], dict) and "verdicts" in rows[0]
    seen = set()
    totals = defaultdict(Counter)
    generation = defaultdict(Counter)
    pairs = defaultdict(lambda: _comparison(detailed))
    for number, row in enumerate(rows, 1):
        try:
            results = _request(row, detailed)
            if row["id"] in seen:
                raise ValueError("Request IDs must be unique.")
            if totals and results.keys() != totals.keys():
                raise ValueError("Include the same systems on every request.")
            if writers is not None:
                for writer, counts in _stages(row["systems"], results, writers).items():
                    generation[writer].update(counts)
        except ValueError as error:
            raise ValueError(f"{error} (row {number})") from None
        seen.add(row["id"])
        for system, counts in results.items():
            totals[system].update(counts)
        for left, right in combinations(sorted(results), 2):
            for metric, tally in pairs[left, right].items():
                a, b = results[left][metric], results[right][metric]
                tally[OUTCOMES[a, b]] += 1
    result = {
        "requests": len(rows),
        "systems": {system: dict(counts) for system, counts in totals.items()},
        "pairs": [dict(left=left, right=right, **counts) for (left, right), counts in pairs.items()],
    }
    if writers is not None:
        result["writers"] = {writer: dict(counts) for writer, counts in generation.items()}
    return result


if __name__ == "__main__":
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"), object_pairs_hook=_unique_keys)
        print(json.dumps(report(data), indent=2))
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        print("Expected UTF-8 JSON.", file=sys.stderr)
        sys.exit(2)
    except ValueError as error:
        print(error, file=sys.stderr)
        sys.exit(2)
