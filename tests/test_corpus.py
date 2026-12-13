import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "prepare_corpus.py"
PASSAGE = "A galaxy’s disk rotates around its central region at Ω = 2π/T."
RECORD = {
    "source": "https://example.org/galaxy",
    "license": "CC0-1.0",
    "categories": "astro-ph.GA",
    "text": PASSAGE,
}


class CorpusPreparationTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name)
        self.input = directory / "input.jsonl"
        self.output = directory / "corpus"

    def write_records(self, *rows):
        self.input.write_text(
            "".join(json.dumps(record) + "\n" for record in rows), encoding="utf-8"
        )

    def prepare(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.input), str(self.output), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def read_jsonl(self, name):
        return [
            json.loads(line)
            for line in (self.output / name).read_text(encoding="utf-8").splitlines()
        ]

    def test_prepares_full_passages_with_matching_attribution_and_metrics(self):
        first = {
            "source": "https://example.org/galaxy",
            "license": "http://creativecommons.org/licenses/by/4.0/",
            "title": "Galactic Rotation",
            "authors": ["A. Example", "J. Example"],
            "attribution": "Example Observatory, 2026",
            "categories": "astro-ph.GA astro-ph.CO physics.optics",
            "abstract": " \n" + PASSAGE.replace(" disk ", "\n\t disk  "),
        }
        second = {
            "source": "https://example.org/transit",
            "license": "CC0-1.0",
            "categories": ["astro-ph.EP"],
            "text": "We estimate the orbital period from three transit observations.",
        }
        self.write_records(first, first | {"source": "https://example.org/copy"}, second)
        result = self.prepare("--min-words", "5")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_jsonl("train.jsonl"), [{"text": PASSAGE}, {"text": second["text"]}])
        attribution, second_attribution = self.read_jsonl("provenance.jsonl")
        self.assertEqual(attribution["source"], first["source"])
        self.assertEqual(attribution["authors"], first["authors"])
        self.assertEqual(attribution["attribution"], first["attribution"])
        self.assertEqual(attribution["license_url"], "https://creativecommons.org/licenses/by/4.0/")
        self.assertEqual(attribution["sha256"], hashlib.sha256(PASSAGE.encode("utf-8")).hexdigest())
        self.assertEqual((attribution["train_line"], attribution["input_line"]), (1, 1))
        self.assertEqual((second_attribution["train_line"], second_attribution["input_line"]), (2, 3))
        self.assertNotIn("text", attribution)
        metrics = json.loads((self.output / "metrics.json").read_text(encoding="utf-8"))
        self.assertEqual(metrics, json.loads(result.stdout))
        self.assertEqual(metrics["input_lines"], 3)
        self.assertEqual(metrics["accepted"], 2)
        self.assertEqual(metrics["skipped"], {"duplicate": 1})
        self.assertEqual(metrics["categories"], {"astro-ph.GA": 1, "astro-ph.CO": 1, "astro-ph.EP": 1})
        self.assertEqual(metrics["licenses"], {"CC-BY-4.0": 1, "CC0-1.0": 1})

    def test_filters_ineligible_records_and_reports_reasons(self):
        record = {
            "source": "https://example.org/galaxy",
            "license": "CC0-1.0",
            "categories": "astro-ph.GA",
            "text": PASSAGE,
        }
        self.write_records(
            [],
            record | {"license": "http://arxiv.org/licenses/nonexclusive-distrib/1.0/"},
            record | {"license": ""},
            record | {"license": "CC-BY-4.0"},
            record | {"source": ""},
            record | {"categories": "not.astro-ph.GA"},
            record | {"text": " "},
            record,
        )
        with self.input.open("a", encoding="utf-8") as input_file:
            input_file.write("{\n\n")
        result = self.prepare()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_jsonl("train.jsonl"), [])
        self.assertEqual(json.loads(result.stdout)["skipped"], {
            "invalid_record": 1,
            "unsupported_license": 2,
            "missing_attribution": 2,
            "outside_astronomy": 1,
            "missing_text": 1,
            "too_short": 1,
            "invalid_json": 1,
            "blank_line": 1,
        })

    def test_arxiv_input_uses_versioned_source_and_collapses_revisions(self):
        record = {
            "id": "9912.12345v2",
            "license": "CC-BY-4.0",
            "categories": "astro-ph.GA",
            "title": "Galactic Rotation",
            "authors": "A. Example",
            "abstract": PASSAGE,
        }
        self.write_records(record, record | {"id": "9912.12345v1", "abstract": "Earlier revision."})
        result = self.prepare("--arxiv", "--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_jsonl("train.jsonl"), [{"text": PASSAGE}])
        attribution, = self.read_jsonl("provenance.jsonl")
        self.assertEqual(attribution["source"], "https://arxiv.org/abs/9912.12345v2")
        self.assertEqual(json.loads(result.stdout)["skipped"], {"duplicate": 1})

    def test_filters_fake_subfields_and_accepts_only_recognized_license_urls(self):
        self.write_records(
            RECORD | {"categories": "astro-ph.ZZ astro-ph.gA"},
            RECORD | {"license": "https://creativecommons.org.example.org/publicdomain/zero/1.0/"},
            RECORD | {"license": "https://creativecommons.org/publicdomain/zero/1.0/?copy"},
            RECORD | {
                "license": "https://CreativeCommons.org/publicdomain/zero/1.0/legalcode",
                "categories": "astro-ph.GA astro-ph.ZZ astro-ph astro-ph.GA",
            },
            RECORD | {
                "source": "https://example.org/transit",
                "license": "http://creativecommons.org/licenses/by/4.0/deed.en",
                "authors": "A. Example",
                "title": "Transit",
                "text": "An estimate of an orbital period from three transits.",
            },
        )
        result = self.prepare("--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        metrics = json.loads(result.stdout)
        self.assertEqual(metrics["skipped"], {"outside_astronomy": 1, "unsupported_license": 2})
        self.assertEqual(metrics["categories"], {"astro-ph": 1, "astro-ph.GA": 2})
        self.assertEqual(metrics["licenses"], {"CC-BY-4.0": 1, "CC0-1.0": 1})

    def test_validates_source_and_keeps_distinct_work_queries(self):
        invalid_urls = (
            "https://example.org:abc/galaxy",
            "https://example.org:65536/galaxy",
            "https://example.org:/galaxy",
            "https://bad_host.example/galaxy",
            "https://[::1]suffix/galaxy",
            "https://user@example.org/galaxy",
            "https://example.org/gal\x00axy",
            "https://example.org/gal%axy",
            "https://arxiv.org/search?query=galaxy",
            "https://arxiv.org/abs/2413.1234",
            "https://arxiv.org:81/abs/2412.1234",
        )
        canonical = "https://example.org/work?id=1"
        self.write_records(
            *(RECORD | {"source": url} for url in invalid_urls),
            RECORD | {"source": canonical},
            RECORD | {"source": "HTTPS://EXAMPLE.ORG:443/work?id=1", "text": "A revision."},
            RECORD | {"source": "https://example.org/work?id=2", "text": "Another original work."},
        )
        result = self.prepare("--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([row["source"] for row in self.read_jsonl("provenance.jsonl")],
                         [canonical, "https://example.org/work?id=2"])
        metrics = json.loads(result.stdout)
        self.assertEqual(metrics["skipped"], {"invalid_source": len(invalid_urls), "duplicate": 1})
        self.assertEqual(metrics["duplicate_details"], {"source": 1})

    def test_matches_arxiv_aliases_and_rejects_conflicting_ids(self):
        preferred = "https://export.arxiv.org/pdf/astro-ph/0401234v2.pdf"
        self.write_records(
            RECORD | {"source": preferred, "id": "astro-ph/0401234v1"},
            RECORD | {"source": preferred, "id": "astro-ph/0401235v2"},
            RECORD | {"source": preferred, "id": "astro-ph/0401234"},
            RECORD | {
                "source": "http://www.arxiv.org/abs/astro-ph/0401234v1?view=full",
                "text": "Earlier version.",
            },
            RECORD | {
                "source": "",
                "id": "2412.12345v3",
                "text": "A separate work.",
            },
        )
        result = self.prepare("--min-words", "1", "--arxiv")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([row["source"] for row in self.read_jsonl("provenance.jsonl")],
                         [preferred, "https://arxiv.org/abs/2412.12345v3"])
        self.assertEqual(json.loads(result.stdout)["skipped"], {"invalid_source": 2, "duplicate": 1})

    def test_duplicate_text_also_reserves_the_work_across_revisions(self):
        self.write_records(
            RECORD | {"source": "https://arxiv.org/abs/2501.12345", "id": "2501.12345v2"},
            RECORD | {"source": "https://arxiv.org/abs/2502.12345v1"},
            RECORD | {"source": "https://arxiv.org/abs/2502.12345v2", "text": "Related revision."},
        )
        result = self.prepare("--arxiv", "--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["skipped"], {"duplicate": 2})
        self.assertEqual(self.read_jsonl("provenance.jsonl")[0]["source"], "https://arxiv.org/abs/2501.12345v2")

    def test_reports_duplicate_credit_and_license_differences(self):
        original = RECORD | {"title": "Original title", "authors": ["A. Example"]}
        self.write_records(
            original,
            original | {"authors": "A. Example"},
            original | {
                "source": "https://example.org/mirror",
                "license": "CC-BY-4.0",
                "attribution": "A different credit notice",
            },
            original | {"text": "A later revision.", "authors": "B. Example"},
        )
        result = self.prepare("--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        metrics = json.loads(result.stdout)
        self.assertEqual(metrics["duplicate_details"], {
            "text_and_source": 1,
            "text": 1,
            "source": 1,
            "different_credit": 2,
            "different_license": 1,
        })
        self.assertEqual(metrics["skipped"], {"duplicate": 3})
        provenance, = self.read_jsonl("provenance.jsonl")
        self.assertEqual((provenance["source"], provenance["license"], provenance["authors"]),
                         (original["source"], original["license"], original["authors"]))

    def test_skips_malformed_rows_without_changing_scientific_notation(self):
        text = r"At 100 km s⁻¹, Δλ follows `\(\lambda\,v/c\)` — not a linear flux trend."
        malformed = (
            '{"license":"CC0-1.0","license":"CC-BY-4.0"}',
            '{"unused":NaN}',
            "[" * 2000 + "]" * 1999,
            json.dumps(RECORD | {"attribution": {"notice": "Keep credit"}}),
            json.dumps(RECORD | {"authors": ["A. Example", 2]}),
            json.dumps(RECORD | {"text": "An embedded null\x00."}),
            json.dumps(RECORD | {"text": "An unpaired surrogate \ud800."}),
        )
        self.input.write_text("\n".join((json.dumps(RECORD | {"text": text}), *malformed)) + "\n",
                              encoding="utf-8-sig")
        result = self.prepare("--min-words", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.read_jsonl("train.jsonl"), [{"text": text}])
        self.assertEqual(json.loads(result.stdout)["skipped"], {
            "invalid_json": 3,
            "invalid_attribution": 2,
            "invalid_characters": 1,
            "invalid_unicode": 1,
        })

    def test_refuses_existing_output_and_preserves_its_contents(self):
        self.write_records()
        self.output.mkdir()
        existing = self.output / "train.jsonl"
        existing.write_text("existing\n", encoding="utf-8")
        result = self.prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(existing.read_text(encoding="utf-8"), "existing\n")
        self.assertEqual(list(self.output.iterdir()), [existing])

    def test_cleans_up_partial_output_on_encoding_failure(self):
        self.input.write_bytes(b"\xff")
        result = self.prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("utf-8", result.stderr)
        self.assertFalse(self.output.exists())
