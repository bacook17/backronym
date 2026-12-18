"""Compare one saved assistant response and one local batch, without inference."""

from copy import deepcopy
import json
import unittest

from backronym.shortlist import session_shortlist
from tools.blind_batches import forms, restore
from tools.first_batches import report
from tools.reference_batches import with_assistant


BRIEF = dict(id="x", target="MAP", description="Measure asteroid rotation.", max_internal=0)
NAME = "Measuring Asteroid Periods"
KEEP = dict(precision=4, clarity=4, flair=2)
DROP = dict(precision=0, clarity=3, flair=1)
PROPOSAL = dict(phrase=NAME, **KEEP)
EMPTY = dict(drafts=[], grades=[])
LOCAL = dict(BRIEF, systems={"offline": EMPTY})
SAVED = dict(BRIEF, proposals=[PROPOSAL])


class ReferenceBatches(unittest.TestCase):
    def test_match_repeated_acronyms_by_id_in_local_order(self):
        other = dict(id="y", description="Measure asteroid colors.")
        rows = [LOCAL, dict(LOCAL, **other), dict(LOCAL, id="z")]
        attempts = [dict(SAVED, id="z", proposals=[]), dict(BRIEF, failed=True, **other),
                    dict(SAVED, target="map", description="  Measure  asteroid\nrotation.")]
        original = deepcopy((rows, attempts))
        paired = with_assistant(rows, attempts)
        self.assertEqual(original, (rows, attempts))
        self.assertEqual([row["id"] for row in paired], ["x", "y", "z"])
        self.assertEqual([row["systems"]["assistant"] for row in paired],
                         [dict(drafts=[NAME], grades=[KEEP]), dict(failed=True), EMPTY])
        self.assertTrue(all(row["systems"]["offline"] == EMPTY for row in paired))

    def test_preserve_raw_misses_and_first_grade_even_if_rejected(self):
        first = "  Measuring   Asteroid\tPeriods "
        for duplicate in (NAME, NAME.lower()):
            proposals = [dict(PROPOSAL, phrase="Other"), dict(phrase=first, **DROP),
                         dict(PROPOSAL, phrase=duplicate)]
            row, = with_assistant([LOCAL], [dict(BRIEF, proposals=proposals)])
            self.assertEqual(row["systems"]["assistant"],
                             dict(drafts=["Other", first, duplicate], grades=[DROP]))

    def test_reader_forms_and_report_keep_failures_and_empty_replies(self):
        rows = [dict(LOCAL, id=i) for i in "abcd"]
        attempts = [dict(SAVED, id="a"), dict(BRIEF, id="b", failed=True, drafts=[NAME]),
                    dict(BRIEF, id="c", failed=True), dict(SAVED, id="d", proposals=[])]
        paired = with_assistant(rows, attempts)
        one, two = forms(paired, seed=b"test")

        def fill(raw):
            self.assertNotIn("assistant", raw)
            cards = json.loads(raw)
            for card in cards.values():
                card["verdicts"] = dict.fromkeys(card["verdicts"], "Y")
            return json.dumps(cards)

        assessed = restore(paired, fill(one), fill(two), seed=b"test")
        counts = report(assessed, writers={"offline": "offline", "assistant": "assistant"})
        self.assertEqual(counts["requests"], 4)
        system = counts["systems"]["assistant"]
        self.assertEqual([system[k] for k in ("failed", "empty", "review_failed", "unrated",
                                               "has_useful_valid", "covered")], [2, 1, 1, 1, 2, 1])
        self.assertEqual(counts["writers"]["assistant"]["failed"], 1)

    def test_three_raw_drafts_on_both_sides_even_for_repeats_or_misses(self):
        four = [dict(PROPOSAL, phrase="Other")] * 4
        normal = session_shortlist(dict(target="MAP", proposals=four))
        self.assertEqual(normal["counts"]["returned"], 4)
        for reply in (dict(proposals=four), dict(failed=True, drafts=[NAME] * 4)):
            with self.assertRaisesRegex(ValueError, "three"):
                with_assistant([LOCAL], [dict(BRIEF, **reply)])
        for batch in (dict(drafts=["Other"] * 4, grades=[]), dict(failed=True, drafts=[NAME] * 4)):
            with self.assertRaisesRegex(ValueError, "three"):
                with_assistant([dict(LOCAL, systems={"offline": EMPTY, "other": batch})], [SAVED])

    def test_mismatched_or_incomplete_requests(self):
        for change in (dict(description="Unrelated private science"), dict(target="MOP"),
                       dict(max_internal=None), dict(max_internal=False), dict(max_internal=1)):
            with self.assertRaises(ValueError) as error:
                with_assistant([LOCAL], [dict(SAVED, **change)])
            self.assertNotIn("private science", str(error.exception))
        for key in SAVED:
            with self.assertRaises(ValueError):
                with_assistant([LOCAL], [{k: v for k, v in SAVED.items() if k != key}])

    def test_require_exact_one_to_one_coverage_and_consistent_systems(self):
        other = dict(LOCAL, id="y")
        two = [SAVED, dict(SAVED, id="y")]
        for rows, attempts in (([], []), ([LOCAL], []), ([LOCAL], two), ([LOCAL], [None]),
                               ([LOCAL], [two[1]]), ([LOCAL, other], [SAVED, SAVED]),
                               ([LOCAL, LOCAL], two), ([dict(LOCAL, systems={"assistant": EMPTY})], [SAVED]),
                               ([LOCAL, dict(other, systems={"different": EMPTY})], two)):
            with self.assertRaises(ValueError):
                with_assistant(rows, attempts)

    def test_check_all_grades_and_fail_closed_on_unknown_fields(self):
        for bad in (dict(SAVED, extra=True), dict(SAVED, failed=True), dict(BRIEF, failed=False),
                    dict(BRIEF, failed=True, grades=[]), dict(BRIEF, proposals=[None]),
                    dict(BRIEF, proposals=[dict(PROPOSAL, phrase="Other", clarity=True)]),
                    dict(BRIEF, proposals=[PROPOSAL, dict(PROPOSAL, precision=5)])):
            with self.assertRaises(ValueError):
                with_assistant([LOCAL], [bad])
        with self.assertRaises(ValueError):
            with_assistant([dict(LOCAL, systems={"offline": dict(drafts=[NAME], grades=[])})], [SAVED])
