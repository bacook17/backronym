"""Offline generation with a task adapter and its matching vocabulary."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import re
import zlib
from zipfile import BadZipFile

from .align import _CONNECTORS
from .astro import LocalModel, chat
from ._guided import generate as guided_names
from .creation import create, specification
from .types import Request


_SYSTEM = (
    "Write one concise, natural name for an astronomy project. "
    "Use the project's own scientific wording. Focus on what is being studied or measured. "
    "Do not invent other observations, physical effects or methods. "
    "Write a complete, readable phrase with connecting words, in title case. "
    "Return only the name."
)
_WRITER_SYSTEM = (
    "Write one short, natural astronomy project name. Spell the acronym in order, "
    "starting with the first initial. Prefer word initials. Extra words are fine. "
    "Return only the name."
)
_TOKENIZER = "writer-tokenizer.json"


def prompt(req: Request, hints: tuple[str, ...]) -> str:
    """The decoder handles the acronym and spelling budget outside the prompt."""
    words = "\nOptional vocabulary: " + ", ".join(hints) if hints else ""
    return chat(_SYSTEM, "Project: " + req.description + words)


def writer_prompt(req: Request, hints: tuple[str, ...]) -> str:
    """Match the examples used to teach the writer about the requested letters."""
    cap = "any" if req.max_internal is None else str(req.max_internal)
    words = "\nOptional vocabulary: " + ", ".join(hints) if hints else ""
    return chat(_WRITER_SYSTEM, f"Project: {req.description}{words}\nAcronym: {req.target}\n"
                                f"Internal letters allowed: {cap}")


@dataclass(frozen=True)
class Bundle:
    """The generator and reviewer each load a different adapter on the same base."""

    base: Path
    astronomy: Path
    generator: Path
    vocabulary: Path

    @classmethod
    def open(cls, folder: Path):
        files = [folder / name for name in ("base.gguf", "astro.gguf", "generator.gguf")]
        if not all(p.is_file() for p in files):
            raise ValueError("Supply a local folder with base.gguf, astro.gguf and generator.gguf.")
        vocabularies = [folder / "vocabulary.npz", folder / _TOKENIZER]
        present = [path for path in vocabularies if path.is_file()]
        if len(present) != 1:
            raise ValueError(f"Supply exactly one writer vocabulary, either vocabulary.npz or {_TOKENIZER}.")
        return cls(*files, present[0])


def local_create(request: Request, folder: Path, *, concepts=False) -> dict:
    """Keep only one model resident at a time. This path never calls a hosted provider."""
    req = specification(request)
    bundle = Bundle.open(folder)
    subwords = bundle.vocabulary.name == _TOKENIZER
    if subwords:
        from . import _subword
        vocabulary = _subword.Pieces.load(bundle.vocabulary)
    else:
        vocabulary = Vocabulary.load(bundle.vocabulary)

    def generate(spec, hints):
        with closing(LocalModel(bundle.base, bundle.generator)) as model:
            if subwords:
                return _subword.generate(model.model, spec, writer_prompt(spec, hints), vocabulary)
            return draft(model, vocabulary, spec, hints)

    def expand(brief):
        with closing(LocalModel(bundle.base, bundle.astronomy)) as model:
            return model.expand(brief)

    def evaluate(brief, names):
        with closing(LocalModel(bundle.base, bundle.astronomy)) as model:
            # Names are known, so check their actual token lengths in evaluate().
            return model.evaluate(brief, names)

    return create(req, expand=expand if concepts else None, generate=generate, evaluate=evaluate)


class Vocabulary:
    """Order scientific word choices by association with a project in a local topic model."""

    def __init__(self, words, factors, idf, norms, counts):
        self.words = words
        self.index = {word: i for i, word in enumerate(words)}
        self.factors = factors
        self.idf = idf
        self.norms = norms
        self.counts = counts

    @classmethod
    def load(cls, path: Path):
        """Read plain NumPy arrays. No training documents or pickled objects are needed."""
        try:
            import numpy as np
        except ImportError:
            raise RuntimeError("Install the local-v2 extra to use an offline model bundle.") from None

        try:
            with path.open("rb") as stream, np.load(stream, allow_pickle=False) as data:
                words = data["words"]
                factors, idf, norms, counts = (data[k] for k in ("factors", "idf", "norms", "counts"))
            if not all(isinstance(a, np.ndarray) for a in (words, factors, idf, norms, counts)):
                raise ValueError
            if words.ndim != 1 or words.dtype.kind != "U" or not 0 < len(words) <= 100_000:
                raise ValueError
            terms = words.tolist()
            if len(set(terms)) != len(terms) or not all(re.fullmatch("[a-z]{2,24}", w) for w in terms):
                raise ValueError
            if factors.ndim != 2 or factors.shape[0] != len(words) or not 1 <= factors.shape[1] <= 1024:
                raise ValueError
            for array in (factors, idf, norms, counts):
                if array.dtype.kind not in "fiu" or array.dtype.itemsize > 8 or not np.isfinite(array).all():
                    raise ValueError
            if not all(a.shape == words.shape and (a > 0).all() for a in (idf, norms, counts)):
                raise ValueError
            return cls(terms, factors.astype(float), idf.astype(float), norms.astype(float), counts.astype(float))
        except (BadZipFile, EOFError, OSError, TypeError, ValueError, KeyError, zlib.error):
            raise ValueError("Supply a compatible local vocabulary.npz file.") from None

    def related(self, supplied: list[str]) -> list[str]:
        import numpy as np

        ids = sorted({self.index[w.lower()] for w in supplied if w.lower() in self.index})
        if ids:
            vector = self.idf[ids] @ self.factors[ids]
            scores = (self.factors @ vector) / self.norms
        else:
            scores = self.counts
        order = np.argsort(-scores, kind="stable")
        return [self.words[i].capitalize() for i in order if scores[i] > 0]


# Common ways of naming a project, including verbs dropped from the scientific vocabulary.
_FRAMING = (
    "Analysis Atlas Automated Catalog Census Characterization Code Comparison Detection "
    "Detecting Discovery Dynamics Estimation Estimates Estimator Evolution Experiment "
    "Exploration Finding Following Formation Imaging Inference Investigation Investigating "
    "Mapping Maps Measuring Measurements Modeling Monitoring Observations Observing "
    "Origins Population Prediction Probing Properties Project Rates Reconstruction "
    "Resolving Search Simulation Study Survey Tool Tracking Tracing Variability"
).split()
_COMMON = frozenset((
    "also are about across after among before behind between both can could each find from "
    "have how into is it many more other our over should some than that the their them these they "
    "this those through under use used uses using was we were what when where which will with would"
).split()) | _CONNECTORS
_TOKEN = re.compile(r"(?<![\\\w])(?:[A-Za-z]{2,22}|[Xx](?=-[Rr]ays?\b))(?!\w)")


def _words(text: str) -> list[str]:
    # Keep scientific capitalization such as SNe and eROSITA. Hyphens divide words.
    return list(dict.fromkeys(
        word.capitalize() if word.islower() else word
        for word in _TOKEN.findall(text)
        if word.lower() not in _COMMON and (len(word) != 2 or not word.islower())
    ))


def draft(model, vocabulary: Vocabulary, req: Request, hints: tuple[str, ...]) -> list[str]:
    """Keep full words, including inflections outside the highest-ranked terms."""
    supplied = _words(" ".join((req.description, *hints)))
    related = vocabulary.related(supplied)
    candidates = dict.fromkeys(supplied[:160] + _FRAMING + related[:8192] + sorted(_CONNECTORS))
    words = [w for w in candidates if (w.lower() not in _COMMON or w in _CONNECTORS)
             and w.upper() != req.target and re.fullmatch("[A-Za-z]{1,24}", w)]
    return guided_names(model.model, req, words, prompt(req, hints))
