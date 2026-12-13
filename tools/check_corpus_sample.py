#!/usr/bin/env python3
"""Compare a saved arXiv OAI metadata page with a prepared corpus. Report counts only."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from xml.etree import ElementTree as ET

from prepare_corpus import ARXIV_ID, ARXIV_VERSION, http_url, normalized
from split_corpus import read_rows


OAI = "{http://www.openarchives.org/OAI/2.0/}"
ARXIV = "{http://arxiv.org/OAI/arXiv/}"
ARXIV_ABSTRACT = "https://arxiv.org/abs/"

GREEK = "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau upsilon phi chi psi omega".split()
GLYPHS = dict(zip(GREEK, "αβγδεζηθικλμνξοπρστυφχψω", strict=True))
GLYPHS.update(zip((name.capitalize() for name in GREEK), "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ", strict=True))
GLYPHS.update({
    "phi": "ϕ", "varphi": "φ", "AA": "Å", "aa": "å", "deg": "°", "pounds": "£",
})
ACCENTS = {"'": "\u0301", '"': "\u0308", "^": "\u0302", ".": "\u0307", "r": "\u030a", "c": "\u0327"}
ACCENT = (
    r"(?<!\\)\\(?P<mark>['\"^.]|[rc](?![A-Za-z]))\s*"
    r"(?:\{(?P<braced>\\[ij]|[A-Za-z])\}|(?P<bare>\\[ij]|[A-Za-z]))"
)
COMMAND = r"(?<!\\)\\(?P<name>[A-Za-z]+)"


def rendered(text: str) -> str:
    """Apply only the glyph and spacing rules used by this metadata sample."""
    def accent(match):
        return (match["braced"] or match["bare"]).lstrip("\\") + ACCENTS[match["mark"]]

    def glyph(match):
        return GLYPHS.get(match["name"], match[0])

    text = re.sub(r"\{" + ACCENT + r"\}", accent, text)
    text = re.sub(ACCENT, accent, text)
    text = re.sub(r"\{" + COMMAND + r"\}", glyph, text)
    # A control word consumes its delimiter space. An explicit TeX space keeps one.
    text = re.sub(COMMAND + r" ?", glyph, text)
    text = re.sub(r"(?<!\\)\\ ", " ", text)
    return unicodedata.normalize("NFC", text)


def license_key(value: str) -> str:
    parts = http_url(value)
    if not parts or parts.query or parts.fragment:
        raise ValueError("Expected a declared license URL without a query or fragment.")
    return parts._replace(scheme="https", path=parts.path.rstrip("/")).geturl()


def field(row, tag: str) -> str:
    nodes = row.findall(f"{ARXIV}{tag}")
    if len(nodes) != 1 or len(nodes[0]) or not normalized(nodes[0].text):
        raise ValueError(f"Expected one nonempty arXiv {tag} field per OAI record.")
    return normalized(nodes[0].text)


def read_sample(data: bytes) -> tuple[dict, bool]:
    page = ET.fromstring(data).find(f"{OAI}ListRecords")
    if page is None:
        raise ValueError("Expected an OAI ListRecords page.")
    reference = {}
    for record in page.findall(f"{OAI}record"):
        rows = record.findall(f"{OAI}metadata/{ARXIV}arXiv")
        headers = record.findall(f"{OAI}header/{OAI}identifier")
        if len(rows) != 1 or len(headers) != 1:
            raise ValueError("Expected one arXiv metadata entry and header ID per OAI record.")
        row = rows[0]
        paper_id = field(row, "id")
        header_id = headers[0].text
        if (not ARXIV_ID.fullmatch(paper_id) or ARXIV_VERSION.search(paper_id)
                or header_id != f"oai:arXiv.org:{paper_id}"):
            raise ValueError("Invalid or inconsistent arXiv paper ID in OAI page.")
        if paper_id in reference:
            raise ValueError("Duplicate arXiv paper ID in OAI page.")
        reference[paper_id] = (field(row, "abstract"), license_key(field(row, "license")))
    if not reference:
        raise ValueError("Expected a nonempty OAI page.")
    return reference, bool(normalized(page.findtext(f"{OAI}resumptionToken")))


def check_sample(oai_path: Path, corpus_dir: Path, expected_sha: str | None) -> dict:
    data = oai_path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha is not None and digest != expected_sha.lower():
        raise ValueError("OAI page SHA-256 mismatch.")
    reference, has_more = read_sample(data)
    counts = dict(overlap=0, equal_after_whitespace=0, tex_rendering_equivalent=0,
                  unresolved=0, license_differences=0)
    seen = set()
    for passage, credit, source in read_rows(corpus_dir, hashlib.sha256()):
        versioned = credit["source"].removeprefix(ARXIV_ABSTRACT)
        paper_id = source.removeprefix(ARXIV_ABSTRACT)
        if not ARXIV_ID.fullmatch(versioned) or not ARXIV_VERSION.search(versioned):
            raise ValueError("Expected versioned arXiv abstract URLs in the prepared corpus.")
        if paper_id in seen:
            raise ValueError("Duplicate arXiv paper ID in prepared corpus.")
        seen.add(paper_id)
        if paper_id not in reference:
            continue
        abstract, license_url = reference[paper_id]
        text = passage["text"]
        counts["overlap"] += 1
        counts["license_differences"] += license_key(credit["license_url"]) != license_url
        if text == abstract:
            counts["equal_after_whitespace"] += 1
        elif rendered(text) == rendered(abstract):
            counts["tex_rendering_equivalent"] += 1
        else:
            counts["unresolved"] += 1
    if not counts["overlap"]:
        raise ValueError("The OAI page and prepared corpus share no paper IDs.")
    return {"oai_sha256": digest, "oai_records": len(reference), "oai_has_more": has_more, **counts}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oai_xml", type=Path, help="saved OAI page using the arXiv metadata format")
    parser.add_argument("corpus_dir", type=Path, help="prepared arXiv corpus with its provenance file")
    parser.add_argument("--sha256", help="expected SHA-256 of the saved XML bytes")
    args = parser.parse_args()
    try:
        report = check_sample(args.oai_xml, args.corpus_dir, args.sha256)
    except (OSError, ValueError, ET.ParseError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
