"""Command-line entry point for generating names and launching the local app."""

import argparse
import json
import sys
from pathlib import Path

from .types import Request, Result


def _max_internal(value: str) -> int | None:
    if value.lower() == "any":
        return None
    try:
        count = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a non-negative integer or 'any'") from None
    if count < 0:
        raise argparse.ArgumentTypeError("expected a non-negative integer or 'any'")
    return count


def _generation_parser(prog: str) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=prog,
        allow_abbrev=False,
        description="Find astronomy project names that spell a chosen word.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  backronym TIDES 'Track infrared dust emission in supernovae' "
            "--openrouter openai/gpt-5.4-mini --staged --preview\n"
            "  backronym FRIDAY 'Fit radio interferometric data with autodiff'\n"
            "  backronym FRIDAY --file abstract.txt --lock 'Radio Interferometric Data'\n"
            "  backronym LENS 'Estimate galaxy shapes' --openrouter openai/gpt-5.4-mini --preview\n"
            "  backronym generate WEB -\n"
            "  backronym web --help"
        ),
    )
    parser.add_argument("target", metavar="TARGET", help="word the name should spell")
    description = parser.add_mutually_exclusive_group(required=True)
    description.add_argument(
        "description", nargs="?", metavar="DESCRIPTION", help="project text, or '-' for stdin"
    )
    description.add_argument("--file", metavar="PATH", help="read a UTF-8 project description")
    parser.add_argument(
        "--lock", action="append", default=[], metavar="PHRASE",
        help="keep a word or phrase (repeatable)",
    )
    parser.add_argument(
        "--ban", action="append", default=[], metavar="WORD", help="exclude a word (repeatable)"
    )
    parser.add_argument(
        "--max-internal", type=_max_internal, default=1, metavar="N|any",
        help="allow up to N internal letters, 0 for initials only, or any (default: 1)",
    )
    parser.add_argument(
        "--limit", type=int, choices=range(1, 11), default=5, metavar="1..10",
        help="maximum names to return (default: 5)",
    )
    parser.add_argument("--json", action="store_true", help="print generation results as JSON")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--observed-object", metavar="PHRASE",
        help="answer the offline follow-up with the object studied using the locked technique",
    )
    mode.add_argument("--model", metavar="PATH", help="generate with a local GGUF model")
    mode.add_argument(
        "--terms-model", metavar="PATH", help="extract terms with a local GGUF and compose names"
    )
    mode.add_argument(
        "--prompt", action="store_true", help="export a prompt for a manual model comparison"
    )
    mode.add_argument(
        "--answers", metavar="PATH", help="validate and rank answers from a UTF-8 JSON file"
    )
    mode.add_argument(
        "--openrouter", metavar="MODEL",
        help="choose an OpenRouter model using OPENROUTER_API_KEY (requires confirmation)",
    )
    parser.add_argument(
        "--staged", action="store_true",
        help="create with vocabulary, writing and assessment (up to three approved OpenRouter requests)",
    )
    parser.add_argument(
        "--original", metavar="NAME",
        help="score and improve this expansion with --openrouter",
    )
    parser.add_argument(
        "--previous", action="append", default=[], metavar="NAME",
        help="ask --openrouter for alternatives to this name (up to 10, first sets style)",
    )
    parser.add_argument(
        "--preview", action="store_true",
        help="print the first exact --openrouter request without sending or spending",
    )
    return parser


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError("expected a port from 0 to 65535") from None
    if not 0 <= port <= 65535:
        raise argparse.ArgumentTypeError("expected a port from 0 to 65535")
    return port


def _web_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backronym web", description="Launch the local browser app."
    )
    parser.add_argument(
        "--port", type=_port, default=7860,
        help="local port or 0 to choose one automatically (default: 7860)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--model", metavar="PATH", help="generate with a local GGUF model")
    mode.add_argument(
        "--terms-model", metavar="PATH", help="extract terms with a local GGUF and compose names"
    )
    parser.add_argument("--no-browser", action="store_true", help="skip opening a browser tab")
    return parser


def _read_utf8(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ValueError(f"{path!r} must be a UTF-8 text file") from None


def _print_result(result: Result, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result.payload(), ensure_ascii=False))
        return

    for index, candidate in enumerate(result.candidates, start=1):
        selected = set(candidate.positions)
        marked = "".join(
            f"[{character}]" if offset in selected else character
            for offset, character in enumerate(candidate.phrase)
        )
        unit = "letter" if candidate.internal == 1 else "letters"
        print(f"{index}. {marked} ({candidate.internal} internal {unit})")
    if result.message:
        print(result.message)
    if result.clarification:
        print("Repeat the command with --observed-object followed by your answer in quotes.")


def _confirm_openrouter(payload: str) -> bool:
    # Summarize the actual outgoing request, including normalized project fields.
    body = json.loads(payload)
    project = json.loads(body["messages"][1]["content"])
    action = "Review" if "original" in project else "Generate names for"
    limit = project["max_internal"]
    if limit is None:
        spelling = "Unlimited internal letters"
    elif limit == 0:
        spelling = "Initials only"
    else:
        spelling = f"Up to {limit} internal letter{'s' if limit != 1 else ''}"

    def excerpt(value: str) -> str:
        line = " ".join(_display_text(value).split())
        return line if len(line) <= 120 else line[:100] + "... (full text above)"

    details = [f"Brief      {excerpt(project['description'])}"]
    if "original" in project:
        details.append(f"Original   {excerpt(project['original'])}")
    if "previous" in project:
        titles = project["previous"]
        details.append(f"Style      {excerpt(titles[0])}")
        unit = "title" if len(titles) == 1 else "titles"
        details.append(f"Sending {len(titles)} previous {unit} to avoid repeats.")
    for label, field in (("Keep", "locks"), ("Exclude", "banned")):
        if project.get(field):
            phrases = ", ".join(json.dumps(term, ensure_ascii=False) for term in project[field])
            details.append(f"{label:<11}{excerpt(phrases)}")
    if "optional_vocabulary" in project:
        details.append("Vocabulary " + excerpt(", ".join(project["optional_vocabulary"])))
    fields = ("target, brief, phrase constraints and any original name"
              if "locks" in project else "target, brief, spelling setting and any vocabulary hints")
    print(
        "Exact OpenRouter request",
        payload,
        "",
        f"{action} {project['target']} with {body['model']}",
        *details,
        f"Spelling   {spelling}",
        f"Output     Up to {body['max_tokens']:,} tokens",
        "",
        f"OpenRouter and its provider will receive the {fields}. "
        "Your account may be charged for one request.",
        "Type SEND to submit this request, or press Enter to cancel.",
        sep="\n", file=sys.stderr, flush=True,
    )
    return sys.stdin.readline().strip() == "SEND"


def _display_text(value: str) -> str:
    """Keep untrusted model text from controlling the terminal."""
    return "".join(char if char.isprintable() else " " for char in value)


def _confirm_recheck(limit: int, *, strict: bool) -> bool:
    unit = "letter" if limit == 1 else "letters"
    change = "skipped words and " if strict else ""
    print(
        f"No exact match. Allow {change}up to {limit} internal {unit}? "
        "Type YES to recheck these names locally for free.",
        file=sys.stderr, flush=True,
    )
    return sys.stdin.readline().strip() == "YES"


def _confirm_stage(stage: str, body: str) -> bool:
    from secrets import randbelow

    payload = json.loads(body)
    step = {
        "expand": "1 of 3 · Prepare scientific vocabulary from the brief",
        "generate": "2 of 3 · Draft names using the brief, target, spelling limit and vocabulary",
        "evaluate": "3 of 3 · Assess eligible names against the brief",
    }[stage]
    # Pasting several SEND lines must not authorize later, still unknown requests.
    approval = "SEND" if stage == "expand" else f"SEND {step[0]}{randbelow(1000):03}"
    print(
        "Exact OpenRouter request", body, "", step,
        f"{payload['model']} · Up to {payload['max_tokens']:,} output tokens for this step",
        "OpenRouter and its provider will receive the data above.",
        "Up to three billable requests. You approve each separately.",
        "OpenRouter may charge for each request you send, even if you stop.",
        f"Type {approval} to submit this request, or press Enter to stop.",
        sep="\n", file=sys.stderr, flush=True,
    )
    return sys.stdin.readline().strip() == approval


def _run_stages(request: Request, model: str) -> dict:
    from .hosted import run_pipeline
    from .pipeline import STAGED

    approved = 0

    def confirm(stage: str, body: str) -> bool:
        nonlocal approved
        if not _confirm_stage(stage, body):
            return False
        approved += 1
        return True

    try:
        return run_pipeline(request, model=model, variant=STAGED, confirm=confirm)
    except (ValueError, RuntimeError, OSError, KeyboardInterrupt):
        if approved:
            unit = "request" if approved == 1 else "requests"
            print(f"{approved} {unit} approved. Check OpenRouter activity for charges before trying again.",
                  file=sys.stderr)
        raise


def _empty_stages(counts: dict) -> str:
    if not counts["returned"]:
        return "The writer returned no names. Review skipped. Try a more specific brief or a different acronym."
    if not counts["passed"]:
        return "No draft passed spelling. Review skipped. Try a different acronym or spelling limit."
    return "No match received a complete, favorable review. Clarify what the project measures or builds."


def _run_openrouter(request: Request, args: argparse.Namespace) -> None:
    from ._payload import allow_skips
    from .hosted import preview, preview_pipeline, run
    from .pipeline import STAGED

    if args.staged:
        if args.preview:
            body = preview_pipeline(request, model=args.openrouter, variant=STAGED)
            print("First request only. Nothing sent. A live attempt needs up to three separately approved requests.",
                  file=sys.stderr)
            print(body)
            return
        result = _run_stages(request, args.openrouter)
    else:
        if args.preview:
            print(preview(request, model=args.openrouter, original=args.original, previous=args.previous))
            return
        strict = request.max_internal == 0 and not allow_skips(request, args.original)
        result = run(
            request, model=args.openrouter, original=args.original, confirm=_confirm_openrouter,
            recheck=lambda limit: _confirm_recheck(limit, strict=strict), previous=args.previous,
        )
    if args.json:
        print(json.dumps(result))
        return

    def show(label: str, item: dict) -> None:
        title = _display_text(item["marked"] or item["phrase"])
        score = f" ({item['score']}/100)" if item["score"] is not None else ""
        print(f"{label} {title}{score}")
        print(f"   {_display_text(item['reason'])}")

    print(f"OpenRouter · {_display_text(args.openrouter)}")
    if result["original"]:
        show("Original", result["original"])
    for index, item in enumerate(result["suggestions"], 1):
        show(f"{index}.", item)
    if not result["suggestions"]:
        if args.staged:
            print(_empty_stages(result["counts"]))
        else:
            print(_display_text(result["question"] or "No matching suggestions."))


def _run_generation(args: argparse.Namespace) -> None:
    if args.file == "-" or args.description == "-":
        description = sys.stdin.read()
    elif args.file is not None:
        description = _read_utf8(args.file)
    else:
        description = args.description

    request = Request(
        target=args.target,
        description=description,
        locks=tuple(args.lock),
        banned=tuple(args.ban),
        max_internal=args.max_internal,
        limit=args.limit,
        observed_object=args.observed_object,
    )
    if args.openrouter is not None:
        _run_openrouter(request, args)
        return
    if args.prompt:
        from .engine import validate
        from .models import build_prompt

        print(build_prompt(validate(request)))
        return

    from .engine import generate

    answers = _read_utf8(args.answers) if args.answers is not None else None
    result = generate(
        request, model_path=args.model, answers=answers, terms_model_path=args.terms_model
    )
    _print_result(result, args.json)


def main(argv: list[str] | None = None) -> int:
    """Run the command and return its process exit status."""
    arguments = sys.argv[1:] if argv is None else argv
    command = arguments[0] if arguments else None
    if command == "web":
        parser = _web_parser()
        arguments = arguments[1:]
    elif command == "generate":
        parser = _generation_parser("backronym generate")
        arguments = arguments[1:]
    else:
        parser = _generation_parser("backronym")

    try:
        args = parser.parse_args(arguments)
        if command != "web":
            if args.staged and args.openrouter is None:
                parser.error("--staged requires --openrouter MODEL")
            if args.staged and (args.original is not None or args.previous or args.lock or args.ban or args.limit != 5):
                parser.error("--staged accepts a new project and a spelling limit only")
            if args.openrouter is None and (args.original is not None or args.preview or args.previous):
                parser.error("--original, --previous and --preview require --openrouter MODEL")
            if args.openrouter is not None and not args.preview:
                if args.file == "-" or args.description == "-":
                    parser.error("Use --file PATH or a brief argument. Confirmation needs stdin.")
                if not sys.stdin.isatty() or not sys.stderr.isatty():
                    parser.error("OpenRouter requires an interactive terminal. Try --preview.")
    except SystemExit as exc:
        return exc.code

    try:
        if command == "web":
            from .server import serve

            serve(
                port=args.port,
                model_path=args.model,
                terms_model_path=args.terms_model,
                open_browser=not args.no_browser,
            )
        else:
            _run_generation(args)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"{parser.prog}: error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print(f"{parser.prog}: interrupted", file=sys.stderr)
        return 130
    return 0
