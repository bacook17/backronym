"""Synthetic first batches with no generation or model evaluation."""

import json
import subprocess
import sys
import unittest

from tools.first_batches import report


SHORT = "Measuring Asteroid Periods"
LONG = "Measuring Small Asteroid Rotation Periods"
BEST = dict(precision=4, clarity=4, flair=2)
YES = [True, True]
GOOD = dict(drafts=[SHORT], grades=[BEST])
EMPTY = dict(drafts=[], grades=[])
FAILED = dict(failed=True)


def request(key, systems, votes):
    return dict(id=key, target="MAP", max_internal=0, systems=systems, votes=votes)


class FirstBatches(unittest.TestCase):
    def test_repeated_target_and_paired_outcomes_include_every_attempt(self):
        mixed = dict(drafts=[LONG, SHORT, "measuring  asteroid periods", "Wrong"],
                     grades=[BEST, BEST])
        rows = [
            request("x", dict(a=mixed, b=GOOD), {SHORT.lower(): [True, False], LONG: YES}),
            request("y", dict(b=GOOD, a=GOOD), {SHORT: YES}),
            request("z", dict(a=EMPTY, b=GOOD), {SHORT: YES}),
            request("w", dict(a=FAILED, b=EMPTY), {}),
        ]
        result = report(rows)
        self.assertEqual(result["requests"], 4)
        self.assertEqual(result["systems"]["a"], dict(
            failed=1, empty=1, returned=5, passed=4, distinct=3, ranked=3, shown=3,
            useful_valid=2, useful_shown=2, has_valid=2, has_shown=2,
            has_useful_valid=2, covered=2, first_kept=1,
            covered_initials=1, covered_short=2, covered_short_initials=1,
        ))
        split = dict(left_only=1, both=1, right_only=1, neither=1)
        initials = dict(left_only=0, both=1, right_only=1, neither=2)
        self.assertEqual(result["pairs"], [dict(
            left="a", right="b", has_useful_valid=split, covered=split,
            first_kept=initials, covered_short=split, covered_initials=initials,
            covered_short_initials=initials,
        )])

    def test_rejected_and_below_cutoff_names_still_need_votes(self):
        names = [f"Measuring Asteroid Periods {i}" for i in range(7)]
        batch = dict(drafts=names, grades=[dict(BEST, precision=0)] + [BEST] * 6)
        votes = {name: [False, True] for name in names}
        votes[names[0]] = votes[names[-1]] = YES
        row = request("x", dict(a=batch, b=EMPTY, c=FAILED), votes)
        result = report([row])
        self.assertEqual(len(result["pairs"]), 3)
        self.assertEqual(result["systems"]["a"], dict(
            failed=0, empty=0, returned=7, passed=7, distinct=7, ranked=6, shown=5,
            useful_valid=2, useful_shown=0, has_valid=1, has_shown=1,
            has_useful_valid=1, covered=0, first_kept=0,
            covered_initials=0, covered_short=0, covered_short_initials=0,
        ))
        self.assertEqual(result["pairs"][0]["has_useful_valid"]["left_only"], 1)
        self.assertEqual(result["pairs"][0]["covered"]["neither"], 1)
        for name in (names[0], names[-1]):
            with self.assertRaises(ValueError):
                report([dict(row, votes={k: v for k, v in votes.items() if k != name})])

    def test_same_name_needs_both_readers_and_uses_one_vote_pair_across_systems(self):
        batch = dict(drafts=[SHORT.lower(), LONG], grades=[BEST, BEST])
        row = request("x", dict(a=GOOD, b=batch), {SHORT: [True, False], LONG: [False, True]})
        self.assertEqual(report([row])["pairs"][0]["covered"]["neither"], 1)
        row["votes"][SHORT] = YES
        self.assertEqual(report([row])["pairs"][0]["covered"]["both"], 1)

    def test_failed_review_preserves_generation_but_displays_nothing(self):
        failed = dict(failed=True, drafts=[SHORT, SHORT, "Wrong"])
        row = request("x", dict(a=failed, b=GOOD), {SHORT: YES})
        result = report([row])
        self.assertEqual(result["systems"]["a"], dict(
            failed=1, empty=0, returned=3, passed=2, distinct=1, ranked=0, shown=0,
            useful_valid=1, useful_shown=0, has_valid=1, has_shown=0,
            has_useful_valid=1, covered=0, first_kept=0,
            covered_initials=0, covered_short=0, covered_short_initials=0,
        ))
        self.assertEqual(result["pairs"][0]["has_useful_valid"]["both"], 1)
        self.assertEqual(result["pairs"][0]["covered"]["right_only"], 1)
        with self.assertRaises(ValueError):
            report([request("x", dict(a=failed), {})])

    def test_internal_budget_and_unicode_casefold(self):
        name = "Mapping Pulsars at Großberg"
        row = request("x", dict(a=dict(drafts=[name], grades=[BEST])), {name.upper(): YES})
        with self.assertRaises(ValueError):
            report([row])
        row["max_internal"] = None
        batch = report([row])["systems"]["a"]
        self.assertEqual(batch["first_kept"], 1)
        self.assertEqual(batch["covered_short"], 1)
        self.assertEqual(batch["covered_initials"], 0)

    def test_same_displayed_name_must_be_short_and_use_all_content_initials(self):
        exact = "Survey of the Temperatures and Ages of Red Stars"
        extra = "Space Telescope Archive of Radio Source Observations"
        row = request("x", dict(a=dict(drafts=[exact, extra], grades=[BEST, BEST])),
                      {exact: YES, extra: YES})
        row["target"] = "STARS"
        a = report([row])["systems"]["a"]
        self.assertEqual(a["covered_initials"], 1)
        self.assertEqual(a["covered_short"], 1)
        self.assertEqual(a["covered_short_initials"], 0)
        row["votes"][extra] = [True, False]
        self.assertEqual(report([row])["systems"]["a"]["covered_short"], 0)

    def test_eight_words_can_include_connectors_and_hyphenated_initials(self):
        name = "Deep Survey of the X-Ray Binary Population"
        row = request("x", dict(a=dict(drafts=[name], grades=[BEST])), {name: YES})
        row["target"] = "DSXRBP"
        row["max_internal"] = 2
        self.assertEqual(report([row])["systems"]["a"]["covered_short_initials"], 1)
        longer = "Deep Survey of the X-Ray Binary Star Population"
        row = request("y", dict(a=dict(drafts=[longer], grades=[BEST])), {longer: YES})
        row["target"] = "DSXRBSP"
        a = report([row])["systems"]["a"]
        self.assertEqual(a["covered_initials"], 1)
        self.assertEqual(a["covered_short"], 0)
        self.assertEqual(a["covered_short_initials"], 0)

    def test_bad_or_ambiguous_records_fail_without_disclosing_values(self):
        row = request("private-id", dict(a=GOOD), {SHORT: YES})
        for rows in ([], {}, [row, row], [row, request("b", dict(b=EMPTY), {})],
                     [dict(row, id="")], [dict(row, target="private-target")],
                     [dict(row, max_internal=True)], [dict(row, systems={})],
                     [dict(row, brief="private-brief")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError) as error:
                report(rows)
            self.assertNotIn("private", str(error.exception))
        for votes in ({}, {SHORT: YES, LONG: YES}, {SHORT: YES, SHORT.upper(): YES},
                      {SHORT: [True]}, {SHORT: [1, 1]}, {SHORT: [True, False, True]}):
            with self.subTest(votes=votes), self.assertRaises(ValueError) as error:
                report([dict(row, votes=votes)])
            self.assertNotIn(SHORT, str(error.exception))
        for batch in (None, dict(failed=1), dict(GOOD, failed=True),
                      dict(GOOD, grades=[]), dict(GOOD, grades=[dict(BEST, precision=5)])):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                report([dict(row, systems=dict(a=batch))])

    def test_cli_emits_only_aggregates_and_rejects_duplicate_json_keys(self):
        def run(raw):
            return subprocess.run([sys.executable, "-m", "tools.first_batches"],
                                  input=raw, capture_output=True)

        rows = [request("unpublished", dict(a=GOOD), {SHORT: YES})]
        raw = json.dumps(rows).encode()
        result = run(raw)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), report(rows))
        for value in (b"unpublished", b"MAP", SHORT.encode()):
            self.assertNotIn(value, result.stdout + result.stderr)
        key = json.dumps(SHORT).encode()
        duplicate = raw.replace(key + b":", key + b": [false, false], " + key + b":")
        for bad in (duplicate, raw + b"\xff", raw[:-1]):
            result = run(bad)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(key, result.stderr)
