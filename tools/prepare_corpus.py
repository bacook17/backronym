#!/usr/bin/env python3
"""Prepare a licensed astronomy corpus from local JSON Lines metadata."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import suppress
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit


LICENSE_URLS = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
}
LICENSE_IDS = {}
for license_id, license_url in LICENSE_URLS.items():
    LICENSE_IDS[license_id.lower()] = license_id
    LICENSE_IDS[license_url.rstrip("/")] = license_id
    LICENSE_IDS[license_url.replace("https://", "http://").rstrip("/")] = license_id

ARXIV_ID = re.compile(r"(?:[0-9]{4}\.[0-9]{4,5}|[a-z][a-z.-]*/[0-9]{7})(?:v[1-9][0-9]*)?")


def normalized(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())


def astronomy_categories(value: object) -> list[str]:
    if isinstance(value, str):
        value = value.split()
    if not isinstance(value, list):
        return []
    return sorted({
        category for category in value
        if isinstance(category, str)
        and re.fullmatch(r"astro-ph(?:\.[A-Z]{2})?", category)
    })


def source_for(record: dict, arxiv: bool) -> tuple[str, str]:
    source = record.get("source")
    if source is None and arxiv:
        identifier = normalized(record.get("id"))
        if ARXIV_ID.fullmatch(identifier):
            source = f"https://arxiv.org/abs/{identifier}"
    if not isinstance(source, str):
        return "", ""
    source = source.strip()
    if not source or any(character.isspace() for character in source):
        return "", ""
    try:
        parsed = urlsplit(source)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
            return "", ""
    except ValueError:
        return "", ""
    identifier = parsed.path.removeprefix("/abs/")
    if parsed.hostname == "arxiv.org" and parsed.path.startswith("/abs/") and ARXIV_ID.fullmatch(identifier):
        unversioned = re.sub(r"v[1-9][0-9]*$", "", identifier)
        return source, f"https://arxiv.org/abs/{unversioned}"
    return source, source


def attribution_authors(value: object) -> str | list[str]:
    if isinstance(value, list):
        names = [normalized(name) for name in value]
        return names if all(names) else []
    return normalized(value)


def passage_from(record: object, min_words: int, arxiv: bool) -> tuple[str, dict, str]:
    if not isinstance(record, dict):
        return "", {}, "invalid_record"
    categories = astronomy_categories(record.get("categories"))
    if not categories:
        return "", {}, "outside_astronomy"
    license_name = normalized(record.get("license")).lower().rstrip("/")
    license_id = LICENSE_IDS.get(license_name)
    if not license_id:
        return "", {}, "unsupported_license"
    source, source_key = source_for(record, arxiv)
    title = normalized(record.get("title"))
    authors = attribution_authors(record.get("authors"))
    attribution = normalized(record.get("attribution"))
    if not source or (license_id == "CC-BY-4.0" and not (title and authors)):
        return "", {}, "missing_attribution"
    passage = normalized(record.get("text", record.get("abstract")))
    if not passage:
        return "", {}, "missing_text"
    words = len(passage.split())
    if words < min_words:
        return "", {}, "too_short"
    try:
        digest = hashlib.sha256(passage.encode("utf-8")).hexdigest()
        json.dumps([source, title, authors, attribution], ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:
        return "", {}, "invalid_unicode"
    provenance = {
        "source": source,
        "license": license_id,
        "license_url": LICENSE_URLS[license_id],
        "title": title,
        "authors": authors,
        "categories": categories,
        "changes": "Whitespace normalized",
        "sha256": digest,
        "words": words,
    }
    if attribution:
        provenance["attribution"] = attribution
    return passage, provenance, source_key


def prepare(input_path: Path, output_dir: Path, min_words: int, arxiv: bool) -> dict:
    skipped = Counter()
    categories = Counter()
    licenses = Counter()
    seen_digests: set[str] = set()
    seen_sources: set[str] = set()
    total_words = 0
    created_files = []

    def create_file(name: str):
        path = output_dir / name
        file = path.open("x", encoding="utf-8", newline="\n")
        created_files.append(path)
        return file

    with input_path.open(encoding="utf-8") as source:
        output_dir.mkdir()
        try:
            with (
                create_file("train.jsonl") as train_file,
                create_file("provenance.jsonl") as provenance_file,
            ):
                for line_number, line in enumerate(source, start=1):
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        skipped["invalid_json" if line.strip() else "blank_line"] += 1
                        continue
                    passage, provenance, source_key_or_reason = passage_from(record, min_words, arxiv)
                    if not passage:
                        skipped[source_key_or_reason] += 1
                        continue
                    digest = provenance["sha256"]
                    if digest in seen_digests or source_key_or_reason in seen_sources:
                        skipped["duplicate"] += 1
                        continue
                    seen_digests.add(digest)
                    seen_sources.add(source_key_or_reason)
                    total_words += provenance["words"]
                    categories.update(provenance["categories"])
                    licenses[provenance["license"]] += 1
                    provenance["train_line"] = len(seen_digests)
                    provenance["input_line"] = line_number
                    train_file.write(json.dumps({"text": passage}, ensure_ascii=False) + "\n")
                    provenance_file.write(json.dumps(provenance, ensure_ascii=False) + "\n")
            metrics = {
                "input_lines": sum(skipped.values()) + len(seen_digests),
                "accepted": len(seen_digests),
                "skipped": dict(skipped),
                "words": total_words,
                "categories": dict(categories),
                "licenses": dict(licenses),
                "min_words": min_words,
            }
            with create_file("metrics.json") as metrics_file:
                json.dump(metrics, metrics_file, indent=2, sort_keys=True)
                metrics_file.write("\n")
        except (Exception, KeyboardInterrupt):
            for path in created_files:
                with suppress(OSError):
                    path.unlink(missing_ok=True)
            with suppress(OSError):
                output_dir.rmdir()
            raise
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON Lines input file")
    parser.add_argument("output_dir", type=Path, help="new directory for the corpus and reports")
    parser.add_argument("--min-words", type=int, default=40, help="minimum words per passage (default: 40)")
    parser.add_argument("--arxiv", action="store_true", help="derive missing source URLs from arXiv record IDs")
    args = parser.parse_args()
    if args.min_words < 1:
        parser.error("--min-words must be at least 1")
    try:
        metrics = prepare(args.input, args.output_dir, args.min_words, args.arxiv)
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
