"""Screen private project wording against astronomy prose and naming examples offline."""

import argparse
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
import json
from pathlib import Path
import re
import unicodedata

from v2 import NAMING, PROJECTS, digest, evaluation_projects, load, naming_rows, prompts
from v2_prose import ReviewedProse


WINDOW = 8


def words(text):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


def draft_overlap(drafts: list[str], sources: Iterable[str]) -> dict:
    """Count each saved draft by its longest word run in any one source."""
    if (not isinstance(drafts, list) or not isinstance(sources, Iterable)
            or isinstance(sources, (str, bytes, Mapping))):
        raise ValueError("Supply a list of drafts and a separate collection of source texts.")

    def tokens(text):
        if not isinstance(text, str) or not (parts := words(text)):
            raise ValueError("Each draft and source must contain words.")
        return parts

    positions = defaultdict(list)
    sizes = []
    for i, draft in enumerate(drafts):
        parts = tokens(draft)
        sizes.append(len(parts))
        for j, word in enumerate(parts):
            positions[word].append((i, j))

    longest = [0] * len(drafts)
    count = 0
    for count, source in enumerate(sources, 1):
        # A run must advance one position in both the draft and this document.
        # Only matches ending at the previous source word can continue.
        previous = {}
        for word in tokens(source):
            current = {}
            for i, j in positions.get(word, ()):
                length = 1 + previous.get((i, j - 1), 0)
                current[i, j] = length
                longest[i] = max(longest[i], length)
            previous = current
    if not count:
        raise ValueError("Supply at least one source text.")
    return {
        "drafts": len(drafts),
        "sources": count,
        "contained": sum(n == size for n, size in zip(longest, sizes)),
        "longest_words": dict(Counter(str(n) for n in longest)),
    }


def phrases(projects):
    """Index eight-word excerpts, whole shorter briefs and full original titles."""
    index = defaultdict(list)
    for i, project in enumerate(projects):
        for field in ("description", "original"):
            if field not in project:
                continue
            tokens = words(project[field])
            if not tokens:
                raise ValueError("Cannot screen an empty project field.")
            size = min(WINDOW, len(tokens)) if field == "description" else len(tokens)
            for start in range(len(tokens) - size + 1):
                span = tokens[start:start + size]
                index[span[0]].append((span, i, field))
    return index


def scan(index, rows):
    """Count each project and source row once, without reporting their identity."""
    seen = set()
    matched = 0
    total = 0
    for fields in rows:
        total += 1
        hit = False
        for text in fields:
            tokens = words(text)
            for start, first in enumerate(tokens):
                for span, project, field in index.get(first, ()):
                    if tokens[start:start + len(span)] == span:
                        hit = True
                        seen.add((project, field))
        matched += hit
    return {"rows": total, "rows_flagged": matched,
            "briefs_matched": sum(field == "description" for _, field in seen),
            "originals_matched": sum(field == "original" for _, field in seen)}


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def naming_texts(rows):
    for row in rows:
        # The project and reply are structured JSON. Exclude the shared system
        # instructions and never form text spans across field boundaries.
        yield [text for message in row["messages"][1:]
               for text in strings(json.loads(message["content"]))]


def pair_fields(pairs):
    """Index each shared brief once and both alternative titles independently."""
    if not isinstance(pairs, list) or not pairs:
        raise ValueError("Expected a nonempty list of title pairs.")
    fields = []
    for pair in pairs:
        if not isinstance(pair, dict) or pair.keys() != {"description", "titles"}:
            raise ValueError("Expected a description and titles only.")
        titles = pair["titles"]
        if (not isinstance(pair["description"], str)
                or not isinstance(titles, list) or len(titles) != 2
                or not all(isinstance(t, str) for t in titles) or words(titles[0]) == words(titles[1])):
            raise ValueError("Expected a brief and two distinct titles.")
        fields.append({"description": pair["description"]})
        fields.extend({"original": title} for title in titles)
    return fields


def screen(projects, rows, corpus, *, pairs=None):
    extra = pair_fields(pairs) if pairs is not None else []
    index = phrases([*projects, *extra])
    results = {"naming": scan(index, naming_texts(rows)),
               "train": scan(index, ([t] for t in corpus.training_texts())),
               "validation": scan(index, ([t] for t in corpus.validation_texts()))}
    return {"suite_sha256": prompts(projects)["suite_sha256"], "projects": len(projects),
            **({"pairs": len(pairs), "pairs_sha256": digest(pairs)} if pairs is not None else {}),
            "brief_window": WINDOW, "naming_sha256": digest(rows),
            "prose_sha256": {k: v["sha256"] for k, v in corpus.report.items()},
            "results": results, "review_needed": any(r["rows_flagged"] for r in results.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prose", type=Path, help="reviewed split directory")
    parser.add_argument("--direct", action="store_true", help="use the separate direct arXiv pilot")
    parser.add_argument("--projects", type=Path, default=PROJECTS)
    parser.add_argument("--naming", type=Path, default=NAMING)
    parser.add_argument("--pairs", type=Path, help="additional development briefs with two titles each")
    args = parser.parse_args()
    try:
        projects = evaluation_projects(args.projects)
        rows = naming_rows(args.naming, projects)
        pairs = load(args.pairs) if args.pairs is not None else None
        if args.pairs is not None and pairs is None:
            raise ValueError("Expected title pairs.")
        result = screen(projects, rows, ReviewedProse(args.prose, direct=args.direct), pairs=pairs)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError):
        parser.exit(1, "Cannot screen inputs. Verify projects, teaching examples and prose fingerprints.\n")
    print(json.dumps(result, sort_keys=True))
    if result["review_needed"]:
        parser.exit(3)


if __name__ == "__main__":
    main()
