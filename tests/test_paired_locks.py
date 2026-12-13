"""Check both sides of projects that mention the same technique and object."""

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import unittest

from backronym import Request, generate
from backronym.models import build_prompt


CASES = Path(__file__).resolve().parents[1] / "examples" / "paired-locks.json"
LOCKS = ("Aperture Photometry", "Eclipsing Binaries")


class PairedLockTests(unittest.TestCase):
    def test_recorded_direct_model_and_offline_names(self):
        rows = json.loads(CASES.read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 36)
        for row in rows:
            request = Request(**row["request"])
            method, subject = request.locks
            title = f"{method} of {subject}"
            with self.subTest(target=request.target, supported=row["supported"]):
                key = hashlib.sha256(build_prompt(request).encode("utf-8")).hexdigest()
                self.assertEqual(key, row["prompt_sha256"])
                self.assertFalse(generate(request, answers=row["reply"]).candidates)
                # Even the wrong pairing would pass spelling and both locks.
                self.assertTrue(generate(request, answers=json.dumps([title])).candidates)
                for budget in (0, 1, None):
                    for locks in ((method, subject), (subject, method)):
                        result = generate(replace(request, locks=locks, max_internal=budget))
                        if not row["supported"]:
                            self.assertFalse(result.candidates)
                        elif result.candidates or request.target in {
                            "USBS", "XRIPWN", "OPB", "LPACV", "ISSP", "DPEB", "TIDE", "RIME", "TAPS",
                        }:
                            self.assertEqual([c.phrase for c in result.candidates], [title])
                        if row["supported"] and not result.candidates:
                            self.assertIn(method, result.clarification)
                            self.assertNotIn(subject.casefold(), result.message.casefold())

                if row["supported"]:
                    # Simulate a researcher clarifying only a real relationship.
                    text = request.description + f" We use {method} to study {subject}."
                    clarified = generate(replace(request, description=text))
                    self.assertEqual([c.phrase for c in clarified.candidates], [title])

    def test_observations_in_both_directions_and_past_tense(self):
        for brief in (
            "We used aperture photometry to monitor eclipsing binaries.",
            "We employed aperture photometry to monitor eclipsing binaries.",
            "We monitor eclipsing binaries using aperture photometry at optical wavelengths.",
            "Our project monitors eclipsing binaries with aperture photometry.",
            "We use aperture photometry to monitor eclipsing binaries during their eclipses.",
        ):
            with self.subTest(brief=brief):
                req = Request("APEB", brief, locks=LOCKS, max_internal=0)
                self.assertEqual(generate(req).candidates[0].phrase, "Aperture Photometry of Eclipsing Binaries")
                self.assertEqual(generate(replace(req, target="EBAP")).candidates[0].phrase,
                                 "Eclipsing Binaries with Aperture Photometry")

    def test_conflicting_or_missing_method_cannot_fill_a_longer_name(self):
        for brief in (
            "We analyze eclipsing binaries using radial velocities. "
            "We use aperture photometry only to characterize detector noise.",
            "We use aperture photometry to monitor eclipsing binaries in a feasibility test. "
            "We rule out aperture photometry for the project.",
            "We use aperture photometry to monitor eclipsing binaries, "
            "but reject aperture photometry for the final results.",
            "We use aperture photometry to monitor eclipsing binaries in a feasibility test. "
            "For our final analysis, we do not use aperture photometry.",
            "An earlier group used aperture photometry for eclipsing binaries.",
            "We observe distant galaxies.",
        ):
            for target in ("APEB", "APOEB", "APEBA", "EBAP"):
                with self.subTest(brief=brief, target=target):
                    self.assertFalse(generate(Request(target, brief, locks=LOCKS)).candidates)

    def test_budget_typography_and_banned_connectors(self):
        req = Request("WAVEE", "We report weighted averages for velocity estimates.",
                      locks=("Weighted averages", "Velocity Estimates"), max_internal=0)
        self.assertFalse(generate(req).candidates)
        relaxed = replace(req, max_internal=1, banned=("of",))
        self.assertEqual(generate(relaxed).candidates[0].phrase, "Weighted averages for Velocity Estimates")

    def test_rejections_scoped_to_a_different_target_or_group(self):
        for extra in (
            "We do not use aperture photometry to study detector noise.",
            "Another team did not use aperture photometry for eclipsing binaries.",
        ):
            req = Request("APEB", "We use aperture photometry to monitor eclipsing binaries. " + extra,
                          locks=LOCKS, max_internal=0)
            self.assertTrue(generate(req).candidates)

    def test_preserve_supplied_phenomena_and_sources(self):
        for target, first, link, last in (
            ("GLGC", "Gravitational Lensing", "by", "Galaxy Clusters"),
            ("NOGS", "Neutrino Observations", "from", "Galactic Sources"),
        ):
            title = f"{first} {link} {last}"
            req = Request(target, title.lower() + ".", locks=(first, last), max_internal=0)
            self.assertEqual(generate(req).candidates[0].phrase, title)

    def test_preserve_quoted_title_and_definite_article(self):
        for description in ("Gravitational lensing by the galaxy clusters.", "“Gravitational lensing by galaxy clusters”"):
            req = Request("GLGC", description, locks=("Gravitational Lensing", "Galaxy Clusters"), max_internal=0)
            self.assertTrue(generate(req).candidates)

    def test_preserve_single_lock_names_with_compound_subjects(self):
        for target, subject, brief in (
            ("WABS", "Barnard's Star", "We measure the rotational periods of Barnard's star using wavelet analysis."),
            ("WASP", "Stellar Pulsations", "Use wavelet analysis to follow changes in the amplitude "
             "and frequency of stellar pulsations across four years of space photometry of red giants."),
        ):
            req = Request(target, brief, locks=("Wavelet Analysis", subject), max_internal=0)
            self.assertEqual(generate(req).candidates[0].phrase, f"Wavelet Analysis of {subject}")

    def test_other_locks_still_use_the_general_search(self):
        req = Request("FRIDAY", "A Python package that fits parametric models directly to radio "
                      "interferometric visibilities using automatic differentiation.",
                      locks=("Radio Interferometric Data", "Autodiff"), max_internal=1)
        self.assertTrue(generate(req).candidates)
