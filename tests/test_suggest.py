"""Tests for the offline, description-grounded name generator."""

import unittest

from backronym import generate
from backronym.suggest import propose
from backronym.types import Request


RADIO_PROJECT = (
    "A Python package that fits parametric models to radio interferometric "
    "visibilities using automatic differentiation."
)


class SuggestTests(unittest.TestCase):
    def test_radio_fitting_and_analysis_use_locked_topic(self):
        drafts = propose(Request("FRIDAY", RADIO_PROJECT, ("Radio Interferometric Data",)))

        self.assertEqual(drafts[0], "Fitting Radio Interferometric Data with Autodiff in Python")
        self.assertIn("Framework for Radio Interferometric Data Analysis in Python", drafts[:5])
        self.assertLessEqual(len(drafts), 80)
        self.assertEqual(len(drafts), len(set(drafts)))

    def test_known_method_can_be_locked_with_original_case(self):
        drafts = propose(Request(
            "FRIDAY", RADIO_PROJECT, ("Radio Interferometric Data", "autodiff")
        ))

        self.assertEqual(drafts[0], "Fitting Radio Interferometric Data with autodiff in Python")

    def test_rejected_word_does_not_fill_shortlist(self):
        drafts = propose(Request(
            "FRIDAY", RADIO_PROJECT, ("Radio Interferometric Data",), ("autodiff",)
        ))

        self.assertIn("Framework for Radio Interferometric Data Analysis in Python", drafts)
        self.assertTrue(all("autodiff" not in draft.casefold().split() for draft in drafts))

    def test_search_uses_location_and_supported_abbreviation(self):
        request = Request("FRIDAY", "A search for faint rings in disks around young stellar objects")

        self.assertEqual(propose(request)[0], "Faint Ring Identification in Disks Around YSOs")

    def test_unlisted_topic_can_come_from_description(self):
        request = Request(
            "MESA", "A project mapping exoplanet spectral absorption in transit observations",
            max_internal=0,
        )

        self.assertEqual(propose(request)[0], "Mapping Exoplanet Spectral Absorption")

    def test_known_method_and_science_topic_compose(self):
        request = Request(
            "BEAR",
            "A tool for retrieving exoplanet atmospheres from transmission spectra "
            "using Bayesian inference",
            max_internal=0,
        )

        self.assertEqual(propose(request)[0], "Bayesian Exoplanet Atmosphere Retrieval")

    def test_preserves_a_brief_that_already_spells_target(self):
        request = Request("STAR", "Survey of transients and active regions", max_internal=0)

        self.assertEqual(propose(request)[0], "Survey of Transients and Active Regions")

    def test_preserves_nested_science_phrase_in_brief(self):
        request = Request(
            "FITS", "A Python pipeline for Fourier imaging of time series", max_internal=0,
        )

        self.assertEqual(propose(request)[0], "Fourier Imaging of Time Series")

    def test_no_drafts_if_missing_letters(self):
        request = Request("QQZ", "Mapping nearby dwarf galaxies")

        self.assertEqual(propose(request), [])

    def test_action_can_take_locked_method_as_its_complement(self):
        result = generate(Request(
            "DUST", "Deblend far-infrared emission from overlapping dust sources by "
            "fitting spectral templates to multiband images.",
            locks=("Spectral Templates",), max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Deblending Using Spectral Templates")

    def test_method_object_can_come_from_unlisted_topic(self):
        result = generate(Request(
            "MUGP", "A project to measure halo sizes by fitting Gaussian profiles.",
            max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Measuring Using Gaussian Profiles")

    def test_field_can_qualify_its_associated_scientific_quantity(self):
        result = generate(Request(
            "LENS", "Estimate ellipticities for strong gravitational lensing in noisy images.",
            locks=("Noisy Shapes",), max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Lensing Ellipticities with Noisy Shapes")

    def test_activity_stays_with_its_own_subject(self):
        request = Request(
            "ORBIT", "Fit optical light curves of eclipsing binaries to estimate orbital "
            "inclination and propagate photometric uncertainties.",
            locks=("Binary Inclinations",), max_internal=2,
        )

        drafts = propose(request)

        self.assertTrue(drafts)
        for draft in drafts:
            self.assertNotIn("orbital inclination", draft.casefold())
            self.assertNotIn("light curve estimates", draft.casefold())

    def test_negated_method_does_not_qualify_a_topic(self):
        for exclusion in (". It does not use Bayesian inference.", " without Bayesian inference."):
            with self.subTest(exclusion=exclusion):
                result = generate(Request(
                    "BEAR", "A tool for retrieving exoplanet atmospheres" + exclusion,
                    max_internal=0,
                ))

                self.assertFalse(result.candidates)

    def test_preserves_language_punctuation(self):
        for language in ("C++", "C#"):
            with self.subTest(language=language):
                title = f"{language} Pulsar Reconstruction"
                result = generate(Request("CPR", title, max_internal=0))

                self.assertEqual(result.candidates[0].phrase, title)


if __name__ == "__main__":
    unittest.main()
