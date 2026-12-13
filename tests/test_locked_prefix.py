"""Strict generation can complete a locked scientific quantity from its context."""

import unittest

from backronym import Request, generate


MAPPING_BRIEF = (
    "Use infrared images of interstellar dust clouds to make maps of the temperatures "
    "of silicate grains."
)


class LockedPrefixTests(unittest.TestCase):
    def test_completes_locked_quantity_using_observed_site(self):
        result = generate(Request(
            "MIST", MAPPING_BRIEF, locks=("Silicate Temperatures",), max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Mapping Interstellar Silicate Temperatures")
        self.assertIn(
            "Maps of Interstellar Silicate Temperatures", [c.phrase for c in result.candidates],
        )
        self.assertTrue(all(c.internal == 0 for c in result.candidates))

    def test_connector_initial_and_overlapping_locks(self):
        result = generate(Request(
            "MOIST", MAPPING_BRIEF, locks=("Silicate Temperatures", "Temperatures"), max_internal=0,
        ))

        candidate = result.candidates[0]
        self.assertEqual(candidate.phrase, "Maps of Interstellar Silicate Temperatures")
        self.assertEqual("MOIST", "".join(candidate.phrase[i].upper() for i in candidate.positions))

    def test_other_activity_can_use_an_explicit_location(self):
        result = generate(Request(
            "SEDD", "Survey the densities of dust clouds in extragalactic regions.",
            locks=("Dust Densities",), max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Surveying Extragalactic Dust Densities")

    def test_quantities_can_keep_their_referent_modifier(self):
        result = generate(Request(
            "MIST", "Map the temperatures of interstellar silicate grains.",
            locks=("Silicate Temperatures",), max_internal=0,
        ))

        self.assertEqual(result.candidates[0].phrase, "Mapping Interstellar Silicate Temperatures")

    def test_does_not_promote_incidental_or_negated_words(self):
        descriptions = (
            "Use infrared images to make maps of the temperatures of silicate grains.",
            "Use images of interstellar dust clouds to make maps of the temperatures "
            "of silicate grain detectors.",
            "Use images of interstellar dust clouds to make maps of the temperatures "
            "of silicate grains in the laboratory.",
            "Use images of interstellar dust clouds. Make maps of the temperatures of silicate grains.",
            "Avoid using images of interstellar dust clouds to make maps of the temperatures "
            "of silicate grains.",
            "Use images of interstellar dust clouds without making maps of the temperatures "
            "of silicate grains.",
        )
        for description in descriptions:
            with self.subTest(description=description):
                result = generate(Request(
                    "MIST", description, locks=("Silicate Temperatures",), max_internal=0,
                ))

                self.assertFalse(result.candidates)

    def test_respects_excluded_terms(self):
        result = generate(Request(
            "MIST", MAPPING_BRIEF, locks=("Silicate Temperatures",),
            banned=("Interstellar",), max_internal=0,
        ))

        self.assertFalse(result.candidates)


if __name__ == "__main__":
    unittest.main()
