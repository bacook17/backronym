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


class TinyAdapter(unittest.TestCase):
    def test_save_reload_and_paired_scoring(self):
        """Run the pilot end to end with a tiny random model when pilot extras are installed."""
        try:
            import torch
            import peft
            import transformers
        except ImportError:
            self.skipTest("Optional pilot dependencies are not installed.")
        from contextlib import redirect_stdout
        from io import StringIO

        with tempfile.TemporaryDirectory() as folder, torch.random.fork_rng(devices=[]):
            root = Path(folder)
            torch.manual_seed(7)
            previous_threads = torch.get_num_threads()
            self.addCleanup(torch.set_num_threads, previous_threads)
            config = transformers.Qwen3Config(
                vocab_size=32, hidden_size=16, intermediate_size=24, num_attention_heads=2,
                num_key_value_heads=1, head_dim=8, num_hidden_layers=28, tie_word_embeddings=True,
                bos_token_id=1, eos_token_id=2)
            transformers.Qwen3ForCausalLM(config).save_pretrained(root)
            corpus = Mock(report={})
            corpus.validation_texts.return_value = ["284"] * 82 + ["350"]
            tokenizer = Mock()
            tokenizer.encode.side_effect = lambda n, **kwargs: [1, 2, 3, 4] * (int(n) // 4) + [5] * (int(n) % 4)
            output = root / "results"
            with patch.object(v2_pilot, "verify_snapshot"), \
                    patch.object(v2_pilot, "ReviewedProse", return_value=corpus), \
                    patch.object(v2_pilot, "select_training", return_value=["326"] * 18 + ["336"]), \
                    patch.object(transformers.AutoTokenizer, "from_pretrained", return_value=tokenizer), \
                    patch.dict("os.environ"), redirect_stdout(StringIO()):
                v2_pilot.run(root, root, output)
            report = json.loads((output / "results.json").read_text())
            self.assertEqual(report["peft"], peft.__version__)
            self.assertEqual(report["training"]["steps"], 19)
            self.assertEqual(report["training"]["tokens"], 6185)
            self.assertEqual(report["base"]["tokens"], 23555)
            self.assertEqual(report["adapted"]["tokens"], 23555)
            self.assertEqual(len((output / "losses.jsonl").read_text().splitlines()), 83)
            self.assertEqual(report["adapter_sha256"],
                             v2_pilot.fingerprint(output / "adapter" / "adapter_model.safetensors"))
