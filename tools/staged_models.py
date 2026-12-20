"""Experiment with the same six-stage request in each of four model configurations.

All callbacks receive a single V1 task. Use independent contexts for different
tasks. This module has no transport, credentials, retries or disk cache.
"""

from copy import deepcopy
import json
from pathlib import Path

from backronym import Request
# Keep the existing imports available to experiment scripts.
from backronym._staged_local import _writer_input, guided_writer, local_reply
from backronym.pipeline import STAGED, advance, run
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
