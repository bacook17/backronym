"""Verify the Skill outside a checkout, without an installed package."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from backronym import Request, generate
from backronym.creation import create
from backronym.pipeline import STAGED, advance
from tools.check_skill_hosts import check_staged


ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "tools/build_skill.py"


class SkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        cls.market = cls.folder / "local marketplace"
        cls.plugin = cls.market / "plugins/backronym"
        cls.skill = cls.plugin / "skills/backronym"
        cls.checker = cls.skill / "scripts/check"
        cls.build = [sys.executable, "-ISB", str(BUILDER), str(cls.market)]
        subprocess.run(cls.build, check=True, capture_output=True, cwd=cls.folder)

    def check_batch(self, payload):
        if not isinstance(payload, bytes):
            payload = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return subprocess.run(
            [sys.executable, "-ISB", str(self.checker)], input=payload,
            capture_output=True, cwd=self.folder, timeout=20,
        )

    def test_install_layout(self):
        for host, path in (("claude", ".claude-plugin"), ("codex", ".agents/plugins")):
            index = json.loads((self.market / path / "marketplace.json").read_text(encoding="utf-8"))
            self.assertEqual(index["name"], "backronym-local")
            entry, = index["plugins"]
            expected = "./plugins/backronym"
            self.assertEqual(entry["source"], expected if host == "claude" else {
                "source": "local", "path": expected,
            })
            manifest = self.plugin / f".{host}-plugin/plugin.json"
            plugin = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(plugin["name"], "backronym")
            self.assertEqual(entry["name"], plugin["name"])
            self.assertEqual(plugin["license"], "MIT")
        self.assertEqual((self.plugin / "LICENSE").read_bytes(), (ROOT / "LICENSE").read_bytes())
        self.assertEqual((self.plugin / "README.md").read_bytes(), (ROOT / "skills/README.md").read_bytes())
        icon = (self.plugin / ".claude-plugin/icon.png").read_bytes()
        self.assertEqual(icon, (ROOT / "skills/backronym.png").read_bytes())
        self.assertTrue(icon.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertLess(len(icon), 2_000_000)
        self.assertEqual([int.from_bytes(icon[i:i+4], "big") for i in (16, 20)], [512, 512])
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), (ROOT / "skills/backronym/SKILL.md").read_bytes())
        package = self.checker / "backronym"
        modules = {
            "_payload.py", "_replay.py", "align.py", "pipeline.py", "review.py",
            "shortlist.py", "types.py", "verification.py",
        }
        self.assertEqual({p.name for p in package.iterdir()}, {"__init__.py", *modules})
        for module in modules:
            self.assertEqual((package / module).read_bytes(), (ROOT / "src/backronym" / module).read_bytes())
        # Keep private models, inference code and setup hooks out of both plugins.
        expected = {
            ".claude-plugin/icon.png", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
            "LICENSE", "README.md", "skills/backronym/SKILL.md", "skills/backronym/scripts/check/__main__.py",
        }
        expected.update(f"skills/backronym/scripts/check/backronym/{name}" for name in modules | {"__init__.py"})
        self.assertEqual({p.relative_to(self.plugin).as_posix() for p in self.plugin.rglob("*") if p.is_file()},
                         expected)

    def test_host_replay_runs_without_a_model_or_installed_package(self):
        check_staged(self.checker, cwd=self.folder)

    @unittest.skipUnless(sys.version_info >= (3, 11), "tomllib requires Python 3.11")
    def test_plugin_versions_match_the_python_build(self):
        import tomllib

        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        expected = project["version"].replace(".dev", "-dev.")
        for host in ("claude", "codex"):
            with self.subTest(host=host):
                manifest = self.plugin / f".{host}-plugin/plugin.json"
                self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["version"], expected)

    def test_rebuilding_preserves_previous_output(self):
        marker = self.market / "marker"
        marker.write_bytes(b"original")
        run = subprocess.run(self.build, cwd=self.folder, capture_output=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(marker.read_bytes(), b"original")

    def test_recorded_cases_match_independent_expectations_and_python_library(self):
        path = ROOT / "tests/fixtures/skill_checks.json"
        for case in json.loads(path.read_text(encoding="utf-8")):
            with self.subTest(target=case["target"]):
                accepted = case.pop("accepted")
                run = self.check_batch(case)
                self.assertEqual(run.returncode, 0, run.stderr)
                result = json.loads(run.stdout)
                names = case.pop("candidates")
                request = Request(description="test", **case)
                reference = generate(request, answers=json.dumps(names))
                self.assertCountEqual(
                    [c["phrase"] for c in result["candidates"]],
                    [" ".join(names[i].split()) for i in accepted],
                )
                for item in result["candidates"]:
                    phrase = item["phrase"]
                    positions = item["positions"]
                    self.assertEqual("".join(phrase[i] for i in positions).upper(), result["target"])
                    self.assertEqual(item.pop("marked"), "".join(
                        f"[{ch}]" if i in positions else ch for i, ch in enumerate(phrase)
                    ))
                self.assertEqual(result, json.loads(json.dumps(reference.payload())))

    def test_normalization_deduplication_and_limit(self):
        run = self.check_batch({
            "target": "at", "candidates": ["Analysis of Transients", "analysis of transients", "Asteroid Timing"],
            "limit": 1, "max_internal": 0,
        })
        self.assertEqual(run.returncode, 0, run.stderr)
        name, = json.loads(run.stdout)["candidates"]
        self.assertEqual(name["marked"], "[A]nalysis of [T]ransients")

    def test_reject_malformed_constraints_or_large_batches(self):
        batch = {"target": "RAD", "candidates": ["Radio Astronomy Data"]}
        for payload in (
            b'{"target":"ABC","target":"RAD","candidates":[]}', b"\xff", b"[" * 2000,
            b" " * 65537, batch | {"max_internal": True}, batch | {"locks": ["Radio"], "banned": ["Radio"]},
            batch | {"ban": ["Radio"]}, batch | {"candidates": [False]}, batch | {"candidates": ["a"] * 51},
            batch | {"candidates": ["a" * 257]}, batch | {"target": "?"}, batch | {"limit": 0},
        ):
            run = self.check_batch(payload)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertEqual(run.stdout, b"")
            self.assertNotIn(b"Traceback", run.stderr)

    def test_review_command_and_bundle_agree_even_on_rejected_original(self):
        raw = (ROOT / "examples/review.json").read_bytes()
        command = subprocess.run(
            [sys.executable, "-m", "backronym.review"], input=raw,
            capture_output=True, cwd=ROOT, timeout=20,
        )
        bundled = self.check_batch(raw)
        self.assertEqual(command.returncode, 0, command.stderr)
        self.assertEqual(bundled.returncode, 0, bundled.stderr)
        report = json.loads(command.stdout)
        self.assertEqual(json.loads(bundled.stdout), report)
        self.assertEqual([r["overall"] for r in report["reviews"]], [None, 94, 76])

    def test_packaged_review_example_shows_the_combined_score(self):
        guide = (self.skill / "SKILL.md").read_text(encoding="utf-8")
        blocks = [part.split("```", 1)[0] for part in guide.split("```json")[1:]]
        example, = [json.loads(block) for block in blocks if '"reviews"' in block]
        self.assertNotIn("name_weight", example)
        self.assertEqual([r["faithful"] for r in example["reviews"]], [False, True])
        run = self.check_batch(example)
        self.assertEqual(run.returncode, 0, run.stderr)
        original, suggestion = json.loads(run.stdout)["reviews"]
        self.assertIsNone(original["overall"])
        sample = [line for line in guide.splitlines() if line.startswith("> ")]
        self.assertEqual(" ".join(sample).count("/100"), 1)
        self.assertIn(f'{suggestion["overall"]}/100', sample[0])
        self.assertIn(suggestion["phrase"], sample[0].replace("**", ""))

    def test_review_rejects_duplicate_ratings_and_mixed_modes(self):
        for bad in (
            b'{"target":"AB","reviews":[{"phrase":"Alpha Beta","faithful":true,"faithful":null}]}',
            {"target": "AB", "reviews": [{"phrase": "Alpha Beta"}], "candidates": []},
        ):
            run = self.check_batch(bad)
            self.assertEqual(run.returncode, 2, run.stderr)
            self.assertEqual(run.stdout, b"")
            self.assertNotIn(b"Traceback", run.stderr)

    def test_ordinary_creation_uses_the_same_three_tasks_and_ranking_as_python(self):
        project = Request("TIDES", "We track infrared dust emission in nearby supernovae.", max_internal=0)
        title = "Tracking Infrared Dust Emission in Nearby Supernovae"
        record = {"target": project.target, "max_internal": 0, "replies": []}
        answers = [
            {"terms": ["infrared emission", "supernovae", "dust"]},
            {"names": [title, "Wrong start", title.lower()]},
            {"reviews": [dict(id=0, faithful=True, precision=4, clarity=4, flair=1,
                              reason="Preserves the science.")]},
        ]
        for stage, answer in zip(("expand", "generate", "evaluate"), answers):
            with self.subTest(stage=stage):
                expected = advance(project, STAGED, record["replies"])
                proc = self.check_batch(record)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                task = json.loads(proc.stdout)
                self.assertEqual(task["stage"], stage)
                self.assertEqual(set(task), {"stage", "instructions", "fields", "schema"})
                self.assertNotIn("description", task["fields"])
                self.assertEqual(task["instructions"], expected["messages"][0]["content"])
                self.assertEqual(task["schema"], expected["schema"])
                self.assertEqual(dict(task["fields"], description=project.description),
                                 json.loads(expected["messages"][1]["content"]))
                record["replies"].append(answer)
        proc = self.check_batch(record)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        expected = advance(project, STAGED, record["replies"])
        self.assertEqual(result, {k: expected[k] for k in ("stage", "suggestions", "counts")})
        best, = result["suggestions"]
        self.assertEqual(best["score"], 87)
        self.assertEqual(best["marked"], "[T]racking [I]nfrared [D]ust [E]mission in Nearby [S]upernovae")

    def test_creation_does_not_send_bad_drafts_to_assessment_or_reveal_withheld_text(self):
        record = {"target": "FRIDAY", "replies": [{"terms": []}, {"names": ["No match"]}]}
        proc = self.check_batch(record)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual((result["stage"], result["suggestions"]), ("done", []))
        self.assertNotIn("No match", proc.stdout.decode())
        title = "Fitting Radio Interferometric Data with Autodiff in Python"
        record["replies"] = [{"terms": []}, {"names": [title]}, {"reviews": [
            dict(id=0, faithful=False, precision=0, clarity=0, flair=0, reason="Wrong project."),
        ]}]
        proc = self.check_batch(record)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["suggestions"], [])
        self.assertNotIn(title, proc.stdout.decode())

    def test_creation_only_accepts_stage_replies_and_spelling_settings(self):
        batch = {"target": "FRIDAY", "replies": []}
        for extra in [
            {"description": "Private input"}, {"reviews": []}, {"locks": ["Data"]},
            {"banned": []}, {"replies": None}, {"max_internal": True}, {"replies": [{"terms": [""]}]},
            {"replies": [{"terms": []}, {"names": []}, {"reviews": []}]},
            {"proposals": []}, {"replies": [{"terms": []}, {"names": ["Friday"] * 6}]},
        ]:
            with self.subTest(extra=extra):
                run = self.check_batch(batch | extra)
                self.assertEqual(run.returncode, 2, run.stderr)
                self.assertEqual(run.stdout, b"")
                self.assertNotIn(b"Traceback", run.stderr)

    def test_staged_review_uses_faithfulness_even_at_zero_precision(self):
        title = "Measuring Asteroid Periods"
        review = dict(id=0, faithful=True, precision=0, clarity=4, flair=1, reason="Accurate but broad.")
        run = self.check_batch({"target": "MAP", "replies": [
            {"terms": ["periods"]}, {"names": [title]}, {"reviews": [review]},
        ]})
        self.assertEqual(run.returncode, 0, run.stderr)
        suggestion, = json.loads(run.stdout)["suggestions"]
        self.assertEqual(suggestion["score"], 70)
        self.assertEqual(suggestion["reason"], review["reason"])

    def test_session_checker_matches_creation_including_skips_and_scientific_exclusions(self):
        good = dict(precision=4, clarity=4, flair=2)
        weak = dict(precision=0, clarity=4, flair=2)
        extra = "Measuring Small Asteroid Rotation Periods"
        best = "Measuring Asteroid Periods"
        dropped = "Mapping Asteroid Paths"
        titles = [extra, "Wrong", best, best.lower(), dropped, dropped]
        grades = [good, good, good, weak, weak, good]
        batch = dict(target="map", max_internal=0, proposals=[
            dict(phrase=text, **rating) for text, rating in zip(titles, grades)
        ])
        run = self.check_batch(batch)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        expected = create(Request("MAP", "Measure asteroid rotation periods.", max_internal=0),
                          generate=lambda req, hints: titles, evaluate=lambda brief, names: [good, good, weak])
        self.assertEqual(result, expected)
        self.assertEqual(result["counts"], dict(returned=6, passed=5, distinct=3, ranked=2, shown=2))
        first, second = result["suggestions"]
        self.assertEqual(first["score"], 100)
        self.assertEqual(first["phrase"], best)
        self.assertEqual(second["score"], 84)
        self.assertEqual(second["marked"], "[M]easuring Small [A]steroid Rotation [P]eriods")

    def test_creation_example_in_packaged_skill(self):
        instructions = (self.skill / "SKILL.md").read_text(encoding="utf-8")
        blocks = [part.split("```", 1)[0] for part in instructions.split("```json")[1:]]
        self.assertNotIn('"proposals"', instructions)
        example, = [json.loads(block) for block in blocks if '"replies"' in block and '"description"' not in block]
        run = self.check_batch(example)
        self.assertEqual(run.returncode, 0, run.stderr)
        task = json.loads(run.stdout)
        self.assertEqual((task["stage"], task["fields"]), ("expand", {}))
        self.assertEqual(task["schema"]["properties"]["terms"]["maxItems"], 24)
        terms = [f"term {i}" for i in range(24)]
        example["replies"].append({"terms": terms})
        run = self.check_batch(example)
        self.assertEqual(run.returncode, 0, run.stderr)
        task = json.loads(run.stdout)
        self.assertEqual(task["stage"], "generate")
        self.assertEqual(task["fields"]["optional_vocabulary"], terms)
        self.assertEqual(task["schema"]["properties"]["names"]["maxItems"], 5)

    def test_private_astronomy_record_cannot_go_to_the_bundled_checker(self):
        instructions = (self.skill / "SKILL.md").read_text(encoding="utf-8")
        blocks = [part.split("```", 1)[0] for part in instructions.split("```json")[1:]]
        record, = [json.loads(block) for block in blocks if '"description"' in block]
        guide = (ROOT / "docs/SKILL.md").read_text(encoding="utf-8")
        batches = [block.split("\nJSON", 1)[0] for block in guide.split("<<'JSON'\n")[1:]]
        ordinary, = [json.loads(block) for block in batches if '"replies"' in block]
        self.assertEqual(ordinary, dict(target="TIDES", max_internal=0, replies=[]))
        self.assertEqual(record, dict(ordinary, description=record["description"]))
        self.assertIn(record["description"], guide)
        check, = [line for line in instructions.splitlines() if "-IB -m backronym.astronomy --bundle" in line
                  and line.endswith(" --check")]
        self.assertIn(check, guide)
        self.assertIn(check.removesuffix(" --check") + " < project.json", instructions)
        self.assertNotIn("-ISB -m backronym.astronomy", instructions)
        title = "Tracking Infrared Dust Emission from Supernovae"
        for replies in ([], [{"terms": ["dust"]}, {"names": [title]}]):
            proc = self.check_batch(dict(record, replies=replies))
            self.assertEqual(proc.returncode, 2, proc.stderr)
            self.assertEqual(proc.stdout, b"")
            self.assertNotIn(record["description"].encode(), proc.stderr)
            self.assertNotIn(b"Traceback", proc.stderr)

    def test_saved_proposals_example_in_checker_guide(self):
        guide = (ROOT / "docs/SKILL.md").read_text(encoding="utf-8")
        batches = [block.split("\nJSON", 1)[0] for block in guide.split("<<'JSON'\n")[1:]]
        example, = [json.loads(block) for block in batches if '"proposals"' in block]
        run = self.check_batch(example)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["suggestions"], [
            dict(phrase="Measuring Asteroid Periods", marked="[M]easuring [A]steroid [P]eriods", score=94)
        ])

    def test_session_internal_letters_are_optional_and_never_relaxed(self):
        title = dict(phrase="Radio Data", precision=3, clarity=4, flair=1)
        for cap, expected in (({}, 1), ({"max_internal": 0}, 0), ({"max_internal": None}, 1)):
            batch = dict(target="RAD", proposals=[title], **cap)
            run = self.check_batch(batch)
            self.assertEqual(run.returncode, 0, run.stderr)
            result = json.loads(run.stdout)
            self.assertEqual(len(result["suggestions"]), expected)
            self.assertEqual(result["counts"]["passed"], expected)
        empty = self.check_batch(dict(target="RAD", proposals=[]))
        self.assertEqual(json.loads(empty.stdout)["counts"]["returned"], 0)

    def test_session_input_is_bounded_and_private(self):
        phrase = "Private test name"
        entry = dict(phrase=phrase, precision=4, clarity=4, flair=2)
        batch = dict(target="PTN", proposals=[entry])
        for bad in (
            dict(batch, proposals=[entry] * 7), dict(batch, reviews=[]), dict(batch, candidates=[]),
            dict(batch, description=phrase), dict(batch, max_internal=True),
            dict(batch, proposals=[dict(entry, precision=False)]),
            dict(batch, proposals=[dict(entry, clarity=5)]), dict(batch, proposals=[dict(entry, flair=-1)]),
            dict(batch, proposals=[dict(entry, phrase=phrase + "<|im_start|>")]),
            dict(batch, proposals=[dict(entry, phrase=phrase + "\u202e")]),
            dict(batch, proposals=[dict(phrase=phrase)]),
        ):
            run = self.check_batch(bad)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(run.stdout, b"")
            self.assertNotIn(phrase.encode(), run.stderr)
            self.assertNotIn(b"Traceback", run.stderr)
