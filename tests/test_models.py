import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backronym import models
from backronym.types import Request


class PromptTests(unittest.TestCase):
    def test_prompt_preserves_project_and_constraints(self):
        request = Request(
            "FRIDAY",
            'Fit radio visibilities with "autodiff".\nUse café data.',
            locks=("Radio Interferometric Data",),
            banned=("Fast",),
            max_internal=1,
            limit=3,
        )
        prompt = models.build_prompt(request)
        self.assertIn("Propose 6 distinct names", prompt)
        payload = json.loads(prompt[prompt.index("\n{") + 1 :])
        self.assertEqual(payload["target"], request.target)
        self.assertEqual(payload["description"], request.description)
        self.assertEqual(payload["locked_phrases"], list(request.locks))
        self.assertEqual(payload["banned_terms"], list(request.banned))
        self.assertEqual(payload["max_internal_letters"], 1)

    def test_prompt_caps_drafts_and_represents_unlimited_letters(self):
        prompt = models.build_prompt(Request("PULSE", "Pulsar timing", max_internal=None, limit=10))
        self.assertIn("Propose 16 distinct names", prompt)
        self.assertIn('"max_internal_letters": null', prompt)

    def test_parse_plain_fenced_and_empty_json(self):
        for response, expected in (
            ('{"candidates": [" First name ", "Second name"]}', ["First name", "Second name"]),
            ('```JSON\n{"candidates": ["One name"]}\n```', ["One name"]),
            ('["One name"]', ["One name"]),
            ('{"candidates": []}', []),
        ):
            with self.subTest(response=response):
                self.assertEqual(models.parse_candidates(response), expected)

    def test_parse_reports_wrong_shape_and_malformed_json(self):
        for response in (
            "A name",
            "{}",
            '{"candidates": "A name"}',
            '{"candidates": [null]}',
            '{"candidates": ["  "]}',
        ):
            with self.subTest(response=response), self.assertRaisesRegex(ValueError, "Candidate response"):
                models.parse_candidates(response)


class LocalModelTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.model_path = Path(directory.name) / "model.gguf"
        self.model_path.touch()
        self.request = Request("LENS", "Estimate galaxy shapes", limit=1)
        self.addCleanup(models._load_model.cache_clear)

    def test_reuses_model_and_bounds_generation(self):
        constructor = Mock()
        completion = constructor.return_value.create_chat_completion
        completion.return_value = {
            "choices": [{"message": {"content": '["First", "Second", "Third"]'}}]
        }
        alternate_path = self.model_path.parent / ".." / self.model_path.parent.name / self.model_path.name
        with patch.dict(sys.modules, {"llama_cpp": SimpleNamespace(Llama=constructor)}):
            for path in (self.model_path, alternate_path):
                self.assertEqual(models.generate_local(self.request, str(path)), ["First", "Second"])

        constructor.assert_called_once_with(
            model_path=str(self.model_path.resolve()),
            n_ctx=4096,
            n_threads=4,
            n_threads_batch=4,
            n_gpu_layers=0,
            verbose=False,
        )
        self.assertEqual(completion.call_count, 2)
        completion.assert_called_with(
            messages=[{"role": "user", "content": models.build_prompt(self.request)}],
            response_format=models._RESPONSE_FORMAT,
            max_tokens=896,
            temperature=0.4,
        )

    def test_missing_file_and_runtime_messages(self):
        with self.assertRaisesRegex(ValueError, "Cannot access local GGUF model"):
            models.generate_local(self.request, str(self.model_path.with_name("missing.gguf")))
        with patch.dict(sys.modules, {"llama_cpp": None}):
            with self.assertRaisesRegex(RuntimeError, "llama-cpp-python"):
                models.generate_local(self.request, str(self.model_path))

    def test_oversized_request_rejected_before_loading(self):
        request = Request("LENS", "é" * 16_000)
        with patch.object(models, "_load_model") as load:
            with self.assertRaisesRegex(ValueError, "Shorten the project description"):
                models.generate_local(request, str(self.model_path))
        load.assert_not_called()

    def test_model_loading_error_is_actionable(self):
        constructor = Mock(side_effect=ValueError("invalid GGUF"))
        runtime = SimpleNamespace(Llama=constructor)
        with patch.dict(sys.modules, {"llama_cpp": runtime}):
            with self.assertRaisesRegex(RuntimeError, "Could not load local GGUF model .*invalid GGUF"):
                models.generate_local(self.request, str(self.model_path))

    def test_generation_failure_and_invalid_response(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            ValueError("context window exceeded"),
            {"choices": []},
            {"choices": [{"message": {"content": "invalid"}}]},
        ]
        with patch.object(models, "_load_model", return_value=model):
            with self.assertRaisesRegex(RuntimeError, "context window exceeded"):
                models.generate_local(self.request, str(self.model_path))
            for _ in range(2):
                with self.assertRaisesRegex(RuntimeError, "did not return a valid list"):
                    models.generate_local(self.request, str(self.model_path))


if __name__ == "__main__":
    unittest.main()
