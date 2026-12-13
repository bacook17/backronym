#!/usr/bin/env python3
"""Check the reviewed astronomy splits offline. No training or text export."""

import argparse
from collections import Counter
from collections.abc import Iterator
from hashlib import sha256
from itertools import zip_longest
import json
from pathlib import Path

from prepare_corpus import passage_from
from split_corpus import SPLITS, read_object, text_fingerprint


DOCS = Path(__file__).resolve().parents[1] / "docs"
REVIEW = DOCS / "arxiv-v316-editorial-review.json"
DIRECT_PILOT = DOCS / "arxiv-direct-pilot.json"


def _pairs(directory, split):
    texts = directory / f"{split}.jsonl"
    credits = directory / f"{split}.provenance.jsonl"
    with texts.open("rb") as passages, credits.open("rb") as provenance:
        for line, (raw, record) in enumerate(zip_longest(passages, provenance), 1):
            if raw is None or record is None:
                raise ValueError(f"{split} line {line} has unpaired text or provenance.")
            yield line, raw, record


class ReviewedProse:
    """Verify both partitions before exposing either one. Keep only row digests."""

    def __init__(self, directory: Path, *, direct: bool = False):
        self._directory = directory.resolve()
        manifest, prefix = (DIRECT_PILOT, "splits") if direct else (REVIEW, "candidate3-splits")
        review = json.loads(manifest.read_text(encoding="utf-8"))
        self._rows = {}
        self.report = {}
        train_sources, train_texts = set(), set()
        for split in SPLITS:
            fingerprints = []
            passages, credits = sha256(), sha256()
            words = 0
            licenses = Counter()
            for line, raw, record in _pairs(self._directory, split):
                passages.update(raw)
                credits.update(record)
                row = read_object(raw, f"{split}.jsonl", line)
                credit = read_object(record, f"{split}.provenance.jsonl", line)
                text, expected, source = passage_from({**credit, **row}, min_words=40, arxiv=False)
                # Reconstruct normalized text, digest, word count and credit with
                # the same policy used at ingestion, including CC BY attribution.
                if (not text or row != {"text": text} or credit.get("split_line") != line
                        or any(credit.get(k) != v for k, v in expected.items())):
                    raise ValueError(f"Invalid {split} text or provenance on line {line}.")
                key = text_fingerprint(text)
                if split == "train":
                    train_sources.add(source)
                    train_texts.add(key)
                elif source in train_sources or key in train_texts:
                    raise ValueError(f"Training overlap on validation line {line}.")
                words += expected["words"]
                licenses[expected["license"]] += 1
                fingerprints.append((sha256(raw).digest(), sha256(record).digest()))

            for suffix, digest in ((".jsonl", passages), (".provenance.jsonl", credits)):
                name = f"{split}{suffix}"
                if digest.hexdigest() != review["output_sha256"][f"{prefix}/{name}"]:
                    raise ValueError(f"{name} differs from the reviewed SHA-256.")
            counts = review["splits"][split]
            if not fingerprints or (len(fingerprints), words) != (counts["new_rows"], counts["new_words"]):
                raise ValueError(f"{split} totals differ from the review.")
            self._rows[split] = fingerprints
            self.report[split] = {
                "rows": len(fingerprints), "words": words, "licenses": dict(licenses),
                "sha256": passages.hexdigest(), "provenance_sha256": credits.hexdigest(),
            }

    def _texts(self, split: str) -> Iterator[str]:
        # Recheck each pair on every pass, including after a file replacement.
        for (_, raw, record), expected in zip(_pairs(self._directory, split), self._rows[split], strict=True):
            if (sha256(raw).digest(), sha256(record).digest()) != expected:
                raise ValueError(f"{split} data changed after verification.")
            yield json.loads(raw)["text"]

    def training_texts(self) -> Iterator[str]:
        """Yield only the training candidate, in original split order."""
        return self._texts("train")

    def validation_texts(self) -> Iterator[str]:
        """Yield the held-out passages for evaluation only."""
        return self._texts("validation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="path to the private split directory")
    parser.add_argument("--direct", action="store_true", help="check the direct arXiv pilot (default: candidate3)")
    args = parser.parse_args()
    try:
        corpus = ReviewedProse(args.directory, direct=args.direct)
    except (ValueError, OSError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    print(json.dumps(corpus.report, sort_keys=True))


if __name__ == "__main__":
    main()
