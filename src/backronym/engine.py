"""Apply one spelling policy to offline, local model and pasted proposals."""

from dataclasses import replace

from .align import align
from .models import generate_local, parse_candidates
from .suggest import propose
from .types import Request, Result
from .verification import rank_drafts, validate


def offline_drafts(req: Request) -> tuple[list[str], bool]:
    """Try clause composition only for strict requests without a match."""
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


def _clarified_result(req: Request) -> Result:
    """Treat a short researcher reply as a separate statement, never as a new brief."""
    from .compose import can_clarify, locked_pair, pair_options

    pair = locked_pair(req)
    if pair is None or not can_clarify(req, *pair):
        raise ValueError("Check that the brief includes both locks and does not reject the method.")
    method, subject = pair
    answer = req.observed_object.casefold().removesuffix(".").strip()
    if answer not in {subject.casefold(), "the " + subject.casefold()}:
        return Result(req.target, (), (
            "The object you supplied does not match the locked phrase. Check your brief or change the lock."
        ))
    ranked = rank_drafts(req, pair_options(method, subject))
    if not ranked.candidates:
        return ranked
    return replace(ranked, candidates=ranked.candidates[:1],
                   message="Based on the object you supplied. Check that the name describes your project.")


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
    if req.observed_object is not None:
        if any(source is not None for source in (model_path, terms_model_path, answers)):
            raise ValueError("Answer a clarification in offline mode without model or imported drafts.")
        return _clarified_result(req)
    if answers is not None:
        drafts = parse_candidates(answers)
    elif model_path is not None:
        drafts = generate_local(req, model_path)
    else:
        drafts, focused = offline_drafts(req)
        if terms_model_path is not None:
            from . import compose, terms

            evidence = terms.extract_terms(req, terms_model_path)
            general = compose.compose(req, evidence)
            drafts.extend(general)
            if focused and not general:
                method = terms.extract_method(req, terms_model_path)
                drafts.extend(compose.compose_method(req, method))

    ranked = rank_drafts(req, drafts)
    if not ranked.candidates and len(req.locks) == 2 and model_path is None and answers is None:
        from .compose import can_clarify, locked_pair, paired_titles

        pair = locked_pair(req)
        if pair and paired_titles(req) == []:
            if terms_model_path is None and can_clarify(req, *pair):
                question = f"What did your team use {pair[0]} to study?"
                return replace(ranked, clarification=question, message=(
                    f"{question} Give just the object or class of objects, using the wording in your brief. "
                    "If your team did not use this technique, leave it blank."
                ))
            return replace(ranked, message="Check the link between the technique and its object or change a lock.")
    return replace(ranked, candidates=ranked.candidates[:req.limit])
