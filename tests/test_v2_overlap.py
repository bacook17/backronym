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
    def test_drafts_match_within_one_document_and_count_once_per_attempt(self):
        drafts = ["Small Dust Grains", "Dust Grains", "dust grains", "Halo", "Dark Matter"]
        docs = ["Small dust", "Grains", "With ＤＵＳＴ_grains.", "Dust-grains", "Dust-grains"]
        result = overlap.draft_overlap(drafts, iter(docs))
        # A run stops between the first two documents. Both drafts count even
        # when they share wording and each matches several sources.
        self.assertEqual(result, {
            "drafts": 5, "sources": 5, "contained": 2,
            "longest_words": {"0": 2, "2": 3},
        })
        for text in ("dust", "halo", "matter", "grains"):
            self.assertNotIn(text, json.dumps(result).lower())

    def test_longest_run_can_start_late_and_repeat(self):
        drafts = ["Rapid radio radio bursts", "radio radio", "Radio radio radio", "bursts"]
        result = overlap.draft_overlap(drafts, ["Search for radio radio bursts", "rapid"])
        self.assertEqual(result["longest_words"], {"1": 1, "2": 2, "3": 1})
        self.assertEqual(result["contained"], 2)
        # Reusing a position in the same source word would create a false match.
        self.assertEqual(overlap.draft_overlap(["radio radio"], ["radio"])["contained"], 0)

    def test_draft_lengths_are_not_limited_to_the_brief_screen_window(self):
        text = " ".join(str(n) for n in range(19))
        r = overlap.draft_overlap([text, text + " missing"], ["Prefix " + text])
        self.assertEqual((r["contained"], r["longest_words"]), (1, {"19": 2}))
        self.assertEqual(overlap.draft_overlap([], ["source"]),
                         {"drafts": 0, "sources": 1, "contained": 0, "longest_words": {}})

    def test_missing_or_invalid_draft_screen_data_cannot_look_clean(self):
        for invalid in (None, ["..."], ["  "], [b"text"], "private", {"private": "contents"}, [1]):
            for args in ((invalid, ["source"]), (["private"], invalid)):
                with self.subTest(args=args):
                    with self.assertRaises(ValueError) as caught:
                        overlap.draft_overlap(*args)
                    self.assertNotIn("private", str(caught.exception))
        with self.assertRaises(ValueError):
            overlap.draft_overlap(["private"], iter(()))
        with self.assertRaises(ValueError):
            overlap.draft_overlap(["private"], ["private", " "])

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

    def test_pairs_cover_both_titles_and_count_each_brief_once(self):
        pair = {"description": "In distant galaxies.", "titles": ["Bright Infrared Dust", "Cool Radio Dust"]}
        row = {"messages": [{}, {"content": json.dumps({"reason": "Cool radio-dust in distant galaxies."})}]}
        clean = [{"target": "HALO", "description": "Measure a stellar halo."}]
        original = overlap.screen(clean, [row], Corpus())
        self.assertFalse(original["review_needed"])
        self.assertNotIn("pairs_sha256", original)
        report = overlap.screen(clean, [row], Corpus(), pairs=[pair])
        self.assertEqual(report["suite_sha256"], original["suite_sha256"])
        self.assertEqual(report["pairs_sha256"], overlap.digest([pair]))
        self.assertEqual((report["projects"], report["pairs"]), (1, 1))
        self.assertTrue(report["review_needed"])
        self.assertEqual(report["results"]["naming"], {
            "rows": 1, "rows_flagged": 1, "briefs_matched": 1, "originals_matched": 1})
        self.assertEqual(report["results"]["train"]["briefs_matched"], 1)
        self.assertEqual(report["results"]["validation"]["originals_matched"], 1)
        for word in ("distant", "Dust", "radio"):
            self.assertNotIn(word, json.dumps(report))

    def test_invalid_pairs_do_not_silently_drop_checks(self):
        pair = {"description": "A brief", "titles": ["One", "Two"]}
        for invalid in ([], "text", [None], [dict(pair, key=1)], [dict(pair, description=None)],
                        [dict(pair, description="...")], [dict(pair, titles=["One"])],
                        [dict(pair, titles=["One", None])], [dict(pair, titles=["One", "..."])],
                        [dict(pair, titles=["one", "Ｏne!"])]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                overlap.screen(PROJECTS, [], Corpus(), pairs=invalid)

    def test_cli_pair_only_hit_and_null_file(self):
        pair = {"description": "A private brief", "titles": ["Distant Galaxies", "Other"]}
        with patch.object(sys, "argv", ["v2_overlap.py", "ignored", "--pairs", "pairs.json"]), \
                patch.object(overlap, "load", side_effect=[[pair], None]) as load, \
                patch.object(overlap, "ReviewedProse", return_value=Corpus()), \
                patch("builtins.print") as output, patch("sys.stderr") as error:
            with self.assertRaises(SystemExit) as hit:
                overlap.main()
            self.assertEqual(hit.exception.code, 3)
            load.assert_called_once_with(Path("pairs.json"))
            self.assertEqual(json.loads(output.call_args.args[0])["pairs"], 1)
            with self.assertRaises(SystemExit) as invalid:
                overlap.main()
            self.assertEqual(invalid.exception.code, 1)
            self.assertNotIn("private", str(error.write.call_args_list))
            self.assertEqual(output.call_count, 1)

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
