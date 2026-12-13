"""Test the production loopback handlers without an external model or internet."""

import json
import unittest
from http.client import HTTPConnection, HTTPMessage
from io import BytesIO
from threading import Thread
from unittest.mock import Mock, patch

from backronym import Request, Result
from backronym.server import LocalServer, _Handler


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = LocalServer(0)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, payload=None, headers=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            connection.request("GET" if payload is None else "POST", path, payload,
                               headers or {"Content-Type": "application/json"})
            response = connection.getresponse()
            return response.status, response.read(), response.headers
        finally:
            connection.close()

    def test_assets(self):
        for route in ("/", "/static/style.css", "/static/app.js", "/static/orbit.svg"):
            status, content, headers = self.request(route)
            self.assertEqual(status, 200)
            self.assertTrue(content)
            self.assertIn("default-src 'self'", headers["Content-Security-Policy"])
        self.assertEqual(self.request("/../README.md")[0], 404)
        self.assertEqual(json.loads(self.request("/api/status")[1]), {"mode": "heuristic"})

    def test_input_boundaries(self):
        for payload in ("x", "null", "[]", "{}", '{"model_path":"x"}',
                        '{"target":"abc","description":"test","locks":false}'):
            self.assertEqual(self.request("/api/generate", payload)[0], 400)

    def test_rejected_headers_do_not_need_an_upload(self):
        # Reject from the headers before sending the body. Closing a connection
        # with unread upload bytes can reset it on Windows before the client
        # sees the status. Keep these as real HTTP checks, with no retries.
        for extra, status in (
            ({"Content-Length": "100000"}, 413),
            ({"Origin": "https://example.org"}, 403),
            ({"Host": "example.org"}, 403),
        ):
            with self.subTest(headers=extra):
                headers = {"Content-Type": "application/json", "Content-Length": "2",
                           "Expect": "100-continue", **extra}
                self.assertEqual(self.request("/api/generate", b"", headers)[0], status)

    def test_actual_request(self):
        payload = dict(target="FRIDAY", description="A search for faint rings in disks around "
                      "young stellar objects", locks=["Disks"], banned=[], max_internal=0, limit=1)
        status, body, _ = self.request("/api/generate", json.dumps(payload))
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(len(result["candidates"]), 1)
        first = result["candidates"][0]
        self.assertIn("Disks", first["phrase"])
        self.assertEqual(first["internal"], 0)


class TestTermsHandler(unittest.TestCase):
    def setUp(self):
        with patch("backronym.server.ThreadingHTTPServer.__init__"):
            self.server = LocalServer(7860, terms_model_path="configured.gguf")
        self.server.server_port = 7860
        self.handler = _Handler.__new__(_Handler)
        self.handler.server = self.server
        self.handler.headers = HTTPMessage()
        self.handler.headers["Host"] = "127.0.0.1:7860"
        self.handler._json = Mock()

    def post(self, **fields):
        body = json.dumps(fields).encode("utf-8")
        self.handler.path = "/api/generate"
        self.handler.headers = HTTPMessage()
        self.handler.headers["Host"] = "127.0.0.1:7860"
        self.handler.headers["Content-Type"] = "application/json"
        self.handler.headers["Content-Length"] = str(len(body))
        self.handler.rfile = BytesIO(body)
        self.handler.do_POST()

    def test_rejected_headers_leave_supplied_body_unread(self):
        for extra, body, status in (
            ({}, b" " * 100000, 413),
            ({"Origin": "https://example.org"}, b"{}", 403),
            ({"Host": "example.org"}, b"{}", 403),
        ):
            with self.subTest(headers=extra):
                self.handler._json.reset_mock()
                self.handler.path = "/api/generate"
                self.handler.headers = HTTPMessage()
                headers = {"Host": "127.0.0.1:7860", "Content-Type": "application/json",
                           "Content-Length": str(len(body)), **extra}
                for key, value in headers.items():
                    self.handler.headers[key] = value
                self.handler.rfile = BytesIO(body)
                self.handler.do_POST()
                self.handler._json.assert_called_once()
                self.assertEqual(self.handler._json.call_args.args[1], status)
                self.assertEqual(self.handler.rfile.tell(), 0)

    def test_status_and_server_only_model_path(self):
        self.handler.path = "/api/status"
        self.handler.do_GET()
        self.handler._json.assert_called_once_with({"mode": "terms"})
        with patch("backronym.server.generate", return_value=Result("RAD", (), "")) as generate:
            self.post(target="RAD", description="Radio data")
            generate.assert_called_once_with(
                Request("RAD", "Radio data"), model_path=None, terms_model_path="configured.gguf"
            )
            generate.reset_mock()
            self.post(target="RAD", description="Radio data", terms_model_path="client.gguf")
            self.assertEqual(self.handler._json.call_args.args[1], 400)
            generate.assert_not_called()

    def test_generation_error_surfaces(self):
        with patch("backronym.server.generate", side_effect=RuntimeError("model failed")):
            self.post(target="RAD", description="Radio data")
        payload, status = self.handler._json.call_args.args
        self.assertEqual(status, 503)
        self.assertIn("local model", payload["error"])
