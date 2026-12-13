"""Exercise technique-first titles from explicit observing relationships."""

import json
from dataclasses import replace
from pathlib import Path
import unittest

from backronym import Request, generate


class TechniqueTitleTests(unittest.TestCase):
    def test_new_briefs_compacts_the_atmosphere_and_its_host(self):
        suite = Path(__file__).resolve().parents[1] / "examples" / "new-briefs.json"
        row = next(row for row in json.loads(suite.read_text(encoding="utf-8")) if row["target"] == "TREAT")
        request = Request(**row)

        names = generate(request).candidates

        self.assertEqual(names[0].phrase, "Transmission Spectroscopy of Exoplanet Atmospheres")
        self.assertEqual(names[0].internal, 2)
        self.assertTrue(all("Extrasolar Planets" not in candidate.phrase for candidate in names))
        self.assertFalse(generate(replace(request, max_internal=1)).candidates)

    def test_observing_target_with_a_using_clause_preserves_lock_case(self):
        request = Request(
            "IFSVS", "Observe variable stars using integral field spectroscopy.",
            locks=("Integral Field spectroscopy",), max_internal=0,
        )

        self.assertEqual(
            generate(request).candidates[0].phrase, "Integral Field spectroscopy of Variable Stars",
        )

    def test_explicit_use_can_supply_a_different_observing_target(self):
        request = Request(
            "APEB", "Use aperture photometry to monitor eclipsing binaries.",
            locks=("Aperture Photometry",), max_internal=0,
        )

        self.assertEqual(generate(request).candidates[0].phrase, "Aperture Photometry of Eclipsing Binaries")
        self.assertFalse(generate(replace(request, banned=("Eclipsing Binaries",))).candidates)

    def test_technique_does_not_claim_other_or_unrelated_work(self):
        for brief in (
            "Previous work used transmission spectroscopy to study the atmospheres of close-in exoplanets.",
            "We do not use transmission spectroscopy to study the atmospheres of close-in exoplanets.",
            "Use transmission spectroscopy to study instrumental offsets and use a different method "
            "to search for water absorption in the atmospheres of close-in exoplanets.",
            "Use transmission spectroscopy to study instrumental offsets. "
            "Search for water absorption in the atmospheres of close-in exoplanets.",
            "Use transmission spectroscopy to compare against published spectra of exoplanet atmospheres.",
            "Measure the atmospheres of close-in exoplanets and calibrate detectors using "
            "transmission spectroscopy.",
            "Use transmission spectroscopy to study synthetic spectra of exoplanet atmospheres.",
        ):
            with self.subTest(brief=brief):
                request = Request("TREAT", brief, locks=("Transmission Spectroscopy",), max_internal=2)

                self.assertFalse(generate(request).candidates)


if __name__ == "__main__":
    unittest.main()
