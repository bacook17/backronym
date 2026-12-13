import unittest

from tools.v2_batches import iter_batches, summarize_batches
from tools.v2_tokens import encode_naming, encode_prose


class Tokenizer:
    def encode(self, text, *, add_special_tokens, truncation):
        return [1, 2, 0] if add_special_tokens else list(map(ord, text))

    def apply_chat_template(self, messages, *, tokenize, add_generation_prompt):
        return "Q:" if add_generation_prompt else "Q:" + messages[-1]["content"] + "|"


class Batches(unittest.TestCase):
    def test_prompt_visible_to_attention_and_real_pad_id_still_predicted(self):
        chat = {"messages": [{"role": role, "content": "A"} for role in ("system", "user", "assistant")]}
        prose = encode_prose("A", Tokenizer(), max_length=4)
        naming = encode_naming(chat, Tokenizer(), max_length=4)
        batch, = iter_batches([prose, naming], batch_size=2, pad_token_id=0)
        self.assertEqual(batch, {
            "input_ids": [[1, 2, 0, 0], [81, 58, 65, 124]],
            "attention_mask": [[1, 1, 1, 0], [1, 1, 1, 1]],
            "labels": [[1, 2, 0, -100], [-100, -100, 65, 124]],
        })
        self.assertEqual(prose, {"input_ids": [1, 2, 0], "labels": [1, 2, 0]})
        self.assertIsNot(batch["labels"][1], naming["labels"])

    def test_streaming_keeps_last_short_batch_and_resets_width(self):
        lengths = []

        def examples():
            for ids in ([1, 2], [3, 4, 5], [6, 7]):
                lengths.append(len(ids))
                yield {"input_ids": ids, "labels": ids}

        batches = iter_batches(examples(), batch_size=2, pad_token_id=9)
        self.assertEqual(next(batches)["input_ids"], [[1, 2, 9], [3, 4, 5]])
        self.assertEqual(lengths, [2, 3])
        self.assertEqual(next(batches)["input_ids"], [[6, 7]])
        self.assertEqual(list(batches), [])

    def test_summary_excludes_first_token_per_row_prompt_and_padding(self):
        rows = [{"input_ids": [1, 2, 3, 4], "labels": [-100, -100, 3, 4]},
                {"input_ids": [5, 6], "labels": [5, 6]},
                {"input_ids": [7, 8], "labels": [7, 8]}]
        self.assertEqual(summarize_batches(rows, batch_size=2, pad_token_id=0), {
            "batches": 2, "examples": 3, "input_tokens": 8, "padding_tokens": 2, "predicted_tokens": 4,
        })
        with self.assertRaises(ValueError):
            summarize_batches([], batch_size=2, pad_token_id=0)

    def test_invalid_examples_fail_before_yielding_their_batch(self):
        good = {"input_ids": [1, 2], "labels": [1, 2]}
        for ids, labels in (
            ([], []), ([1], [1]), ([1, 2], [-100, -100]), ([1, 2], [1]),
            ([1, 2], [2, 1]), ([1, 2, 3], [1, -100, 3]), ([1, 2], [1, -100]),
            ([True, 2], [1, 2]), ([-1, 2], [-100, 2]), ([1, 2], [True, 2]),
            ([1, 2], [-100.0, 2]), ([1, 2], None), ((1, 2), [1, 2]),
        ):
            bad = {"input_ids": ids, "labels": labels}
            with self.subTest(row=bad), self.assertRaises(ValueError):
                next(iter_batches([good, bad], batch_size=2, pad_token_id=0))

    def test_invalid_settings_fail_even_on_empty_input(self):
        for size, pad in ((0, 0), (True, 1), (1.5, 1), (1, -1), (1, False), (1, None)):
            with self.subTest(size=size, pad=pad), self.assertRaises(ValueError):
                list(iter_batches([], batch_size=size, pad_token_id=pad))
