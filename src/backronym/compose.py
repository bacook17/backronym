"""Compose candidate titles from model-extracted evidence in a brief."""

from dataclasses import replace
import re
from collections.abc import Iterable
from itertools import pairwise

from .align import _WORD as _ALIGN_WORD, align, matches_constraints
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
        r"(?<!\S)(?:and|or|but|to|that|which|whose|where|while|when|before|after|against|"
        r"compared|generated|calibrated|derived|selected|prepared|produced|obtained|created)(?!\S)",
        after, maxsplit=1,
    )[0]
    # Only the first technique marker can attach to this action.
    marker = re.search(r"(?<!\S)(?:using|via|by) ", tail)
    purpose = _METHOD_PURPOSE.match(before)
    return [
        method for method in methods
        if (purpose and (purpose[1] == method or purpose[1].startswith(f"{method} ")))
        or any(
            marker and _METHOD.fullmatch(tail[marker.start():match.start()])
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


_METHOD_HEADS = frozenset(
    "analysis astrometry averages imaging inference interferometry lensing mapping masking "
    "observations optimization photometry polarimetry spectroscopy spectropolarimetry timing tomography".split()
)
_PAIR_ACTION = r"(?:stud(?:y|ies)|measures?|monitors?|observes?|maps?|tracks?|images?|resolves?|analy[sz]es?)"
_PAIR_HAZARD = re.compile(
    r"\b(?:earlier|prior|previous\w*|published|separate|other|their (?:work|team|project)|third-party|future|"
    r"planned|hypothetical|simulated|proposed|reject\w*|instead|unrelated|ruled? out|comparison (?!sources|stars)|compare\w*)\b"
)


def _rejects_pair(request: Request, method: str, subject: str) -> bool:
    method_key = method.casefold().replace("’", "'")
    m = re.escape(method_key)
    s = re.escape(subject.casefold().replace("’", "'"))
    rejected = re.compile(
        r"^(?:(?:for|in) (?:this|the|our) (?:final )?(?:project|analysis|survey|study|results),? )?"
        rf"(?:(?:we|our (?:project|team|survey)) )?(?:reject(?:ed|s)?|rul(?:e[sd]?|ing) out|"
        rf"(?:(?:do|does|did) )?(?:not|never) (?:use|using)) (?:the )?{m}\b(.*)"
    )
    # A decision about another project or another object does not retract
    # a positive statement about this one.
    for part in re.split(r"[.!?;]|\bbut\b(?! not\b)", request.description.casefold().replace("’", "'")):
        # Exclusive allocations and explicitly excluded objects must be
        # corrected in the brief before a short reply can be used.
        use = re.match(
            rf"^\s*(?:we |our (?:team|project|survey) )?((?:only|exclusively) )?"
            rf"(?:use[sd]?|employ(?:s|ed)?) (?:the )?{m}\b(.*)", part
        )
        if use:
            tail = use[2].strip()
            if re.search(rf"\b(?:rather than|instead of|not(?: for)?) (?:the )?{s}\b", tail):
                return True
            allocation = re.match(rf"((?:only|exclusively) )?(?:on|for|to {_PAIR_ACTION}) (only )?(.+)", tail)
            if allocation and (use[1] or allocation[1] or allocation[2]):
                # Keep lists of objects together. A new action or technique
                # introduces a different allocation.
                objects = re.split(
                    r"\b(?:while|whereas|with)\b|(?:, |\band )(?=(?:we |use\w* |\S+ (?:\S+ ){0,3}for ))",
                    allocation[3], maxsplit=1,
                )[0]
                if not re.search(rf"\b{s}\b", objects):
                    return True
        if match := rejected.match(part.strip()):
            tail = match[1].strip()
            if (not tail or re.search(rf"\b{s}\b", tail)
                    or re.match(r"^(?:for|in) (?:our|the|this) (?:project|survey|final|analysis|study)\b", tail)):
                return True
    return False


def _supports_pair(request: Request, method: str, subject: str) -> bool:
    if _rejects_pair(request, method, subject):
        return False
    # Check the object attached to this technique, not any occurrence in the sentence.
    method_key = method.casefold().replace("’", "'")
    m = re.escape(method_key)
    s = re.escape(subject.casefold().replace("’", "'"))
    action = _PAIR_ACTION
    owner = r"(?:(?:we|our (?:team|survey|project)) (?:will )?)?"
    # Permit short measurement phrases such as "map temperature gradients in"
    # without stepping across a second action or technique.
    quantity = r"(?:(?!(?:and|or|with|using|via|by|for|to) )\S+ ){1,3}(?:in|of) "
    direct = re.compile(
        rf"^(?:"
        rf"(?:{owner}(?:use[sd]?|employ(?:s|ed)?|combine[sd]?|reports?) |our )?"
        rf"{m} (?:only )?(?:of |for |tracks |measures |observes |monitors |to {action} (?:{quantity})?)(?:the )?{s}"
        rf"|{owner}{action} (?:(?:the|its|their) (?:\S+ )?)?{s} (?:using|with|via|by) {m}"
        rf"|(?:the )?{s} (?:will )?undergo(?:es)? {m}"
        rf"|(?:the )?{s} (?:is|are) (?:the )?targets? of our {m}"
        rf")(?:$| (?:and|with|while|during|to|in|over|at|throughout|for|around) )"
    )
    ambiguous = False
    for clause in _clauses(request.description):
        if not _contains(clause, method_key):
            continue
        # Purpose-first proposals can introduce the main action mid-sentence.
        if clause.startswith("to ") and " we will " in clause:
            clause = "we will " + clause.split(" we will ", 1)[1]
        if _PAIR_HAZARD.search(clause):
            ambiguous = True
        elif direct.match(clause):
            return True
        elif re.search(r"\b(?:and (?!\S+ of )|(?:or|while|whereas|against)\b)", clause):
            ambiguous = True
    if ambiguous:
        return False

    # Keep established method titles when the researcher locks the method
    # during a second round. This reuses the ordinary single-subject check.
    # Probe the canonical initials, so changing the requested spelling
    # never changes which scientific relationship the composer recognizes.
    title = f"{method} of {subject}".casefold()
    initials = "".join(word[0] for word in _ALIGN_WORD.findall(title)).upper()
    one_lock = replace(request, target=initials, locks=(subject,), banned=(), max_internal=0)
    return any(candidate.casefold() == title for candidate in compose_method(one_lock))


def locked_pair(request: Request) -> tuple[str, str] | None:
    """Identify a distinct technique and object regardless of lock order."""
    if len(request.locks) != 2 or not all(lock.strip() for lock in request.locks):
        return None
    methods = [lock for lock in request.locks if lock.casefold().split()[-1] in _METHOD_HEADS]
    if len(methods) != 1:
        return None
    method, = methods
    subject = next(lock for lock in request.locks if lock != method)
    if matches_constraints(method, (subject,), ()) or matches_constraints(subject, (method,), ()):
        return None
    # A complete title supplied by the researcher can describe the
    # phenomenon itself, e.g. gravitational lensing by galaxy clusters.
    if " ".join(_WORD.findall(request.description.casefold())) in {
        f"{method} {link} {subject}".casefold() for link in ("by", "by the", "from", "from the")
    }:
        return None
    return method, subject


def can_clarify(request: Request, method: str, subject: str) -> bool:
    """A short answer can resolve ambiguity, but cannot undo an explicit rejection."""
    return matches_constraints(request.description, request.locks, ()) and not _rejects_pair(
        request, method, subject
    )


def pair_options(method: str, subject: str) -> list[str]:
    return [f"{method} of {subject}", f"{method} for {subject}", f"{subject} with {method}"]


def paired_titles(request: Request) -> list[str] | None:
    """None leaves ordinary requests alone. An empty list declines a disputed pairing."""
    pair = locked_pair(request)
    if pair is None:
        return None
    if not _supports_pair(request, *pair):
        return []
    for title in pair_options(*pair):
        if matches_constraints(title, request.locks, request.banned) and align(
            request.target, title, request.max_internal
        ):
            return [title]
    return None  # Other supported phrasings may still fit.


def compose(request: Request, terms: dict[str, list[str]]) -> list[str]:
    """Return bounded drafts grounded in a positive clause and valid for the request."""
    if paired_titles(request) is not None:
        return []  # Already handled by the offline search.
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


_OTHER_WORK = re.compile(
    r"\b(?:prior|earlier|previous|previously|published|other|separate|unrelated|another|comparison|"
    r"compare|reference|instead|independent study|background (?:reading|work|study|research)|literature)\b"
)
_DIRECT_METHOD = re.compile(
    r"^(?:(?:we )?use|our (?:survey|project|study|team|observing program) uses|we report|"
    r"we (?:measure|observe|resolve|map|study|track|estimate|reconstruct) "
    r"(?:(?!(?:by|using|via|that|which|to|from|and) )\S+ ){1,12}(?:by|using|via)) "
)
_NEW_ACTION = re.compile(
    r" (?:and (?!\S+ of )|(?:or|then|while|before|after|whereas|which|that|against|but|by|using|via|"
    r"independently|independent|separately|separate|unrelated|unlike|excluding|regardless|apart) |to \w+ )"
)
_OBSERVING_ACTION = re.compile(
    r"^(?:we )?(?:analy[sz]e|detect|estimate|image|map|measure|monitor|observe|resolve|study|survey|track) (.+)$"
)
_LINK_HAZARD = re.compile(
    r"\b(?:alternatively|calibrat\w*|external|independen\w*|only|otherwise|simulat\w*|"
    r"synthetic|third-party|future|planned|proposed|their (?:group|study|team)|(?:detector|instrumental|readout) (?:noise|drift))\b"
)
_DATA_REFERENCE = r"(?:these|those|the resulting) (images|maps|spectra)"
_LINKED_GOALS = tuple(re.compile(pattern) for pattern in (
    rf"^we use {_DATA_REFERENCE} to (.+)$",
    rf"^{_DATA_REFERENCE} (?:allow us to|let us|are used to) (.+)$",
    rf"^(?:our (?:aim|goal|objective|purpose) (?:with|using)|the (?:aim|goal|objective|purpose) of) "
    rf"{_DATA_REFERENCE} is to (.+)$",
))
_TYPED_OUTPUTS = {
    "images": re.compile(r"\bimag(?:e|es|ing)\b"),
    "maps": re.compile(r"\bmap(?:s|ping)?\b"),
    "spectra": re.compile(r"\b(?:spectra|spectrometr\w*|spectroscop\w*)\b"),
}
_FEATURE_PART = re.compile(
    r"^(?:(?:the|these|those|individual) )*(\S+) (?:clumps?|components?|filaments?|knots?|spots?)$"
)
_HOST_RELATION = r"(?:around|orbiting|surrounding|within)"
_GENERIC_FEATURES = frozenset("data feature image object observation region sample source structure target".split())


def _method_subject(marker: str, tail: str, lock: str) -> bool:
    """Accept an explicit object or purpose. Another sentence is insufficient."""
    if marker.endswith(("use ", "uses ", "report ")):
        purpose = re.match(r"^(?:to \S+|for|of|on) (.+)$", tail)
        if not purpose:
            return False
        subject = purpose[1]
    else:
        subject = marker.rstrip().rsplit(" ", 1)[0]
    return _contains(_NEW_ACTION.split(subject, maxsplit=1)[0], lock)


def _linked_usage(clause: str) -> tuple[str, str] | None:
    """Read an ordinary first-party method and the object of its action."""
    if not (marker := _DIRECT_METHOD.match(clause)) or marker[0].endswith("report "):
        return None
    tail = clause[marker.end():]
    method = _ARGUMENT_END.split(tail, maxsplit=1)[0]
    if method.startswith(("this ", "these ", "that ", "those ", "the resulting ")):
        return None
    if marker[0].endswith(("use ", "uses ")):
        rest = tail[len(method):].strip()
        if not rest.startswith("to "):
            return None
        action = rest[3:]
    else:
        action = marker[0].rstrip().rsplit(" ", 1)[0]
    if observed := _OBSERVING_ACTION.match(action):
        return method, observed[1]
    return None


def _observed_lock(subject: str, lock: str) -> bool:
    """A target behind or near the observed object is not itself observed."""
    return bool(re.fullmatch(
        rf"(?:the )?(?:(?:spectra|images|maps|observations|measurements) of (?:the )?)?"
        rf"{re.escape(lock.casefold())}(?: (?:over|during|across|from) .+)?",
        subject,
    ))


def _linked_methods(description: str, lock: str) -> Iterable[str]:
    """Yield techniques connected to a lock by adjacent affirmative sentences."""
    sentences = []
    rejected = []
    for raw in re.split(r"(?<=[.!?])\s+", description):
        text = " ".join(_WORD.findall(raw.casefold().replace("’", "'")))
        affirmative = list(_clauses(raw))
        if affirmative != [text]:
            rejected.append(text)
            sentences.append("")
        else:
            eligible = not (_OTHER_WORK.search(text) or _LINK_HAZARD.search(text) or raw.endswith("?"))
            sentences.append(text if eligible else "")

    for before, after in pairwise(sentences):
        if not before or not after:
            continue
        if (usage := _linked_usage(before)) and not re.search(r"\b(?:and|or|then|while|that|which|alongside|acquired|received)\b", before):
            method, _ = usage
            # The first object of "apply this technique" matters. A
            # different method may be used for the second object.
            apply = re.match(r"^we apply this (?:technique|method) to (?:the )?(.+)$", after)
            if apply and apply[1].partition(" and ")[0] == lock.casefold():
                if not any(_contains(clause, method) for clause in rejected):
                    yield method
            for frame in _LINKED_GOALS:
                if (goal := frame.match(after)) and _TYPED_OUTPUTS[goal[1]].search(method):
                    action = _OBSERVING_ACTION.match(goal[2])
                    if action and _observed_lock(action[1], lock):
                        if not any(_contains(clause, method) for clause in rejected):
                            yield method
                    break

        observed, usage = _OBSERVING_ACTION.match(before), _linked_usage(after)
        if not observed or not usage:
            continue
        method, subject = usage
        if any(_contains(clause, method) for clause in rejected):
            continue
        observed_object = _NEW_ACTION.split(observed[1], maxsplit=1)[0]
        if (reference := re.fullmatch(_DATA_REFERENCE, subject)) and _observed_lock(observed[1], lock):
            # The data must be the product of the main observation. A
            # later time or location clause may describe unrelated work.
            product = observed[1].removeprefix("the ")
            action = before.removeprefix("we ").partition(" ")[0]
            if product.startswith(f"{reference[1]} of ") or (action, reference[1]) in {
                ("map", "maps"), ("image", "images"),
            }:
                yield method
            continue
        # A technique resolving parts of a named feature can use the feature's
        # host from the preceding observation, provided no competing host is named.
        if part := _FEATURE_PART.fullmatch(subject):
            sites = list(re.finditer(rf"(?<!\S){_HOST_RELATION}(?!\S)", observed[1]))
            host = re.search(
                rf"(?<!\S)(\S+) {_HOST_RELATION} (?:the )?{re.escape(lock.casefold())}(?!\S)",
                observed_object,
            )
            alternatives = re.search(
                rf"\bor\b|\b{re.escape(lock.casefold())} (?:and|as well as|along with)\b",
                observed[1],
            )
            if len(sites) == 1 and host and not alternatives:
                feature = _compound(host[1])
                if feature == _compound(part[1]) and feature not in _GENERIC_FEATURES:
                    yield method


def _method_title(request: Request, lock: str, method: str, capitals: dict[str, str]) -> str:
    words = method.split()
    if not 2 <= len(words) <= 4 or words[0] in _LINKS or words[-1] in _LINKS:
        return ""
    title = f"{_case_title(method, capitals)} of {lock}"
    if matches_constraints(title, request.locks, request.banned) and align(request.target, title, 0):
        return title
    return ""


def compose_method(request: Request, terms: dict[str, list[str]] | None = None) -> list[str]:
    """Require the locked phrase inside the action or purpose of a technique.

    Offline, also try explicit links between adjacent sentences.
    """
    lock, = request.locks
    clauses = list(_clauses(request.description))
    methods = _evidence(terms)["methods"] if terms is not None else None
    capitals = {w.casefold(): w for w in _WORD.findall(request.description) if w.isupper()}
    for clause in clauses:
        marker = _DIRECT_METHOD.match(clause)
        if not marker or _OTHER_WORK.search(clause):
            continue
        tail = clause[marker.end():]
        if methods is None:
            # Preserve full techniques like "line of sight tomography". Also
            # try the part before an explicit object in "mapping of clouds".
            phrase = _ARGUMENT_END.split(tail, maxsplit=1)[0]
            options = [phrase]
            if " of " in phrase:
                options.append(phrase.rsplit(" of ", 1)[0])
        else:
            options = methods
        for method in options:
            if not (tail == method or tail.startswith(method + " ")):
                continue
            if not _method_subject(marker[0], tail[len(method):].strip(), lock):
                continue
            if title := _method_title(request, lock, method, capitals):
                return [title]
    if methods is None and request.max_internal == 0:
        for method in _linked_methods(request.description, lock):
            if title := _method_title(request, lock, method, capitals):
                return [title]
    return []
