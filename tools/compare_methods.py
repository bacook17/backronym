"""Compare method-first names with and without a local model on paired astronomy briefs."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from backronym import Request, generate
from backronym.models import _chat_json

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FORMAT = {
    "type": "json_object",
    "schema": {
        "type": "object",
        "properties": {"method": {"type": "string"}, "quote": {"type": "string"}},
        "required": ["method", "quote"],
        "additionalProperties": False,
    },
}


def prompt_for(subject: str, description: str) -> str:
    """Withhold the acronym, candidate, pair label and expected method."""
    return (
        "/no_think\nWhich method does this astronomy project use to study the given subject? "
        "Copy the short name of the method from the brief. Copy a short exact quote containing "
        "the method that shows what the authors use it for. Leave both strings empty if the "
        "method belongs to other work, is ruled out, or is only used for a different subject. "
        'Return JSON with keys "method" and "quote".\n'
        + json.dumps({"subject": subject, "brief": description}, ensure_ascii=False)
    )


def infer(path: str, prompt: str) -> str:
    result = _chat_json(path, prompt, FORMAT, 160, 0.0, seed=42)
    return result["choices"][0]["message"]["content"]


def contains(text: str, phrase: str) -> bool:
    """Match whole words, ignoring only case and whitespace."""
    haystack = " ".join(text.casefold().split())
    needle = " ".join(phrase.casefold().split())
    return bool(needle and re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)", haystack))


def quoted_title(request: Request, reply: str) -> str | None:
    """Check literal evidence and spelling. The scientific link still needs review."""
    try:
        answer = json.loads(reply)
    except json.JSONDecodeError:
        return None
    if not isinstance(answer, dict):
        return None
    method, quote = answer.get("method"), answer.get("quote")
    if not isinstance(method, str) or not isinstance(quote, str):
        return None
    if not 1 <= len(method.split()) <= 4 or not contains(request.description, quote) or not contains(quote, method):
        return None
    title = f"{' '.join(method.split())} of {request.locks[0]}"
    names = generate(request, answers=json.dumps([title])).candidates
    return names[0].phrase if names else None


def compare(model: str | None, replies: dict[str, str]) -> list[dict]:
    reports = []
    for group in ("known", "unseen"):
        cases = json.loads((EXAMPLES / "relationships" / f"{group}.json").read_text(encoding="utf-8"))
        counts = Counter()
        rows = []
        for case in cases:
            for side in ("positive", "negative"):
                subject = case["subject"]
                request = Request(case["target"], case[side], locks=(subject,), max_internal=0)
                reference = f"{case['method']} of {subject}"
                if not generate(request, answers=json.dumps([reference])).candidates:
                    raise ValueError(f"Infeasible reference for {request.target}")
                prompt = prompt_for(subject, request.description)
                key = hashlib.sha256(prompt.encode()).hexdigest()
                if model:
                    replies[key] = infer(model, prompt)
                if not isinstance(replies.get(key), str):
                    raise ValueError(f"Missing reply for {request.target} {side} ({key})")
                offline = [name.phrase for name in generate(request).candidates]
                proposed = quoted_title(request, replies[key])
                counts[f"offline_{side}"] += bool(offline)
                counts[f"model_{side}"] += bool(proposed)
                rows.append({
                    "target": request.target, "side": side, "brief": request.description,
                    "reference": reference, "offline": offline, "model": proposed,
                    "reply": replies[key], "prompt_sha256": key,
                })
        reports.append({"group": group, "counts": dict(counts), "rows": rows})
    return reports


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--model", help="Run a local chat GGUF instead of replaying replies")
    sources.add_argument("--replay", type=Path, default=EXAMPLES / "relationships" / "qwen.json")
    parser.add_argument("--save-replies", type=Path, help="Write live replies to a new JSON file")
    args = parser.parse_args()
    if args.save_replies and not args.model:
        parser.error("--save-replies requires --model")
    try:
        replies = {} if args.model else json.loads(args.replay.read_text(encoding="utf-8"))
        if not isinstance(replies, dict):
            raise ValueError("Expected an object keyed by prompt digest")
        reports = compare(args.model, replies)
        if args.save_replies:
            with args.save_replies.open("x", encoding="utf-8") as stream:
                print(json.dumps(replies, indent=2, sort_keys=True), file=stream)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
