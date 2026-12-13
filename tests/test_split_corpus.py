import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
TOOLS = REPO / "tools"


def write_jsonl(path, records):
    path.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class CorpusSplitTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.input = Path(temporary.name) / "prepared"
        self.output = Path(temporary.name) / "split"

    def split(self, *args, output=None):
        return subprocess.run(
            [sys.executable, str(TOOLS / "split_corpus.py"), str(self.input), str(output or self.output), *args],
            capture_output=True, text=True, check=False,
        )

    def write_prepared(self, rows):
        self.input.mkdir(exist_ok=True)
        write_jsonl(self.input / "train.jsonl", ({"text": text} for _, text in rows))
        write_jsonl(self.input / "provenance.jsonl", (
            {
                "source": source,
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "train_line": line,
                "input_line": line * 2,
                "license": "CC-BY-4.0",
                "license_url": "https://creativecommons.org/licenses/by/4.0/",
                "title": "Example project",
                "attribution": "Sample Observatory, 2026",
                "authors": ["P. Example"],
            }
            for line, (source, text) in enumerate(rows, 1)
        ))

    def check_outputs(self, result, output=None):
        output = output or self.output
        self.assertEqual(result.returncode, 0, result.stderr)
        metrics = json.loads((output / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual(metrics, json.loads(result.stdout))
        original = list(zip(
            read_jsonl(self.input / "train.jsonl"),
            read_jsonl(self.input / "provenance.jsonl"),
        ))
        membership = {}
        seen = []
        for split in ("train", "validation"):
            passages = read_jsonl(output / f"{split}.jsonl")
            provenance = read_jsonl(output / f"{split}.provenance.jsonl")
            self.assertEqual(len(passages), len(provenance))
            self.assertEqual(metrics[split]["rows"], len(passages))
            self.assertEqual(metrics[split]["words"], sum(len(row["text"].split()) for row in passages))
            for split_line, (passage, credit) in enumerate(zip(passages, provenance), 1):
                self.assertEqual(credit.pop("split_line"), split_line)
                original_line = credit["train_line"]
                self.assertEqual((passage, credit), original[original_line - 1])
                membership[(credit["source"], credit["sha256"])] = split
                seen.append(original_line)
        self.assertEqual(sorted(seen), list(range(1, len(original) + 1)))
        self.assertEqual(metrics["input_rows"], len(original))
        return membership, metrics

    def test_splits_output_from_the_prepare_tool(self):
        result = subprocess.run(
            [sys.executable, str(TOOLS / "prepare_corpus.py"),
             str(REPO / "examples" / "abstracts.jsonl"), str(self.input)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        _, metrics = self.check_outputs(self.split())
        self.assertEqual(metrics["input_rows"], 3)
        self.assertGreater(metrics["train"]["groups"], 0)
        self.assertGreater(metrics["validation"]["groups"], 0)

    def test_groups_revisions_and_duplicate_text_independently_of_input_order(self):
        rows = [
            ("https://arxiv.org/abs/9912.12345v1", "Flux—tracking survey"),
            ("https://arxiv.org/abs/9912.12345v2", "We model stellar orbits."),
            ("https://example.org/alternate", "FLUX tracking, survey!"),
            ("https://example.org/mirror", "We model stellar orbits."),
            ("https://example.org/calibration", "New calibrations are available."),
            ("https://example.org/noise", "Noise decreases with exposure time."),
        ]
        self.write_prepared(rows)
        membership, metrics = self.check_outputs(self.split("--validation-fraction", "0.000001"))
        linked_sources = {source for source, _ in rows[:4]}
        linked_splits = {split for (source, _), split in membership.items() if source in linked_sources}
        self.assertEqual(len(linked_splits), 1)
        self.assertEqual(metrics["train"]["groups"], 2)
        self.assertEqual(metrics["validation"]["groups"], 1)
        self.assertEqual(metrics["train"]["sources"] + metrics["validation"]["sources"], 5)

        second = self.output.with_name("reordered")
        self.write_prepared(list(reversed(rows)))
        reordered, second_metrics = self.check_outputs(
            self.split("--validation-fraction", "0.000001", output=second), second,
        )
        self.assertEqual(reordered, membership)
        self.assertEqual(second_metrics, metrics)

    def test_single_group_stays_in_training(self):
        self.write_prepared([("https://example.org/source", "Only passage.")])
        _, metrics = self.check_outputs(self.split("--validation-fraction", "0.999999"))
        self.assertEqual(metrics["train"]["rows"], 1)
        self.assertEqual(metrics["validation"]["rows"], 0)

    def test_accepts_an_empty_corpus(self):
        self.write_prepared([])
        _, metrics = self.check_outputs(self.split())
        self.assertEqual(metrics["input_rows"], 0)

    def test_rejects_inconsistent_provenance_without_leaving_output(self):
        rows = [("https://example.org/source", "Only passage.")]
        for key, value, message in (
            ("train_line", True, "train_line"),
            ("sha256", "0" * 64, "mismatched sha256"),
            ("source", "not a source URL", "invalid source"),
            ("license", "CC-BY-NC-4.0", "invalid license"),
            ("license_url", "https://example.invalid/", "invalid license"),
            ("authors", [], "lacks CC BY"),
            (None, None, "line counts differ"),
        ):
            with self.subTest(key=key):
                self.write_prepared(rows)
                path = self.input / "provenance.jsonl"
                credit, = read_jsonl(path)
                write_jsonl(path, [credit | {key: value}] if key else [])
                result = self.split()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.output.exists())

    def test_rejects_ambiguous_or_nonstandard_json(self):
        for raw in (b'{"text":"A","text":"B"}\n', b'{"text":"A","score":NaN}\n', b"\xff\n"):
            with self.subTest(raw=raw):
                self.write_prepared([("https://example.org/source", "Only passage.")])
                (self.input / "train.jsonl").write_bytes(raw)
                result = self.split()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("train.jsonl line 1", result.stderr)
                self.assertFalse(self.output.exists())

    def test_rejects_invalid_fraction_and_keeps_existing_destination(self):
        self.write_prepared([])
        result = self.split("--validation-fraction", "nan")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("between 0 and 1", result.stderr)
        self.assertFalse(self.output.exists())

        self.output.mkdir()
        existing = self.output / "train.jsonl"
        existing.write_text("previous data\n", encoding="utf-8")
        result = self.split()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(existing.read_text(encoding="utf-8"), "previous data\n")
        self.assertEqual(list(self.output.iterdir()), [existing])
