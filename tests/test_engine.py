"""Check public API behavior at the boundary between providers and spelling rules."""

import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from backronym import Request, generate
from backronym.engine import validate


RADIO = Request(
    "friday",
    "A Python package that fits parametric models directly to radio interferometric "
    "visibilities using automatic differentiation.",
    locks=("Radio Interferometric Data",),
)
NAME = "Fitting Radio Interferometric Data with Autodiff in Python"
DISK = Request("FRIDAY", "A search for faint rings in disks around young stellar objects",
               max_internal=0)


class TestGenerate(unittest.TestCase):
    def test_free_offline_flow(self):
        for request in (RADIO, DISK):
            result = generate(request)
            self.assertTrue(result.candidates, result.message)
            self.assertEqual(result.target, "FRIDAY")
            for candidate in result.candidates:
                letters = "".join(candidate.phrase[i] for i in candidate.positions)
                self.assertEqual(letters.upper(), "FRIDAY")
                self.assertLessEqual(candidate.internal, request.max_internal)
                for phrase in request.locks:
                    self.assertIn(phrase.casefold(), candidate.phrase.casefold())

    def test_manual_answers(self):
        drafts = [NAME, "  " + NAME.lower(), "Faint Ring Identification in Disks Around YSOs",
                  "Fast Radio Interferometric Data Analysis in Python", "Bad answer"]
        request = replace(RADIO, banned=("fast",))
        result = generate(request, answers=json.dumps({"candidates": drafts}))
        self.assertEqual([c.phrase for c in result.candidates], [NAME])
        self.assertEqual(result.candidates[0].internal, 1)

    def test_requires_explicit_relaxation(self):
        result = generate(replace(RADIO, max_internal=0), answers=json.dumps([NAME]))
        self.assertFalse(result.candidates)
        self.assertIn("1 internal letter", result.message)

    def test_hint_uses_smallest_working_budget_even_when_it_costs_more(self):
        request = Request("LENS", "test", max_internal=0)
        answers = json.dumps(["Lensed Nebular Emission Survey"])
        result = generate(request, answers=answers)
        self.assertFalse(result.candidates)
        self.assertIn("1 internal letter", result.message)
        self.assertTrue(generate(replace(request, max_internal=1), answers=answers).candidates)

    def test_skipped_word_hint_respects_locks_and_bans(self):
        request = Request("ORBIT", "test", max_internal=0)
        answers = json.dumps(["Orbital Retrieval of Binary Inclinations from Time Series"])
        result = generate(request, answers=answers)
        self.assertFalse(result.candidates)
        self.assertIn("skip a content word", result.message)
        for req in (replace(request, locks=("Photometry",)), replace(request, banned=("Series",))):
            self.assertNotIn("skip", generate(req, answers=answers).message)

    def test_no_unauthorized_backend_switch(self):
        with patch("backronym.engine.generate_local", return_value=["Another Project"]) as model:
            self.assertFalse(generate(RADIO, model_path="example.gguf").candidates)
            self.assertEqual(model.call_count, 1)
        with self.assertRaises(ValueError):
            generate(RADIO, model_path="example.gguf", answers="[]")

    def test_manual_candidates_ranked_and_limited(self):
        response = json.dumps(["Alpha Binary Cloud Data", "Alpha Bright Cloud", "Abacus"])
        result = generate(Request("ABC", "a test", limit=1), answers=response)
        self.assertEqual(result.candidates[0].phrase, "Alpha Bright Cloud")
        self.assertEqual(len(result.candidates), 1)

    def test_bad_inputs(self):
        for fields in (dict(target="H0"), dict(target="ß"), dict(target="F"), dict(locks="radio"),
                       dict(locks=[None]), dict(banned=("interferometric",)), dict(limit=True),
                       dict(limit=0), dict(limit=11), dict(max_internal=-1), dict(max_internal=False),
                       dict(description=" \n "), dict(description="x" * 12001)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                validate(replace(RADIO, **fields))

    def test_normalization(self):
        request = validate(replace(RADIO, locks=["  Radio   Data ", "Radio Data"]))
        self.assertEqual(request.locks, ("Radio Data",))
        self.assertEqual(request.target, "FRIDAY")
        self.assertEqual(RADIO.target, "friday")
