"""Record one offline attempt per V2 project with an existing local GGUF."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import monotonic

from backronym import hosted
from backronym.models import _load_model
from v2 import PROJECTS, evaluation_projects, prompts
from v2_initials import compile_grammar
from v2_template import match_template
from v2_progress import journal, publish


def record(model, projects, stage, checkpoint, *, progress=None, demonstrations=False,
           initials=False, tokenizer=None, runtime=None, log=None):
    suite = prompts(projects, demonstrations=demonstrations, initials=initials)
    prior = model.chat_handler if tokenizer is not None else None
    try:
        return _record(model, projects, stage, checkpoint, suite, progress, initials, tokenizer, runtime, log)
    finally:
        if tokenizer is not None:
            model.chat_handler = prior


def _record(model, projects, stage, checkpoint, suite, progress, initials, tokenizer, runtime, log):
    settings = {"temperature": 0.4, "max_tokens": 896, "seed": 42}
    run = {"suite_sha256": suite["suite_sha256"], "stage": stage, "checkpoint": checkpoint,
           "prompt": suite["prompt"], "usage": {},
           "settings": {**settings, "reset_before_project": True},
           "replies": {}, "failures": {}, "seconds": {}}
    if tokenizer is not None:
        run["template"], run["prompt_tokens_sha256"] = match_template(
            model, tokenizer, suite["cases"].values(), reserve=settings["max_tokens"])
    if initials:
        grammars = {k: compile_grammar(rule["schema"]) for k, rule in suite["rules"].items()}
        run["grammar_sha256"] = {k: pair[1] for k, pair in grammars.items()}
    if runtime is not None:
        run["runtime"] = runtime
    if log is not None:
        log.start(run, list(suite["cases"]))
    for number, project in enumerate(projects, 1):
        key = project["target"]
        if key in run["replies"]:
            if progress:
                state = "interrupted" if run["failures"].get(key) == "Interrupted" else "recorded"
                progress(f"Project {number}/{len(projects)} already {state}, skipping")
            continue
        if progress:
            progress(f"Starting project {number}/{len(projects)}")
        schema = suite["rules"][key]["schema"]
        output = ({"grammar": grammars[key][0]} if initials else
                  {"response_format": {"type": "json_object", "schema": schema}})
        # A shared prefix can change the decode even with the same seed.
        # Keep the loaded weights but give each project a fresh context.
        model.reset()
        if log is not None:
            # Reserve the attempt before inference. A crash cannot earn a retry.
            run["replies"][key] = None
            run["failures"][key] = "Interrupted"
            log.save(run)
            del run["failures"][key]
        start = monotonic()
        try:
            response = model.create_chat_completion(
                messages=suite["cases"][key],
                **output, **settings,
            )
            usage = response.get("usage") if isinstance(response, dict) else None
            if isinstance(usage, dict):
                run["usage"][key] = {
                    name: usage[name] for name in ("prompt_tokens", "completion_tokens")
                    if type(usage.get(name)) is int and usage[name] >= 0
                }
            reply = hosted._completion(response)
            # Reject nonfinite numbers and unpaired surrogates before saving.
            json.dumps(reply, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except hosted.HostedError as error:
            reply = None
            run["failures"][key] = str(error)
        except (RuntimeError, ValueError, OSError) as error:
            # Runtime messages can contain the prompt or a local path.
            reply = None
            run["failures"][key] = type(error).__name__
        run["replies"][key] = reply
        run["seconds"][key] = round(monotonic() - start, 3)
        if log is not None:
            log.save(run)
        if progress:
            status = "failed" if reply is None else "received"
            progress(f"Project {number}/{len(projects)} {status} in {run['seconds'][key]:.1f}s")
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="trusted local GGUF file")
    parser.add_argument("stage", choices=("base", "astronomy", "naming", "combined"))
    parser.add_argument("output", type=Path, help="new private JSON file under data/")
    parser.add_argument("--resume", action="store_true", help="continue the same interrupted recording")
    parser.add_argument("--projects", type=Path, default=PROJECTS, help="local evaluation suite")
    parser.add_argument("--match-tokenizer", type=Path,
                        help="verify against a trusted local naming tokenizer with thinking disabled")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--initials", action="store_true", help="constrain public development titles by initials")
    mode.add_argument("--demonstrations", action="store_true",
                        help="include the same four public worked examples before every project")
    args = parser.parse_args()
    try:
        if args.initials and args.projects.resolve() != PROJECTS.resolve():
            parser.error("Use --initials on the public development suite only.")
        projects = evaluation_projects(args.projects)
    except (OSError, TypeError, KeyError, ValueError) as error:
        parser.error(str(error))
    partial = args.output.with_name(args.output.name + ".progress")
    if args.output.exists() or partial.exists() != args.resume:
        parser.error("Choose a fresh output or use --resume with an unfinished recording.")
    h = sha256()
    with args.model.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    model = _load_model(str(args.model.resolve()))
    import llama_cpp
    runtime = {"llama_cpp": llama_cpp.__version__, "context": model.n_ctx()}
    for key in ("file_type", "quantization_version", "architecture"):
        value = model.metadata.get("general." + key)
        if value is not None:
            runtime["gguf_" + key] = value
    try:
        with journal(args.output, resume=args.resume) as log:
            run = record(model, projects, args.stage, h.hexdigest(),
                         demonstrations=args.demonstrations, initials=args.initials,
                         tokenizer=args.match_tokenizer, runtime=runtime, log=log,
                         progress=lambda text: print(text, file=sys.stderr, flush=True))
            publish(args.output, run)
    except (OSError, TypeError, KeyError, ValueError, ImportError, RuntimeError, sqlite3.Error) as error:
        parser.error(f"Cannot record local run ({type(error).__name__}). Check settings and private progress.")


if __name__ == "__main__":
    main()
