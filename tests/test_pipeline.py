"""Exercise the same workflow with different in-process providers and no network."""

import json
import unittest
from unittest.mock import Mock, patch

from backronym import Request, hosted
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

    def test_reviewer_cannot_redirect_a_rating_by_editing_a_prior_reply(self):
        names = [TITLE]

        def respond(task):
            if task["stage"] == "expand":
                return {"terms": ["dust"]}
            if task["stage"] == "generate":
                return {"names": names}
            self.assertEqual(json.loads(task["messages"][1]["content"])["names"][0]["phrase"], TITLE)
            names[0] = "Turbulent Ionized Dust Emits Shockwaves"
            return {"reviews": [dict(id=0, **GRADE)]}

        result = run(REQUEST, variant=STAGED, respond=respond)
        self.assertEqual(result["valid"], [TITLE])
        self.assertEqual(result["suggestions"][0]["phrase"], TITLE)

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


class HostedPipelineTest(unittest.TestCase):
    MODEL = "openai/gpt-5.4-mini"

    @staticmethod
    def replies():
        return [{"terms": ["dust"]}, {"names": [TITLE, "Wrong spelling"]},
                {"reviews": [dict(id=0, **GRADE)]}]

    @staticmethod
    def provider(data):
        return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(data)}}]}

    @patch("backronym.hosted.post_completion")
    def test_only_approved_bytes_are_sent_and_each_stage_is_independent(self, post):
        responses = self.replies()
        approved = []

        def approve(stage, body):
            self.assertEqual(post.call_count, len(approved))
            task = advance(REQUEST, STAGED, responses[:len(approved)])
            self.assertEqual(stage, task["stage"])
            decoded = json.loads(body)
            self.assertEqual(decoded["messages"], task["messages"])
            self.assertEqual(decoded["response_format"]["json_schema"]["schema"], task["schema"])
            self.assertEqual(decoded["model"], self.MODEL)
            self.assertEqual(decoded["provider"], {
                "allow_fallbacks": False, "require_parameters": True, "data_collection": "deny",
            })
            approved.append(body.encode())
            return True

        post.side_effect = [self.provider(r) for r in responses]
        result = hosted.run_pipeline(REQUEST, variant=STAGED, model=self.MODEL, confirm=approve)
        self.assertEqual(set(result), {"suggestions", "question", "counts", "original"})
        self.assertEqual([s["phrase"] for s in result["suggestions"]], [TITLE])
        self.assertEqual([c.args[0] for c in post.call_args_list], approved)
        self.assertEqual(len(approved), 3)

    @patch("backronym.hosted.post_completion")
    def test_decline_at_each_step_never_pays_for_an_unapproved_call(self, post):
        for i in range(3):
            for refusal in (False, 1, None, "yes"):
                post.reset_mock()
                post.side_effect = [self.provider(r) for r in self.replies()]
                approve = Mock(side_effect=[True] * i + [refusal])
                with self.subTest(i=i, refusal=refusal), self.assertRaises(hosted.HostedError):
                    hosted.run_pipeline(REQUEST, variant=STAGED, model=self.MODEL, confirm=approve)
                self.assertEqual(post.call_count, i)
                self.assertEqual(approve.call_count, i + 1)

    @patch("backronym.hosted.post_completion")
    def test_empty_after_spelling_uses_no_assessment_or_new_generation(self, post):
        post.side_effect = [self.provider({"terms": []}), self.provider({"names": ["Incorrect"]})]
        approve = Mock(return_value=True)
        result = hosted.run_pipeline(REQUEST, variant=STAGED, model=self.MODEL, confirm=approve)
        self.assertEqual((post.call_count, approve.call_count), (2, 2))
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(result["counts"], dict(returned=1, passed=0, distinct=0, ranked=0, shown=0))

    @patch("backronym.hosted.post_completion")
    def test_bad_model_or_request_stops_before_consent(self, post):
        approve = Mock(return_value=True)
        for request, model in [(REQUEST, "unknown"), (Request("TEST", "A\u202eB"), self.MODEL),
                               (Request("TIDES", "天" * 12000), self.MODEL),
                               (Request("TIDES", "天" * 9500), self.MODEL)]:
            with self.assertRaises(ValueError):
                hosted.run_pipeline(request, variant=STAGED, model=model, confirm=approve)
        approve.assert_not_called()
        post.assert_not_called()

    @patch("backronym.hosted.post_completion")
    def test_fixed_vocabulary_overhead_checked_before_any_charge(self, post):
        near_limit = Request("TIDES", "天" * 8900, max_internal=0)
        self.assertLess(len(hosted.preview(near_limit, model=self.MODEL).encode()), 32_000)
        approve = Mock(return_value=True)
        with self.assertRaisesRegex(ValueError, "32,000-byte"):
            hosted.run_pipeline(near_limit, variant=EXPANDED, model=self.MODEL, confirm=approve)
        approve.assert_not_called()
        post.assert_not_called()

    @patch("backronym.hosted.post_completion")
    def test_only_selected_prompts_count_towards_the_size_limit(self, post):
        brief = Request("TIDES", "天" * 9000, max_internal=0)
        with self.assertRaisesRegex(ValueError, "32,000-byte"):
            hosted.preview(brief, model=self.MODEL)
        post.side_effect = [self.provider(r) for r in self.replies()]
        result = hosted.run_pipeline(brief, variant=STAGED, model=self.MODEL, confirm=lambda *_: True)
        self.assertEqual(result["suggestions"][0]["phrase"], TITLE)
        self.assertEqual(post.call_count, 3)
        self.assertTrue(all(len(c.args[0]) <= 32_000 for c in post.call_args_list))

    @patch("backronym.hosted.post_completion")
    def test_direct_request_keeps_existing_serialization(self, post):
        post.return_value = self.provider({"question": "", "reviews": []})
        hosted.run_pipeline(REQUEST, variant=DIRECT, model=self.MODEL, confirm=lambda stage, body: True)
        post.assert_called_once_with(hosted.preview(REQUEST, model=self.MODEL).encode())
