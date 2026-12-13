"""Credit screening uses fictional names and never prints them."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


TOOL = Path(__file__).resolve().parents[1] / "tools" / "check_credit_boundaries.py"


class CreditBoundaryTests(unittest.TestCase):
    def screen(self, train, validation):
        with tempfile.TemporaryDirectory() as tmp:
            for split, rows in (("train", train), ("validation", validation)):
                path = Path(tmp) / f"{split}.provenance.jsonl"
                path.write_text("".join(json.dumps({
                    "source": "https://arxiv.org/abs/" + paper, "authors": names,
                }) + "\n" for paper, names in rows), encoding="utf-8")
            return subprocess.run([sys.executable, str(TOOL), tmp], capture_output=True, text=True)

    def test_boundary_corroborated_in_distinct_papers(self):
        result = self.screen([
            ("2501.11111v1", "A. Example, B. Sample"),
            ("astro-ph/0101012v2", "A. Example and B. Sample"),
            ("2501.11113v1", "C. Author, C. Author, D. Poet, C. Author, D. Poet"),
        ], [
            ("2501.11114v1", "J. Observer, A. Example B. Sample"),
            ("2501.11115v1", "Group (A. Example B. Sample)"),
            ("2501.11116v1", "C. Author D. Poet"),
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [
            ["2501.11113v1", "train", 2, "repeated_pair"],
            ["2501.11114v1", "validation", 2, "possible_join"],
        ])

    def test_a_revision_is_not_an_independent_source(self):
        result = self.screen([("2501.11111v1", "A. Example")], [("2501.11111v2", "A. Example")])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("one version per paper", result.stderr)
