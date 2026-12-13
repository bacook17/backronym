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
from urllib.parse import SplitResult, urlsplit


LICENSE_URLS = {
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
}
LICENSE_IDS = {license_id.lower(): license_id for license_id in LICENSE_URLS}
LICENSE_PATHS = {
    urlsplit(url).path.rstrip("/") + suffix: license_id
    for license_id, url in LICENSE_URLS.items()
    for suffix in ("", "/", "/deed.en", "/legalcode")
}
ASTRONOMY_CATEGORIES = frozenset(
    ("astro-ph", "astro-ph.CO", "astro-ph.EP", "astro-ph.GA", "astro-ph.HE", "astro-ph.IM", "astro-ph.SR")
)
ARXIV_HOSTS = frozenset(("arxiv.org", "www.arxiv.org", "export.arxiv.org"))
YEAR_MONTH = r"[0-9]{2}(?:0[1-9]|1[0-2])"
ARXIV_ID = re.compile(
    rf"(?:{YEAR_MONTH}\.[0-9]{{4,5}}|[a-z]+(?:-[a-z]+)*(?:\.[a-zA-Z]{{2}})?/"
    rf"{YEAR_MONTH}[0-9]{{3}})(?:v[1-9][0-9]*)?"
)
ARXIV_PATH = re.compile(r"/(abs|pdf|html|format)/(.+?)/?")
ARXIV_VERSION = re.compile(r"v[1-9][0-9]*$")
HOST_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")
URL_BAD_CHAR = re.compile(r'[<>"\\^`{|}]|%(?![0-9a-fA-F]{2})')


def normalized(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())


def astronomy_categories(value: object) -> list[str]:
    if isinstance(value, str):
        value = value.split()
    if not isinstance(value, list):
        return []
    return sorted({category for category in value if isinstance(category, str) and category in ASTRONOMY_CATEGORIES})


def has_controls(value: str) -> bool:
    return any(ord(character) < 32 or 127 <= ord(character) <= 159 for character in value)


def http_url(value: str) -> SplitResult | None:
    """Reject malformed URLs before urlsplit can discard invalid characters."""
    if has_controls(value) or any(character.isspace() for character in value) or URL_BAD_CHAR.search(value):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if parts.scheme not in {"http", "https"} or not host or parts.username is not None:
            return None
        port = parts.port
        if ":" in host:
            authority = f"[{host}]"
        else:
            ascii_host = host.removesuffix(".").encode("idna").decode("ascii")
            if len(ascii_host) > 253 or not all(HOST_LABEL.fullmatch(label) for label in ascii_host.split(".")):
                return None
            authority = host
        given_host = parts.netloc if port is None else parts.netloc.rsplit(":", 1)[0]
        if given_host.lower() == authority.lower():
            return parts
    except ValueError:
        pass
    return None


def license_for(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    if license_id := LICENSE_IDS.get(value.lower()):
        return license_id
    parts = http_url(value)
    if parts and parts.netloc.lower() == "creativecommons.org" and not (parts.query or parts.fragment):
        return LICENSE_PATHS.get(parts.path)
    return None


def source_for(record: dict, arxiv: bool) -> tuple[str, str]:
    """Return the supplied source and its identity, or a skip reason."""
    source = record.get("source")
    raw_id = record.get("id") if arxiv else None
    input_id = raw_id.strip() if isinstance(raw_id, str) else ""
    if source is None or (isinstance(source, str) and not source.strip()):
        if raw_id is None or raw_id == "":
            return "", "missing_attribution"
        if not ARXIV_ID.fullmatch(input_id):
            return "", "invalid_source"
        source = f"https://arxiv.org/abs/{input_id}"
    if not isinstance(source, str):
        return "", "invalid_source"
    source = source.strip()
    parts = http_url(source)
    if parts is None:
        return "", "invalid_source"
    authority = parts.netloc.lower()
    default_port = 443 if parts.scheme == "https" else 80
    if parts.port == default_port:
        authority = authority.rsplit(":", 1)[0]
    if parts.hostname.removesuffix(".") in ARXIV_HOSTS:
        if parts.port not in (None, default_port):
            return "", "invalid_source"
        match = ARXIV_PATH.fullmatch(parts.path)
        if not match:
            return "", "invalid_source"
        identifier = match[2].removesuffix(".pdf") if match[1] == "pdf" else match[2]
        if not ARXIV_ID.fullmatch(identifier):
            return "", "invalid_source"
        unversioned = ARXIV_VERSION.sub("", identifier)
        if raw_id is not None and raw_id != "":
            same_work = ARXIV_ID.fullmatch(input_id) and ARXIV_VERSION.sub("", input_id) == unversioned
            conflicting_versions = (
                identifier != unversioned and input_id != unversioned and identifier != input_id
            )
            if not same_work or conflicting_versions:
                return "", "invalid_source"
            if identifier == unversioned and input_id != unversioned:
                source = f"https://arxiv.org/abs/{input_id}"
        return source, f"https://arxiv.org/abs/{unversioned}"
    identity = parts._replace(netloc=authority, path=parts.path or "/").geturl()
    return source, identity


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
    license_id = license_for(record.get("license"))
    if not license_id:
        return "", {}, "unsupported_license"
    source, source_key = source_for(record, arxiv)
    if not source:
        return "", {}, source_key
    raw_title, raw_authors, raw_attribution = (record.get(field) for field in ("title", "authors", "attribution"))
    if any(value is not None and not isinstance(value, str) for value in (raw_title, raw_attribution)):
        return "", {}, "invalid_attribution"
    if raw_authors is not None and not isinstance(raw_authors, (str, list)):
        return "", {}, "invalid_attribution"
    title = normalized(raw_title)
    authors = attribution_authors(raw_authors)
    attribution = normalized(raw_attribution)
    if isinstance(raw_authors, list) and raw_authors and not authors:
        return "", {}, "invalid_attribution"
    if license_id == "CC-BY-4.0" and not (title and authors):
        return "", {}, "missing_attribution"
    passage = normalized(record.get("text", record.get("abstract")))
    if not passage:
        return "", {}, "missing_text"
    words = len(passage.split())
    if words < min_words:
        return "", {}, "too_short"
    names = [authors] if isinstance(authors, str) else authors
    if any(has_controls(value) for value in (passage, title, attribution, *names)):
        return "", {}, "invalid_characters"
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


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("Duplicate JSON key")
        record[key] = value
    return record


def reject_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant {value}")


def review_holds(path: Path) -> dict[str, str]:
    """Read paper-level exclusions for a specific arXiv selection."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Review holds must be UTF-8 JSON with unique paper IDs.") from exc
    if not isinstance(rows, dict) or not rows:
        raise ValueError("Expected a nonempty mapping of unversioned arXiv IDs to reasons.")
    holds = {}
    for work, reason in rows.items():
        if not ARXIV_ID.fullmatch(work) or ARXIV_VERSION.search(work):
            raise ValueError("Review holds require unversioned arXiv paper IDs.")
        if not isinstance(reason, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,63}", reason):
            raise ValueError("Each review hold needs a short reason code.")
        holds[f"https://arxiv.org/abs/{work}"] = reason
    return holds


def prepare(
    input_path: Path, output_dir: Path, min_words: int, arxiv: bool, *, holds_path: Path | None = None,
) -> dict:
    if holds_path is not None and not arxiv:
        raise ValueError("--review-holds requires --arxiv.")
    holds = review_holds(holds_path) if holds_path is not None else {}
    held_records = Counter()
    held_sources = set()
    skipped = Counter()
    categories = Counter()
    licenses = Counter()
    seen_digests: dict[str, tuple[str, bytes]] = {}
    seen_sources: dict[str, tuple[str, bytes]] = {}
    duplicate_details = Counter()
    total_words = 0
    created_files = []

    def create_file(name: str):
        path = output_dir / name
        file = path.open("x", encoding="utf-8", newline="\n")
        created_files.append(path)
        return file

    with input_path.open(encoding="utf-8-sig") as source:
        output_dir.mkdir()
        try:
            with (
                create_file("train.jsonl") as train_file,
                create_file("provenance.jsonl") as provenance_file,
            ):
                for line_number, line in enumerate(source, start=1):
                    try:
                        record = json.loads(line, object_pairs_hook=unique_fields, parse_constant=reject_constant)
                    except (ValueError, RecursionError):
                        skipped["invalid_json" if line.strip() else "blank_line"] += 1
                        continue
                    passage, provenance, source_key_or_reason = passage_from(record, min_words, arxiv)
                    if not passage:
                        skipped[source_key_or_reason] += 1
                        continue
                    if holds:
                        if not source_key_or_reason.startswith("https://arxiv.org/abs/"):
                            raise ValueError(f"Expected an arXiv source for review at line {line_number}.")
                        if source_key_or_reason in holds:
                            held_sources.add(source_key_or_reason)
                            held_records[holds[source_key_or_reason]] += 1
                            skipped["review_hold"] += 1
                            continue
                    digest = provenance["sha256"]
                    by_text = seen_digests.get(digest)
                    by_source = seen_sources.get(source_key_or_reason)
                    authors = provenance["authors"]
                    if isinstance(authors, str):
                        authors = [authors] if authors else []
                    credit = json.dumps([provenance["title"], authors, provenance.get("attribution", "")])
                    metadata = (provenance["license"], hashlib.sha256(credit.encode("utf-8")).digest())
                    if by_text or by_source:
                        # Reserve this work even if its first eligible version
                        # duplicates a passage retained under another source.
                        seen_sources.setdefault(source_key_or_reason, metadata)
                        skipped["duplicate"] += 1
                        kind = "text_and_source" if by_text and by_source else "text" if by_text else "source"
                        duplicate_details[kind] += 1
                        matches = [existing for existing in (by_text, by_source) if existing]
                        if any(existing[0] != metadata[0] for existing in matches):
                            duplicate_details["different_license"] += 1
                        if any(existing[1] != metadata[1] for existing in matches):
                            duplicate_details["different_credit"] += 1
                        continue
                    seen_digests[digest] = metadata
                    seen_sources[source_key_or_reason] = metadata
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
                "duplicate_details": dict(duplicate_details),
                "words": total_words,
                "categories": dict(categories),
                "licenses": dict(licenses),
                "min_words": min_words,
            }
            if holds:
                missing = holds.keys() - held_sources
                if missing:
                    raise ValueError(f"{len(missing)} review hold(s) did not match an eligible paper.")
                metrics["review"] = {
                    "papers": len(held_sources),
                    "records_by_reason": dict(held_records),
                    "sha256": hashlib.sha256(json.dumps(holds, sort_keys=True).encode()).hexdigest(),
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
    parser.add_argument("--review-holds", type=Path, help="JSON mapping of arXiv paper IDs to exclusion reasons")
    args = parser.parse_args()
    if args.min_words < 1:
        parser.error("--min-words must be at least 1")
    try:
        metrics = prepare(args.input, args.output_dir, args.min_words, args.arxiv, holds_path=args.review_holds)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(metrics, sort_keys=True))


if __name__ == "__main__":
    main()
