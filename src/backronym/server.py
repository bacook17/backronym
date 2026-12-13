"""A loopback-only web interface with local assets and no telemetry."""

import json
import webbrowser
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit

from .engine import generate
from .types import Request

_MAX_REQUEST = 96 * 1024
_CONTENT_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "style.css": "text/css; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "orbit.svg": "image/svg+xml",
}


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Neither input nor URL parameters belong in logs for unpublished projects.
        pass

    def _send(self, status, content, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _json(self, data, status=200):
        self._send(status, json.dumps(data).encode("utf-8"))

    def _local(self):
        port = self.server.server_port
        hosts = (f"127.0.0.1:{port}", f"localhost:{port}")
        host = self.headers.get("Host")
        origin = self.headers.get("Origin")
        if host not in hosts or (origin is not None and origin != f"http://{host}"):
            self._json({"error": "Open the local address printed in your terminal."}, 403)
            return False
        return True

    def do_GET(self):
        if not self._local():
            return
        path = urlsplit(self.path).path
        if path == "/api/status":
            if self.server.terms_model_path is not None:
                mode = "terms"
            elif self.server.model_path is not None:
                mode = "gguf"
            else:
                mode = "heuristic"
            self._json({"mode": mode})
            return
        asset = "index.html" if path == "/" else path.removeprefix("/static/")
        if asset in _CONTENT_TYPES:
            resource = files("backronym").joinpath("static", asset)
            if resource.is_file():
                self._send(200, resource.read_bytes(), _CONTENT_TYPES[asset])
                return
        self._json({"error": "Unknown path."}, 404)

    def do_POST(self):
        if not self._local():
            return
        if self.path != "/api/generate":
            self._json({"error": "Unknown path."}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "Expected JSON."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            size = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            size = -1
        if not 0 <= size <= _MAX_REQUEST:
            self._json({"error": "Missing or excessive request size."}, 413)
            return
        try:
            body = json.loads(self.rfile.read(size))
            request = Request(**body)
        except (ValueError, TypeError, RecursionError):
            self._json({"error": "Expected a JSON object with target and description."}, 400)
            return
        try:
            result = generate(
                request,
                model_path=self.server.model_path,
                terms_model_path=self.server.terms_model_path,
            )
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except (RuntimeError, OSError):
            self._json({"error": "Could not run the local model. Check its path and installation."}, 503)
        else:
            self._json(asdict(result))


class LocalServer(ThreadingHTTPServer):
    """Bind only to the user's machine, even when launched from a shared host."""

    def __init__(
        self, port: int, model_path: str | None = None, *, terms_model_path: str | None = None
    ):
        if model_path is not None and terms_model_path is not None:
            raise ValueError("Choose either a local model or a terms model.")
        self.model_path = model_path
        self.terms_model_path = terms_model_path
        super().__init__(("127.0.0.1", port), _Handler)


def serve(
    *,
    port: int = 7860,
    model_path: str | None = None,
    terms_model_path: str | None = None,
    open_browser: bool = True,
) -> None:
    if not 0 <= port <= 65535:
        raise ValueError("Choose a port between 0 and 65535.")
    with LocalServer(port, model_path, terms_model_path=terms_model_path) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"BACKRONYM running at {url}  (Ctrl+C to stop)", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
