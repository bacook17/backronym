"""Shared creation steps. No model, network or optional dependencies."""

from .align import align
from .review import _points, _review
from .types import Request
from .verification import _text, _unsafe, has_control_tokens, validate


def specification(request: Request) -> Request:
    """Keep the creation experiment to a brief, acronym and spelling preference."""
    req = validate(request)
    if req.locks or req.banned or req.observed_object is not None:
        raise ValueError("Use only the acronym, brief and spelling setting for creation.")
    if _unsafe(request.description) or has_control_tokens(req.description):
        raise ValueError("Remove control characters or model tokens from the project.")
    return req


def validate_names(req: Request, drafts: list) -> tuple[int, tuple[str, ...]]:
    if not isinstance(drafts, list) or len(drafts) > 16:
        raise ValueError("Expected a batch of at most 16 names.")
    distinct = {}
    passed = 0
    for raw in drafts:
        try:
            phrase = _text(raw, "Name", 256)
        except ValueError:
            continue
        if _unsafe(raw) or has_control_tokens(phrase):
            continue
        if align(req.target, phrase, req.max_internal, allow_skips=True):
            passed += 1
            distinct.setdefault(phrase.casefold(), phrase)
    return passed, tuple(distinct.values())


def rank(req: Request, names: tuple[str, ...], ratings: list[dict]) -> list[dict]:
    """Apply V1's 40/60 spelling and name-quality weights after scientific review."""
    if not isinstance(ratings, list) or len(ratings) != len(names):
        raise ValueError("Expected one evaluation for every distinct valid name.")
    results = []
    for phrase, grade in zip(names, ratings):
        if not isinstance(grade, dict) or grade.keys() != {"precision", "clarity", "flair"}:
            raise ValueError("Expected precision, clarity and flair for each name.")
        row = _review(req, dict(phrase=phrase, faithful=True, **grade), 60, allow_skips=True)
        if grade["precision"] > 0:
            results.append(dict(phrase=phrase, marked=row["marked"], score=row["overall"]))
    return sorted(results, key=lambda row: -row["score"])


def create(request: Request, *, generate, evaluate, expand=None) -> dict:
    """Run the six creation stages. The evaluator sees no vocabulary hints or failed drafts."""
    req = specification(request)
    hints = () if expand is None else expand(req.description)
    drafts = generate(req, hints)
    passed, names = validate_names(req, drafts)
    ratings = evaluate(req.description, names) if names else []
    ranked = rank(req, names, ratings)
    shown = ranked[:req.limit]
    counts = dict(returned=len(drafts), passed=passed, distinct=len(names),
                  ranked=len(ranked), shown=len(shown))
    return dict(target=req.target, suggestions=shown, counts=counts)


def session_shortlist(payload: dict) -> dict:
    """Check a single batch already drafted and evaluated by the user's assistant."""
    if (not isinstance(payload, dict) or not {"target", "proposals"} <= payload.keys()
            or payload.keys() - {"target", "proposals", "max_internal"}):
        raise ValueError("Supply only target, proposals and an optional max_internal.")
    proposals = payload["proposals"]
    if not isinstance(proposals, list) or len(proposals) > 6:
        raise ValueError("Supply one batch of up to six proposals.")
    # The brief stays in the conversation. The checker has no reason to see it.
    req = Request(payload["target"], "Assessed in session", max_internal=payload.get("max_internal", 1))
    names, ratings = [], {}
    limits = {"precision": 4, "clarity": 4, "flair": 2}
    for item in proposals:
        if not isinstance(item, dict) or item.keys() != {"phrase", *limits}:
            raise ValueError("Each proposal needs only phrase, precision, clarity and flair.")
        phrase = _text(item["phrase"], "Name", 256)
        if _unsafe(item["phrase"]) or has_control_tokens(phrase):
            raise ValueError("Remove control characters or model tokens from the name.")
        grade = {k: _points(item[k], k, n) for k, n in limits.items()}
        names.append(phrase)
        # Validation keeps the first occurrence, including its original assessment.
        ratings.setdefault(phrase, grade)
    return create(req, generate=lambda spec, hints: names,
                  evaluate=lambda brief, distinct: [ratings[name] for name in distinct])
