"""Prepare a title-only spelling exercise from previously screened source pairs."""

import re

from backronym.align import align
from backronym.verification import rank_drafts, validate
from v2_naming import _normalized, _request, messages
from v2_tokens import _example


# Follow the field order in the V1 response schema. The model receives this
# prefix as context. No invented judgments, JSON suffix or end token are labels.
_PREFIX = '{"question":"","reviews":[{"phrase":"'


def _encode(chat, title, tokenizer, max_length):
    prompt = tokenizer.apply_chat_template(
        chat, tokenize=False, add_generation_prompt=True, enable_thinking=False,
    )
    if not isinstance(prompt, str) or any(m["content"] not in prompt for m in chat):
        raise ValueError("Chat template must preserve both prompt messages.")
    context = prompt + _PREFIX
    prefix = tokenizer.encode(context, add_special_tokens=False, truncation=False)
    ids = tokenizer.encode(context + title, add_special_tokens=False, truncation=False)
    if not prefix:
        raise ValueError("Missing context tokens.")
    example = _example(ids, prefix, max_length)
    if tokenizer.decode(ids[len(prefix):], clean_up_tokenization_spaces=False) != title:
        raise ValueError("The labels must reproduce the exact source title.")
    return example


def encode_titles(cases, held_out, tokenizer, *, max_length):
    """Encode independent spelling examples without grades or other answer tokens.

    Pass the protected project records in held_out. Check permissions, credits,
    source digests and multiword overlap upstream, before calling this helper.
    """
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty list of title examples.")
    targets, briefs, titles = set(), set(), set()
    for protected in held_out:
        targets.add(_normalized(protected["target"]))
        briefs.add(_normalized(protected["description"]))
        if protected.get("original"):
            titles.add(_normalized(protected["original"]))
    examples = []
    for case in cases:
        if (not isinstance(case, dict) or case.keys() != {"project", "title"}
                or not isinstance(case["project"], dict)):
            raise ValueError("Expected a project and its source title.")
        project, title = case["project"], case["title"]
        if not isinstance(title, str) or not re.fullmatch(r"[A-Za-z]+(?:[ -][A-Za-z]+)*", title):
            raise ValueError("Expected plain words separated by spaces or hyphens.")
        request, original = _request(project)
        chat = messages(project)
        request = validate(request)
        if not rank_drafts(request, [title]).candidates:
            raise ValueError("Source title violates the spelling or phrase constraints.")
        target, brief, answer = map(_normalized, (request.target, request.description, title))
        if not brief or target in targets or brief in briefs or answer in titles or answer in brief:
            raise ValueError("Repeated target, brief, title or copied answer.")
        if original is not None:
            key = _normalized(original) if isinstance(original, str) else ""
            if not key or key == answer or key in titles:
                raise ValueError("Invalid or repeated original.")
            if align(request.target, original, request.max_internal) is not None:
                raise ValueError("A spelling repair requires a miss at the requested limit.")
            titles.add(key)
        examples.append(_encode(chat, title, tokenizer, max_length))
        targets.add(target)
        briefs.add(brief)
        titles.add(answer)
    return examples
