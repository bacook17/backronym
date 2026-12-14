"""Measure local tokenizer compatibility and lengths. No weights, training or downloads."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from v2 import NAMING, PROJECTS, digest, evaluation_projects, naming_rows
from v2_naming import schema_row
from v2_prose import ReviewedProse
from v2_tokens import IGNORE, encode_naming, encode_prose


def summarize(examples):
    lengths = []
    targets = 0
    for example in examples:
        lengths.append(len(example["input_ids"]))
        targets += sum(value != IGNORE for value in example["labels"][1:])
    if not lengths:
        raise ValueError("No examples to measure.")
    lengths.sort()
    return {"examples": len(lengths), "input_tokens": sum(lengths), "predicted_tokens": targets,
            "median": median(lengths),
            "p95": lengths[(95 * len(lengths) - 1) // 100], "max": lengths[-1],
            "over": {str(n): sum(size > n for size in lengths) for n in (512, 1024, 2048, 4096)}}


def measure(tokenizer, rows, corpus=None, *, max_length, disable_thinking, schema_in_text=False):
    result = {"naming_sha256": digest(rows), "max_length": max_length,
              "disable_thinking": disable_thinking}
    if schema_in_text:
        if not disable_thinking:
            raise ValueError("--schema-in-text requires --disable-thinking for the BF16 prompts.")
        rows = [schema_row(row) for row in rows]
        result["schema_in_text_sha256"] = digest(rows)
    result["naming"] = summarize(
        encode_naming(row, tokenizer, max_length=max_length, disable_thinking=disable_thinking,
                      require_verbatim_prompt=schema_in_text) for row in rows)
    if corpus is not None:
        result["prose_fingerprints"] = corpus.report
        for split, texts in (("training", corpus.training_texts), ("validation", corpus.validation_texts)):
            result[split] = summarize(encode_prose(t, tokenizer, max_length=max_length) for t in texts())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tokenizer", type=Path, help="trusted local fast tokenizer directory")
    parser.add_argument("--naming", type=Path, default=NAMING)
    parser.add_argument("--projects", type=Path, default=PROJECTS, help="local projects reserved for evaluation")
    parser.add_argument("--prose", type=Path, help="optional reviewed split directory")
    parser.add_argument("--direct", action="store_true", help="check --prose against the direct arXiv pilot")
    parser.add_argument("--max-length", type=int, required=True, help="reject longer sequences without clipping")
    parser.add_argument("--disable-thinking", action="store_true",
                        help="pass enable_thinking=False to both chat template calls")
    parser.add_argument("--schema-in-text", action="store_true",
                        help="include the full response schema used for BF16 evaluation")
    args = parser.parse_args()
    if args.direct and args.prose is None:
        parser.error("--direct requires --prose.")
    try:
        import transformers
        if not args.tokenizer.is_dir():
            parser.error("Expected a local tokenizer directory.")
        tokenizer = transformers.AutoTokenizer.from_pretrained(
            args.tokenizer.resolve(), local_files_only=True, trust_remote_code=False, use_fast=True,
        )
        if not tokenizer.is_fast:
            parser.error("A fast tokenizer is required to fingerprint the vocabulary.")
        result = measure(tokenizer, naming_rows(args.naming, evaluation_projects(args.projects)),
                         ReviewedProse(args.prose, direct=args.direct) if args.prose else None,
                         max_length=args.max_length, disable_thinking=args.disable_thinking,
                         schema_in_text=args.schema_in_text)
        result["tokenizer"] = {
            "class": type(tokenizer).__name__, "transformers": transformers.__version__,
            "template_sha256": digest(tokenizer.chat_template),
            "backend_sha256": sha256(tokenizer.backend_tokenizer.to_str().encode()).hexdigest(),
        }
    except (ImportError, OSError, RuntimeError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
