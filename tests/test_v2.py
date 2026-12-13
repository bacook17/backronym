"""Check first-attempt accounting with no inference, accounts or model downloads."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_local


class V2Test(unittest.TestCase):
    def setUp(self):
        self.projects = v2.load(v2.PROJECTS)
        self.suite = v2.prompts(self.projects)
        self.replies = dict.fromkeys(self.suite["cases"])
        self.run = {"stage": "base", "checkpoint": "fixture",
                    "suite_sha256": self.suite["suite_sha256"], "replies": self.replies}

    def test_separate_inputs(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "new"
            summary = v2.prepare(out, v2.NAMING)
            rows = (out / "naming.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(rows), summary["training_examples"])
            self.assertEqual(v2.load(out / "prompts.json"), self.suite)
            self.assertEqual(v2.load(out / "run.json")["replies"], self.replies)
            for prompt in self.suite["cases"].values():
                self.assertEqual([msg["role"] for msg in prompt], ["system", "user"])
            for row in rows:
                chat = json.loads(row)["messages"]
                self.assertEqual(chat[-1]["role"], "assistant")
                self.assertNotIn(json.loads(chat[1]["content"])["target"], self.replies)
            with self.assertRaises(FileExistsError):
                v2.prepare(out, v2.NAMING)

    def test_account_for_failed_empty_repeated_and_rejected(self):
        draft = dict(phrase="Tracking Infrared Disk Emission", faithful=True,
                     precision=4, clarity=4, flair=1, reason="Names the measurement.")
        self.replies["TIDE"] = {"reviews": [draft, draft, {"phrase": "Bad"}]}
        self.replies["VEIL"] = {"reviews": []}
        self.replies["SPIN"] = {"reviews": [dict(draft, phrase="Survey of Pulsars in Nebulae",
                                                  faithful=False)]}
        result = v2.evaluate(self.projects, self.run)
        self.assertEqual(result["totals"], dict(projects=6, errors=3, empty=1, returned=4,
                         passed=3, distinct=2, ranked=1, shown=1, with_results=1,
                         discarded=1, repeats=1))
        self.assertIsNone(result["review"])
        packet = v2.blind(self.projects, [result, result])
        self.assertEqual(packet["TIDE"]["votes"], {draft["phrase"]: []})
        with self.assertRaises(ValueError):
            v2.evaluate(self.projects, self.run, packet)
        packet["TIDE"]["votes"][draft["phrase"]] = ["keep", "reject"]
        self.assertEqual(v2.evaluate(self.projects, self.run, packet)["review"]["any_kept"], 0)

    def test_fail_closed_on_changed_inputs(self):
        self.projects[0]["limit"] = 1
        with self.assertRaisesRegex(ValueError, "changed"):
            v2.evaluate(self.projects, self.run)
        del self.projects[0]["limit"]
        self.projects[0]["max_internal"] = 1
        with self.assertRaisesRegex(ValueError, "changed"):
            v2.evaluate(self.projects, self.run)
        self.replies.pop("TIDE")
        with self.assertRaisesRegex(ValueError, "every target"):
            v2.evaluate(v2.load(v2.PROJECTS), self.run)

    def test_science_verdict_is_independent_of_spelling(self):
        self.replies["DUST"] = {"original": {"faithful": True}, "reviews": []}
        self.replies["VEIL"] = {"original": {"faithful": False}, "reviews": []}
        result = v2.evaluate(self.projects, self.run)
        self.assertEqual(result["originals"], {"flagged": 1, "accepted": 1, "unassessed": 1})

    def test_historical_results(self):
        trials = v2.demo()
        self.assertEqual(sum(r["totals"]["passed"] for r in trials), 11)
        self.assertEqual(sum(r["review"]["top_kept"] for r in trials), 6)
        self.assertEqual(sum(r["review"]["any_kept"] for r in trials), 7)

    def test_local_first_attempts(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            ValueError("private content"),
            {"choices": [{"finish_reason": "length"}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"reviews":[]}'}}]},
        ]
        updates = []
        run = v2_local.record(model, self.projects[:3], "base", "fixture", progress=updates.append)
        self.assertEqual(len(updates), 6)
        self.assertEqual(updates[0], "Starting project 1/3")
        self.assertIn("1/3 failed", updates[1])
        self.assertIn("3/3 received", updates[-1])
        self.assertNotIn("private content", str(updates))
        self.assertNotIn("TIDE", str(updates))
        self.assertEqual(model.create_chat_completion.call_count, 3)
        self.assertEqual(run["replies"], {"TIDE": None, "SPIN": None, "SNOW": {"reviews": []}})
        self.assertEqual(run["failures"]["TIDE"], "ValueError")
        self.assertIn("SPIN", run["failures"])
