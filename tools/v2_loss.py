"""Measure next-token loss on the direct arXiv pilot validation texts, offline."""

import argparse
from contextlib import closing
from hashlib import sha256
from itertools import islice
import json
import math
from pathlib import Path
import sys
from time import monotonic

from v2_prose import ReviewedProse
from v2_tokens import validation_metrics


CONTEXT = 1024
BATCH = 128
THREADS = 2


def check_model(path, expected):
    fingerprint = sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            fingerprint.update(chunk)
    if fingerprint.hexdigest() != expected.lower():
        raise ValueError("Unexpected checkpoint.")
    return fingerprint.hexdigest()


def mean_loss(scores, targets):
    """Negative log likelihood in nats. Work one vocabulary row at a time."""
    import numpy as np

    if scores.ndim != 2 or not targets or scores.shape[0] != len(targets):
        raise ValueError("Missing next-token scores.")
    losses = []
    for logits, target in zip(scores, targets, strict=True):
        if not 0 <= target < len(logits):
            raise ValueError("Invalid token.")
        peak, actual = float(logits.max()), float(logits[target])
        if not np.isfinite(logits).all():
            raise ValueError("Nonfinite score.")
        shifted = logits.astype(np.float64) - peak
        losses.append((peak - actual) + math.log(np.exp(shifted).sum()))
    return math.fsum(losses) / len(losses)


def evaluate(model, prose, limit=None, *, progress=None):
    available = prose.report["validation"]["rows"]
    count = available if limit is None else limit
    if type(count) is not int or not 1 <= count <= available:
        raise ValueError("Invalid validation count.")
    token_digest = sha256()
    lengths = []

    def documents():
        texts = prose.validation_texts()
        if count < available:
            texts = islice(texts, count)
        for index, text in enumerate(texts, 1):
            if index > count:
                raise ValueError("Unexpected validation row.")
            ids = model.tokenize(text.encode("utf-8"), add_bos=False, special=False)
            if not 2 <= len(ids) <= model.n_ctx():
                raise ValueError("Cannot evaluate complete passage.")
            if any(type(t) is not int or not 0 <= t < model.n_vocab() for t in ids):
                raise ValueError("Invalid token ID.")
            lengths.append(len(ids))
            token_digest.update(json.dumps(ids, separators=(",", ":")).encode("ascii") + b"\n")
            model.reset()
            model.eval(ids[:-1])
            if model.n_tokens != len(ids) - 1:
                raise ValueError("Incomplete evaluation.")
            loss = mean_loss(model.scores[:model.n_tokens], ids[1:])
            if progress:
                progress(index, count)
            yield loss, ids

    metrics = validation_metrics(documents())
    if len(lengths) != count or metrics["tokens"] != sum(lengths) - count:
        raise ValueError("Incomplete validation partition.")
    return {**metrics, "passages": count, "available": available,
            "longest": max(lengths), "input_tokens": sum(lengths),
            "token_sequences_sha256": token_digest.hexdigest(),
            "validation_sha256": prose.report["validation"]["sha256"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="trusted local GGUF")
    parser.add_argument("splits", type=Path, help="direct pilot splits with credits")
    parser.add_argument("--sha256", required=True, help="trusted checkpoint SHA-256, checked before load")
    parser.add_argument("--limit", type=int, help="diagnostic prefix of the validation partition")
    args = parser.parse_args()
    try:
        checkpoint = check_model(args.model, args.sha256)
        prose = ReviewedProse(args.splits, direct=True)
        import llama_cpp
        import numpy as np
        settings = dict(n_ctx=CONTEXT, n_batch=BATCH, n_ubatch=BATCH, n_threads=THREADS,
                        n_threads_batch=THREADS, n_gpu_layers=0, logits_all=True)
        start = monotonic()
        with closing(llama_cpp.Llama(model_path=str(args.model.resolve()), verbose=False, **settings)) as model:
            result = evaluate(model, prose, args.limit,
                              progress=lambda i, n: print(f"Passage {i}/{n}", file=sys.stderr, flush=True))
        result.update(seconds=monotonic() - start, checkpoint_sha256=checkpoint, llama_cpp=llama_cpp.__version__, numpy=np.__version__,
                      settings=settings, add_bos=False, special=False)
    except (OSError, ImportError, ValueError, TypeError, RuntimeError, OverflowError) as error:
        parser.exit(1, f"Validation failed ({type(error).__name__}). Check the GGUF, splits and local runtime.\n")
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
