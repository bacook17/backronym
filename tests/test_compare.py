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

    def test_reports_an_unavailable_gguf_without_losing_the_heuristic(self):
        model = self.directory / "missing.gguf"
        result = self.compare("--model", model)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["model_path"], str(model))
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
