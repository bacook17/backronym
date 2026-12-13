"""Test the production loopback handlers without an external model or internet."""

import json
import unittest
from http.client import HTTPConnection
from threading import Thread

from backronym.server import LocalServer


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
        self.assertEqual(self.request("/api/generate", " " * 100000)[0], 413)
        for header in ("Origin", "Host"):
            self.assertEqual(self.request("/api/generate", "{}", {header: "example.org"})[0], 403)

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
