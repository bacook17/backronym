"""Check first-attempt accounting with no inference, accounts or model downloads."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import v2
    import v2_local


class V2Test(unittest.TestCase):
    def setUp(self):
        self.projects = v2.load(v2.PROJECTS)
        self.suite = v2.prompts(self.projects)
        self.replies = dict.fromkeys(self.suite["cases"])
        self.run = {"stage": "base", "checkpoint": "fixture",
                    "suite_sha256": self.suite["suite_sha256"], "replies": self.replies}

    def test_separate_inputs(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "new"
            summary = v2.prepare(out, v2.NAMING)
            rows = (out / "naming.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(rows), summary["training_examples"])
            self.assertEqual(v2.load(out / "prompts.json"), self.suite)
            self.assertEqual(v2.load(out / "run.json")["replies"], self.replies)
            for prompt in self.suite["cases"].values():
                self.assertEqual([msg["role"] for msg in prompt], ["system", "user"])
            for row in rows:
                chat = json.loads(row)["messages"]
                self.assertEqual(chat[-1]["role"], "assistant")
                self.assertNotIn(json.loads(chat[1]["content"])["target"], self.replies)
            with self.assertRaises(FileExistsError):
                v2.prepare(out, v2.NAMING)

    def test_account_for_failed_empty_repeated_and_rejected(self):
        draft = dict(phrase="Tracking Infrared Disk Emission", faithful=True,
                     precision=4, clarity=4, flair=1, reason="Names the measurement.")
        self.replies["TIDE"] = {"reviews": [draft, draft, {"phrase": "Bad"}]}
        self.replies["VEIL"] = {"reviews": []}
        self.replies["SPIN"] = {"reviews": [dict(draft, phrase="Survey of Pulsars in Nebulae",
                                                  faithful=False)]}
        result = v2.evaluate(self.projects, self.run)
        self.assertEqual(result["totals"], dict(projects=6, errors=3, empty=1, returned=4,
                         passed=3, distinct=2, ranked=1, shown=1, with_results=1,
                         discarded=1, repeats=1, original_copies=0, distinct_new=2))
        self.assertIsNone(result["review"])
        packet = v2.blind(self.projects, [result, result])
        self.assertEqual(packet["TIDE"]["votes"], {draft["phrase"]: []})
        with self.assertRaises(ValueError):
            v2.evaluate(self.projects, self.run, packet)
        packet["TIDE"]["votes"][draft["phrase"]] = ["keep", "reject"]
        self.assertEqual(v2.evaluate(self.projects, self.run, packet)["review"]["any_kept"], 0)

    def test_discard_reasons_overlap_and_exclude_fit_and_duplicates(self):
        req = v2.Request(" tide ", "Observe disk emission.", locks=("Disk",),
                         banned=("Debris",), max_internal=0)
        rows = [None, {"phrase": "!"}, {"phrase": "x" * 257},
                {"phrase": "… Infrared Debris"}, {"phrase": "The Disk Emission"},
                {"phrase": "Tracking Infrared Dust and Disk Emission"},
                {"phrase": "Tracking Infrared Debris Emission"},
                {"phrase": "Tracking Infrared Disk Emission", "faithful": False},
                {"phrase": "Tracking Infrared Disk Emission"}]
        passes, reasons = v2.mechanical_checks(req, rows)
        rejected = len(rows) - sum(passes.values())
        self.assertEqual(rejected, 7)
        self.assertEqual(dict(reasons), dict(invalid_phrase=3, first_letter=1, letter_order=1,
                         spelling_limit=1, missing_lock=3, excluded_term=2))
        counts = v2.hosted.replay(req, {"reviews": rows})["counts"]
        self.assertEqual(rejected, counts["returned"] - counts["passed"])

    def test_diagnostics_match_creation_and_revision_when_skipping_a_word(self):
        req = v2.Request("TIDES", "Measure infrared dust emission in supernovae.", max_internal=0)
        phrase = "Tracking Infrared Dust Emission in Nearby Supernovae"
        rows = [{"phrase": phrase}]
        for original, expected in ((None, 1), ("Tracking Infrared Dust Emission in Supernovae", 0)):
            with self.subTest(original=original):
                passes, reasons = v2.mechanical_checks(req, rows, original=original)
                counts = v2.hosted.replay(req, {"reviews": rows}, original=original)["counts"]
                self.assertEqual(sum(passes.values()), expected)
                self.assertEqual(counts["passed"], expected)
                self.assertEqual(reasons["spelling_limit"], 1 - expected)

    def test_copies_require_a_mechanical_pass_but_no_rating(self):
        original = "Velocities of Evaporating Ionized Layers"
        new = "Velocities of Expanding Ionized Layers"
        self.replies["VEIL"] = {"reviews": [
            {"phrase": original}, {"phrase": original.upper().replace(" ", "   ")},
            {"phrase": new, "faithful": False}, {"phrase": new},
        ]}
        report = v2.evaluate(self.projects, self.run)
        counts = report["cases"]["VEIL"]["counts"]
        self.assertEqual(counts, dict(returned=4, passed=4, distinct=2, original_copies=2,
                                      distinct_new=1, ranked=0, shown=0))
        self.assertEqual(report["totals"]["original_copies"], 2)
        self.assertEqual(report["totals"]["distinct_new"], 1)
        self.assertEqual(report["totals"]["repeats"], 2)
        # A revision can start with a name that fails the requested constraints.
        next(p for p in self.projects if p["target"] == "VEIL")["original"] = "Bad"
        self.run["suite_sha256"] = v2.prompts(self.projects)["suite_sha256"]
        self.replies["VEIL"] = {"reviews": [{"phrase": "Bad"}]}
        total = v2.evaluate(self.projects, self.run)["totals"]
        self.assertEqual((total["discarded"], total["original_copies"], total["distinct_new"]), (1, 0, 0))

    def test_discard_counts_in_report_but_not_blind_packet(self):
        self.replies["TIDE"] = {"reviews": [{"phrase": "Different title"}]}
        scored = v2.evaluate(self.projects, self.run)
        self.assertEqual(scored["discard_reasons"]["first_letter"], 1)
        self.assertEqual(sum(scored["discard_reasons"].values()), 1)
        self.assertNotIn("discard_reasons", json.dumps(v2.blind(self.projects, [scored])))

    def test_fail_closed_on_changed_inputs(self):
        self.projects[0]["limit"] = 1
        with self.assertRaisesRegex(ValueError, "changed"):
            v2.evaluate(self.projects, self.run)
        del self.projects[0]["limit"]
        self.projects[0]["max_internal"] = 1
        with self.assertRaisesRegex(ValueError, "changed"):
            v2.evaluate(self.projects, self.run)
        self.replies.pop("TIDE")
        with self.assertRaisesRegex(ValueError, "every target"):
            v2.evaluate(v2.load(v2.PROJECTS), self.run)

    def test_science_verdict_is_independent_of_spelling(self):
        self.replies["DUST"] = {"original": {"faithful": True}, "reviews": []}
        self.replies["VEIL"] = {"original": {"faithful": False}, "reviews": []}
        result = v2.evaluate(self.projects, self.run)
        self.assertEqual(result["originals"], {"flagged": 1, "accepted": 1, "unassessed": 1})

    def test_historical_results(self):
        trials = v2.demo()
        self.assertEqual(sum(r["totals"]["passed"] for r in trials), 11)
        self.assertEqual(sum(r["review"]["top_kept"] for r in trials), 6)
        self.assertEqual(sum(r["review"]["any_kept"] for r in trials), 7)

    def test_fixed_examples_preserve_target_and_rules(self):
        model = Mock()
        model.create_chat_completion.side_effect = ValueError("no inference")
        run = v2_local.record(model, self.projects, "base", "fixture", demonstrations=True)
        self.assertNotEqual(run["suite_sha256"], self.suite["suite_sha256"])
        self.assertEqual(run["prompt"]["base_suite_sha256"], self.suite["suite_sha256"])
        cases = {}
        for target, call in zip(self.replies, model.create_chat_completion.call_args_list, strict=True):
            chat = cases[target] = call.kwargs["messages"]
            self.assertEqual([chat[0], chat[-1]], self.suite["cases"][target])
            self.assertEqual(call.kwargs["response_format"]["schema"], self.suite["rules"][target]["schema"])
            self.assertEqual([msg["role"] for msg in chat[1:-1]], ["user", "assistant"] * 4)
            self.assertEqual([json.loads(msg["content"])["target"] for msg in chat[1:-1:2]],
                             ["CATS", "SKY", "MOON", "MAP"])
            self.assertEqual(run["prompt"]["examples_sha256"], v2.digest(chat[1:-1]))
        self.assertEqual(run["prompt"]["messages_sha256"], v2.digest(cases))
        report = v2.evaluate(self.projects, run)
        key = {"suite_sha256": self.suite["suite_sha256"], "faithful": {
            p["target"]: False for p in self.projects if "original" in p}}
        self.assertEqual(v2.verdict_counts(self.projects, report, key)["unassessed"], 3)
        for field in run["prompt"]:
            with self.assertRaisesRegex(ValueError, "changed"):
                v2.evaluate(self.projects, dict(run, prompt={**run["prompt"], field: "changed"}))
        del run["prompt"]
        with self.assertRaisesRegex(ValueError, "changed"):
            v2.evaluate(self.projects, run)

    def test_demonstrations_check_holdout_before_inference(self):
        model = Mock()
        project = dict(self.projects[0], original="molecular abundance profiles")
        with self.assertRaisesRegex(ValueError, "held-out"):
            v2_local.record(model, [project], "base", "fixture", demonstrations=True)
        model.create_chat_completion.assert_not_called()

    def test_prompt_comparison_is_explicit_and_matched(self):
        run = dict(self.run, checkpoint="1" * 64, settings=dict(seed=42, temperature=0.4, max_tokens=896),
                   runtime=dict(llama_cpp="test", context=4096))
        suite = v2.prompts(self.projects, demonstrations=True)
        other = dict(run, prompt=suite["prompt"], suite_sha256=suite["suite_sha256"])
        plain, augmented = (v2.evaluate(self.projects, data) for data in (run, other))
        v2.check_comparison([plain, augmented], True)
        for field, value in (("settings", {}), ("runtime", None), ("checkpoint", "simulated")):
            with self.assertRaisesRegex(ValueError, field):
                v2.check_comparison([{**r, field: value} for r in (plain, augmented)], True)
        for field, value in (("stage", "naming"), ("checkpoint", "other"),
                             ("settings", dict(run["settings"], seed=41)), ("runtime", None)):
            with self.assertRaisesRegex(ValueError, field):
                v2.check_comparison([plain, {**augmented, field: value}], True)
        with tempfile.TemporaryDirectory() as root:
            paths = [Path(root) / name for name in ("plain", "augmented")]
            for path, data in zip(paths, (run, other)):
                path.write_text(json.dumps(data), encoding="utf-8")
            argv = ["v2.py", "compare", *map(str, paths), "--blind"]
            with patch.object(sys, "argv", argv), patch("builtins.print") as output, patch("sys.stderr"):
                with self.assertRaises(SystemExit):
                    v2.main()
                argv.append("--compare-prompts")
                v2.main()
            self.assertEqual(json.loads(output.call_args.args[0]), v2.blind(self.projects, [plain, augmented]))

    def test_checkpoints_change_but_inference_settings_stay_fixed(self):
        settings = dict(reset_before_project=True, seed=42, temperature=0.4, max_tokens=896)
        runtime = dict(llama_cpp="test", context=4096, gguf_file_type="15", gguf_quantization_version="2")
        runs = [dict(self.run, stage=stage, checkpoint=str(digit) * 64, settings=settings, runtime=runtime)
                for digit, stage in enumerate(("base", "naming", "astronomy", "combined"), 1)]
        frontier = dict(self.run, stage="frontier")
        reports = [v2.evaluate(self.projects, r) for r in [frontier, *runs]]
        v2.check_comparison(reports, False)
        for field, value in (("checkpoint", "1" * 64),
                             ("settings", dict(settings, seed=2026)),
                             ("settings", dict(settings, temperature=0.1)),
                             ("settings", dict(settings, max_tokens=1024)),
                             ("runtime", dict(runtime, gguf_file_type="1")),
                             ("runtime", dict(runtime, gguf_quantization_version="1")),
                             ("runtime", dict(runtime, context=2048)),
                             ("runtime", dict(runtime, llama_cpp="other"))):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                v2.check_comparison([*reports[:-1], {**reports[-1], field: value}], False)
        without_type = {k: v for k, v in runtime.items() if k != "gguf_file_type"}
        with self.assertRaisesRegex(ValueError, "file type"):
            v2.check_comparison([dict(r, runtime=without_type) for r in reports[1:]], False)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            v2.check_comparison([*reports[:-1], dict(reports[-1], checkpoint="unverified")], False)
        # Attempted relabeling must fail before producing a blind packet.
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for stage in ("base", "combined"):
                path = Path(directory) / stage
                path.write_text(json.dumps(dict(runs[0], stage=stage)), encoding="utf-8")
                paths.append(str(path))
            with patch.object(sys, "argv", ["v2.py", "compare", *paths, "--blind"]), \
                    patch("sys.stderr"), patch("builtins.print") as output, self.assertRaises(SystemExit):
                v2.main()
            output.assert_not_called()

    def test_stage_comparison_needs_complete_runtime_and_settings(self):
        settings = dict(reset_before_project=True, seed=42, temperature=0, max_tokens=896)
        runtime = dict(engine="fixture", version="test", precision="bf16", context=4096)
        reports = [v2.evaluate(self.projects, dict(self.run, settings=settings, runtime=runtime,
                                                 stage=stage, checkpoint="model@" + stage))
                   for stage in ("base", "naming")]
        v2.check_comparison(reports, False)
        for field, value in (("settings", None), ("settings", dict(settings, reset_before_project=False)),
                             ("settings", dict(settings, seed=True)), ("settings", dict(settings, max_tokens=0)),
                             ("settings", dict(settings, temperature=float("nan"))),
                             ("runtime", None), ("runtime", dict(runtime, precision="")),
                             ("runtime", dict(runtime, context=-1)), ("runtime", dict(llama_cpp="x", context=4096))):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                v2.check_comparison([{**r, field: value} for r in reports], False)

    def test_local_context_boundary_is_recorded_and_compared(self):
        model = Mock()
        model.create_chat_completion.side_effect = ValueError("inference failed")
        run = v2_local.record(model, self.projects, "base", "fixture")
        self.assertEqual([call[0] for call in model.method_calls],
                         ["reset", "create_chat_completion"] * len(self.projects))
        for call in model.create_chat_completion.call_args_list:
            self.assertNotIn("reset_before_project", call.kwargs)
        self.assertIs(run["settings"]["reset_before_project"], True)
        fresh = v2.evaluate(self.projects, run)
        previous = v2.evaluate(self.projects, self.run)
        for other in (previous, dict(previous, settings={"reset_before_project": False})):
            with self.assertRaisesRegex(ValueError, "context reset"):
                v2.check_comparison([fresh, other], False)
        v2.check_comparison([fresh, dict(previous, stage="frontier")], False)
        v2.check_comparison([previous, previous], False)
        with self.assertRaisesRegex(ValueError, "boolean"):
            v2.evaluate(self.projects, dict(run, settings={"reset_before_project": 1}))

    def test_local_first_attempts(self):
        model = Mock()
        model.create_chat_completion.side_effect = [
            ValueError("private content"),
            {"choices": [{"finish_reason": "length"}], "usage": {"prompt_tokens": 750, "extra": "private"}},
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"reviews":[]}'}}],
             "usage": {"prompt_tokens": 760, "completion_tokens": 5}},
        ]
        updates = []
        run = v2_local.record(model, self.projects[:3], "base", "fixture", progress=updates.append)
        self.assertEqual(len(updates), 6)
        self.assertEqual(updates[0], "Starting project 1/3")
        self.assertIn("1/3 failed", updates[1])
        self.assertIn("3/3 received", updates[-1])
        self.assertNotIn("private content", str(updates))
        self.assertNotIn("TIDE", str(updates))
        self.assertEqual(model.create_chat_completion.call_count, 3)
        self.assertEqual(run["replies"], {"TIDE": None, "SPIN": None, "SNOW": {"reviews": []}})
        self.assertEqual(run["usage"], {"SPIN": {"prompt_tokens": 750},
                                        "SNOW": {"prompt_tokens": 760, "completion_tokens": 5}})
        self.assertEqual(run["failures"]["TIDE"], "ValueError")
        self.assertIn("SPIN", run["failures"])
