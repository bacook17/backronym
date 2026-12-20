"""Explicit, user-funded OpenRouter requests and offline replay of model reviews."""

from collections.abc import Callable, Sequence
from dataclasses import replace
import re

from ._payload import _serialize, build_payload, previous_titles
from ._replay import replay
from ._transport import HostedError, post_completion, reject_key_echo
from .align import align
from .review import read_batch
from .types import Request
from .verification import validate


def preview(
    request: Request, *, model: str, original: str | None = None, previous: Sequence[str] = (),
) -> str:
    """Build the exact request body locally. No key or network access is needed."""
    return build_payload(request, model, original, previous=previous)


def _completion(response: dict) -> dict:
    try:
        choice = response["choices"][0]
        finish = choice.get("finish_reason")
        if finish == "length":
            raise HostedError("The model reached its output limit. Try a shorter brief.")
        if finish == "content_filter" or choice["message"].get("refusal"):
            raise HostedError("The provider declined this request.")
        if finish != "stop":
            raise HostedError("The model did not finish its reply.")
        content = choice["message"]["content"].strip()
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, re.I | re.S)
        if fenced:
            content = fenced[1]
        reply = read_batch(content.encode("utf-8"))
        # Unicode escapes in the message can hide text from the outer envelope check.
        reject_key_echo(reply)
        return reply
    except (AttributeError, IndexError, KeyError, RecursionError, TypeError, ValueError):
        raise HostedError("The model returned an unreadable batch of names.") from None


def run(
    request: Request, *, model: str, confirm: Callable[[str], bool], original: str | None = None,
    recheck: Callable[[int], bool] | None = None, previous: Sequence[str] = (),
) -> dict:
    """Ask for approval of this exact preview before making a single paid request."""
    # Freeze even mutable lists supplied by callers before giving control away.
    titles = previous_titles(previous)
    body = preview(request, model=model, original=original, previous=titles)
    req = validate(request)
    if confirm(body) is not True:
        raise HostedError("Cancelled. No request was sent.")
    reply = _completion(post_completion(body.encode("utf-8")))
    result = replay(req, reply, original=original, previous=titles)
    if recheck is None or result["suggestions"] or req.max_internal is None:
        return result

    # A near miss can be salvaged locally without changing locks or paying twice.
    # Test each eligible draft, including those below the shortlist cutoff.
    needed = []
    for item in reply["reviews"]:
        trial = replay(
            replace(req, max_internal=None), {"reviews": [item]}, original=original, previous=titles,
        )
        if trial["suggestions"]:
            phrase = trial["suggestions"][0]["phrase"]
            match = align(req.target, phrase, fewest_internal=True)
            if match:
                needed.append(max(1, match.internal))
    if needed and recheck(min(needed)) is True:
        relaxed = replay(
            replace(req, max_internal=min(needed)), reply, original=original, previous=titles,
        )
        # Preserve the first pass for comparisons even when a local recheck succeeds.
        relaxed["recheck_counts"] = relaxed["counts"]
        relaxed["counts"] = result["counts"]
        return relaxed
    return result


def _stage_payload(model: str, task: dict) -> str:
    response_format = {
        "type": "json_schema",
        "json_schema": {"name": "backronym", "strict": True, "schema": task["schema"]},
    }
    return _serialize(model, task["messages"], response_format)


def preview_pipeline(request: Request, *, model: str, variant: str) -> str:
    """Return the first exact payload. Later ones depend on earlier answers."""
    from . import pipeline

    # Check the selected writer's fixed overhead before any charge.
    # Terms and titles are checked again when their size is known.
    minimum = [] if variant == pipeline.DIRECT else [{"terms": []}]
    _stage_payload(model, pipeline.advance(request, variant, minimum))
    return _stage_payload(model, pipeline.advance(request, variant, []))


def run_pipeline(
    request: Request, *, model: str, variant: str, confirm: Callable[[str, str], bool],
) -> dict:
    """Run one creation attempt with explicit approval of each exact OpenRouter request.

    confirm receives the stage name and the complete serialized payload before each
    potential charge. A refusal stops future work. The single-request run() and its
    review, previous-title and local recheck behavior are unchanged.
    """
    from . import pipeline

    preview_pipeline(request, model=model, variant=variant)

    def respond(task: dict) -> dict:
        body = _stage_payload(model, task)
        if confirm(task["stage"], body) is not True:
            raise HostedError("Cancelled before sending this stage. Earlier requests may be billed.")
        return _completion(post_completion(body.encode("utf-8")))

    result = pipeline.run(request, variant=variant, respond=respond)
    # Only the experiment needs the unranked pool, which may include rejected names.
    return {k: v for k, v in result.items() if k not in ("valid", "stage")}
