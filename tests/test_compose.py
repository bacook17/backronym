"""Compose titles from short model-extracted phrases under the real spelling rules."""

import unittest

from backronym import Request
from backronym.compose import compose
from backronym.engine import rank_drafts


TRACE = "Track the rapid color evolution of gamma-ray burst afterglows during their first ten minutes."
TRACE_TERMS = {"actions": ["Track"], "subjects": ["gamma-ray burst afterglows"]}
BOLD = (
    "Take optical spectra of H II regions and bin their line diagnostics by galactocentric radius. "
    "This analysis does not use Bayesian modeling."
)
BOLD_TERMS = {
    "actions": ["Take", "Use"],
    "subjects": ["optical spectra", "H II regions", "line diagnostics", "galactocentric radius"],
    "methods": ["bin", "Bayesian modeling"],
}


class ComposeTests(unittest.TestCase):
    def test_genitive_moves_referent_before_quantity_and_keeps_modifier(self):
        request = Request("TRACE", TRACE, locks=("Color Evolution",), max_internal=0)
        result = rank_drafts(request, compose(request, TRACE_TERMS))

        self.assertEqual(result.candidates[0].phrase, "Tracking Rapid Afterglow Color Evolution")
        self.assertEqual(result.candidates[0].internal, 0)

    def test_misclassified_verb_can_be_grounded_by_its_clause(self):
        request = Request("BOLD", BOLD, locks=("Line Diagnostics",), max_internal=0)

        self.assertEqual(compose(request, BOLD_TERMS), ["Binning Optical Line Diagnostics"])

    def test_product_and_observed_site_supply_action_and_modifier(self):
        request = Request(
            "MIST", "Use infrared images of interstellar dust clouds to make maps of the "
            "temperatures of silicate grains.", locks=("Silicate Temperatures",), max_internal=0,
        )
        terms = {"actions": ["make"], "subjects": ["interstellar dust clouds", "silicate grains"]}

        self.assertEqual(compose(request, terms), ["Mapping Interstellar Silicate Temperatures"])

    def test_extracted_method_from_purpose_construct(self):
        request = Request(
            "MSAVS", "Use violet spectra from the archive to measure stellar abundances.",
            locks=("Stellar Abundances",), max_internal=0,
        )
        terms = {"actions": ["measure"], "subjects": ["stellar abundances"], "methods": ["violet spectra"]}

        self.assertEqual(compose(request, terms), ["Measuring Stellar Abundances with Violet Spectra"])

    def test_does_not_use_negated_method(self):
        request = Request(
            "BLDBM", "Bin line diagnostics without Bayesian modeling.",
            locks=("Line Diagnostics",), max_internal=0,
        )
        terms = {"actions": ["bin"], "subjects": ["line diagnostics"], "methods": ["Bayesian modeling"]}

        self.assertEqual(compose(request, terms), [])

    def test_does_not_attach_unrelated_observing_band(self):
        for description in (
            "Take optical spectra of H II regions. Then bin line diagnostics from another survey.",
            "Take spectra of H II regions and bin their line diagnostics by galactocentric radius.",
        ):
            with self.subTest(description=description):
                request = Request("BOLD", description, locks=("Line Diagnostics",), max_internal=0)

                self.assertEqual(compose(request, BOLD_TERMS), [])

    def test_misclassified_noun_is_not_an_action(self):
        request = Request(
            "BLD", "Use a fixed bin to store line diagnostics.",
            locks=("Line Diagnostics",), max_internal=0,
        )

        self.assertEqual(compose(request, BOLD_TERMS), [])

    def test_normal_constraints_apply_to_composed_names(self):
        for target, banned in (("TRACE", ("Rapid Afterglow",)), ("TRACK", ())):
            with self.subTest(target=target, banned=banned):
                request = Request(target, TRACE, locks=("Color Evolution",), banned=banned, max_internal=0)

                self.assertEqual(compose(request, TRACE_TERMS), [])


if __name__ == "__main__":
    unittest.main()
