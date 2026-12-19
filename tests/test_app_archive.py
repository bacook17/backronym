"""Check the offline app outside its checkout without site packages."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ("app.js", "index.html", "orbit.svg", "style.css")


class AppArchiveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.checkout = self.directory / "checkout"
        self.package = self.checkout / "src" / "backronym"
        self.builder = self.checkout / "tools" / "build_app.py"
        shutil.copytree(ROOT / "src" / "backronym", self.package, symlinks=True)
        shutil.copyfile(ROOT / "LICENSE", self.checkout / "LICENSE")
        self.builder.parent.mkdir()
        shutil.copyfile(ROOT / "tools" / "build_app.py", self.builder)
        self.archive = self.directory / "separate folder" / "offline app.pyz"

    def python(self, *args):
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR") if key in os.environ}
        env["PATH"] = ""
        return subprocess.run(
            [sys.executable, "-ISB", *map(str, args)],
            env=env,
            cwd=self.directory,
            capture_output=True,
            text=True,
            timeout=10,
        )

    def build(self):
        return self.python(self.builder, self.archive)

    def test_archive_runs_cli_and_loads_web_assets(self):
        for name in ("private_draft.py", "static/private.svg", ".env", "cached.pyc"):
            (self.package / name).write_text("private", encoding="utf-8")
        built = self.build()
        self.assertEqual(built.returncode, 0, built.stderr)
        with ZipFile(self.archive) as archive:
            self.assertEqual(archive.read("LICENSE"), (ROOT / "LICENSE").read_bytes())
            for name in ("private_draft.py", "static/private.svg", ".env", "cached.pyc"):
                self.assertNotIn(f"backronym/{name}", archive.namelist())
        shutil.rmtree(self.checkout)

        result = self.python(
            self.archive, "FRIDAY",
            "A search for faint rings in disks around young stellar objects",
            "--max-internal", "0", "--json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["candidates"])
        self.assertEqual(self.python(self.archive, "FRIDAY").returncode, 2)
        self.assertEqual(self.python(self.archive, "web", "--help").returncode, 0)
        preview = self.python(
            self.archive, "LENS", "Estimate galaxy shapes", "--preview",
            "--openrouter", "openai/gpt-5.4-mini", "--original", "Learning to Estimate Noisy Shapes",
        )
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("original", json.loads(preview.stdout)["messages"][1]["content"])
        attempt = self.python("-c", """
import sys
sys.path.insert(0, sys.argv[1])
from backronym import Request, pipeline
result = pipeline.run(Request("FRIDAY", "Fit radio data"), variant=pipeline.STAGED,
                      respond=lambda task: {"terms": ["fit"]} if task["stage"] == "expand" else {"names": []})
print(result["counts"]["shown"])
""", self.archive)
        self.assertEqual(attempt.returncode, 0, attempt.stderr)
        self.assertEqual(attempt.stdout.strip(), "0")
        missing_model = self.directory / "missing.gguf"
        result = self.python(self.archive, "FRIDAY", "Faint rings", "--model", missing_model)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Cannot access local GGUF model", result.stderr)

        hashes = self.python("-c", """
import hashlib
from importlib.resources import files
import json
import sys

sys.path.insert(0, sys.argv[1])
from backronym.server import _CONTENT_TYPES

assets = files("backronym").joinpath("static")
print(json.dumps({
    name: hashlib.sha256(assets.joinpath(name).read_bytes()).hexdigest()
    for name in _CONTENT_TYPES
}))
""", self.archive)
        self.assertEqual(hashes.returncode, 0, hashes.stderr)
        self.assertEqual(json.loads(hashes.stdout), {
            name: hashlib.sha256((ROOT / "src/backronym/static" / name).read_bytes()).hexdigest()
            for name in ASSETS
        })

    def test_static_website_keeps_the_software_license(self):
        self.assertEqual((ROOT / "web/public/LICENSE.txt").read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_refuses_overwrite_and_preserves_existing_archive(self):
        built = self.build()
        self.assertEqual(built.returncode, 0, built.stderr)
        original = self.archive.read_bytes()
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.archive.read_bytes(), original)

    def test_rejects_symlink_in_allowlisted_sources(self):
        private = self.directory / "private.py"
        private.write_text("private", encoding="utf-8")
        source = self.package / "align.py"
        source.unlink()
        try:
            source.symlink_to(private)
        except (NotImplementedError, OSError) as exc:
            self.skipTest(f"Symbolic links unavailable: {exc}")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("regular source file", result.stderr)
        self.assertFalse(self.archive.exists())
