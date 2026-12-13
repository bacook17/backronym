"""Verify serving prompt parity without loading a model or external tokenizer."""

from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_local
    import v2_template


class TemplateTest(unittest.TestCase):
    def setUp(self):
        self.projects = v2.load(v2.PROJECTS)
        self.chats = list(v2.prompts(self.projects)["cases"].values())
        self.tokenizer = Mock(eos_token_id=2, chat_template="source")
        self.tokenizer.apply_chat_template.return_value = "upstream"
        self.tokenizer.encode.return_value = [3, 7]
        self.tokenizer.backend_tokenizer.to_str.return_value = "vocabulary"
        self.model = Mock(metadata={"tokenizer.chat_template": "local"}, chat_handler=None)
        self.model.token_eos.return_value = 2
        self.model.token_bos.return_value = -1
        self.model.detokenize.return_value = b"stop"
        self.model.tokenize.return_value = [3, 7]
        self.model.n_ctx.return_value = 898
        self.model.create_chat_completion.side_effect = ValueError("empty")
        self.formatter = Mock(return_value=Mock(prompt="rendered", added_special=True))
        self.module = Mock()
        self.module.Jinja2ChatFormatter.return_value = self.formatter
        modules = patch.dict(sys.modules, {"llama_cpp.llama_chat_format": self.module})
        modules.start()
        self.addCleanup(modules.stop)
        loader = patch.object(v2_template, "local_tokenizer", return_value=(self.tokenizer, "local"))
        loader.start()
        self.addCleanup(loader.stop)

    def record(self):
        return v2_local.record(self.model, self.projects, "base", "a"*64, tokenizer=Path("local"))

    def test_verify_then_use_the_checked_prompts_and_restore_handler(self):
        run = self.record()
        self.assertEqual(run["prompt_tokens_sha256"], v2.digest([[3, 7]]*6))
        self.assertEqual(self.formatter.call_count, 6)
        self.model.tokenize.assert_called_with(b"rendered", add_bos=False, special=True)
        self.formatter.assert_called_with(messages=self.chats[-1], enable_thinking=False)
        self.tokenizer.apply_chat_template.assert_called_with(
            self.chats[-1], tokenize=False, add_generation_prompt=True, enable_thinking=False)
        self.assertIsNone(self.model.chat_handler)
        checked = self.module.chat_formatter_to_chat_completion_handler.call_args.args[0]
        self.assertIs(checked(messages=self.chats[0]), self.formatter.return_value)
        with self.assertRaises(KeyError):
            checked(messages=[])
        self.assertEqual(self.model.create_chat_completion.call_count, 6)

    def test_failure_on_final_prompt_prevents_every_call(self):
        self.model.tokenize.side_effect = [[3, 7]]*5 + [[3, 8]]
        with self.assertRaisesRegex(ValueError, "differs"):
            self.record()
        self.assertIsNone(self.model.chat_handler)
        self.model.create_chat_completion.assert_not_called()

    def test_eos_and_reply_space(self):
        self.model.token_eos.return_value = 3
        with self.assertRaisesRegex(ValueError, "End token"):
            self.record()
        self.model.token_eos.return_value = 2
        self.model.n_ctx.return_value = 897
        with self.assertRaisesRegex(ValueError, "context"):
            self.record()
        self.model.create_chat_completion.assert_not_called()

    def test_do_not_mix_template_conditions(self):
        run = self.record()
        report = v2.evaluate(self.projects, run)
        other = v2_local.record(self.model, self.projects, "base", "b"*64)
        with self.assertRaisesRegex(ValueError, "templates"):
            v2.check_comparison([report, v2.evaluate(self.projects, other)], False)
        with self.assertRaisesRegex(ValueError, "tokens"):
            v2.check_comparison([report, dict(report, prompt_tokens_sha256="b"*64)], False)
        v2.check_comparison([report, v2.evaluate(self.projects, dict(other, stage="frontier"))], False)
        for key in ("template", "prompt_tokens_sha256"):
            invalid = run.copy()
            del invalid[key]
            with self.assertRaisesRegex(ValueError, "fingerprints"):
                v2.evaluate(self.projects, invalid)
