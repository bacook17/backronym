"""Experimental command for creating names with local astronomy evaluation."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sys

from ._payload import MODELS
from ._transport import HostedError
from .astro import LocalModel
from .cli import _confirm_openrouter, _max_internal
from .creation import create, frontier, specification
from .types import Request


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Create astronomy names with a local Qwen3 reviewer and one generation batch.",
        allow_abbrev=False,
    )
    parser.add_argument("target", help="Acronym to spell")
    parser.add_argument("brief", help="Project description, or - to read an offline brief from stdin")
    parser.add_argument("--model", type=Path, help="Local Qwen3 base GGUF for hybrid mode")
    parser.add_argument("--astro", type=Path, help="Local astronomy adapter GGUF for hybrid mode")
    backend = parser.add_mutually_exclusive_group(required=True)
    backend.add_argument("--local", type=Path, metavar="DIR", help="Run offline from a local model bundle")
    backend.add_argument("--frontier", metavar="MODEL",
                        help="OpenRouter generator (" + ", ".join(MODELS) + ")")
    parser.add_argument("--concepts", action="store_true", help="Suggest vocabulary before drafting")
    parser.add_argument("--max-internal", type=_max_internal, default=1, help="Internal letters (0–16 or any)")
    parser.add_argument("--json", action="store_true", help="Include draft counts in JSON output")
    args = parser.parse_args(argv)
    try:
        brief = args.brief
        if brief == "-":
            if args.local is None:
                raise ValueError("Reading a brief from stdin requires --local.")
            text = sys.stdin.read(12_003)
            brief = text.removesuffix("\r\n" if text.endswith("\r\n") else "\n")
        req = specification(Request(args.target, brief, max_internal=args.max_internal))
        if args.local is not None:
            if args.model is not None or args.astro is not None:
                raise ValueError("The local bundle already supplies both model paths.")
            from .local_creation import local_create
            result = local_create(req, args.local, concepts=args.concepts)
        else:
            result = _hybrid(req, args)
    except (HostedError, RuntimeError, ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif result["suggestions"]:
        for name in result["suggestions"]:
            print(f'{name["score"]}/100  {name["marked"]}')
    else:
        print(f'No qualifying names for {result["target"]} in this batch.')
    return 0


def _hybrid(req, args):
    if args.model is None or args.astro is None:
        raise ValueError("Hybrid mode needs --model and --astro.")
    if args.frontier not in MODELS:
        raise ValueError("Choose a supported OpenRouter model. See --help.")
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ValueError("OpenRouter confirmation requires an interactive terminal.")
    with closing(LocalModel(args.model, args.astro)) as astro:
        astro.check_brief(req.description)
        return create(req, generate=frontier(args.frontier, _confirm_openrouter),
                      expand=astro.expand if args.concepts else None, evaluate=astro.evaluate)


if __name__ == "__main__":
    raise SystemExit(main())
