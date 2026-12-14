"""Shared excerpts in reviewed prose are review signals, not exportable data."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_passages as passages


class Corpus:
    def __init__(self, train, validation):
        self.train = train
        self.validation = validation
        self.report = {key: {"rows": len(rows), "sha256": key + "-hash"}
                       for key, rows in (("train", train), ("validation", validation))}

    def training_texts(self):
        yield from self.train

    def validation_texts(self):
        yield from self.validation


class SharedPassages(unittest.TestCase):
    def test_many_to_many_repeats_and_normalization(self):
        corpus = Corpus(["Ｄust and gas. Dust and gas.", "Dust and gas in clusters"],
                        ["dust-and-gas", "GAS in clusters", "Dust and gas in clusters"])
        report = passages.screen(corpus, 3)
        self.assertTrue(report["review_needed"])
        self.assertEqual(report["splits"]["train"]["rows_flagged"], 2)
        self.assertEqual(report["splits"]["validation"]["rows_flagged"], 3)
        self.assertNotIn("rows_flagged", corpus.report["train"])

    def test_no_cross_document_or_partial_word_hits(self):
        corpus = Corpus(["cold", "molecular gas", "molecular gas is cold", "bright dark stars"],
                        ["cold molecular gas", "molecular gas", "is cold", "bright dark star"])
        self.assertFalse(passages.screen(corpus, 3)["review_needed"])
        for length in (True, 0, -1, 2.5):
            with self.assertRaises(ValueError):
                passages.screen(corpus, length)

    def test_cli_selects_a_reviewed_split_and_reports_counts_only(self):
        text = "very cold carbon monoxide gas near dense interstellar clouds"
        corpus = Corpus([text], [text])
        with patch.object(passages, "ReviewedProse", return_value=corpus) as reader:
            with patch.object(sys, "argv", ["check", "private"]), redirect_stdout(StringIO()) as out:
                passages.main()
                self.assertEqual(json.loads(out.getvalue())["words"], 20)
                reader.assert_called_once_with(Path("private"), direct=False)
            with patch.object(sys, "argv", ["check", "private", "--direct", "--words", "8"]), \
                    redirect_stdout(StringIO()) as out, self.assertRaises(SystemExit) as status:
                passages.main()
            self.assertEqual(status.exception.code, 3)
            self.assertNotIn("carbon", out.getvalue())
            self.assertEqual(json.loads(out.getvalue())["splits"]["train"]["sha256"], "train-hash")
            reader.assert_called_with(Path("private"), direct=True)

    def test_read_failure_discloses_no_inputs(self):
        class Changed(Corpus):
            def training_texts(self):
                yield "private " * 20
                raise ValueError("private credit changed")

        with patch.object(sys, "argv", ["check", "directory"]), \
                patch.object(passages, "ReviewedProse", return_value=Changed([], ["private " * 20])), \
                redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err, \
                self.assertRaises(SystemExit) as status:
            passages.main()
        self.assertEqual(status.exception.code, 1)
        self.assertNotIn("private", err.getvalue())
        self.assertEqual(out.getvalue(), "")
