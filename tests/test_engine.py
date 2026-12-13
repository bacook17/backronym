"""Check public API behavior at the boundary between providers and spelling rules."""

import json
import sys
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock, patch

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

    def test_merges_drafts_with_the_same_spelling_and_constraint_checks(self):
        request = Request("abc", "Analyze binary clouds", locks=("Cloud",),
                          banned=("Brisk",), max_internal=0)
        terms = {"subjects": ["binary clouds"]}
        extract_terms = Mock(return_value=terms)
        compose = Mock(return_value=[
            "alpha binary cloud", "Alpha Bright Cloud", "Alpha Brisk Cloud",
            "Alpha Bright Comet", "Alpha Bright Cloud Dust",
        ])
        providers = {
            "backronym.terms": SimpleNamespace(extract_terms=extract_terms),
            "backronym.compose": SimpleNamespace(compose=compose),
        }
        with (
            patch.dict(sys.modules, providers),
            patch("backronym.engine.propose", return_value=["Alpha Binary Cloud"]),
        ):
            result = generate(request, terms_model_path="terms.gguf")
        extract_terms.assert_called_once_with(validate(request), "terms.gguf")
        compose.assert_called_once_with(validate(request), terms)
        self.assertEqual([item.phrase for item in result.candidates], [
            "Alpha Binary Cloud", "Alpha Bright Cloud",
        ])

    def test_terms_model_errors_do_not_fall_back(self):
        compose = Mock()
        providers = {
            "backronym.terms": SimpleNamespace(extract_terms=Mock(side_effect=RuntimeError("broken"))),
            "backronym.compose": SimpleNamespace(compose=compose),
        }
        with patch.dict(sys.modules, providers), self.assertRaisesRegex(RuntimeError, "broken"):
            generate(RADIO, terms_model_path="terms.gguf")
        compose.assert_not_called()
        for options in ({"model_path": "model.gguf"}, {"answers": "[]"}):
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, "Choose one"):
                generate(RADIO, terms_model_path="terms.gguf", **options)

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
