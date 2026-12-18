"""Two independent forms for saved creation batches, without any model calls."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from tools.blind_batches import forms, restore
from tools.first_batches import report


SEED = b"repeatable synthetic comparison"
NAME = "Measuring Asteroid Periods"
OTHER = "Mapping Asteroid Photometry"
KEEP = dict(precision=4, clarity=4, flair=2)
DROP = dict(precision=0, clarity=1, flair=1)
GOOD = dict(drafts=[NAME], grades=[KEEP])
EMPTY = dict(drafts=[], grades=[])
FAILED = dict(failed=True)


def row(key, brief, **systems):
    return dict(id=key, target="MAP", description=brief, max_internal=0, systems=systems)


def vote(text, decisions):
    # The reader may return projects and phrases in a different order.
    packet = json.loads(text)
    for card in packet.values():
        card["verdicts"] = {name: decisions[card["description"]][name]
                            for name in reversed(card["verdicts"])}
    return json.dumps(dict(reversed(packet.items())))


class BlindBatches(unittest.TestCase):
    def test_repeated_target_separate_briefs_and_opposite_decisions(self):
        batch = dict(drafts=[NAME, OTHER], grades=[KEEP, KEEP])
        rows = [row("private-a", "Rotation", one=batch), row("private-b", "Light", one=batch)]
        left, right = forms(rows, seed=SEED)
        self.assertTrue(json.loads(left).keys().isdisjoint(json.loads(right)))
        first = vote(left, {"Light": {NAME: "M", OTHER: "Y"}, "Rotation": {NAME: "Y", OTHER: "N"}})
        second = vote(right, {"Light": {NAME: "M", OTHER: "Y"}, "Rotation": {NAME: "V", OTHER: "M"}})
        restored = restore(rows[::-1], first, second, seed=SEED)
        self.assertEqual([r["id"] for r in restored], ["private-b", "private-a"])
        self.assertEqual(restored[0]["verdicts"], {NAME: "MM", OTHER: "YY"})
        self.assertEqual(restored[1]["verdicts"], {NAME: "YV", OTHER: "NM"})
        self.assertTrue(all("description" not in r for r in restored))
        counts = report(restored)["systems"]["one"]
        self.assertEqual((counts["covered"], counts["science_flags_shown"], counts["first_kept"]), (1, 1, 0))

    def test_blinded_union_includes_cutoff_rejected_and_unrated(self):
        titles = [f"Measuring Asteroid Periods {i}" for i in range(7)]
        batch = dict(drafts=[*titles, titles[0].upper(), "Wrong"], grades=[DROP] + [KEEP] * 6)
        failed = dict(drafts=[OTHER, titles[2].lower()], failed=True)
        rows = [row("private-id", "  Measure   periods. ", writer=batch, other=failed)]
        saved = deepcopy(rows)
        packets = forms(rows, seed=SEED)
        orders = []
        for text in packets:
            card, = json.loads(text).values()
            self.assertEqual(card, dict(target="MAP", description="Measure periods.",
                                        verdicts=dict.fromkeys([*titles, OTHER], "")))
            orders.append(list(card["verdicts"]))
            self.assertNotIn("private", text)
            self.assertNotIn("writer", text)
            self.assertNotIn("Wrong", text)
        self.assertNotEqual(*orders)
        self.assertEqual(rows, saved)
        self.assertEqual(packets, forms(rows, seed=SEED))
        self.assertEqual(packets, forms([row("private-id", "Measure periods.", other=failed,
                                             writer=dict(batch, grades=[KEEP] * 7))], seed=SEED))
        choices = {"Measure periods.": {**dict.fromkeys(titles, "V"), OTHER: "N"}}
        a, b = (vote(text, choices) for text in packets)
        result = report(restore(rows, a, b, seed=SEED), writers={"writer": "one", "other": "two"})
        self.assertEqual(result["systems"]["other"]["unrated"], 2)
        self.assertEqual(result["systems"]["writer"]["below_limit"], 1)
        self.assertEqual(result["systems"]["writer"]["review_rejected"], 1)

    def test_empty_failed_and_identical_projects_stay_separate(self):
        rows = [row(key, "Same", a=FAILED, b=EMPTY) for key in ("first", "second")]
        a, b = forms(rows, seed=SEED)
        self.assertEqual(len(json.loads(a)), 2)
        self.assertEqual(report(restore(rows, a, b, seed=SEED))["requests"], 2)
        for left, right in ((a, a), (b, a), ("{}", b), (a, "{}")):
            with self.assertRaises(ValueError):
                restore(rows, left, right, seed=SEED)

    def test_one_pair_across_writers_and_reviewers(self):
        batch = dict(drafts=[NAME.lower()], grades=[DROP])
        systems = dict(unchanged=GOOD, astronomy_only=GOOD, naming_only=batch, combined=batch, assistant=GOOD)
        writers = dict(unchanged="base", astronomy_only="base", naming_only="trained", combined="trained",
                       assistant="assistant")
        rows = [row("x", "Rotation", **systems)]
        left, right = forms(rows, seed=SEED)
        reversed_systems = dict(reversed(systems.items()))
        self.assertEqual((left, right), forms([row("x", "Rotation", **reversed_systems)], seed=SEED))
        a, b = (vote(s, {"Rotation": {NAME: "Y"}}) for s in (left, right))
        result = report(restore(rows, a, b, seed=SEED), writers=writers)
        self.assertEqual(sum(w["returned"] for w in result["writers"].values()), 3)
        self.assertEqual(sum(s["distinct"] for s in result["systems"].values()), 5)
        self.assertEqual(sum(s["covered"] for s in result["systems"].values()), 3)

    def test_reject_changed_inputs_mixed_readers_and_missing_verdicts(self):
        item = row("x", "Rotation", one=GOOD)
        left, right = forms([item], seed=SEED)
        a, b = (vote(s, {"Rotation": {NAME: "Y"}}) for s in (left, right))
        for change in (dict(id="y"), dict(description="Light"), dict(target="MA"),
                       dict(max_internal=1), dict(systems={"one": EMPTY})):
            with self.assertRaises(ValueError):
                restore([dict(item, **change)], a, b, seed=SEED)
        with self.assertRaises(ValueError):
            restore([item], a, b, seed=SEED + b"\x00")
        for bad in (left, b, a.replace("Rotation", "private"), a.replace("MAP", "MA"),
                    a.replace(NAME, NAME.lower()), a.replace('"Y"', '"YY"'), a.replace('"Y"', 'true'),
                    a.replace('"Y"', '"y"'), a.replace('"Y"', 'null'), a.replace('"Y"', '"V", "extra": "M"'),
                    a.replace('"Y"', '"Y", "' + NAME + '": "M"'), "[]", None, "private"):
            with self.subTest(bad=bad), self.assertRaises(ValueError) as error:
                restore([item], bad, b, seed=SEED)
            self.assertNotIn("private", str(error.exception))
            self.assertNotIn(NAME, str(error.exception))

    def test_validate_saved_rows_before_the_readers_start(self):
        item = row("x", "Rotation", one=GOOD)
        for rows in ([], [item, item], [dict(item, votes={})], [dict(item, systems={})],
                     [dict(item, description="<think>")], [item, row("y", "Other", two=GOOD)],
                     [row("x", "Rotation", one=dict(GOOD, grades=[]))], [dict(item, id="\ud800")]):
            with self.assertRaises(ValueError):
                forms(rows, seed=SEED)
        for invalid in ("text", b"", None):
            with self.assertRaises(ValueError):
                forms([item], seed=invalid)
        with patch("tools.blind_batches._tag", return_value="collision"), self.assertRaises(ValueError):
            forms([item], seed=SEED)
