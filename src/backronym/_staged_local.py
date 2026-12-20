"""Serial Qwen3 callbacks for the staged naming pipeline."""

from contextlib import closing
import json
from pathlib import Path

from . import _subword
from ._branches import require_llama
from .astro import LocalModel, chat
from .local_creation import writer_prompt
from .pipeline import STAGED, advance
from .review import read_batch
from .types import Request


_LIMITS = {"expand": 320, "generate": 512, "evaluate": 768}


def _check_model(model):
    if (not model._lora_adapter or model.n_vocab() != 151936
            or model.metadata.get("general.architecture") != "qwen3"):
        raise ValueError("Expected the Qwen3 base with its task adapter.")


def local_reply(task: dict, *, base: Path, adapter: Path) -> dict:
    """Decode one fresh, structured Qwen3 task on CPU with a local LoRA.

    This serial reference uses the same messages, template, JSON structure and
    sampling settings as the comparison. Batched inference can round differently.
    The grammar constrains response format only. Model files must be trusted.
    """
    if not base.is_file() or not adapter.is_file():
        raise ValueError("Supply the local Qwen3 base and adapter GGUF files.")
    system, user = task["messages"]
    prompt = chat(system["content"], user["content"])
    limit = _LIMITS[task["stage"]]
    runtime = require_llama()
    grammar = runtime.LlamaGrammar.from_json_schema(json.dumps(task["schema"]), verbose=False)
    with closing(runtime.Llama(
        model_path=str(base), lora_path=str(adapter), n_ctx=4096, n_batch=512,
        n_threads=2, n_threads_batch=2, n_gpu_layers=0, verbose=False,
    )) as model:
        _check_model(model)
        ids = model.tokenize(prompt.encode(), add_bos=False, special=True)
        if len(ids) + limit > model.n_ctx():
            raise ValueError("The full task exceeds the local context window.")
        choice = model.create_completion(
            prompt=ids, grammar=grammar, max_tokens=limit, temperature=0.4,
            top_p=0.94, seed=42, stop=["<|im_end|>"],
        )["choices"][0]
        if choice["finish_reason"] != "stop":
            raise ValueError("The local model did not finish this stage.")
        return read_batch(choice["text"].encode())


def _writer_input(task):
    """Translate only a complete staged writing task into the trained format."""
    try:
        content = task["messages"][1]["content"]
        fields = read_batch(content.encode())
        request = Request(fields["target"], fields["description"], max_internal=fields["max_internal"])
        terms = fields["optional_vocabulary"]
    except (AttributeError, IndexError, KeyError, TypeError, ValueError) as exc:
        raise ValueError("Supply a staged writing task.") from exc
    if advance(request, STAGED, [{"terms": terms}]) != task:
        raise ValueError("Supply an unmodified staged writing task.")
    return request, writer_prompt(request, tuple(terms))


def guided_writer(*, base: Path, adapter: Path, tokenizer: Path):
    """Build a staged writing callback using the original spelling search.

    Share the fixed token index only. Each request starts a fresh model context.
    The normal V1 stages still validate, assess and rank the returned drafts.
    """
    if not base.is_file() or not adapter.is_file():
        raise ValueError("Supply the local Qwen3 base and adapter GGUF files.")
    pieces = _subword.Pieces.load(tokenizer)

    def write(task):
        request, prompt = _writer_input(task)
        with closing(LocalModel(base, adapter)) as loaded:
            model = loaded.model
            _check_model(model)
            tokens = model.tokenize(prompt.encode(), add_bos=False, special=True)
            if model.detokenize(tokens, special=True) != prompt.encode():
                raise ValueError("The tokenizer changed the writing prompt.")
            return {"names": _subword.generate(model, request, prompt, pieces)}

    return write
