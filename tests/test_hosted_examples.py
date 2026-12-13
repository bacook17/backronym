"""Replay synthetic model replies without network access or paid inference."""

import json
from pathlib import Path
import unittest

from backronym import Request, hosted
from backronym.verification import rank_drafts, validate


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "hosted"


class HostedExamples(unittest.TestCase):
    def test_generation_and_validation(self):
        # Freeze the raw denominator so missing drafts or examples cannot improve the rate.
        for target, revised in (("METEOR", 2), ("TRACE", 2), ("HALO", 1), ("MARS", 2)):
            case = json.loads((EXAMPLES / f"{target}.json").read_text(encoding="utf-8"))
            project = dict(case["project"])
            original = project.pop("original", None)
            req = validate(Request(**project))
            self.assertEqual(req.target, target)
            for variant, expected in (("initial", 3), ("revised", revised)):
                with self.subTest(target=target, variant=variant):
                    raw = case[variant]
                    drafts = [review["phrase"] for review in raw["reviews"]]
                    self.assertEqual(len(drafts), expected)
                    for phrase in drafts:
                        self.assertTrue(rank_drafts(req, [phrase]).candidates, phrase)
                    result = hosted.replay(req, raw, original=original)
                    self.assertEqual(len(result["suggestions"]), expected)
                    self.assertEqual(result["question"], "")
                    if target == "MARS":
                        self.assertIs(raw["original"]["faithful"], False)
                        self.assertTrue(rank_drafts(req, [original]).candidates)
                        self.assertEqual(result["original"]["phrase"], original)
                        self.assertIsNone(result["original"]["score"])
                        for row in result["suggestions"]:
                            self.assertIn("radii", row["phrase"].casefold())
