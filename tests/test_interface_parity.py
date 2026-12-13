"""Replay fixed ratings through Python, the bundled Skill and the web UI.

Install the test dependencies under web/tests as described in web/README.md.
The Python and Skill comparison also runs on machines without Node.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from backronym import Request, hosted
from backronym.review import review_batch


ROOT = Path(__file__).resolve().parents[1]
BROWSER = ROOT / "web/tests/parity.cjs"


def cases():
    # The first LENS row is a misleading original. The remaining rows are revisions.
    review = json.loads((ROOT / "examples/review.json").read_text(encoding="utf-8"))
    yield review, [1, 2], True

    # Hold the judgment constant to isolate phrase, spelling, and tie behavior.
    fixture = ROOT / "tests/fixtures/skill_checks.json"
    for case in json.loads(fixture.read_text(encoding="utf-8")):
        accepted = case.pop("accepted")
        case["reviews"] = [
            dict(phrase=phrase, faithful=True, precision=3, clarity=4, flair=1)
            for phrase in case.pop("candidates")
        ]
        yield case, accepted, False


def rejection(issue):
    # The interfaces use different wording for the same constraint.
    if issue.startswith("Missing required phrase: "):
        return "missing:" + issue.split(": ", 1)[1]
    if issue.startswith("Contains excluded phrase: "):
        return "excluded:" + issue.split(": ", 1)[1]
    if issue.startswith("Reviewer flagged"):
        return "fit"
    if issue.startswith(("Cannot spell", "Initials-only", "Minimum internal")):
        return "spelling"
    raise AssertionError(f"Unknown rejection reason: {issue}")


def replay_hosted(payload, review):
    fields = dict(payload)
    ratings = [dict(row, reason="Recorded judgment.") for row in fields.pop("reviews")]
    req = Request(description="Fictional test.", **fields)
    original = ratings.pop(0) if review else None
    return hosted.replay(
        req, {"reviews": ratings, "original": original},
        original=original["phrase"] if original else None,
    )


class InterfaceParityTests(unittest.TestCase):
    def test_packaged_checker_matches_library(self):
        with tempfile.TemporaryDirectory() as directory:
            market = Path(directory) / "market"
            subprocess.run(
                [sys.executable, "-ISB", str(ROOT / "tools/build_skill.py"), str(market)],
                cwd=directory, check=True, capture_output=True, timeout=20,
            )
            checker = market / "plugins/backronym/skills/backronym/scripts/check"
            for payload, accepted, _ in cases():
                with self.subTest(target=payload["target"]):
                    result = review_batch(payload)
                    self.assertEqual(
                        [i for i, row in enumerate(result["reviews"]) if row["overall"] is not None],
                        accepted,
                    )
                    output = subprocess.check_output(
                        [sys.executable, "-ISB", str(checker)], cwd=directory,
                        input=json.dumps(payload).encode(), timeout=20,
                    )
                    self.assertEqual(json.loads(output), result)

    def test_hosted_replay_matches_library(self):
        for payload, accepted, review in cases():
            with self.subTest(target=payload["target"]):
                result = replay_hosted(payload, review)
                rows = review_batch(payload)["reviews"]
                indices = sorted(accepted, key=lambda i: -rows[i]["overall"])[:5]
                self.assertEqual(
                    [(item["marked"], item["score"]) for item in result["suggestions"]],
                    [(rows[i]["marked"], rows[i]["overall"]) for i in indices],
                )
                if review:
                    self.assertEqual(result["original"]["marked"], rows[0]["marked"])
                    self.assertEqual(result["original"]["score"], rows[0]["overall"])

    def test_browser_scoring_and_shortlist(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Browser parity requires Node 22+ and jsdom (web/README.md).")
        probe = subprocess.run(
            [node, "-e", "if(parseInt(process.versions.node)<22)process.exit(1);"
             "require.resolve('jsdom')"],
            cwd=BROWSER.parent, capture_output=True, timeout=10,
        )
        if probe.returncode:
            self.skipTest("Browser parity requires Node 22+ and jsdom (web/README.md).")

        fixtures = list(cases())
        inputs = [dict(payload=payload, review=review) for payload, _, review in fixtures]
        actual = json.loads(subprocess.check_output(
            [node, str(BROWSER)], input=json.dumps(inputs).encode(), timeout=45,
        ))
        for (payload, accepted, review), page in zip(fixtures, actual, strict=True):
            with self.subTest(target=payload["target"]):
                rows = review_batch(payload)["reviews"]
                for row in rows:
                    row["issues"] = sorted(map(rejection, row["issues"]))
                self.assertEqual(page["rows"], rows)
                self.assertEqual(page["counts"], replay_hosted(payload, review)["counts"])
                indices = sorted(accepted, key=lambda i: -rows[i]["overall"])[:5]
                if review:
                    indices.insert(0, 0)  # Keep the original first even when rejected.
                self.assertEqual(page["display"], [
                    [rows[i]["marked"], rows[i]["overall"]] for i in indices
                ])
