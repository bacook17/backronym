"""Synthetic subword searches without model weights or network access."""

from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backronym import Request, _subword
from backronym.align import align


STOP = 151645
REQ = Request("AB", "Synthetic project")


class Spelling(unittest.TestCase):
    def test_internal_budget_and_alternative_alignments_match_the_checker(self):
        # Taking the B inside Amber would leave no budget for the O in Beacon.
        for target, phrase in (("ABO", "Amber Beacon"), ("CS", "Clusters"),
                               ("CRS", "Clusters"), ("CSRS", "Clusters"), ("CB", "Cloud-Bands")):
            for cap in (0, 1, 2, None):
                with self.subTest(target=target, cap=cap):
                    guide = _subword.Progress(Request(target, "Synthetic project", max_internal=cap))
                    _, _, complete = guide.evaluate(phrase)
                    # The search spends at most two internal letters even for an unlimited request.
                    budget = 2 if cap is None else cap
                    expected = align(target, phrase, budget, allow_skips=True)
                    self.assertEqual(complete, expected is not None)

    def test_skipping_content_costs_points_but_remains_possible_at_zero_budget(self):
        guide = _subword.Progress(Request("CS", "Synthetic project", max_internal=0))
        direct = guide.evaluate("Clouds Stars")
        self.assertEqual(guide.evaluate("Clouds of Stars"), direct)
        _, bonus, complete = guide.evaluate("Clouds of Young Red Giant Stars")
        self.assertTrue(complete)
        self.assertLess(bonus, direct[1])

    def test_invalid_targets_prefixes_and_endings(self):
        for target in ("", "A|B", "A" * 17):
            with self.assertRaises(ValueError):
                _subword.Progress(Request(target, "Synthetic project"))
        guide = _subword.Progress(REQ)
        for phrase in ("", "Blue Amber", "A  Bay", "A,Bay", "A? Bay", "A\nBay", "A" * 257):
            self.assertIsNone(guide.evaluate(phrase), phrase)
        for phrase in ("Amber-", "Amber ", "Amber of"):
            self.assertFalse(_subword.end_ok(phrase))
        self.assertTrue(_subword.end_ok("Amber?"))


class TokenPieces(unittest.TestCase):
    def numpy(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Token indexing requires the optional local-v2 extra.")
        return np

    def test_pin_checked_before_parsing(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "tokenizer.json"
            path.write_bytes(b"untrusted")
            with patch("json.loads") as parse, self.assertRaisesRegex(ValueError, "tokenizer.json"):
                _subword.Pieces.load(path)
            parse.assert_not_called()

    def test_missing_optional_dependency(self):
        with patch.dict("sys.modules", {"numpy": None}), self.assertRaisesRegex(RuntimeError, "local-v2 extra"):
            _subword.Pieces({1: "Cloud"})

    def test_space_marker_filter_tied_cutoff_and_rare_initial(self):
        np = self.numpy()
        vocab = {f"Atom{i}": i for i in reversed(range(26))}
        vocab.update({"ĠBay": 26, "Bay": 27, "Ċ": 28, "<|im_end|>": 29})
        raw = json.dumps({"model": {"vocab": vocab}}).encode()
        with TemporaryDirectory() as folder, patch.object(_subword, "PIN", sha256(raw).hexdigest()):
            path = Path(folder) / "tokenizer.json"
            path.write_bytes(raw)
            pieces = _subword.Pieces.load(path)
        self.assertEqual(pieces.text[26], " Bay")
        self.assertEqual(set(pieces.text), set(range(28)))
        scores = np.zeros(30)
        first = list(range(24))
        self.assertEqual(pieces.candidates(scores, "AB", 0, ""), first)
        self.assertEqual(pieces.candidates(scores, "AB", 1, "Atom"), first + [26])
        self.assertEqual(pieces.candidates(scores, "AB", 1, "Atom-"), first + [27])

    def test_probabilities_include_tokens_outside_the_title_grammar(self):
        np = self.numpy()
        pieces = _subword.Pieces({1: "Abacus?", 2: "Amber?"})
        runner = Mock()
        runner.begin.return_value = np.array([[0., 3., 2., -20.]])
        # The first branch prefers an excluded token (3) over stopping (0).
        runner.step.return_value = np.array([[0., -20., -20., 9.], [0., -20., -20., -20.]])
        paths = _subword.explore(REQ, runner, [1], pieces, 0)
        self.assertEqual([p.text for p in paths], ["Amber?", "Abacus?"])


class Generation(unittest.TestCase):
    def setUp(self):
        self.model = Mock()
        self.model.n_vocab.return_value = 151936
        self.model.n_ctx.return_value = 97  # One prompt token plus six paths of up to 16 tokens.
        self.model.tokenize.side_effect = lambda raw, **kw: [STOP] if raw == b"<|im_end|>" else [0]
        self.pieces = Mock(text={1: "Am", 2: "Ab", 3: "A", 4: "AM", 5: "ber", 6: "le",
                                 7: " Bird", 8: " Beat"})
        self.pieces.open = list(self.pieces.text)
        self.pieces.candidates.side_effect = lambda row, *_: [i for i in row if i != STOP]

    @patch("backronym._branches.Parallel")
    def test_incompatible_model_or_context_never_opens_decoder(self, parallel):
        self.model.n_ctx.return_value = 96
        with self.assertRaisesRegex(ValueError, "Shorten"):
            _subword.generate(self.model, REQ, "Prompt", self.pieces)
        self.model.n_ctx.return_value = 97
        self.model.n_vocab.return_value = STOP
        with self.assertRaisesRegex(ValueError, "Qwen3"):
            _subword.generate(self.model, REQ, "Prompt", self.pieces)
        self.model.n_vocab.return_value = 151936
        for stop in ([], [STOP - 1], [STOP, STOP]):
            self.model.tokenize.side_effect = [[0], stop]
            with self.assertRaisesRegex(ValueError, "Qwen3"):
                _subword.generate(self.model, REQ, "Prompt", self.pieces)
        parallel.assert_not_called()

    @patch("backronym._guided._log_probabilities", lambda row: row.__getitem__)
    @patch("backronym._branches.Parallel")
    def test_finished_titles_use_stop_probability_then_token_order(self, parallel):
        # Already normalized log probabilities for the visible edges. The omitted
        # mass belongs to tokens outside the title grammar.
        runner = parallel.return_value.__enter__.return_value
        runner.begin.return_value = [{4: -2., 3: -2., 2: -2., 1: -2.}]
        rows = {
            1: {5: -1.}, 2: {6: -1., STOP: -.9}, 3: {7: -.5, 8: -1.2}, 4: {5: -1.},
            5: {STOP: -.1}, 6: {STOP: -.1}, 7: {STOP: -3.}, 8: {STOP: -.1},
        }
        runner.step.side_effect = lambda edges: [rows[token] for _, token in edges]
        self.model.detokenize.side_effect = lambda ids: "".join(self.pieces.text[i] for i in ids).encode()
        result = _subword.generate(self.model, REQ, "Prompt", self.pieces)
        # The two internal spellings tie. A Beat has a higher search bonus,
        # A Bird has a weak stop, and Ab wins only before length normalization.
        self.assertEqual(result, ["Amber", "Able", "A Beat"])
        runner.begin.assert_called_once_with([0])
        self.assertCountEqual(runner.step.call_args_list[0].args[0], [(0, 1), (0, 2), (0, 3)])

        self.model.detokenize.side_effect = None
        self.model.detokenize.return_value = b"Different spelling"
        with self.assertRaisesRegex(ValueError, "tokenizer"):
            _subword.generate(self.model, REQ, "Prompt", self.pieces)
