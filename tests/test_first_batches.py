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


def detailed(key, systems, verdicts):
    return dict(id=key, target="MAP", max_internal=0, systems=systems, verdicts=verdicts)


class FirstBatches(unittest.TestCase):
    def test_shared_drafts_count_one_generation_and_separate_each_review(self):
        names = [f"Measuring Asteroid Periods {i}" for i in range(7)]
        drafts = [*names, names[0].lower(), "Wrong"]
        grades = [dict(BEST, precision=0)] + [BEST] * 6
        first = dict(drafts=drafts, grades=grades)
        second = dict(drafts=drafts.copy(), failed=True)
        rows = [
            detailed("x", dict(a=first, b=second), dict.fromkeys(names, "YY")),
            detailed("y", dict(b=FAILED, a=FAILED), {}),
            detailed("z", dict(a=EMPTY, b=EMPTY), {}),
        ]
        writers = {"a": "local", "b": "local"}
        result = report(rows, writers=writers)
        self.assertEqual(result["writers"], {"local": dict(
            failed=1, empty=1, returned=9, validation_rejected=1, duplicates=1, distinct=7,
        )})
        a, b = result["systems"]["a"], result["systems"]["b"]
        self.assertEqual((a["review_failed"], a["unrated"], a["review_rejected"],
                          a["below_limit"], a["shown"]), (0, 0, 1, 1, 5))
        self.assertEqual((b["review_failed"], b["unrated"], b["review_rejected"],
                          b["below_limit"], b["shown"]), (1, 7, 0, 0, 0))
        self.assertEqual(result["pairs"][0]["covered"]["left_only"], 1)
        self.assertNotIn("writers", report(rows))
        self.assertNotIn("unrated", report(rows)["systems"]["b"])

    def test_group_by_attempt_even_when_writers_return_the_same_name(self):
        rows = [request(i, dict(a=GOOD, b=GOOD, c=GOOD), {SHORT: YES}) for i in ("x", "y")]
        result = report(rows, writers={"a": "one", "b": "one", "c": "other"})
        self.assertEqual(result["requests"], 2)
        self.assertEqual({w: d["returned"] for w, d in result["writers"].items()},
                         {"one": 2, "other": 2})
        self.assertTrue(all(d["shown"] == 2 for d in result["systems"].values()))
        self.assertNotIn(SHORT, json.dumps(result))

    def test_shared_writers_must_agree_on_raw_batch_and_order_even_for_failures(self):
        first = request("first", dict(a=GOOD, b=GOOD), {SHORT: YES})
        for left, right in ((FAILED, EMPTY), (FAILED, dict(failed=True, drafts=[SHORT])),
                            (GOOD, dict(drafts=[SHORT.lower()], grades=[BEST])),
                            (dict(drafts=[SHORT, "miss"], grades=[BEST]),
                             dict(drafts=["miss", SHORT], failed=True)),
                            (dict(drafts=[True], grades=[]), dict(drafts=[1], grades=[]))):
            votes = {SHORT: YES} if SHORT in left.get("drafts", []) + right.get("drafts", []) else {}
            row = request("private-id", dict(a=left, b=right), votes)
            with self.assertRaisesRegex(ValueError, r"drafts.*row 2") as error:
                report([first, row], writers={"a": "same", "b": "same"})
            self.assertNotIn("private", str(error.exception))
            self.assertNotIn(SHORT, str(error.exception))

    def test_raw_unicode_must_match_even_if_ascii_json_escapes_agree(self):
        # Validation rejects literal surrogates in a Python string.
        valid = SHORT + " \U0001f31f"
        invalid = SHORT + " \ud83c\udf1f"
        a = dict(drafts=[valid], grades=[BEST])
        b = dict(drafts=[invalid], grades=[])
        for systems in (dict(a=a, b=b), dict(b=b, a=a)):
            row = request("x", systems, {valid: YES})
            with self.assertRaisesRegex(ValueError, "identical drafts"):
                report([row], writers={"a": "one", "b": "one"})

    def test_writer_mapping_covers_every_system_and_has_names(self):
        row = request("x", dict(a=GOOD), {SHORT: YES})
        for writers in ([], {}, {"b": "one"}, {"a": "one", "b": "other"}, {"a": " "}, {"a": 1}):
            with self.assertRaisesRegex(ValueError, "writer"):
                report([row], writers=writers)

    def test_joint_scientific_flags_count_names_and_affected_projects_separately(self):
        names = [f"Measuring Asteroid Periods {i}" for i in range(8)]
        batch = dict(drafts=[*names, names[0].lower(), "Wrong"],
                     grades=[dict(BEST, precision=0)] + [BEST] * 7)
        # The first name is hidden by review and the last two fall below the cutoff.
        verdicts = dict(zip(names, ("MM", "MM", "MM", "MN", "VM", "YY", "MM", "YY")))
        row = detailed("x", dict(a=batch, b=dict(drafts=names, failed=True)), verdicts)
        result = report([detailed("empty", dict(a=EMPTY, b=FAILED), {}), row])
        a, b = result["systems"]["a"], result["systems"]["b"]
        self.assertEqual((a["returned"], a["passed"], a["distinct"], a["shown"]), (10, 9, 8, 5))
        self.assertEqual((a["science_flags_valid"], a["science_flags_shown"]), (4, 2))
        self.assertEqual((a["has_science_flag_valid"], a["has_science_flag_shown"]), (1, 1))
        self.assertEqual((a["useful_valid"], a["useful_shown"]), (2, 1))
        self.assertEqual((b["science_flags_valid"], b["science_flags_shown"]), (4, 0))
        self.assertEqual((a["first_science_flag"], b["first_science_flag"]), (1, 0))
        self.assertEqual((b["failed"], b["has_science_flag_shown"]), (2, 0))
        pair = result["pairs"][0]
        self.assertEqual(pair["has_science_flag_valid"]["both"], 1)
        self.assertEqual(pair["has_science_flag_shown"],
                         dict(both=0, left_only=1, right_only=0, neither=1))

    def test_only_agreement_on_the_same_title_counts(self):
        a = dict(drafts=[SHORT, LONG], grades=[BEST, BEST])
        for codes in (("MY", "YM"), ("MV", "NM"), ("NY", "YV")):
            row = detailed("x", dict(a=a), {SHORT.lower(): codes[0], LONG: codes[1]})
            counts = report([row])["systems"]["a"]
            self.assertEqual((counts["shown"], counts["science_flags_valid"],
                              counts["science_flags_shown"], counts["covered"]), (2, 0, 0, 0))

    def test_target_checks_use_original_text_and_never_replace_displayed_names(self):
        copies = ["M-A-P project", "Measuring Asteroid Periods (map)", SHORT + " MAPß"]
        clean = "Mapping Asteroid Periods"
        votes = {name: "YY" for name in [*copies, clean]}
        batch = dict(drafts=copies, grades=[BEST] * len(copies))
        rows = [detailed("x", dict(a=batch, b=dict(drafts=[clean], grades=[BEST])), votes)]
        result = report(rows)
        a, b = result["systems"]["a"], result["systems"]["b"]
        self.assertEqual((a["shown"], a["echoes_shown"], a["useful_shown"]), (3, 3, 3))
        self.assertEqual((a["covered"], a["covered_without_echo"], b["covered_without_echo"]), (1, 0, 1))
        self.assertEqual(result["pairs"][0]["covered_without_echo"]["right_only"], 1)
        titles = [f"M A P {i}" for i in range(5)] + [clean]
        # The only non-copy ranks sixth. Do not promote it when describing the original five.
        low = dict(precision=1, clarity=0, flair=0)
        mixed = dict(drafts=titles, grades=[BEST] * 5 + [low])
        row = detailed("y", dict(a=mixed), {name: "YY" for name in titles})
        a = report([row])["systems"]["a"]
        self.assertEqual((a["ranked"], a["shown"], a["first_kept"], a["covered_without_echo"]),
                         (6, 5, 1, 0))
        mixed["grades"][-1] = BEST
        a = report([row])["systems"]["a"]
        self.assertEqual((a["echoes_shown"], a["covered_without_echo"]), (4, 1))

    def test_verdicts_require_complete_uniform_input_and_do_not_leak_values(self):
        row = detailed("private-id", dict(a=GOOD), {SHORT: "MM"})
        plain = request("other", dict(a=EMPTY), {})
        for rows in ([row, plain], [plain, row], [dict(row, votes={SHORT: YES})],
                     [dict(row, verdicts={})], [dict(row, verdicts={SHORT: "MM", LONG: "YY"})],
                     [dict(row, verdicts={SHORT: "MM", SHORT.upper(): "YY"})]):
            with self.assertRaises(ValueError):
                report(rows)
        for pair in ("private-information", "ym", "Y", "YYY", "XY", "YY\n", 1, YES, None):
            with self.assertRaises(ValueError) as error:
                report([dict(row, verdicts={SHORT: pair})])
            self.assertNotIn("private", str(error.exception))
            self.assertNotIn(SHORT, str(error.exception))
        self.assertNotIn("science_flags_shown", report([plain])["systems"]["a"])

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
