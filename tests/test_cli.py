import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

from backronym.cli import main
from backronym.types import Candidate, Request, Result


class CliTests(unittest.TestCase):
    def setUp(self):
        self.generate = Mock(
            return_value=Result("RAD", (Candidate("Radio Data", (0, 1, 6), 1),), "")
        )
        self.validate = Mock()
        self.build_prompt = Mock(return_value="Baseline prompt")
        self.serve = Mock()
        engine = ModuleType("backronym.engine")
        engine.generate = self.generate
        engine.validate = self.validate
        models = ModuleType("backronym.models")
        models.build_prompt = self.build_prompt
        server = ModuleType("backronym.server")
        server.serve = self.serve
        modules = patch.dict(sys.modules, {
            engine.__name__: engine,
            models.__name__: models,
            server.__name__: server,
        })
        modules.start()
        self.addCleanup(modules.stop)

    def run_cli(self, *args, stdin=""):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            redirect_stdout(stdout), redirect_stderr(stderr), patch("sys.stdin", io.StringIO(stdin))
        ):
            status = main(list(args))
        return status, stdout.getvalue(), stderr.getvalue()

    def test_plain_text_shows_selected_letters_and_internal_count(self):
        self.assertEqual(
            self.run_cli("RAD", "Analyze radio data"),
            (0, "1. [R][a]dio [D]ata (1 internal letter)\n", ""),
        )
        self.generate.assert_called_once_with(
            Request("RAD", "Analyze radio data"), model_path=None, answers=None, terms_model_path=None
        )

    def test_reads_utf8_project_and_passes_options(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "abstract.txt"
            project.write_text("Résumé of radio data\n", encoding="utf-8")
            status, stdout, stderr = self.run_cli(
                "RAD", "--file", str(project),
                "--lock", "Radio", "--lock", "Data", "--ban", "Rapid", "--ban", "Rough",
                "--max-internal", "any", "--limit", "10", "--model", "model.gguf", "--json",
            )

        self.assertEqual((status, stderr), (0, ""))
        self.assertEqual(json.loads(stdout), {
            "target": "RAD",
            "candidates": [{"phrase": "Radio Data", "positions": [0, 1, 6], "internal": 1}],
            "message": "",
        })
        self.generate.assert_called_once_with(
            Request(
                "RAD", "Résumé of radio data\n", locks=("Radio", "Data"), banned=("Rapid", "Rough"),
                max_internal=None, limit=10,
            ),
            model_path="model.gguf", answers=None, terms_model_path=None,
        )

    def test_explicit_generation_allows_web_target_with_stdin(self):
        self.generate.return_value = Result("WEB", (), "Allow one internal letter.")
        self.assertEqual(
            self.run_cli("generate", "WEB", "-", "--max-internal", "0", stdin="Study of winds\n"),
            (0, "Allow one internal letter.\n", ""),
        )
        self.generate.assert_called_once_with(
            Request("WEB", "Study of winds\n", max_internal=0),
            model_path=None, answers=None, terms_model_path=None,
        )
        self.serve.assert_not_called()

    def test_exports_prompt_with_validated_request(self):
        normalized = Request("RAD", "Analyze radio data")
        self.validate.return_value = normalized
        self.assertEqual(
            self.run_cli("rad", "Analyze radio data", "--prompt"), (0, "Baseline prompt\n", "")
        )
        self.validate.assert_called_once_with(Request("rad", "Analyze radio data"))
        self.build_prompt.assert_called_once_with(normalized)
        self.generate.assert_not_called()

    def test_passes_manual_answers_as_raw_text(self):
        with tempfile.TemporaryDirectory() as directory:
            answers = Path(directory) / "answers.json"
            raw_answers = '["Radio Data"]\n'
            answers.write_text(raw_answers, encoding="utf-8")
            status, _, stderr = self.run_cli("RAD", "Analyze radio data", "--answers", str(answers))
        self.assertEqual((status, stderr), (0, ""))
        self.generate.assert_called_once_with(
            Request("RAD", "Analyze radio data"),
            model_path=None, answers=raw_answers, terms_model_path=None,
        )

    def test_web_defaults_and_options(self):
        self.assertEqual(self.run_cli("web"), (0, "", ""))
        self.serve.assert_called_once_with(
            port=7860, model_path=None, terms_model_path=None, open_browser=True
        )
        self.serve.reset_mock()
        self.assertEqual(
            self.run_cli("web", "--port", "0", "--model", "model.gguf", "--no-browser"),
            (0, "", ""),
        )
        self.serve.assert_called_once_with(
            port=0, model_path="model.gguf", terms_model_path=None, open_browser=False
        )
        self.generate.assert_not_called()

    def test_terms_model_option_on_both_commands(self):
        status, _, stderr = self.run_cli("RAD", "Analyze radio data", "--terms-model", "terms.gguf")
        self.assertEqual((status, stderr), (0, ""))
        self.generate.assert_called_once_with(
            Request("RAD", "Analyze radio data"),
            model_path=None, answers=None, terms_model_path="terms.gguf",
        )
        self.assertEqual(self.run_cli("web", "--terms-model", "terms.gguf"), (0, "", ""))
        self.serve.assert_called_once_with(
            port=7860, model_path=None, terms_model_path="terms.gguf", open_browser=True
        )

    def test_help_succeeds_without_running_commands(self):
        for args, expected in ((["--help"], "backronym web"), (["web", "--help"], "--no-browser")):
            with self.subTest(args=args):
                status, stdout, stderr = self.run_cli(*args)
                self.assertEqual((status, stderr), (0, ""))
                self.assertIn(expected, stdout)
        self.generate.assert_not_called()
        self.serve.assert_not_called()

    def test_rejects_invalid_arguments(self):
        for args, expected in (
            (("RAD",), "required"),
            (("RAD", "Description", "--file", "abstract.txt"), "not allowed"),
            (("RAD", "Description", "--max-internal", "-1"), "non-negative integer or 'any'"),
            (("RAD", "Description", "--limit", "11"), "invalid choice"),
            (("RAD", "Description", "--prompt", "--answers", "answers.json"), "not allowed"),
            (("RAD", "Description", "--terms-model", "a", "--answers", "b"), "not allowed"),
            (("RAD", "Description", "--terms-model", "a", "--model", "b"), "not allowed"),
            (("web", "--terms-model", "a", "--model", "b"), "not allowed"),
            (("web", "--port", "65536"), "expected a port"),
        ):
            with self.subTest(args=args):
                status, stdout, stderr = self.run_cli(*args)
                self.assertEqual((status, stdout), (2, ""))
                self.assertIn(expected, stderr)
        self.generate.assert_not_called()
        self.serve.assert_not_called()

    def test_reports_file_errors_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "abstract.txt"
            project.write_bytes(b"\xff")
            status, stdout, stderr = self.run_cli("RAD", "--file", str(project))
        self.assertEqual((status, stdout), (1, ""))
        self.assertIn("abstract.txt", stderr)
        self.assertIn("UTF-8", stderr)
        self.generate.assert_not_called()

    def test_runtime_errors_use_stderr_and_nonzero_status(self):
        for error in (ValueError, RuntimeError, OSError):
            with self.subTest(error=error):
                self.generate.side_effect = error("Generation failed")
                self.assertEqual(
                    self.run_cli("RAD", "Analyze radio data", "--json"),
                    (1, "", "backronym: error: Generation failed\n"),
                )
