"""Offline replay with fictional OAI pages and a tiny pinned training review."""

import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2_direct


PAPER = "2412.00001"
TEXT = "We mapped the region around a private fictional observation. " * 6
UNTIL = {"2025-01": "2025-01-31", "2025-02": "2025-02-12"}


def record(paper=PAPER, stamp="2025-01-09"):
    return f"""<record><header><identifier>oai:arXiv.org:{paper}</identifier>
    <datestamp>{stamp}</datestamp></header><metadata>
    <arXivRaw xmlns="http://arxiv.org/OAI/arXivRaw/">
    <id>{paper}</id><version version="v1"/><title>Private title</title>
    <authors>A. Scientist</authors><comments>Private notice</comments>
    <categories>astro-ph.IM</categories><license>CC-BY-4.0</license>
    <abstract>{TEXT}</abstract></arXivRaw></metadata></record>"""


def query(month):
    return {"verb": "ListRecords", "metadataPrefix": "arXivRaw", "set": "physics:astro-ph",
            "from": month + "-01", "until": UNTIL[month]}


def page(*records, month="2025-01", token=None, cursor=None):
    attrs = query(month) if token is None else {"verb": "ListRecords", "resumptionToken": token}
    request = " ".join(f'{k}="{v}"' for k, v in attrs.items())
    tail = f"<resumptionToken>{cursor}</resumptionToken>" if cursor else ""
    return f"""<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
    <request {request}>https://oaipmh.arxiv.org/oai</request>
    <ListRecords>{''.join(records)}{tail}</ListRecords></OAI-PMH>""".encode()


class DirectReplayTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "data"
        self.root.mkdir()
        self.output = self.root / "result"
        _, self.credit, _ = v2_direct.passage_from({
            "id": PAPER + "v1", "abstract": TEXT, "title": "Private title", "authors": "A. Scientist",
            "categories": "astro-ph.IM", "attribution": "Private notice", "license": "CC-BY-4.0",
        }, 40, True)
        raw = (json.dumps(dict(self.credit, input_line=91, train_line=88, split_line=1)) + "\n").encode()
        self.training = self.root / "train.provenance.jsonl"
        self.training.write_bytes(raw)
        manifest = self.root / "review.json"
        manifest.write_text(json.dumps({
            "output_sha256": {"candidate3-splits/train.provenance.jsonl": sha256(raw).hexdigest()},
            "splits": {"train": {"new_rows": 1}},
        }), encoding="utf-8")
        review = patch.object(v2_direct, "REVIEW", manifest)
        review.start()
        self.addCleanup(review.stop)

    def save(self, *pages, month="2025-01"):
        directory = self.root / month
        directory.mkdir(exist_ok=True)
        manifest = {"query": query(month), "pages": []}
        for i, data in enumerate(pages):
            (directory / f"{i}.xml.gz").write_bytes(gzip.compress(data))
            manifest["pages"].append({"records": data.count(b"<record>"), "sha256": sha256(data).hexdigest()})
        (directory / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    def replay(self, until="2025-01-31", expected=None):
        return v2_direct.rebuild(self.root, self.root, self.output, "2025-01", until, expected)

    def test_private_cli_with_pinned_chain_partial_last_month_and_no_reference_text(self):
        jan = self.save(page(record("2412.00002"), cursor="secret"),
                        page(record().replace("mapped the", "mapped\n the"), token="secret"))
        feb = self.save(page(record("2412.00003", "2025-02-12").replace(TEXT, "short"), month="2025-02"),
                        month="2025-02")
        digest = sha256(json.dumps({"2025-01": jan, "2025-02": feb}, separators=(",", ":"),
                                   sort_keys=True).encode()).hexdigest()
        args = ["v2_direct.py", str(self.root), str(self.root), str(self.output), "--from-month", "2025-01",
                "--until", "2025-02-12", "--manifest-sha256", digest]
        with (patch.object(sys, "argv", args), patch.object(sys, "stdout", new_callable=StringIO) as out):
            v2_direct.main()
        report = json.loads(out.getvalue())
        self.assertEqual(report, json.loads((self.output / "metrics.json").read_bytes()))
        self.assertEqual((report["rows"], report["records"], report["pages"]), (1, 3, 3))
        self.assertEqual(report["manifest_sha256"], digest)
        self.assertEqual(report["held"], {"outside_reviewed_train": 1})
        self.assertEqual(report["skipped"], {"too_short": 1})
        for private in ("secret", PAPER, "fictional", "Private", "Scientist"):
            self.assertNotIn(private, out.getvalue())
        for name, row in (("train.jsonl", {"text": TEXT.strip()}),
                          ("train.provenance.jsonl", dict(self.credit, input_line=2, train_line=1, split_line=1))):
            raw = gzip.decompress((self.output / (name + ".gz")).read_bytes())
            self.assertEqual(json.loads(raw), row)
            self.assertEqual(sha256(raw).hexdigest(), report["jsonl_sha256"][name])
        with self.assertRaises(FileExistsError):
            self.replay("2025-02-12")

    def test_same_id_with_text_credit_or_revision_change_is_held(self):
        for i, (before, after) in enumerate([
            ("We mapped", "We measured"), ("Private title", "Other title"), ("A. Scientist", "B. Scientist"),
            ("Private notice", "Other notice"), ("astro-ph.IM", "astro-ph.EP"), ("CC-BY-4.0", "CC0-1.0"),
            ('version="v1"/>', 'version="v1"/><version version="v2"/>'),
        ]):
            with self.subTest(before=before):
                self.output = self.root / f"out-{i}"
                self.save(page(record().replace(before, after)))
                report = self.replay()
                self.assertEqual(report["held"], {"review_mismatch": 1})
                self.assertEqual(report["rows"], 0)

    def test_repeated_id_disqualifies_both_months_even_if_filtered_or_deleted(self):
        feb = record(stamp="2025-02-04")
        for i, (first, second, reason) in enumerate([
            (record(), feb.replace("<header>", '<header status="deleted">'), "deleted"),
            (record().replace("CC-BY-4.0", "other"), feb, "unsupported_license"),
            (record(), feb.replace("We mapped", "We measured"), None),
        ]):
            with self.subTest(reason=reason):
                self.output = self.root / f"out-{i}"
                self.save(page(first))
                self.save(page(second, month="2025-02"), month="2025-02")
                report = self.replay("2025-02-12")
                self.assertEqual(report["repeated_ids"], 1)
                self.assertEqual(report["held"], {"repeated_id": 1 if reason else 2})
                self.assertEqual(report["skipped"], {reason: 1} if reason else {})
                self.assertEqual(gzip.decompress((self.output / "train.jsonl.gz").read_bytes()), b"")

    def test_reject_incomplete_or_corrupt_pages_and_remove_partial_output(self):
        start = page(record(), cursor="part2")
        for i, pages in enumerate([
            (start,), (start, page(record(), token="part2")),
            (page(record()).replace(b"<request ", b'<request identifier="extra" '),),
            (start, page(record("2412.00002"), token="wrong")),
            (start, page(record("2412.00002"), token="part2", cursor="part2")),
            (start, page(record("2412.00002", "2025-02-01"), token="part2")),
        ]):
            with self.subTest(case=i):
                self.save(*pages)
                with self.assertRaises(ValueError):
                    self.replay()
                self.assertFalse(self.output.exists())

    def test_reject_noncanonical_and_private_response_dates(self):
        args = ["v2_direct.py", str(self.root), str(self.root), str(self.output),
                "--from-month", "2025-01", "--until", "2025-01-31"]
        for original in ("2025-01-01", "2025-01-09"):
            for replacement in ("20250103", "2025-W01-5", "PRIVATE_DATE"):
                with self.subTest(original=original, replacement=replacement):
                    self.save(page(record()).replace(original.encode(), replacement.encode()))
                    with patch.object(sys, "argv", args), patch("sys.stderr", new_callable=StringIO) as error:
                        with self.assertRaises(SystemExit) as result:
                            v2_direct.main()
                    self.assertEqual(result.exception.code, 1)
                    self.assertNotIn(replacement, error.getvalue())
                    self.assertFalse(self.output.exists())

    def test_require_every_month_page_and_pin(self):
        data = page(record())
        self.save(data)
        with self.assertRaises(FileNotFoundError):
            self.replay("2025-02-12")
        with self.assertRaisesRegex(ValueError, "manifest SHA-256"):
            self.replay(expected="0" * 64)
        with self.assertRaisesRegex(ValueError, "requested dates"):
            self.replay("2025-01-30")
        folder = self.root / "2025-01"
        for key, value in (("sha256", "0" * 64), ("records", 2), ("records", True)):
            with self.subTest(key=key, value=value):
                manifest = self.save(data)
                manifest["pages"][0][key] = value
                (folder / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
                with self.assertRaises(ValueError):
                    self.replay()
        self.save(data)
        (folder / "0.xml.gz").rename(folder / "1.xml.gz")
        with self.assertRaisesRegex(ValueError, "Saved pages"):
            self.replay()
        (folder / "1.xml.gz").rename(folder / "0.xml.gz")
        self.training.write_bytes(b" " + self.training.read_bytes())
        with self.assertRaisesRegex(ValueError, "reviewed SHA-256"):
            self.replay()
        self.assertFalse(self.output.exists())
