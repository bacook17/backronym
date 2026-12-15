"""Local Qwen3 inference for the optional vocabulary and evaluation stages."""

import re
from pathlib import Path

from ._payload import _unsafe


def chat(system: str, user: str) -> str:
    """Qwen3 chat template with thinking disabled."""
    if "<|" in user:
        raise ValueError("Remove model control tokens from the project.")
    return (
        f"<|im_start|>system\n{system}<|im_end|>\n"
        f"<|im_start|>user\n{user}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def _review_prompt(brief: str, name: str) -> str:
    return chat(
        "You are an astronomer. Can this project name reasonably describe the research? "
        "Answer Yes or No.", f"Research: {brief}\nName: {name}",
    )


# Ask about science first. The decoder can finish with No. If it chooses Yes,
# supply the rating labels so a small model only needs to choose each number.
_REVIEW = (
    'root ::= "No" | "Yes. Precision " [1-4] "/4, clarity " [0-4] "/4, flair " [0-2] "/2"'
)
_REVIEW_TOKENS = 48


class LocalModel:
    """A local-only decoder. All weights are supplied by the caller."""

    def __init__(self, model: Path, adapter: Path | None):
        if not model.is_file() or (adapter is not None and not adapter.is_file()):
            raise ValueError("Supply existing local GGUF files for the model and adapter.")
        try:
            from llama_cpp import Llama
        except (ImportError, OSError) as exc:
            raise RuntimeError("Install the local extra to use a GGUF model.") from exc
        self.model = Llama(
            model_path=str(model), lora_path=str(adapter) if adapter is not None else None,
            n_ctx=4096, n_batch=256, n_threads=2, n_threads_batch=2, n_gpu_layers=0, verbose=False,
        )

    def close(self):
        self.model.close()

    def check_brief(self, brief: str) -> None:
        # One name per review. Allow four UTF-8 bytes per character with byte fallback.
        template = _review_prompt(brief, "")
        tokens = self.model.tokenize(template.encode(), add_bos=False, special=True)
        if len(tokens) + 4 * 256 + _REVIEW_TOKENS > self.model.n_ctx():
            raise ValueError("Shorten the brief to leave room for local evaluation.")

    def complete(self, prompt, *, limit, grammar=None, temperature=0.0, seed=42):
        from llama_cpp import LlamaGrammar
        tokens = self.model.tokenize(prompt.encode(), add_bos=False, special=True)
        if len(tokens) + limit > self.model.n_ctx():
            raise ValueError("The project exceeds the local context window. Shorten the brief.")
        constraint = LlamaGrammar.from_string(grammar, verbose=False) if grammar else None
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
            if 0 < len(term := word.strip()) <= 64 and not _unsafe(term) and "<|" not in term
        ))[:6]

    def evaluate(self, brief: str, names: tuple[str, ...]) -> list[dict]:
        """Evaluate each name against the original brief. Never use the generated hints as evidence."""
        grades = []
        for name in names:
            reply = self.complete(_review_prompt(brief, name), grammar=_REVIEW, limit=_REVIEW_TOKENS)
            if reply == "No":
                grades.append(dict(precision=0, clarity=0, flair=0))
                continue
            rating = re.fullmatch(
                r"Yes\. Precision ([1-4])/4, clarity ([0-4])/4, flair ([0-2])/2", reply,
            )
            if rating is None:
                raise ValueError("Could not read a local model evaluation.")
            precision, clarity, flair = map(int, rating.groups())
            grades.append(dict(precision=precision, clarity=clarity, flair=flair))
        return grades
