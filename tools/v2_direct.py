#!/usr/bin/env python3
"""Replay private monthly arXivRaw captures against the v316 training review."""

import argparse
from calendar import monthrange
from collections import Counter
from contextlib import contextmanager
from datetime import date, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
import zlib

from prepare_corpus import ARXIV_ID, ARXIV_VERSION, passage_from
from select_oai import OAI, one, read_page, scalar, selection
from split_corpus import read_object
from v2_prose import REVIEW


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def training_review(directory):
    """Use only the pinned credit file. Its rows include normalized text SHA-256s."""
    review = json.loads(REVIEW.read_text(encoding="utf-8"))
    digest = sha256()
    approved = {}
    name = "train.provenance.jsonl"
    with (directory / name).open("rb") as source:
        for line, raw in enumerate(source, 1):
            digest.update(raw)
            credit = read_object(raw, name, line)
            url = credit.get("source")
            prefix = "https://arxiv.org/abs/"
            if not isinstance(url, str) or not url.startswith(prefix):
                raise ValueError("Expected an arXiv abstract URL in the review.")
            versioned = url.removeprefix(prefix)
            paper = ARXIV_VERSION.sub("", versioned)
            if not ARXIV_ID.fullmatch(versioned) or paper == versioned or paper in approved:
                raise ValueError("Invalid or repeated paper in the training review.")
            for key in ("input_line", "train_line", "split_line"):
                credit.pop(key, None)
            approved[paper] = fingerprint(credit)
    if digest.hexdigest() != review["output_sha256"]["candidate3-splits/" + name]:
        raise ValueError("Training provenance differs from the reviewed SHA-256.")
    if not approved or len(approved) != review["splits"]["train"]["new_rows"]:
        raise ValueError("Training credit count differs from the review.")
    return approved, digest.hexdigest()


def captures(root, first_month, until):
    start = date.fromisoformat(first_month + "-01")
    last = date.fromisoformat(until)
    if start.isoformat()[:-3] != first_month or last.isoformat() != until or start > last:
        raise ValueError("Invalid capture range.")
    months = {}
    while True:
        month = start.isoformat()[:-3]
        end = min(last, start.replace(day=monthrange(start.year, start.month)[1]))
        query = {"verb": "ListRecords", "metadataPrefix": "arXivRaw", "set": "physics:astro-ph",
                 "from": start.isoformat(), "until": end.isoformat()}
        path = root / month / "manifest.json"
        manifest = read_object(path.read_bytes(), path.name, 1)
        pages = manifest.get("pages")
        if (manifest != {"query": query, "pages": pages} or not isinstance(pages, list)
                or not 1 <= len(pages) <= 25):
            raise ValueError(f"Invalid manifest or requested dates for {month}.")
        for item in pages:
            if (not isinstance(item, dict) or set(item) != {"sha256", "records"}
                    or type(item["records"]) is not int or item["records"] < 1
                    or not isinstance(item["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", item["sha256"])):
                raise ValueError(f"Invalid page entry for {month}.")
        if {p.name for p in path.parent.glob("*.xml.gz")} != {f"{i}.xml.gz" for i in range(len(pages))}:
            raise ValueError(f"Saved pages disagree with the manifest for {month}.")
        months[month] = manifest
        if end == last:
            return months
        start = end + timedelta(days=1)


def records(root, months, *, headers_only=False):
    """Recheck the same pinned page bytes and continuation chain on each pass."""
    for month, manifest in months.items():
        start = date.fromisoformat(manifest["query"]["from"])
        end = date.fromisoformat(manifest["query"]["until"])
        token, cursors = None, set()
        seen = set()
        for page, expected in enumerate(manifest["pages"]):
            with gzip.open(root / month / f"{page}.xml.gz", "rb") as source:
                data = source.read(16_000_001)
            if len(data) > 16_000_000 or sha256(data).hexdigest() != expected["sha256"]:
                raise ValueError(f"Page size or SHA-256 mismatch for {month} page {page}.")
            batch, token, _ = read_page(data, start, end, token)
            if len(batch) != expected["records"] or token in cursors:
                raise ValueError(f"Record count mismatch or repeated cursor for {month} page {page}.")
            cursors.add(token)
            for record in batch:
                identifier = scalar(one(record, OAI + "header"), OAI + "identifier")
                row = None if headers_only else selection(record, seen, start, end)
                yield identifier.removeprefix("oai:arXiv.org:"), row
            del data, batch
        if token:
            raise ValueError(f"Missing continuation page for {month}.")


@contextmanager
def compressed(path):
    with path.open("xb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=3) as out:
        yield out


def extract(root, months, approved, output):
    # Count *all* headers first. A deletion or a filtered revision in any month
    # disqualifies even a matching earlier record. Do not cache abstracts.
    counts = Counter(paper for paper, _ in records(root, months, headers_only=True))
    skipped, held, licenses = Counter(), Counter(), Counter()
    rows = words = 0
    texts, credits = sha256(), sha256()
    with (compressed(output / "train.jsonl.gz") as passages,
          compressed(output / "train.provenance.jsonl.gz") as provenance):
        for line, (paper, row) in enumerate(records(root, months), 1):
            if isinstance(row, str):
                skipped[row] += 1
                continue
            text, credit, reason = passage_from(row, min_words=40, arxiv=True)
            if not text:
                skipped[reason] += 1
                continue
            if counts[paper] > 1:
                held["repeated_id"] += 1
                continue
            if paper not in approved:
                held["outside_reviewed_train"] += 1
                continue
            if fingerprint(credit) != approved[paper]:
                held["review_mismatch"] += 1
                continue
            rows += 1
            words += credit["words"]
            licenses[credit["license"]] += 1
            credit.update(input_line=line, train_line=rows, split_line=rows)
            for stream, digest, item in ((passages, texts, {"text": text}), (provenance, credits, credit)):
                raw = (json.dumps(item, ensure_ascii=False) + "\n").encode()
                digest.update(raw)
                stream.write(raw)
    return {
        "records": sum(counts.values()), "unique_ids": len(counts),
        "repeated_ids": sum(n > 1 for n in counts.values()), "skipped": dict(skipped), "held": dict(held),
        "rows": rows, "words": words, "licenses": dict(licenses),
        "jsonl_sha256": {"train.jsonl": texts.hexdigest(), "train.provenance.jsonl": credits.hexdigest()},
    }


def rebuild(root, reviewed, output, first_month, until, manifest_sha256=None):
    if "data" not in output.resolve().parent.parts:
        raise ValueError("Choose a private output directory under data/.")
    months = captures(root, first_month, until)
    digest = fingerprint(months)
    if manifest_sha256 is not None and digest != manifest_sha256:
        raise ValueError("Capture manifest SHA-256 mismatch.")
    approved, review_digest = training_review(reviewed)
    output.mkdir(mode=0o700)
    try:
        report = extract(root, months, approved, output)
        report.update(
            from_month=first_month, until=until, months=len(months),
            pages=sum(len(m["pages"]) for m in months.values()), manifest_sha256=digest,
            reviewed_train_rows=len(approved), reviewed_provenance_sha256=review_digest,
        )
        with (output / "metrics.json").open("x", encoding="utf-8", newline="\n") as dest:
            json.dump(report, dest, sort_keys=True, indent=2)
            dest.write("\n")
    except (Exception, KeyboardInterrupt):
        for name in ("metrics.json", "train.jsonl.gz", "train.provenance.jsonl.gz"):
            (output / name).unlink(missing_ok=True)
        output.rmdir()
        raise
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="parent of the YYYY-MM capture directories")
    parser.add_argument("reviewed", type=Path, help="private v316 candidate3-splits directory")
    parser.add_argument("output", type=Path, help="new private directory under data/")
    parser.add_argument("--from-month", required=True, help="first complete month, YYYY-MM")
    parser.add_argument("--until", required=True, help="inclusive last datestamp, YYYY-MM-DD")
    parser.add_argument("--manifest-sha256", help="expected digest of the combined monthly manifests")
    args = parser.parse_args()
    try:
        report = rebuild(args.root, args.reviewed, args.output, args.from_month, args.until, args.manifest_sha256)
    except (OSError, ValueError, EOFError, zlib.error, ET.ParseError):
        parser.exit(1, "Direct rebuild failed. Check the range, saved pages, review and new output path.\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
