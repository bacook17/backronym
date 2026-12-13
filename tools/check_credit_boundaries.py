"""Flag possible joined and repeated byline entries in version 316 split credits.

The diagnostic never rewrites a byline. Review the versioned papers individually.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from prepare_corpus import ARXIV_ID, ARXIV_VERSION


def rows(folder):
    seen = set()
    for split in ("train", "validation"):
        path = folder / f"{split}.provenance.jsonl"
        with path.open(encoding="utf-8") as stream:
            for line, record in enumerate(map(json.loads, stream), 1):
                paper = record["source"].removeprefix("https://arxiv.org/abs/")
                key = ARXIV_VERSION.sub("", paper)
                if not ARXIV_ID.fullmatch(paper) or key == paper or key in seen:
                    raise ValueError(f"Expected one version per paper at {split} line {line}.")
                seen.add(key)
                text = record["authors"]
                if not text or re.search(r"[()\[\]:;]", text):
                    continue  # Avoid parsing affiliation or group annotations.
                names = re.split(r"\s*,\s*(?:and )?| and ", text)
                yield paper, split, names


def screen(folder):
    # Count papers, not raw occurrences of a given string within one paper.
    entries, pairs = Counter(), Counter()
    for _, _, names in rows(folder):
        entries.update(set(names))
        pairs.update({(a, b) for a, b in zip(names, names[1:]) if " " in a and " " in b and a != b})
    possible = {}
    for (a, b), count in pairs.items():
        joined = a + " " + b
        if count >= 2 and entries[joined] == 1:
            possible.setdefault(joined, set()).add((a, b))
    for paper, split, names in rows(folder):
        adjacent = list(zip(names, names[1:]))
        for i, name in enumerate(names):
            if name in possible and possible[name].isdisjoint(adjacent):
                yield paper, split, i + 1, "possible_join"
            if i + 2 < len(adjacent) and adjacent[i] == adjacent[i + 2]:
                a, b = adjacent[i]
                if " " in a and " " in b and a != b:
                    yield paper, split, i + 1, "repeated_pair"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="version 316 split directory")
    args = parser.parse_args()
    print(json.dumps(list(screen(args.folder)), indent=2))
