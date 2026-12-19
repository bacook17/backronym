"""Advance a creation task or check a supplied batch from standard input."""

from dataclasses import asdict
import json
import sys

from backronym.pipeline import STAGED, advance
from backronym.review import MAX_BYTES, read_batch, review_batch
from backronym.shortlist import session_shortlist
from backronym.types import Request
from backronym.verification import rank_drafts, validate


def _creation(fields: dict) -> dict:
    """Return a task for the assistant, keeping the source brief outside this program."""
    if "target" not in fields or fields.keys() - {"target", "max_internal", "replies"}:
        raise ValueError("Supply only target, optional max_internal and replies for creation.")
    req = Request(fields["target"], "Private project", max_internal=fields.get("max_internal", 1))
    result = advance(req, STAGED, fields["replies"])
    if result["stage"] == "done":
        return {k: result[k] for k in ("stage", "counts", "suggestions")}
    system, user = result["messages"]
    inputs = json.loads(user["content"])
    del inputs["description"]
    # The host adds the actual description as a data field in memory. Do not
    # use string interpolation or pass a manuscript to the local checker.
    return {
        "stage": result["stage"], "instructions": system["content"],
        "fields": inputs, "schema": result["schema"],
    }


def check(raw: bytes) -> dict:
    fields = read_batch(raw)
    if "replies" in fields:
        return _creation(fields)
    if "proposals" in fields:
        return session_shortlist(fields)
    if "reviews" in fields:
        return review_batch(fields)
    allowed = {"target", "candidates", "locks", "banned", "max_internal", "limit"}
    if not {"target", "candidates"} <= fields.keys():
        raise ValueError("Include target and candidates in the JSON object.")
    if fields.keys() - allowed:
        raise ValueError("Use only target, candidates, locks, banned, max_internal and limit.")
    candidates = fields.pop("candidates")
    if not isinstance(candidates, list) or len(candidates) > 50 or any(
        not isinstance(name, str) or not name.strip() or len(name) > 256 for name in candidates
    ):
        raise ValueError("Send up to 50 nonempty names of at most 256 characters each.")

    # No manuscript or project description is needed to verify a spelling.
    request = validate(Request(description="Check supplied names", **fields))
    result = rank_drafts(request, candidates)
    names = []
    for candidate in result.candidates[:request.limit]:
        marked = "".join(
            f"[{letter}]" if i in candidate.positions else letter
            for i, letter in enumerate(candidate.phrase)
        )
        names.append({**asdict(candidate), "marked": marked})
    return {"target": result.target, "candidates": names, "message": result.message}


if __name__ == "__main__":
    try:
        print(json.dumps(check(sys.stdin.buffer.read(MAX_BYTES + 1))))
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
