"""Check phrase constraints on fresh projects with known feasible titles."""

from dataclasses import replace
import json
from pathlib import Path
import unittest

from backronym import Request, generate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class StrictExamplesTest(unittest.TestCase):
    def test_strict_names_from_project_descriptions(self):
        rows = json.loads((EXAMPLES / "strict.json").read_text(encoding="utf-8"))
        expected = {
            "TRACE": "Tracking Rapid Afterglow Color Evolution",
            "BOLD": "Binning Optical Line Diagnostics",
            "MINE": "Mapping Interstellar Neon Emission",
            "ECHO": "Estimating Coronal Heating of Outflows",
            "CIDER": "Calibrating Infrared Detectors with Exposure Ramps",
            "CORE": "Comparison of Recoil Estimates",
        }
        for row in rows:
            request = Request(**row)
            with self.subTest(target=request.target):
                names = generate(request).candidates
                if request.target in expected:
                    self.assertIn(expected[request.target], [c.phrase for c in names])
                for candidate in names:
                    self.assertEqual(candidate.internal, 0)
                    self.assertIn(request.locks[0], candidate.phrase)
                    self.assertNotIn("Bayesian", candidate.phrase)

    def test_locked_initials_survive_looser_spelling(self):
        rows = json.loads((EXAMPLES / "strict.json").read_text(encoding="utf-8"))
        rows.append(json.loads((EXAMPLES / "methods.json").read_text(encoding="utf-8"))[0])
        for row in rows:
            strict = Request(**row)
            exact = generate(strict).candidates
            self.assertTrue(exact)
            for budget in (1, 2, None):
                with self.subTest(target=strict.target, budget=budget):
                    relaxed = generate(replace(strict, max_internal=budget))
                    self.assertEqual(relaxed.candidates[:len(exact)], exact)
                    self.assertEqual(len(relaxed.candidates), len({c.phrase for c in relaxed.candidates}))

    def test_looser_spelling_respects_exclusions_limit_and_answer_source(self):
        req = Request("WASP", "Use wavelet analysis to study stellar pulsations.",
                      locks=("Stellar Pulsations",), max_internal=1, limit=1)
        title = "Wavelet Analysis of Stellar Pulsations"
        self.assertEqual([c.phrase for c in generate(req).candidates], [title])
        self.assertNotIn(title, [c.phrase for c in generate(replace(req, banned=("Wavelet",))).candidates])
        self.assertFalse(generate(req, answers='["Wrong Answer"]').candidates)

    def test_alternative_solar_layer(self):
        request = Request("TPMF", "Track magnetic fields in the solar photosphere.",
                          locks=("Magnetic Fields",), max_internal=0)
        self.assertIn("Tracking Photospheric Magnetic Fields",
                      [c.phrase for c in generate(request).candidates])

    def test_no_solar_layer_from_comparison(self):
        request = Request("TPMF", "Track magnetic fields in the solar corona. "
                          "Compare against measurements of the photosphere.",
                          locks=("Magnetic Fields",), max_internal=0)
        self.assertFalse(generate(request).candidates)
