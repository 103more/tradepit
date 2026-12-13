"""HTTP gateway for TradePit clients and internal chat ingest."""

from __future__ import annotations

import json
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from tradepit.config import load_settings
from tradepit.core.chat_event import ChatEvent, ChatEventError, chat_event_from_dict

_MAX_EVENTS = 100
_events: deque[dict[str, Any]] = deque(maxlen=_MAX_EVENTS)
_events_lock = threading.Lock()


def _store_event(event: ChatEvent) -> dict[str, Any]:
    payload = event.to_dict()
    with _events_lock:
        _events.append(payload)
    return payload


def _list_events() -> list[dict[str, Any]]:
    with _events_lock:
        return list(_events)


def clear_events() -> None:
    """Clear the in-memory buffer (tests only)."""
    with _events_lock:
        _events.clear()


class TradePitAPIHandler(BaseHTTPRequestHandler):
    """HTTP handler for health checks and chat_event ingest/list."""

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/health", "/healthz"}:
            self._send_json(200, {"status": "ok"})
            return
        if path == "/v1/chat/events":
            self._send_json(200, {"events": _list_events()})
            return
        self._send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path != "/v1/chat/events":
            self._send_json(404, {"error": "not_found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            data = json.loads(raw.decode("utf-8"))
            event = chat_event_from_dict(data)
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, {"error": "invalid_json"})
            return
        except ChatEventError as exc:
            self._send_json(400, {"error": "invalid_chat_event", "detail": str(exc)})
            return

        stored = _store_event(event)
        self._send_json(201, {"event": stored})

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run() -> None:
    """Start the API gateway with health and chat_event endpoints."""
    settings = load_settings()
    server = ThreadingHTTPServer((settings.host, settings.port), TradePitAPIHandler)
    print(
        f"tradepit-api listening on {settings.host}:{settings.port} "
        f"(env={settings.env}, chat_source={settings.chat_source})"
    )
    server.serve_forever()
