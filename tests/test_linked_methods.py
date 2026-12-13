"""Check that a technique crosses one sentence boundary only with evidence."""

import unittest

from backronym import Request, generate
from backronym.compose import compose_method


IMAGES = "We resolve thermal hot spots on Io by direct imaging through near-infrared filters."
GOAL = "Our goal with these images is to track volcanic activity from one observing season to the next."
MASERS = "Measure how the rings of silicon monoxide masers around Mira stars expand over a pulsation cycle."
INTERFEROMETRY = "We use radio interferometry to resolve individual maser spots."


class LinkedMethodTests(unittest.TestCase):
    def test_own_observations_are_linked_to_an_explicit_goal(self):
        request = Request("DIVA", f"{IMAGES} {GOAL}", locks=("Volcanic Activity",), max_internal=0)

        names = generate(request).candidates

        self.assertEqual([name.phrase for name in names], ["Direct Imaging of Volcanic Activity"])
        self.assertEqual(names[0].internal, 0)

    def test_technique_refers_to_the_first_target_only(self):
        first = "We use optical spectroscopy to measure atmospheric composition. "
        for second, expected in (
            ("We apply this method to Mars and obtain images of Venus.", ["Optical Spectroscopy of Mars"]),
            ("We apply this method to Venus and obtain images of Mars.", []),
            ("We apply this method to Mars analogues.", []),
            ("Another team applies this method to Mars.", []),
        ):
            with self.subTest(second=second):
                request = Request("OSM", first + second, locks=("Mars",), max_internal=0)
                self.assertEqual(compose_method(request), expected)

    def test_method_applies_to_the_data_of_the_locked_subject(self):
        request = Request(
            "PCAVS", "We measure spectra of variable stars. "
            "We use principal component analysis to analyze these spectra.",
            locks=("Variable Stars",), max_internal=0,
        )

        self.assertEqual(compose_method(request), ["Principal Component Analysis of Variable Stars"])

    def test_feature_and_resolved_parts_share_a_host(self):
        request = Request("RIMS", f"{MASERS} {INTERFEROMETRY}", locks=("Mira Stars",), max_internal=0)

        self.assertEqual(compose_method(request), ["Radio Interferometry of Mira Stars"])

    def test_goal_must_refer_to_adjacent_matching_observations(self):
        for brief in (
            f"{IMAGES} Our goal is to track volcanic activity.",
            f"{IMAGES} Our goal with these spectra is to track volcanic activity.",
            f"{IMAGES} We do not use a separate reference dataset. {GOAL}",
            f"{IMAGES} An earlier study used these images to track volcanic activity.",
            f"{IMAGES} Our goal with these images is to track solar flares and map volcanic activity.",
            f"{IMAGES} {GOAL} We ruled out direct imaging.",
            f"An earlier study resolved thermal hot spots on Io by direct imaging. {GOAL}",
            f"We do not resolve thermal hot spots on Io by direct imaging. {GOAL}",
        ):
            with self.subTest(brief=brief):
                request = Request("DIVA", brief, locks=("Volcanic Activity",), max_internal=0)

                self.assertEqual(compose_method(request), [])

    def test_other_targets_and_third_party_methods_are_excluded(self):
        for second in (
            "We use radio interferometry to resolve individual maser spots in young stellar objects.",
            "We use radio interferometry to resolve individual radio knots.",
            "Another team uses radio interferometry to resolve individual maser spots.",
            "We use radio interferometry only to calibrate the instrument.",
        ):
            with self.subTest(second=second):
                request = Request("RIMS", f"{MASERS} {second}", locks=("Mira Stars",), max_internal=0)

                self.assertEqual(compose_method(request), [])

    def test_nearby_objects_and_alternative_hosts_are_not_targets(self):
        for target, lock, brief in (
            ("DIVA", "Volcanic Activity", "We resolve hot spots on Io by direct imaging in a program that "
             "also receives thermal maps of Mars. Our goal with these maps is to track volcanic activity."),
            ("WASP", "Stellar Pulsations", "We use wavelet analysis to study radio galaxy variability from "
             "images acquired alongside our stellar light curves. We use these data to track stellar pulsations."),
            ("PCAVS", "Variable Stars", "We monitor variable stars during runs that also collect spectra "
             "of distant galaxies. We use principal component analysis to analyze these spectra."),
            ("PCAVS", "Variable Stars", "We measure spectra of galaxies in fields surrounding variable stars. "
             "We use principal component analysis to analyze these spectra."),
            ("DIMS", "Mira Stars", "We use direct imaging to resolve sources in a crowded field. "
             "These images allow us to study galaxies behind Mira stars."),
            ("RIMS", "Mira Stars", "Measure masers around Mira stars or red supergiants. " + INTERFEROMETRY),
            ("RIMS", "Mira Stars", "Measure masers around Mira stars and red supergiants. " + INTERFEROMETRY),
        ):
            with self.subTest(brief=brief):
                request = Request(target, brief, locks=(lock,), max_internal=0)
                self.assertFalse(generate(request).candidates)

    def test_ambiguous_hosts_and_excluded_words_prevent_a_title(self):
        brief = "Measure masers around Mira stars and around young stellar objects. " + INTERFEROMETRY
        request = Request("RIMS", brief, locks=("Mira Stars",), max_internal=0)
        self.assertEqual(compose_method(request), [])

        request = Request(
            "RIMS", f"{MASERS} {INTERFEROMETRY}", locks=("Mira Stars",),
            banned=("Radio Interferometry",), max_internal=0,
        )
        self.assertEqual(compose_method(request), [])


if __name__ == "__main__":
    unittest.main()
