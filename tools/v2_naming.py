"""Build supervised chat rows offline from reviewed V1 naming examples."""

import json
from pathlib import Path
from unicodedata import normalize

from backronym import Request, hosted
from backronym._payload import MODELS, _response_format
from backronym.review import _unique_keys


def _request(project: dict) -> tuple[Request, str | None]:
    fields = dict(project)
    original = fields.pop("original", None)
    if "original" in project and original is None:
        raise ValueError("Omit original for a generation example.")
    try:
        return Request(**fields), original
    except TypeError as exc:
        raise ValueError("Invalid project fields.") from exc


def messages(project: dict) -> list[dict]:
    """Extract only the V1 conversation. The placeholder model never leaves preview."""
    request, original = _request(project)
    return json.loads(hosted.preview(request, model=MODELS[0], original=original))["messages"]


def schema_prompt(chat: list[dict]) -> list[dict]:
    """Append the BF16 trial's response schema to a plain V1 prompt exactly once."""
    if not isinstance(chat, list) or len(chat) != 2 or not isinstance(chat[1], dict):
        raise ValueError("Expected a plain V1 naming prompt.")
    content = chat[1].get("content")
    if not isinstance(content, str):
        raise ValueError("Missing project fields.")
    project = json.loads(content, object_pairs_hook=_unique_keys)
    if not isinstance(project, dict) or messages(project) != chat:
        raise ValueError("Expected a plain V1 naming prompt.")
    schema = _response_format("original" in project)["json_schema"]["schema"]
    cue = "\nReturn only one JSON object without Markdown matching this JSON Schema:\n"
    system, user = chat
    text = system["content"] + cue + json.dumps(schema, separators=(",", ":"))
    return [dict(system, content=text), dict(user)]


def schema_row(row: dict) -> dict:
    """Preserve the answer in a validated teaching row, changing only the prompt."""
    chat = row.get("messages") if isinstance(row, dict) else None
    if not isinstance(chat, list) or len(chat) != 3:
        raise ValueError("Expected a complete naming conversation.")
    return {"messages": [*schema_prompt(chat[:2]), chat[2]]}


def _normalized(text: str) -> str:
    return "".join(c for c in normalize("NFKC", text).casefold() if c.isalnum())


def _check_rating(item: dict, *, original: bool) -> None:
    maxima = {"precision": 4, "clarity": 4, "flair": 2}
    fields = {"faithful", "reason", *maxima}
    if not original:
        fields.add("phrase")
    if not isinstance(item, dict) or item.keys() != fields or type(item["faithful"]) is not bool:
        raise ValueError("Expected all V1 rating fields.")
    for key, maximum in maxima.items():
        if type(item[key]) is not int or not 0 <= item[key] <= (maximum if item["faithful"] else 0):
            raise ValueError(f"Invalid {key} rating.")
    reason = item["reason"]
    if not isinstance(reason, str) or not reason.strip() or not reason.isprintable() or len(reason) > 500:
        raise ValueError("Supply a short reason for each rating.")


def _check_reply(project: dict, reply: dict) -> None:
    # Replay tolerates imperfect model output. Supervised targets must be complete.
    request, original = _request(project)
    fields = {"reviews", "question"}
    if original is not None:
        fields.add("original")
    if not isinstance(reply, dict) or reply.keys() != fields or reply["question"] != "":
        raise ValueError("Expected a complete V1 reply with an empty question.")
    if original is not None:
        _check_rating(reply["original"], original=True)
    reviews = reply["reviews"]
    if not isinstance(reviews, list) or not 1 <= len(reviews) <= 5:
        raise ValueError("Supply one to five suggestions.")
    for row in reviews:
        _check_rating(row, original=False)
    result = hosted.replay(request, reply, original=original)
    if result["counts"]["ranked"] != len(reviews):
        raise ValueError("Every suggestion must be distinct, supported and pass V1 constraints.")


def _ordered(value, schema):
    """Emit the same key order as the local schema-constrained decoder."""
    if schema["type"] == "object":
        return {key: _ordered(value[key], field) for key, field in schema["properties"].items()}
    if schema["type"] == "array":
        return [_ordered(row, schema["items"]) for row in value]
    return value


def training_rows(path: Path, held_out: list[dict]) -> list[dict]:
    """Return chat rows for naming only. Reserve evaluation targets and briefs."""
    cases = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_keys)
    return rows_from_cases(cases, held_out)


def rows_from_cases(cases: list[dict], held_out: list[dict]) -> list[dict]:
    """Validate and render exactly the examples supplied by the caller."""
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty array of naming examples.")
    targets = {_normalized(p["target"]) for p in held_out}
    descriptions = {_normalized(p["description"]) for p in held_out}
    originals = {_normalized(p["original"]) for p in held_out if p.get("original")}
    rows = []
    seen = set()
    for case in cases:
        if not isinstance(case, dict) or case.keys() != {"project", "reply"} or not isinstance(case["project"], dict):
            raise ValueError("Each example must contain a project and reply.")
        project, reply = case["project"], case["reply"]
        prompt = messages(project)
        key = (_normalized(project["target"]), _normalized(project["description"]))
        if key[0] in targets or key[1] in descriptions:
            raise ValueError("Training example overlaps a held-out target or brief.")
        if key in seen:
            raise ValueError("Duplicate naming project.")
        seen.add(key)
        _check_reply(project, reply)
        titles = [r["phrase"] for r in reply["reviews"]]
        if "original" in project:
            titles.append(project["original"])
        if any(_normalized(title) in originals for title in titles):
            raise ValueError("A training title repeats a held-out original.")
        schema = _response_format("original" in project)["json_schema"]["schema"]
        answer = json.dumps(_ordered(reply, schema), ensure_ascii=False, separators=(",", ":"))
        rows.append({"messages": [*prompt, {"role": "assistant", "content": answer}]})
    return rows
