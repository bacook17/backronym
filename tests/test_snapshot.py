"""Exercise Cornell snapshot selection on tiny fictional metadata records."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "select_arxiv.py"
MEMBER = "arxiv-metadata-oai-snapshot.json"
ROW = {
    "id": "2501.01234",
    "title": "Mock sky maps",
    "categories": "physics.optics astro-ph.IM",
    "authors": "A. Example, B. Fiction",
    "versions": [{"version": "v10"}, {"version": "v2"}],
    "comments": "Includes material credited to Example Observatory.",
    "license": "http://creativecommons.org/licenses/by/4.0/",
    "abstract": "A fictional measurement of Ω in 21 cm observations.",
}


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.archive = self.root / "sample.zip"
        self.output = self.root / "out.jsonl"

    def write(self, *rows, member=MEMBER):
        with ZipFile(self.archive, "w") as archive:
            archive.writestr(member, "".join(
                (row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows
            ))

    def select(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.archive), str(self.output), *args],
                              capture_output=True, text=True)

    def test_versioned_abstract_and_credit_survive_preparation(self):
        self.write(ROW | {"source": "https://invalid.example/", "text": "unrelated"})
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        result = self.select("--sha256", digest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["sha256"], digest)
        prepared = self.root / "prepared"
        subprocess.run([sys.executable, str(SCRIPT.with_name("prepare_corpus.py")), str(self.output),
                        str(prepared), "--arxiv", "--min-words", "1"], check=True, capture_output=True)
        credit = json.loads((prepared / "provenance.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(credit["source"], "https://arxiv.org/abs/2501.01234v10")
        self.assertEqual(credit["attribution"], ROW["comments"])
        self.assertEqual(credit["authors"], ROW["authors"])
        self.assertEqual(json.loads((prepared / "train.jsonl").read_text(encoding="utf-8"))["text"],
                         ROW["abstract"])

    def test_eligibility_and_malformed_rows(self):
        self.write(ROW | {"license": None}, ROW | {"license": "CC-BY-NC-4.0"},
                   ROW | {"versions": []}, ROW | {"versions": [{"version": "two"}]},
                   ROW | {"categories": "astro-ph.XX"}, ROW | {"comments": "Paper withdrawn."},
                   ROW | {"comments": "We request to withdraw this paper."},
                   ROW | {"abstract": "This paper has been retracted."}, ROW | {"authors": ""},
                   '{"license":"CC0-1.0","license":"CC-BY-4.0"}', "{", ROW)
        result = self.select()
        self.assertEqual(result.returncode, 0, result.stderr)
        counts = json.loads(result.stdout)
        self.assertEqual(counts["selected"], 1)
        self.assertEqual(counts["skipped"], {"unsupported_license": 2, "missing_revision": 2,
                         "outside_astronomy": 1, "withdrawal_marker": 3, "missing_attribution": 1,
                         "invalid_json": 2})

    def test_status_notices_override_positive_license_metadata(self):
        self.write(
            ROW | {"comments": "Version removed by arXiv administrators."},
            ROW | {"comments": "Submitter did not have the right to agree to the license."},
            ROW | {"comments": "Admin note: substantial text overlap with another work."},
            ROW | {"abstract": "This paper has been removed."},
            ROW | {"comments": "Superseded by another article."},
            ROW | {"comments": "This paper supersedes an earlier version."},
        )
        result = self.select()
        self.assertEqual(result.returncode, 0, result.stderr)
        counts = json.loads(result.stdout)
        self.assertEqual(counts["skipped"], {"status_notice": 5})
        self.assertEqual(counts["selected"], 1)

    def test_fails_closed_on_digest_member_or_output_conflict(self):
        self.write(ROW)
        self.assertNotEqual(self.select("--sha256", "a" * 64).returncode, 0)
        self.assertFalse(self.output.exists())
        self.assertNotEqual(self.select("--sha256", "").returncode, 0)
        self.assertFalse(self.output.exists())
        self.write(ROW, member="other.json")
        self.assertNotEqual(self.select().returncode, 0)
        self.assertFalse(self.output.exists())
        self.write(ROW)
        self.output.write_text("original", encoding="utf-8")
        self.assertNotEqual(self.select().returncode, 0)
        self.assertEqual(self.output.read_text(encoding="utf-8"), "original")
