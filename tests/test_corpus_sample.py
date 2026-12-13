"""Exercise the offline OAI comparison with fictional abstracts."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "check_corpus_sample.py"
OAI = "{http://www.openarchives.org/OAI/2.0/}"
ARXIV = "{http://arxiv.org/OAI/arXiv/}"
BY = "https://creativecommons.org/licenses/by/4.0/"
CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"
PAPER = "2501.01234"


class CorpusSampleTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.page = self.root / "oai.xml"
        self.write_corpus((PAPER + "v1", "An exact comparison."))

    def write_corpus(self, *rows):
        passages = []
        provenance = []
        for number, (identifier, text) in enumerate(rows, 1):
            passages.append({"text": text})
            provenance.append({
                "source": f"https://arxiv.org/abs/{identifier}",
                "title": "Fictional observation", "authors": "A. Example",
                "license": "CC-BY-4.0", "license_url": BY, "train_line": number,
                "sha256": hashlib.sha256(text.encode()).hexdigest(),
            })
        for filename, entries in (("train.jsonl", passages), ("provenance.jsonl", provenance)):
            (self.root / filename).write_text(
                "".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8",
            )

    def write_page(self, *rows, has_more=False):
        root = ET.Element(f"{OAI}OAI-PMH")
        page = ET.SubElement(root, f"{OAI}ListRecords")
        for identifier, abstract, license_url in rows:
            record = ET.SubElement(page, f"{OAI}record")
            header = ET.SubElement(record, f"{OAI}header")
            ET.SubElement(header, f"{OAI}identifier").text = f"oai:arXiv.org:{identifier}"
            row = ET.SubElement(ET.SubElement(record, f"{OAI}metadata"), f"{ARXIV}arXiv")
            ET.SubElement(row, f"{ARXIV}id").text = identifier
            ET.SubElement(row, f"{ARXIV}abstract").text = abstract
            if license_url is not None:
                ET.SubElement(row, f"{ARXIV}license").text = license_url
        if has_more:
            ET.SubElement(page, f"{OAI}resumptionToken").text = "continuation"
        ET.ElementTree(root).write(self.page, encoding="utf-8")

    def check(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.page), str(self.root), *args],
                              capture_output=True, text=True, check=False)

    def test_matches_full_text_without_hiding_word_or_numeric_changes(self):
        self.write_corpus(
            (PAPER + "v2", "An exact comparison."),
            ("2501.01235v1", r"Compare $\alpha \beta$ at 5\AA\ with {\"{u}}."),
            ("2501.01236v1", r"Used $\phi$ at $10^{-3}$ and saw no signal."),
            ("2501.01237v1", r"Used $\phi$ and saw no signal."),
        )
        self.write_page(
            (PAPER, " An exact\n comparison. ", BY.replace("https:", "http:").rstrip("/")),
            ("2501.01235", "Compare $αβ$ at 5Å with ü.", BY),
            ("2501.01236", r"Used $ϕ$ at $10^{-2}$ and saw no signal.", CC0),
            ("2501.01237", "Used $ϕ$ and saw a signal.", BY),
            ("2501.01238", "Outside the candidate.", BY),
            has_more=True,
        )
        digest = hashlib.sha256(self.page.read_bytes()).hexdigest()
        result = self.check("--sha256", digest)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            "oai_sha256": digest, "oai_records": 5, "oai_has_more": True, "overlap": 4,
            "equal_after_whitespace": 1, "tex_rendering_equivalent": 1, "unresolved": 2,
            "license_differences": 1,
        })
        self.assertNotIn("saw no signal", result.stdout + result.stderr)

    def test_rejects_missing_licenses_and_bad_or_repeated_oai_ids(self):
        for rows, message in (
            ([(PAPER, "An exact comparison.", None)], "license field"),
            ([("2513.01234", "An exact comparison.", BY)], "paper ID"),
            ([(PAPER + "v1", "An exact comparison.", BY)], "paper ID"),
            ([(PAPER, "An exact comparison.", BY)] * 2, "Duplicate arXiv paper ID"),
        ):
            with self.subTest(rows=rows):
                self.write_page(*rows)
                result = self.check()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_rejects_duplicate_candidate_paper_ids_and_wrong_checksum(self):
        self.write_page((PAPER, "An exact comparison.", BY))
        mismatch = self.check("--sha256", "0" * 64)
        self.assertNotEqual(mismatch.returncode, 0)
        self.assertIn("SHA-256 mismatch", mismatch.stderr)
        self.write_corpus((PAPER + "v1", "Original passage."), (PAPER + "v2", "Later passage."))
        duplicate = self.check()
        self.assertNotEqual(duplicate.returncode, 0)
        self.assertIn("Duplicate arXiv paper ID", duplicate.stderr)

    def test_reconstructs_all_credits_including_outside_oai_sample(self):
        self.write_page((PAPER, "An exact comparison.", BY))
        selected = self.root / "selected.jsonl"
        second = {
            "id": "2501.01235v2", "categories": "astro-ph.CO", "title": "A second paper",
            "authors": "A. Example,  B. Test", "attribution": "Credit\nfor this example",
            "license": BY, "abstract": "A fictional passage with forty words. " * 8,
        }
        records = [
            dict(second, id=PAPER + "v1", abstract="An exact comparison.", title="Fictional observation"),
            dict(second, id="2501.01236v1", abstract="Too short."), second,
        ]

        def write_selection():
            selected.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

        write_selection()
        corpus = self.root / "candidate"
        prepare = SCRIPT.with_name("prepare_corpus.py")
        subprocess.run(
            [sys.executable, str(prepare), str(selected), str(corpus), "--arxiv", "--min-words", "3"],
            capture_output=True, check=True,
        )
        command = [sys.executable, str(SCRIPT), str(self.page), str(corpus), "--selection", str(selected)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["overlap"], report["selection_credits_checked"]), (1, 2))
        for field, changed in (
            ("authors", "A. Example"), ("attribution", ""), ("title", "Different title"),
            ("license", CC0), ("id", "2501.01235v1"), ("abstract", "Replacement passage."),
        ):
            with self.subTest(field=field):
                records[-1] = {**second, field: changed}
                write_selection()
                error = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(error.returncode, 0)
                self.assertIn("input line 3", error.stderr)
                self.assertNotIn("A. Example", error.stderr)
        records.pop()
        write_selection()
        self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
