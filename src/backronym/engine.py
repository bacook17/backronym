"""Apply one spelling policy to offline, local model and pasted proposals."""

from dataclasses import replace

from .align import align
from .models import generate_local, parse_candidates
from .suggest import propose
from .types import Request, Result
from .verification import rank_drafts, validate


def offline_drafts(req: Request) -> tuple[list[str], bool]:
    """Retain strict locked names when the user allows more flexible spelling."""
    if req.max_internal == 0 or not req.locks:
        return _drafts_for_budget(req)

    # Locked prefixes and method titles are only assembled in initials mode.
    # Keep those valid names ahead of looser variants. This extra pass is
    # offline only and must not trigger a second model question.
    strict = replace(req, max_internal=0)
    drafts, _ = _drafts_for_budget(strict)
    exact = [draft for draft in drafts if align(strict.target, draft, 0)]
    return list(dict.fromkeys(exact + propose(req))), False


def _drafts_for_budget(req: Request) -> tuple[list[str], bool]:
    drafts = propose(req)
    if req.max_internal == 0 and req.locks and not any(align(req.target, draft, 0) for draft in drafts):
        from .compose import literal_completions

        drafts.extend(literal_completions(req))
    focused = needs_method(req, drafts)
    if focused:
        from .compose import compose_method

        drafts.extend(compose_method(req))
    return drafts, focused


def needs_method(req: Request, drafts: list[str]) -> bool:
    """Ask one narrower question when a literal locked suffix is still unsolved."""
    if req.max_internal != 0 or len(req.locks) != 1:
        return False
    lock = req.locks[0]
    initials = "".join(word[0] for word in lock.split()).upper()
    return (
        len(req.target) > len(initials) and req.target.endswith(initials)
        and lock.casefold() in req.description.casefold()
        and not rank_drafts(req, drafts).candidates
    )


def generate(
    request: Request,
    *,
    model_path: str | None = None,
    answers: str | None = None,
    terms_model_path: str | None = None,
) -> Result:
    """Return a validated shortlist. Only an explicit model path loads a local model."""
    req = validate(request)
    if sum(source is not None for source in (model_path, answers, terms_model_path)) > 1:
        raise ValueError("Choose one of a local model, a terms model or supplied answers.")
    if answers is not None:
        drafts = parse_candidates(answers)
    elif model_path is not None:
        drafts = generate_local(req, model_path)
    elif terms_model_path is not None:
        from . import compose, terms

        # Surface a failed model request before generating any offline drafts.
        evidence = terms.extract_terms(req, terms_model_path)
        drafts, focused = offline_drafts(req)
        general = compose.compose(req, evidence)
        drafts.extend(general)
        if focused and not general:
            method = terms.extract_method(req, terms_model_path)
            drafts.extend(compose.compose_method(req, method))
    else:
        drafts, _ = offline_drafts(req)

    ranked = rank_drafts(req, drafts)
    return replace(ranked, candidates=ranked.candidates[:req.limit])
