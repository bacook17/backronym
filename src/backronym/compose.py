"""Compose candidate titles from model-extracted evidence in a brief."""

import re

from .align import align, matches_constraints
from .suggest import (
    _ACTIVITIES, _LINKS, _OBSERVED_SITE, _PLATFORMS, _PRODUCT_VERBS, _SITE, _WORD,
    _case_title, _clauses, _compound, _contains, _locked_object, _site_modifier,
)
from .types import Request


_ROLES = ("actions", "subjects", "modifiers", "methods")
_ARGUMENT_END = re.compile(
    r"\s+(?=(?:during|over|by|from|with|using|via|in|on|around|across|through|at|to|for|and|which|that)\b)"
)
_ARTICLE = re.compile(r"^(?:a|an|the|their|its) ")
_METHOD = re.compile(r"\b(?:using|via|by)(?: (?:applying|fitting|combining))?(?: (?:a|an|the))? $")
_METHOD_PURPOSE = re.compile(r"^(?:we )?use (?:(?:a|an|the) )?(.+?) to$")
_OBSERVATION_BAND = re.compile(
    r"\b(optical|infrared|ultraviolet|radio|x-ray|millimeter|submillimeter) "
    r"(?:data|images?|observations?|photometry|spectra|spectroscopy)\b"
)
_ACTION_FORMS = tuple(
    (re.compile(rf"(?:{pattern})(?= |$)"), gerund)
    for pattern, gerund, _ in (*_ACTIVITIES, (r"bin(?:s|ning)?", "Binning", ()))
)
_PRODUCT = re.compile(rf"(?:to )?{_PRODUCT_VERBS} ")
_ACTION_LEAD = re.compile(rf"\b(?:and|then|to|that|which|for|we|will|can|{_PRODUCT_VERBS})$")
_MAX_TERMS = 12
_MAX_DRAFTS = 48


def _evidence(terms: dict[str, list[str]]) -> dict[str, list[str]]:
    evidence = {}
    for role in _ROLES:
        values = terms.get(role)
        phrases = {}
        if isinstance(values, list):
            for value in values[:_MAX_TERMS]:
                if not isinstance(value, str) or len(value) > 120:
                    continue
                text = " ".join(value.casefold().replace("’", "'").split())
                words = _WORD.findall(text)
                if 0 < len(words) <= 8 and " ".join(words) == text:
                    phrases[text] = None
        evidence[role] = list(phrases)
    return evidence


def _action_form(phrase: str) -> tuple[str, int] | None:
    before = _PRODUCT.match(phrase)
    offset = before.end() if before else len("to ") if phrase.startswith("to ") else 0
    for pattern, gerund in _ACTION_FORMS:
        if match := pattern.match(phrase[offset:]):
            # A product is made, whereas a bare activity acts on its object.
            if not before or gerund in {"Mapping", "Cataloging"}:
                return gerund, offset + match.end()
    return None


def _method_objects(before: str, after: str, methods: list[str]) -> list[str]:
    # A later action, comparison or relative clause may have its own method.
    tail = re.split(
        r"\b(?:and|or|but|to|that|which|whose|where|while|when|before|after|against|compared)\b",
        after, maxsplit=1,
    )[0]
    purpose = _METHOD_PURPOSE.match(before)
    return [
        method for method in methods
        if (purpose and (purpose[1] == method or purpose[1].startswith(f"{method} ")))
        or any(
            _METHOD.search(tail[:match.start()])
            for match in re.finditer(rf"(?<!\S){re.escape(method)}(?!\S)", tail)
        )
    ]


def _topic_forms(
    gerund: str, before: str, after: str, subjects: list[str], modifiers: list[str], locks: tuple[str, ...],
) -> list[str]:
    possessive = after.startswith(("their ", "its "))
    fragment = _ARTICLE.sub("", re.sub(r"^(?:of|for) ", "", after))
    if gerund == "Mapping":
        fragment = re.sub(r"^(?:spatial )?distribution of ", "", fragment)
    argument = _ARGUMENT_END.split(fragment, maxsplit=1)[0]
    if not argument:
        return []
    topics = [argument] if any(_contains(argument, subject) for subject in subjects) else []
    remainder = fragment[len(argument):].strip()
    site = _SITE.match(remainder)
    place = _site_modifier(_ARGUMENT_END.split(site[1], maxsplit=1)[0]) if site else ""
    if not remainder and (observed := _OBSERVED_SITE.search(before)):
        material = _ARGUMENT_END.split(observed["site"], maxsplit=1)[0]
        place = _site_modifier(material.removeprefix("diffuse "))
    band = ""
    if possessive and before.endswith(" and"):
        antecedent = before[:-4].rsplit(" and ", 1)[-1]
        bands = set(_OBSERVATION_BAND.findall(antecedent))
        if len(bands) == 1:
            band = next(iter(bands))

    quantity, _, referent = argument.partition(" of ")
    referent_grounded = any(_contains(referent, subject) for subject in subjects)
    cores = [(quantity, "")]
    for lock in locks:
        key = lock.casefold()
        prefix = quantity.removesuffix(f" {key}")
        inline = prefix != quantity and (prefix in modifiers or (" " not in prefix and referent_grounded))
        if key in {argument, quantity} or inline:
            cores.append((key, ""))
        else:
            terms = tuple(_compound(word) for word in _WORD.findall(key))
            if terms and (anchored := _locked_object(fragment, terms)) is not None:
                cores.append((key, anchored[0]))

    for core, modifier in cores:
        if core == quantity and not topics and not any(_contains(argument, lock) for lock in locks):
            continue
        inline = quantity[:len(quantity) - len(core)].strip() if quantity.endswith(f" {core}") else ""
        if inline not in modifiers and not referent_grounded and not any(
            _contains(subject, quantity) for subject in subjects
        ):
            inline = ""
        # The head of an 'of' phrase may modify its quantity. Keep its noun
        # immediately ahead of the quantity, after any existing qualifier.
        if referent and (core == quantity or quantity.endswith(f" {core}")):
            referent_head = _compound(referent.split()[-1])
            if inline and not _contains(core, referent_head):
                topics.append(f"{inline} {referent_head} {core}")
            elif core != quantity and not _contains(core, referent_head):
                topics.append(f"{referent_head} {core}")
        topics.append(core)
        for qualifier in (inline, modifier, place, band):
            if qualifier and not _contains(core, qualifier):
                topics.append(f"{qualifier} {core}")
    return list(dict.fromkeys(topics))


def compose(request: Request, terms: dict[str, list[str]]) -> list[str]:
    """Return bounded drafts grounded in a positive clause and valid for the request."""
    evidence = _evidence(terms)
    action_terms = list(dict.fromkeys(evidence["actions"] + evidence["methods"]))
    capitals = {name.casefold(): name for name in _PLATFORMS}
    capitals.update({word.casefold(): word for word in _WORD.findall(request.description) if word.isupper()})
    drafts = []
    seen = set()
    target = request.target.upper()
    for clause in dict.fromkeys(_clauses(request.description)):
        for action in action_terms:
            for match in re.finditer(rf"(?<!\S){re.escape(action)}(?!\S)", clause):
                before = clause[:match.start()].strip()
                if before and not _ACTION_LEAD.search(before):
                    continue
                if (form := _action_form(clause[match.start():match.start() + 120])) is None:
                    continue
                gerund, offset = form
                if not target.startswith(gerund[0]):
                    continue
                # Limit work on long abstracts and avoid borrowing distant context.
                after = clause[match.start() + offset:].strip()
                if len(after) > 512:
                    after = after[:512].rsplit(" ", 1)[0]
                subjects = _topic_forms(
                    gerund, before, after,
                    evidence["subjects"], evidence["modifiers"], request.locks,
                )
                methods = _method_objects(before, after, evidence["methods"])
                bases = [f"{gerund} {subject}" for subject in subjects]
                options = bases + [
                    f"{base} {connector} {method}"
                    for method in methods for base in [*bases, gerund]
                    for connector in ("Using", "with")
                ]
                for option in options:
                    if len(option) > 256 or option.casefold() in seen:
                        continue
                    seen.add(option.casefold())
                    title = _case_title(option.casefold(), capitals)
                    for lock in request.locks:
                        title = re.sub(
                            rf"(?<!\w){re.escape(lock)}(?!\w)", lambda _: lock, title, flags=re.IGNORECASE,
                        )
                    if not matches_constraints(title, request.locks, request.banned):
                        continue
                    if not align(target, title, request.max_internal):
                        continue
                    drafts.append(title)
                    if len(drafts) == _MAX_DRAFTS:
                        return drafts
    return drafts


def literal_completions(request: Request) -> list[str]:
    """Try individual words as evidence when strict locked drafts fall short.

    A word is only a hint. The same clause and action checks apply as for
    extracted terms. Single words alone do not establish a method.
    """
    words = dict.fromkeys(
        word for clause in _clauses(request.description)
        for word in clause.split() if word not in _LINKS
    )
    evidence = list(words)[:_MAX_TERMS]
    return compose(request, {"actions": evidence, "subjects": evidence, "modifiers": evidence})
