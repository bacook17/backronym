"""Exercise the same workflow with different in-process providers and no network."""

import json
import unittest

from backronym import Request
from backronym.pipeline import DIRECT, EXPANDED, STAGED, advance, run


REQUEST = Request("TIDES", "We track infrared emission from dust in nearby supernovae.", max_internal=0)
TITLE = "Tracking Infrared Dust Emission in Nearby Supernovae"
GRADE = dict(faithful=True, precision=4, clarity=4, flair=1, reason="Preserves the sample and measurement.")


class PipelineTest(unittest.TestCase):
    def test_single_attempt_delivers_full_vocabulary_and_isolates_reviewer(self):
        # Test the boundary, including the final term, without relying on a live model.
        terms = [f"word {i}" for i in range(23)] + ["dust emission"]
        order = []

        def respond(task):
            order.append(task["stage"])
            self.assertEqual(set(task), {"stage", "messages", "schema"})
            system, user = task["messages"]
            self.assertEqual((system["role"], user["role"]), ("system", "user"))
            project = json.loads(user["content"])
            if task["stage"] == "expand":
                self.assertEqual(project, {"description": REQUEST.description})
                return {"terms": terms}
            if task["stage"] == "generate":
                self.assertEqual(project["optional_vocabulary"], terms)
                self.assertEqual(project["target"], "TIDES")
                self.assertEqual(project["max_internal"], 0)
                return {"names": ["Wrong start", TITLE, TITLE.lower()]}
            self.assertEqual(project, {"description": REQUEST.description, "names": [{"id": 0, "phrase": TITLE}]})
            return {"reviews": [dict(id=0, **GRADE)]}

        result = run(REQUEST, variant=STAGED, respond=respond)
        self.assertEqual(order, ["expand", "generate", "evaluate"])
        self.assertEqual(result["counts"], dict(returned=3, passed=2, distinct=1, ranked=1, shown=1))
        best, = result["suggestions"]
        self.assertEqual(best["phrase"], TITLE)
        self.assertEqual(best["score"], 87)
        self.assertEqual(best["marked"], "[T]racking [I]nfrared [D]ust [E]mission in Nearby [S]upernovae")

    def test_different_provider_per_stage_and_replay_match(self):
        rated = dict(question="", reviews=[dict(phrase=TITLE, **GRADE)])
        for variant, saved in [
            (DIRECT, [rated]),
            (EXPANDED, [{"terms": ["dust"]}, rated]),
            (STAGED, [{"terms": ["dust"]}, {"names": [TITLE]}, {"reviews": [dict(id=0, **GRADE)]}]),
            (STAGED, [{"terms": []}, {"names": []}]),
            (STAGED, [{"terms": []}, {"names": ["No match"]}]),
        ]:
            with self.subTest(variant=variant, saved=saved):
                pending = list(saved)
                result = run(REQUEST, variant=variant, respond=lambda task: pending.pop(0))
                self.assertEqual(pending, [])
                self.assertEqual(result, advance(REQUEST, variant, saved))

    def test_protocol_failure_or_interruption_never_retries(self):
        attempts = []

        def interrupt(task):
            attempts.append(task["stage"])
            if task["stage"] == "generate":
                raise TimeoutError()
            return {"terms": ["track"]}

        with self.assertRaises(TimeoutError):
            run(REQUEST, variant=STAGED, respond=interrupt)
        self.assertEqual(attempts, ["expand", "generate"])
        attempts.clear()
        with self.assertRaises(ValueError):
            run(REQUEST, variant=STAGED, respond=lambda task: attempts.append(task["stage"]))
        self.assertEqual(attempts, ["expand"])
