"""Collect matched first batches for the offline writer and astronomy reviewer."""

from contextlib import closing
import logging
from pathlib import Path

from backronym import Request, _subword
from backronym._branches import require_llama
from backronym.astro import LocalModel
from backronym.local_creation import Bundle, _TOKENIZER, writer_prompt
from backronym.shortlist import rank, specification, validate_names


_RUN_ERRORS = (ValueError, RuntimeError, OSError, MemoryError)
_LOG = logging.getLogger(__name__)


def collect(request: Request, folder: Path) -> dict[str, dict]:
    """Return the four local entries for one tools.first_batches row.

    Each writer runs once. Reviewers see the same distinct, valid names in
    the same order. Keep raw drafts, including repeats and spelling misses.
    No vocabulary expansion, hosted requests, retries or file writes.
    """
    req = specification(request)
    if req.limit != Request.limit:
        raise ValueError("Use the default shortlist limit for first-batch comparisons.")
    bundle = Bundle.open(folder)
    if bundle.vocabulary.name != _TOKENIZER:
        raise ValueError(f"This comparison requires {_TOKENIZER}.")
    require_llama()
    pieces = _subword.Pieces.load(bundle.vocabulary)
    prompt = writer_prompt(req, ())

    systems = {}
    for writer, plain, reviewed in (
        (None, "unchanged", "astronomy_only"),
        (bundle.generator, "naming_only", "combined"),
    ):
        try:
            with closing(LocalModel(bundle.base, writer)) as model:
                drafts = _subword.generate(model.model, req, prompt, pieces)
        except _RUN_ERRORS as error:
            _LOG.warning("Generation failed for %s and %s (%s)", plain, reviewed, type(error).__name__)
            systems[plain] = {"failed": True}
            systems[reviewed] = {"failed": True}
            continue

        _, names = validate_names(req, drafts)
        for label, reviewer in ((plain, None), (reviewed, bundle.astronomy)):
            batch = {"drafts": drafts.copy()}
            systems[label] = batch
            if not names:
                batch["grades"] = []
                continue
            try:
                with closing(LocalModel(bundle.base, reviewer)) as model:
                    grades = model.evaluate(req.description, names)
                # Validate the grades now. The common report ranks them again when votes arrive.
                rank(req, names, grades)
                batch["grades"] = grades
            except _RUN_ERRORS as error:
                _LOG.warning("Evaluation failed for %s (%s)", label, type(error).__name__)
                batch["failed"] = True
    return systems
