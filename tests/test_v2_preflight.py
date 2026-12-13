from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_preflight
    from v2_preflight import measure, summarize


class Chat:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt, enable_thinking=True):
        # Some templates insert a fixed blank block before the training answer.
        if add_generation_prompt:
            return "prefix" + ("" if enable_thinking else "<empty>")
        return "prefix<empty>" + messages[-1]["content"] + "|"

    def encode(self, text, **kwargs):
        return list(map(ord, text))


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
