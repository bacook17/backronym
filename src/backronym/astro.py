"""Local Qwen3 inference for the optional vocabulary and evaluation stages."""

import ctypes
import json
import math
from pathlib import Path

from ._branches import require_llama
from ._payload import _unsafe


def has_control_tokens(text: str) -> bool:
    """Recognize Qwen's chat, reasoning and tool delimiters in untrusted text."""
    return any(marker in text for marker in (
        "<|", "<think>", "</think>", "<tool_call>", "</tool_call>",
        "<tool_response>", "</tool_response>",
    ))


def chat(system: str, user: str) -> str:
    """Qwen3 chat template with thinking disabled."""
    if has_control_tokens(system) or has_control_tokens(user):
        raise ValueError("Remove model control tokens from the project.")
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


_SYSTEM = (
    "You are an astronomer. Can this project name reasonably describe the research? "
    "Answer Yes or No."
)
_FLAIR = "Yes. Flair (0 = dull, 1 = ordinary, 2 = especially memorable): "
_VOCAB = 151936


def _bands(margin: float, stop_loss: float, flair: int) -> dict:
    """Map signals from the reviewer to approximate ranking bands."""
    if (not math.isfinite(margin) or not math.isfinite(stop_loss) or stop_loss < 0
            or type(flair) is not int or not 0 <= flair <= 2):
        raise ValueError("The local reviewer produced invalid scores.")
    if margin <= 0:
        return dict(precision=0, clarity=0, flair=0)
    precision = max(1, min(4, round(margin / 4)))
    clarity = max(0, min(4, round(5 - stop_loss / math.log(5))))
    return dict(precision=precision, clarity=clarity, flair=flair)


class _Reviewer:
    """Read up to three next-token distributions from one sequence per name."""

    def __init__(self, model, brief):
        prompt = chat(_SYSTEM, f"Research: {brief}\nName: ")
        self.prefix, after = prompt.rsplit("<|im_end|>", 1)
        binding = require_llama()
        try:
            import numpy as np
        except (ImportError, OSError, RuntimeError) as exc:
            raise RuntimeError("Install the v2 extra with NumPy for local review.") from exc
        self.np = np
        if not isinstance(model, binding.Llama) or not model.model or not model.ctx:
            raise ValueError("Expected an open local model.")
        if model.metadata.get("general.architecture") != "qwen3" or model.n_vocab() != _VOCAB:
            raise ValueError("Use a Qwen3 base with the matching vocabulary.")
        self.model = model
        self.logits = getattr(binding, "llama_get_logits_ith", None)
        if not callable(self.logits):
            raise RuntimeError("Install the v2 extra for a compatible local reviewer.")
        self.ending = self._tokens('"<|im_end|>' + after)
        self.flair = self._tokens(_FLAIR)
        labels = {}
        for word in ("Yes", "No", "0", "1", "2", '"', "<|im_start|>", "<|im_end|>"):
            ids = self._tokens(word)
            if len(ids) != 1 or ids[0] in labels.values():
                raise ValueError("Expected distinct, single-token Qwen3 labels.")
            labels[word] = ids[0]
        if (labels["<|im_start|>"] != 151644 or labels["<|im_end|>"] != 151645
                or self.ending[:2] != [labels['"'], 151645]):
            raise ValueError("Use the Qwen3 tokenizer for local review.")
        self.yes, self.no = labels["Yes"], labels["No"]
        self.digits = [labels[str(i)] for i in range(3)]

    def _tokens(self, text):
        ids = self.model.tokenize(text.encode(), add_bos=False, special=True)
        if not ids or any(type(i) is not int or not 0 <= i < _VOCAB for i in ids):
            raise ValueError("Invalid local reviewer tokens.")
        return ids

    def _check_length(self, first):
        if first + len(self.ending) + len(self.flair) > self.model.n_ctx():
            raise ValueError("Shorten the brief to leave room for local evaluation.")

    def check_brief(self):
        # Budget the final space and opening quote separately at the BPE boundary.
        # Each validated character needs at most four bytes, including JSON escapes.
        self._check_length(len(self._tokens(self.prefix.rstrip())) + 2 + 4 * 256)

    def _feed(self, ids):
        expected = self.model.n_tokens + len(ids)
        self.model.eval(ids)
        if self.model.n_tokens != expected or not self.model.ctx:
            raise ValueError("Incomplete local evaluation.")
        data = self.logits(self.model.ctx, -1)
        if not isinstance(data, ctypes.POINTER(ctypes.c_float)) or not data:
            raise ValueError("Missing local reviewer logits.")
        # The binding owns the row and can overwrite it on the next eval.
        row = self.np.ctypeslib.as_array(data, shape=(_VOCAB,)).copy()
        if not self.np.isfinite(row).all():
            raise ValueError("The local reviewer produced nonfinite scores.")
        return row

    def review(self, name: str) -> dict:
        if has_control_tokens(name) or _unsafe(name):
            raise ValueError("Remove control characters or model tokens from the name.")
        first = self._tokens(self.prefix + json.dumps(name, ensure_ascii=False)[:-1])
        self._check_length(len(first))
        self.model.reset()
        # How likely is the title to end here? Then compare Yes with No.
        np = self.np
        try:
            with np.errstate(over="raise", invalid="raise", under="ignore"):
                logits = self._feed(first)
                shifted = logits - logits.max()
                loss = float(np.log(np.sum(np.exp(shifted))) - shifted[self.ending[0]])
                logits = self._feed(self.ending)
                margin = float(logits[self.yes] - logits[self.no])
        except FloatingPointError as exc:
            raise ValueError("The local reviewer produced invalid scores.") from exc
        if margin <= 0:
            return _bands(margin, loss, 0)
        scores = self._feed(self.flair)[self.digits]
        return _bands(margin, loss, int(scores.argmax()))


class LocalModel:
    """A local-only decoder. All weights are supplied by the caller."""

    def __init__(self, model: Path, adapter: Path | None):
        if not model.is_file() or (adapter is not None and not adapter.is_file()):
            raise ValueError("Supply existing local GGUF files for the model and adapter.")
        self.model = require_llama().Llama(
            model_path=str(model), lora_path=str(adapter) if adapter is not None else None,
            n_ctx=4096, n_batch=256, n_threads=2, n_threads_batch=2, n_gpu_layers=0, verbose=False,
        )

    def close(self):
        self.model.close()

    def check_brief(self, brief: str) -> None:
        _Reviewer(self.model, brief).check_brief()

    def complete(self, prompt, *, limit, grammar=None, temperature=0.0, seed=42):
        tokens = self.model.tokenize(prompt.encode(), add_bos=False, special=True)
        if len(tokens) + limit > self.model.n_ctx():
            raise ValueError("The project exceeds the local context window. Shorten the brief.")
        constraint = require_llama().LlamaGrammar.from_string(grammar, verbose=False) if grammar else None
        self.model.reset()
        reply = self.model.create_completion(
            prompt=tokens, temperature=temperature, top_p=0.94,
            max_tokens=limit, grammar=constraint, seed=seed, stop=["<|im_end|>"],
        )["choices"][0]
        if reply["finish_reason"] != "stop":
            raise ValueError("The local model did not finish its answer.")
        return reply["text"].strip()

    def expand(self, brief: str) -> tuple[str, ...]:
        """Offer short paraphrases without seeing the acronym."""
        prompt = chat(
            "Pick four astronomy words or short phrases useful for naming this project. "
            "Use familiar scientific equivalents. Do not add new objects or methods. "
            "Return only a comma-separated list.", brief,
        )
        words = self.complete(prompt, limit=64).split(",")
        return tuple(dict.fromkeys(
            term for word in words
            if 0 < len(term := word.strip()) <= 64 and not _unsafe(term) and not has_control_tokens(term)
        ))[:6]

    def evaluate(self, brief: str, names: tuple[str, ...]) -> list[dict]:
        """Evaluate names independently against the original brief, without generated hints."""
        if not names:
            return []
        reviewer = _Reviewer(self.model, brief)
        return [reviewer.review(name) for name in names]
