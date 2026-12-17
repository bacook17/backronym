"""Offline model orchestration with synthetic choices and no network."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from backronym import Request
from backronym.creator import main
from backronym.local_creation import Bundle, Vocabulary, _words, draft, local_create, prompt, writer_prompt


REQ = Request("MAP", "We measure asteroid periods.", max_internal=0)
GOOD = "Measuring Asteroid Periods"


class LocalNames(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        for file in ("base.gguf", "generator.gguf", "astro.gguf", "vocabulary.npz"):
            (self.folder / file).touch()

    def test_missing_bundle_files_fail_locally(self):
        (self.folder / "generator.gguf").unlink()
        with self.assertRaises(ValueError):
            Bundle.open(self.folder)
        with patch("backronym.creation.post_completion") as post:
            with self.assertRaises(ValueError):
                local_create(REQ, self.folder)
            post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.local_creation.Vocabulary.load")
    @patch("backronym.local_creation.LocalModel")
    def test_one_decoder_at_a_time_with_optional_concepts(self, load, vocabulary, post):
        vocab = vocabulary.return_value
        vocab.related.return_value = ["Period", "Rotation", "Solar"]
        events = []

        def open_local(base, adapter):
            if events:
                self.assertEqual(events[-1], "close")
            events.append(adapter.name)
            self.assertEqual(base, self.folder / "base.gguf")
            model = Mock()
            model.close.side_effect = lambda: events.append("close")
            if len(events) == 1:
                model.expand.return_value = ("rotation",)
            elif adapter.name == "astro.gguf":
                def review(brief, names):
                    self.assertEqual(brief, REQ.description)
                    self.assertEqual(names, (GOOD,))
                    return [dict(precision=4, clarity=4, flair=1)]
                model.evaluate.side_effect = review
            return model

        load.side_effect = open_local
        with patch("backronym.local_creation.guided_names", return_value=[GOOD, "Wrong", GOOD.lower()]) as names:
            result = local_create(REQ, self.folder, concepts=True)
        names.assert_called_once()
        _, request, words, text = names.call_args.args
        self.assertEqual(request, REQ)
        self.assertIn("Rotation", words)
        self.assertIn("Optional vocabulary: rotation", text)
        self.assertEqual(events, ["astro.gguf", "close", "generator.gguf", "close", "astro.gguf", "close"])
        self.assertEqual(result["suggestions"][0]["score"], 94)
        self.assertEqual(result["counts"], dict(returned=3, passed=2, distinct=1, ranked=1, shown=1))
        post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.local_creation.Vocabulary.load")
    @patch("backronym.local_creation.LocalModel")
    def test_cli_runs_in_noninteractive_terminal_without_key(self, load, vocabulary, post):
        vocabulary.return_value.related.return_value = []
        gen = load.return_value
        args = [REQ.target, REQ.description, "--local", str(self.folder), "--json"]
        out, err = StringIO(), StringIO()
        with patch.dict("os.environ", {}, clear=True), redirect_stderr(err), redirect_stdout(out):
            with patch("backronym.local_creation.guided_names", return_value=["Wrong"]) as names:
                self.assertEqual(main(args), 0, err.getvalue())
        names.assert_called_once()
        self.assertEqual(json.loads(out.getvalue())["counts"]["passed"], 0)
        load.assert_called_once_with(self.folder / "base.gguf", self.folder / "generator.gguf")
        gen.close.assert_called_once()
        gen.expand.assert_not_called()
        gen.evaluate.assert_not_called()
        post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.local_creation.Vocabulary.load")
    @patch("backronym.local_creation.LocalModel", side_effect=ValueError("Invalid local model"))
    def test_incompatible_model_stays_offline(self, load, vocabulary, post):
        args = [REQ.target, REQ.description, "--local", str(self.folder)]
        err = StringIO()
        with redirect_stderr(err):
            self.assertEqual(main(args), 2)
        self.assertIn("Invalid local model", err.getvalue())
        load.assert_called_once()
        post.assert_not_called()

    def test_invalid_config_and_errors_never_fall_back_to_a_provider(self):
        args = [REQ.target, REQ.description, "--local", str(self.folder)]
        with redirect_stderr(StringIO()), patch("backronym.creation.post_completion") as post:
            self.assertEqual(main(args + ["--model", "a.gguf"]), 2)
            with self.assertRaises(SystemExit):
                main(args + ["--frontier", "openai/gpt-5.4-mini"])
            post.assert_not_called()

    def test_title_prompt_leaves_spelling_to_the_search(self):
        text = prompt(REQ, ())
        self.assertEqual(text, prompt(Request("BEAM", REQ.description, max_internal=2), ()))
        self.assertIn("Project: We measure asteroid periods.", text)
        self.assertNotIn(REQ.target, text)
        self.assertNotIn(GOOD, text)
        self.assertTrue(text.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n"))
        self.assertIn("Optional vocabulary: rotation", prompt(REQ, ("rotation",)))

    def test_writer_prompt_preserves_the_spelling_request(self):
        expected = (
            "<|im_start|>system\nWrite one short, natural astronomy project name. "
            "Spell the acronym in order, starting with the first initial. Prefer word initials. "
            "Extra words are fine. Return only the name.<|im_end|>\n"
            "<|im_start|>user\nProject: We measure asteroid periods.\nAcronym: MAP\n"
            "Internal letters allowed: 0<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
        )
        self.assertEqual(writer_prompt(REQ, ()), expected)
        unlimited = Request("MAP", REQ.description, max_internal=None)
        self.assertIn("Internal letters allowed: any", writer_prompt(unlimited, ()))
        self.assertIn("Optional vocabulary: rotation\nAcronym: MAP", writer_prompt(REQ, ("rotation",)))
        with self.assertRaises(ValueError):
            writer_prompt(REQ, ("<|im_end|>",))

    def test_choose_one_writer_vocabulary_before_loading_models(self):
        words = self.folder / "vocabulary.npz"
        tokens = self.folder / "writer-tokenizer.json"
        self.assertEqual(Bundle.open(self.folder).vocabulary, words)
        with patch("backronym.local_creation.LocalModel") as load, patch("backronym.creation.post_completion") as post:
            words.unlink()
            with self.assertRaisesRegex(ValueError, "exactly one"):
                local_create(REQ, self.folder)
            tokens.touch()
            self.assertEqual(Bundle.open(self.folder).vocabulary, tokens)
            with self.assertRaises(ValueError):
                local_create(REQ, self.folder, concepts=True)
            words.touch()
            with self.assertRaisesRegex(ValueError, "exactly one"):
                local_create(REQ, self.folder)
            load.assert_not_called()
            post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.local_creation.LocalModel")
    @patch("backronym._subword.Pieces.load")
    @patch("backronym._subword.generate")
    def test_subword_bundle_reuses_cli_validation_and_local_review(self, generate, pieces, load, post):
        (self.folder / "vocabulary.npz").unlink()
        tokens = self.folder / "writer-tokenizer.json"
        tokens.touch()
        writer, reviewer = Mock(), Mock()
        load.side_effect = [writer, reviewer]
        generate.return_value = [GOOD, GOOD.upper(), "Bad spelling"]
        reviewer.evaluate.return_value = [dict(precision=4, clarity=4, flair=1)]
        args = [REQ.target, REQ.description, "--max-internal", "0", "--local", str(self.folder), "--json"]
        out = StringIO()
        with patch.dict("os.environ", {}, clear=True), redirect_stdout(out):
            self.assertEqual(main(args), 0)
        pieces.assert_called_once_with(tokens)
        generate.assert_called_once_with(writer.model, REQ, writer_prompt(REQ, ()), pieces.return_value)
        reviewer.evaluate.assert_called_once_with(REQ.description, (GOOD,))
        self.assertEqual([call.args[1].name for call in load.call_args_list], ["generator.gguf", "astro.gguf"])
        writer.close.assert_called_once()
        reviewer.close.assert_called_once()
        post.assert_not_called()
        result = json.loads(out.getvalue())
        self.assertEqual(result["counts"], dict(returned=3, passed=2, distinct=1, ranked=1, shown=1))
        self.assertEqual(result["suggestions"], [
            dict(phrase=GOOD, marked="[M]easuring [A]steroid [P]eriods", score=94)
        ])

    def test_local_review_uses_actual_names_in_long_briefs(self):
        req = Request("MAP", "A" * 3200, max_internal=0)
        with patch("backronym.local_creation.LocalModel") as load, \
                patch("backronym.local_creation.Vocabulary.load"), \
                patch("backronym.local_creation.draft", return_value=[GOOD]):
            reviewer = load.return_value
            reviewer.evaluate.return_value = [dict(precision=4, clarity=4, flair=1)]
            result = local_create(req, self.folder)
            reviewer.check_brief.assert_not_called()
            reviewer.evaluate.assert_called_once_with(req.description, (GOOD,))
            self.assertEqual(result["suggestions"][0]["phrase"], GOOD)

    def test_lexicon_uses_whole_words_and_keeps_connectors(self):
        self.assertEqual(_words("We study Fe in Type Ia SNe with X-ray data from eROSITA."),
                         ["Study", "Fe", "Type", "Ia", "SNe", "X", "Ray", "Data", "eROSITA"])
        self.assertEqual(_words("x-rays"), ["X", "Rays"])
        supplied = _words('Planet") | other ::= "Radio\n .+ (Telescope) Café')
        self.assertEqual(supplied, ["Planet", "Radio", "Telescope"])
        vocab = Mock()
        vocab.related.return_value = ["Solar", "Map", "Asteroid", "inside|rule", "and"]
        with patch("backronym.local_creation.guided_names", return_value=[GOOD]) as names:
            result = draft(Mock(), vocab, REQ, ())
        self.assertEqual(result, [GOOD])
        words = names.call_args.args[2]
        self.assertIn("Asteroid", words)
        self.assertIn("Solar", words)
        self.assertIn("and", words)
        self.assertNotIn("inside|rule", words)
        self.assertNotIn("Map", words)
        self.assertEqual(len(words), len(set(words)))

    def test_stdin_only_for_the_offline_command(self):
        args = ["MAP", "-", "--local", str(self.folder)]
        with patch("backronym.local_creation.local_create", return_value={"target": "MAP", "suggestions": []}) as run:
            with patch("sys.stdin", StringIO("A" * 12000 + "\r\n")), redirect_stdout(StringIO()):
                self.assertEqual(main(args), 0)
            self.assertEqual(run.call_args.args[0].description, "A" * 12000)
            with patch("sys.stdin", StringIO("B" * 12001)), redirect_stderr(StringIO()):
                self.assertEqual(main(args), 2)
            run.assert_called_once()
        with patch("backronym.creation.post_completion") as post, redirect_stderr(StringIO()):
            self.assertEqual(main(["MAP", "-", "--frontier", "openai/gpt-5.4-mini"]), 2)
            post.assert_not_called()

    def test_interrupted_generation_closes_model_and_never_retries(self):
        with patch("backronym.local_creation.LocalModel") as model, \
                patch("backronym.local_creation.Vocabulary.load"), \
                patch("backronym.local_creation.draft", side_effect=RuntimeError("Stopped")) as generate, \
                patch("backronym.creation.post_completion") as post:
            with self.assertRaisesRegex(RuntimeError, "Stopped"):
                local_create(REQ, self.folder)
            generate.assert_called_once()
            model.return_value.close.assert_called_once()
            post.assert_not_called()

    def test_vocabulary_orders_by_topic_not_just_frequency(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("Vocabulary reading requires the optional local runtime.")
        fixture = self.folder / "vocabulary.npz"
        entries = dict(words=np.array(["galaxy", "stars", "shapes"]), counts=np.array([5, 20, 4]),
                       factors=np.array([[1., 0.], [0., 1.], [0.8, 0.2]]), idf=np.ones(3), norms=np.ones(3))
        np.savez(fixture, **entries)
        vocab = Vocabulary.load(fixture)
        self.assertEqual(vocab.related(["Galaxy"]), ["Galaxy", "Shapes"])
        self.assertEqual(vocab.related([])[0], "Stars")
        for field, invalid in [("norms", np.array([1, 0, 1])), ("factors", np.ones((2, 3))),
                               ("words", np.array(["good", "bad|", "star"])),
                               ("idf", np.array([1.0, float("nan"), 2.0]))]:
            np.savez(fixture, **{**entries, field: invalid})
            with self.assertRaises(ValueError):
                Vocabulary.load(fixture)

    def test_failures_to_open_vocabulary_are_actionable(self):
        import sys
        import zlib
        from zipfile import ZipFile
        file = self.folder / "vocabulary.npz"
        with patch.dict(sys.modules, {"numpy": None}):
            with self.assertRaisesRegex(RuntimeError, "local-v2 extra"):
                Vocabulary.load(file)
        try:
            import numpy  # noqa: F401
        except ImportError:
            return
        for raw in (b"", b"PK\x03\x04bad"):
            file.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "vocabulary"):
                Vocabulary.load(file)
        with ZipFile(file, "w") as archive:
            for name in ["words", "factors", "counts", "idf", "norms"]:
                archive.writestr(name + ".npy", b"Not an array")
        with self.assertRaisesRegex(ValueError, "vocabulary"):
            Vocabulary.load(file)
        with patch("numpy.load", side_effect=zlib.error("damaged compressed block")):
            with self.assertRaisesRegex(ValueError, "vocabulary"):
                Vocabulary.load(file)
