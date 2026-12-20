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

    def test_previous_titles_require_a_preview_and_new_consent(self):
        name = self.reply["reviews"][0]["phrase"]
        args = (*self.args, "--previous", name, "--previous", "A second idea")
        status, body, _ = self.invoke(*args, "--preview")
        self.assertEqual(status, 0)
        project = json.loads(json.loads(body)["messages"][1]["content"])
        self.assertEqual(project["previous"], [name, "A second idea"])
        status, _, summary = self.invoke(*args, answer="\n")
        self.assertEqual(status, 1)
        self.assertIn("Style      " + name, summary)
        self.assertIn("2 previous titles", summary)
        self.send.assert_not_called()
        status, out, _ = self.invoke(*args, "--json", answer="SEND\n")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["suggestions"], [])
        self.send.assert_called_once_with(body.rstrip().encode())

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

    def test_cost_and_project_summary_follow_exact_request_even_on_cancel(self):
        original = "Learning to Estimate Noisy Shapes"
        req = Request(
            "lens", "Measure\ngalaxy\tshapes. " + "More detail. " * 200 + "Final line.",
            locks=("Noisy Shapes", "Learning"), banned=("Flux",), max_internal=0,
        )
        payload = preview(req, model=self.model, original=original)
        status, out, err = self.invoke(
            req.target, req.description, "--openrouter", self.model, "--original", original,
            "--lock", "Noisy Shapes", "--lock", "Learning", "--ban", "Flux",
            "--max-internal", "0", answer="\n",
        )
        self.assertEqual((status, out), (1, ""))
        self.send.assert_not_called()
        self.assertEqual(err.count(payload), 1)
        summary = err.split(payload)[1]
        self.assertIn(f"Review LENS with {self.model}", summary)
        self.assertIn("Measure galaxy shapes.", summary)
        self.assertIn("full text above", summary)
        self.assertNotIn("Final line.", summary)
        self.assertNotIn("\t", summary)
        self.assertIn(original, summary)
        self.assertIn('"Noisy Shapes", "Learning"', summary)
        self.assertIn('"Flux"', summary)
        self.assertIn("Initials only", summary)
        self.assertIn("4,096 tokens", summary)
        self.assertIn("charged for one request.\nType SEND", summary)

    def test_generate_summary_describes_spelling_without_an_original(self):
        for limit, wording in (("1", "Up to 1 internal letter"), ("2", "Up to 2 internal letters"),
                               ("any", "Unlimited internal letters")):
            with self.subTest(limit=limit):
                status, out, err = self.invoke(*self.args, "--max-internal", limit, answer="\n")
                self.assertEqual((status, out), (1, ""))
                summary = err.split(f"Generate names for LENS with {self.model}")[1]
                self.assertIn(wording + "\n", summary)
                self.assertNotIn("Original", summary)
        self.send.assert_not_called()

    def test_unsafe_brief_fails_before_the_summary_or_send(self):
        for control in ("\x1b[2J", "\u202e"):
            with self.subTest(control=control):
                status, out, err = self.invoke(
                    "LENS", "Galaxy " + control + "shapes", "--openrouter", self.model,
                    answer="SEND\n",
                )
                self.assertEqual((status, out), (1, ""))
                self.assertNotIn(control, err)
                self.assertNotIn("Type SEND", err)
        self.send.assert_not_called()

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
            ("LENS", "brief", "--previous", "name"),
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

    def test_recheck_only_mentions_new_permissions(self):
        self.reply["reviews"][0]["phrase"] = "Measuring Asteroid Spin"
        args = ("MAP", "Measure asteroid periods.", "--openrouter", self.model, "--max-internal", "0")
        status, _, err = self.invoke(*args, answer="SEND\n\n")
        self.assertEqual(status, 0, err)
        self.assertIn("Allow up to 1 internal letter?", err)
        self.send.assert_called_once()

    def test_recheck_costs_no_additional_call_and_preserves_constraints(self):
        phrase = "Fitting Radio Interferometric Data with Autodiff in Python"
        self.reply["reviews"][0].update(phrase=phrase, precision=4.0)
        args = ("FRIDAY", "Fit radio data using autodiff", "--openrouter", self.model,
                "--max-internal", "0", "--lock", "Radio Interferometric Data", "--json")
        status, out, err = self.invoke(*args, answer="SEND\nYES\n")
        self.assertEqual(status, 0, err)
        self.assertIn("Allow skipped words and up to 1 internal letter?", err)
        self.assertEqual(json.loads(out)["suggestions"][0]["phrase"], phrase)
        self.assertEqual(json.loads(out)["counts"], {
            "returned": 1, "passed": 0, "distinct": 0, "ranked": 0, "shown": 0,
        })
        self.assertEqual(json.loads(out)["recheck_counts"], {
            "returned": 1, "passed": 1, "distinct": 1, "ranked": 1, "shown": 1,
        })
        self.send.assert_called_once()
        self.send.reset_mock()
        status, out, err = self.invoke(*args, answer="SEND\n\n")
        self.assertEqual(json.loads(out)["suggestions"], [])
        self.assertNotIn("recheck_counts", json.loads(out))
        self.send.assert_called_once()
        status, out, err = self.invoke(*args, "--ban", "Python", answer="SEND\nYES\n")
        self.assertNotIn("Type YES", err)
        self.assertEqual(json.loads(out)["suggestions"], [])

    def test_staged_preview_is_only_the_first_request_and_needs_no_key(self):
        status, out, err = self.invoke("TIDES", "-", "--staged", "--openrouter", self.model,
                                       "--preview", answer="Supernova dust.", input_tty=False, prompt_tty=False)
        self.assertEqual(status, 0, err)
        self.assertIn("First request only", err)
        self.assertIn("Nothing sent", err)
        self.assertIn("up to three", err)
        body = json.loads(out)
        self.assertEqual(json.loads(body["messages"][1]["content"]), {"description": "Supernova dust."})
        self.send.assert_not_called()

    def test_staged_cannot_mix_with_review_constraints_or_implicit_consent(self):
        for args in (("TIDES", "Supernova dust."), (*self.args, "--original", "Existing name"),
                     (*self.args, "--lock", "Suns"), (*self.args, "--ban", "Dust"),
                     (*self.args, "--previous", "Some name"), (*self.args, "--limit", "1")):
            with self.subTest(args=args):
                self.assertEqual(self.invoke(*args, "--staged", answer="SEND\n")[0], 2)
        self.assertEqual(self.invoke(*self.args, "--staged", input_tty=False, answer="SEND\n")[0], 2)
        self.send.assert_not_called()

    @patch("secrets.randbelow", return_value=42)
    def test_staged_requires_fresh_approval_and_only_valid_names_reach_the_reviewer(self, randbelow):
        title = "Tracking Infrared Dust Emission in Nearby Supernovae"
        args = ("TIDES", "Track supernova dust.", "--max-internal", "0", "--openrouter", self.model,
                "--staged", "--json")
        answers = [{"terms": ["infrared", "dust"]}, {"names": [title, "Not valid", title.lower()]},
                   {"reviews": [dict(id=0, faithful=True, precision=4, clarity=4, flair=1, reason="Good.")]}]

        def stage(body):
            self.reply = answers[self.send.call_count - 1]
            return self.respond(body)

        self.send.side_effect = stage
        # Even a pasted block of valid first-stage approvals cannot pay for unseen work.
        for text, allowed in [("SEND\n" * 3, 1), ("SEND\nSEND 2042\nSEND 2042\n", 2)]:
            self.send.reset_mock()
            status, out, err = self.invoke(*args, answer=text)
            self.assertEqual((status, out, self.send.call_count), (1, "", allowed))
        codes = ["SEND\n", "SEND 2042\n", "SEND 3042\n"]
        for n in range(3):
            self.send.reset_mock()
            status, out, err = self.invoke(*args, answer="".join(codes[:n]) + "\n")
            self.assertEqual((status, out, self.send.call_count), (1, "", n))
            self.assertIn("Cancelled", err)
            self.assertEqual(err.count("Type SEND"), n + 1)
            self.assertEqual("approved. Check OpenRouter activity" in err, bool(n))
        self.send.reset_mock()
        status, out, err = self.invoke(*args, answer="".join(codes))
        self.assertIn("Type SEND 2042", err)
        self.assertIn("Type SEND 3042", err)
        self.assertEqual((status, self.send.call_count), (0, 3), err)
        self.assertEqual(err.count("Exact OpenRouter request"), 3)
        self.assertEqual(err.count("Type SEND"), 3)
        self.assertEqual(err.count(f"{self.model} · Up to 4,096 output tokens for this step"), 3)
        self.assertEqual(err.count("Up to three billable requests"), 3)
        bodies = [json.loads(c.args[0]) for c in self.send.call_args_list]
        fields = [json.loads(b["messages"][1]["content"]) for b in bodies]
        self.assertEqual(fields[0], {"description": args[1]})
        self.assertEqual(fields[1]["optional_vocabulary"], answers[0]["terms"])
        self.assertEqual(fields[2], {"description": args[1], "names": [{"id": 0, "phrase": title}]})
        result = json.loads(out)
        self.assertEqual(result["counts"], dict(returned=3, passed=2, distinct=1, ranked=1, shown=1))
        self.assertEqual(result["suggestions"][0]["score"], 87)
        self.assertNotIn("Not valid", out)

    @patch("secrets.randbelow", return_value=42)
    def test_staged_distinguishes_empty_results_without_returning_rejected_drafts(self, randbelow):
        title = "Tracking Infrared Dust Emission from Supernovae"
        answers = "SEND\nSEND 2042\nSEND 3042\n"
        reject = dict(id=0, faithful=False, precision=0, clarity=0, flair=0, reason="Private rating")
        for names, grade, expected in [
            ([], None, "writer returned no names"),
            (["Wrong start"], None, "No draft passed spelling"),
            ([title], reject, "complete, favorable review"),
            ([title], dict(reject, faithful=None), "complete, favorable review"),
        ]:
            with self.subTest(expected=expected):
                self.send.reset_mock()
                replies = [{"terms": []}, {"names": names}, {"reviews": [grade]}]
                self.send.side_effect = lambda _: {
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(replies.pop(0))}}]
                }
                status, out, err = self.invoke("TIDES", "Track supernova dust.", "--staged",
                                               "--openrouter", self.model, answer=answers)
                self.assertEqual(status, 0, err)
                self.assertIn(expected, out)
                self.assertEqual("Review skipped" in out, grade is None)
                self.assertEqual(self.send.call_count, 2 if grade is None else 3)
                self.assertNotIn(title, out)
                self.assertNotIn("Private rating", out + err)
                self.assertNotIn("Type YES", err)

    @patch("secrets.randbelow", return_value=42)
    def test_staged_failures_report_only_approved_request_count_and_never_retry(self, randbelow):
        for failed in range(1, 4):
            with self.subTest(failed=failed):
                self.send.reset_mock()
                replies = [{"terms": []}, {"names": ["Tracking Infrared Dust Emission from Supernovae"]}]
                self.send.side_effect = [
                    {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply)}}]}
                    for reply in replies[:failed - 1] + [{"malformed": "Private reply"}]
                ]
                status, out, err = self.invoke("TIDES", "Supernova dust.", "--staged",
                                               "--openrouter", self.model, "--json",
                                               answer="SEND\nSEND 2042\nSEND 3042\n")
                self.assertEqual((status, out, self.send.call_count), (1, "", failed))
                self.assertRegex(err, rf"{failed} requests? approved\. Check OpenRouter activity")
                self.assertNotIn("Private reply", err)
