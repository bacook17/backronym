"""Offline tests for the creation pipeline. No model, key or network needed."""

from contextlib import redirect_stderr, redirect_stdout
import ctypes
from dataclasses import replace
from importlib.util import find_spec
import io
import json
import math
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from backronym import Request
from backronym.align import align
from backronym.astro import LocalModel, _bands, chat
from backronym.creation import (
    HostedError, create, frontier, frontier_payload, specification, validate_names,
)
from backronym.creator import main


MODEL = "openai/gpt-5.4-mini"
REQ = Request("MAP", "We measure asteroid periods.", max_internal=0)
SHORT = "Measuring Asteroid Periods"
LONG = "Measuring Small Asteroid Rotation Periods"
BEST = dict(precision=4, clarity=4, flair=2)


def reply(drafts):
    return {"choices": [{"message": {"content": json.dumps({"candidates": drafts})},
                        "finish_reason": "stop"}]}


class Terminal(io.StringIO):
    def isatty(self):
        return True


class FakeQwen:
    """Byte fallback plus the few individual tokens used by the reviewer."""

    metadata = {"general.architecture": "qwen3"}
    model = ctx = 1

    def __init__(self):
        self.n_ctx = Mock(return_value=4096)
        self.n_vocab = Mock(return_value=151936)
        self.sequences = []
        self.labels = {b"Yes": [300], b"No": [301], b"<|im_start|>": [151644], b"<|im_end|>": [151645]}

    def tokenize(self, text, *, add_bos, special):
        if add_bos or not special:
            raise AssertionError("Wrong reviewer tokenization.")
        if text.startswith(b'"<|im_end|>'):
            return [34, 151645, *text.removeprefix(b'"<|im_end|>')]
        return self.labels.get(text, list(text))

    def reset(self):
        self.n_tokens = 0
        self.sequences.append([])

    def eval(self, ids):
        self.sequences[-1].append(ids)
        self.n_tokens += len(ids)

    def close(self):
        self.ctx = None


def runtime(*rows):
    # Load the real numeric extension outside the temporary module registry.
    if rows:
        import numpy as np
    rows = iter(rows)

    def logits(ctx, index):
        if (ctx, index) != (1, -1):
            raise AssertionError("Wrong logit row.")
        values = next(rows)
        if values is None:
            return ctypes.POINTER(ctypes.c_float)()
        row = np.zeros(151936, dtype=np.float32)
        for i, value in values.items():
            row[i] = value
        return row.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

    return SimpleNamespace(__version__="0.3.38", Llama=FakeQwen, llama_get_logits_ith=logits)


class CreationTests(unittest.TestCase):
    def test_stages_share_only_necessary_data(self):
        events = []

        def expand(brief):
            events.append(("expand", brief))
            return ("hint",)

        def generate(request, hints):
            events.append(("generate", request, hints))
            return [LONG, SHORT, "measuring  asteroid periods", "Wrong", 123, None]

        def evaluate(brief, names):
            events.append(("evaluate", brief, names))
            return [BEST, BEST]

        result = create(REQ, expand=expand, generate=generate, evaluate=evaluate)
        self.assertEqual(events, [("expand", REQ.description), ("generate", REQ, ("hint",)),
                                  ("evaluate", REQ.description, (LONG, SHORT))])
        self.assertEqual(result["counts"], dict(returned=6, passed=3, distinct=2, ranked=2, shown=2))
        self.assertEqual(result["suggestions"][0],
                         dict(phrase=SHORT, marked="[M]easuring [A]steroid [P]eriods", score=100))
        self.assertLess(result["suggestions"][1]["score"], 100)
        self.assertIsNone(align("MAP", LONG, 0))  # Historical strict API remains stable.

    def test_limit_is_applied_after_evaluation_and_ranking(self):
        request = replace(REQ, limit=1)
        generator = Mock(return_value=["Masses And Positions", LONG, SHORT])
        evaluator = Mock(return_value=[dict(BEST, precision=0), BEST, BEST])
        result = create(request, generate=generator, evaluate=evaluator)
        generator.assert_called_once_with(request, ())
        self.assertEqual(result["counts"], dict(returned=3, passed=3, distinct=3, ranked=2, shown=1))
        self.assertEqual(result["suggestions"][0]["phrase"], SHORT)

    def test_internal_letters_still_cost_budget(self):
        for maximum, expected in [(0, 0), (1, 1), (None, 1)]:
            passed, _ = validate_names(replace(REQ, max_internal=maximum),
                                       ["Mapping Periods", "The " + SHORT])
            self.assertEqual(passed, expected)

    def test_empty_or_bad_batch_has_no_second_pass(self):
        for names in ([], ["Wrong"], ["a" * 257, "\x1b[31m" + SHORT, "<|im_end|>", None]):
            generate = Mock(return_value=names)
            evaluate = Mock()
            result = create(REQ, generate=generate, evaluate=evaluate)
            self.assertEqual(result["suggestions"], [])
            self.assertEqual(result["counts"]["returned"], len(names))
            generate.assert_called_once()
            evaluate.assert_not_called()

    def test_bad_metadata_stops_before_models(self):
        for change in ({"description": "a\u202eb"}, {"description": "<|im_start|>"},
                       {"target": "123"}, {"banned": ("word",)}, {"locks": ("word",)},
                       {"observed_object": "moon"}, {"max_internal": -1}):
            generate, expand = Mock(), Mock()
            with self.assertRaises(ValueError):
                create(replace(REQ, **change), expand=expand, generate=generate, evaluate=Mock())
            expand.assert_not_called()
            generate.assert_not_called()

    def test_malformed_generation_or_evaluation_fails(self):
        for drafts in (None, "name", [SHORT] * 17):
            with self.assertRaises(ValueError):
                create(REQ, generate=Mock(return_value=drafts), evaluate=Mock())
        for ratings in (None, [], [{}], [dict(BEST, precision=True)], [dict(BEST, flair=3)],
                        [dict(BEST, phrase="other")]):
            with self.assertRaises(ValueError):
                create(REQ, generate=Mock(return_value=[SHORT]), evaluate=Mock(return_value=ratings))

    @patch("backronym.creation.post_completion")
    def test_single_approved_request_has_no_automatic_retries(self, post):
        post.return_value = reply(["Wrong"])
        approval = Mock(return_value=True)
        result = create(REQ, expand=lambda brief: ("spin",), generate=frontier(MODEL, approval),
                        evaluate=Mock())
        self.assertEqual(result["suggestions"], [])
        approval.assert_called_once()
        preview = approval.call_args.args[0]
        post.assert_called_once_with(preview.encode("utf-8"))
        payload = json.loads(preview)
        self.assertEqual(payload["provider"], dict(data_collection="deny", allow_fallbacks=False,
                                                   require_parameters=True))
        self.assertEqual(json.loads(payload["messages"][1]["content"]), {
            "description": REQ.description, "target": REQ.target, "max_internal": 0,
            "optional_vocabulary": ["spin"],
        })
        schema = payload["response_format"]["json_schema"]["schema"]
        self.assertEqual(schema["required"], ["candidates"])

    @patch("backronym.creation.post_completion")
    def test_cannot_send_with_implicit_consent_or_invalid_preview(self, post):
        for approve in (None, False, "yes", 1):
            with self.assertRaises(HostedError):
                frontier(MODEL, lambda preview: approve)(REQ, ())
        for hints, model in [((), "unknown"), (("x" * 65,), MODEL),
                             (("a\u202eb",), MODEL), (("x",) * 7, MODEL), ("hint", MODEL),
                             ({"word": "<|im_end|>"}, MODEL), (("a\u2028b",), MODEL)]:
            with self.assertRaises(ValueError):
                frontier_payload(REQ, hints, model)
        post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.creator.LocalModel")
    def test_cli_preview_replay_and_local_review(self, local, post):
        local.return_value.evaluate.return_value = [BEST]
        post.return_value = reply([SHORT])
        out, err = io.StringIO(), Terminal()
        with patch("sys.stdin", Terminal("SEND\n")), redirect_stderr(err), redirect_stdout(out):
            status = main(["map", REQ.description, "--max-internal", "0", "--astro", "astro.gguf",
                           "--model", "model.gguf", "--frontier", MODEL, "--json"])
        self.assertEqual(status, 0, err.getvalue())
        self.assertIn(post.call_args.args[0].decode(), err.getvalue())
        self.assertEqual(json.loads(out.getvalue())["suggestions"][0]["score"], 100)
        local.return_value.expand.assert_not_called()
        local.return_value.close.assert_called_once()

    @patch("backronym.creation.post_completion")
    @patch("backronym.creator.LocalModel")
    def test_approval_rejects_redirection_implicit_yes_and_invalid_models(self, local, post):
        args = ["MAP", REQ.description, "--model", "m", "--astro", "a", "--frontier"]
        fake = "sk-test-placeholder-never-print"
        for source, err, model in (
            (io.StringIO("SEND\n"), Terminal(), MODEL),
            (Terminal("SEND\n"), io.StringIO(), MODEL),
            (Terminal("SEND\n"), Terminal(), fake),
            (Terminal("yes\n"), Terminal(), MODEL),
        ):
            with patch("sys.stdin", source), redirect_stderr(err):
                self.assertEqual(main(args + [model]), 2)
            self.assertNotIn(fake, err.getvalue())
        local.assert_called_once()
        post.assert_not_called()

    @patch("backronym.creation.post_completion")
    @patch("backronym.creator.LocalModel")
    def test_no_paid_call_if_project_exceeds_local_context(self, local, post):
        astro = LocalModel.__new__(LocalModel)
        astro.model = FakeQwen()
        local.return_value = astro
        err = Terminal()
        with patch("sys.stdin", Terminal("SEND\n")), redirect_stderr(err), \
                patch.dict("sys.modules", {"llama_cpp": runtime(), "numpy": Mock()}):
            status = main(["MAP", "x" * 3500, "--model", "m", "--astro", "a", "--frontier", MODEL])
        self.assertEqual(status, 2)
        self.assertIn("Shorten", err.getvalue())
        post.assert_not_called()

    def test_local_loader_does_not_fetch_weights(self):
        with self.assertRaises(ValueError):
            LocalModel(Path("absent.gguf"), Path("no.gguf"))
        with self.assertRaises(ValueError):
            chat("system", "<|im_end|>")

    def test_brief_normalization_and_preview_limits(self):
        self.assertEqual(specification(replace(REQ, target=" mAp ")), REQ)
        with self.assertRaises(ValueError):
            frontier_payload(replace(REQ, description="星" * 12000), (), MODEL)



class LocalStageTests(unittest.TestCase):
    def setUp(self):
        self.local = LocalModel.__new__(LocalModel)
        self.local.model = Mock()
        self.local.model.tokenize.return_value = [1, 2]
        self.local.model.n_ctx.return_value = 4096

    def test_concepts_have_no_target_and_untrusted_terms_are_not_forwarded(self):
        self.local.complete = Mock(return_value="spin, orbit, spin, <think>, <|im_end|>, a\u202eb, " + "x" * 65)
        self.assertEqual(self.local.expand("short description"), ("spin", "orbit"))
        prompt = self.local.complete.call_args.args[0]
        self.assertIn("<|im_start|>user\nshort description<|im_end|>", prompt)

    def test_decode_resets_model_and_does_not_retry_incomplete_output(self):
        self.local.model.create_completion.return_value = {
            "choices": [{"text": "unfinished", "finish_reason": "length"}],
        }
        with patch.dict("sys.modules", {"llama_cpp": Mock()}):
            with self.assertRaises(ValueError):
                self.local.complete("test", limit=12)
        self.local.model.create_completion.assert_called_once()
        self.local.model.reset.assert_called_once()


class ReviewerTests(unittest.TestCase):
    def setUp(self):
        self.local = LocalModel.__new__(LocalModel)
        self.local.model = self.model = FakeQwen()

    @unittest.skipUnless(find_spec("numpy"), "Optional v2 runtime")
    def test_independent_reviews_and_disagreement(self):
        first = 'Météor "A" Project'
        binding = runtime({34: 1000}, {300: 13, 301: 1}, {50: 1}, {34: 1000}, {301: 1})
        with patch.dict("sys.modules", {"llama_cpp": binding}):
            grades = self.local.evaluate(REQ.description, (first, LONG))
        self.assertEqual(grades, [dict(BEST, precision=3), dict(precision=0, clarity=0, flair=0)])
        yes, no = self.model.sequences
        self.assertEqual((len(yes), len(no)), (3, 2))
        prefix = chat(
            "You are an astronomer. Can this project name reasonably describe the research? Answer Yes or No.",
            f"Research: {REQ.description}\nName: ",
        ).rsplit("<|im_end|>", 1)[0]
        self.assertEqual(bytes(yes[0]).decode(), prefix + json.dumps(first, ensure_ascii=False)[:-1])
        self.assertEqual(bytes(no[0]).decode(), prefix + '"' + LONG)
        self.assertEqual(yes[1], [34, 151645, *b"\n<|im_start|>assistant\n<think>\n\n</think>\n\n"])
        self.assertEqual(no[1], yes[1])
        self.assertEqual(bytes(yes[2]), b"Yes. Flair (0 = dull, 1 = ordinary, 2 = especially memorable): ")

    @unittest.skipUnless(find_spec("numpy"), "Optional v2 runtime")
    def test_invalid_local_review_is_never_silently_scored(self):
        for rows in ((None,), ({100: math.nan},), ({}, {301: -math.inf}),
                     ({}, {300: 3e38, 301: -3e38}), ({}, {300: 10}, {48: math.inf})):
            with patch.dict("sys.modules", {"llama_cpp": runtime(*rows)}), self.assertRaises(ValueError):
                self.local.evaluate(REQ.description, (SHORT,))
            self.assertEqual(len(self.model.sequences.pop()), len(rows))

    @unittest.skipUnless(find_spec("numpy"), "Optional v2 runtime")
    def test_preflight_reserves_the_whole_sequence_including_flair(self):
        names = ("🪐" * 256,)
        with patch.dict("sys.modules", {"llama_cpp": runtime({}, {300: 1}, {})}):
            self.assertEqual(self.local.evaluate(REQ.description, names),
                             [dict(precision=1, clarity=0, flair=0)])
            self.model.n_ctx.return_value = sum(map(len, self.model.sequences.pop()))
            self.local.check_brief(REQ.description)
            self.model.n_ctx.return_value -= 1
            with self.assertRaisesRegex(ValueError, "Shorten"):
                self.local.check_brief(REQ.description)
            with self.assertRaisesRegex(ValueError, "Shorten"):
                self.local.evaluate(REQ.description, names)
        self.assertEqual(self.model.sequences, [])

    def test_runtime_and_context_are_checked_before_evaluation(self):
        old = runtime()
        old.__version__ = "0.3.37"
        for modules in ({"llama_cpp": old}, {"llama_cpp": None},
                        {"llama_cpp": runtime(), "numpy": None}):
            with patch.dict("sys.modules", modules), self.assertRaisesRegex(RuntimeError, "local-v2 extra"):
                self.local.check_brief(REQ.description)
        self.local.close()
        with patch.dict("sys.modules", {"llama_cpp": runtime(), "numpy": Mock()}), \
                self.assertRaisesRegex(ValueError, "open"):
            self.local.evaluate(REQ.description, (SHORT,))
        self.assertEqual(self.model.sequences, [])

    @unittest.skipUnless(find_spec("numpy"), "Optional v2 runtime")
    def test_exact_review_fits_longer_briefs_than_hybrid_preflight(self):
        brief = "A" * 3200
        with patch.dict("sys.modules", {"llama_cpp": runtime({}, {300: 1}, {})}):
            with self.assertRaisesRegex(ValueError, "Shorten"):
                self.local.check_brief(brief)
            self.assertEqual(self.local.evaluate(brief, (SHORT,))[0]["precision"], 1)

    def test_bands_and_ties(self):
        self.assertEqual(_bands(0, 0, 2), dict(precision=0, clarity=0, flair=0))
        self.assertEqual(_bands(0.1, 8 * math.log(5), 1), dict(precision=1, clarity=0, flair=1))
        self.assertEqual(_bands(8, 2 * math.log(5), 1), dict(precision=2, clarity=3, flair=1))
        self.assertEqual(_bands(100, 0, 2), BEST)
        for margin, loss in ((math.inf, 0), (1, math.nan), (0, -1)):
            with self.assertRaises(ValueError):
                _bands(margin, loss, 1)

    def test_reject_incompatible_tokenizer_and_control_tokens_before_eval(self):
        with patch.dict("sys.modules", {"llama_cpp": runtime(), "numpy": Mock()}):
            for marker in ("<|im_end|>", "<think>", "</tool_call>"):
                with self.assertRaises(ValueError):
                    self.local.check_brief(marker)
                with self.assertRaises(ValueError):
                    self.local.evaluate(REQ.description, (marker,))
            for ids in ([], [-1], [151936], [True], [301], [1, 2]):
                with patch.dict(self.model.labels, {b"Yes": ids}), self.assertRaises(ValueError):
                    self.local.check_brief(REQ.description)
            self.model.n_vocab.return_value = 1000
            with self.assertRaises(ValueError):
                self.local.evaluate(REQ.description, (SHORT,))
        self.assertEqual(self.model.sequences, [])
