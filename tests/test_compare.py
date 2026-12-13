import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from backronym import Request, generate
from backronym.models import build_prompt


SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "compare.py"
FRIDAY = "Fitting Radio Interferometric Data with Autodiff in Python"


class CompareTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)

    def compare(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_exports_the_same_prompts_and_refuses_an_existing_directory(self):
        output = self.directory / "prompts"
        exported = self.compare("--export-prompts", output)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertEqual(exported.stdout, "")
        self.assertEqual(
            sorted(path.name for path in output.iterdir()),
            [f"{target}.prompt.txt" for target in ("DUST", "FRIDAY", "LENS", "ORBIT", "PULSE")],
        )

        report = self.compare()
        self.assertEqual(report.returncode, 0, report.stderr)
        for brief in json.loads(report.stdout)["briefs"]:
            request = Request(**brief["request"])
            self.assertEqual(
                (output / f"{request.target}.prompt.txt").read_text(encoding="utf-8"),
                build_prompt(request),
            )
            run, = brief["runs"]
            expected = generate(request).candidates
            self.assertEqual(run["source"], "heuristic")
            self.assertEqual(run["raw_count"], len(run["raw_proposals"]))
            self.assertEqual(run["verified_count"], len(expected))
            self.assertEqual(
                [candidate["phrase"] for candidate in run["validated_results"]],
                [candidate.phrase for candidate in expected],
            )
            self.assertGreaterEqual(run["elapsed_seconds"], 0)
        self.assertNotEqual(self.compare("--export-prompts", output).returncode, 0)

    def test_reports_verified_empty_and_failed_manual_answers(self):
        answer = f"```json\n{json.dumps([FRIDAY, FRIDAY, 'Fast Radio Interferometric Data'])}\n```\n"
        (self.directory / "FRIDAY.answers.json").write_bytes(answer.encode("utf-8"))
        (self.directory / "LENS.answers.json").write_text('["Wrong target"]', encoding="utf-8")
        (self.directory / "DUST.answers.json").write_text('{"candidates": []}', encoding="utf-8")
        (self.directory / "ORBIT.answers.json").write_text("malformed", encoding="utf-8")

        result = self.compare("--answers", self.directory, "--answers-model", "Example 1")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["answers_model"], "Example 1")
        runs = {brief["request"]["target"]: brief["runs"][1] for brief in report["briefs"]}
        friday = runs["FRIDAY"]
        self.assertEqual(friday["raw_response"], answer)
        self.assertEqual((friday["status"], friday["raw_count"], friday["verified_count"]), ("ok", 3, 1))
        candidate, = friday["validated_results"]
        self.assertEqual((candidate["rank"], candidate["phrase"], candidate["internal"]), (1, FRIDAY, 1))
        self.assertEqual("".join(FRIDAY[index] for index in candidate["positions"]).upper(), "FRIDAY")
        for target, count in (("LENS", 1), ("DUST", 0)):
            run = runs[target]
            self.assertEqual((run["status"], run["raw_count"], run["verified_count"]), ("empty", count, 0))
            self.assertEqual(run["validated_results"], [])
        for target in ("ORBIT", "PULSE"):
            run = runs[target]
            self.assertEqual(run["status"], "error")
            self.assertIn("error", run)
            self.assertIsNone(run["verified_count"])
        self.assertEqual(runs["ORBIT"]["raw_response"], "malformed")
        self.assertIsNone(runs["DUST"]["pass_rate"])
        self.assertEqual(runs["LENS"]["pass_rate"], 0)
        summary = report["summary"]["manual"]
        self.assertEqual((summary["ok_runs"], summary["empty_runs"], summary["error_runs"]), (1, 2, 2))
        self.assertEqual((summary["raw_count"], summary["pass_rate"], summary["unique_yield"]), (4, .5, .25))

    def test_reports_an_unavailable_gguf_without_losing_the_heuristic(self):
        model = self.directory / "missing.gguf"
        result = self.compare("--model", model)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["model_path"], str(model))
        self.assertEqual(report["summary"]["gguf"]["error_runs"], 5)
        self.assertIsNone(report["summary"]["gguf"]["unique_yield"])
        for brief in report["briefs"]:
            heuristic, gguf = brief["runs"]
            self.assertEqual(heuristic["source"], "heuristic")
            self.assertEqual((gguf["source"], gguf["status"]), ("gguf", "error"))
            self.assertIn(model.name, gguf["error"])

    def test_counts_unique_eligible_names_before_shortlisting(self):
        brief = self.directory / "briefs.json"
        brief.write_text(json.dumps([{"target": "AB", "description": "test",
                                     "limit": 1, "max_internal": 0}]), encoding="utf-8")
        (self.directory / "AB.answers.json").write_text(
            json.dumps(["Alpha Beta", "Alpha Binary", "alpha beta", "Gamma"]),
            encoding="utf-8",
        )
        result = self.compare("--briefs", brief, "--answers", self.directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        run = json.loads(result.stdout)["briefs"][0]["runs"][1]
        self.assertEqual((run["raw_count"], run["eligible_count"], run["verified_count"]), (4, 2, 1))
        self.assertEqual((run["passed_count"], run["rejected_count"]), (3, 1))
        self.assertEqual((run["duplicate_count"], run["omitted_count"]), (1, 1))
        self.assertEqual((run["pass_rate"], run["unique_yield"]), (.75, .5))

    def test_invalid_whitespace_variant_is_rejected_even_if_normalized_name_passes(self):
        drafts = [FRIDAY, FRIDAY.replace(" ", " " * 257)]
        (self.directory / "FRIDAY.answers.json").write_text(json.dumps(drafts), encoding="utf-8")
        result = self.compare("--answers", self.directory)
        summary = json.loads(result.stdout)["summary"]["manual"]
        self.assertEqual((summary["passed_count"], summary["rejected_count"], summary["duplicate_count"]),
                         (1, 1, 0))

    def test_recorded_first_five_draft_counts(self):
        examples = SCRIPT.parents[1] / "examples" / "baseline"
        for model, raw, passed, eligible, shown in (("astra", 44, 44, 44, 25), ("qwen", 35, 2, 1, 1)):
            with self.subTest(model=model):
                result = self.compare("--answers", examples / model)
                self.assertEqual(result.returncode, 0, result.stderr)
                counts = json.loads(result.stdout)["summary"]["manual"]
                self.assertEqual((counts["raw_count"], counts["passed_count"], counts["eligible_count"],
                                  counts["verified_count"]), (raw, passed, eligible, shown))
                self.assertEqual(counts["pass_rate"], passed / raw)
                self.assertEqual(counts["unique_yield"], eligible / raw)

    def test_term_replay_combines_offline_names_and_rejects_changed_briefs(self):
        examples = SCRIPT.parents[1] / "examples"
        recordings = examples / "terms" / "qwen.json"
        strict = examples / "strict.json"
        run = self.compare("--terms-replay", recordings, "--briefs", strict)
        self.assertEqual(run.returncode, 0, run.stderr)
        cases = {b["request"]["target"]: b["runs"] for b in json.loads(run.stdout)["briefs"]}
        for target in ("BOLD", "TRACE"):
            offline, combined = cases[target]
            self.assertEqual(combined["source"], "terms")
            self.assertTrue(combined["composed"])
            self.assertEqual(combined["validated_results"], offline["validated_results"])
        modified = json.loads(strict.read_text(encoding="utf-8"))[0]
        modified["description"] = "An unrelated project."
        path = self.directory / "modified.json"
        path.write_text(json.dumps([modified]), encoding="utf-8")
        failed = self.compare("--briefs", path, "--terms-replay", recordings)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("changed", json.loads(failed.stdout)["briefs"][0]["runs"][1]["error"])

    def test_all_saved_term_replies_match_their_prompts(self):
        examples = SCRIPT.parents[1] / "examples"
        recordings = examples / "terms" / "qwen.json"
        seen = set()
        for name in ("briefs", "strict", "baseline/extra", "new-briefs", "methods"):
            run = self.compare("--terms-replay", recordings, "--briefs", examples / f"{name}.json")
            self.assertEqual(run.returncode, 0, run.stderr)
            for brief in json.loads(run.stdout)["briefs"]:
                target = brief["request"]["target"]
                self.assertNotIn(target, seen)
                seen.add(target)
                self.assertNotEqual(brief["runs"][1]["status"], "error")
        self.assertEqual(seen, set(json.loads(recordings.read_text(encoding="utf-8"))))

    def test_term_mode_cannot_silently_replace_a_broken_model(self):
        run = self.compare("--terms-model", self.directory / "missing.gguf")
        self.assertEqual(run.returncode, 1)
        for item in json.loads(run.stdout)["briefs"]:
            baseline, error = item["runs"]
            self.assertNotEqual(baseline["status"], "error")
            self.assertEqual(error["status"], "error")
            self.assertIn("Cannot access local GGUF model", error["error"])
