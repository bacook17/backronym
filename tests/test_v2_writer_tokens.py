"""Synthetic writer examples with a reversible, caller-supplied tokenizer."""

from hashlib import sha256
import unittest
from unittest.mock import Mock

from backronym import Request
from backronym.local_creation import writer_prompt
from tools.v2_batches import summarize_batches
from tools.v2_tokens import encode_qwen_writer


TEXT = "We trace the orbits of stars near β Pictoris."
NAME = "Mapping Stellar Orbits"
END = "<|im_end|>"
PAIR = dict(source_sha256=sha256(TEXT.encode()).hexdigest(), name=NAME,
            target="MASO", max_internal=1, positions=[0, 1, 8, 16])


class Tokenizer:
    def __init__(self, target="MASO", budget=1, *, name=NAME, prefix=(151644, 4, 151645),
                 answer=(0, 151642), stop=(151645,), full=None):
        prompt = writer_prompt(Request(target, TEXT, max_internal=budget), ())
        self.tokens = {
            prompt: list(prefix), name: list(answer), END: list(stop),
            name + END: [*answer, *stop],
            prompt + name + END: [*prefix, *answer, *stop] if full is None else full,
        }

    def encode(self, text, *, add_special_tokens, truncation):
        assert add_special_tokens is False and truncation is False
        return self.tokens[text]

    def decode(self, ids, *, skip_special_tokens, clean_up_tokenization_spaces):
        assert skip_special_tokens is False and clean_up_tokenization_spaces is False
        return next(text for text, tokens in self.tokens.items() if tokens == ids)


class WriterTokensTest(unittest.TestCase):
    def test_exact_prompt_and_unshifted_answer_including_one_stop(self):
        rows = []
        for target, budget, positions in (("MO", 0, (0, 16)),  # Skip Stellar.
                                          ("MASO", 1, [0, 1, 8, 16]),
                                          ("MAPSO", 2, [0, 1, 2, 8, 16])):
            pair = dict(PAIR, target=target, max_internal=budget, positions=positions)
            row = encode_qwen_writer(TEXT, Tokenizer(target, budget), **pair)
            self.assertEqual(row, {"input_ids": [151644, 4, 151645, 0, 151642, 151645],
                                   "labels": [-100, -100, -100, 0, 151642, 151645]})
            rows.append(row)
        counts = summarize_batches(rows, batch_size=2, pad_token_id=151643)
        self.assertEqual(counts["predicted_tokens"], 9)

    def test_saved_training_offsets_survive_the_lower_creation_skip_cost(self):
        # The stored A is in 'Star'. Current creation can use 'a' and skip 'Star'.
        name = "Mapping a Star Population"
        tok = Tokenizer("MAP", 1, name=name)
        pair = dict(PAIR, name=name, target="MAP", positions=[0, 12, 15])
        example = encode_qwen_writer(TEXT, tok, **pair)
        self.assertEqual(example["labels"], [-100, -100, -100, 0, 151642, 151645])
        with self.assertRaisesRegex(ValueError, "positions"):
            encode_qwen_writer(TEXT, tok, **dict(pair, positions=[0, 8, 15]))

    def test_credit_and_exact_spelling_before_tokenization(self):
        tokenizer = Mock()
        for text in (" " + TEXT, TEXT + "\n", TEXT + "  stars", TEXT + "<think>", TEXT + "\u200b"):
            pair = dict(PAIR, source_sha256=sha256(text.encode()).hexdigest())
            with self.subTest(text=text), self.assertRaises(ValueError):
                encode_qwen_writer(text, tokenizer, **pair)
        for change in (
            dict(source_sha256="0" * 64), dict(source_sha256=PAIR["source_sha256"].upper()),
            dict(name=NAME + " "), dict(name=NAME + END), dict(name=NAME + "\u200b"),
            dict(target="maso"), dict(target=" MASO"), dict(target="M"), dict(target="M" * 17),
            dict(max_internal=True), dict(max_internal=0), dict(max_internal=2),
            dict(max_internal=3, target="MAPPSO", positions=[0, 1, 2, 3, 8, 16]),
            dict(target="MPO", positions=[0, 3, 16]),  # The first P wins.
            dict(positions=[False, 1, 8, 16]), dict(positions=[0, 1.0, 8, 16]),
            dict(positions=[0, 1, 8, 17]), dict(positions=None),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, tokenizer, **dict(PAIR, **change))
        tokenizer.encode.assert_not_called()

    def test_answer_and_context_limits_include_the_stop(self):
        for length in (1, 63):
            tokenizer = Tokenizer(prefix=[4] * (1023 - length), answer=[5] * length)
            row = encode_qwen_writer(TEXT, tokenizer, **PAIR)
            self.assertEqual(len(row["input_ids"]), 1024)
            self.assertEqual(row["labels"].count(-100), 1023 - length)
        for prefix, answer in ((0, 2), (3, 0), (3, 64), (1022, 2)):
            tokenizer = Tokenizer(prefix=[4] * prefix, answer=[5] * answer)
            with self.subTest(prefix=prefix, answer=answer), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, tokenizer, **PAIR)

    def test_malformed_or_special_ids_and_wrong_terminators(self):
        # Qwen3 encodes both thinking tags even when the thinking block is empty.
        prefix = [151644, 4, 151645, 151644, 151667, 151668]
        row = encode_qwen_writer(TEXT, Tokenizer(prefix=prefix), **PAIR)
        self.assertEqual(row["labels"][:len(prefix)], [-100] * len(prefix))
        for token in (-1, True, [2], 1.0, 151643, 151645, 151667, 151668):
            with self.subTest(token=token), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, Tokenizer(answer=[token, 5]), **PAIR)
        for options in (dict(prefix=[True]), dict(prefix=[151657]), dict(prefix=[151669]),
                        dict(full=(151644, 4, 151645, 0, 151642, 151645)),
                        dict(full=[151644, 4, 151645, False, 151642, 151645])):
            with self.subTest(options=options), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, Tokenizer(**options), **PAIR)
        for stop in ([], [151643], [151645, 151645], [151645, 10]):
            with self.subTest(stop=stop), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, Tokenizer(stop=stop), **PAIR)

    def test_lossy_decoding_and_changes_to_prompt_or_answer_tokens(self):
        tokenizer = Tokenizer()
        tokenizer.decode = Mock(return_value="changed")
        with self.assertRaises(ValueError):
            encode_qwen_writer(TEXT, tokenizer, **PAIR)
        # Both alternatives still decode to the full string.
        for full in ([151644, 4, 8, 151642, 151645], [151644, 4, 151645, 7, 151645]):
            with self.subTest(full=full), self.assertRaises(ValueError):
                encode_qwen_writer(TEXT, Tokenizer(full=full), **PAIR)
