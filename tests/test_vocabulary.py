"""Synthetic retrieval and prompt checks without a corpus or a model."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from backronym import Request
from backronym.models import build_prompt
from tools.astronomy_vocabulary import phrases
from tools.try_vocabulary import main, trial_prompt


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "astronomy_vocabulary.py"


class VocabularyTests(unittest.TestCase):
    def test_phrases_respect_boundaries(self):
        self.assertIn("velvet beacon", set(phrases("Velvet-beacon")))
        for separator in (". ", ", ", " and ", " of ", " 42 "):
            with self.subTest(separator=separator):
                self.assertNotIn("velvet beacon", set(phrases("Velvet" + separator + "beacon")))

    def test_training_only_unique_support_bans_and_abbreviation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            briefs = root / "briefs.json"
            briefs.write_text(json.dumps([{
                "target": "LAMP", "description": "VBC lantern", "banned": ["bright"],
            }]), encoding="utf-8")
            record = "Velvet beacon cluster (VBC). Bright lantern. Amber lantern."
            texts = ["Unrelated.", record + " Rare lantern." * 6, record,
                     "Unrelated.", record, record]
            (root / "train.jsonl").write_text(
                "".join(json.dumps({"text": t}) + "\n" for t in texts), encoding="utf-8"
            )
            command = [sys.executable, str(SCRIPT), "--split", tmp, "--briefs", str(briefs)]
            # The original prepared directory also has train.jsonl.
            rejected = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("split_corpus.py", rejected.stderr)
            (root / "metrics.json").write_text(json.dumps({
                "train": {"rows": len(texts)}, "validation": {"rows": 1}
            }), encoding="utf-8")
            provenance = root / "train.provenance.jsonl"
            provenance.write_text("".join(json.dumps({
                "sha256": sha256(text.encode()).hexdigest(), "split_line": line
            }) + "\n" for line, text in enumerate(texts, 1)), encoding="utf-8")
            audit = json.loads(subprocess.check_output([*command, "--audit"]))
            self.assertEqual(audit, {"LAMP": {
                "velvet beacon cluster": [2, 3, 5, 6], "amber lantern": [2, 3, 5, 6],
            }})
            hints = json.loads(subprocess.check_output(command))
            self.assertEqual(hints["LAMP"], list(audit["LAMP"]))
            provenance.write_text(provenance.read_text().replace('"split_line": 1', '"split_line": 0'))
            mismatch = subprocess.run(command, capture_output=True, text=True)
            self.assertIn("Attribution mismatch", mismatch.stderr)

    def test_optional_hints_leave_the_baseline_intact(self):
        request = Request("LAMP", "Study lanterns", locks=("lanterns",), max_internal=0)
        baseline = build_prompt(request)
        self.assertEqual(trial_prompt(request, None), baseline)
        self.assertEqual(trial_prompt(request, []), baseline)
        hints = ["amber lantern", "velvet beacon cluster"]
        extended = trial_prompt(request, hints)
        self.assertTrue(extended.startswith(baseline + "\n"))
        self.assertEqual(json.loads(extended.splitlines()[-1]), hints)
        for invalid in ("lantern", [""], [False]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                trial_prompt(request, invalid)

    def test_trial_preserves_extra_drafts_but_does_not_score_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            briefs = Path(tmp) / "briefs.json"
            row = {"target": "RING", "description": "Radio images"}
            briefs.write_text(json.dumps([row]), encoding="utf-8")
            argv = ["trial", "--model", "unused", "--briefs", str(briefs)]
            drafts = ["wrong"] * 4 + ["Radio Imaging of Nearby Galaxies"]
            reply = {"choices": [{"message": {"content": json.dumps(drafts)}}]}
            result = StringIO()
            with patch.object(sys, "argv", argv), redirect_stdout(result), patch(
                "tools.try_vocabulary._chat_json", return_value=reply
            ):
                self.assertEqual(main(), 0)
            record = json.loads(result.getvalue())
            self.assertEqual(record["reply"], drafts)
            self.assertEqual(record["eligible"], [])
            hints = Path(tmp) / "hints.json"
            hints.write_text('{"RING": null}', encoding="utf-8")
            with patch.object(sys, "argv", argv + ["--hints", str(hints)]), redirect_stderr(
                StringIO()
            ), patch("tools.try_vocabulary._chat_json") as model:
                with self.assertRaises(SystemExit):
                    main()
                model.assert_not_called()
