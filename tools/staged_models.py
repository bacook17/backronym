"""Experiment with the same six-stage request in each of four model configurations.

All callbacks receive a single V1 task. Use independent contexts for different
tasks. This module has no transport, credentials, retries or disk cache.
"""

from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path

from backronym import Request
from backronym import _subword
from backronym._branches import require_llama
from backronym.astro import LocalModel, chat
from backronym.local_creation import writer_prompt
from backronym.pipeline import STAGED, advance, run
from backronym.review import read_batch
from backronym.types import HostedError


def _snapshot(reply):
    """A deeply nested JSON reply can exceed the copy stack before validation."""
    try:
        return deepcopy(reply)
    except RecursionError:
        return None


def _attempt(request, first_task, vocabulary, draft, assess):
    """Validate each reply before advancing. Keep the valid prefix on failure."""
    replies = []
    task = first_task
    while task["stage"] != "done":
        stage = task["stage"]
        if stage == "expand":
            reply = vocabulary
        else:
            respond = draft if stage == "generate" else assess
            reply = respond(deepcopy(task))
        answer = _snapshot(reply)
        if answer is None:
            break
        try:
            task = advance(request, STAGED, [*replies, answer])
        except (ValueError, HostedError):
            break
        replies.append(answer)
    else:
        return {"failed": None, "replies": replies, "result": task}
    return {"failed": stage, "replies": replies, "result": None}


def compare(request: Request, *, frontier, astronomy, writer) -> dict:
    """Compare four first attempts on a single project, with up to ten calls.

    Provide offline or recorded responses. Return None for a recorded failure.
    Callback exceptions, including cancellation, stop the entire comparison.
    Only identical vocabulary work is shared, within this one comparison.
    Capture raw replies in the callbacks if needed, including malformed ones.
    """
    if not all(callable(fn) for fn in (frontier, astronomy, writer)):
        raise TypeError("Supply a callback for each model.")
    first = advance(request, STAGED, [])
    reference = _snapshot(frontier(deepcopy(first)))
    local = _snapshot(astronomy(deepcopy(first)))
    return {
        "frontier": _attempt(request, first, reference, frontier, frontier),
        "astronomy": _attempt(request, first, local, frontier, astronomy),
        "naming": _attempt(request, first, reference, writer, frontier),
        "offline": _attempt(request, first, local, writer, astronomy),
    }


def compare_writers(request: Request, *, astronomy, previous, updated) -> dict:
    """Compare two writers on one brief with the same vocabulary and reviewer.

    Use independent offline callbacks or replay recorded responses. A failed
    expansion stops both paths. An identical review task within this request
    keeps its first reply, including a recorded failure. No cross-project cache.
    """
    if not all(callable(fn) for fn in (astronomy, previous, updated)):
        raise TypeError("Supply the astronomy callback and both writers.")
    first = advance(request, STAGED, [])
    terms = _snapshot(astronomy(deepcopy(first)))
    assessments = {}

    def assess(task):
        # Compare the full request, including the order of the numbered titles.
        # Snapshot before the next callback can change a shared reply buffer.
        key = json.dumps(task, ensure_ascii=False, sort_keys=True)
        if key not in assessments:
            assessments[key] = _snapshot(astronomy(task))
        return assessments[key]

    return {
        "previous": _attempt(request, first, terms, previous, assess),
        "updated": _attempt(request, first, terms, updated, assess),
    }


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
    """Build a local writing callback for compare() using the original spelling search.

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


def offline(request: Request, *, base: Path, astronomy: Path, writer: Path,
            writer_tokenizer: Path | None = None) -> dict:
    """Run once locally. Supply the pinned writer tokenizer to opt into spelling guidance."""
    if not all(path.is_file() for path in (base, astronomy, writer)):
        raise ValueError("Supply the base, astronomy adapter and writing adapter before starting.")
    guided = None
    if writer_tokenizer is not None:
        guided = guided_writer(base=base, adapter=writer, tokenizer=writer_tokenizer)

    def respond(task):
        if task["stage"] == "generate" and guided is not None:
            return guided(task)
        adapter = writer if task["stage"] == "generate" else astronomy
        return local_reply(task, base=base, adapter=adapter)

    return run(request, variant=STAGED, respond=respond)
