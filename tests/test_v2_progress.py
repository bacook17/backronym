"""Simulate a lost process, including a crash between inference and saving."""

from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_local
    import v2_progress


RESPONSE = {"choices": [{"finish_reason": "stop", "message": {"content": '{"reviews":[]}'}}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 5}}


class ProgressTest(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.output = Path(root.name) / "private results #1.json"
        self.partial = Path(str(self.output) + ".progress")
        self.model = Mock()
        self.projects = v2.load(v2.PROJECTS)[:3]
        self.runtime = {"llama_cpp": "test", "context": 4096}

    def run_local(self, *, resume=False, stage="base", checkpoint="fixture", **kwargs):
        with v2_progress.journal(self.output, resume=resume) as log:
            return v2_local.record(self.model, self.projects, stage, checkpoint,
                                   runtime=self.runtime, log=log, **kwargs)

    def test_process_dies_during_second_attempt(self):
        # No finally blocks run in the child, and the database lock must be released.
        child = """
import json, os, sys
from unittest.mock import Mock
from pathlib import Path
sys.path[:0] = json.loads(sys.argv[1])
import v2, v2_local, v2_progress
def reply(**kwargs):
    if reply.called:
        os._exit(23)
    reply.called = True
    return json.loads(sys.argv[2])
reply.called = False
model = Mock()
model.create_chat_completion.side_effect = reply
with v2_progress.journal(Path(sys.argv[3]), resume=False) as log:
    v2_local.record(model, v2.load(v2.PROJECTS)[:3], "base", "fixture", log=log,
                    runtime=json.loads(sys.argv[4]))
"""
        result = subprocess.run([sys.executable, "-c", child, json.dumps([str(TOOLS), str(TOOLS.parent / "src")]),
                                 json.dumps(RESPONSE), str(self.output), json.dumps(self.runtime)], timeout=30)
        self.assertEqual(result.returncode, 23)
        self.assertFalse(self.output.exists())
        self.model.create_chat_completion.return_value = RESPONSE
        updates = []
        run = self.run_local(resume=True, progress=updates.append)
        self.model.create_chat_completion.assert_called_once()
        self.model.reset.assert_called_once()
        self.assertEqual(run["replies"], {"TIDE": {"reviews": []}, "SPIN": None, "SNOW": {"reviews": []}})
        self.assertEqual(run["failures"], {"SPIN": "Interrupted"})
        self.assertEqual(run["usage"]["TIDE"], RESPONSE["usage"])
        self.assertNotIn("SPIN", run["seconds"])
        self.assertNotIn("SPIN", str(updates))
        self.assertIn("interrupted", updates[1])
        self.assertEqual(v2.evaluate(self.projects, run)["totals"]["errors"], 1)
        # A second interruption before final publication costs no more attempts.
        self.assertEqual(self.run_local(resume=True), run)
        self.model.create_chat_completion.assert_called_once()

    def test_mismatch_and_corruption_never_rerun(self):
        self.model.create_chat_completion.side_effect = ValueError("private message")
        previous = self.run_local()
        self.model.create_chat_completion.reset_mock()
        for options in ({"stage": "naming"}, {"checkpoint": "other"}, {"demonstrations": True}):
            with self.assertRaises(ValueError):
                self.run_local(resume=True, **options)
        self.runtime["context"] = 2048
        with self.assertRaises(ValueError):
            self.run_local(resume=True)
        self.runtime["context"] = 4096
        self.projects.reverse()
        with self.assertRaises(ValueError):
            self.run_local(resume=True)
        self.projects.reverse()
        self.assertEqual(self.run_local(resume=True), previous)
        with v2_progress.journal(self.output, resume=True) as log:
            log.db.execute("UPDATE progress SET body='damaged'")
            log.db.commit()
        with self.assertRaises(ValueError):
            self.run_local(resume=True)
        self.model.create_chat_completion.assert_not_called()

    def test_malformed_reply_cannot_block_later_projects(self):
        self.model.create_chat_completion.side_effect = [
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"score":NaN}'}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": r'{"text":"\ud800"}'}}]},
            RESPONSE,
        ]
        result = self.run_local()
        self.assertEqual(result["replies"], {"TIDE": None, "SPIN": None, "SNOW": {"reviews": []}})
        self.assertEqual(self.run_local(resume=True), result)
        self.assertEqual(self.model.create_chat_completion.call_count, 3)

    def test_fresh_recording_preserves_unrelated_sqlite_files(self):
        for suffix in ("-journal", "-shm", "-wal"):
            existing = Path(str(self.partial) + suffix)
            existing.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                self.run_local()
            self.assertEqual(existing.read_bytes(), b"keep")
            self.assertFalse(self.partial.exists())
            existing.unlink()
        self.model.create_chat_completion.assert_not_called()

    def test_missing_duplicate_and_concurrent_writers(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.run_local(resume=True)
        self.assertFalse(self.partial.exists())
        with v2_progress.journal(self.output, resume=False):
            with self.assertRaises(sqlite3.OperationalError):
                self.run_local(resume=True)
            with self.assertRaises(FileExistsError):
                self.run_local()
        with self.assertRaises(ValueError):
            self.run_local(resume=True)
        self.model.create_chat_completion.assert_not_called()

    def test_cli_publish_and_refuse_overwrite(self):
        model = self.output.parent / "fixture"
        model.write_bytes(b"fictional")
        args = ["v2_local.py", str(model), "base", str(self.output)]
        self.model.n_ctx.return_value = 4096
        self.model.metadata = {"general.file_type": "15", "general.quantization_version": "2",
                               "general.architecture": "test", "general.name": "private"}
        self.model.create_chat_completion.return_value = RESPONSE
        with patch.object(v2_local, "_load_model", return_value=self.model), \
                patch.dict(sys.modules, {"llama_cpp": Mock(__version__="test")}), \
                redirect_stderr(io.StringIO()) as log:
            with patch.object(sys, "argv", args), patch.object(os, "link", side_effect=OSError("private")), \
                    self.assertRaises(SystemExit):
                v2_local.main()
            self.assertFalse(self.output.exists())
            with patch.object(sys, "argv", args + ["--resume"]):
                v2_local.main()
            with patch.object(sys, "argv", args), self.assertRaises(SystemExit):
                v2_local.main()
        self.assertEqual(self.model.create_chat_completion.call_count, 6)
        self.assertNotIn("TIDE", log.getvalue())
        self.assertNotIn("private results", log.getvalue())
        with self.assertRaises(FileExistsError):
            v2_progress.publish(self.output, {})
        self.assertEqual(v2.load(self.output)["runtime"], {
            **self.runtime, "gguf_file_type": "15", "gguf_quantization_version": "2",
            "gguf_architecture": "test"})
        if os.name == "posix":
            for path in (self.output, self.partial):
                self.assertEqual(path.stat().st_mode & 0o077, 0)
