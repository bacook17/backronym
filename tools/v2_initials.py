"""Experimental local decoding constraint. Application validation still decides eligibility."""

from copy import deepcopy
from hashlib import sha256
import json
import re

from backronym.align import _CONNECTORS


def title_pattern(project):
    target = project["target"].strip().upper()
    if not re.fullmatch("[A-Z]{2,16}", target):
        raise ValueError("Invalid acronym for initials experiment.")
    # Strict gaps allow one connector. Other gaps allow up to two words.
    strict = project.get("max_internal") == 0
    extra = "|".join(sorted(_CONNECTORS)) if strict else "[A-Za-z][A-Za-z0-9]*"
    gap = f"[ -](({extra})[ -])?" if strict else f"[ -]({extra}[ -]({extra}[ -])?)?"
    words = [f"[{c}{c.lower()}][A-Za-z0-9]*" for c in target]
    suffix = "" if strict else f"([ -]{extra})?"
    return "^" + gap.join(words) + suffix + "$"


def constrained_schema(schema, project):
    changed = deepcopy(schema)
    phrase = changed["properties"]["reviews"]["items"]["properties"]["phrase"]
    phrase["pattern"] = title_pattern(project)
    return changed


def compile_grammar(schema):
    # The response_format helper can silently fall back to generic JSON.
    from llama_cpp.llama_grammar import LlamaGrammar, json_schema_to_gbnf
    source = json_schema_to_gbnf(json.dumps(schema))
    pattern = schema["properties"]["reviews"]["items"]["properties"]["phrase"]["pattern"]
    expected = re.findall(r"\[[A-Z][a-z]\]", pattern)
    rule = next((line for line in source.splitlines() if line.startswith("reviews-item-phrase ::=")), "")
    if not expected or re.findall(r"\[[A-Z][a-z]\]", rule) != expected:
        raise ValueError("Runtime did not compile the expected initials rule.")
    grammar = LlamaGrammar.from_string(source, verbose=False)
    return grammar, sha256(source.encode("utf-8")).hexdigest()
