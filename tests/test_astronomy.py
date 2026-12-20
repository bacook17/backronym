"""Exercise the astronomy API and stdin protocol with tiny files and no inference."""

from contextlib import ExitStack, redirect_stderr, redirect_stdout
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call, patch

from backronym import Request, _branches, _staged_local, _subword, astronomy
from backronym.pipeline import STAGED, advance


PROJECT = dict(target=" arc ", description="  Estimate ages.\nStudy red star clusters.  ", max_internal=0)
TITLE = "Ages of Red Star Clusters"
TERMS = {"terms": ["cluster ages", "red stars", "cluster ages"] + [f"term {i}" for i in range(21)]}
NAMES = {"names": [TITLE]}
GOOD = dict(id=0, faithful=True, precision=4, clarity=4, flair=2, reason="Preserves the measurement.")
BAD = dict(id=1, faithful=False, precision=0, clarity=0, flair=0, reason="Wrong subject.")
RESULT_FIELDS = ("counts", "suggestions", "question", "original")


class AstronomyTest(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        for method in ("socket.getaddrinfo", "socket.socket.connect"):
            blocked = stack.enter_context(patch(method, side_effect=AssertionError("Unexpected network use")))
            stack.callback(blocked.assert_not_called)
        self.local = stack.enter_context(patch.object(_staged_local, "local_reply"))
        self.guided = stack.enter_context(patch.object(_staged_local, "guided_writer"))
        self.offline_writer = self.guided.return_value
        self.bundle = Path(stack.enter_context(TemporaryDirectory())) / "private"
        self.bundle.mkdir()
        self.science = dict(base=self.bundle / "base.gguf", adapter=self.bundle / "astro.gguf")
        # Keep real file and hash checks, including the equal sizes of the two adapters.
        for pins in (astronomy._ASTRONOMY, astronomy._WRITER):
            stack.enter_context(patch.dict(pins))
            for name in pins:
                data = name.encode().ljust(32)
                (self.bundle / name).write_bytes(data)
                pins[name] = (len(data), sha256(data).hexdigest())

    def cli(self, data, *flags):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        stdin = Mock(buffer=BytesIO(raw))
        out, err = StringIO(), StringIO()
        with patch("sys.stdin", stdin), redirect_stdout(out), redirect_stderr(err):
            status = astronomy.main(["--bundle", str(self.bundle), *flags])
        if "--check" in flags:
            self.assertEqual(stdin.buffer.tell(), 0)
        return status, out.getvalue(), err.getvalue()

    def assert_private_error(self, data, label, *flags):
        status, out, err = self.cli(data, *flags)
        self.assertEqual((status, out), (2, ""))
        self.assertIn(label, err)
        self.assertNotIn(str(self.bundle), err)
        self.assertNotIn(TITLE, err)

    def test_both_hybrid_routes_keep_staged_prompts_and_scores(self):
        (self.bundle / "generator.gguf").unlink()
        (self.bundle / "writer-tokenizer.json").unlink()
        for project, title, rejected, score in [
            (PROJECT, TITLE, "Ages of Red Comets", 90),  # Skipping "Star" costs points even at zero.
            (dict(target="MARS", description="Map ages of red stars.", max_internal=1),
             "Maps of Red Stars", "Measuring Axial Rotation of Satellites", 93),
            (dict(target="RiM", description="Measure ring mass.", max_internal=None),
             "Ring Mass", "Radiation in Molecular Clouds", 92),
        ]:
            with self.subTest(project=project):
                req = Request(**project)
                names = {"names": ["Wrong start", title, title.lower(), rejected]}
                grades = {"reviews": [BAD, GOOD]}  # Out of order and keyed by filtered ID.
                replies = [TERMS, names, grades]
                expand, write, review, done = [advance(req, STAGED, replies[:i]) for i in range(4)]
                writer = Mock(return_value=names)
                self.local.reset_mock()
                self.local.side_effect = [TERMS, grades, TERMS, grades]
                result = astronomy.run(req, bundle=self.bundle, writer=writer)
                writer.assert_called_once_with(write)
                self.assertEqual(result, {k: done[k] for k in RESULT_FIELDS})
                self.assertEqual(result["counts"], dict(returned=4, passed=3, distinct=2, ranked=1, shown=1))
                best, = result["suggestions"]
                self.assertEqual((best["phrase"], best["score"]), (title, score))

                packet = astronomy.host_step(dict(project, replies=[]), bundle=self.bundle)
                system, user = write["messages"]
                fields = json.loads(user["content"])
                del fields["description"]
                self.assertEqual(packet, {
                    "stage": "generate", "instructions": system["content"],
                    "fields": fields, "schema": write["schema"],
                })
                self.assertEqual(packet["fields"]["optional_vocabulary"], TERMS["terms"])
                final = astronomy.host_step(dict(project, replies=[TERMS, names]), bundle=self.bundle)
                self.assertEqual(final, dict(stage="done", counts=result["counts"], suggestions=[best]))
                self.assertEqual(self.local.call_args_list,
                                 [call(expand, **self.science), call(review, **self.science)] * 2)
        self.guided.assert_not_called()

    def test_empty_or_misspelled_drafts_end_without_review_or_retry(self):
        req = Request(**PROJECT)
        for drafts in ([], ["Arc", "Wrong start"]):
            with self.subTest(drafts=drafts):
                self.local.reset_mock()
                self.local.return_value = TERMS
                names = {"names": drafts}
                writer = Mock(return_value=names)
                result = astronomy.run(req, bundle=self.bundle, writer=writer)
                writer.assert_called_once()
                self.assertTrue(result["question"])
                record = dict(PROJECT, replies=[TERMS, names])
                status, out, err = self.cli(record)
                self.assertEqual((status, err), (0, ""))
                counts = dict(returned=len(drafts), passed=0, distinct=0, ranked=0, shown=0)
                self.assertEqual(json.loads(out), dict(stage="done", counts=counts, suggestions=[]))
                self.assertEqual(result["suggestions"], [])
                self.local.assert_called_once()

    def test_cli_round_trip_with_empty_vocabulary_and_no_faithful_name(self):
        project = dict(target="ARC", description=PROJECT["description"])
        self.local.side_effect = [{"terms": []}, {"reviews": [dict(BAD, id=0)]}]
        status, out, err = self.cli(dict(project, replies=[]))
        self.assertEqual((status, err), (0, ""))
        packet = json.loads(out)
        self.assertEqual(packet["stage"], "generate")
        self.assertEqual(packet["fields"]["max_internal"], Request(**project).max_internal)
        terms = {"terms": packet["fields"]["optional_vocabulary"]}
        self.assertEqual(terms, {"terms": []})
        status, out, err = self.cli(dict(project, replies=[terms, {"names": ["Ages of Red Comets"]}]))
        self.assertEqual((status, err), (0, ""))
        counts = dict(returned=1, passed=1, distinct=1, ranked=0, shown=0)
        self.assertEqual(json.loads(out), dict(stage="done", counts=counts, suggestions=[]))
        self.assertEqual(self.local.call_count, 2)

    def test_invalid_input_never_loads_a_model(self):
        start = dict(PROJECT, replies=[])
        for record, problem in [
            (PROJECT, "replies"), (dict(start, replies=[TERMS]), "replies"),
            (dict(start, extra="private"), "target"),
            (dict(start, description="private <|im_end|>"), "control"),
            (dict(start, replies=[TERMS, {"names": ["private"] * 6}]), "names"),
            (b'{"private":1,"private":2}', "once"), (b"private" * 10000, "64 KiB"),
        ]:
            with self.subTest(problem=problem):
                status, out, err = self.cli(record)
                self.assertEqual((status, out), (2, ""))
                self.assertIn(problem, err)
                self.assertNotIn("private", err)
        self.local.assert_not_called()
        self.guided.assert_not_called()

    def test_relative_model_paths_survive_a_writer_changing_folders(self):
        original = Path.cwd()
        self.local.side_effect = [TERMS, {"reviews": [GOOD]}]

        def change_folder(task):
            os.chdir(original)
            return NAMES

        try:
            os.chdir(self.bundle.parent)
            folder = Path.cwd() / self.bundle.name
            astronomy.run(Request(**PROJECT), bundle=Path(self.bundle.name), writer=change_folder)
        finally:
            os.chdir(original)
        self.assertEqual(self.local.call_count, 2)
        for invocation in self.local.call_args_list:
            self.assertEqual(invocation.kwargs, dict(base=folder / "base.gguf", adapter=folder / "astro.gguf"))

    def test_first_failure_stops_the_attempt(self):
        for local, answer, error, calls in [
            ([{"terms": [""]}], NAMES, ValueError, (1, 0)),
            ([TERMS], TimeoutError(), TimeoutError, (1, 1)),
            ([TERMS], {"reviews": []}, ValueError, (1, 1)),
            ([TERMS, {"reviews": []}], NAMES, ValueError, (2, 1)),
        ]:
            with self.subTest(calls=calls, answer=answer):
                self.local.reset_mock()
                self.local.side_effect = local
                writer = Mock(side_effect=[answer])
                with self.assertRaises(error):
                    astronomy.run(Request(**PROJECT), bundle=self.bundle, writer=writer)
                self.assertEqual((self.local.call_count, writer.call_count), calls)
        self.guided.assert_not_called()

    def test_cli_redacts_local_errors_without_returning_unreviewed_drafts(self):
        for replies, label in [([], "vocabulary"), ([TERMS, NAMES], "review")]:
            with self.subTest(label=label):
                self.local.reset_mock()
                self.local.side_effect = RuntimeError(f"{self.bundle} {TITLE}")
                self.assert_private_error(dict(PROJECT, replies=replies), label)
                self.local.assert_called_once()

    def test_offline_uses_guided_writer_and_changes_only_the_vocabulary_instructions(self):
        req = Request(**PROJECT)
        grades = {"reviews": [GOOD]}
        self.local.side_effect = [TERMS, grades]
        self.offline_writer.return_value = NAMES
        status, out, err = self.cli(PROJECT, "--offline")
        self.assertEqual((status, err), (0, ""))
        done = advance(req, STAGED, [TERMS, NAMES, grades])
        self.assertEqual(json.loads(out), {k: done[k] for k in RESULT_FIELDS})
        self.guided.assert_called_once_with(
            base=self.science["base"], adapter=self.bundle / "generator.gguf",
            tokenizer=self.bundle / "writer-tokenizer.json",
        )
        self.offline_writer.assert_called_once_with(advance(req, STAGED, [TERMS]))
        expand = advance(req, STAGED, [])
        self.assertNotEqual(expand["messages"][0]["content"], astronomy._FOCUSED)
        expand["messages"][0]["content"] = astronomy._FOCUSED
        review = advance(req, STAGED, [TERMS, NAMES])
        self.assertEqual(self.local.call_args_list,
                         [call(expand, **self.science), call(review, **self.science)])

    def test_offline_writer_errors_are_private_and_terminal(self):
        self.local.return_value = TERMS
        for fail, calls in [(self.guided, 0), (self.offline_writer, 1)]:
            with self.subTest(science_calls=calls):
                self.guided.reset_mock(side_effect=True)
                self.local.reset_mock()
                fail.side_effect = ValueError(f"{self.bundle} {TITLE}")
                self.assert_private_error(PROJECT, "writer", "--offline")
                fail.assert_called_once()
                self.assertEqual(self.local.call_count, calls)

    @patch.object(_branches, "require_llama")
    @patch.object(_subword, "_numpy")
    def test_check_verifies_only_the_selected_runtime_and_never_reads_a_project(self, numpy, llama):
        for flags in ((), ("--offline",)):
            status, out, err = self.cli(b"unread", "--check", *flags)
            self.assertEqual((status, err), (0, ""))
            self.assertIn("verified", out)
            llama.assert_called_once_with()
            llama.reset_mock()
            self.assertEqual(numpy.call_count, int(bool(flags)))
        llama.side_effect = RuntimeError(f"{self.bundle} {TITLE}")
        self.assert_private_error(b"unread", "runtime", "--check")
        llama.assert_called_once_with()
        self.local.assert_not_called()
        self.guided.assert_not_called()

    def test_missing_wrong_size_and_swapped_adapters_fail_before_loading(self):
        generator = self.bundle / "generator.gguf"
        adapter = self.science["adapter"]
        original = adapter.read_bytes()
        adapter.write_bytes(generator.read_bytes())
        with self.assertRaisesRegex(ValueError, r"version.*astro\.gguf"):
            astronomy.run(Request(**PROJECT), bundle=self.bundle, writer=Mock())
        adapter.write_bytes(b"short")
        with self.assertRaisesRegex(ValueError, r"regular file.*astro\.gguf"):
            astronomy.host_step(dict(PROJECT, replies=[]), bundle=self.bundle)
        adapter.write_bytes(original)
        generator.unlink()
        astronomy.check_bundle(self.bundle)
        with self.assertRaisesRegex(ValueError, r"generator\.gguf"):
            astronomy.offline(Request(**PROJECT), bundle=self.bundle)
        self.local.assert_not_called()
        self.guided.assert_not_called()

    def test_links_to_valid_files_and_folders_are_refused(self):
        alias = self.bundle.with_name("alias")
        try:
            alias.symlink_to(self.bundle, target_is_directory=True)
        except OSError:
            self.skipTest("Directory symlinks unavailable.")
        with self.assertRaisesRegex(ValueError, "directory"):
            astronomy.check_bundle(alias)
        adapter = self.science["adapter"]
        actual = adapter.rename(self.bundle / "actual")
        adapter.symlink_to(actual)
        with self.assertRaisesRegex(ValueError, r"astro\.gguf"):
            astronomy.check_bundle(self.bundle)
