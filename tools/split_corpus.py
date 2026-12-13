#!/usr/bin/env python3
"""Split a prepared corpus without sharing sources or normalized text across splits."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import ExitStack, suppress
import hashlib
from itertools import zip_longest
import json
from pathlib import Path
import unicodedata

from prepare_corpus import LICENSE_URLS, attribution_authors, normalized, reject_constant, source_for, unique_fields


SPLITS = ("train", "validation")


def read_object(line, filename, number):
    try:
        row = json.loads(
            line.decode("utf-8"), object_pairs_hook=unique_fields, parse_constant=reject_constant,
        )
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{filename} line {number} is invalid UTF-8 JSON.") from error
    if not isinstance(row, dict):
        raise ValueError(f"{filename} line {number} must contain a JSON object.")
    return row


def read_rows(input_dir, snapshot):
    with (
        (input_dir / "train.jsonl").open("rb") as passages,
        (input_dir / "provenance.jsonl").open("rb") as provenance,
    ):
        for number, (passage_line, credit_line) in enumerate(zip_longest(passages, provenance), 1):
            if passage_line is None or credit_line is None:
                raise ValueError(f"Corpus and provenance line counts differ at line {number}.")
            passage = read_object(passage_line, "train.jsonl", number)
            credit = read_object(credit_line, "provenance.jsonl", number)
            text = passage.get("text")
            if not text or normalized(text) != text:
                raise ValueError(f"train.jsonl line {number} must contain nonempty, normalized text.")
            if type(credit.get("train_line")) is not int or credit["train_line"] != number:
                raise ValueError(f"provenance.jsonl line {number} has an incorrect train_line.")
            if credit.get("sha256") != hashlib.sha256(text.encode("utf-8")).hexdigest():
                raise ValueError(f"provenance.jsonl line {number} has a mismatched sha256 digest.")
            license_id = credit.get("license")
            if (not isinstance(license_id, str) or license_id not in LICENSE_URLS
                    or credit.get("license_url") != LICENSE_URLS[license_id]):
                raise ValueError(f"provenance.jsonl line {number} has an invalid license.")
            if license_id == "CC-BY-4.0" and not (
                normalized(credit.get("title")) and attribution_authors(credit.get("authors"))
            ):
                raise ValueError(f"provenance.jsonl line {number} lacks CC BY credit.")
            source_url, source = source_for(credit, arxiv=False)
            if not source_url or not source:
                raise ValueError(f"provenance.jsonl line {number} has an invalid source URL.")

            # A raw NUL cannot occur in a valid JSON row.
            snapshot.update(passage_line)
            snapshot.update(b"\0")
            snapshot.update(credit_line)
            snapshot.update(b"\0")
            yield passage, credit, source


def text_fingerprint(text):
    """Group case, whitespace and punctuation variants."""
    plain = "".join(
        char for char in unicodedata.normalize("NFKC", text).casefold()
        if not char.isspace() and not unicodedata.category(char).startswith("P")
    )
    return hashlib.sha256(plain.encode("utf-8")).digest()


def root(source, parents):
    while parents[source] != source:
        parents[source] = parents[parents[source]]
        source = parents[source]
    return source


def assign_groups(rows, validation_fraction):
    parents = {}
    sizes = {}
    by_text = {}
    for passage, _, source in rows:
        parents.setdefault(source, source)
        sizes.setdefault(source, 1)
        same_text_source = by_text.setdefault(text_fingerprint(passage["text"]), source)
        left, right = root(source, parents), root(same_text_source, parents)
        if left != right:
            if sizes[left] < sizes[right]:
                left, right = right, left
            parents[right] = left
            sizes[left] += sizes[right]

    anchors = {}
    for source in parents:
        group = root(source, parents)
        anchors[group] = min(anchors.get(group, source), source)

    scores = {
        group: int.from_bytes(hashlib.sha256(source.encode("utf-8")).digest(), "big")
        for group, source in anchors.items()
    }
    numerator, denominator = validation_fraction.as_integer_ratio()
    threshold = (numerator << 256) // denominator
    validation = set()
    if len(anchors) > 1:
        validation = {group for group, score in scores.items() if score < threshold}

        def rank(group):
            return scores[group], anchors[group]

        if not validation:
            validation.add(min(scores, key=rank))
        elif len(validation) == len(anchors):
            validation.remove(max(scores, key=rank))

    assignments = {
        source: "validation" if root(source, parents) in validation else "train"
        for source in parents
    }
    return assignments, {"train": len(anchors) - len(validation), "validation": len(validation)}


def split_corpus(input_dir: Path, output_dir: Path, validation_fraction: float = 0.1) -> dict:
    if not 0 < validation_fraction < 1:
        raise ValueError("Validation fraction must be strictly between 0 and 1.")

    snapshot = hashlib.sha256()
    assignments, groups = assign_groups(read_rows(input_dir, snapshot), validation_fraction)
    sources = Counter(assignments.values())
    metrics = {"validation_fraction": validation_fraction}
    for split in SPLITS:
        metrics[split] = {"rows": 0, "words": 0, "sources": sources[split], "groups": groups[split]}

    created_paths = []
    output_dir.mkdir()
    try:
        with ExitStack() as stack:
            def create_file(name):
                path = output_dir / name
                file = stack.enter_context(path.open("x", encoding="utf-8", newline="\n"))
                created_paths.append(path)
                return file

            passages = {split: create_file(f"{split}.jsonl") for split in SPLITS}
            provenance = {split: create_file(f"{split}.provenance.jsonl") for split in SPLITS}
            verification = hashlib.sha256()
            for passage, credit, source in read_rows(input_dir, verification):
                split = assignments.get(source)
                if split is None:
                    raise ValueError("Prepared corpus changed while splitting.")
                counts = metrics[split]
                counts["rows"] += 1
                counts["words"] += len(passage["text"].split())
                credit["split_line"] = counts["rows"]
                passages[split].write(json.dumps(passage, ensure_ascii=False) + "\n")
                provenance[split].write(json.dumps(credit, ensure_ascii=False) + "\n")
            if verification.digest() != snapshot.digest():
                raise ValueError("Prepared corpus changed while splitting.")
            metrics["input_rows"] = sum(metrics[split]["rows"] for split in SPLITS)
            report = create_file("metrics.json")
            json.dump(metrics, report, indent=2, sort_keys=True)
            report.write("\n")
    except (Exception, KeyboardInterrupt):
        for path in created_paths:
            with suppress(OSError):
                path.unlink(missing_ok=True)
        with suppress(OSError):
            output_dir.rmdir()
        raise
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="prepared corpus directory")
    parser.add_argument("output_dir", type=Path, help="new directory for both splits and metrics")
    parser.add_argument(
        "--validation-fraction", type=float, default=0.1,
        help="target fraction of source groups in validation (default: 0.1)",
    )
    args = parser.parse_args()
    try:
        metrics = split_corpus(args.input_dir, args.output_dir, args.validation_fraction)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
