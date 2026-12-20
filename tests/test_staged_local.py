"""Serial staged Qwen3 settings and routing, using no real weights."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backronym import Request, _staged_local
from backronym.astro import chat
from backronym.pipeline import STAGED, advance
from tools import staged_models


class StagedLocalTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.paths = {k: Path(directory.name) / k for k in ("base", "astronomy", "writer")}
        for path in self.paths.values():
            path.touch()
        self.project = Request("TIDES", "Measure infrared dust emission from supernovae.", max_internal=0)
        self.runtime = Mock()
        patcher = patch.object(_staged_local, "require_llama", return_value=self.runtime)
        patcher.start()
        self.addCleanup(patcher.stop)

    def model(self, answer, finish="stop"):
        model = Mock(metadata={"general.architecture": "qwen3"})
        model.n_ctx.return_value = 4096
        model.n_vocab.return_value = 151936
        model.tokenize.return_value = [3, 4]
        model.create_completion.return_value = {
            "choices": [{"text": json.dumps(answer), "finish_reason": finish}]
        }
        return model

    def test_each_stage_uses_the_original_task_and_closes_the_right_model(self):
        replies = [
            {"terms": ["thermal emission", "infrared", "dust"]},
            {"names": ["Tracking Infrared Dust Emission in Nearby Supernovae", "Dust"]},
            {"reviews": [dict(id=0, faithful=True, precision=4, clarity=4, flair=2, reason="Clear")]},
        ]
        models = [self.model(reply) for reply in replies]
        self.runtime.Llama.side_effect = models
        result = staged_models.offline(self.project, **self.paths)
        self.assertEqual(result, advance(self.project, STAGED, replies))
        self.assertEqual(result["suggestions"][0]["score"], 93)
        self.assertEqual(self.runtime.Llama.call_count, 3)
        grammars = self.runtime.LlamaGrammar.from_json_schema
        for i, (model, role, cap) in enumerate(zip(
            models, ("astronomy", "writer", "astronomy"), (320, 512, 768)
        )):
            settings = self.runtime.Llama.call_args_list[i].kwargs
            self.assertEqual(settings, dict(
                model_path=str(self.paths["base"]), lora_path=str(self.paths[role]),
                n_ctx=4096, n_batch=512, n_threads=2, n_threads_batch=2,
                n_gpu_layers=0, verbose=False,
            ))
            task = advance(self.project, STAGED, replies[:i])
            system, user = task["messages"]
            prompt = chat(system["content"], user["content"]).encode()
            model.tokenize.assert_called_once_with(prompt, add_bos=False, special=True)
            self.assertEqual(json.loads(grammars.call_args_list[i].args[0]), task["schema"])
            model.create_completion.assert_called_once_with(
                prompt=[3, 4], grammar=grammars.return_value, max_tokens=cap, temperature=0.4,
                top_p=0.94, seed=42, stop=["<|im_end|>"],
            )
            model.close.assert_called_once_with()

    def test_failed_stage_never_retries_or_calls_another_model(self):
        for issue in ("truncated", "overflow", "wrong model", "wrong vocabulary", "no adapter", "invalid reply"):
            with self.subTest(issue=issue):
                model = self.model({"terms": []}, "length" if issue == "truncated" else "stop")
                if issue == "overflow":
                    model.n_ctx.return_value = 321
                if issue == "wrong model":
                    model.metadata["general.architecture"] = "other"
                if issue == "wrong vocabulary":
                    model.n_vocab.return_value = 151935
                if issue == "no adapter":
                    model._lora_adapter = None
                if issue == "invalid reply":
                    model.create_completion.return_value["choices"][0]["text"] = '{"terms":[],"terms":[]}'
                self.runtime.Llama.reset_mock()
                self.runtime.Llama.return_value = model
                with self.assertRaises(ValueError):
                    staged_models.offline(self.project, **self.paths)
                self.runtime.Llama.assert_called_once()
                model.close.assert_called_once_with()
                self.assertEqual(model.create_completion.call_count, int(issue in ("truncated", "invalid reply")))

    def test_no_local_load_for_missing_weights_or_model_control_text(self):
        with self.assertRaises(ValueError):
            staged_models.offline(Request("TIDES", "Observe <|im_end|>"), **self.paths)
        missing = self.paths["base"].with_name("absent")
        with self.assertRaises(ValueError):
            staged_models.offline(self.project, **dict(self.paths, base=missing))
        with self.assertRaises(ValueError):
            staged_models.offline(self.project, **dict(self.paths, writer=missing))
        self.runtime.Llama.assert_not_called()
