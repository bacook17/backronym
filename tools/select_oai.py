#!/usr/bin/env python3
"""Select private astronomy abstracts from a saved arXivRaw page chain."""

import argparse
from calendar import monthrange
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from check_corpus_sample import OAI
from prepare_corpus import ARXIV_ID, ARXIV_VERSION
from select_arxiv import select


RAW = "{http://arxiv.org/OAI/arXivRaw/}"


def one(parent, tag):
    nodes = parent.findall(tag)
    if len(nodes) != 1:
        raise ValueError(f"Expected one {tag} element.")
    return nodes[0]


def scalar(parent, tag):
    node = one(parent, tag)
    if len(node) or not (node.text or "").strip():
        raise ValueError(f"Expected nonempty plain text for {tag}.")
    return node.text


def datestamp(value):
    """Accept only canonical date fields, keeping private response content out of errors."""
    try:
        day = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Invalid OAI date.") from None
    if day.isoformat() != value:
        raise ValueError("Invalid OAI date.")
    return day


def selection(record, seen, start, end):
    header = one(record, OAI + "header")
    stamp = datestamp(scalar(header, OAI + "datestamp"))
    if not start <= stamp <= end:
        raise ValueError("Record datestamp outside requested month.")
    identifier = scalar(header, OAI + "identifier")
    paper = identifier.removeprefix("oai:arXiv.org:")
    if (not ARXIV_ID.fullmatch(paper) or ARXIV_VERSION.search(paper)
            or not identifier.startswith("oai:arXiv.org:") or paper in seen):
        raise ValueError("Invalid or duplicate OAI identifier.")
    seen.add(paper)
    if header.get("status") == "deleted":
        return "deleted"
    if "status" in header.attrib:
        raise ValueError("Unexpected OAI header status.")
    raw = one(one(record, OAI + "metadata"), RAW + "arXivRaw")
    if scalar(raw, RAW + "id") != paper:
        raise ValueError("arXiv metadata and header disagree.")
    versions = raw.findall(RAW + "version")
    if not versions or any(v.get("version") != f"v{i}" for i, v in enumerate(versions, 1)):
        raise ValueError("Missing or inconsistent revision history.")
    row = {"id": paper, "versions": [v.attrib for v in versions]}
    for key in ("title", "authors", "categories", "abstract", "comments", "license"):
        if raw.find(RAW + key) is not None:
            row[key] = scalar(raw, RAW + key)
    if not row.get("title") or not row.get("authors"):
        return "missing_credit"
    return select(row)


def read_page(data, start, end, token):
    if b"<!DOCTYPE" in data or b"\0" in data:
        raise ValueError("Expected XML without a DTD in UTF-8.")
    root = ET.fromstring(data.decode("utf-8"))
    if root.tag != OAI + "OAI-PMH" or root.find(OAI + "error") is not None:
        raise ValueError("Invalid OAI response or service error.")
    request = one(root, OAI + "request")
    if request.text not in ("http://oaipmh.arxiv.org/oai", "https://oaipmh.arxiv.org/oai"):
        raise ValueError("Unexpected OAI provider.")
    if request.get("verb") != "ListRecords":
        raise ValueError("Expected ListRecords.")
    if token is None:
        # arXiv may echo the next cursor date in 'from', even on the first page.
        if (set(request.attrib) != {"verb", "metadataPrefix", "set", "from", "until"}
                or request.get("metadataPrefix") != "arXivRaw" or request.get("set") != "physics:astro-ph"
                or request.get("until") != end.isoformat()
                or not start <= datestamp(request.get("from", "")) <= end):
            raise ValueError("Unexpected initial astronomy query.")
    elif not token or request.attrib != {"verb": "ListRecords", "resumptionToken": token}:
        raise ValueError("Unexpected continuation page.")
    page = one(root, OAI + "ListRecords")
    records = page.findall(OAI + "record")
    if not records:
        raise ValueError("Missing records.")
    cursor = page.find(OAI + "resumptionToken")
    if list(page) != records + ([cursor] if cursor is not None else []) or (cursor is not None and len(cursor)):
        raise ValueError("Unexpected ListRecords content.")
    return records, page.findtext(OAI + "resumptionToken", "").strip(), request.get("from")


def select_month(month, pages, checksums, output):
    start = date.fromisoformat(month + "-01")
    end = start.replace(day=monthrange(start.year, start.month)[1])
    if not pages or len(pages) != len(checksums):
        raise ValueError("Supply one SHA-256 per saved page, in order.")
    seen, skipped, digests = set(), Counter(), []
    token = None
    dest = output.open("x", encoding="utf-8", newline="\n")
    try:
        with dest:
            for path, expected in zip(pages, checksums, strict=True):
                data = path.read_bytes()
                digest = sha256(data).hexdigest()
                if digest != expected.lower():
                    raise ValueError("OAI page SHA-256 mismatch.")
                digests.append(digest)
                records, token, echo = read_page(data, start, end, token)
                if len(digests) == 1:
                    first_from = echo
                for record in records:
                    row = selection(record, seen, start, end)
                    if isinstance(row, str):
                        skipped[row] += 1
                    else:
                        dest.write(json.dumps(row) + "\n")
            if token:
                raise ValueError("Missing continuation page.")
    except (Exception, KeyboardInterrupt):
        output.unlink(missing_ok=True)
        raise
    return {"month": month, "echoed_from": first_from, "pages_sha256": digests,
            "records": len(seen), "selected": len(seen) - sum(skipped.values()),
            "skipped": dict(skipped)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("month", help="requested UTC datestamp month, YYYY-MM")
    parser.add_argument("output", type=Path, help="new private JSONL file")
    parser.add_argument("pages", nargs="+", type=Path)
    parser.add_argument("--sha256", action="append", required=True, help="repeat once per page")
    args = parser.parse_args()
    try:
        report = select_month(args.month, args.pages, args.sha256, args.output)
    except (OSError, ValueError, ET.ParseError) as error:
        parser.exit(1, f"Direct selection failed: {error}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
