#!/usr/bin/env python3
"""Select versioned astronomy abstracts from a local Cornell arXiv metadata ZIP."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from prepare_corpus import astronomy_categories, normalized, passage_from, reject_constant, unique_fields


MEMBER = "arxiv-metadata-oai-snapshot.json"
WITHDRAWAL = re.compile(r"\b(?:withdraw(?:n|al|ing|s)?|retract(?:ed|ion|ing|s)?)\b", re.I)


STATUS_NOTICE = re.compile(
    r"\b(?:removed by (?:the )?(?:arxiv|admin\w*)|(?:paper|version|submission|article|work) "
    r"(?:has been |was |is )?removed|did not have the rights? to|without (?:the )?(?:permission|consent)|"
    r"superseded by|will be replaced|substantial text overlap|copyright dispute)\b", re.I,
)


def revision(row: dict) -> str:
    """Use the highest listed arXiv version. Never guess a missing version."""
    history = row.get("versions")
    if not isinstance(history, list) or not history:
        return ""
    versions = []
    for item in history:
        value = item.get("version") if isinstance(item, dict) else None
        if not isinstance(value, str) or not re.fullmatch(r"v[1-9][0-9]{0,5}", value):
            return ""
        versions.append(int(value[1:]))
    return f"v{max(versions)}"


def select(row: object) -> dict | str:
    if not isinstance(row, dict):
        return "invalid_record"
    if not astronomy_categories(row.get("categories")):
        return "outside_astronomy"
    # Only these fields come from the snapshot. In particular, never let an
    # alternate source URL or full-text field override the abstract and ID.
    record = {key: row.get(key) for key in ("title", "authors", "abstract", "categories", "license")}
    version = revision(row)
    if not version or not normalized(row.get("id")):
        return "missing_revision"
    record["id"] = normalized(row["id"]) + version
    if row.get("comments") is not None:
        record["attribution"] = row["comments"]
    text, _, reason = passage_from(record, min_words=1, arxiv=True)
    if not text:
        return reason
    if any(WITHDRAWAL.search(normalized(row.get(key))) for key in ("title", "comments", "abstract")):
        return "withdrawal_marker"
    if any(STATUS_NOTICE.search(normalized(row.get(key))) for key in ("title", "comments", "abstract")):
        return "status_notice"
    return record


def load_snapshot(path: Path, output: Path, expected_digest: str | None) -> dict:
    checksum = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(chunk)
    if expected_digest is not None and expected_digest.lower() != checksum.hexdigest():
        raise ValueError("Snapshot SHA-256 mismatch.")
    skipped = Counter()
    kept = 0
    with ZipFile(path) as archive:
        if archive.namelist().count(MEMBER) != 1:
            raise ValueError(f"Expected one {MEMBER} member.")
        with archive.open(MEMBER) as raw, output.open("x", encoding="utf-8", newline="\n") as dest:
            try:
                for line in raw:
                    try:
                        row = json.loads(line, object_pairs_hook=unique_fields, parse_constant=reject_constant)
                    except (ValueError, RecursionError):
                        skipped["invalid_json"] += 1
                        continue
                    record = select(row)
                    if isinstance(record, str):
                        skipped[record] += 1
                        continue
                    dest.write(json.dumps(record) + "\n")
                    kept += 1
                dest.flush()
            except (Exception, KeyboardInterrupt):
                dest.close()
                output.unlink(missing_ok=True)
                raise
    return {"sha256": checksum.hexdigest(), "input_lines": sum(skipped.values()) + kept,
            "selected": kept, "skipped": dict(skipped)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path, help="local arXiv metadata ZIP from Cornell on Kaggle")
    parser.add_argument("output", type=Path, help="new JSONL file to pass to prepare_corpus.py --arxiv")
    parser.add_argument("--sha256", help="check this exact SHA-256 before writing")
    args = parser.parse_args()
    try:
        metrics = load_snapshot(args.snapshot, args.output, args.sha256)
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        parser.exit(1, f"Snapshot selection failed: {error}\n")
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
