"""Exercise CLI consent and real payload handling with no network or credentials."""

import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from backronym.cli import main
from backronym.hosted import preview
from backronym.types import Request


class Terminal(io.StringIO):
    def isatty(self):
        return True


class HostedCliTests(unittest.TestCase):
    model = "openai/gpt-5.4-mini"
    args = ("LENS", "Estimate galaxy shapes", "--openrouter", model)

    def setUp(self):
        self.reply = {
            "question": "", "reviews": [{
                "phrase": "Learning Ellipticities from Noisy Shapes",
                "faithful": True, "precision": 4, "clarity": 4, "flair": 1,
                "reason": "Names the estimated quantity.",
            }],
        }
        stub = patch("backronym.hosted.post_completion", side_effect=self.respond)
        self.send = stub.start()
        self.addCleanup(stub.stop)

    def respond(self, body):
        self.assertIn(body.decode(), sys.stderr.getvalue())
        return {"choices": [{
            "finish_reason": "stop", "message": {"content": json.dumps(self.reply)}
        }]}

    def invoke(self, *args, answer="", input_tty=True, prompt_tty=True):
        stdin = Terminal(answer) if input_tty else io.StringIO(answer)
        stdout = io.StringIO()
        stderr = Terminal() if prompt_tty else io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr), patch("sys.stdin", stdin):
            status = main(list(args))
        return status, stdout.getvalue(), stderr.getvalue()

    def test_preview_works_without_terminal_and_never_sends(self):
        result = self.invoke(
            "generate", "LENS", "-", "--openrouter", self.model, "--preview",
            "--original", "Learning to Estimate Noisy Shapes", "--lock", "Shapes",
            "--ban", "New", "--max-internal", "0", "--limit", "2",
            answer="Galaxy shapes", input_tty=False, prompt_tty=False,
        )
        payload = preview(
            Request("LENS", "Galaxy shapes", locks=("Shapes",), banned=("New",),
                    max_internal=0, limit=2),
            model=self.model, original="Learning to Estimate Noisy Shapes",
        )
        self.assertEqual(result, (0, payload + "\n", ""))
        self.send.assert_not_called()

    def test_only_explicit_consent_sends_and_json_stays_clean(self):
        for answer in ("", "\n", "yes\n", "send\n", "cancel\nSEND\n"):
            with self.subTest(answer=answer):
                status, out, err = self.invoke(*self.args, answer=answer)
                self.assertEqual((status, out), (1, ""))
                self.assertIn("charged", err)
                self.assertIn("Cancelled", err)
                self.send.assert_not_called()
        status, out, err = self.invoke(*self.args, "--json", answer="SEND\nSEND\n")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["suggestions"][0]["score"], 94)
        payload = preview(Request("LENS", "Estimate galaxy shapes"), model=self.model)
        self.assertIn(payload, err)
        self.send.assert_called_once_with(payload.encode())

    def test_invalid_model_never_echoes_input(self):
        invalid = "sk-or-mistyped-token"
        status, out, err = self.invoke("LENS", "brief", "--openrouter", invalid, answer="SEND\n")
        self.assertEqual((status, out), (1, ""))
        self.assertNotIn(invalid, err)
        self.send.assert_not_called()

    def test_refuses_hidden_preview_and_piped_confirmation(self):
        for input_tty, prompt_tty in ((False, True), (True, False)):
            status, out, err = self.invoke(
                *self.args, answer="SEND\n", input_tty=input_tty, prompt_tty=prompt_tty
            )
            self.assertEqual((status, out), (2, ""))
            self.assertIn("interactive terminal", err)
        self.send.assert_not_called()

    def test_invalid_combinations_do_not_reach_hosted_client(self):
        for args in (
            ("LENS", "brief", "--original", "name"), ("LENS", "brief", "--preview"),
            (*self.args, "--model", "file.gguf"), (*self.args, "--prompt"),
            (*self.args, "--answers", "file.json"), (*self.args, "--observed-object", "star"),
            ("LENS", "--file", "-", "--openrouter", self.model),
            ("LENS", "-", "--openrouter", self.model),
        ):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args, answer="SEND\n")[0], 2)
        self.send.assert_not_called()

    def test_review_shows_one_score_and_sanitizes_terminal_text(self):
        original = "Learning to Estimate Noisy Shapes"
        self.reply["original"] = {"faithful": False, "reason": "Wrong quantity."}
        self.reply["reviews"].append({
            **self.reply["reviews"][0], "phrase": "Learning Ellipticities from Noisy Sources",
            "reason": "Another idea.\x1b[2J",
        })
        status, out, _ = self.invoke(*self.args, "--original", original, answer="SEND\n")
        self.assertEqual(status, 0)
        self.assertIn("OpenRouter", out)
        self.assertIn(original, out.replace("[", "").replace("]", ""))
        self.assertIn("Wrong quantity.", out)
        self.assertNotIn("\x1b", out)
        self.assertIn("[L]earning", out)
        self.assertIn("94/100", out)
        self.assertEqual(out.count("/100"), 1)
        payload = preview(Request("LENS", "Estimate galaxy shapes"), model=self.model,
                          original=original)
        self.send.assert_called_once_with(payload.encode())

    def test_empty_shortlist_shows_one_question(self):
        self.reply.update(reviews=[], question="What do you measure?")
        status, out, _ = self.invoke(*self.args, answer="SEND\n")
        self.assertEqual(status, 0)
        self.assertIn("What do you measure?", out)
        self.assertNotIn("/100", out)
        self.send.assert_called_once()

    def test_recheck_costs_no_additional_call_and_preserves_constraints(self):
        phrase = "Fitting Radio Interferometric Data with Autodiff in Python"
        self.reply["reviews"][0].update(phrase=phrase, precision=4.0)
        args = ("FRIDAY", "Fit radio data using autodiff", "--openrouter", self.model,
                "--max-internal", "0", "--lock", "Radio Interferometric Data", "--json")
        status, out, err = self.invoke(*args, answer="SEND\nYES\n")
        self.assertEqual(status, 0, err)
        self.assertIn("1 internal letter", err)
        self.assertEqual(json.loads(out)["suggestions"][0]["phrase"], phrase)
        self.send.assert_called_once()
        self.send.reset_mock()
        status, out, err = self.invoke(*args, answer="SEND\n\n")
        self.assertEqual(json.loads(out)["suggestions"], [])
        self.send.assert_called_once()
        status, out, err = self.invoke(*args, "--ban", "Python", answer="SEND\nYES\n")
        self.assertNotIn("Type YES", err)
        self.assertEqual(json.loads(out)["suggestions"], [])
