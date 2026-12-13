"""Exercise the private metadata importer using fictional arXivRaw records."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "select_oai.py"
FIRST = 'metadataPrefix="arXivRaw" set="physics:astro-ph" from="2025-01-28" until="2025-01-31"'
PAGE = """<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
<request verb="ListRecords" {query}>http://oaipmh.arxiv.org/oai</request>
<ListRecords><record><header><identifier>oai:arXiv.org:{paper}</identifier>
<datestamp>2025-01-03</datestamp></header>
<metadata><arXivRaw xmlns="http://arxiv.org/OAI/arXivRaw/">
<id>{paper}</id><version version="v1"/><version version="v2"/>
<submitter>Private field</submitter><authors>A. Scientist &amp; B. Observer</authors>
<title>Dust map</title><comments>Credit the telescope</comments>
<categories>astro-ph.GA</categories>
<license>http://creativecommons.org/licenses/by/4.0/</license>
<abstract>We observe a galaxy.</abstract></arXivRaw></metadata></record>
{cursor}</ListRecords></OAI-PMH>"""
SINGLE = PAGE.format(query=FIRST, paper="2501.00001", cursor="")
START = PAGE.format(query=FIRST, paper="2501.00001", cursor="<resumptionToken>part2</resumptionToken>")
END = PAGE.format(query='resumptionToken="part2"', paper="2501.00002", cursor="")


class DirectSelectionTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.output = self.root / "selected.jsonl"

    def run_pages(self, *pages, bad_hash=False):
        args = [sys.executable, str(SCRIPT), "2025-01", str(self.output)]
        hashes = []
        for i, page in enumerate(pages):
            path = self.root / f"{i}.xml"
            path.write_bytes(page.encode())
            args.append(str(path))
            hashes.extend(["--sha256", "wrong" if bad_hash else sha256(page.encode()).hexdigest()])
        return subprocess.run(args + hashes, capture_output=True, text=True, check=False)

    def test_linked_pages_preserve_credit_and_repeat_filters(self):
        result = self.run_pages(START, END.replace("by/4.0", "by-nc/4.0"))
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["records"], 2)
        self.assertEqual(report["selected"], 1)
        self.assertEqual(report["skipped"], {"unsupported_license": 1})
        self.assertEqual(report["echoed_from"], "2025-01-28")
        self.assertEqual(json.loads(self.output.read_text()), {
            "id": "2501.00001v2", "authors": "A. Scientist & B. Observer",
            "abstract": "We observe a galaxy.", "title": "Dust map",
            "license": "http://creativecommons.org/licenses/by/4.0/",
            "attribution": "Credit the telescope", "categories": "astro-ph.GA",
        })
        self.assertNotIn("part2", result.stdout)

    def test_unsafe_or_incomplete_chains_leave_no_output(self):
        for pages in [
            (START,), (START, END.replace("part2", "wrong")), (SINGLE, END),
            (START, END.replace("00002", "00001")), (END,),
            (START.replace("<resumptionToken>", '<resumptionToken xmlns="">'),),
            (START, END.replace('resumptionToken="part2"', 'resumptionToken="part2" set="cs"')),
            (SINGLE.replace("</ListRecords>", '<record xmlns=""/></ListRecords>'),),
            (SINGLE.replace("v2", "v3"),), (SINGLE.replace("2025-01-03", "2024-12-30"),),
            (SINGLE.replace("astro-ph", "math"),), (SINGLE.replace("oaipmh.arxiv.org", "example.org"),),
            (SINGLE.replace("<id>2501.00001", "<id>2501.00003"),),
            (SINGLE.replace("</license>", "</license><license>CC0-1.0</license>"),),
            (SINGLE.replace("<abstract>", "<abstract><text/>"),),
            ("<!DOCTYPE test>" + SINGLE,), (START, "<broken>"),
        ]:
            with self.subTest(pages=pages):
                self.assertNotEqual(self.run_pages(*pages).returncode, 0)
                self.assertFalse(self.output.exists())
        self.assertNotEqual(self.run_pages(SINGLE, bad_hash=True).returncode, 0)
        self.assertFalse(self.output.exists())

    def test_deletions_status_and_missing_credit(self):
        for change, replacement, reason in [
            ("<header>", '<header status="deleted">', "deleted"),
            ("Credit the telescope", "Withdrawn", "withdrawal_marker"),
            ("Credit the telescope", "Superseded by another study", "status_notice"),
            ("<authors>A. Scientist &amp; B. Observer</authors>", "", "missing_credit"),
        ]:
            with self.subTest(reason=reason):
                result = self.run_pages(SINGLE.replace(change, replacement))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["skipped"], {reason: 1})
                self.assertEqual(self.output.read_bytes(), b"")
                self.output.unlink()

    def test_never_overwrite(self):
        self.output.write_bytes(b"keep")
        self.assertNotEqual(self.run_pages(SINGLE).returncode, 0)
        self.assertEqual(self.output.read_bytes(), b"keep")
