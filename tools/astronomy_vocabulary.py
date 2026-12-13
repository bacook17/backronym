"""Retrieve short terminology from a local training split. No model or network."""

import argparse
from collections import Counter
from hashlib import sha256
import heapq
import json
from pathlib import Path
import re

from backronym.align import matches_constraints
from backronym.types import Request
from backronym.verification import validate


# Only contiguous words, never stitch across punctuation or removed words.
RUN = re.compile(r"\b[A-Za-z]{3,}(?:[ -][A-Za-z]{3,})*\b")
STOP = set("""
the and for were are was with that this from which these those they have has
had not its our their into one two than both each more most over out between
such can may but all only any how will would about other also when show find
using use used uses based new first present provide measure measured measures
measurements study studies results observed observations data sample analysis
through well determine infer detect images image investigate project estimates
estimate method within previous different large high low properties some
found paper total compared expected possible significant similar suggest
""".split())


def phrases(text):
    for group in RUN.findall(text.lower()):
        tail = []
        for term in group.replace("-", " ").split():
            if term in STOP:
                tail.clear()
                continue
            tail = tail[-2:] + [term]
            for start in range(len(tail)):
                yield " ".join(tail[start:])


def training_rows(split):
    """Reject the pre-split corpus and mismatched attribution files."""
    metrics = json.loads((split / "metrics.json").read_text(encoding="utf-8"))
    count = metrics["train"]["rows"]
    if type(count) is not int or count < 1 or "validation" not in metrics:
        raise ValueError("Expected metrics from tools/split_corpus.py.")
    with (split / "train.jsonl").open(encoding="utf-8") as texts, (
        split / "train.provenance.jsonl"
    ).open(encoding="utf-8") as credits:
        seen = 0
        for seen, (raw, source) in enumerate(zip(texts, credits, strict=True), 1):
            text = json.loads(raw)["text"]
            credit = json.loads(source)
            if (credit["split_line"] != seen
                    or credit["sha256"] != sha256(text.encode("utf-8")).hexdigest()):
                raise ValueError(f"Attribution mismatch on training line {seen}.")
            yield seen, text
        if seen != count:
            raise ValueError("Training row count differs from split metrics.")


def collect(split, requests, size=120):
    """Rank by distinct overlapping words plus bonuses for matching longer phrases."""
    topics = [set(phrases(q.description)) for q in requests]
    acronyms = [{w.lower() for w in re.findall(r"\b[A-Z]{3,}\b", q.description)} for q in requests]
    heaps = [[] for q in requests]
    # A quick word screen keeps full phrase extraction local to potential matches.
    words = {w for topic in topics for w in topic if " " not in w}
    pattern = re.compile(r"\b(?:" + "|".join(sorted(words)) + r")\b", re.I)
    for line, text in training_rows(split):
        if not words or not pattern.search(text):
            continue
        terms = set(phrases(text))
        for topic, acr, heap in zip(topics, acronyms, heaps):
            common = topic & terms
            if not common:
                continue
            score = sum((t.count(" ") + 1)**2 for t in common) + 5 * len(acr & common)
            hit = (score, -line, text)
            if len(heap) < size:
                heapq.heappush(heap, hit)
            elif hit > heap[0]:
                heapq.heapreplace(heap, hit)
    return heaps


def vocabulary(req, hits, limit=8, minimum=4, *, broad=False):
    """Count abstracts, not term repetitions. Retain local line references for review."""
    counts = Counter()
    sources = {}
    for _, index, text in sorted(hits, reverse=True):
        for phrase in set(phrases(text)):
            counts[phrase] += 1
            sources.setdefault(phrase, []).append(-index)
    topic = set(phrases(req.description))
    acronyms = {w.lower() for w in re.findall(r"\b[A-Z]{3,}\b",req.description)}
    def stem(word):
        if word.endswith("ies"):
            return word[:-3] + "y"
        return word.removesuffix("s")
    anchors = {stem(w) for w in topic if " " not in w}
    choices = []
    for term, support in counts.items():
        if support < minimum or term in topic or not matches_constraints(term, (), req.banned):
            continue
        words = term.split()
        if len(set(words)) != len(words):
            continue
        overlap = sum(stem(w) in anchors for w in words)
        expands = "".join(w[0] for w in words) in acronyms
        if not broad and not expands and (not overlap or len(words) == 1):
            continue
        # Prefer recurring terminology close to several original words.
        score = support * (1, 4, 7)[len(words) - 1]
        if not broad:
            score *= 8 if expands else overlap**2
        choices.append((-score, term))
    selected = []
    for _, term in sorted(choices):
        if any(f" {term} " in f" {other} " or f" {other} " in f" {term} " for other in selected):
            continue
        selected.append(term)
        if len(selected) == limit:
            break
    return {term: sorted(sources[term]) for term in selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=Path, required=True, help="reviewed local split directory")
    parser.add_argument("--briefs", type=Path, required=True)
    parser.add_argument("--broad", action="store_true", help="include looser associations")
    parser.add_argument("--audit", action="store_true", help="show supporting train.jsonl line numbers")
    args = parser.parse_args()
    try:
        rows = json.loads(args.briefs.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not rows:
            raise ValueError("Provide a nonempty list of requests.")
        requests = [validate(Request(**row)) for row in rows]
        if len({q.target for q in requests}) != len(requests):
            raise ValueError("Provide distinct targets.")
        hits = collect(args.split, requests)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.error(f"Check the briefs and split from tools/split_corpus.py ({exc}).")
    output = {}
    for req, pool in zip(requests, hits):
        evidence = vocabulary(req, pool, 18 if args.broad else 8, broad=args.broad)
        output[req.target] = evidence if args.audit else list(evidence)
    print(json.dumps(output))


if __name__ == "__main__":
    main()
