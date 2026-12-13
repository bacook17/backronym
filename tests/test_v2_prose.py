"""Exercise the prose reader with fictional passages and a temporary review."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_prose


class ProseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.train = "A private observation of a star. " * 8
        self.held = "A separate observation of a planet. " * 8
        self.review = self.root / "review.json"
        self.snapshot = {"output_sha256": {}, "splits": {}}
        self.write_pair("train", self.train, "2201.12345v1")
        self.write_pair("validation", self.held, "2201.12346v1")
        patched = patch.object(v2_prose, "REVIEW", self.review)
        patched.start()
        self.addCleanup(patched.stop)

    def write_pair(self, split, text, identifier):
        text, credit, _ = v2_prose.passage_from({
            "source": "https://arxiv.org/abs/" + identifier, "text": text,
            "title": "Fictional example", "authors": "B. Example",
            "categories": ["astro-ph.EP"], "license": "CC-BY-4.0",
        }, 40, False)
        number = 1 if split == "train" else 2
        credit.update(split_line=1, train_line=number, input_line=number)
        for suffix, row in ((".jsonl", {"text": text}), (".provenance.jsonl", credit)):
            name = split + suffix
            raw = (json.dumps(row) + "\n").encode()
            (self.root / name).write_bytes(raw)
            self.snapshot["output_sha256"]["candidate3-splits/" + name] = sha256(raw).hexdigest()
        self.snapshot["splits"][split] = {"new_rows": 1, "new_words": len(text.split())}
        self.review.write_text(json.dumps(self.snapshot), encoding="utf-8")

    def test_passages_stay_separate_and_report_contains_no_text(self):
        corpus = v2_prose.ReviewedProse(self.root)
        self.assertEqual(list(corpus.training_texts()), [self.train.strip()])
        self.assertEqual(list(corpus.validation_texts()), [self.held.strip()])
        self.assertEqual(list(corpus.training_texts()), [self.train.strip()])
        self.assertEqual(corpus.report["train"]["licenses"], {"CC-BY-4.0": 1})
        self.assertEqual(corpus.report["validation"]["words"], 48)
        self.assertNotIn("observation", json.dumps(corpus.report))
        self.assertNotIn("Example", json.dumps(corpus.report))

    def test_no_unpinned_inputs_via_cli(self):
        result = subprocess.run(
            [sys.executable, str(TOOLS / "v2_prose.py"), str(self.root)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("reviewed SHA-256", result.stderr)
        self.assertNotIn("observation", result.stderr)
        self.assertFalse(result.stdout)

    def test_all_four_hashes_checked_before_use(self):
        for path in self.root.glob("*.jsonl"):
            with self.subTest(name=path.name):
                old = path.read_bytes()
                path.write_bytes(b" " + old)
                with self.assertRaisesRegex(ValueError, "reviewed SHA-256"):
                    v2_prose.ReviewedProse(self.root)
                path.write_bytes(old)

    def test_no_revised_source_or_punctuation_variant_in_validation(self):
        self.write_pair("validation", self.held, "2201.12345v2")
        with self.assertRaisesRegex(ValueError, "overlap"):
            v2_prose.ReviewedProse(self.root)
        self.write_pair("validation", self.train.upper().replace(".", "!"), "2201.12346v2")
        with self.assertRaisesRegex(ValueError, "overlap"):
            v2_prose.ReviewedProse(self.root)

    def test_requires_credit_and_paired_assignment(self):
        path = self.root / "validation.provenance.jsonl"
        original = json.loads(path.read_bytes())
        for change in ({"authors": ""}, {"license": "other"}, {"split_line": 2}, {"sha256": ""}):
            with self.subTest(change=change):
                path.write_bytes(json.dumps({**original, **change}).encode())
                with self.assertRaisesRegex(ValueError, "Invalid validation"):
                    v2_prose.ReviewedProse(self.root)
        path.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "unpaired"):
            v2_prose.ReviewedProse(self.root)

    def test_replaced_file_fails_before_reading_changed_row(self):
        corpus = v2_prose.ReviewedProse(self.root)
        for suffix in (".jsonl", ".provenance.jsonl"):
            with self.subTest(suffix=suffix):
                path = self.root / ("train" + suffix)
                old = path.read_bytes()
                path.write_bytes((self.root / ("validation" + suffix)).read_bytes())
                with self.assertRaisesRegex(ValueError, "changed"):
                    next(corpus.training_texts())
                path.write_bytes(old)
