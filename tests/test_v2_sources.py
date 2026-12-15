"""Check private source accounting without any grants, accounts or weights."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_sources as sources


class SourceTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.first, self.second = self.root / "first", self.root / "second"
        self.inputs = [self.first, self.second]
        self.projects = v2.evaluation_projects(v2.PROJECTS)
        cases = v2.load(v2.NAMING)
        self.first.write_text(json.dumps(cases[:2]), encoding="utf-8")
        self.second.write_text(json.dumps(cases[2:]), encoding="utf-8")
        self.receipt = v2.prepare(self.root / "prepared", v2.NAMING)
        self.rows = self.root / "prepared" / "naming.jsonl"
        self.index = sources.inventory(self.inputs, self.rows, self.projects)
        self.note = self.root / "private-note"
        self.note.write_bytes(b"fictional permission record")
        self.record = dict(status="documented", reviewer="test reviewer", origin="test source",
                           private_training_basis="test-only grant",
                           evidence_sha256=sha256(self.note.read_bytes()).hexdigest())
        self.review = dict(training_sha256=self.index["training_sha256"],
                           sources={key: self.record.copy() for key in self.index["sources"]})

    def test_review_bound_to_exact_sources_and_outputs(self):
        self.assertEqual(self.index["training_sha256"], self.receipt["training_sha256"])
        self.assertEqual(self.index["composition"], dict(generations=3, revisions=3,
                         marked_accurate=1, marked_inaccurate=2, suggestions=6))
        self.assertEqual(sources.audit(self.index, None, [])["counts"]["pending"], 6)
        result = sources.audit(self.index, self.review, [self.note])
        self.assertFalse(result["review_needed"])
        self.assertEqual(result["counts"]["documented"], 6)
        for private in ("test reviewer", "test source", "test-only grant", "private-note"):
            self.assertNotIn(private, str(result))
        changed = sources.inventory([v2.NAMING], self.rows, self.projects)
        with self.assertRaises(ValueError):
            sources.audit(changed, self.review, [self.note])
        for status in ("excluded", "pending"):
            review = deepcopy(self.review)
            review["sources"][v2.digest(v2.load(self.first))] = {"status": status}
            report = sources.audit(self.index, review, [self.note])
            self.assertEqual(report["counts"][status], 2)
            self.assertEqual(report["counts"]["documented"], 4)
            self.assertTrue(report["review_needed"])

    def test_science_and_constraints_are_independent(self):
        cases = v2.load(v2.NAMING)
        example = next(c for c in cases if c["project"]["target"] == "PAIR")
        fixture = []
        for phrase in ("Pulsar Ages Inferred from Radiation", "Pulsar Ages",
                       "Pulsar Ages Inferred from Redshifts", "Pulsar Redshifts"):
            for faithful in (True, False):
                case = deepcopy(example)
                case["project"]["original"] = phrase
                case["reply"]["original"]["faithful"] = faithful
                fixture.append(case)
        original = deepcopy(fixture)
        counts = sources.revision_coverage(fixture + cases[:3])
        self.assertEqual(fixture, original)
        for label in ("marked_accurate", "marked_inaccurate"):
            self.assertEqual(counts[label], dict(passed=1, failed_spelling_only=1,
                                                failed_wording_only=1, both_failed=1))
        self.assertNotIn("Pulsar", str(counts))

    def test_coverage_respects_spelling_budget_and_locks(self):
        case = deepcopy(v2.load(v2.NAMING)[1])
        case["project"]["original"] = "Stellar Kinematics in Python"
        case["reply"]["original"] = dict(case["reply"]["reviews"][0])
        del case["reply"]["original"]["phrase"]
        for budget, locks, bucket in (
            (1, ["Python"], "passed"),
            (0, ["Python"], "failed_spelling_only"),
            (1, ["Stellar Motion"], "failed_wording_only"),
            (0, ["Stellar Motion"], "both_failed"),
        ):
            with self.subTest(budget=budget, locks=locks):
                case["project"].update(max_internal=budget, locks=locks)
                result = sources.revision_coverage([case])
                self.assertEqual(result["marked_accurate"][bucket], 1)
                self.assertEqual(sum(result["marked_inaccurate"].values()), 0)

    def test_reject_mixed_sources_tampering_or_leakage(self):
        for inputs in ([], self.inputs[:1], self.inputs[::-1], self.inputs * 2):
            with self.assertRaises(ValueError):
                sources.inventory(inputs, self.rows, self.projects)
        with self.assertRaisesRegex(ValueError, "held-out"):
            sources.inventory(self.inputs, self.rows, [v2.load(self.first)[0]["project"]])
        text = self.rows.read_text(encoding="utf-8")
        for change in (text.replace('"assistant"', '"user"'), text + text, '{"key":1,"key":2}\n'):
            self.rows.write_text(change, encoding="utf-8")
            with self.assertRaises(ValueError):
                sources.inventory(self.inputs, self.rows, self.projects)

    def test_evidence_and_review_must_match(self):
        for field in self.record:
            invalid = deepcopy(self.review)
            del next(iter(invalid["sources"].values()))[field]
            with self.assertRaises(ValueError):
                sources.audit(self.index, invalid, [self.note])
        for invalid in (dict(self.review, training_sha256="old"), dict(self.review, sources={}), []):
            with self.assertRaises(ValueError):
                sources.audit(self.index, invalid, [self.note])
        for change in (b"changed", b"  "):
            self.note.write_bytes(change)
            with self.assertRaises(ValueError):
                sources.audit(self.index, self.review, [self.note])

    def test_cli_distinguishes_pending_from_invalid_without_disclosure(self):
        args = ["v2_sources.py", str(self.rows), "--source", str(v2.NAMING)]
        with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as out, \
                self.assertRaises(SystemExit) as status:
            sources.main()
        self.assertEqual(status.exception.code, 3)
        self.assertEqual(json.loads(out.getvalue())["counts"]["pending"], 6)
        coverage = json.loads(out.getvalue())["revision_coverage"]
        self.assertEqual(sum(coverage["marked_accurate"].values()), 1)
        self.assertEqual(sum(coverage["marked_inaccurate"].values()), 2)
        self.assertEqual(coverage["marked_inaccurate"]["failed_wording_only"], 1)
        for text in ("null", '{"secret": "value"}', 'invalid'):
            self.note.write_text(text, encoding="utf-8")
            with patch.object(sys, "argv", args + ["--review", str(self.note)]), \
                    redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as status:
                sources.main()
            self.assertEqual(status.exception.code, 1)
            self.assertNotIn("secret", err.getvalue())
            self.assertNotIn(str(self.note), err.getvalue())
