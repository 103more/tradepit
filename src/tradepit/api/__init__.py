"""HTTP / WebSocket gateway for TradePit clients."""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tradepit.config import load_settings


class _HealthHandler(BaseHTTPRequestHandler):
    """Minimal skeleton handler exposing /health for container checks."""

    def do_GET(self) -> None:
        if self.path in {"/health", "/healthz"}:
            body = b'{"status":"ok"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        self.send_response(404)
        self.end_headers()

    def log_message(self, format: str, *args: object) -> None:
        return


def run() -> None:
    """Start the API gateway skeleton with a health endpoint."""
    settings = load_settings()
    server = ThreadingHTTPServer((settings.host, settings.port), _HealthHandler)
    print(
        f"tradepit-api skeleton listening on "
        f"{settings.host}:{settings.port} (env={settings.env})"
    )
    server.serve_forever()
