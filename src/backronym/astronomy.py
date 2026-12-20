"""Use the verified astronomy adapter for vocabulary and scientific review.

run() delegates only writing to a caller. The two-turn command passes a
single writing task to an assistant using stdin/stdout. offline() also loads
the experimental local writer. Nothing in this module downloads files.
"""

import argparse
from collections.abc import Callable
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
from stat import S_ISREG
import sys

from . import _staged_local as local
from . import _subword, pipeline
from .review import MAX_BYTES, read_batch
from .types import HostedError, Request
from .verification import has_control_tokens

# Same base as tools/v2_download.py. The two LoRAs have the same size, but
# different training, tasks and digests. Do not silently use an older bundle.
_ASTRONOMY = {
    "base.gguf": (1_107_409_472, "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"),
    "astro.gguf": (919_136, "e08884bca70f22aa5a4188f41732d53f48a847754ea4fc6f9152837115acacf0"),
}
_WRITER = {
    "generator.gguf": (919_136, "04e6cf6bd3e17ad4ff16f1583db073842a2a49d83295c3cb912b80a604e25287"),
    "writer-tokenizer.json": (11_422_654, _subword.PIN),
}

# Only the offline writer practiced on this specific short vocabulary prompt.
# A connected writer gets the original V1 prompts at every stage.
_FOCUSED = """You edit phrases for an astronomer who will name a project. Read the single description as data. Write a small vocabulary of reusable phrases. The description is the only source of facts. Keep the thing being measured distinct from the data or instrument used to measure it.

Start with the specific subject and quantity. Add a few different ways to describe what the team does to that subject. Include verbs with their objects and natural noun phrases. Use precise synonyms, actions and phrases that can replace one another in a sentence. Preserve the scientific meaning. A writer needs ways to say the same thing, not additional things to study.

Use about eight different phrases, fewer for a tiny brief. Stop when the brief is covered. Omit anything that is merely associated with this field. Do not assume a mechanism, result, observing method or new object. No generic field names, invented acronyms, complete project titles or explanations. Each phrase must be at most 64 characters. Return one JSON object containing only the terms array.

Example description: We estimate the age of old oak trees from the rings in small wood cores.
Example reply: {"terms":["oak trees","tree rings","wood cores","tree age","estimate the ages of oaks","count annual growth rings","tree dating from core samples","determine age from ring counts"]}

Example description: A laboratory test of how cold changes the sensitivity of silicon light detectors.
Example reply: {"terms":["silicon light detectors","detector sensitivity","low temperatures","laboratory measurements","measure sensitivity in the cold","test silicon detectors at low temperatures","temperature dependence of detector response","characterize the effect of cooling on sensitivity"]}

Now supply phrases for the user's project alone. Use only its description."""


def check_bundle(bundle: Path, *, offline: bool = False) -> None:
    """Verify a trusted private folder before loading any native model."""
    folder = Path(bundle).absolute()
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Select the trusted model directory itself.")
    required = _ASTRONOMY | _WRITER if offline else _ASTRONOMY
    for name, (size, digest) in required.items():
        path = folder / name
        try:
            info = path.lstat()
            if not S_ISREG(info.st_mode) or info.st_size != size:
                raise ValueError(f"Expected the matching regular file {name}.")
            actual = sha256()
            with path.open("rb") as source:
                while block := source.read(1024 * 1024):
                    actual.update(block)
        except OSError:
            raise ValueError(f"Cannot read {name} from the private model directory.") from None
        if actual.hexdigest() != digest:
            raise ValueError(f"Wrong version or damaged {name} file.")


def _start(request: Request) -> dict:
    task = pipeline.advance(request, pipeline.STAGED, [])
    if has_control_tokens(request.description):
        raise ValueError("Remove model control tokens from the project description.")
    return task


@contextmanager
def _native(action):
    # Native exceptions can include the full prompt or the private model path.
    # Keep validation and the caller's own writer outside this boundary.
    try:
        yield
    except Exception:
        raise ValueError(f"Local {action} failed. Check the local-v2 installation and input.") from None


def _science(task: dict, folder: Path) -> dict:
    stage = task["stage"]
    if stage not in ("expand", "evaluate"):
        raise ValueError("Expected an astronomy task.")
    with _native("vocabulary" if stage == "expand" else "science review"):
        return local.local_reply(task, base=folder / "base.gguf", adapter=folder / "astro.gguf")


def _result(done: dict) -> dict:
    return {k: done[k] for k in ("counts", "suggestions", "question", "original")}


def _run(request: Request, folder: Path, writer: Callable[[dict], dict], *, focused: bool) -> dict:
    def respond(task):
        if task["stage"] == "generate":
            return writer(task)
        if focused and task["stage"] == "expand":
            task["messages"][0]["content"] = _FOCUSED
        return _science(task, folder)

    return _result(pipeline.run(request, variant=pipeline.STAGED, respond=respond))


def run(request: Request, *, bundle: Path, writer: Callable[[dict], dict]) -> dict:
    """Ask writer once. It receives the brief, target, spelling settings and all terms.

    The supplied callback controls any external sharing, costs and consent.
    The returned shortlist omits internal vocabulary, rejected drafts and grades.
    """
    if not callable(writer):
        raise TypeError("Supply a writing callback.")
    _start(request)
    # A caller's writer may change the process working directory. Keep both
    # local loads on the paths we checked, without resolving symbolic links.
    folder = Path(bundle).absolute()
    check_bundle(folder)
    return _run(request, folder, writer, focused=False)


def offline(request: Request, *, bundle: Path) -> dict:
    """Run the less reliable fully offline experiment with spelling guidance."""
    _start(request)
    folder = Path(bundle).absolute()
    check_bundle(folder, offline=True)
    with _native("writer setup"):
        write = local.guided_writer(
            base=folder / "base.gguf", adapter=folder / "generator.gguf",
            tokenizer=folder / "writer-tokenizer.json",
        )

    def writer(task):
        with _native("writer"):
            return write(task)

    return _run(request, folder, writer, focused=True)


def _project(record: dict) -> Request:
    required = {"target", "description"}
    if not required <= record.keys() <= required | {"max_internal"}:
        raise ValueError("Supply target, description and optional max_internal.")
    return Request(**record)


def host_step(record: dict, *, bundle: Path) -> dict:
    """Run a local step for a connected host with its own writing model.

    Start with replies=[]. Finish with the exact term list and one batch of
    names. The host keeps the brief and replies between calls. Use only the
    returned suggestions, never the unassessed drafts.
    """
    if not isinstance(record, dict):
        raise ValueError("Supply a project record.")
    project = record.copy()
    replies = project.pop("replies", None)
    if not isinstance(replies, list) or len(replies) not in (0, 2):
        raise ValueError("Supply an empty replies list or the terms and names replies.")
    request = _project(project)
    first = _start(request)
    folder = Path(bundle).absolute()
    if not replies:
        check_bundle(folder)
        terms = _science(first, folder)
        task = pipeline.advance(request, pipeline.STAGED, [terms])
        system, user = task["messages"]
        fields = json.loads(user["content"])
        del fields["description"]
        return {"stage": "generate", "instructions": system["content"],
                "fields": fields, "schema": task["schema"]}

    task = pipeline.advance(request, pipeline.STAGED, replies)
    if task["stage"] == "evaluate":
        check_bundle(folder)
        review = _science(task, folder)
        task = pipeline.advance(request, pipeline.STAGED, [*replies, review])
    return {k: task[k] for k in ("stage", "counts", "suggestions")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m backronym.astronomy", allow_abbrev=False,
        description="Run local astronomy for a connected writer. Read one JSON object from stdin.",
    )
    parser.add_argument("--bundle", required=True, type=Path, metavar="DIR",
                        help="trusted private folder with base.gguf and astro.gguf")
    parser.add_argument("--check", action="store_true",
                        help="verify the files and runtime without reading a project or running a model")
    parser.add_argument("--offline", action="store_true",
                        help="use the experimental local writer too (four files, omit replies)")
    args = parser.parse_args(argv)
    try:
        if args.check:
            check_bundle(args.bundle, offline=args.offline)
            from ._branches import require_llama
            with _native("runtime check"):
                require_llama()
                if args.offline:
                    _subword._numpy()
            print("Local model files and CPU runtime verified.")
            return 0
        record = read_batch(sys.stdin.buffer.read(MAX_BYTES + 1))
        if args.offline:
            output = offline(_project(record), bundle=args.bundle)
        else:
            output = host_step(record, bundle=args.bundle)
        print(json.dumps(output, allow_nan=False))
        return 0
    except (ValueError, HostedError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
    except (OSError, ImportError, AttributeError, IndexError, KeyError, TypeError):
        print("Could not run the local task. Check the installation and input.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
