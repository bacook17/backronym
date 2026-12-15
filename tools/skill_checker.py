"""Read one batch of assistant-drafted names from standard input."""

from dataclasses import asdict
import json
import sys

from backronym.review import MAX_BYTES, read_batch, review_batch
from backronym.shortlist import session_shortlist
from backronym.types import Request
from backronym.verification import rank_drafts, validate


def check(raw: bytes) -> dict:
    fields = read_batch(raw)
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
