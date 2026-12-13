"""Score individual names without allowing a high score to override a constraint."""

import unittest

from backronym.review import review_batch


LENS = {
    "phrase": "Learning Ellipticities from Noisy Shapes",
    "faithful": True, "precision": 4, "clarity": 4, "flair": 1,
}
FRIDAY = LENS | {"phrase": "Fitting Radio Interferometric Data with Autodiff in Python"}


class ReviewTests(unittest.TestCase):
    def test_preserve_order_and_keep_unverified_names_out_of_ranking(self):
        drafts = [
            {"phrase": "Learning to Estimate Noisy Shapes", "faithful": False},
            LENS,
            {"phrase": "Lensing Estimation with Neural Simulations", "faithful": None},
            {"phrase": "Lensing Estimates from Noisy Shapes"},
        ]
        rows = review_batch({"target": "LENS", "reviews": drafts, "name_weight": 0})["reviews"]
        self.assertEqual([r["phrase"] for r in rows], [d["phrase"] for d in drafts])
        self.assertEqual([r["spelling"] for r in rows], [100] * 4)
        self.assertEqual([r["name"] for r in rows], [None, 90, None, None])
        self.assertEqual([r["overall"] for r in rows], [None, 100, None, None])
        self.assertFalse(rows[1]["issues"])
        self.assertTrue(rows[0]["issues"])
        self.assertTrue(rows[2]["issues"])

    def test_internal_letter_penalty_and_weight(self):
        batch = {"target": "FRIDAY", "reviews": [FRIDAY]}
        row, = review_batch(batch)["reviews"]
        self.assertEqual(row["marked"], "[F]itting [R]adio [I]nterferometric [D]ata with [A]utodiff in P[y]thon")
        self.assertEqual(row["internal"], 1)
        # Entering Python at y costs 4 + 5 + 1, against 30 for six letters.
        self.assertEqual((row["spelling"], row["name"], row["overall"]), (75, 90, 84))
        for weight, expected in ((0, 75), (20, 78), (100, 90)):
            row, = review_batch(batch | {"name_weight": weight})["reviews"]
            self.assertEqual(row["overall"], expected)

    def test_mechanical_gates_even_at_full_name_weight(self):
        batch = {"target": "FRIDAY", "reviews": [FRIDAY], "name_weight": 100}
        for change, spelling in (
            ({"locks": ["Visibilities"]}, 75), ({"banned": ["radio"]}, 75),
            ({"max_internal": 0}, None), ({"target": "DUST"}, None),
        ):
            with self.subTest(change=change):
                row, = review_batch(batch | change)["reviews"]
                self.assertEqual(row["spelling"], spelling)
                self.assertIsNone(row["overall"])
                self.assertTrue(row["issues"])

    def test_invalid_reviews(self):
        batch = {"target": "LENS", "reviews": [LENS]}
        for change in (
            {"reviews": []}, {"reviews": [LENS] * 51}, {"reviews": ["LENS"]},
            {"limit": 1}, {"name_weight": True}, {"name_weight": -1}, {"name_weight": 101},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                review_batch(batch | change)
        for draft in (
            {"phrase": "Lens", "faithful": True}, LENS | {"faithful": 1},
            LENS | {"faithful": False}, LENS | {"precision": False}, LENS | {"clarity": 3.5},
            LENS | {"precision": 5}, LENS | {"clarity": -1}, LENS | {"flair": 3},
            LENS | {"phrase": "  "}, LENS | {"overall": 100},
        ):
            with self.subTest(draft=draft), self.assertRaises(ValueError):
                review_batch(batch | {"reviews": [draft]})
