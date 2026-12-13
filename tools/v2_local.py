"""Record one offline attempt per V2 project with an existing local GGUF."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic

from backronym import hosted
from backronym.models import _load_model
from v2 import PROJECTS, evaluation_projects, prompts


def record(model, projects, stage, checkpoint, *, progress=None, demonstrations=False):
    suite = prompts(projects, demonstrations=demonstrations)
    settings = {"temperature": 0.4, "max_tokens": 896, "seed": 42}
    run = {"suite_sha256": suite["suite_sha256"], "stage": stage, "checkpoint": checkpoint,
           "prompt": suite["prompt"], "usage": {},
           "settings": settings, "replies": {}, "failures": {}, "seconds": {}}
    for number, project in enumerate(projects, 1):
        if progress:
            progress(f"Starting project {number}/{len(projects)}")
        key = project["target"]
        schema = suite["rules"][key]["schema"]
        start = monotonic()
        try:
            response = model.create_chat_completion(
                messages=suite["cases"][key],
                response_format={"type": "json_object", "schema": schema}, **settings,
            )
            usage = response.get("usage") if isinstance(response, dict) else None
            if isinstance(usage, dict):
                run["usage"][key] = {
                    name: usage[name] for name in ("prompt_tokens", "completion_tokens")
                    if type(usage.get(name)) is int and usage[name] >= 0
                }
            reply = hosted._completion(response)
        except hosted.HostedError as error:
            reply = None
            run["failures"][key] = str(error)
        except (RuntimeError, ValueError, OSError) as error:
            # Runtime messages can contain the prompt or a local path.
            reply = None
            run["failures"][key] = type(error).__name__
        run["replies"][key] = reply
        run["seconds"][key] = round(monotonic() - start, 3)
        if progress:
            status = "failed" if reply is None else "received"
            progress(f"Project {number}/{len(projects)} {status} in {run['seconds'][key]:.1f}s")
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="trusted local GGUF file")
    parser.add_argument("stage", choices=("base", "astronomy", "naming", "combined"))
    parser.add_argument("output", type=Path, help="new private JSON file under data/")
    parser.add_argument("--projects", type=Path, default=PROJECTS, help="local evaluation suite")
    parser.add_argument("--demonstrations", action="store_true",
                        help="include the same four public worked examples before every project")
    args = parser.parse_args()
    try:
        projects = evaluation_projects(args.projects)
    except (OSError, TypeError, KeyError, ValueError) as error:
        parser.error(str(error))
    if args.output.exists():
        parser.error("Choose a fresh output path.")
    h = sha256()
    with args.model.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    model = _load_model(str(args.model.resolve()))
    try:
        run = record(model, projects, args.stage, h.hexdigest(), demonstrations=args.demonstrations,
                     progress=lambda text: print(text, file=sys.stderr, flush=True))
    except (OSError, TypeError, KeyError, ValueError) as error:
        parser.error(str(error))
    import llama_cpp
    run["runtime"] = {"llama_cpp": llama_cpp.__version__, "context": model.n_ctx()}
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(run, output, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
