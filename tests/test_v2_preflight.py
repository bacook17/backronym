from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_preflight
    from v2 import NAMING, PROJECTS, digest, evaluation_projects, naming_rows, prompts
    from v2_naming import schema_prompt, schema_row
    from v2_tokens import IGNORE, encode_naming
    from v2_preflight import measure, summarize


class Chat:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking=True):
        # Some templates insert a fixed blank block before the training answer.
        if add_generation_prompt:
            return "prefix" + ("" if enable_thinking else "<empty>")
        return "prefix<empty>" + messages[-1]["content"] + "|"

    def encode(self, text, **kwargs):
        return list(map(ord, text))


class VerbatimChat(Chat):
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking):
        if tokenize or enable_thinking:
            raise AssertionError("Expected the BF16 template settings.")
        prefix = messages[0]["content"] + messages[1]["content"] + "<answer>"
        return prefix if add_generation_prompt else prefix + messages[2]["content"] + "|"


class SchemaPreflight(unittest.TestCase):
    def test_matches_recorded_public_bf16_messages(self):
        suite = prompts(evaluation_projects(PROJECTS))
        cases = {k: schema_prompt(chat) for k, chat in suite["cases"].items()}
        self.assertEqual(digest(cases), "b75965d9d00674dbcd603a73636f1305215be39d7cf508cea1e1e578e8f5c327")
        for k, (system, user) in cases.items():
            self.assertEqual(user, suite["cases"][k][1])
            self.assertEqual(json.loads(system["content"].splitlines()[-1]), suite["rules"][k]["schema"])
            with self.assertRaisesRegex(ValueError, "plain V1"):
                schema_prompt(cases[k])

    def test_schema_is_masked_and_source_rows_are_unchanged(self):
        rows = naming_rows(NAMING, evaluation_projects(PROJECTS))
        before = deepcopy(rows)
        options = dict(disable_thinking=True, max_length=16384)
        tok = VerbatimChat()
        plain = measure(tok, rows, **options)
        schema = measure(tok, rows, schema_in_text=True, **options)
        for row in rows:
            example = encode_naming(schema_row(row), tok, require_verbatim_prompt=True, **options)
            self.assertEqual([t for t in example["labels"] if t != IGNORE],
                             list(map(ord, row["messages"][-1]["content"] + "|")))
        self.assertEqual(before, rows)
        self.assertEqual(schema["naming_sha256"], plain["naming_sha256"])
        self.assertNotIn("schema_in_text_sha256", plain)
        self.assertNotEqual(schema["schema_in_text_sha256"], plain["naming_sha256"])
        self.assertGreater(schema["naming"]["input_tokens"], plain["naming"]["input_tokens"])
        self.assertEqual(schema["naming"]["predicted_tokens"], plain["naming"]["predicted_tokens"])
        with self.assertRaisesRegex(ValueError, "fit"):
            measure(tok, rows, schema_in_text=True, disable_thinking=True, max_length=plain["naming"]["max"])

    def test_requires_original_template_and_full_instructions(self):
        rows = naming_rows(NAMING, evaluation_projects(PROJECTS))
        with self.assertRaisesRegex(ValueError, "complete naming"):
            measure(Chat(), [{}], schema_in_text=True, disable_thinking=True, max_length=16384)
        with self.assertRaisesRegex(ValueError, "disable-thinking"):
            measure(Chat(), rows, schema_in_text=True, disable_thinking=False, max_length=16384)
        with self.assertRaisesRegex(ValueError, "preserve the full"):
            measure(Chat(), rows, schema_in_text=True, disable_thinking=True, max_length=16384)


class TokenizerPreflight(unittest.TestCase):
    def test_direct_requires_prose(self):
        argv = ["v2_preflight.py", str(TOOLS), "--max-length", "128", "--direct"]
        with (patch.object(sys, "argv", argv), patch.object(sys, "stderr", new_callable=StringIO) as error,
              self.assertRaises(SystemExit)):
            v2_preflight.main()
        self.assertIn("--direct requires --prose", error.getvalue())

    def test_prose_selection_is_explicit(self):
        argv = ["v2_preflight.py", str(TOOLS), "--max-length", "128", "--prose", "splits"]
        for flags in ([], ["--direct"]):
            with (self.subTest(flags=flags), patch.object(sys, "argv", argv + flags),
                  patch.dict(sys.modules, {"transformers": Mock()}),
                  patch.object(v2_preflight, "ReviewedProse", side_effect=ValueError("unverified")) as reader,
                  patch.object(sys, "stderr", new_callable=StringIO) as error, self.assertRaises(SystemExit)):
                v2_preflight.main()
            reader.assert_called_once_with(Path("splits"), direct=bool(flags))
            self.assertIn("unverified", error.getvalue())

    def test_blank_block_is_masked_only_with_explicit_option(self):
        row = {"messages": [{"role": r, "content": "abc"} for r in ("system", "user", "assistant")]}
        with self.assertRaisesRegex(ValueError, "preserve"):
            measure(Chat(), [row], max_length=128, disable_thinking=False)
        result = measure(Chat(), [row], max_length=128, disable_thinking=True)
        self.assertEqual(result["naming"]["predicted_tokens"], 4)
        self.assertEqual(result["naming"]["input_tokens"], 17)
        self.assertNotIn("training", result)

    def test_median_averages_the_two_middle_lengths(self):
        result = summarize({"input_ids": [0] * n, "labels": [0] * n} for n in (5, 2, 7, 4))
        self.assertEqual(result["median"], 4.5)

    def test_lengths_include_prompt_but_predictions_exclude_first_token(self):
        lengths = [513] + [512] * 19
        result = summarize({"input_ids": [0] * n, "labels": [0] * n} for n in lengths)
        self.assertEqual(result["p95"], 512)
        self.assertEqual(result["max"], 513)
        self.assertEqual(result["over"]["512"], 1)
        self.assertEqual(result["predicted_tokens"], sum(lengths) - len(lengths))
        with self.assertRaises(ValueError):
            summarize([])
