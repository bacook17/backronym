"""Check cross-task overlap without disclosing held-out text."""

import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_overlap as overlap


PROJECTS = [
    {"target": "BIRD", "description": "We use a telescope to observe dust in distant galaxies.",
     "original": "Bright Infrared Dust"},
    {"target": "SCOPE", "description": "We catalogue storms."},
]


class Corpus:
    report = {"train": {"sha256": "abc"}, "validation": {"sha256": "def"}}

    def training_texts(self):
        yield "A telescope to observe dust in distant GALAXIES. We catalogue storms."
        yield "Interstellar dust in distant galaxies."

    def validation_texts(self):
        yield "Objects include bright infrared dust and bright infrared dust."


class OverlapTest(unittest.TestCase):
    def test_spans_and_independent_splits(self):
        result = overlap.screen(PROJECTS, [], Corpus())
        self.assertEqual(result["results"]["train"], {
            "rows": 2, "rows_flagged": 1, "briefs_matched": 2, "originals_matched": 0})
        self.assertEqual(result["results"]["validation"], {
            "rows": 1, "rows_flagged": 1, "briefs_matched": 0, "originals_matched": 1})
        self.assertTrue(result["review_needed"])
        for text in ("BIRD", "dust", "galaxies", "storms"):
            self.assertNotIn(text, json.dumps(result))

    def test_title_in_review_reason_and_no_field_join(self):
        def row(reason):
            return {"messages": [
                {"content": "Bright Infrared Dust"},
                {"content": json.dumps({"target": "BIRD", "description": "Bright infrared"})},
                {"content": json.dumps({"reviews": [{"phrase": "Dust", "reason": reason}]})},
            ]}

        index = overlap.phrases(PROJECTS)
        clean = row("The word dust is missing.")
        self.assertEqual(overlap.scan(index, overlap.naming_texts([clean]))["rows_flagged"], 0)
        copied = row("Compare with Ｂright Infrared-Dust.")
        result = overlap.scan(index, overlap.naming_texts([clean, copied, copied]))
        self.assertEqual((result["rows_flagged"], result["originals_matched"]), (2, 1))

    def test_no_substrings_or_cross_document_hits(self):
        index = overlap.phrases(PROJECTS)
        result = overlap.scan(index, [["We catalogue stormscapes."], ["Bright infrared"], ["dust"]])
        self.assertEqual(result["rows_flagged"], 0)

    def test_nonempty_word_required(self):
        with self.assertRaises(ValueError):
            overlap.phrases([{"description": "..."}])

    def test_cli_stops_for_hits_or_invalid_inputs(self):
        with patch.object(sys, "argv", ["v2_overlap.py", "ignored", "--direct"]), \
                patch.object(overlap, "evaluation_projects", return_value=PROJECTS), \
                patch.object(overlap, "naming_rows", return_value=[]), \
                patch.object(overlap, "ReviewedProse", return_value=Corpus()) as corpus, \
                patch("builtins.print") as output, patch("sys.stderr") as error:
            with self.assertRaises(SystemExit) as hit:
                overlap.main()
            corpus.assert_called_once_with(Path("ignored"), direct=True)
            self.assertEqual(hit.exception.code, 3)
            self.assertTrue(json.loads(output.call_args.args[0])["review_needed"])
            corpus.side_effect = ValueError("private manuscript")
            with self.assertRaises(SystemExit) as invalid:
                overlap.main()
            self.assertEqual(invalid.exception.code, 1)
            self.assertNotIn("private", str(error.write.call_args_list))
            self.assertEqual(output.call_count, 1)
