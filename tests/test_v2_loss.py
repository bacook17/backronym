"""Synthetic checks of token weighting, document boundaries and private errors."""

from hashlib import sha256
from importlib.util import find_spec
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_loss


class Prose:
    report = {"validation": {"rows": 2, "sha256": "abc"}}

    def validation_texts(self):
        yield "é"
        yield "short"

    def training_texts(self):
        raise AssertionError("Do not score training rows.")


class Model:
    def __init__(self):
        self.calls = []
        self.scores = [None] * 8

    def tokenize(self, text, *, add_bos, special):
        if add_bos or special:
            raise AssertionError("Expected raw text.")
        return {"é".encode(): [1, 0, 1, 1], b"short": [0, 1]}[text]

    def n_ctx(self):
        return 4

    def n_vocab(self):
        return 2

    def reset(self):
        self.calls.append("reset")
        self.n_tokens = 0

    def eval(self, ids):
        self.calls.append(ids)
        self.n_tokens += len(ids)


class ValidationTest(unittest.TestCase):
    def test_shift_and_token_weighting(self):
        model = Model()
        def loss(scores, targets):
            self.assertEqual(len(scores), len(targets))
            return {(0, 1, 1): math.log(2), (1,): math.log(8)}[tuple(targets)]

        with patch.object(v2_loss, "mean_loss", loss):
            report = v2_loss.evaluate(model, Prose())
        self.assertEqual(model.calls, ["reset", [1, 0, 1], "reset", [0]])
        self.assertEqual(report["input_tokens"], 6)
        self.assertEqual(report["tokens"], 4)
        self.assertEqual(report["longest"], 4)
        self.assertAlmostEqual(report["perplexity"], 2**1.5)
        self.assertNotIn("short", str(report))

    def test_limit_and_missing_rows(self):
        with patch.object(v2_loss, "mean_loss", return_value=0.0):
            report = v2_loss.evaluate(Model(), Prose(), 1)
            self.assertEqual((report["passages"], report["available"], report["tokens"]), (1, 2, 3))
            for count in (0, -1, 3, True):
                with self.assertRaises(ValueError):
                    v2_loss.evaluate(Model(), Prose(), count)
            for rows in (["short"], ["short"] * 3):
                with patch.object(Prose, "validation_texts", return_value=rows), self.assertRaises(ValueError):
                    v2_loss.evaluate(Model(), Prose())

    def test_invalid_inputs_before_model_evaluation(self):
        for ids in ([], [1], [1]*5, [-1, 0], [0, 2], [1, True]):
            model = Model()
            with patch.object(model, "tokenize", return_value=ids), self.assertRaises(ValueError):
                v2_loss.evaluate(model, Prose())
            self.assertFalse(model.calls)

    def test_checkpoint_digest_and_sanitized_failure(self):
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / "model"
            file.write_bytes(b"fictional")
            digest = sha256(b"fictional").hexdigest()
            self.assertEqual(v2_loss.check_model(file, digest), digest)
            with self.assertRaises(ValueError):
                v2_loss.check_model(file, "wrong")
            args = ["v2_loss.py", str(file), root, "--sha256", digest]
            with patch.object(v2_loss, "ReviewedProse", side_effect=ValueError("private passage")) as reader, \
                    patch.object(sys, "argv", args), patch("sys.stderr") as error, self.assertRaises(SystemExit):
                v2_loss.main()
            reader.assert_called_once_with(Path(root), direct=True)
            self.assertNotIn("private passage", str(error.write.call_args_list))

    @unittest.skipUnless(find_spec("numpy"), "Optional local runtime dependency")
    def test_stable_loss_for_shifted_targets_and_large_logits(self):
        import numpy as np
        scores = np.array([[10001, 10000], [-10000, -9999]], dtype=np.float32)
        self.assertAlmostEqual(v2_loss.mean_loss(scores, [0, 1]), math.log1p(math.exp(-1)))
        self.assertAlmostEqual(v2_loss.mean_loss(scores, [1, 0]), math.log1p(math.exp(1)))
        for scores, targets in ((scores, [0]), (scores, [2, 0]), (scores, [-1, 0]),
                                (np.array([[math.nan, 0]]), [1]), (np.array([[-math.inf, 0]]), [1])):
            with self.assertRaises(ValueError):
                v2_loss.mean_loss(scores, targets)
