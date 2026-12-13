#!/usr/bin/env python3
"""Compare draft sources on the same astronomy naming briefs."""

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from time import perf_counter

from backronym import Request
from backronym.compose import compose, compose_method
from backronym.terms import (
    build_method_prompt, build_term_prompt, extract_method, extract_terms, method_from_reply, terms_from_reply,
)
from backronym.engine import offline_drafts, rank_drafts, validate
from backronym.models import build_prompt, generate_local, parse_candidates


BRIEFS = Path(__file__).resolve().parents[1] / "examples" / "briefs.json"


def load_briefs(path: Path) -> list[Request]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Briefs must be a nonempty JSON array of request objects.")
    briefs = [validate(Request(**row)) for row in rows]
    if len({request.target for request in briefs}) != len(briefs):
        raise ValueError("Each brief must have a unique target.")
    return briefs


def export_prompts(briefs: list[Request], directory: Path) -> None:
    directory.mkdir()
    for request in briefs:
        path = directory / f"{request.target}.prompt.txt"
        with path.open("x", encoding="utf-8", newline="\n") as output:
            output.write(build_prompt(request))


def draft_metrics(raw: int, passed: int, eligible: int, shown: int) -> dict:
    """Distinguish failed checks from repeats and the user's display limit."""
    return {
        "raw_count": raw,
        "passed_count": passed,
        "rejected_count": raw - passed,
        "duplicate_count": passed - eligible,
        "eligible_count": eligible,
        "omitted_count": eligible - shown,
        "verified_count": shown,
        "pass_rate": passed / raw if raw else None,
        "unique_yield": eligible / raw if raw else None,
    }


def summarize(briefs: list[dict]) -> dict:
    """Pool counts by source so each draft has equal weight."""
    totals = {}
    for brief in briefs:
        for run in brief["runs"]:
            counts = totals.setdefault(run["source"], Counter())
            counts[run["status"]] += 1
            if run["status"] != "error":
                for key in ("raw_count", "passed_count", "eligible_count", "verified_count"):
                    counts[key] += run[key]
    return {
        source: {
            "ok_runs": c["ok"], "empty_runs": c["empty"], "error_runs": c["error"],
            **draft_metrics(c["raw_count"], c["passed_count"], c["eligible_count"], c["verified_count"]),
        }
        for source, c in totals.items()
    }


def run_brief(
    request: Request, *, answers_dir: Path | None = None, model: str | None = None,
    terms_model: str | None = None, recordings: dict | None = None,
) -> dict:
    started = perf_counter()
    report = {
        "source": "heuristic",
        "raw_proposals": None,
        "raw_count": None,
        "eligible_count": None,
        "validated_results": None,
        "verified_count": None,
    }
    try:
        if answers_dir is not None:
            report["source"] = "manual"
            path = answers_dir / f"{request.target}.answers.json"
            with path.open(encoding="utf-8", newline="") as answer:
                response = answer.read()
            report["raw_response"] = response
            drafts = parse_candidates(response)
        elif model is not None:
            report["source"] = "gguf"
            drafts = generate_local(request, model)
        elif terms_model is not None or recordings is not None:
            report["source"] = "terms"
            drafts, focused = offline_drafts(request)
            saved = recordings.get(request.target) if recordings is not None else None
            for key, prompt, parse, extract, combine in (
                ("terms", build_term_prompt, terms_from_reply, extract_terms, compose),
                ("method", build_method_prompt, method_from_reply, extract_method, compose_method),
            ):
                if key == "method" and (not focused or report["composed"]):
                    continue
                digest = hashlib.sha256(prompt(request).encode("utf-8")).hexdigest()
                if recordings is not None:
                    item = saved.get(key) if isinstance(saved, dict) else None
                    if not isinstance(item, dict) or item.get("prompt_sha256") != digest:
                        raise ValueError("Missing recording or changed project description or prompt.")
                    terms = parse(request, item.get("reply"))
                else:
                    terms = extract(request, terms_model)
                composed = combine(request, terms)
                report[key] = {"prompt_sha256": digest, "evidence": terms, "composed": composed}
                report.setdefault("composed", []).extend(composed)
                drafts.extend(composed)
        else:
            drafts, _ = offline_drafts(request)

        report["raw_proposals"] = drafts
        result = rank_drafts(request, drafts)
        ranked = [
            {"rank": rank, **asdict(candidate)}
            for rank, candidate in enumerate(result.candidates[:request.limit], start=1)
        ]
        report.update(
            status="ok" if ranked else "empty",
            validated_results=ranked,
            message=result.message,
        )
    except (OSError, ValueError, RuntimeError) as error:
        report.update(status="error", error=str(error))
    report["elapsed_seconds"] = perf_counter() - started
    if report["status"] != "error":
        # Check each distinct input in isolation, outside the timed comparison.
        # Counting normalized strings alone could admit overlong or invalid variants.
        passed = sum(
            count for draft, count in Counter(drafts).items()
            if rank_drafts(request, [draft]).candidates
        )
        report.update(draft_metrics(len(drafts), passed, len(result.candidates), len(ranked)))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--briefs", type=Path, default=BRIEFS, help="JSON array of naming requests")
    parser.add_argument("--export-prompts", type=Path, metavar="NEW_DIR", help="write model prompts")
    parser.add_argument("--heuristic", action="store_true", help="include the heuristic draft source")
    parser.add_argument("--answers", type=Path, metavar="DIR", help="import <TARGET>.answers.json files")
    parser.add_argument("--answers-model", help="record the manual model name and version")
    parser.add_argument("--model", metavar="GGUF", help="run a local GGUF model file")
    terms = parser.add_mutually_exclusive_group()
    terms.add_argument("--terms-model", metavar="GGUF", help="compare rules with local term extraction plus rules")
    terms.add_argument("--terms-replay", type=Path, metavar="JSON", help="replay recorded term extraction replies")
    args = parser.parse_args()
    if args.answers_model and args.answers is None:
        parser.error("--answers-model requires --answers")

    try:
        briefs = load_briefs(args.briefs)
        recordings = None
        if args.terms_replay is not None:
            recordings = json.loads(args.terms_replay.read_text(encoding="utf-8"))
            if not isinstance(recordings, dict):
                raise ValueError("Term recordings must be keyed by target.")
        if args.export_prompts is not None:
            export_prompts(briefs, args.export_prompts)
    except (OSError, TypeError, ValueError, RecursionError) as error:
        parser.error(str(error))

    heuristic = args.heuristic or args.export_prompts is None
    if not heuristic and all(arg is None for arg in (args.answers, args.model, args.terms_model, recordings)):
        return 0

    report = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "answers_model": args.answers_model,
        "model_path": args.model,
        "terms_model": args.terms_model,
        "terms_replay": str(args.terms_replay) if args.terms_replay is not None else None,
        "briefs": [],
    }
    failed = False
    for request in briefs:
        runs = []
        if heuristic:
            runs.append(run_brief(request))
        if args.answers is not None:
            runs.append(run_brief(request, answers_dir=args.answers))
        if args.model is not None:
            runs.append(run_brief(request, model=args.model))
        if args.terms_model is not None or recordings is not None:
            runs.append(run_brief(request, terms_model=args.terms_model, recordings=recordings))
        failed |= any(run["status"] == "error" for run in runs)
        report["briefs"].append({"request": asdict(request), "runs": runs})
    report["summary"] = summarize(report["briefs"])
    print(json.dumps(report, indent=2))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
