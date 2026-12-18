"""Exercise the four local conditions with fake model calls and real validation."""

from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from backronym import Request
from backronym.local_creation import local_create, writer_prompt
from backronym.shortlist import rank, validate_names
from tools.blind_batches import forms, restore
from tools.compare_adapters import collect, record
from tools.first_batches import report
from tools.v2_progress import Journal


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
        self.runtime.return_value = SimpleNamespace(__version__="mock")
        fake("backronym._subword._numpy", return_value=SimpleNamespace(__version__="fixture"))
        self.output = self.folder / "private.json"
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

    def test_interrupted_review_keeps_the_writer_and_earlier_grades(self):
        projects = {"a": REQUEST}
        self.generate.side_effect = [[SHORT, "Miss", SHORT.upper()], [LONG]]
        self.evaluate.side_effect = [[KEEP], KeyboardInterrupt, [DROP], [KEEP]]
        with self.assertRaises(KeyboardInterrupt):
            record(projects, self.folder, self.output, revision="one")
        self.assertFalse(self.output.exists())
        self.assertEqual(self.generate.call_count, 1)
        result = record(projects, self.folder, self.output, revision="one", resume=True)
        self.assertEqual(self.generate.call_count, 2)
        self.assertEqual(self.evaluate.call_count, 4)
        self.assertEqual(result, json.loads(self.output.read_bytes()))
        self.assertEqual(result["failures"], {"1/astronomy_only": "Interrupted"})
        self.assertEqual(set(result["seconds"]),
                         {"1/base", "1/unchanged", "1/trained", "1/naming_only", "1/combined"})
        self.assertEqual(result["rows"][0]["systems"]["unchanged"],
                         dict(drafts=[SHORT, "Miss", SHORT.upper()], grades=[KEEP]))

        def complete(form):
            packet = json.loads(form)
            for card in packet.values():
                self.assertEqual(set(card["verdicts"]), {SHORT, LONG})
                card["verdicts"] = {SHORT: "Y", LONG: "Y"}
            return json.dumps(packet)

        seed = b"synthetic-reader-forms"
        left, right = forms(result["rows"], seed=seed)
        rows = restore(result["rows"], complete(left), complete(right), seed=seed)
        counts = report(rows, writers=dict(unchanged="base", astronomy_only="base",
                                           naming_only="trained", combined="trained"))
        self.assertEqual(counts["writers"]["base"],
                         dict(returned=3, failed=0, empty=0, validation_rejected=1, duplicates=1, distinct=1))
        self.assertEqual(counts["systems"]["astronomy_only"]["unrated"], 1)
        self.assertEqual(counts["systems"]["naming_only"]["review_rejected"], 1)
        self.assertEqual(counts["systems"]["combined"]["covered"], 1)
        for resume in (False, True):
            with self.assertRaises(FileExistsError):
                record(projects, self.folder, self.output, revision="one", resume=resume)
        self.assertEqual(len(self.opened), 6)

    def test_writer_lost_before_save_and_no_valid_names_on_other_project(self):
        projects = {"one": REQUEST, "two": replace(REQUEST, description="Measure asteroid positions.")}
        self.generate.side_effect = [[SHORT], [LONG], [], ["Wrong"]]
        self.evaluate.side_effect = [RuntimeError("private model message"), [KEEP]]

        def lose_first_reply(log, run):
            if run["replies"].get("1/base") == [SHORT]:
                raise OSError("out of space")
            save(log, run)

        save = Journal.save
        with patch.object(Journal, "save", lose_first_reply), self.assertRaisesRegex(OSError, "out of space"):
            record(projects, self.folder, self.output, revision="one")
        self.assertEqual(len(self.opened), 1)
        with self.assertLogs("tools.compare_adapters", level="WARNING") as logs:
            with patch("tools.compare_adapters.publish", side_effect=OSError), self.assertRaises(OSError):
                record(projects, self.folder, self.output, revision="one", resume=True)
        self.assertNotIn("private", "".join(logs.output))
        result = record(projects, self.folder, self.output, revision="one", resume=True)
        self.assertEqual(self.generate.call_count, 4)
        self.assertEqual(self.evaluate.call_count, 2)
        self.assertNotIn("private model message", self.output.read_text(encoding="utf-8"))
        self.assertEqual(result["failures"], {"1/base": "Interrupted", "1/naming_only": "RuntimeError"})
        first, second = result["rows"]
        for label in ("unchanged", "astronomy_only"):
            self.assertEqual(first["systems"][label], {"failed": True})
            self.assertEqual(second["systems"][label], dict(drafts=[], grades=[]))
        self.assertEqual(first["systems"]["naming_only"], dict(drafts=[LONG], failed=True))
        self.assertEqual(second["systems"]["combined"], dict(drafts=["Wrong"], grades=[]))

    def test_resume_rejects_changed_settings_before_new_model_calls(self):
        projects = {"one": REQUEST, "two": REQUEST}
        self.generate.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            record(projects, self.folder, self.output, revision="one")

        def reject(inputs=projects, revision="one"):
            with self.assertRaisesRegex(ValueError, "settings differ"):
                record(inputs, self.folder, self.output, revision=revision, resume=True)

        reject(revision="two")
        reject(dict(reversed(projects.items())))
        reject(dict(projects, two=replace(REQUEST, max_internal=1)))
        reject(dict(projects, two=replace(REQUEST, description="Another brief.")))
        reject(dict(projects, two=replace(REQUEST, target="ABC")))
        for path in (self.base, self.writer, self.reviewer, self.tokenizer):
            path.write_bytes(b"changed")
            reject()
            path.write_bytes(b"")
        self.runtime.return_value.__version__ = "other"
        reject()
        self.assertEqual(len(self.opened), 1)

    def test_bad_setup_or_failed_reservation_cannot_launch_a_model(self):
        for inputs in ({}, {"": REQUEST}, {"one": REQUEST, "two": replace(REQUEST, limit=2)}):
            with self.assertRaises(ValueError):
                record(inputs, self.folder, self.output, revision="one")
        self.assertFalse(self.output.with_suffix(".json.progress").exists())
        save = Journal.save

        def fail_reservation(log, run):
            if run["failures"]:
                raise OSError("reservation failed")
            save(log, run)

        with patch.object(Journal, "save", fail_reservation), self.assertRaises(OSError):
            record({"a": REQUEST}, self.folder, self.output, revision="one")
        self.assertFalse(self.opened)
