"""Count shared wording across the reviewed astronomy splits without printing text."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from v2_overlap import words
from v2_prose import ReviewedProse


def excerpts(text, length):
    tokens = words(text)
    for start in range(len(tokens) - length + 1):
        yield " ".join(tokens[start:start + length])


def screen(corpus, length=20):
    """Match within each document. Count both sides of a many-to-many match once."""
    if type(length) is not int or length <= 0:
        raise ValueError("Expected a positive number of words.")
    index = defaultdict(list)
    for row, text in enumerate(corpus.validation_texts()):
        for excerpt in set(excerpts(text, length)):
            index[excerpt].append(row)

    matched_validation = set()
    matched_train = 0
    for text in corpus.training_texts():
        hit = False
        for excerpt in excerpts(text, length):
            if excerpt in index:
                hit = True
                matched_validation.update(index[excerpt])
        matched_train += hit

    return {
        "words": length,
        "splits": {
            key: {**corpus.report[key], "rows_flagged": count}
            for key, count in (("train", matched_train), ("validation", len(matched_validation)))
        },
        "review_needed": bool(matched_train),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prose", type=Path, help="reviewed split directory")
    parser.add_argument("--direct", action="store_true", help="use the direct arXiv pilot")
    parser.add_argument("--words", type=int, choices=(8, 12, 20), default=20,
                        help="minimum consecutive words in common (default: 20)")
    args = parser.parse_args()
    try:
        report = screen(ReviewedProse(args.prose, direct=args.direct), args.words)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError):
        parser.exit(1, "Cannot verify the reviewed prose and its credits.\n")
    print(json.dumps(report, sort_keys=True))
    if report["review_needed"]:
        parser.exit(3)


if __name__ == "__main__":
    main()
