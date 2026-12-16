"""Count first-batch outcomes from saved drafts, grades and two blind votes."""

from collections import Counter, defaultdict
from itertools import combinations
import json
import sys

from backronym import Request
from backronym.align import _WORD, align
from backronym.review import _unique_keys
from backronym.shortlist import rank, specification, validate_names


OUTCOMES = {(1, 0): "left_only", (1, 1): "both", (0, 1): "right_only", (0, 0): "neither"}


def _votes(votes: dict) -> dict[str, bool]:
    if not isinstance(votes, dict):
        raise ValueError("Expected votes keyed by name.")
    decisions = {}
    for name, pair in votes.items():
        if not isinstance(name, str) or name.casefold() in decisions:
            raise ValueError("Supply each name only once in votes.")
        if not isinstance(pair, list) or len(pair) != 2 or any(type(v) is not bool for v in pair):
            raise ValueError("Each name needs two boolean votes.")
        decisions[name.casefold()] = all(pair)
    return decisions


def _batch(req: Request, batch: dict, useful: set[str]) -> tuple[set[str], dict]:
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
    return valid, counts


def _request(row: dict) -> dict:
    if not isinstance(row, dict) or row.keys() != {"id", "target", "max_internal", "systems", "votes"}:
        raise ValueError("Supply id, target, max_internal, systems and votes.")
    if not isinstance(row["id"], str) or not row["id"].strip():
        raise ValueError("Expected a nonempty request ID.")
    systems = row["systems"]
    if not isinstance(systems, dict) or not systems or any(
        not isinstance(s, str) or not s.strip() for s in systems
    ):
        raise ValueError("Expected named systems.")

    req = specification(Request(row["target"], "Already assessed", max_internal=row["max_internal"]))
    votes = _votes(row["votes"])
    useful = {name for name, kept in votes.items() if kept}
    expected = set()
    results = {}
    for system, batch in systems.items():
        valid, results[system] = _batch(req, batch, useful)
        expected.update(valid)
    if votes.keys() != expected:
        raise ValueError("Vote on exactly the distinct valid names across all systems.")
    return results


def _comparison() -> dict:
    return {metric: dict.fromkeys(OUTCOMES.values(), 0)
            for metric in ("has_useful_valid", "covered", "first_kept",
                           "covered_initials", "covered_short", "covered_short_initials")}


def report(rows: list[dict]) -> dict:
    """Count each request once for every system, including empty and failed attempts."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty list of requests.")
    seen = set()
    totals = defaultdict(Counter)
    pairs = defaultdict(_comparison)
    for number, row in enumerate(rows, 1):
        try:
            results = _request(row)
            if row["id"] in seen:
                raise ValueError("Request IDs must be unique.")
            if totals and results.keys() != totals.keys():
                raise ValueError("Include the same systems on every request.")
        except ValueError as error:
            raise ValueError(f"{error} (row {number})") from None
        seen.add(row["id"])
        for system, counts in results.items():
            totals[system].update(counts)
        for left, right in combinations(sorted(results), 2):
            for metric, tally in pairs[left, right].items():
                a, b = results[left][metric], results[right][metric]
                tally[OUTCOMES[a, b]] += 1
    return {
        "requests": len(rows),
        "systems": {system: dict(counts) for system, counts in totals.items()},
        "pairs": [dict(left=left, right=right, **counts) for (left, right), counts in pairs.items()],
    }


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
