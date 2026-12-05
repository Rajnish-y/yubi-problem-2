"""Loopback-only HTTP interface for the ValuSure reviewer page."""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .cli import ROOT, sample_valuation, valuation_from_mapping
from .errors import DataValidationError

MAX_REQUEST_BYTES = 2 * 1024 * 1024


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"invalid JSON constant: {value}")


UI_ROOT = Path(__file__).with_name("ui")
SAMPLE_PATH = ROOT / "data" / "sample" / "valuation_case.json"
CONFIG_PATH = ROOT / "configs" / "default.json"
BENCHMARK_PATH = ROOT / "reports" / "benchmark.json"


class ReviewerRequestHandler(BaseHTTPRequestHandler):
    server_version = "ValuSure"
    sys_version = ""

    def log_message(self, format: str, *args: Any) -> None:
        # The local reviewer has no access log or uploaded-data persistence.
        return

    def _send(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_json(self, status: int, value: dict[str, Any]) -> None:
        self._send(
            status,
            json.dumps(value, indent=2, allow_nan=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _send_asset(self, name: str) -> None:
        asset = UI_ROOT / name
        try:
            payload = asset.read_bytes()
        except OSError:
            self._error(500, "The reviewer interface asset could not be read.")
            return
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self._send(200, payload, f"{content_type}; charset=utf-8")

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            self._send_asset("index.html")
        elif path == "/app.css":
            self._send_asset("app.css")
        elif path == "/app.js":
            self._send_asset("app.js")
        elif path == "/api/v1/benchmark":
            try:
                payload = BENCHMARK_PATH.read_bytes()
            except FileNotFoundError:
                self._error(404, "The synthetic benchmark report is not available.")
            except OSError:
                self._error(500, "The synthetic benchmark report could not be read.")
            else:
                try:
                    json.loads(payload, parse_constant=_reject_json_constant)
                except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
                    self._error(500, "The synthetic benchmark report is invalid.")
                else:
                    self._send(200, payload, "application/json; charset=utf-8")
        elif path == "/api/v1/sample":
            try:
                self._send_json(200, sample_valuation(SAMPLE_PATH, CONFIG_PATH))
            except Exception:
                self._error(500, "The bundled sample could not be evaluated.")
        else:
            self._error(404, "Route not found.")

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/v1/valuations":
            self._error(404, "Route not found.")
            return
        if self.headers.get_content_type() != "application/json":
            self._error(415, "Upload a JSON valuation file with Content-Type application/json.")
            return
        length_header = self.headers.get("Content-Length")
        try:
            length = int(length_header) if length_header is not None else -1
        except ValueError:
            length = -1
        if length < 0:
            self._error(400, "A valid Content-Length header is required.")
            return
        if length > MAX_REQUEST_BYTES:
            self._error(413, "Request exceeds the 2 MiB upload limit.")
            return
        if length == 0:
            self._error(400, "Upload a non-empty JSON valuation case.")
            return
        try:
            raw = json.loads(self.rfile.read(length), parse_constant=_reject_json_constant)
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
            self._error(400, "The uploaded file is not valid UTF-8 JSON.")
            return
        if not isinstance(raw, dict):
            self._error(400, "The valuation JSON must contain an object at the top level.")
            return
        try:
            result = valuation_from_mapping(raw, CONFIG_PATH)
        except DataValidationError as exc:
            self._error(400, str(exc))
            return
        except Exception:
            self._error(500, "The valuation could not be completed.")
            return
        self._send_json(200, result)

    def do_PUT(self) -> None:
        self._error(405, "Use POST to submit a JSON valuation case.")

    def do_DELETE(self) -> None:
        self._error(405, "This local reviewer does not store valuation cases.")


class LoopbackHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(port: int = 8000) -> LoopbackHTTPServer:
    """Create a server bound only to IPv4 loopback."""
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("port must be an integer between 0 and 65535")
    return LoopbackHTTPServer(("127.0.0.1", port), ReviewerRequestHandler)


def serve(port: int = 8000) -> None:
    server = create_server(port)
    print(f"ValuSure reviewer: http://127.0.0.1:{server.server_port} (local only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nValuSure reviewer stopped.")
    finally:
        server.server_close()