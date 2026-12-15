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
    parser.add_argument("brief", help="Description of the project")
    parser.add_argument("--model", type=Path, required=True, help="Local Qwen3 base GGUF")
    parser.add_argument("--astro", type=Path, required=True, help="Local astronomy adapter GGUF")
    parser.add_argument("--frontier", metavar="MODEL", required=True,
                        help="OpenRouter generator (" + ", ".join(MODELS) + ")")
    parser.add_argument("--concepts", action="store_true", help="Suggest vocabulary before drafting")
    parser.add_argument("--max-internal", type=_max_internal, default=1, help="Internal letters (0–16 or any)")
    parser.add_argument("--json", action="store_true", help="Include draft counts in JSON output")
    args = parser.parse_args(argv)
    try:
        if args.frontier not in MODELS:
            raise ValueError("Choose a supported OpenRouter model. See --help.")
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise ValueError("OpenRouter confirmation requires an interactive terminal.")
        req = specification(Request(args.target, args.brief, max_internal=args.max_internal))
        with closing(LocalModel(args.model, args.astro)) as astro:
            astro.check_brief(req.description)
            result = create(req, generate=frontier(args.frontier, _confirm_openrouter),
                            expand=astro.expand if args.concepts else None, evaluate=astro.evaluate)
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


if __name__ == "__main__":
    raise SystemExit(main())
