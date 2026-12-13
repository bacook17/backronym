import math
import unittest

from tools.v2_tokens import encode_naming, encode_prose, validation_metrics


CHAT = {"messages": [
    {"role": "system", "content": "Make an astronomy title."},
    {"role": "user", "content": "Spell M."},
    {"role": "assistant", "content": "Mars"},
]}


class Tokenizer:
    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        assert not tokenize
        text = "".join(f"<{m['role']}>{m['content']}|" for m in messages)
        return text + ("<assistant>" if add_generation_prompt else "")

    def encode(self, text, *, add_special_tokens, truncation):
        assert not truncation
        ids = list(map(ord, text))
        return [1, *ids, 2] if add_special_tokens else ids


class TokenExamples(unittest.TestCase):
    def test_prose_preserves_boundaries_and_notation(self):
        text = "Δt = 4 s"
        row = encode_prose(text, Tokenizer(), max_length=len(text) + 2)
        self.assertEqual(row["input_ids"], [1, *map(ord, text), 2])
        self.assertEqual(row["labels"], row["input_ids"])
        self.assertIsNot(row["labels"], row["input_ids"])

    def test_chat_keeps_only_completion_and_end_marker_as_labels(self):
        row = encode_naming(CHAT, Tokenizer(), max_length=128)
        prompt = "<system>Make an astronomy title.|<user>Spell M.|<assistant>"
        self.assertEqual(row["input_ids"], list(map(ord, prompt + "Mars|")))
        self.assertEqual(row["labels"], [-100] * len(prompt) + list(map(ord, "Mars|")))

    def test_template_and_token_mismatches_fail_closed(self):
        class MissingHeader(Tokenizer):
            def apply_chat_template(self, *args, **kwargs):
                return super().apply_chat_template(*args, **kwargs).removesuffix("<assistant>")

        class Merge(Tokenizer):
            def encode(self, text, **kwargs):
                return super().encode(text.replace(">M", "X"), **kwargs)

        for tokenizer in (MissingHeader(), Merge()):
            with self.subTest(tokenizer=tokenizer), self.assertRaises(ValueError):
                encode_naming(CHAT, tokenizer, max_length=128)

    def test_invalid_or_oversized_examples_fail_without_clipping(self):
        for row in (CHAT, {}, {"messages": CHAT["messages"][::-1]}):
            with self.assertRaises(ValueError):
                encode_naming(row, Tokenizer(), max_length=8 if row == CHAT else 128)
        for text in (" ", "long passage"):
            with self.assertRaises(ValueError):
                encode_prose(text, Tokenizer(), max_length=4)

    def test_loss_counts_predicted_tokens_after_causal_shift(self):
        result = validation_metrics([(math.log(2), [1, 2]), (math.log(8), [-100, -100, 3, 4, 5])])
        self.assertEqual(result["tokens"], 4)
        self.assertAlmostEqual(result["loss"], 2.5 * math.log(2))
        self.assertAlmostEqual(result["perplexity"], 2 ** 2.5)
        for batches in ([], [(0, [1])], [(0, [-100, -100])], [(math.nan, [1, 2])]):
            with self.assertRaises(ValueError):
                validation_metrics(batches)
