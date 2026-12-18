"""Collect matched first batches for the offline writer and astronomy reviewer."""

from contextlib import closing
from functools import partial
from hashlib import sha256
import logging
from pathlib import Path
from time import monotonic

from backronym import Request, _subword
from backronym._branches import require_llama
from backronym.astro import LocalModel
from backronym.local_creation import Bundle, _TOKENIZER, writer_prompt
from backronym.shortlist import rank, specification, validate_names
from tools.v2_progress import digest, journal, publish


_RUN_ERRORS = (ValueError, RuntimeError, OSError, MemoryError)
_LOG = logging.getLogger(__name__)
_GROUPS = (("base", "unchanged", "astronomy_only"), ("trained", "naming_only", "combined"))


def _request(request):
    req = specification(request)
    if req.limit != Request.limit:
        raise ValueError("Use the default shortlist limit for first-batch comparisons.")
    return req


def _setup(folder):
    bundle = Bundle.open(folder)
    if bundle.vocabulary.name != _TOKENIZER:
        raise ValueError(f"This comparison requires {_TOKENIZER}.")
    binding = require_llama()
    return bundle, _subword.Pieces.load(bundle.vocabulary), binding


def _attempt(label, operation):
    # Catch model errors only. A failed journal write must stop the recorder.
    if operation is None:
        return [], None
    try:
        return operation(), None
    except _RUN_ERRORS as error:
        reason = type(error).__name__
        _LOG.warning("Local comparison failed at %s (%s)", label, reason)
        return None, reason


def _collect(req, bundle, pieces, call):
    prompt = writer_prompt(req, ())
    systems = {}
    for writer, plain, reviewed in _GROUPS:
        def generate():
            adapter = bundle.generator if writer == "trained" else None
            with closing(LocalModel(bundle.base, adapter)) as model:
                return _subword.generate(model.model, req, prompt, pieces)

        drafts = call(writer, generate)
        names = validate_names(req, drafts)[1] if drafts is not None else ()
        for label, reviewer in ((plain, None), (reviewed, bundle.astronomy)):
            def evaluate():
                with closing(LocalModel(bundle.base, reviewer)) as model:
                    grades = model.evaluate(req.description, names)
                # The common report ranks these again when votes arrive.
                rank(req, names, grades)
                return grades

            grades = call(label, evaluate if names else None)
            if drafts is None:
                systems[label] = {"failed": True}
            elif grades is None:
                systems[label] = dict(drafts=drafts.copy(), failed=True)
            else:
                systems[label] = dict(drafts=drafts.copy(), grades=grades)
    return systems


def collect(request: Request, folder: Path) -> dict[str, dict]:
    """Return the four local entries for one tools.first_batches row.

    Each writer runs once. Reviewers see the same distinct, valid names in
    the same order. Keep raw drafts, including repeats and spelling misses.
    No vocabulary expansion, hosted requests, retries or file writes.
    """
    req = _request(request)
    bundle, pieces, _ = _setup(folder)
    return _collect(req, bundle, pieces, lambda label, op: _attempt(label, op)[0])


def _file_hash(path):
    checksum = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def _record_call(log, run, number, label, operation):
    step = f"{number}/{label}"
    if step in run["replies"]:
        return run["replies"][step]
    if operation is None:
        # Keep the fixed stage order even when there is nothing to review.
        # No call to reserve. These slots can be reconstructed on resume.
        run["replies"][step] = []
        return []

    run["replies"][step] = None
    run["failures"][step] = "Interrupted"
    log.save(run)
    start = monotonic()
    reply, error = _attempt(label, operation)
    run["seconds"][step] = round(monotonic() - start, 3)
    run["replies"][step] = reply
    if error:
        run["failures"][step] = error
    else:
        del run["failures"][step]
    log.save(run)
    return reply


def record(projects: dict[str, Request], folder: Path, output: Path, *,
           revision: str, resume: bool = False) -> dict:
    """Record local calls once per project. Keep the output and progress file private.

    Use the same immutable software revision, input files and private output
    path to resume. An interrupted model call stays failed. The returned rows
    can go directly to tools.blind_batches.forms.
    """
    if not isinstance(revision, str) or not revision.strip():
        raise ValueError("Identify the fixed software revision.")
    if not isinstance(projects, dict) or not projects or any(
        not isinstance(key, str) or not key.strip() for key in projects
    ):
        raise ValueError("Supply projects keyed by nonempty request IDs.")
    requests = {key: _request(req) for key, req in projects.items()}
    bundle, pieces, binding = _setup(folder)
    files = (bundle.base, bundle.generator, bundle.astronomy, bundle.vocabulary)
    settings = dict(revision=revision, llama_cpp=binding.__version__, numpy=_subword._numpy().__version__,
                    width=_subword.WIDTH, count=_subword.COUNT, limit=Request.limit,
                    sha256={path.name: _file_hash(path) for path in files},
                    prompts_sha256=digest([[k, writer_prompt(r, ())] for k, r in requests.items()]))
    run = dict(settings=settings, replies={}, seconds={}, failures={}, usage={})
    stages = [f"{n}/{label}" for n in range(1, len(requests) + 1) for group in _GROUPS for label in group]

    with journal(output, resume=resume) as log:
        log.start(run, stages)
        rows = []
        for number, (key, req) in enumerate(requests.items(), 1):
            systems = _collect(req, bundle, pieces, partial(_record_call, log, run, number))
            rows.append(dict(id=key, target=req.target, description=req.description,
                             max_internal=req.max_internal, systems=systems))
        result = dict(settings=settings, rows=rows, seconds=run["seconds"], failures=run["failures"])
        publish(output, result)
        return result
