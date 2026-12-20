"""Exercise the OpenRouter boundary using a fake HTTPS connection only."""

from http.client import BadStatusLine
import json
import os
import unittest
from unittest.mock import patch

from backronym import Request, hosted, pipeline
from backronym._transport import HostedError, post_completion


KEY = "test-token-never-sent"
BODY = b'{"model":"test/model","messages":[]}'


class TransportTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, OPENROUTER_API_KEY=KEY)
        env.start()
        self.addCleanup(env.stop)
        https = patch("backronym._transport.HTTPSConnection", autospec=True)
        self.connect = https.start()
        self.addCleanup(https.stop)
        self.conn = self.connect.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.response.length = 0

    def test_exact_body_and_fixed_destination(self):
        reply = {"choices": [{"message": {"content": "µ"}}]}
        self.response.read.return_value = json.dumps(reply, ensure_ascii=False).encode()
        self.assertEqual(post_completion(BODY), reply)
        self.connect.assert_called_once_with("openrouter.ai", timeout=120)
        self.conn.request.assert_called_once_with(
            "POST", "/api/v1/chat/completions", body=BODY,
            headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY},
        )
        self.response.read.assert_called_once_with(262_145)
        self.response.close.assert_called_once()
        self.conn.close.assert_called_once()

    def test_invalid_input_never_opens_a_connection(self):
        for body in ("{}", b"", b"x" * 32_001):
            with self.assertRaises(HostedError):
                post_completion(body)
        for key in ("", " ", "bad key", KEY + "\r\nX: x", "é"):
            with patch.dict(os.environ, OPENROUTER_API_KEY=key):
                with self.assertRaisesRegex(HostedError, "OPENROUTER_API_KEY"):
                    post_completion(BODY)
        self.connect.assert_not_called()

    def test_no_redirect_retry_or_raw_error_body(self):
        for status, expected in (
            (307, "could not complete"), (401, "authentication"),
            (402, "credit"), (429, "rate limiting"), (503, "No provider"),
        ):
            with self.subTest(status=status):
                self.connect.reset_mock()
                self.response.status = status
                with self.assertRaisesRegex(HostedError, expected):
                    post_completion(BODY)
                self.connect.assert_called_once()
                self.conn.request.assert_called_once()
                self.response.read.assert_not_called()
                self.response.close.assert_called_once()
                self.conn.close.assert_called_once()

    def test_provider_errors_and_bad_replies(self):
        for raw, expected in (
            (b"x" * 262_145, "size limit"),
            (b"\xff", "unreadable"), (b"[]", "unreadable"),
            (br'{"choices":[],"cho\u0069ces":[]}', "unreadable"),
            (KEY.encode(), "unreadable"),
            (json.dumps({"echo": KEY}).encode(), "unreadable"),
            (json.dumps({"error": {"code": 402, "message": KEY}}).encode(), "credit"),
            (b'{"error":{"code":[]}}', "could not complete"),
        ):
            with self.subTest(expected=expected):
                self.response.read.return_value = raw
                with self.assertRaisesRegex(HostedError, expected) as caught:
                    post_completion(BODY)
                self.assertNotIn(KEY, str(caught.exception))
        self.response.length = 5
        self.response.read.return_value = b"{}"
        with self.assertRaisesRegex(HostedError, "incomplete"):
            post_completion(BODY)

    def test_echo_in_escaped_model_text_never_reaches_the_next_preview(self):
        terms = json.dumps({"terms": [KEY]}).replace("test", r"\u0074est")
        self.assertNotIn(KEY, terms)
        for content in (terms, "```json\n" + terms + "\n```"):
            with self.subTest(fenced=content != terms):
                self.connect.reset_mock()
                self.response.read.return_value = json.dumps({
                    "choices": [{"finish_reason": "stop", "message": {"content": content}}]
                }).encode()
                previews = []

                def approve(stage, body):
                    previews.append(body)
                    return stage == "expand"

                with self.assertRaisesRegex(HostedError, "unreadable") as caught:
                    hosted.run_pipeline(
                        Request("TIDES", "Track supernova dust."), variant=pipeline.STAGED,
                        model="openai/gpt-5.4-mini", confirm=approve,
                    )
                self.assertNotIn(KEY, str(caught.exception) + "".join(previews))
                self.assertEqual(len(previews), 1)
                self.conn.request.assert_called_once()

    def test_transport_errors_are_sanitized_and_never_retried(self):
        for failure in (TimeoutError(KEY), OSError(KEY), BadStatusLine(KEY)):
            with self.subTest(kind=type(failure).__name__):
                self.connect.reset_mock()
                self.conn.getresponse.side_effect = failure
                with self.assertRaises(HostedError) as caught:
                    post_completion(BODY)
                self.assertNotIn(KEY, str(caught.exception))
                self.assertTrue(caught.exception.__suppress_context__)
                self.conn.request.assert_called_once()
                self.conn.close.assert_called_once()
