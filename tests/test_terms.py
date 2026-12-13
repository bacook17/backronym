import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from backronym import Request, models
from backronym.terms import build_term_prompt, extract_terms, parse_terms


BRIEF = 'Track rapid color evolution of "gamma-ray burst afterglows" using optical photometry.'
RESPONSE = {
    "actions": ["track", "rather track"],
    "subjects": ["Afterglows", "color evolution", "glows", "supernovae"],
    "modifiers": ["rapid", "OPTICAL", "optical", "rapid color"],
    "methods": ["optical photometry", "radio photometry"],
}


class TermPromptTests(unittest.TestCase):
    def test_uses_only_description(self):
        request = Request("TRACE", BRIEF, locks=("Locked Phrase",), banned=("Excluded Phrase",))
        prompt = build_term_prompt(request)
        self.assertEqual(json.loads(prompt.rsplit("Brief: ", 1)[1]), BRIEF)
        self.assertEqual(prompt, build_term_prompt(Request("OTHER", BRIEF, max_internal=0)))
        self.assertNotIn("TRACE", prompt)
        self.assertNotIn("Locked Phrase", prompt)
        self.assertNotIn("Excluded Phrase", prompt)
        with self.assertRaisesRegex(ValueError, "nonempty"):
            build_term_prompt(Request("TRACE", " "))

    def test_parse_plain_or_fenced_term_arrays(self):
        payload = json.dumps(RESPONSE)
        self.assertEqual(parse_terms(payload), RESPONSE)
        self.assertEqual(parse_terms(f"```JSON\n{payload}\n```"), RESPONSE)
        empty = {field: [] for field in RESPONSE}
        self.assertEqual(parse_terms(json.dumps(empty)), empty)

    def test_rejects_malformed_term_arrays(self):
        responses = [
            "invalid",
            "{}",
            json.dumps(RESPONSE | {"extra": []}),
            json.dumps(RESPONSE | {"subjects": "afterglows"}),
            json.dumps(RESPONSE | {"subjects": [None]}),
            json.dumps(RESPONSE | {"subjects": [" "]}),
        ]
        for text in responses:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "Term response"):
                parse_terms(text)


class LocalTermTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.model_path = Path(directory.name) / "stub.gguf"
        self.model_path.touch()
        self.request = Request("TRACE", BRIEF)

    def test_shared_runtime_and_exact_source_spans(self):
        model = Mock()

        def complete(**settings):
            self.assertTrue(models._MODEL_LOCK.locked())
            self.assertEqual(settings["seed"], 42)
            self.assertEqual(settings["temperature"], 0.0)
            self.assertLess(settings["max_tokens"], models._RESPONSE_TOKENS)
            self.assertEqual(settings["messages"], [
                {"role": "user", "content": build_term_prompt(self.request)}
            ])
            self.assertEqual(settings["response_format"]["type"], "json_object")
            schema = settings["response_format"]["schema"]
            self.assertEqual(set(schema["required"]), set(RESPONSE))
            self.assertFalse(schema["additionalProperties"])
            return {"choices": [{"message": {"content": json.dumps(RESPONSE)}}]}

        model.create_chat_completion.side_effect = complete
        with patch.object(models, "_load_model", return_value=model) as load:
            self.assertEqual(extract_terms(self.request, str(self.model_path)), {
                "actions": ["Track"],
                "subjects": ["afterglows", "color evolution"],
                "modifiers": ["rapid", "optical"],
                "methods": ["optical photometry"],
            })
        load.assert_called_once_with(str(self.model_path.resolve()))

    def test_missing_file_and_malformed_completion(self):
        with patch.object(models, "_load_model") as load:
            with self.assertRaisesRegex(ValueError, "Cannot access local GGUF model"):
                extract_terms(self.request, str(self.model_path.with_name("missing.gguf")))
            load.assert_not_called()
            load.return_value.create_chat_completion.return_value = {"choices": []}
            with self.assertRaisesRegex(RuntimeError, "valid term arrays"):
                extract_terms(self.request, str(self.model_path))
