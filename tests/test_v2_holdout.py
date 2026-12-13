"""Exercise a private evaluation using only invented test data."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2


class PrivateSuite(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "projects.json"
        self.project = {"target": "BITS", "description": "We take infrared spectra of brown dwarfs.",
                        "original": "Brown Dwarf Infrared Transit Survey"}

    def write(self, projects):
        self.path.write_text(json.dumps(projects), encoding="utf-8")
        return self.path

    def test_held_out_titles_and_projects_do_not_leak_to_training(self):
        demo = v2.load(v2.NAMING)[0]
        for change in ({"target": demo["project"]["target"].lower()},
                       {"description": demo["project"]["description"].upper()},
                       {"original": demo["reply"]["reviews"][0]["phrase"].lower()}):
            self.write([{**self.project, **change}])
            with self.assertRaisesRegex(ValueError, "already used"):
                v2.prepare(self.root / "out", v2.NAMING, self.path)
            self.assertFalse((self.root / "out").exists())

    def test_duplicate_aliases_and_previously_exercised_projects(self):
        for other in (dict(self.project, target="bits", description="Other."),
                      dict(self.project, target="CODE", description=self.project["description"].upper()),
                      v2.load(v2.PROJECTS)[0], v2.load(v2.REFERENCE)[0]["project"]):
            with self.assertRaisesRegex(ValueError, "already used"):
                v2.evaluation_projects(self.write([self.project, other]))

    def test_original_reuse_blocked_for_private_runs_and_custom_teaching_sets(self):
        reused = next(row["original"] for row in v2.load(v2.PROJECTS) if "original" in row)
        with self.assertRaisesRegex(ValueError, "already used"):
            v2.evaluation_projects(self.write([dict(self.project, original=reused.upper())]))
        with self.assertRaisesRegex(ValueError, "already used"):
            v2.evaluation_projects(self.write([self.project, dict(
                self.project, target="PINE", description="We observe star clusters.")]))
        demo = v2.load(v2.NAMING)[0]
        for text in (self.project["description"], self.project["original"]):
            # Even a different target cannot sneak a private title into the teaching input.
            example = dict(demo, project=dict(demo["project"], original=text))
            example["reply"] = dict(demo["reply"], original=dict(
                faithful=False, precision=0, clarity=0, flair=0, reason="Different topic."))
            path = self.root / "custom.json"
            path.write_text(json.dumps([example]), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "held-out"):
                v2.naming_rows(path, [dict(self.project, original=text)])

    def test_prepare_and_compare_with_separate_key(self):
        out = self.root / "out"
        with patch.object(sys, "argv", ["v2.py", "prepare", str(out), "--projects",
                                        str(self.write([self.project]))]), patch("sys.stdout"):
            v2.main()
        self.assertNotIn("BITS", (out / "naming.jsonl").read_text(encoding="utf-8"))
        run = v2.load(out / "run.json")
        self.assertEqual(run["replies"], {"BITS": None})
        self.assertEqual(set(v2.load(out / "prompts.json")["cases"]), {"BITS"})
        run.update(stage="base", checkpoint="fixture",
                   replies={"BITS": {"reviews": [], "original": {"faithful": True}}})
        answer = self.root / "answers.json"
        answer.write_text(json.dumps(run), encoding="utf-8")
        key = {"suite_sha256": run["suite_sha256"], "faithful": {"BITS": False}}
        labels = self.root / "key.json"
        labels.write_text(json.dumps(key), encoding="utf-8")
        with patch.object(sys, "argv", ["v2.py", "compare", str(answer), "--projects",
                                        str(self.path), "--verdicts", str(labels)]), patch("builtins.print") as output:
            v2.main()
        scored = json.loads(output.call_args.args[0])[0]
        self.assertEqual(scored["original_accuracy"]["missed_error"], 1)
        self.assertNotIn("original_accuracy", str(v2.blind([self.project], [scored])))

    def test_counts_false_alarms_misses_and_missing_assessments(self):
        projects = [dict(self.project, target=t) for t in ("AA", "BB", "CC", "DD", "EE")]
        cases = {"AA": {"original": "accepted"}, "BB": {"original": "flagged"},
                 "CC": {"original": "accepted"}, "DD": {"original": "flagged"}, "EE": {}}
        result = {"suite_sha256": "one", "cases": cases}
        truth = dict(AA=True, BB=False, CC=False, DD=True, EE=False)
        key = {"suite_sha256": "one", "faithful": truth}
        self.assertEqual(v2.verdict_counts(projects, result, key), dict(
            correct_accept=1, correct_flag=1, false_alarm=1, missed_error=1, unassessed=1, total=5))
        for bad in (dict(key, suite_sha256="two"), dict(key, faithful={}),
                    dict(key, faithful=dict(truth, AA=1)), dict(key, faithful=dict(truth, FF=True))):
            with self.assertRaises(ValueError):
                v2.verdict_counts(projects, result, bad)
