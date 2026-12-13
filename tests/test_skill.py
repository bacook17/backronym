"""Verify the Skill outside a checkout, without an installed package."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from backronym import Request, generate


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
        self.assertTrue((self.plugin / "README.md").is_file())
        icon = (self.plugin / ".claude-plugin/icon.png").read_bytes()
        self.assertEqual(icon, (ROOT / "skills/backronym.png").read_bytes())
        self.assertTrue(icon.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertLess(len(icon), 2_000_000)
        self.assertEqual([int.from_bytes(icon[i:i+4], "big") for i in (16, 20)], [512, 512])
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), (ROOT / "skills/backronym/SKILL.md").read_bytes())
        package = self.checker / "backronym"
        self.assertEqual({p.name for p in package.iterdir()},
                         {"__init__.py", "align.py", "review.py", "types.py", "verification.py"})
        for module in ("align.py", "review.py", "types.py", "verification.py"):
            self.assertEqual((package / module).read_bytes(), (ROOT / "src/backronym" / module).read_bytes())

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
