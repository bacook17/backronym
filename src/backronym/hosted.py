"""Explicit, user-funded OpenRouter requests and offline replay of model reviews."""

from collections.abc import Callable, Sequence
from dataclasses import replace
import re

from ._payload import allow_skips, build_payload, previous_titles
from ._transport import HostedError, post_completion
from .align import align, matches_constraints
from .review import _review, read_batch
from .types import Request
from .verification import _text, validate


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
        return read_batch(content.encode("utf-8"))
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise HostedError("The model returned an unreadable batch of names.") from None


def _line(value: object, maximum: int) -> str:
    """Keep model-supplied text on one line and out of terminal controls."""
    if not isinstance(value, str):
        return ""
    line = " ".join(value.split())
    return line[:maximum] if line.isprintable() else ""


def _assess(req: Request, phrase: str, item: object, *, creation: bool = False) -> dict:
    draft = {"phrase": phrase}
    reason = ""
    if isinstance(item, dict):
        reason = _line(item.get("reason"), 500)
        if item.get("faithful") is True and reason:
            draft["faithful"] = True
            for key in ("precision", "clarity", "flair"):
                value = item.get(key)
                # JSON Schema and the browser both accept 4.0 as an integer.
                if type(value) is float and value.is_integer():
                    value = int(value)
                draft[key] = value
        elif item.get("faithful") is False:
            draft["faithful"] = False
    try:
        row = _review(req, draft, 60, allow_skips=creation)
    except ValueError:
        # Preserve spelling feedback on the original if a rating was malformed.
        row = _review(req, {"phrase": phrase}, 60, allow_skips=creation)
        reason = ""
    if row["issues"]:
        issue = row["issues"][0]
        if issue.startswith("Scientific support"):
            reason = "The model did not fully assess this name."
        elif not reason or not issue.startswith("Reviewer flagged"):
            reason = issue
    return {"phrase": phrase, "marked": row["marked"], "score": row["overall"], "reason": reason}


def replay(
    request: Request, reply: dict, *, original: str | None = None, previous: Sequence[str] = (),
) -> dict:
    """Check a decoded model message locally, preserving the researcher's original."""
    req = validate(request)
    rows = reply.get("reviews") if isinstance(reply, dict) else None
    if not isinstance(rows, list) or len(rows) > 50:
        raise HostedError("Expected a list of up to 50 model suggestions.")
    assessment = None
    seen = {title.casefold() for title in previous_titles(previous)}
    if original is not None:
        phrase = _text(original, "Original", 256)
        assessment = _assess(req, phrase, reply.get("original"))
        seen.add(phrase.casefold())

    passed = 0
    creation = allow_skips(req, original)
    distinct = set()
    suggestions = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        raw = item.get("phrase")
        if not isinstance(raw, str) or len(raw) > 256:
            continue
        phrase = _line(raw, 256)
        if not phrase:
            continue
        key = phrase.casefold()
        result = _assess(req, phrase, item, creation=creation)
        # Count every mechanically valid draft before judging fit or removing repeats.
        if result["marked"] is not None and matches_constraints(phrase, req.locks, req.banned):
            passed += 1
            distinct.add(key)
        if result["score"] is not None and key not in seen:
            seen.add(key)
            suggestions.append(result)
    suggestions.sort(key=lambda row: row["score"], reverse=True)
    question = ""
    if not suggestions:
        question = _line(reply.get("question"), 240) or (
            "What should the revised name emphasize?" if original else
            "What are you measuring or building, and how?"
        )
    shortlist = suggestions[:req.limit]
    counts = {
        "returned": len(rows), "passed": passed, "distinct": len(distinct),
        "ranked": len(suggestions), "shown": len(shortlist),
    }
    return {"original": assessment, "suggestions": shortlist, "question": question, "counts": counts}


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
