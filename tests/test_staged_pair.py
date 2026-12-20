"""Confirm both writers see identical terms and retain first-attempt failures."""

import json
import unittest
from unittest.mock import Mock

from backronym import Request
from backronym.pipeline import STAGED, advance
from tools.staged_models import compare_writers


PROJECT = Request("TIDES", "Measure infrared dust emission in young supernovae.", max_internal=0)
FIRST = "Tracking Infrared Dust Emission from Supernovae"
SECOND = "Tracing Infrared Dust Emission from Young Supernovae"
TERMS = ["young supernovae", "thermal emission", "infrared dust", "thermal emission"]


def review(count=1):
    return {"reviews": [
        dict(id=i, faithful=True, precision=4, clarity=4, flair=2, reason="Fits the brief.")
        for i in range(count)
    ]}


class WriterComparisonTest(unittest.TestCase):
    def test_full_pipeline_with_identical_terms_and_separate_assessments(self):
        tasks = []
        shared = {}

        def astronomy(task):
            tasks.append(task)
            shared.clear()
            if task["stage"] == "expand":
                shared["terms"] = TERMS.copy()
            else:
                self.assertEqual(task["stage"], "evaluate")
                shared.update(review())
            return shared

        def previous(task):
            self.assertEqual(task, advance(PROJECT, STAGED, [{"terms": TERMS}]))
            task["messages"].clear()
            shared["terms"].clear()
            return {"names": [FIRST, "Wrong spelling", FIRST.lower()]}

        def updated(task):
            fields = json.loads(task["messages"][1]["content"])
            self.assertEqual(fields["optional_vocabulary"], TERMS)
            self.assertEqual(fields["description"], PROJECT.description)
            self.assertEqual(fields["target"], PROJECT.target)
            self.assertEqual(fields["max_internal"], 0)
            return {"names": [SECOND]}

        rows = compare_writers(PROJECT, astronomy=astronomy, previous=previous, updated=updated)
        self.assertEqual(tasks[0], advance(PROJECT, STAGED, []))
        self.assertEqual(len(tasks), 3)
        for key, name, task in zip(("previous", "updated"), (FIRST, SECOND), tasks[1:]):
            row = rows[key]
            self.assertIsNone(row["failed"])
            self.assertEqual(row["replies"][0]["terms"], TERMS)
            self.assertEqual(json.loads(task["messages"][1]["content"]),
                             {"description": PROJECT.description, "names": [{"phrase": name, "id": 0}]})
            self.assertEqual(row["result"], advance(PROJECT, STAGED, row["replies"]))
            self.assertEqual(row["result"]["suggestions"][0]["phrase"], name)
        self.assertEqual(rows["previous"]["result"]["counts"]["returned"], 3)
        self.assertEqual(rows["previous"]["result"]["counts"]["distinct"], 1)
        self.assertEqual(rows["updated"]["result"]["counts"]["returned"], 1)

    def test_identical_eligible_lists_keep_the_first_outcome_even_on_failure(self):
        for answer in (None, {"reviews": []}, review()):
            with self.subTest(answer=answer):
                astronomy = Mock(side_effect=[{"terms": TERMS}, answer])
                rows = compare_writers(PROJECT, astronomy=astronomy,
                                       previous=lambda task: {"names": [FIRST, FIRST]},
                                       updated=lambda task: {"names": [FIRST, "Wrong"]})
                self.assertEqual(astronomy.call_count, 2)
                for row in rows.values():
                    self.assertEqual(row["failed"], None if answer and answer["reviews"] else "evaluate")
                if rows["previous"]["result"]:
                    rows["previous"]["replies"][-1]["reviews"].clear()
                    self.assertEqual(rows["updated"]["replies"][-1], review())

    def test_order_and_request_boundaries_matter(self):
        astronomy = Mock(side_effect=[{"terms": TERMS}, review(2), review(2)] * 2)
        for _ in range(2):
            rows = compare_writers(PROJECT, astronomy=astronomy,
                                   previous=lambda task: {"names": [FIRST, SECOND]},
                                   updated=lambda task: {"names": [SECOND, FIRST]})
            self.assertEqual(rows["previous"]["result"]["valid"], [FIRST, SECOND])
            self.assertEqual(rows["updated"]["result"]["valid"], [SECOND, FIRST])
        self.assertEqual(astronomy.call_count, 6)

    def test_unavailable_vocabulary_stops_both_writers(self):
        for answer in (None, {"terms": "dust"}):
            astronomy = Mock(return_value=answer)
            writer = Mock()
            rows = compare_writers(PROJECT, astronomy=astronomy, previous=writer, updated=writer)
            self.assertEqual(astronomy.call_count, 1)
            writer.assert_not_called()
            self.assertEqual([r["failed"] for r in rows.values()], ["expand", "expand"])

    def test_generation_failure_or_empty_eligibility_does_not_hide_other_result(self):
        for reply in (None, {"names": []}, {"names": ["Wrong"]}):
            astronomy = Mock(side_effect=[{"terms": TERMS}, review()])
            rows = compare_writers(PROJECT, astronomy=astronomy,
                                   previous=lambda task: reply, updated=lambda task: {"names": [FIRST]})
            self.assertEqual(astronomy.call_count, 2)
            if reply is None:
                self.assertEqual(rows["previous"]["failed"], "generate")
            else:
                self.assertEqual(rows["previous"]["result"]["suggestions"], [])
            self.assertEqual(rows["updated"]["result"]["valid"], [FIRST])

    def test_check_callbacks_first_and_propagate_cancellation(self):
        astronomy = Mock(return_value={"terms": TERMS})
        with self.assertRaises(TypeError):
            compare_writers(PROJECT, astronomy=astronomy, previous=Mock(), updated=None)
        astronomy.assert_not_called()
        updated = Mock()
        with self.assertRaisesRegex(ValueError, "cancelled"):
            compare_writers(PROJECT, astronomy=astronomy,
                            previous=Mock(side_effect=ValueError("cancelled")), updated=updated)
        updated.assert_not_called()
        self.assertEqual(astronomy.call_count, 1)
