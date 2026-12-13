"""Generate astronomy project names from a description using local vocabulary."""

import re
from collections import Counter
from collections.abc import Iterable

from .align import align, matches_constraints
from .types import Request


# Each group describes one method or topic and its interchangeable names.
_METHODS = (
    ("autodiff", "automatic differentiation"),
    ("machine learning", "ML"),
    ("deep learning",),
    ("neural networks",),
    ("Gaussian processes", "GPs"),
    ("Bayesian inference",),
    ("nested sampling",),
    ("Markov chain Monte Carlo", "MCMC"),
    ("principal component analysis", "PCA"),
    ("aperture photometry",),
    ("difference imaging", "image subtraction"),
    ("transit photometry",),
    ("ray tracing",),
    ("adaptive optics", "AO"),
    ("radial velocities", "radial velocity"),
    ("integral field spectroscopy", "integral-field spectroscopy"),
    ("aperture synthesis",),
    ("weak gravitational lensing", "weak lensing"),
    ("smoothed particle hydrodynamics", "SPH"),
)

_METHOD_MODIFIERS = {
    "bayesian inference": "Bayesian",
    "machine learning": "Machine Learning",
    "ml": "Machine Learning",
    "deep learning": "Deep Learning",
    "transit photometry": "Transit",
    "radial velocities": "Radial Velocity",
    "weak gravitational lensing": "Weak Lensing",
    "ray tracing": "Ray-Traced",
    "adaptive optics": "Adaptive Optics",
}

# A field can qualify a result associated with it, without claiming that the
# field itself is what the project estimates or measures.
_FIELDS = re.compile(r"for (?:(?:weak|strong) )?(?:gravitational )?(lensing|microlensing)\b")

_SUBJECTS = (
    (
        "radio interferometric visibilities",
        "radio interferometric data",
        "radio visibilities",
    ),
    ("interferometric visibilities", "interferometric data"),
    ("young stellar objects", "YSOs"),
    ("protoplanetary disks", "protoplanetary discs"),
    ("circumstellar disks", "circumstellar discs"),
    ("neutral hydrogen", "HI", "H I"),
    ("stellar metallicities",),
    ("stellar abundances",),
    ("exoplanet atmospheres", "extrasolar planet atmospheres"),
    ("exoplanets", "extrasolar planets"),
    ("radio bursts",),
    ("fast radio bursts", "FRBs"),
    ("stellar oscillations",),
    ("pulsar timing",),
    ("cosmic microwave background", "CMB"),
    ("active galactic nuclei", "AGN"),
    ("galaxy clusters", "clusters of galaxies"),
    ("dwarf galaxies",),
    ("gravitational waves",),
    ("dark matter",),
    ("spectral energy distributions", "SEDs"),
    ("light curves",),
    ("spectral cubes", "data cubes", "datacubes"),
    ("molecular clouds",),
    ("H II regions",),
    ("planetary nebulae",),
    ("supernova remnants", "SNRs"),
    ("white dwarfs",),
    ("binary stars", "stellar binaries"),
    ("stellar spectra",),
    ("redshift estimates",),
    ("asteroid orbits",),
    ("gravitational microlensing", "microlensing"),
    ("interstellar medium", "ISM"),
    ("transmission spectra", "transmission spectroscopy"),
    ("infrared spectra", "infrared spectroscopy"),
    ("stellar proper motions", "proper motions"),
    ("X-ray binaries",),
    ("dust extinction", "interstellar extinction"),
    ("Hubble constant",),
)

_ABBREVIATIONS = (
    ("young stellar objects", "YSOs"),
    ("fast radio bursts", "FRBs"),
    ("cosmic microwave background", "CMB"),
    ("active galactic nuclei", "AGN"),
    ("spectral energy distributions", "SEDs"),
    ("supernova remnants", "SNRs"),
    ("interstellar medium", "ISM"),
)

# Each activity has both a verbal form and title nouns used in astronomy.
_ACTIVITIES = (
    (r"fit(?:s|ting)?", "Fitting", ("Fitting", "Analysis", "Modeling")),
    (r"search(?:es|ing)?(?:\s+for)?|find(?:s|ing)?", "Finding",
     ("Search", "Identification", "Survey", "Census")),
    (r"detect(?:s|ing|ion)?", "Detecting", ("Detection", "Identification", "Search")),
    (r"deblend(?:s|ing)?", "Deblending", ("Deblending",)),
    (r"identif(?:y|ies|ying|ication)", "Identifying", ("Identification", "Detection")),
    (r"map(?:s|ping)?|atlas", "Mapping", ("Mapping", "Map", "Atlas")),
    (r"survey(?:s|ing)?", "Surveying", ("Survey", "Census", "Catalog")),
    (r"catalog(?:s|ing|uing|ue|ues)?", "Cataloging", ("Catalog", "Inventory", "Census")),
    (r"analys(?:is|es)|analy[sz](?:e|es|ing)", "Analyzing", ("Analysis", "Characterization")),
    (r"simulat(?:e|es|ing|ion|ions)", "Simulating", ("Simulation", "Modeling")),
    (r"model(?:l?ing)|(?<=to )model|(?<=that )models?", "Modeling", ("Modeling", "Models")),
    (r"predict(?:s|ing|ion|ions)?", "Predicting", ("Prediction", "Forecasting")),
    (r"measur(?:e|es|ing|ement|ements)", "Measuring", ("Measurements", "Estimation")),
    (r"estimat(?:e|es|ing|ion|ions)", "Estimating", ("Estimation", "Estimates", "Inference")),
    (r"infer(?:s|ring|ence)?", "Inferring", ("Inference", "Estimation")),
    (r"retriev(?:e|es|ing|al)", "Retrieving", ("Retrieval", "Inference")),
    (r"classif(?:y|ies|ying|ication)", "Classifying", ("Classification", "Identification")),
    (r"reconstruct(?:s|ing|ion)?", "Reconstructing", ("Reconstruction",)),
    (r"calibrat(?:e|es|ing|ion)", "Calibrating", ("Calibration",)),
    (r"track(?:s|ing)?", "Tracking", ("Tracking",)),
    (r"monitor(?:s|ing)?", "Monitoring", ("Monitoring",)),
    (r"extract(?:s|ing|ion)?", "Extracting", ("Extraction",)),
    (r"reduc(?:e|es|ing|tion)", "Reducing", ("Reduction", "Processing")),
    (r"compar(?:e|es|ing|ison)", "Comparing", ("Comparison",)),
    (r"observ(?:e|es|ing|ation|ations)", "Observing", ("Observations",)),
    (r"cross-match(?:es|ing)?", "Cross-Matching", ("Cross-Match",)),
)

_SOFTWARE = re.compile(r"\b(?:software|packages?|libraries|library|toolkits?|tools?|frameworks?|pipelines?|code)\b")
_PLATFORMS = ("Python", "Julia", "MATLAB", "Rust", "Fortran", "C++", "C#")
_LINKS = frozenset("a an and as at by for from in into of on or the to via with".split())
_WORD = re.compile(r"c(?:\+\+|#)(?!\w)|[^\W_]+(?:[-'][^\W_]+)*", re.IGNORECASE)
_RELATION = r"\b(?:using|via|with|in|on|around|from|across|through|towards?|at|for|of|to|by)\b"
_END_TOPIC = re.compile(rf"\s+(?:{_RELATION}|\band\b|\bthat\b|\bwhich\b)\s+")
_END_DETAIL = re.compile(r"\s+\b(?:using|via|with|from|through|for|to|by|and|which|that)\b\s+")
_END_METHOD = re.compile(rf"\s+(?:{_RELATION}|\bwhich\b|\bthat\b)\s+")
_NEGATED = re.compile(
    r"\b(?:without|rather than|instead of|except|not|no|never|cannot|\w+n't|"
    r"avoid\w*|exclude\w*|omit\w*|neither|nor|rul(?:e[sd]?|ing) (?:(?:it|them) )?out|reject(?:s|ed|ing)?|"
    r"(?:we|they) lack|(?:our|this) (?:study|survey|project) lacks)\b"
)
_GENERIC = frozenset("analysis astronomical astronomy data method model models project research study work".split())
_SINGULAR_HEADS = {
    "axes": "axis",
    "lens": "lens",
    "mars": "mars",
    "nebulae": "nebula",
    "nuclei": "nucleus",
    "spectra": "spectral",
}
_MAX_DRAFTS = 80
_PRODUCT_VERBS = r"(?:make|generate|produce|create|construct|build)"
_PURPOSE = re.compile(rf"\b(?:to|that|for|we)(?: {_PRODUCT_VERBS})?$")
_OBSERVED_SITE = re.compile(
    rf"\b(?:images?|observations?|spectra|measurements?|data) of "
    rf"(?P<site>(?:\S+ ){{1,8}})to(?: {_PRODUCT_VERBS})?$"
)
_SITE = re.compile(r"^(?:in|within|across|around|throughout) (.+)")
_SITE_MODIFIERS = frozenset(
    "circumbinary circumgalactic circumplanetary circumstellar cometary distant "
    "extragalactic galactic intergalactic interplanetary interstellar lunar "
    "martian nearby planetary solar stellar terrestrial".split()
)
_LAYER_NAMES = {
    "solar corona": "coronal",
    "solar photosphere": "photospheric",
    "solar chromosphere": "chromospheric",
}
_PHYSICAL_HEADS = frozenset(
    "asteroid atmosphere body cloud cluster comet core disk disc dust environment field "
    "filament galaxy gas grain halo medium moon nebula object outflow planet region ring "
    "shell source space star system wind world".split()
)
_OBSERVING_TECHNIQUES = frozenset(
    "astrometry imaging interferometry photometry polarimetry spectroscopy spectropolarimetry tomography".split()
)
_TECHNIQUE_USE = re.compile(r"^(?:we |this (?:study|survey|project) )?(?:uses?|appl(?:y|ies)) (?:the )?")
_TECHNIQUE_ACTION = re.compile(
    r"^(?:we )?(?:(?:search|look) for|observe|study|measure|detect|analy[sz]e|map|monitor|"
    r"characteri[sz]e|image|survey|investigate|track|estimate) (.+)$"
)
_TECHNIQUE_PURPOSE = re.compile(r"^(?:during (?:(?!to\b)\S+ ){1,6})?to (.+)$")
_TECHNIQUE_REFERENCE = re.compile(
    r"\b(?:earlier|previous\w*|prior|published|another|unrelated|separat\w*|reference|"
    r"comparison|compare|simulat\w*|synthetic|mock)\b"
)
_OTHER_ACTION = re.compile(
    r"\b(?:and|then|while|before|after|whereas|that|which|to|from|via|by|using|"
    r"identified|observed|found|detected|selected|measured|classified|discovered|imaged)\b"
)
_STRUCTURES = frozenset("atmosphere corona disk disc photosphere ring shell surface".split())
_HOST_HEADS = _PHYSICAL_HEADS | {"dwarf", "exoplanet", "pulsar"}
_HOST_CONTEXT = frozenset("close-in distant nearby".split())


def _contains(text: str, phrase: str) -> bool:
    return f" {phrase.casefold()} " in f" {text} "


def _affirmed(sentence: str) -> str:
    """Keep the affirmative text before an explicitly excluded alternative."""
    text = " ".join(_WORD.findall(sentence.casefold().replace("’", "'")))
    negative = _NEGATED.search(text)
    if negative is None:
        return text
    # "Map galaxies and reject artifacts" still describes the mapping.
    lead = text[:negative.start()]
    if negative.group().startswith(("reject", "rule", "ruling")) and not re.match(
        r" (?:it|them|these|those|this|that)\b", text[negative.end():]
    ):
        if action := re.match(r"(.+) and (?:we )?$", lead):
            return action[1]
    if negative.group() in {"without", "rather than", "instead of", "except"}:
        return text[:negative.start()].rstrip()
    return ""


def _clauses(description: str) -> Iterable[str]:
    for sentence in re.split(r"[.!?;\n]", description):
        # Preserve the rejection when the object is mentioned before "but".
        parts = re.split(r"\bbut\b", sentence, flags=re.IGNORECASE)
        for i, part in enumerate(parts):
            if i + 1 < len(parts):
                following = " ".join(_WORD.findall(parts[i + 1].casefold()))
                rejection = re.match(
                    r"^(?:we )?(?:reject(?:ed)?|ruled?(?: out)?|discarded|did not use) (.+)$",
                    following,
                )
                if rejection:
                    obj = _topic(_END_TOPIC.split(rejection[1], maxsplit=1)[0])
                    # Rejecting a subset of the observed population need
                    # not retract the technique used to observe it.
                    if re.match(r"^(?:it|them)\b", rejection[1]) or (obj and re.search(
                        rf"\b(?:uses?|using|appl(?:y|ies)|via|with|by|considered) (?:the )?{re.escape(obj)}\b",
                        _affirmed(part),
                    )):
                        continue
            if text := _affirmed(part):
                yield text


def _mention_forms(phrase: str) -> Iterable[str]:
    yield phrase
    for expanded, short in _ABBREVIATIONS:
        if _contains(phrase.casefold(), expanded):
            yield re.sub(rf"\b{expanded}\b", short, phrase, flags=re.IGNORECASE)


def _topic(fragment: str, max_words: int = 7) -> str:
    phrase = re.sub(r"^(?:\b(?:a|an|the|new|our|their)\b\s+)+", "", fragment.strip())
    words = phrase.split()
    if words and words[-1] in _LINKS:
        return ""
    if 1 <= len(words) <= max_words and phrase not in _GENERIC:
        return phrase
    return ""


def _compound(phrase: str) -> str:
    """Use a singular attributive form when appending a title noun."""
    if re.search(_RELATION, phrase, re.IGNORECASE):
        return phrase
    prefix, _, head = phrase.rpartition(" ")
    if head.isupper() or head.endswith(("ss", "is", "us", "cs", "os", "nas")):
        return phrase
    if head in _SINGULAR_HEADS:
        head = _SINGULAR_HEADS[head]
    elif head.endswith("ies"):
        head = f"{head[:-3]}y"
    elif head.endswith(("ches", "shes", "xes", "sses", "zzes")):
        head = head[:-2]
    elif head.endswith("s") and len(head) > 3:
        head = head[:-1]
    return f"{prefix} {head}".strip()


def _record(options: dict[str, int], phrase: str, weight: int) -> None:
    if phrase:
        options[phrase] = max(weight, options.get(phrase, 0))


def _ranked(options: dict[str, int], limit: int) -> list[tuple[str, int]]:
    return sorted(options.items(), key=lambda item: -item[1])[:limit]


def _case_title(phrase: str, capitals: dict[str, str]) -> str:
    words = []
    for index, word in enumerate(phrase.split()):
        if word in capitals:
            words.append(capitals[word])
        elif index and word in _LINKS:
            words.append(word)
        else:
            words.append("-".join(part.capitalize() for part in word.split("-")))
    return " ".join(words)


def _observed_subjects(fragment: str) -> Iterable[str]:
    """Read an observing target and, where explicit, the structure that hosts it."""
    head = _END_TOPIC.split(fragment, maxsplit=1)[0]
    scope = fragment[len(head):].strip()
    location = scope[3:] if scope.startswith("in ") else ""
    for phrase in (fragment, location):
        lead, relation, tail = phrase.partition(" of ")
        structure = _topic(lead)
        if relation and structure and _compound(structure) in _STRUCTURES:
            host = _topic(_END_TOPIC.split(tail, maxsplit=1)[0]).split()
            if not host or _compound(host[-1]) not in _HOST_HEADS:
                continue
            host[-1] = _compound(host[-1])
            yield " ".join([*host, structure])
            if len(host) > 1 and host[0] in _HOST_CONTEXT:
                yield " ".join([*host[1:], structure])
    if not scope.startswith("of "):
        subject = _topic(head)
        if subject and subject.split()[0] not in _LINKS | {"using", "which", "that"}:
            yield subject


def _technique_titles(clauses: list[str], locks: set[str]) -> dict[str, int]:
    """Name the object of a technique only when the brief links them explicitly."""
    titles: dict[str, int] = {}
    for clause in dict.fromkeys(clauses):
        if _TECHNIQUE_REFERENCE.search(clause):
            continue
        use = _TECHNIQUE_USE.match(clause)
        for lock in sorted(locks):
            if clause == lock or clause.startswith(f"{lock} of "):
                _record(titles, _topic(clause, max_words=16), 24)
            action = ""
            if use and clause[use.end():].startswith(f"{lock} "):
                purpose = _TECHNIQUE_PURPOSE.match(clause[use.end() + len(lock) + 1:])
                if purpose:
                    action = purpose[1]
            else:
                for marker in ("using", "via", "with", "by"):
                    lead, match, tail = clause.partition(f" {marker} {lock}")
                    if match:
                        context = not tail or re.match(r" (?:at|during|throughout|with|over) ", tail)
                        if context and not _OTHER_ACTION.search(lead):
                            action = lead
                        break
            if subject := _TECHNIQUE_ACTION.match(action):
                _record(titles, lock, 19)
                for observed in _observed_subjects(subject[1]):
                    _record(titles, f"{lock} of {observed}", 24)
    return titles


def _site_modifier(fragment: str) -> str:
    place = _topic(fragment)
    if place in _LAYER_NAMES:
        return _LAYER_NAMES[place]
    words = place.split()
    if len(words) > 1 and words[0] in _SITE_MODIFIERS and _compound(words[-1]) in _PHYSICAL_HEADS:
        return words[0]
    return ""


def _locked_object(fragment: str, terms: tuple[str, ...]) -> tuple[str, str] | None:
    """Bind the lock to a direct noun phrase or an explicit 'quantity of object'."""
    # Keep an explicit object intact even when it includes a connector
    # such as "of" that ordinarily separates the quantity and its referent.
    if any(term in _LINKS for term in terms):
        tokens = re.sub(r"^(?:the|a|an) ", "", fragment).split()
        if tuple(map(_compound, tokens[:len(terms)])) == terms:
            return "", " ".join(tokens[len(terms):])
    lead = _END_TOPIC.split(fragment, maxsplit=1)[0]
    words = _topic(lead).split()
    tail = fragment[len(lead):].strip()
    if tuple(map(_compound, words)) == terms[-1:] and tail.startswith("of "):
        referent = _END_TOPIC.split(tail[3:], maxsplit=1)[0]
        origin = tuple(map(_compound, _topic(referent).split()))
        qualifiers = terms[:-1]
        prefix = _site_modifier(referent)
        if prefix and prefix != terms[0]:
            origin = origin[1:]
        else:
            prefix = ""
        head = origin[len(qualifiers):]
        physical = not head or (len(head) == 1 and head[0] in _PHYSICAL_HEADS)
        if origin and origin[:len(qualifiers)] == qualifiers and physical:
            return prefix, tail[3 + len(referent):].strip()
    if tuple(map(_compound, words[-len(terms):])) == terms:
        return " ".join(words[:-len(terms)]), tail
    return None


def _locked_prefixes(
    clauses: list[str], target: str, locks: tuple[str, ...],
    banned: tuple[str, ...], capitals: dict[str, str],
) -> list[str]:
    """Complete a locked object through an action and its local subject context."""
    suffixes = [
        (lock, tuple(_compound(word) for word in _WORD.findall(lock.casefold())))
        for lock in locks
    ]
    suffixes = [(lock, terms) for lock, terms in suffixes if 0 < len(terms) < len(target)]
    if not suffixes:
        return []
    activities = [
        (re.compile(rf"\b(?:{pattern})\b"), verb, {_compound(noun.casefold()) for noun in nouns})
        for pattern, verb, nouns in _ACTIVITIES
        if any(label[0].lower() == target[0] for label in (verb, *nouns))
    ]
    drafts: dict[str, None] = {}
    considered: set[str] = set()
    for clause in dict.fromkeys(clauses):
        for pattern, verb, nouns in activities:
            for action in pattern.finditer(clause):
                before = clause[max(0, action.start() - 180):action.start()].strip()
                if before and before not in {"a", "an", "the"} and not _PURPOSE.search(before):
                    continue
                after = clause[action.end():action.end() + 240].strip()
                relation = re.match(r"^(of|for) ", after)
                fragment = after[relation.end():] if relation else after
                if verb == "Mapping":
                    fragment = re.sub(r"^(?:the )?(?:spatial )?distribution of ", "", fragment)
                labels = [verb]
                if relation and _compound(action[0]) in nouns:
                    labels.append(f"{action[0]} {relation[1]}")
                for lock, terms in suffixes:
                    anchored = _locked_object(fragment, terms)
                    if anchored is None:
                        continue
                    qualifier, tail = anchored
                    if not qualifier:
                        if site := _SITE.match(tail):
                            qualifier = _site_modifier(_END_TOPIC.split(site[1], maxsplit=1)[0])
                        elif not tail and (site := _OBSERVED_SITE.search(before)):
                            # Use the observed material before any host location.
                            material = _END_TOPIC.split(site["site"], maxsplit=1)[0]
                            qualifier = _site_modifier(material.removeprefix("diffuse "))
                    for label in labels:
                        if label[0].lower() != target[0]:
                            continue
                        for modifier in dict.fromkeys((qualifier, "")):
                            prefix = _case_title(f"{label} {modifier}".casefold(), capitals)
                            phrase = f"{prefix} {lock}"
                            if phrase in considered:
                                continue
                            considered.add(phrase)
                            if matches_constraints(phrase, locks, banned) and align(target, phrase, 0):
                                drafts[phrase] = None
                                if len(drafts) == _MAX_DRAFTS:
                                    return list(drafts)
    return list(drafts)


def _rough_cost(phrase: str, target: str) -> tuple[int, int]:
    """Estimate internal letters and skip costs without validating an alignment."""
    folded = phrase.casefold()
    letters = iter(folded)
    if not folded.startswith(target[0]) or not all(char in letters for char in target):
        return len(target) + 1, 0
    words = re.findall(r"[^\W\d_]+", folded)
    states: dict[int, tuple[int, int]] = {}
    for word_index, word in enumerate(words):
        skip = int(word not in _LINKS)
        # An unused content word contributes a skip. Once a word has been
        # entered, subsequent selected characters in it cost internal letters.
        used: dict[int, tuple[int, int]] = {}
        for index, char in enumerate(word):
            if word_index == 0 and index == 0:
                used[1] = (0, 0)
                continue
            for matched in range(len(target) - 1, -1, -1):
                if char != target[matched]:
                    continue
                if matched in states:
                    internal, skipped = states[matched]
                    candidate = (internal + (index != 0), skipped)
                    used[matched + 1] = min(candidate, used.get(matched + 1, candidate))
                if matched in used:
                    internal, skipped = used[matched]
                    candidate = (internal + 1, skipped)
                    used[matched + 1] = min(candidate, used.get(matched + 1, candidate))
        states = {
            matched: (cost[0], cost[1] + skip)
            for matched, cost in states.items()
        }
        for matched, cost in used.items():
            states[matched] = min(cost, states.get(matched, cost))
    return states.get(len(target), (len(target) + 1, len(words)))


def _source_options(clauses: list[str]) -> tuple[
    dict[str, int], dict[str, int], dict[str, int],
    list[tuple[tuple[int, int], str, tuple[str, ...]]], dict[str, set[str]],
]:
    topics: dict[str, int] = {}
    methods: dict[str, int] = {}
    details: dict[str, int] = {}
    activities = []
    activity_topics: dict[str, set[str]] = {}
    for sentence_number, text in enumerate(clauses):
        action_starts = {}
        for pattern, verb, nouns in _ACTIVITIES:
            match = re.search(rf"\b(?:{pattern})\b", text)
            if match:
                action_starts[match.start()] = match.end()
                tail = re.sub(r"^\s*(?:of|for)\s+", "", text[match.end():]).strip()
                subject_fragment = _END_TOPIC.split(tail, maxsplit=1)[0]
                subject = _topic(subject_fragment)
                position = (sentence_number, match.start())
                activities.append((position, verb, nouns))
                _record(topics, subject, 13)
                if subject:
                    subjects = activity_topics.setdefault(verb, set())
                    subjects.add(subject)
                    context = tail[len(subject_fragment):].strip()
                    if field := _FIELDS.match(context):
                        qualified = f"{field[1]} {subject}"
                        subjects.add(qualified)
                        _record(topics, qualified, 15)
                    if verb == "Fitting" and context.startswith("to "):
                        fitted = _topic(_END_TOPIC.split(context[3:], maxsplit=1)[0])
                        if fitted:
                            subjects.add(fitted)
                            _record(topics, fitted, 13)
        for group in _SUBJECTS:
            matches = [term for term in group if _contains(text, term)]
            if matches:
                for term in group:
                    _record(topics, term.lower(), 11 if term in matches else 9)
        for group in _METHODS:
            matches = [term for term in group if _contains(text, term)]
            if matches:
                for term in group:
                    _record(methods, term.lower(), 5 if term in matches else 4)
        for match in re.finditer(_RELATION, text):
            relation = match.group()
            fragment = text[match.end():].strip()
            start = len(text) - len(fragment)
            if relation in {"using", "via", "with"}:
                _record(methods, _topic(_END_METHOD.split(fragment, maxsplit=1)[0]), 5)
            if relation in {"using", "via", "with", "by"}:
                if end := action_starts.get(start):
                    argument = _topic(_END_METHOD.split(text[end:].strip(), maxsplit=1)[0])
                    _record(methods, argument, 6)
            elif relation in {"in", "on", "around", "from", "across", "toward", "towards", "at"}:
                placement = _topic(_END_DETAIL.split(fragment, maxsplit=1)[0])
                if placement and not re.match(r"^(?:a|the|some|various)$", placement):
                    _record(details, f"{relation} {placement}", 6)
            elif relation in {"of", "for"}:
                if start not in action_starts:
                    lead = _END_TOPIC.split(fragment, maxsplit=1)[0]
                    subject = _topic(lead)
                    if subject not in {"a", "an", "the"}:
                        _record(topics, subject, 8)
                    if subject and fragment.startswith(f"{lead} of "):
                        nested = fragment[len(lead) + 4:]
                        argument = _topic(_END_TOPIC.split(nested, maxsplit=1)[0])
                        if argument:
                            _record(topics, _topic(f"{subject} of {argument}"), 11)
        if not topics:
            _record(topics, _topic(_END_TOPIC.split(text, maxsplit=1)[0]), 5)

    source_words = set(" ".join(clauses).split())
    for platform in _PLATFORMS:
        if platform.casefold() in source_words:
            _record(details, f"in {platform.lower()}", 6)
    unique_activities = {}
    for activity in sorted(activities, key=lambda activity: activity[0]):
        unique_activities.setdefault(activity[1], activity)
    for subjects in activity_topics.values():
        for group in _SUBJECTS:
            if subjects.intersection(term.casefold() for term in group):
                subjects.update(term.casefold() for term in group)
    return topics, methods, details, list(unique_activities.values())[:3], activity_topics


def propose(request: Request) -> list[str]:
    """Return a ranked shortlist of draft names for independent validation."""
    source = request.description
    target = request.target.lower()
    if not re.fullmatch(r"[a-z]{2,16}", target):
        return []
    if len(request.locks) == 2:
        from .compose import paired_titles

        paired = paired_titles(request)
        if paired is not None:
            return paired
    clauses = list(_clauses(source))
    topics, methods, details, activities, activity_topics = _source_options(clauses)
    locks = tuple(lock.strip() for lock in request.locks if lock.strip())
    lock_keys = {lock.casefold() for lock in locks}
    technique_locks = {lock for lock in lock_keys if lock.split()[-1] in _OBSERVING_TECHNIQUES}
    technique_titles = _technique_titles(clauses, technique_locks) if technique_locks else {}
    capitals = {
        word.casefold(): word
        for word in _WORD.findall(source)
        if len(word) > 1 and word[0].isupper() and word[1].isupper()
    }
    for proper in (
        *_PLATFORMS,
        *(short for _, short in _ABBREVIATIONS),
        "HI", "H", "I", "II", "X-ray", "MCMC", "PCA", "SPH", "ML", "AO", "GPs",
    ):
        capitals[proper.casefold()] = proper

    for key in sorted(lock_keys):
        if key in methods:
            _record(methods, key, 9)
        elif key.startswith(("in ", "from ", "around ", "with ")):
            _record(details, key, 9)
        else:
            _record(topics, key, 17)

    software = bool(_SOFTWARE.search(" ".join(clauses)))
    instruments = ("Framework", "Toolkit", "Package") if software else ()
    modifiers = list(dict.fromkeys(
        _METHOD_MODIFIERS[method] for method in methods if method in _METHOD_MODIFIERS
    ))[:3]
    bases: dict[str, int] = {}
    for subject, weight in _ranked(topics, 9):
        for mention in _mention_forms(subject):
            _record(bases, mention, weight)
            compound = mention if mention.casefold() in lock_keys else _compound(mention)
            for position, (_, verb, nouns) in enumerate(activities):
                if subject not in activity_topics.get(verb, ()):
                    continue
                benefit = weight + 6 - position
                if verb:
                    _record(bases, f"{verb} {mention}", benefit)
                for noun in nouns:
                    if noun and not _contains(mention.casefold(), noun):
                        _record(bases, f"{compound} {noun}", benefit)
                        if noun != verb:
                            relation = "for" if noun == "Search" else "of"
                            _record(bases, f"{noun} {relation} {mention}", benefit - 2)
                        for modifier in modifiers:
                            _record(bases, f"{modifier} {compound} {noun}", benefit + 3)
                            _record(bases, f"{modifier} {noun} of {mention}", benefit + 1)
                        for instrument in instruments:
                            _record(bases, f"{instrument} for {compound} {noun}", benefit - 2)
            for instrument in instruments:
                _record(bases, f"{instrument} for {mention}", weight + 1)

    drafts = dict(technique_titles)
    for sentence in clauses:
        # A concise brief may already read as a title, including coordinated
        # topics that the shorter topic fragments would otherwise split.
        title = _topic(sentence, max_words=16)
        _record(drafts, title, 16)

    suffixes = _ranked(details, 8)
    techniques = _ranked(methods, 4)
    for _, verb, nouns in activities:
        for option, weight in techniques:
            for label in dict.fromkeys((verb, *nouns[:1])):
                if label:
                    for relation in ("with", "using", "via"):
                        _record(drafts, f"{label} {relation} {option}", weight + 7)
    for base, weight in _ranked(bases, 120):
        _record(drafts, base, weight)
        for detail, detail_weight in suffixes:
            for mention in _mention_forms(detail):
                _record(drafts, f"{base} {mention}", weight + detail_weight)
        for method, method_weight in techniques:
            modifier = _METHOD_MODIFIERS.get(method, "")
            if _contains(base.casefold(), method) or (modifier and _contains(base.casefold(), modifier)):
                continue
            _record(drafts, f"{base} with {method}", weight + method_weight)
            _record(drafts, f"{base} using {method}", weight + method_weight - 1)
            for detail, detail_weight in suffixes[:3]:
                _record(drafts, f"{base} with {method} {detail}", weight + method_weight + detail_weight)

    scored = []
    locked_words = Counter(
        _compound(word) for lock in locks for word in _WORD.findall(lock.casefold())
    )
    for draft, weight in drafts.items():
        if not draft or len(draft) > 256:
            continue
        name = _case_title(draft.casefold(), capitals)
        # Locks retain the user's original typography and can serve as a
        # topic, location, or method. A remaining single lock can be added
        # as context if it could not fill a role in the draft.
        missing = [lock for lock in locks if not _contains(name.casefold(), lock)]
        variants = [name]
        if len(missing) == 1:
            variants.extend((f"{name} with {missing[0]}", f"{missing[0]} for {name}"))
        for variant in variants:
            for lock in locks:
                variant = re.sub(rf"(?<!\w){re.escape(lock)}(?!\w)", lambda _: lock, variant, flags=re.IGNORECASE)
            if not matches_constraints(variant, locks, request.banned):
                continue
            folded = variant.casefold()
            # A technique-first name needs an explicit link to the subject.
            if folded not in technique_titles and any(
                folded == lock or folded.startswith(f"{lock} ") for lock in technique_locks
            ):
                continue
            words = [
                _compound(word) for word in _WORD.findall(folded)
                if word not in _LINKS
            ]
            if any(count > max(1, locked_words[word]) for word, count in Counter(words).items()):
                continue
            internal, skipped = _rough_cost(variant, target)
            if internal > len(target):
                continue
            overflow = max(0, internal - request.max_internal) if request.max_internal is not None else 0
            if request.max_internal == 0:
                overflow += skipped
            score = weight - 5 * internal - 4 * skipped - 2 * (variant != name and len(missing) == 1)
            scored.append(((overflow, -score, len(variant), variant), variant, tuple(words)))

    scored.sort()
    shortlist = {}
    for _, phrase, words in scored:
        shortlist.setdefault(words, phrase)
    drafts = list(shortlist.values())[:_MAX_DRAFTS]
    # Keep the existing shortlist when it already contains a strict answer.
    if request.max_internal == 0 and locks and not any(align(target, name, 0) for name in drafts):
        prefixes = _locked_prefixes(clauses, target, locks, request.banned, capitals)
        drafts = list(dict.fromkeys(prefixes + drafts))[:_MAX_DRAFTS]
    return drafts
