"""Real preview, confirmation and scoring with a simulated provider only."""

import json
import unittest
from unittest.mock import Mock, patch

from backronym import Request, hosted


MODEL = "openai/gpt-5.4-mini"
BRIEF = Request("BEAM", "We estimate asteroid masses with Bayesian inference.")
NAME = "Bayesian Estimates of Asteroid Masses"
GOOD = dict(phrase=NAME, faithful=True, precision=3, clarity=4, flair=1, reason="Right method.")


def response(content, status="stop"):
    return {"choices": [{"finish_reason": status, "message": {"content": content}}]}


class HostedTests(unittest.TestCase):
    @patch("backronym.hosted.post_completion")
    def test_exact_consent_once_and_recheck_locally(self, post):
        locks = ["Asteroid Masses"]
        req = Request("BEAM", BRIEF.description, locks=locks, max_internal=0)
        expected = hosted.preview(req, model=MODEL)
        post.assert_not_called()
        reply = {"reviews": [GOOD, dict(GOOD, phrase="Bogus Explanation About Methods")]}
        post.return_value = response("```json\n" + json.dumps(reply) + "\n```")

        def confirm(body):
            self.assertEqual(body, expected)
            locks.clear()
            return True

        result = hosted.run(req, model=MODEL, confirm=confirm)
        self.assertEqual(result["suggestions"], [{
            "phrase": NAME, "marked": "[B]ayesian [E]stimates of [A]steroid [M]asses",
            "score": 88, "reason": "Right method.",
        }])
        self.assertEqual(hosted.replay(req, reply)["suggestions"][0]["score"], 88)
        post.assert_called_once_with(expected.encode())

    @patch("backronym.hosted.post_completion")
    def test_no_implicit_approval(self, post):
        for answer in (False, None, 1, "yes"):
            with self.subTest(answer=answer), self.assertRaises(hosted.HostedError):
                hosted.run(BRIEF, model=MODEL, confirm=lambda body: answer)
        confirm = Mock()
        with self.assertRaises(ValueError):
            hosted.run(BRIEF, model="unknown", confirm=confirm)
        confirm.assert_not_called()
        post.assert_not_called()

    @patch("backronym.hosted.post_completion")
    def test_previous_names_are_filtered_after_checking_before_ranking(self, post):
        previous = [NAME]
        fresh = dict(GOOD, phrase="Bayesian Estimation of Asteroid Masses", precision=2)
        reply = {"reviews": [dict(GOOD, phrase=NAME.upper().replace(" ", "   ")), fresh]}
        post.return_value = response(json.dumps(reply))
        expected = hosted.preview(BRIEF, model=MODEL, previous=previous)

        def confirm(body):
            self.assertEqual(body, expected)
            previous.clear()
            return True

        result = hosted.run(BRIEF, model=MODEL, previous=previous, confirm=confirm)
        self.assertEqual([s["phrase"] for s in result["suggestions"]], [fresh["phrase"]])
        self.assertEqual(result["counts"], {
            "returned": 2, "passed": 2, "distinct": 2, "ranked": 1, "shown": 1,
        })
        post.assert_called_once_with(expected.encode())
        result = hosted.replay(BRIEF, reply, previous=(NAME,), original=fresh["phrase"])
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(result["original"]["phrase"], fresh["phrase"])

    def test_more_options_preserves_initials_only_creation_with_extra_words(self):
        req = Request("MAP", "Measure rotation periods of small asteroids.", max_internal=0)
        first = "Measuring Asteroid Periods"
        fresh = "Measuring Small Asteroid Rotation Periods"
        reply = {"reviews": [dict(GOOD, phrase=s, precision=4, flair=2) for s in (first, fresh)]}
        result = hosted.replay(req, reply, previous=[first])
        self.assertEqual(result["counts"], {
            "returned": 2, "passed": 2, "distinct": 2, "ranked": 1, "shown": 1,
        })
        self.assertEqual([s["phrase"] for s in result["suggestions"]], [fresh])
        self.assertEqual(result["suggestions"][0]["score"], 68)

    @patch("backronym.hosted.post_completion")
    def test_recheck_excludes_previous_names_even_after_relaxation(self, post):
        req = Request("FRIDAY", "Fit radio data via autodiff in Python.", max_internal=0)
        prior = "Fitting Radio Interferometric Data with Autodiff in Python"
        other = "Fitting Radio Interferometric Data by Autodiff in Python"
        recheck = Mock(return_value=True)
        replies = [dict(GOOD, phrase=prior)]
        post.return_value = response(json.dumps({"reviews": replies}))
        hosted.run(req, model=MODEL, previous=[prior], confirm=lambda _: True, recheck=recheck)
        recheck.assert_not_called()
        replies.append(dict(GOOD, phrase=other))
        post.return_value = response(json.dumps({"reviews": replies}))
        result = hosted.run(req, model=MODEL, previous=[prior], confirm=lambda _: True, recheck=recheck)
        recheck.assert_called_once_with(1)
        self.assertEqual([s["phrase"] for s in result["suggestions"]], [other])
        self.assertEqual(result["recheck_counts"]["passed"], 2)
        self.assertEqual(result["recheck_counts"]["ranked"], 1)

    def test_pin_original_ignore_invalid_reviews_and_rank(self):
        original = "Brightness Estimates of Asteroid Masses"
        improvement = dict(GOOD, phrase="Bayesian Estimation of Asteroid Masses", precision=4)
        reply = {
            "original": dict(GOOD, faithful=False, reason="Wrong method."),
            "question": "Which data?",
            "reviews": [
                None, GOOD, dict(GOOD, phrase=NAME.lower()), dict(GOOD, phrase=original),
                dict(GOOD, phrase="Better Estimates of Asteroid Masses", faithful=False),
                dict(GOOD, phrase="Bad Estimates of Asteroid Masses", clarity=True),
                dict(GOOD, phrase="Best Estimates of Asteroid Masses", reason="\x1b[1m"),
                dict(GOOD, phrase="Beautiful Estimates of Asteroid Masses", precision=7),
                dict(GOOD, phrase="Bayesian Estimates of Asteroid Magnitudes"),
                dict(GOOD, phrase="Asteroid Masses"), improvement,
            ],
        }
        req = Request("BEAM", BRIEF.description, banned=["Magnitudes"])
        result = hosted.replay(req, reply, original=original)
        self.assertEqual(result["counts"], {
            "returned": 11, "passed": 8, "distinct": 7, "ranked": 2, "shown": 2,
        })
        self.assertEqual(result["original"]["phrase"], original)
        self.assertEqual(result["original"]["reason"], "Wrong method.")
        self.assertIsNone(result["original"]["score"])
        self.assertEqual([row["score"] for row in result["suggestions"]], [94, 88])
        self.assertEqual(result["question"], "")

    def test_recover_after_an_incomplete_review(self):
        partial = {"reviews": [{"phrase": NAME}, GOOD]}
        result = hosted.replay(BRIEF, partial)
        self.assertEqual(result["suggestions"][0]["phrase"], NAME)
        self.assertIsNone(result["original"])
        self.assertEqual(result["counts"], {
            "returned": 2, "passed": 2, "distinct": 1, "ranked": 1, "shown": 1,
        })
        reply = {"reviews": [], "question": "Which method?"}
        result = hosted.replay(BRIEF, reply, original=NAME)
        self.assertIsNone(result["original"]["score"])
        self.assertEqual(result["suggestions"], [])
        self.assertEqual(result["question"], "Which method?")
        self.assertEqual(result["counts"], dict.fromkeys(
            ("returned", "passed", "distinct", "ranked", "shown"), 0,
        ))

    @patch("backronym.hosted.post_completion")
    def test_bad_reply_never_retries_or_echoes(self, post):
        for reply in (
            {}, response("private"), response("private", "length"),
            response("private", "content_filter"), response("private", "tool_calls"),
            response('{"reviews":[],"reviews":[]}'), response('{"reviews":null}'),
            response(json.dumps({"reviews": [GOOD] * 51})),
        ):
            with self.subTest(reply=str(reply)[:60]), self.assertRaises(hosted.HostedError) as caught:
                post.return_value = reply
                hosted.run(BRIEF, model=MODEL, confirm=lambda body: True)
            self.assertNotIn("private", str(caught.exception))
            self.assertEqual(post.call_count, 1)
            post.reset_mock()
