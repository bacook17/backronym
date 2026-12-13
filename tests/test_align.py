import unittest

from backronym.align import align, matches_constraints
from backronym.types import Alignment


class AlignTests(unittest.TestCase):
    def test_friday_examples_spell_target_at_original_offsets(self):
        phrases = (
            "Fitting Radio Interferometric Data with Autodiff in Python",
            "Framework for Radio Interferometric Data Analysis in Python",
        )
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                alignment = align("friday", phrase, max_internal=1)
                self.assertIsNotNone(alignment)
                self.assertEqual("FRIDAY", "".join(phrase[i] for i in alignment.positions).upper())
                self.assertEqual(phrase.index("Python") + 1, alignment.positions[-1])
                self.assertEqual(1, alignment.internal)
                self.assertIsNone(align("FRIDAY", phrase, max_internal=0))

    def test_initials_follow_whitespace_and_hyphen_boundaries(self):
        self.assertEqual(Alignment((2, 7, 12), 0, 0), align("ASK", "  all--Sky\t Kites", 0))

    def test_initials_can_skip_connectors_and_use_them_when_needed(self):
        phrase = "Analysis of Transients"
        self.assertEqual(Alignment((0, 12), 0, 0), align("AT", phrase, 0))
        self.assertEqual(Alignment((0, 9, 12), 0, 0), align("AOT", phrase, 0))
        self.assertEqual(Alignment((0, 9, 16), 0, 0), align("ATD", "Alpha to Target Data", 0))

    def test_initials_cannot_skip_internal_or_trailing_content_words(self):
        for phrase in ("Analysis Faint Transients", "Analysis Transients Survey"):
            with self.subTest(phrase=phrase):
                self.assertIsNone(align("AT", phrase, 0))
                alignment = align("AT", phrase, 1)
                self.assertIsNotNone(alignment)
                self.assertEqual(0, alignment.internal)
                self.assertGreater(alignment.cost, 0)

    def test_first_letter_must_start_first_word(self):
        self.assertIsNone(align("AT", "Deep Analysis of Transients"))
        self.assertIsNone(align("AT", "Radio Transients"))

    def test_budget_can_change_the_optimal_path(self):
        phrase = "Apples Abound Bc"
        one_internal = align("ABC", phrase, 1)
        two_internals = align("ABC", phrase, 2)
        self.assertEqual((0, 14, 15), one_internal.positions)
        self.assertEqual((0, 8, 15), two_internals.positions)
        self.assertEqual(2, two_internals.internal)
        self.assertLess(two_internals.cost, one_internal.cost)
        self.assertEqual(two_internals, align("ABC", phrase))

    def test_adjacent_cluster_wins_over_earlier_scattered_letters(self):
        self.assertEqual(Alignment((0, 4, 5), 2, 16), align("ABC", "AxbxBC"))

    def test_tied_paths_favor_earliest_offsets(self):
        self.assertEqual(Alignment((0, 6), 0, 30), align("AB", "Alpha Beta Bloom"))

    def test_rejects_invalid_targets_and_empty_phrases(self):
        for target in ("", "A", "AB3", " AB", "ÅB", "A" * 17):
            with self.subTest(target=target):
                self.assertIsNone(align(target, "Alpha Beta"))
        self.assertIsNone(align("AB", "?!"))
        self.assertIsNone(align("AB", "Alpha Beta", -1))

    def test_repeated_letters_on_long_phrases(self):
        phrase = "a" * 200
        self.assertEqual(Alignment(tuple(range(16)), 15, 60), align("A" * 16, phrase))
        self.assertIsNone(align("A" * 16, phrase, 14))


class ConstraintTests(unittest.TestCase):
    def test_locks_and_bans_fold_case_and_whitespace(self):
        phrase = "Fitting RADIO\tinterferometric\nDATA with Autodiff"
        self.assertTrue(
            matches_constraints(phrase, (" Radio Interferometric   Data ", "autodiff"), ())
        )
        self.assertFalse(matches_constraints(phrase, ("Radio Data",), ()))
        self.assertFalse(matches_constraints(phrase, (), ("data WITH autodiff",)))

    def test_constraints_respect_word_boundaries_and_punctuation(self):
        phrase = "Catalogue of (Radio)-bright Stars and Star's Spectrum"
        self.assertTrue(
            matches_constraints(phrase, ("radio", "(Radio)-bright Stars"), ("log", "star"))
        )
        self.assertFalse(matches_constraints("Crossmatching Catalogue", ("matching",), ()))
        self.assertFalse(matches_constraints("Radio, Data", ("Radio Data",), ()))
        self.assertTrue(matches_constraints("Radio-Data", ("radio-data",), ("radio data",)))


if __name__ == "__main__":
    unittest.main()
