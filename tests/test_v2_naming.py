"""Offline contract checks for the V2 naming smoke set."""

import json
from pathlib import Path
import tempfile
import unittest

from backronym import Request, hosted
from backronym._payload import MODELS
from tools.v2_naming import training_rows


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
NAMING = EXAMPLES / "v2" / "naming.json"


class NamingTrainingTest(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads(NAMING.read_text(encoding="utf-8"))

    def check_invalid(self, cases):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "examples.json"
            path.write_text(json.dumps(cases), encoding="utf-8")
            with self.assertRaises(ValueError):
                training_rows(path, [])

    def test_v1_generation_and_revision_round_trip(self):
        quality = json.loads((EXAMPLES / "quality/reviews.json").read_text(encoding="utf-8"))
        held_out = [case["project"] for case in quality]
        held_out.extend(json.loads(p.read_text(encoding="utf-8"))["project"]
                        for p in (EXAMPLES / "hosted").glob("*.json"))
        rows = training_rows(NAMING, held_out)
        self.assertEqual(len(rows), 6)
        self.assertEqual(sum("original" in c["project"] for c in self.cases), 3)
        for case, row in zip(self.cases, rows, strict=True):
            project = dict(case["project"])
            original = project.pop("original", None)
            preview = hosted.preview(Request(**project), model=MODELS[-1], original=original)
            self.assertEqual(row["messages"][:-1], json.loads(preview)["messages"])
            answer = row["messages"][-1]
            self.assertEqual(answer["role"], "assistant")
            reply = json.loads(answer["content"])
            self.assertEqual(reply, case["reply"])
            schema = json.loads(preview)["response_format"]["json_schema"]["schema"]["properties"]
            self.assertEqual(list(reply), list(schema))
            self.assertEqual(list(reply["reviews"][0]), list(schema["reviews"]["items"]["properties"]))

    def test_reject_leakage_and_duplicate_projects(self):
        for held in [
            {"target": "rift", "description": "Different."},
            {"target": "VOID", "description": "OUR Python package  analyses the motions of stars!"},
        ]:
            with self.assertRaisesRegex(ValueError, "held-out"):
                training_rows(NAMING, [held])
        self.check_invalid([self.cases[0], self.cases[0]])

    def test_reject_constraint_failures_repeats_and_unsupported_answers(self):
        self.cases[1]["project"]["max_internal"] = 0
        self.cases[2]["project"]["banned"] = ["Asteroid"]
        self.cases[3]["project"]["locks"] = ["Orbits"]
        self.cases[4]["reply"]["reviews"] *= 2
        self.cases[5]["reply"]["reviews"][0]["phrase"] = self.cases[5]["project"]["original"]
        self.cases[0]["reply"]["reviews"][0].update(faithful=False, precision=0, clarity=0, flair=0)
        for case in self.cases:
            with self.subTest(target=case["project"]["target"]):
                self.check_invalid([case])

    def test_require_complete_ratings_even_when_replay_would_show_a_suggestion(self):
        self.cases[0]["reply"]["reviews"][0]["unexpected"] = True
        self.cases[1]["reply"]["reviews"][0]["flair"] = True
        self.cases[2]["reply"]["question"] = "What is your target?"
        self.cases[3]["reply"]["original"]["precision"] = 1
        del self.cases[4]["reply"]["original"]
        self.cases[5]["reply"]["original"]["reason"] = " "
        for case in self.cases:
            with self.subTest(target=case["project"]["target"]):
                self.check_invalid([case])
