"""Check phrase constraints on fresh projects with known feasible titles."""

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
