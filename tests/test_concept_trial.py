"""Exercises for the offline V1 comparison. No provider or model is needed."""

import json
import unittest
from dataclasses import replace

from backronym import Request, hosted
from backronym._payload import MODELS
from tools.concept_trial import DIRECT, EXPANDED, STAGED, advance

BRIEF = Request(" FRIday ", " Fit radio interferometer data.\nUse automatic differentiation in Python.")
TITLE = "Fitting Radio Interferometric Data with Autodiff in Python"
OTHER = "Fitting Radio Interferometry Data with Autodifferentiation in Python"
HINTS = {"terms": ["radio data", "autodiff", "fit", "parameter estimation"]}
GRADE = dict(faithful=True, precision=4, clarity=4, flair=1, reason="Names the data and software method.")


def fields(prompt):
    return json.loads(prompt["messages"][1]["content"])


class ConceptTrial(unittest.TestCase):
    def test_direct_is_current_v1_without_provider(self):
        direct = advance(BRIEF, DIRECT, [])
        self.assertEqual(direct["stage"], "generate")
        for model in MODELS:
            preview = json.loads(hosted.preview(BRIEF, model=model))
            self.assertEqual(direct["messages"], preview["messages"])
            self.assertEqual(direct["schema"], preview["response_format"]["json_schema"]["schema"])
        answer = dict(question="", reviews=[dict(phrase=TITLE, **GRADE)])
        result = advance(BRIEF, DIRECT, [answer])
        self.assertEqual(result.pop("stage"), "done")
        self.assertEqual(result.pop("valid"), [TITLE])
        self.assertEqual(result, hosted.replay(BRIEF, answer))
        self.assertEqual(advance(BRIEF, EXPANDED, [HINTS, answer])["suggestions"], result["suggestions"])

    def test_expansion_only_sees_brief_and_both_writers_get_same_vocabulary(self):
        x = advance(BRIEF, EXPANDED, [])
        self.assertEqual(x, advance(replace(BRIEF, target="GALAXY"), STAGED, []))
        self.assertEqual(fields(x), {"description": BRIEF.description.strip()})
        self.assertEqual(x["stage"], "expand")
        a = advance(BRIEF, DIRECT, [])
        b = advance(BRIEF, EXPANDED, [HINTS])
        c = advance(BRIEF, STAGED, [HINTS])
        self.assertEqual(fields(b), dict(fields(a), optional_vocabulary=HINTS["terms"]))
        self.assertEqual(fields(b), fields(c))
        self.assertEqual(b["schema"], a["schema"])
        self.assertTrue(b["messages"][0]["content"].startswith(a["messages"][0]["content"]))
        self.assertEqual(c["schema"]["required"], ["names"])
        self.assertNotIn("faithful=true", c["messages"][0]["content"])
        self.assertEqual(fields(advance(BRIEF, STAGED, [{"terms": []}]))["optional_vocabulary"], [])

    def test_only_valid_unique_names_reach_reviewer_in_order(self):
        replies = [HINTS, {"names": ["Missing initial", TITLE, TITLE.lower(), OTHER]}]
        msg = advance(BRIEF, STAGED, replies)
        self.assertEqual(msg["stage"], "evaluate")
        self.assertEqual(fields(msg), dict(description=BRIEF.description.strip(),
                                          names=[dict(id=0, phrase=TITLE), dict(id=1, phrase=OTHER)]))
        # Ratings can arrive out of order. A rejected title cannot re-enter the ranking.
        reject = dict(id=0, faithful=False, precision=0, clarity=0, flair=0, reason="Rejected for this test.")
        response = {"reviews": [dict(id=1, **GRADE), reject]}
        final = advance(BRIEF, STAGED, replies + [response])
        self.assertEqual(final["counts"], dict(returned=4, passed=3, distinct=2, ranked=1, shown=1))
        self.assertEqual(final["valid"], [TITLE, OTHER])
        self.assertEqual(final["suggestions"][0]["phrase"], OTHER)
        self.assertIn("[y]", final["suggestions"][0]["marked"])
        self.assertEqual(final["suggestions"][0]["score"], 84)

    def test_blind_pool_includes_displayed_spelling_when_first_duplicate_is_rejected(self):
        reply = {"question": "", "reviews": [
            dict(phrase=TITLE.lower(), faithful=False, precision=0, clarity=0, flair=0, reason="Rejected."),
            dict(phrase=TITLE, **GRADE),
        ]}
        for variant, prior in [(DIRECT, []), (EXPANDED, [HINTS])]:
            result = advance(BRIEF, variant, prior + [reply])
            self.assertEqual(result["valid"], [TITLE])
            self.assertEqual(result["suggestions"][0]["phrase"], TITLE)
            self.assertEqual(result["counts"]["distinct"], 1)
            self.assertEqual(result["counts"]["passed"], 2)

    def test_extra_content_words_are_allowed_and_cost_points_for_all_variants(self):
        phrase = "Tracking Infrared Dust Emission in Nearby Supernovae"
        clean = phrase.replace("Nearby ", "")
        for budget in (0, 1, 2, None):
            brief = Request("TIDES", "Track dust in supernovae", max_internal=budget)
            grades = [dict(GRADE, precision=4, clarity=4, flair=2) for i in range(2)]
            answer = {"reviews": [dict(r, phrase=p) for r, p in zip(grades, (phrase, clean))]}
            separate = {"reviews": [dict(r, id=i) for i, r in enumerate(grades)]}
            for variant, replies in [
                (DIRECT, [answer]),
                (EXPANDED, [HINTS, answer]),
                (STAGED, [HINTS, {"names": [phrase, clean]}, separate]),
            ]:
                with self.subTest(budget=budget, variant=variant):
                    result = advance(brief, variant, replies)
                    self.assertEqual(result["counts"]["passed"], 2)
                    self.assertEqual([(x["phrase"], x["score"]) for x in result["suggestions"]],
                                     [(clean, 100), (phrase, 93)])

    def test_no_extra_call_with_zero_eligible_names(self):
        for drafts in [[], [TITLE], ["No match", "Again"]]:
            final = advance(replace(BRIEF, max_internal=0), STAGED, [HINTS, {"names": drafts}])
            self.assertEqual(final["stage"], "done")
            self.assertEqual(final["suggestions"], [])
            self.assertEqual(final["counts"]["returned"], len(drafts))
            with self.assertRaises(ValueError):
                advance(replace(BRIEF, max_internal=0), STAGED, [HINTS, {"names": drafts}, {"reviews": []}])

    def test_no_remapping_of_grades_or_rewriting_of_names(self):
        one = dict(id=0, **GRADE)
        two = dict(id=1, **GRADE)
        for grades in [[one], [one, one], [dict(one, id=False), two], [dict(one, phrase="changed"), two],
                       [dict(one, id=-1), two], [dict(one, id=2), two]]:
            with self.subTest(grades=grades), self.assertRaises(ValueError):
                advance(BRIEF, STAGED, [HINTS, {"names": [TITLE, OTHER]}, {"reviews": grades}])

    def test_invalid_settings_and_generated_data_are_rejected(self):
        for request in [replace(BRIEF, locks=("radio",)), replace(BRIEF, banned=("radio",)),
                        replace(BRIEF, observed_object="antenna"), replace(BRIEF, target="!bad")]:
            with self.assertRaises(ValueError):
                advance(request, STAGED, [])
        for replies in [[{"terms": [""]}], [{"terms": ["x"] * 25}], [{"terms": ["x" * 65]}],
                        [{"terms": ["a\u202eb"]}], [{"terms": [], "names": []}], [HINTS, {"names": [TITLE] * 6}],
                        [HINTS, {"names": "title"}], [HINTS, {"names": [None]}]]:
            with self.assertRaises(ValueError):
                advance(BRIEF, STAGED, replies)
        with self.assertRaises(ValueError):
            advance(BRIEF, DIRECT, [{"reviews": [{}] * 6}])
        with self.assertRaises(ValueError):
            advance(BRIEF, "repair", [])
