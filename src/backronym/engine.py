"""Apply one spelling policy to offline, local model and pasted proposals."""

from dataclasses import replace
import re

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


# Permit one property of the object. A closed vocabulary keeps negations,
# alternative targets and attributions out of the part before the lock.
_PROPERTY = re.compile(
    r"(?:we (?:measure|measured|study|studied|track|tracked) )?(?:the )?"
    r"(?:(?:atmospheric|band|bulk|dust|inner|knot|line|molecular|orbital|proper|"
    r"radial|rotation|spectral|spin|spin-down|surface|transit) ){0,2}"
    r"(?:abundances?|decay|densit(?:y|ies)|depths?|distribution|dust|emission|"
    r"evolution|flux(?:es)?|gravit(?:y|ies)|knots?|mass(?:es)?|motions?|pairs?|"
    r"periods?|radii|radius|rates?|rings?|speeds?|strengths?|temperatures?|"
    r"velocit(?:y|ies)|widths?) (?:of|in|from) "
)
_SAMPLE = re.compile(
    r"(?:(?:the|these|our) )?(?:(?:[1-9][0-9]*|one|two|three|four|five|six|seven|eight|nine|ten) )?"
)


def _matches_object(answer: str, subject: str) -> bool:
    """Require the complete subject at the end of a single affirmative answer."""
    answer = answer.casefold().removesuffix(".").strip()
    subject = subject.casefold()
    if answer == subject:
        return True
    if not answer.endswith(" " + subject):
        return False
    prefix = answer[:-len(subject)]
    measurement = _PROPERTY.match(prefix)
    return _SAMPLE.fullmatch(prefix, measurement.end() if measurement else 0) is not None


def _clarified_result(req: Request) -> Result:
    """Treat a short researcher reply as a separate statement, never as a new brief."""
    from .compose import can_clarify, locked_pair, pair_options

    pair = locked_pair(req)
    if pair is None or not can_clarify(req, *pair):
        raise ValueError("Check that the brief includes both locks and does not reject the method.")
    method, subject = pair
    if not _matches_object(req.observed_object, subject):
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
