"""Compare drafts using exact spelling costs and explicitly supplied judgments.

Run with python -m backronym.review < reviews.json. No model is called here.
"""

import json
import sys

from .align import align, matches_constraints
from .types import Request
from .verification import _text, validate


MAX_BYTES = 65536


def _unique_keys(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Use each JSON field only once.")
        fields[key] = value
    return fields


def read_batch(raw: bytes) -> dict:
    """Shared input boundary for the Skill checker and review command."""
    if len(raw) > MAX_BYTES:
        raise ValueError("Send a smaller batch (at most 64 KiB).")
    try:
        fields = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError) as exc:
        raise ValueError("Expected one UTF-8 JSON object.") from exc
    if not isinstance(fields, dict):
        raise ValueError("Expected one UTF-8 JSON object.")
    return fields


def _points(value: int, field: str, maximum: int) -> int:
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f"{field} must be an integer from 0 to {maximum}.")
    return value


def _review(req: Request, draft: dict, weight: int, *, allow_skips: bool = False) -> dict:
    if not isinstance(draft, dict) or "phrase" not in draft:
        raise ValueError("Each review needs a phrase.")
    phrase = _text(draft["phrase"], "Phrase", 256)
    faithful = draft.get("faithful")
    if faithful is not None and type(faithful) is not bool:
        raise ValueError("Use true, false or null for faithful.")
    ratings = {"precision": 4, "clarity": 4, "flair": 2}
    if faithful:
        if draft.keys() != {"phrase", "faithful", *ratings}:
            raise ValueError("Supply only phrase, faithful, precision, clarity and flair.")
    elif draft.keys() - {"phrase", "faithful"}:
        raise ValueError("Only rate precision, clarity and flair when faithful is true.")

    issues = []
    for term in req.locks:
        if not matches_constraints(phrase, (term,), ()):
            issues.append(f"Missing required phrase: {term}")
    for term in req.banned:
        if not matches_constraints(phrase, (), (term,)):
            issues.append(f"Contains excluded phrase: {term}")

    match = align(req.target, phrase, req.max_internal, allow_skips=allow_skips)
    spelling = marked = internal = None
    if match is None:
        relaxed = align(req.target, phrase, fewest_internal=True)
        if relaxed is None:
            issues.append("Cannot spell the target in order starting at the first initial.")
        elif not relaxed.internal:
            issues.append("Initials-only spelling would skip a content word.")
        else:
            issues.append(f"Minimum internal letters needed: {relaxed.internal}")
    else:
        internal = match.internal
        marked = "".join(
            f"[{letter}]" if i in match.positions else letter for i, letter in enumerate(phrase)
        )
        scale = 5 * len(req.target)
        spelling = round(100 * scale / (scale + match.cost))

    name = overall = None
    if faithful is None:
        issues.append("Scientific support unconfirmed.")
    elif not faithful:
        issues.append("Reviewer flagged a conflict with the brief.")
    else:
        name = 10 * sum(_points(draft[k], k, maximum) for k, maximum in ratings.items())
        if not issues and spelling is not None:
            overall = round(((100 - weight) * spelling + weight * name) / 100)
    return {
        "phrase": phrase, "marked": marked, "internal": internal, "spelling": spelling,
        "name": name, "overall": overall, "issues": issues,
    }


def review_batch(payload: dict) -> dict:
    """Score each draft independently, preserving the original order and failures."""
    if not isinstance(payload, dict) or not {"target", "reviews"} <= payload.keys():
        raise ValueError("Include target and reviews in the JSON object.")
    fields = dict(payload)
    drafts = fields.pop("reviews")
    if not isinstance(drafts, list) or not 1 <= len(drafts) <= 50:
        raise ValueError("Send 1 to 50 reviews.")
    weight = _points(fields.pop("name_weight", 60), "name_weight", 100)
    if fields.keys() - {"target", "locks", "banned", "max_internal"}:
        raise ValueError("Use only target, reviews, locks, banned, max_internal and name_weight.")
    req = validate(Request(description="Review supplied names", **fields))
    return {
        "target": req.target,
        "name_weight": weight,
        "reviews": [_review(req, draft, weight) for draft in drafts],
    }


if __name__ == "__main__":
    try:
        print(json.dumps(review_batch(read_batch(sys.stdin.buffer.read(MAX_BYTES + 1))), indent=2))
    except ValueError as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
