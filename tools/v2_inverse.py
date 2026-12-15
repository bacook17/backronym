"""Measure reviewed project-name and acronym pairs against a fixed source roster."""

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

from backronym import Request
from backronym.align import align
from backronym.verification import rank_drafts, validate
from v2 import load
from v2_naming import _normalized


def _request(source, target, budget):
    return validate(Request(target, source["description"], locks=source.get("locks", ()),
                            banned=source.get("banned", ()), max_internal=budget))


def _checked_pairs(source, pairs, budget):
    """Require the spelling the editors actually saw, including character offsets."""
    seen = set()
    spellings = {}
    for pair in pairs:
        if not isinstance(pair, dict) or pair.keys() != {"name", "target", "positions"}:
            raise ValueError("Expected a name, target and reviewed positions.")
        name, positions = pair["name"], pair["positions"]
        if (not isinstance(name, str) or not isinstance(positions, list)
                or not all(type(i) is int for i in positions)):
            raise ValueError("Expected a name and integer offsets.")
        req = _request(source, pair["target"], budget)
        candidates = rank_drafts(req, [name]).candidates
        if (not candidates or candidates[0].phrase != name
                or candidates[0].positions != tuple(positions)):
            raise ValueError("The reviewed spelling or wording does not match the application.")
        if spellings.setdefault(_normalized(name), name) != name:
            raise ValueError("Use one exact spelling of each name across targets.")
        key = (name, req.target)
        if key in seen:
            raise ValueError("Repeated name and target within one project.")
        seen.add(key)
        yield name, req.target


def _coverage(pairs, budget):
    # All names have already passed the same phrase controls for this source.
    names = {name for name, _ in pairs}
    targets = {target for _, target in pairs}
    spellings = {name: {t for t in targets if align(t, name, budget) is not None}
                 for name in names}
    best = max(map(len, spellings.values()), default=0)
    # The first letter is mandatory. Even a generator that ignores all
    # remaining letters can select a different name for each initial.
    by_initial = Counter()
    for name, target in pairs:
        initial = target[0]
        by_initial[initial] = max(by_initial[initial], len(spellings[name]))
    first_only = sum(by_initial.values())
    contrast = any(
        b not in spellings[left] and a not in spellings[right]
        for (left, a), (right, b) in combinations(pairs, 2)
    )
    return {
        "kept_pairs": len(pairs),
        "distinct_names": len(names),
        "distinct_targets": len(targets),
        "projects_with_pairs": int(bool(pairs)),
        "projects_with_multiple_targets": int(len(targets) > 1),
        "projects_with_failed_swaps": int(contrast),
        "projects_requiring_multiple_names": int(best < len(targets)),
        "targets_covered_by_one_name_per_project": best,
        "targets_covered_by_one_name_per_initial": first_only,
        "projects_requiring_choice_after_initial": int(first_only < len(targets)),
    }


def _counts(source, result, budget):
    fields = {"status", "drafts", "approved_names", "matches", "reviewed", "pairs"}
    if not isinstance(result, dict) or result.keys() != fields:
        raise ValueError("Expected one complete outcome per source.")
    status = result["status"]
    if status not in ("failed", "abstained", "reviewed"):
        raise ValueError("Unknown outcome.")
    d, n, m, r = (result[k] for k in ("drafts", "approved_names", "matches", "reviewed"))
    if not isinstance(result["pairs"], list) or not all(type(x) is int for x in (d, n, m, r)):
        raise ValueError("Expected integer counts and a list of pairs.")
    pairs = list(_checked_pairs(source, result["pairs"], budget))
    coverage = _coverage(pairs, budget)
    if (not d >= n >= coverage["distinct_names"] or not m >= r >= len(pairs)
            or (m and not n) or (status == "reviewed") != (d > 0)):
        raise ValueError("Inconsistent drafting or search counts.")
    return {
        "sources": 1, "failures": int(status == "failed"), "abstentions": int(status == "abstained"),
        "drafts": d, "discarded_drafts": d - n, "approved_names": n,
        "approved_names_without_kept_pair": n - coverage["distinct_names"],
        "matches": m, "unreviewed_matches": m - r, "rejected_matches": r - len(pairs),
        **coverage,
    }


def summarize(roster, results, *, max_internal=1):
    """Count every source once. Use independent rosters for separate partitions."""
    if (not isinstance(roster, dict) or not roster or not isinstance(results, dict)
            or roster.keys() != results.keys()):
        raise ValueError("Outcomes must cover the entire nonempty roster exactly.")
    families = set()
    counts = Counter()
    for key, source in roster.items():
        if (not isinstance(source, dict) or not {"family", "description"} <= source.keys()
                or source.keys() - {"family", "description", "locks", "banned"}):
            raise ValueError("Expected a family, description and optional phrase constraints.")
        family = source["family"]
        if not all(isinstance(s, str) and s and s == s.strip() for s in (key, family)):
            raise ValueError("Invalid source or family identifier.")
        if family in families:
            raise ValueError("Use only one source per project family.")
        families.add(family)
        # Even an abstention must have a valid brief, controls and spelling budget.
        _request(source, "AB", max_internal)
        counts.update(_counts(source, results[key], max_internal))
    return {**counts, "pairs_per_source": counts["kept_pairs"] / counts["sources"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("--max-internal", type=int, default=1)
    args = parser.parse_args()
    try:
        counts = summarize(load(args.roster), load(args.results), max_internal=args.max_internal)
    except (OSError, ValueError, RecursionError):
        parser.error("Cannot verify the private roster, outcomes or reviewed alignments.")
    print(json.dumps(counts, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
