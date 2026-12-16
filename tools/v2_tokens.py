"""Prepare one unpadded causal example at a time, using a caller-supplied tokenizer."""

from collections.abc import Iterable
from hashlib import sha256
import math


IGNORE = -100
_QWEN_FIRST_SPECIAL = 151643
_PREDICTIONS = 64
_WINDOW_SEED = b"backronym-astro-wide-window-v1\0"


def _example(ids: list[int], prefix: list[int], max_length: int) -> dict:
    if not isinstance(ids, list) or any(type(i) is not int or i < 0 for i in ids):
        raise ValueError("Expected a flat list of nonnegative token IDs.")
    if type(max_length) is not int or max_length < 2 or len(ids) > max_length:
        raise ValueError("The complete example must fit within max_length.")
    if ids[:len(prefix)] != prefix:
        raise ValueError("Generation tokens changed at the assistant boundary.")
    if len(ids) <= max(1, len(prefix)):
        raise ValueError("No predictable tokens remain in the example.")
    # Causal models shift labels internally. Preserve the prompt as input only.
    return {"input_ids": ids, "labels": [IGNORE] * len(prefix) + ids[len(prefix):]}


def encode_prose(text: str, tokenizer, *, max_length: int) -> dict:
    """Use the tokenizer's normal document boundaries for a single astronomy passage."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Expected a nonempty astronomy passage.")
    ids = tokenizer.encode(text, add_special_tokens=True, truncation=False)
    return _example(ids, [], max_length)


def encode_qwen_excerpt(text: str, tokenizer, *, source_sha256: str) -> tuple[int, dict]:
    """Select the astronomy continuation window. Return its token offset and unshifted example."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Expected a nonempty astronomy passage.")
    digest = sha256(text.encode("utf-8"))
    if digest.hexdigest() != source_sha256:
        raise ValueError("The passage does not match the recorded source digest.")

    ids = tokenizer.encode(text, add_special_tokens=False, truncation=False)
    if (not isinstance(ids, list) or len(ids) < 2
            or any(type(i) is not int or not 0 <= i < _QWEN_FIRST_SPECIAL for i in ids)):
        raise ValueError("Expected two or more ordinary Qwen3 tokens.")
    # The first token supplies context. Include the last possible starting position.
    starts = max(1, len(ids) - _PREDICTIONS)
    first = int.from_bytes(sha256(_WINDOW_SEED + digest.digest()).digest(), "big") % starts
    width = _PREDICTIONS + 1
    return first, _example(ids[first:first + width], [], width)


def encode_naming(row: dict, tokenizer, *, max_length: int, disable_thinking: bool = False,
                  require_verbatim_prompt: bool = False) -> dict:
    """Learn the assistant answer and its terminator, never the generation prompt."""
    messages = row.get("messages") if isinstance(row, dict) else None
    roles = ("system", "user", "assistant")
    if not isinstance(messages, list) or len(messages) != 3 or not all(
        isinstance(m, dict) and m.get("role") == role
        and isinstance(m.get("content"), str) and m["content"].strip()
        for m, role in zip(messages, roles)
    ):
        raise ValueError("Expected one system, user and assistant message in order.")

    options = {"enable_thinking": False} if disable_thinking else {}
    prompt = tokenizer.apply_chat_template(
        messages[:-1], tokenize=False, add_generation_prompt=True, **options,
    )
    if require_verbatim_prompt and any(m["content"] not in prompt for m in messages[:-1]):
        raise ValueError("Chat template must preserve the full system and user messages.")
    full = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=False, **options,
    )
    if not prompt or not full.startswith(prompt + messages[-1]["content"]):
        raise ValueError("Chat template must preserve the generation prompt followed by the answer.")

    # Chat templates already include special tokens. Tokenizing the two full strings
    # catches merges across the response boundary that a character offset misses.
    prefix = tokenizer.encode(prompt, add_special_tokens=False, truncation=False)
    ids = tokenizer.encode(full, add_special_tokens=False, truncation=False)
    if not prefix:
        raise ValueError("The generation prompt has no tokens.")
    return _example(ids, prefix, max_length)


def validation_metrics(batches: Iterable[tuple[float, list[int]]]) -> dict:
    """Combine (mean loss in nats, labels) per unpadded validation example."""
    tokens = 0
    total = 0.0
    for loss, labels in batches:
        count = sum(token != IGNORE for token in labels[1:])
        if count == 0 or not math.isfinite(loss) or loss < 0:
            raise ValueError("Each example needs predictable tokens and finite nonnegative loss.")
        tokens += count
        total += count * loss
    if not tokens:
        raise ValueError("No validation examples.")
    mean = total / tokens
    return {"tokens": tokens, "loss": mean, "perplexity": math.exp(mean)}
