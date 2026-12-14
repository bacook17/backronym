"""Check title-only training labels on fictional projects without a model."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    from v2_naming import messages
    from v2_titles import encode_titles


PREFIX = '{"question":"","reviews":[{"phrase":"'
CREATE = {"project": {"target": "STIR", "description": "Measure stellar rotation using transits.",
                      "max_internal": 0}, "title": "Stellar Transits in Rotation"}
REPAIR = {"project": {"target": "GLCA", "description": "We analyse clusters of galaxies.",
                      "original": "Galaxy Cluster", "max_internal": 1, "locks": ["Galaxy-Cluster"]},
          "title": "Galaxy-Cluster Analysis"}


class Tokenizer:
    def apply_chat_template(self, chat, *, tokenize, add_generation_prompt, enable_thinking):
        assert not tokenize and add_generation_prompt and not enable_thinking
        return "".join(f"<{m['role']}>{m['content']}" for m in chat) + "<assistant>"

    def encode(self, text, *, add_special_tokens, truncation):
        assert not add_special_tokens and not truncation
        return list(map(ord, text))

    def decode(self, ids, *, clean_up_tokenization_spaces):
        assert not clean_up_tokenization_spaces
        return "".join(map(chr, ids))


def changed(case, **fields):
    return {**case, "project": {**case["project"], **fields}}


class TitleExamples(unittest.TestCase):
    def test_generation_and_repair_learn_only_title(self):
        cases = [CREATE, REPAIR]
        rows = encode_titles(cases, [], Tokenizer(), max_length=8192)
        for case, row in zip(cases, rows, strict=True):
            prompt = Tokenizer().apply_chat_template(messages(case["project"]), tokenize=False,
                                                      add_generation_prompt=True, enable_thinking=False)
            context = prompt + PREFIX
            self.assertEqual(row["input_ids"], list(map(ord, context + case["title"])))
            self.assertEqual(row["labels"], [-100] * len(context) + list(map(ord, case["title"])))

    def test_only_eligible_answers_and_misspelled_originals(self):
        for case in (changed(REPAIR, max_internal=0), changed(CREATE, locks=["Light"]),
                     changed(CREATE, banned=["rotation"]), changed(REPAIR, original="Galaxy Core Analysis"),
                     changed(REPAIR, original="GalaxyCluster Analysis"),
                     changed(REPAIR, original=""), changed(REPAIR, original=None),
                     changed(CREATE, description="We describe STELLAR transits-in-rotation here.")):
            with self.subTest(case=case), self.assertRaises(ValueError):
                encode_titles([case], [], Tokenizer(), max_length=8192)

    def test_protect_targets_briefs_answers_and_originals(self):
        for overlap in ({"target": "glca"}, {"description": "WE analyse clusters-of-galaxies!"},
                        {"original": "GALAXY cluster ANALYSIS"}, {"original": "Galaxy-Cluster"}):
            held = {"target": "SUN", "description": "Solar data", **overlap}
            with self.subTest(overlap=overlap), self.assertRaises(ValueError):
                encode_titles([REPAIR], iter([held]), Tokenizer(), max_length=8192)

    def test_reject_reuse_within_batch(self):
        for second in ({"project": {"target": "stir", "description": "Archive of radio flares."},
                        "title": "Survey Transients in Radio"},
                       changed(REPAIR, description="Measure STELLAR rotation using transits!"),
                       {"project": {"target": "STR", "description": "Rotating star observations."},
                        "title": "STELLAR transits in rotation"}):
            with self.subTest(second=second), self.assertRaises(ValueError):
                encode_titles([CREATE, second], [], Tokenizer(), max_length=8192)

    def test_reject_malformed_cases(self):
        for cases in ([], [None], [{"title": "Sky"}], [dict(CREATE, rating=4)], [dict(CREATE, project=None)],
                      [dict(CREATE, title=None)], [dict(CREATE, title="Stellar  Transits in Rotation")],
                      [dict(CREATE, title="Stellar Transits in Rotation!")]):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                encode_titles(cases, [], Tokenizer(), max_length=8192)

    def test_reject_truncation_token_merge_and_lossy_decode(self):
        class Merge(Tokenizer):
            def encode(self, text, **options):
                return super().encode(text.replace(PREFIX + "S", "X"), **options)

        class Lossy(Tokenizer):
            def decode(self, ids, **options):
                return super().decode(ids, **options).lower()

        class MissingProject(Tokenizer):
            def apply_chat_template(self, chat, **kwargs):
                return super().apply_chat_template(chat[:-1], **kwargs)

        for tokenizer, size in ((Tokenizer(), 100), (Merge(), 8192), (Lossy(), 8192), (MissingProject(), 8192)):
            with self.subTest(tokenizer=tokenizer), self.assertRaises(ValueError):
                encode_titles([CREATE], [], tokenizer, max_length=size)
