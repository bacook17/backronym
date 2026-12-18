"""Exercise the opt-in preparation step with tiny files. Never contact a download host."""

from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from http.client import IncompleteRead
from io import BytesIO, StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from tools import v2_download as setup


def response(data=b"", status=200, **headers):
    stream = BytesIO(data)
    stream.status = status
    stream.getheader = headers.get
    return stream


class DownloadTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "new kit"
        self.base = self.root / "bundle/base.gguf"
        self.wheel = self.root / "wheels/setup.whl"
        self.items = (
            setup._File("https://huggingface.co/model.gguf", 4, sha256(b"base").hexdigest()),
            setup._File("https://files.pythonhosted.org/setup.whl", 5, sha256(b"wheel").hexdigest()),
        )
        guard = patch.object(setup, "HTTPSConnection")
        self.addCleanup(guard.stop)
        self.connect = guard.start()
        self.client = self.connect.return_value

    def run_setup(self, *args):
        with patch.object(setup, "_FILES", self.items), redirect_stdout(StringIO()):
            return setup.main([str(self.root), *args])

    def test_inputs_match_linux_lock_and_base(self):
        base, *wheels = setup._FILES
        self.assertEqual(base.path.as_posix(), "bundle/base.gguf")
        self.assertIn("/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/", base.url)
        self.assertEqual(base.sha256, "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897")
        self.assertEqual(base.size, 1_107_409_472)
        self.assertEqual(len(wheels), 6)
        self.assertEqual(sum(item.size for item in wheels), 49_036_828)
        requirements = []
        for item in wheels:
            name, version, _ = item.path.name.split("-", 2)
            self.assertTrue(item.url.startswith("https://") and item.url.endswith(".whl"))
            requirements.append(f"{name.replace('_', '-')}=={version} --hash=sha256:{item.sha256}")
        lock = Path(setup.__file__).with_name("v2-cpu-linux-py312.txt").read_text(encoding="utf-8")
        self.assertCountEqual(requirements, [line for line in lock.splitlines() if line and line[0] != "#"])

    def test_offline_default_no_writes_or_connections(self):
        for args in ((), ("--down",)):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as raised:
                self.run_setup(*args)
            self.assertEqual(raised.exception.code, 2)
        self.assertFalse(self.root.exists())
        with self.assertRaises(ValueError):
            setup.prepare(self.root, download="false")
        self.connect.assert_not_called()

    def test_download_once_and_check_locally(self):
        self.client.getresponse.side_effect = [
            response(status=302, Location="https://us.aws.cdn.hf.co/base?access=temporary"),
            response(b"base", **{"Content-Length": "4"}), response(b"wheel"),
        ]
        self.assertEqual(self.run_setup("--download"), 0)
        self.assertEqual(self.base.read_bytes(), b"base")
        self.assertEqual(self.wheel.read_bytes(), b"wheel")
        if os.name == "posix":
            for folder in (self.root, self.base.parent, self.wheel.parent):
                self.assertEqual(folder.stat().st_mode & 0o077, 0)
        self.assertEqual(self.run_setup(), 0)
        self.assertEqual(self.run_setup("--download"), 0)
        self.assertEqual(self.connect.call_count, 3)
        self.assertEqual(self.client.close.call_count, 3)
        self.assertEqual(self.client.request.call_args_list, [
            call("GET", path, headers={"User-Agent": "BACKRONYM-setup"})
            for path in ("/model.gguf", "/base?access=temporary", "/setup.whl")
        ])

    def test_bad_existing_wheel_prevents_even_the_first_download(self):
        self.wheel.parent.mkdir(parents=True)
        self.wheel.write_bytes(b"other")
        with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.assertIn("mismatch", errors.getvalue())
        self.assertFalse(self.base.exists())
        self.assertEqual(self.wheel.read_bytes(), b"other")
        self.connect.assert_not_called()

    def test_failed_file_is_never_published_and_completed_file_is_reused(self):
        self.client.getresponse.side_effect = [response(b"base"), response(b"short"), response(b"wheel")]
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.assertEqual(list(self.wheel.parent.iterdir()), [])
        self.assertEqual(self.base.read_bytes(), b"base")
        self.assertEqual(self.run_setup("--download"), 0)
        self.assertEqual(self.connect.call_count, 3)

    def test_partial_oversized_error_and_interruption(self):
        for bad in (response(b"ba"), response(b"base!", 200), response(b"base", 206),
                    response(b"base", 403), response(b"base", **{"Content-Length": "9"}),
                    IncompleteRead(b"secret"), ValueError("signed URL secret"), TimeoutError("secret")):
            self.client.getresponse.side_effect = [bad]
            with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
                self.run_setup("--download")
            self.assertNotIn("secret", errors.getvalue())
            self.assertEqual(list(self.base.parent.iterdir()), [])

    def test_unsafe_redirects_and_loops(self):
        for host in ("http://huggingface.co", "https://github.com@elsewhere.org", "https://elsewhere.org"):
            self.client.getresponse.side_effect = [response(status=307, Location=host + "/url?secret=1")]
            with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
                self.run_setup("--download")
            self.assertIn("Unexpected download host", errors.getvalue())
            self.assertNotIn("secret", errors.getvalue())
        self.client.getresponse.side_effect = [response(status=301, Location="/loop") for _ in range(5)]
        with redirect_stderr(StringIO()) as errors, self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.assertIn("redirects", errors.getvalue())
        self.assertFalse(self.base.exists())

    def test_no_space_or_file_created_during_download(self):
        with patch.object(setup, "disk_usage", return_value=Mock(free=3)):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                self.run_setup("--download")
        self.connect.assert_not_called()

        def competing_file():
            self.base.write_bytes(b"existing")
            return response(b"base")

        self.client.getresponse.side_effect = competing_file
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.assertEqual(self.base.read_bytes(), b"existing")

    def test_no_writes_through_links(self):
        self.root.mkdir()
        try:
            self.base.parent.symlink_to(self.root.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable.")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.base.parent.unlink()
        self.base.parent.mkdir()
        self.base.symlink_to(self.root / "absent")
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.run_setup("--download")
        self.connect.assert_not_called()
