"""Exercise the four local conditions with fake model calls and real validation."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from backronym import Request
from backronym.local_creation import local_create, writer_prompt
from backronym.shortlist import rank, validate_names
from tools.compare_adapters import collect
from tools.first_batches import report


REQUEST = Request("MAP", "We measure asteroid rotation periods.", max_internal=0)
SHORT = "Measuring Asteroid Periods"
LONG = "Measuring Small Asteroid Rotation Periods"
KEEP = dict(precision=4, clarity=4, flair=2)
DROP = dict(precision=0, clarity=0, flair=0)


class AdapterComparisonTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = Path(scratch.name)
        self.writer = self.folder / "generator.gguf"
        self.reviewer = self.folder / "astro.gguf"
        self.tokenizer = self.folder / "writer-tokenizer.json"
        self.base = self.folder / "base.gguf"
        for path in (self.base, self.writer, self.reviewer, self.tokenizer):
            path.touch()

        def fake(name, **kwargs):
            change = patch(name, **kwargs)
            self.addCleanup(change.stop)
            return change.start()

        self.runtime = fake("tools.compare_adapters.require_llama")
        self.pieces = fake("backronym._subword.Pieces.load")
        self.generate = fake("backronym._subword.generate")
        self.opened = []
        self.evaluate = Mock()
        fake("tools.compare_adapters.LocalModel", side_effect=self.open_model)
        fake("backronym.creation.post_completion", side_effect=AssertionError("Unexpected hosted call"))

    def open_model(self, base, adapter):
        self.assertEqual(base, self.base)
        if self.opened:
            self.opened[-1].close.assert_called_once_with()
        model = Mock(model=adapter)
        model.expand.side_effect = AssertionError("Unexpected vocabulary expansion")
        model.evaluate.side_effect = lambda brief, names: self.evaluate(adapter, brief, names)
        self.opened.append(model)
        return model

    def test_same_drafts_and_grading_order_with_and_without_each_adapter(self):
        original = [SHORT, "Not a match", SHORT.upper()]
        trained = [LONG, SHORT]
        self.generate.side_effect = lambda model, *_: original if model is None else trained
        self.evaluate.side_effect = lambda adapter, brief, names: [
            KEEP if (adapter is None) == (names == (SHORT,)) else DROP
        ] * len(names)
        systems = collect(REQUEST, self.folder)
        self.pieces.assert_called_once_with(self.tokenizer)
        prompt = writer_prompt(REQUEST, ())
        self.assertEqual(self.generate.call_args_list, [
            call(adapter, REQUEST, prompt, self.pieces.return_value) for adapter in (None, self.writer)
        ])
        self.assertEqual(self.evaluate.call_args_list, [
            call(adapter, REQUEST.description, names)
            for names in ((SHORT,), (LONG, SHORT)) for adapter in (None, self.reviewer)
        ])
        self.assertEqual(systems, {
            "unchanged": dict(drafts=original, grades=[KEEP]),
            "astronomy_only": dict(drafts=original, grades=[DROP]),
            "naming_only": dict(drafts=trained, grades=[DROP, DROP]),
            "combined": dict(drafts=trained, grades=[KEEP, KEEP]),
        })
        self.assertIsNot(systems["unchanged"]["drafts"], systems["astronomy_only"]["drafts"])
        self.opened[-1].close.assert_called_once_with()

        with patch("backronym.local_creation.LocalModel", side_effect=self.open_model):
            actual = local_create(REQUEST, self.folder)
        combined = systems["combined"]
        _, names = validate_names(REQUEST, combined["drafts"])
        self.assertEqual(rank(REQUEST, names, combined["grades"]), actual["suggestions"])
        self.assertEqual([item["phrase"] for item in actual["suggestions"]], [SHORT, LONG])
        systems["assistant"] = dict(drafts=[SHORT], grades=[KEEP])
        data = self.summarize(systems, [SHORT, LONG])
        self.assertEqual(data["combined"]["covered"], 1)
        self.assertEqual(data["naming_only"]["covered"], 0)
        self.assertEqual(data["astronomy_only"]["passed"], 2)
        self.assertEqual(data["astronomy_only"]["distinct"], 1)
        self.assertEqual(data["assistant"]["covered"], 1)

    def summarize(self, systems, names):
        row = dict(id="example", target="MAP", max_internal=0, systems=systems,
                   votes={name: [True, True] for name in names})
        return report([row])["systems"]

    def test_failed_writer_counts_twice_but_failed_review_only_once(self):
        self.generate.side_effect = [RuntimeError("private brief"), [LONG]]
        self.evaluate.side_effect = [ValueError("private name"), [KEEP]]
        with self.assertLogs("tools.compare_adapters", level="WARNING") as logs:
            systems = collect(REQUEST, self.folder)
        self.assertEqual(len(logs.output), 2)
        self.assertNotIn("private", "".join(logs.output))
        self.assertEqual(self.generate.call_count, 2)
        self.assertEqual(self.evaluate.call_count, 2)
        self.assertEqual(systems["unchanged"], {"failed": True})
        self.assertEqual(systems["astronomy_only"], {"failed": True})
        self.assertEqual(systems["naming_only"], dict(drafts=[LONG], failed=True))
        data = self.summarize(systems, [LONG])
        self.assertEqual(sum(row["failed"] for row in data.values()), 3)
        self.assertEqual(data["naming_only"]["useful_valid"], 1)
        self.assertEqual(data["naming_only"]["shown"], 0)
        self.assertEqual(data["combined"]["covered"], 1)
        self.opened[-1].close.assert_called_once_with()

    def test_empty_and_miss_are_distinct_and_neither_needs_review(self):
        self.generate.side_effect = [[], ["Not a match"]]
        data = self.summarize(collect(REQUEST, self.folder), [])
        self.evaluate.assert_not_called()
        self.assertEqual([data[k]["empty"] for k in ("unchanged", "naming_only")], [1, 0])
        self.assertEqual(data["combined"]["returned"], 1)
        self.assertFalse(any(row["failed"] or row["has_valid"] for row in data.values()))

    def test_invalid_grades_do_not_hide_valid_drafts(self):
        self.generate.side_effect = [[SHORT], []]
        self.evaluate.side_effect = [[], [KEEP]]
        with self.assertLogs("tools.compare_adapters", level="WARNING"):
            systems = collect(REQUEST, self.folder)
        self.assertEqual(systems["unchanged"], dict(failed=True, drafts=[SHORT]))
        self.assertEqual(systems["astronomy_only"], dict(drafts=[SHORT], grades=[KEEP]))

    def test_setup_errors_are_not_counted_as_failed_attempts(self):
        for request in (replace(REQUEST, limit=1), replace(REQUEST, locks=("Asteroid",))):
            with self.assertRaises(ValueError):
                collect(request, self.folder)
        self.runtime.assert_not_called()
        self.runtime.side_effect = RuntimeError("Missing binding")
        with self.assertRaisesRegex(RuntimeError, "Missing binding"):
            collect(REQUEST, self.folder)
        self.tokenizer.rename(self.folder / "vocabulary.npz")
        with self.assertRaisesRegex(ValueError, "writer-tokenizer"):
            collect(REQUEST, self.folder)
        self.generate.assert_not_called()
        self.assertFalse(self.opened)
