"""Check private naming data against source files and recorded permission evidence."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from backronym.align import align, matches_constraints
from backronym.review import _unique_keys
from backronym.verification import validate
from v2 import PROJECTS, development_projects, digest, evaluation_projects, load
from v2_naming import _request, rows_from_cases


def revision_coverage(cases):
    """Cross-tabulate supplied science labels with mechanical checks on originals."""
    counts = {
        label: dict(passed=0, failed_spelling_only=0, failed_wording_only=0, both_failed=0)
        for label in ("marked_accurate", "marked_inaccurate")
    }
    for case in cases:
        request, original = _request(case["project"])
        if original is None:
            continue
        req = validate(request)
        spelling = align(req.target, original, req.max_internal) is not None
        wording = matches_constraints(original, req.locks, req.banned)
        if spelling and wording:
            outcome = "passed"
        elif not spelling and not wording:
            outcome = "both_failed"
        else:
            outcome = "failed_wording_only" if spelling else "failed_spelling_only"
        label = "marked_accurate" if case["reply"]["original"]["faithful"] else "marked_inaccurate"
        counts[label][outcome] += 1
    return counts


def inventory(sources, prepared, projects):
    """Rebuild the proposed conversations without trusting the prepared labels."""
    groups = {}
    cases = []
    for source in sources:
        batch = load(source)
        if not isinstance(batch, list) or not batch:
            raise ValueError("Expected a nonempty source.")
        key = digest(batch)
        if key in groups:
            raise ValueError("Repeated source.")
        groups[key] = len(batch)
        cases.extend(batch)
    expected = rows_from_cases(cases, [*development_projects(), *projects])
    with prepared.open(encoding="utf-8") as stream:
        actual = [json.loads(line, object_pairs_hook=_unique_keys) for line in stream]
    if digest(actual) != digest(expected):
        raise ValueError("Prepared conversations differ from the sources.")
    originals = [case["reply"]["original"] for case in cases if "original" in case["project"]]
    composition = {"generations": len(cases) - len(originals), "revisions": len(originals),
                   "marked_accurate": sum(item["faithful"] for item in originals),
                   "marked_inaccurate": sum(not item["faithful"] for item in originals),
                   "suggestions": sum(len(case["reply"]["reviews"]) for case in cases)}
    return {"training_sha256": digest(expected), "sources": groups, "composition": composition,
            "revision_coverage": revision_coverage(cases)}


def audit(index, review, evidence):
    """Count recorded decisions. The reviewer determines the scope of each grant."""
    counts = Counter(pending=0, excluded=0, documented=0)
    if review is None:
        records = {key: {"status": "pending"} for key in index["sources"]}
    else:
        if (not isinstance(review, dict) or review.keys() != {"training_sha256", "sources"}
                or review["training_sha256"] != index["training_sha256"]
                or not isinstance(review["sources"], dict)
                or review["sources"].keys() != index["sources"].keys()):
            raise ValueError("Review does not cover this inventory.")
        records = review["sources"]
    available = set()
    for path in evidence:
        content = path.read_bytes()
        if not content.strip():
            raise ValueError("Empty evidence.")
        available.add(sha256(content).hexdigest())
    used = set()
    for key, record in records.items():
        if not isinstance(record, dict) or record.get("status") not in counts:
            raise ValueError("Unknown review status.")
        status = record["status"]
        fields = {"status"}
        if status == "documented":
            fields.update(("reviewer", "origin", "private_training_basis", "evidence_sha256"))
            if any(not isinstance(record.get(k), str) or not record[k].strip() for k in fields):
                raise ValueError("Missing permission details.")
            used.add(record["evidence_sha256"])
        if record.keys() != fields:
            raise ValueError("Unexpected review fields.")
        counts[status] += index["sources"][key]
    if used != available:
        raise ValueError("Evidence differs from the review.")
    return {**index, "counts": dict(counts), "review_sha256": digest(review) if review else None,
            "review_needed": bool(counts["pending"] or counts["excluded"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path, help="private naming.jsonl from v2.py prepare")
    parser.add_argument("--source", type=Path, required=True, action="append",
                        help="original JSON array, repeat in preparation order")
    parser.add_argument("--projects", type=Path, default=PROJECTS)
    parser.add_argument("--review", type=Path, help="private source decisions")
    parser.add_argument("--evidence", type=Path, action="append", default=[],
                        help="private permission record, repeat as needed")
    args = parser.parse_args()
    try:
        index = inventory(args.source, args.prepared, evaluation_projects(args.projects))
        review = load(args.review) if args.review else None
        if args.review and review is None:
            raise ValueError("Expected a review object.")
        result = audit(index, review, args.evidence)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, OverflowError):
        parser.exit(1, "Cannot verify sources, prepared examples or permission records.\n")
    print(json.dumps(result, sort_keys=True))
    if result["review_needed"]:
        parser.exit(3)


if __name__ == "__main__":
    main()
