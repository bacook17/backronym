"""Exercise the pilot's input checks with synthetic texts and snapshot bytes."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_pilot


class TrainingSelection(unittest.TestCase):
    texts = ("Zénith", "Other passage", "Aperture")
    licenses = ("CC0-1.0", "CC-BY-4.0", "CC0-1.0")

    def select(self, texts, licenses):
        corpus = Mock(spec=["training_texts", "validation_texts"])
        corpus.training_texts.return_value = iter(texts)
        corpus.validation_texts.side_effect = AssertionError("Validation must stay held out")
        with tempfile.TemporaryDirectory() as directory:
            credits = Path(directory) / "train.provenance.jsonl"
            with credits.open("w", encoding="utf-8") as output:
                for text, license_id in zip(self.texts, licenses, strict=True):
                    record = {"license": license_id, "sha256": sha256(text.encode("utf-8")).hexdigest()}
                    print(json.dumps(record), file=output)
            return v2_pilot.select_training(corpus, credits)

    def test_only_cc0_in_training_order(self):
        self.assertEqual(self.select(self.texts, self.licenses), ["Zénith", "Aperture"])

    def test_unpaired_credit_or_text(self):
        for texts in (self.texts[:-1], self.texts + ("Extra",)):
            with self.subTest(texts=texts), self.assertRaises(ValueError):
                self.select(texts, self.licenses)

    def test_digest_drift_even_on_excluded_rows(self):
        for index in range(len(self.texts)):
            texts = list(self.texts)
            texts[index] += "!"
            with self.subTest(index=index), self.assertRaises(ValueError):
                self.select(texts, self.licenses)

    def test_no_eligible_rows(self):
        with self.assertRaises(ValueError):
            self.select(self.texts, ("CC-BY-4.0",) * len(self.texts))


class SnapshotVerification(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.directory = Path(root.name)
        files = {"config.json": b"{}", "weights.bin": b"\xff\x00"}
        for name, data in files.items():
            (self.directory / name).write_bytes(data)
        manifest = {name: sha256(data).hexdigest() for name, data in files.items()}
        patched = patch.object(v2_pilot, "FILES", manifest)
        patched.start()
        self.addCleanup(patched.stop)

    def test_exact_snapshot(self):
        v2_pilot.verify_snapshot(self.directory)

    def test_missing_file(self):
        (self.directory / "config.json").unlink()
        with self.assertRaises(ValueError):
            v2_pilot.verify_snapshot(self.directory)

    def test_modified_bytes_with_same_length(self):
        (self.directory / "weights.bin").write_bytes(b"\xff\x01")
        with self.assertRaises(ValueError):
            v2_pilot.verify_snapshot(self.directory)

    def test_unlisted_file(self):
        (self.directory / "extra.py").touch()
        with self.assertRaises(ValueError):
            v2_pilot.verify_snapshot(self.directory)

    def test_unlisted_directory(self):
        (self.directory / ".cache").mkdir()
        with self.assertRaises(ValueError):
            v2_pilot.verify_snapshot(self.directory)
