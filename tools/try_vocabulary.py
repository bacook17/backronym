"""Run identical local naming trials with or without vocabulary hints."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
from time import perf_counter

from backronym import Request
from backronym.models import _RESPONSE_FORMAT, _chat_json, build_prompt, parse_candidates
from backronym.verification import rank_drafts, validate


GUIDANCE = (
    "Optional vocabulary from astronomy abstracts follows as JSON. These terms are related, "
    "not facts about this project. Use only wording supported by the description. "
    "Do not add a new method, sample or result."
)


def trial_prompt(request: Request, hints: list[str] | None) -> str:
    prompt = build_prompt(request)
    if hints is None or hints == []:
        return prompt
    if not isinstance(hints, list) or any(not isinstance(h, str) or not h.strip() for h in hints):
        raise ValueError("Each target needs a list of vocabulary strings.")
    return f"{prompt}\n\n{GUIDANCE}\n{json.dumps(hints)}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--briefs", type=Path, required=True, help="JSON array of requests")
    parser.add_argument("--model", type=Path, required=True, help="local GGUF model file")
    parser.add_argument("--hints", type=Path, help="JSON mapping from target to vocabulary list")
    args = parser.parse_args()

    try:
        rows = json.loads(args.briefs.read_text(encoding="utf-8"))
        if not isinstance(rows, list) or not rows or any(not isinstance(r, dict) for r in rows):
            raise ValueError("Briefs must be a nonempty array of request objects.")
        # The standard prompt requests twice the display limit. Ask for four.
        briefs = [replace(validate(Request(**row)), limit=2) for row in rows]
        targets = {req.target for req in briefs}
        if len(targets) != len(briefs):
            raise ValueError("Each brief must have a distinct target.")
        hints = {}
        if args.hints:
            hints = json.loads(args.hints.read_text(encoding="utf-8"))
            if not isinstance(hints, dict) or hints.keys() != targets or None in hints.values():
                raise ValueError("Hints must map each target to a vocabulary list.")
        trials = [(req, trial_prompt(req, hints.get(req.target))) for req in briefs]
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        parser.error(str(exc))

    failed = False
    for req, prompt in trials:
        started = perf_counter()
        report = {"target": req.target, "reply": None, "eligible": []}
        try:
            response = _chat_json(str(args.model), prompt, _RESPONSE_FORMAT, 350, 0.0, seed=42)
            reply = parse_candidates(response["choices"][0]["message"]["content"])
            # Keep the raw list, but give both conditions at most four attempts.
            report["reply"] = reply
            report["eligible"] = [c.phrase for c in rank_drafts(req, reply[:4]).candidates]
        except (KeyError, IndexError, TypeError, ValueError, RuntimeError) as exc:
            report["error"] = str(exc)
            failed = True
        report["seconds"] = round(perf_counter() - started, 3)
        print(json.dumps(report), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
