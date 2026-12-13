"""Apply one spelling policy to offline, local model and pasted proposals."""

import re
from dataclasses import replace

from .align import align, matches_constraints
from .models import generate_local, parse_candidates
from .suggest import propose
from .types import Candidate, Request, Result


def _text(value: str, name: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"{name} must be nonempty text of at most {limit} characters.")
    if any(0xD800 <= ord(c) <= 0xDFFF or (ord(c) < 32 and not c.isspace()) for c in value):
        raise ValueError(f"{name} contains invalid characters.")
    return " ".join(value.split())


def _terms(values: tuple[str, ...], name: str) -> tuple[str, ...]:
    if not isinstance(values, (tuple, list)) or len(values) > 12:
        raise ValueError(f"{name} must be a list of up to 12 words or phrases.")
    terms = (_text(v, name, 120) for v in values)
    return tuple(dict.fromkeys(terms))


def validate(request: Request) -> Request:
    """Normalize the public API, CLI and JSON input without mutating caller data."""
    target = _text(request.target, "Target", 32)
    if not re.fullmatch(r"[A-Za-z]{2,16}", target):
        raise ValueError("Enter a target of 2–16 letters (A–Z).")
    if type(request.limit) is not int or not 1 <= request.limit <= 10:
        raise ValueError("Limit must be an integer from 1 to 10.")
    budget = request.max_internal
    if budget is not None and (type(budget) is not int or not 0 <= budget <= 16):
        raise ValueError("Use 0–16 internal letters or leave the number unrestricted.")
    locks = _terms(request.locks, "Locked terms")
    banned = _terms(request.banned, "Excluded terms")
    if any(not matches_constraints(lock, (), banned) for lock in locks):
        raise ValueError("A locked phrase contains an excluded term. Remove one to continue.")
    return replace(
        request,
        target=target.upper(),
        description=_text(request.description, "Project description", 12000),
        locks=locks,
        banned=banned,
    )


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
    return replace(ranked, candidates=ranked.candidates[:req.limit])


def rank_drafts(req: Request, drafts: list[str]) -> Result:
    """Rank all distinct eligible drafts for a validated request, before shortlisting."""
    seen: set[str] = set()
    valid: list[tuple[int, Candidate]] = []
    nearest = None
    for index, draft in enumerate(drafts):
        if len(draft) > 256:
            continue
        try:
            phrase = _text(draft, "Suggestion", 256)
        except ValueError:
            continue
        key = phrase.casefold()
        if key in seen or not matches_constraints(phrase, req.locks, req.banned):
            continue
        seen.add(key)
        match = align(req.target, phrase, req.max_internal)
        if match is not None:
            # Preserve the provider's preference among similarly natural spellings.
            valid.append((match.cost + index, Candidate(phrase, match.positions, match.internal)))
        elif not valid and req.max_internal is not None and nearest != 0:
            relaxed = align(req.target, phrase, fewest_internal=True)
            if relaxed:
                if nearest is None or relaxed.internal < nearest:
                    nearest = relaxed.internal

    ranked = sorted(valid, key=lambda row: row[0])
    results = tuple(item for _, item in ranked)
    if results:
        message = ""
    elif nearest == 0:
        message = (
            "The initials can spell the target if you skip a content word. "
            "Set the internal-letter limit to 1 to allow skipped words."
        )
    elif nearest is not None:
        noun = "letter" if nearest == 1 else "letters"
        message = f"No exact hit under these rules. Try allowing {nearest} internal {noun}."
    else:
        message = "No matching name found. Try a different phrase, more detail or fewer restrictions."
    return Result(req.target, results, message)
