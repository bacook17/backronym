"""Replay the object question on paired examples without asking a model."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path

from backronym import Request, generate


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def prompt_for(description, method):
    """The local model sees the method and brief, never the other lock or acronym."""
    return (
        "/no_think\nWhat does this team study with the specified method? "
        "Copy only the short noun phrase naming the astronomical objects, exactly as it appears in the brief. "
        "If only another team uses this method, the project rejects it, or you are unsure, return an empty string. "
        "Return JSON with a single field called object.\n" +
        json.dumps({"method": method, "brief": description}, ensure_ascii=False)
    )


def cases(additional):
    for row in json.loads((EXAMPLES / "paired-locks.json").read_text(encoding="utf-8")):
        yield "earlier", Request(**row["request"]), row["supported"]
    yield from paired_cases(additional, "new")


def paired_cases(pairs, group):
    for pair in pairs:
        for key in ("positive", "negative"):
            req = Request(pair["target"], pair[key], locks=(pair["method"], pair["subject"]),
                          max_internal=0, limit=1)
            yield group, req, key == "positive"


def replay(*, longer=False):
    if longer:
        data = json.loads((EXAMPLES / "long-replies.json").read_text(encoding="utf-8"))
        requests = paired_cases(data["pairs"], "long")
        sources = ("free", "local")
    else:
        data = json.loads((EXAMPLES / "clarifications.json").read_text(encoding="utf-8"))
        requests = cases(data["additional_pairs"])
        sources = ("free", "short", "local")
    rows = []
    for group, req, supported in requests:
        digest = sha256(prompt_for(req.description, req.locks[0]).encode()).hexdigest()
        answers = data["answers"].pop(digest)
        first = generate(req)
        names = {"offline": first.candidates}
        for source in sources:
            reply = answers[source]
            # This comparison is the only place a model answers its own question.
            result = generate(replace(req, observed_object=reply)) if first.clarification and reply else first
            names[source] = result.candidates
        rows.append({
            "group": group, "target": req.target, "supported": supported,
            "asked": bool(first.clarification),
            "names": {key: values[0].phrase if values else None for key, values in names.items()},
        })
    if data["answers"]:
        raise ValueError("Unused answers in the recording.")
    return rows


if __name__ == "__main__":
    rows = replay() + replay(longer=True)
    for group in ("earlier", "new", "long"):
        for supported in (True, False):
            subset = [row for row in rows if row["group"] == group and row["supported"] == supported]
            print(group, "supported" if supported else "incorrect", len(subset), "briefs")
            for source in subset[0]["names"]:
                names = [r["names"][source] for r in subset if r["names"][source]]
                print(source, len(names), names)
