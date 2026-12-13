"""Check the opt-in local experiment without model weights."""

from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch

from backronym.align import align

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_initials
    import v2_local


class InitialsTest(unittest.TestCase):
    def setUp(self):
        self.projects = v2.load(v2.PROJECTS)
        self.plain = v2.prompts(self.projects)

    def test_only_the_title_schema_changes(self):
        trial = v2.prompts(self.projects, initials=True)
        self.assertEqual(trial["cases"], self.plain["cases"])
        self.assertNotEqual(trial["suite_sha256"], self.plain["suite_sha256"])
        self.assertEqual(trial["prompt"]["base_suite_sha256"], self.plain["suite_sha256"])
        examples = {
            "TIDE": "Tracking Infrared Disk Emission",
            "SPIN": "Survey of Pulsars in Nebulae",
            "SNOW": "Spectroscopic Notes on Water",
            "VEIL": "Velocities of Expanding Ionized Layers",
            "DUST": "Detecting Unresolved Stellar Transits",
            "FLUX": "Flare Lengths of Ultracool Dwarfs in X-rays",
        }
        for project in self.projects:
            target = project["target"]
            rule = trial["rules"][target]
            pattern = rule["schema"]["properties"]["reviews"]["items"]["properties"]["phrase"].pop("pattern")
            self.assertEqual(rule, self.plain["rules"][target])
            phrase = examples[target]
            self.assertIsNotNone(re.fullmatch(pattern, phrase))
            self.assertIsNotNone(align(target, phrase, project["max_internal"]))
            self.assertIsNone(re.fullmatch(pattern, "Wrong " + phrase))
            if target == "TIDE":
                self.assertIsNone(re.fullmatch(pattern, "Tracking Some Infrared Disk Emission"))

    def test_initials_are_isolated_from_other_conditions(self):
        model = Mock()
        model.create_chat_completion.side_effect = ValueError("no response")
        with self.assertRaises(ValueError):
            v2_local.record(model, self.projects[:1], "base", "a" * 64, initials=True)
        with self.assertRaises(ValueError):
            v2_local.record(model, self.projects, "base", "a" * 64, initials=True, demonstrations=True)
        model.create_chat_completion.assert_not_called()
        with patch.object(v2_local, "compile_grammar", return_value=("grammar", "b" * 64)):
            run = v2_local.record(model, self.projects, "base", "a" * 64, initials=True)
        for call in model.create_chat_completion.call_args_list:
            self.assertEqual(call.kwargs["grammar"], "grammar")
            self.assertNotIn("response_format", call.kwargs)
        run["runtime"] = {"llama_cpp": "test", "context": 4096}
        report = v2.evaluate(self.projects, run)
        self.assertEqual(report["totals"]["errors"], 6)
        baseline = v2_local.record(model, self.projects, "base", "a" * 64)
        baseline["runtime"] = run["runtime"]
        first = v2.evaluate(self.projects, baseline)
        v2.check_comparison([first, report], False, compare_initials=True)
        for mode in (False, True):
            with self.assertRaises(ValueError):
                v2.check_comparison([first, report], mode)
        with self.assertRaises(ValueError):
            v2.check_comparison([first, dict(report, checkpoint="c" * 64)], False, compare_initials=True)
        for field in ("base_suite_sha256", "messages_sha256"):
            altered = dict(report, prompt={**report["prompt"], field: "different"})
            with self.assertRaisesRegex(ValueError, "Mismatched"):
                v2.check_comparison([first, altered], False, compare_initials=True)
        run["runtime"]["gguf_file_type"] = "15"
        staged = dict(run, stage="naming", checkpoint="c" * 64)
        control = v2.evaluate(self.projects, run)
        v2.check_comparison([control, v2.evaluate(self.projects, staged)], False)
        staged["grammar_sha256"] = dict(staged["grammar_sha256"], SPIN="d" * 64)
        with self.assertRaisesRegex(ValueError, "grammar"):
            v2.check_comparison([control, v2.evaluate(self.projects, staged)], False)
        del run["grammar_sha256"]["SPIN"]
        with self.assertRaises(ValueError):
            v2.evaluate(self.projects, run)

    def test_optional_local_grammar_conversion_without_weights(self):
        try:
            import llama_cpp
        except ModuleNotFoundError as exc:
            if exc.name != "llama_cpp":
                raise
            self.skipTest("Optional local runtime is not installed.")
        trial = v2.prompts(self.projects, initials=True)
        hashes = set()
        for rule in trial["rules"].values():
            grammar, fingerprint = v2_initials.compile_grammar(rule["schema"])
            self.assertIsInstance(grammar, llama_cpp.LlamaGrammar)
            hashes.add(fingerprint)
        self.assertEqual(len(hashes), len(self.projects))

    def test_generic_json_fallback_rejected_before_inference(self):
        module = Mock()
        module.json_schema_to_gbnf.return_value = "root ::= object"
        model = Mock()
        with patch.dict(sys.modules, {"llama_cpp.llama_grammar": module}):
            with self.assertRaisesRegex(ValueError, "initials rule"):
                v2_local.record(model, self.projects, "base", "a" * 64, initials=True)
        model.create_chat_completion.assert_not_called()
