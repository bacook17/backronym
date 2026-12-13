"""Right-pad independent causal examples from v2_tokens, one batch at a time."""

from collections.abc import Iterable, Iterator
from itertools import islice

if __package__:
    from .v2_tokens import IGNORE
else:
    from v2_tokens import IGNORE


def _validate(row: dict) -> None:
    if not isinstance(row, dict) or row.keys() != {"input_ids", "labels"}:
        raise ValueError("Expected an unpadded example with input_ids and labels.")
    ids, labels = row["input_ids"], row["labels"]
    if not isinstance(ids, list) or not isinstance(labels, list) or len(ids) != len(labels):
        raise ValueError("Expected equally long lists of input IDs and labels.")

    in_prompt = True
    for token, label in zip(ids, labels):
        if type(token) is not int or token < 0 or type(label) is not int:
            raise ValueError("Expected nonnegative integer IDs and integer labels.")
        if in_prompt and label == IGNORE:
            continue
        in_prompt = False
        if label != token:
            raise ValueError("Labels must match the input IDs after any masked prompt.")
    if len(ids) < 2 or in_prompt:
        raise ValueError("Each example needs at least one predictable token.")


def iter_batches(examples: Iterable[dict], *, batch_size: int, pad_token_id: int) -> Iterator[dict]:
    """Preserve order and unshifted labels, including the final partial batch."""
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError("Expected a positive integer batch size.")
    if type(pad_token_id) is not int or pad_token_id < 0:
        raise ValueError("Expected a nonnegative integer pad token ID.")

    rows = iter(examples)
    while group := list(islice(rows, batch_size)):
        for row in group:
            _validate(row)
        width = max(len(row["input_ids"]) for row in group)
        batch = {"input_ids": [], "attention_mask": [], "labels": []}
        for row in group:
            size = len(row["input_ids"])
            padding = width - size
            batch["input_ids"].append(row["input_ids"] + [pad_token_id] * padding)
            batch["attention_mask"].append([1] * size + [0] * padding)
            batch["labels"].append(row["labels"] + [IGNORE] * padding)
        yield batch


def summarize_batches(examples: Iterable[dict], *, batch_size: int, pad_token_id: int) -> dict:
    """Measure padding and targets after the model's per-row causal shift."""
    counts = {"batches": 0, "examples": 0, "input_tokens": 0, "padding_tokens": 0, "predicted_tokens": 0}
    for batch in iter_batches(examples, batch_size=batch_size, pad_token_id=pad_token_id):
        counts["batches"] += 1
        for mask, labels in zip(batch["attention_mask"], batch["labels"]):
            counts["examples"] += 1
            counts["input_tokens"] += sum(mask)
            counts["padding_tokens"] += mask.count(0)
            counts["predicted_tokens"] += sum(label != IGNORE for label in labels[1:])
    if not counts["examples"]:
        raise ValueError("No examples to measure.")
    return counts
