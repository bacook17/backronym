"""Small, synthetic decoding problems with no model or network."""

from itertools import combinations, product
from math import exp, log
import random
import unittest
from unittest.mock import patch

from backronym import Request
from backronym._guided import Lexicon, State, _log_probabilities, _matches, advance, generate, search
from backronym.align import align


class Tokens:
    """Several words can share a token. A leading space changes tokenization."""

    def __init__(self):
        self.ids = {"END": 0}

    def tokenize(self, raw, **kwargs):
        term = raw.decode("ascii")
        parts = [term] if len(term) < 6 else [term[:4], term[4:]]
        return [self.ids.setdefault(part, len(self.ids)) for part in parts]

    def n_ctx(self):
        return 512


class FakeRunner:
    """A tiny next-token distribution on known prefixes."""

    def __init__(self, tokenizer, examples):
        self.next_token = {}
        self.vocab = tokenizer.ids
        for text, logits in examples:
            path = ()
            for i, word in enumerate(text.split()):
                for token in tokenizer.tokenize(((" " if i else "") + word).encode()):
                    self.next_token.setdefault(path, {})[token] = logits[i]
                    path += (token,)
            self.next_token.setdefault(path, {})[0] = logits[-1]

    def begin(self, prompt):
        self.history = [()]
        return self.scores()

    def step(self, edges):
        self.history = [self.history[i] + (token,) for i, token in edges]
        return self.scores()

    def scores(self):
        return [[self.next_token.get(path, {}).get(i, -40.) for i in range(len(self.vocab))]
                for path in self.history]


def run(target, words, examples, *, cap=0, width=8, limit=14):
    def normalize(row):
        norm = log(sum(exp(v) for v in row))
        return lambda token: row[token] - norm

    tokens = Tokens()
    lexicon = Lexicon(tokens, Request(target, "Synthetic project", max_internal=cap), words)
    with patch("backronym._guided._log_probabilities", normalize):
        return search(FakeRunner(tokens, examples), [1], lexicon, 0, width, limit)


class GuidedNames(unittest.TestCase):
    def test_alternatives_can_beat_the_best_first_word(self):
        # Alpha looks better than Apple initially, but only if Rock can follow it.
        # Normalizing after the spelling mask would hide the bad ending.
        names = run("AC", ["Alpha", "Apple", "Core", "Rock"], [
            ("Alpha Core", [2, -9, 1]), ("Alpha Rock", [2, 0, 1]), ("Apple Core", [1, 2, 1]),
        ])
        self.assertEqual(names[0], "Apple Core")

    def test_skipped_word_connector_and_multi_token_suffix(self):
        names = run("CS", ["Clouds", "Cold", "of", "Young", "Stars"],
                    [("Clouds of Young Stars", [2, 2, 2, 2, 2])])
        self.assertEqual(names[0], "Clouds of Young Stars")

    def test_end_token_is_scored_and_a_modifier_can_get_its_noun(self):
        names = run("CY", ["Clouds", "of", "Young", "Stars"],
                    [("Clouds of Young", [2, 2, 2, -5]), ("Clouds of Young Stars", [2, 2, 2, 1, 2])])
        self.assertEqual(names[0], "Clouds of Young Stars")

    def test_case_variants_do_not_crowd_out_other_completions(self):
        names = run("AB", ["ALFA", "Alfa", "BRAVO", "Bravo", "Brisk"], [
            ("ALFA BRAVO", [3, 3, 3]), ("Alfa Bravo", [2, 2, 3]), ("ALFA Brisk", [3, 1, 3]),
        ])
        self.assertEqual(len(names), len({n.casefold() for n in names}))
        self.assertTrue(any("Brisk" in name for name in names))

    def test_empty_unfinished_and_unspellable(self):
        self.assertEqual(run("AB", [], []), [])
        self.assertEqual(run("AB", ["Apple", "Bees"], [("Apple Bees", [1, 2, 2])], limit=1), [])
        self.assertEqual(run("XC", ["Axis", "Cloud"], [], cap=1), [])
        self.assertEqual(run("AX", ["Axis"], [], cap=0), [])
        self.assertEqual(run("AX", ["Axis"], [], cap=1), ["Axis"])
        self.assertEqual(run("AXI", ["Axis"], [], cap=2), ["Axis"])

    def test_ambiguous_prefixes_and_skips(self):
        self.assertEqual(advance((State(0),), "Clouds", "CLO", 1, 1), (State(1), State(2, 1)))
        self.assertIn(State(1, 0, 1), advance((State(1),), "Red", "CS", 1, 1))
        self.assertNotIn(State(1, 0, 2), advance((State(1, 0, 1),), "Red", "CS", 1, 1))
        self.assertIn(State(1), advance((State(1),), "of", "CS", 0, 1))

    def test_early_letters_match_brute_force(self):
        for word in ("Abba", "Aab", "Xba", "Baaaaa", "Ba"):
            for chars in product("AB", repeat=3):
                target = "".join(chars)
                for i, cap in product(range(3), range(3)):
                    expected = {}
                    for n in range(1, 4 - i):
                        for offsets in combinations(range(min(len(word), 5)), n):
                            if i == 0 and offsets[0] != 0:
                                continue
                            cost = sum(pos != 0 for pos in offsets)
                            letters = "".join(word[pos] for pos in offsets).upper()
                            if cost <= cap and letters == target[i:i+n]:
                                expected[n] = min(expected.get(n, cap), cost)
                    self.assertEqual(dict(_matches(word, target, i, cap)), expected)

    def test_generated_phrases_obey_shared_validation(self):
        words = ["Stars", "Solar", "Search", "Suns", "of", "and", "Asteroid", "Asteroids", "Sudden"]
        rng = random.Random(14)
        for target, cap in product(("SA", "AS", "ASA", "SSN", "AAA", "SS", "SAS"), (0, 1, 2, None)):
            examples = [(" ".join(rng.sample(words, 4)), [1] * 5) for _ in range(8)]
            results = run(target, words, examples, cap=cap)
            self.assertLessEqual(len(results), 3)
            self.assertEqual(len(results), len(set(results)))
            for name in results:
                self.assertTrue(align(target, name, cap, allow_skips=True), name)

    def test_malformed_word_and_context_exhaustion(self):
        req = Request("AB", "Synthetic project")
        with self.assertRaises(ValueError):
            Lexicon(Tokens(), req, ["A\nB"])
        with self.assertRaises(ValueError):
            Lexicon(Tokens(), Request("A|B", "Mock input"), [])
        tokens = Tokens()
        tokens.n_ctx = lambda: 4
        tokens.tokenize = lambda *a, **kw: [0]
        with self.assertRaisesRegex(ValueError, "Shorten"):
            generate(tokens, req, ["Alpha"], "Prompt")

    def test_numeric_normalization(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Numeric normalization requires the optional local-v2 extra.")
        row = np.array([1000., 1001., 1003.])
        probabilities = _log_probabilities(row)
        self.assertAlmostEqual(sum(exp(probabilities(i)) for i in range(3)), 1)
        for value in (float("nan"), float("inf"), -float("inf")):
            with self.assertRaises(ValueError):
                _log_probabilities(np.array([value]))
        with self.assertRaises(ValueError):
            _log_probabilities(np.array([3e38, -3e38], dtype=np.float32))
