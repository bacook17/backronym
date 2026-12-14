"""Synthetic coverage checks, no model or source data."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_inverse as inverse


SOURCE = {"family": "one", "description": "We measure stellar orbits."}
MSO = {"name": "Mapping Stellar Orbits", "target": "MSO", "positions": [0, 8, 16]}
MASO = dict(MSO, target="MASO", positions=[0, 1, 8, 16])
MGC = {"name": "Mapping Galaxies in Clusters", "target": "MGC", "positions": [0, 8, 20]}
EMPTY = dict(status="abstained", drafts=0, approved_names=0, matches=0, reviewed=0, pairs=[])


def reviewed(*pairs, **changes):
    row = dict(status="reviewed", drafts=5, approved_names=3, matches=6, reviewed=4, pairs=list(pairs))
    return {**row, **changes}


def measure(outcome, source=SOURCE, **kwargs):
    return inverse.summarize({"source": source}, {"source": outcome}, **kwargs)


class InverseTest(unittest.TestCase):
    def test_counts_include_zero_yield_sources(self):
        roster = {i: dict(SOURCE, family=i) for i in "abcd"}
        rows = dict(a=reviewed(MSO, MASO), b=EMPTY, c=dict(EMPTY, status="failed"),
                    d=reviewed(drafts=1, approved_names=0, matches=0, reviewed=0))
        counts = inverse.summarize(roster, rows)
        self.assertEqual(counts, {
            "sources": 4, "failures": 1, "abstentions": 1,
            "drafts": 6, "discarded_drafts": 3, "approved_names": 3,
            "approved_names_without_kept_pair": 2,
            "matches": 6, "unreviewed_matches": 2, "rejected_matches": 2,
            "kept_pairs": 2, "distinct_names": 1, "distinct_targets": 2,
            "projects_with_pairs": 1, "projects_with_multiple_targets": 1,
            "projects_with_failed_swaps": 0, "projects_requiring_multiple_names": 0,
            "targets_covered_by_one_name_per_project": 2, "pairs_per_source": 0.5,
            "targets_covered_by_one_name_per_initial": 2, "projects_requiring_choice_after_initial": 0,
        })

    def test_failed_swaps_and_a_third_name(self):
        counts = measure(reviewed(MSO, MGC))
        self.assertEqual(counts["projects_with_failed_swaps"], 1)
        self.assertEqual(counts["projects_requiring_multiple_names"], 1)
        self.assertEqual(counts["targets_covered_by_one_name_per_project"], 1)
        third = dict(MSO, name="Mapping Stellar Orbits and Galaxy Clusters")
        counts = measure(reviewed(MSO, MGC, third))
        self.assertEqual(counts["projects_with_failed_swaps"], 1)
        self.assertEqual(counts["projects_requiring_multiple_names"], 0)
        self.assertEqual(counts["targets_covered_by_one_name_per_project"], 2)
        self.assertEqual(counts["distinct_targets"], 2)

    def test_initial_only_shortcut(self):
        tgc = dict(name="Tracking Galaxy Clusters", target="TGC", positions=[0, 9, 16])
        counts = measure(reviewed(MSO, tgc))
        self.assertEqual(counts["projects_with_failed_swaps"], 1)
        self.assertEqual(counts["projects_requiring_choice_after_initial"], 0)
        self.assertEqual(counts["targets_covered_by_one_name_per_initial"], 2)
        counts = measure(reviewed(MSO, MASO, MGC, tgc))
        self.assertEqual(counts["distinct_targets"], 4)
        self.assertEqual(counts["projects_requiring_choice_after_initial"], 1)
        self.assertEqual(counts["targets_covered_by_one_name_per_project"], 2)
        self.assertEqual(counts["targets_covered_by_one_name_per_initial"], 3)

    def test_spelling_and_phrase_controls(self):
        self.assertEqual(measure(reviewed(MSO), dict(SOURCE, locks=["stellar orbits"]),
                                 max_internal=0)["kept_pairs"], 1)
        with self.assertRaises(ValueError):
            measure(reviewed(MASO), max_internal=0)
        for source in (dict(SOURCE, banned=["stellar"]), dict(SOURCE, locks=["stellar clusters"])):
            with self.subTest(source=source), self.assertRaises(ValueError):
                measure(reviewed(MSO), source)
        for pair in (dict(MSO, positions=[False, 8, 16]), dict(MSO, positions=[0, 8, 17]),
                     dict(MSO, target="MOO"), dict(MSO, name="Mapping  Stellar Orbits"),
                     dict(MSO, extra=1), dict(MSO, target=None)):
            with self.subTest(pair=pair), self.assertRaises(ValueError):
                measure(reviewed(pair))

    def test_one_reviewed_spelling_across_targets(self):
        first = dict(name="Mapping Star-Forming Regions", target="MSFR", positions=[0, 8, 13, 21])
        second = dict(name="Mapping Starforming Regions", target="MSR", positions=[0, 8, 20])
        for pair in (first, second):
            self.assertEqual(measure(reviewed(pair), max_internal=0)["kept_pairs"], 1)
        with self.assertRaises(ValueError):
            measure(reviewed(first, second), max_internal=0)
        with self.assertRaises(ValueError):
            measure(reviewed(MSO, dict(MSO, target="mso")))

    def test_counts_and_duplicates(self):
        for row in (reviewed(MSO, dict(MSO, target="mso", name="Mapping-Stellar Orbits")),
                    reviewed(MSO, approved_names=0), reviewed(MSO, reviewed=0),
                    reviewed(MSO, MGC, approved_names=1), reviewed(reviewed=7),
                    reviewed(status="failed"), reviewed(matches=True), dict(EMPTY, matches=-1),
                    dict(EMPTY, status="reviewed"), dict(EMPTY, status=None), {}):
            with self.subTest(row=row), self.assertRaises(ValueError):
                measure(row)

    def test_exact_roster(self):
        for roster, rows in (({}, {}), ({"a": SOURCE}, {}), ({"a": SOURCE}, {"b": EMPTY}),
                             ({"a": SOURCE, "b": SOURCE}, {"a": EMPTY, "b": EMPTY})):
            with self.subTest(roster=roster), self.assertRaises(ValueError):
                inverse.summarize(roster, rows)
        for change in (dict(description=""), dict(family=" "), dict(locks=["a"], banned=["A"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                measure(EMPTY, dict(SOURCE, **change))

    def test_cli_aggregates_only(self):
        with TemporaryDirectory() as folder:
            a, b = Path(folder) / "private-a", Path(folder) / "private-b"
            a.write_text(json.dumps({"sensitive": SOURCE}), encoding="utf-8")
            b.write_text(json.dumps({"sensitive": reviewed(MSO)}), encoding="utf-8")
            out, err = StringIO(), StringIO()
            with patch.object(sys, "argv", ["test", str(a), str(b)]), redirect_stdout(out), redirect_stderr(err):
                inverse.main()
                self.assertEqual(json.loads(out.getvalue()), measure(reviewed(MSO)))
                b.write_text('{"sensitive":1,"sensitive":2}', encoding="utf-8")
                with self.assertRaises(SystemExit):
                    inverse.main()
            for secret in ("private-a", "private-b", "sensitive", "Stellar", "MSO"):
                self.assertNotIn(secret, out.getvalue() + err.getvalue())


if __name__ == "__main__":
    unittest.main()
