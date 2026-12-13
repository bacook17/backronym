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

    def test_scientific_usefulness(self):
        # Expected decisions follow the ranked order, which can differ from draft order.
        expected = {
            "PLUME": {"A": ["keep", "edit"], "B": ["edit"]},
            "ECHO": {"A": ["keep"], "B": ["keep"]},
            "DART": {"A": ["keep"], "B": ["keep"]},
            "GLOW": {"A": ["edit", "keep"], "B": ["keep", "keep"]},
        }
        path = EXAMPLES.parent / "quality" / "reviews.json"
        cases = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([case["project"]["target"] for case in cases], list(expected))
        outcomes = []
        for case in cases:
            project = dict(case["project"])
            original = project.pop("original", None)
            req = validate(Request(**project))
            self.assertEqual(bool(original), req.target in {"DART", "GLOW"})
            self.assertEqual(bool(req.locks), bool(original))
            self.assertEqual(set(case["responses"]), {"A", "B"})
            judgments = case["judgments"]
            seen = set()
            for trial, response in case["responses"].items():
                with self.subTest(target=req.target, trial=trial):
                    result = hosted.replay(req, response, original=original)
                    decisions = expected[req.target][trial]
                    for field in ("returned", "passed", "ranked", "shown"):
                        self.assertEqual(result["counts"][field], len(decisions))
                    if original:
                        seen.add(original)
                        self.assertIs(response["original"]["faithful"], False)
                        self.assertIsNone(result["original"]["score"])
                        self.assertEqual([vote for vote, _ in judgments[original]], ["reject"] * 2)
                    # Both blind reviewers saw each exact title once per project.
                    kept = []
                    for row, decision in zip(result["suggestions"], decisions, strict=True):
                        title = row["phrase"]
                        seen.add(title)
                        votes = [vote for vote, _ in judgments[title]]
                        self.assertEqual(votes, [decision] * 2)
                        kept.append(votes == ["keep", "keep"])
                    outcomes.append(kept)
                    if req.target == "GLOW" and trial == "A":
                        self.assertEqual([row["score"] for row in result["suggestions"]], [55, 51])
            self.assertEqual(seen, set(judgments))
        self.assertEqual(sum(map(len, outcomes)), 11)
        self.assertEqual(sum(map(sum, outcomes)), 8)
        self.assertEqual(sum(run[0] for run in outcomes), 6)
        self.assertEqual(sum(map(any, outcomes)), 7)
