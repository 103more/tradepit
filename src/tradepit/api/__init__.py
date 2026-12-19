"""HTTP gateway for TradePit clients and internal ingest."""

from __future__ import annotations

import json
import logging
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from tradepit.api.settlement_store import (
    SettlementLogStore,
    open_sqlite_settlement_store,
)
from tradepit.config import Settings, load_settings
from tradepit.core.chat_event import ChatEvent, ChatEventError, chat_event_from_dict
from tradepit.core.disclaimer import (
    OCCASIONS,
    DisclaimerError,
    build_hide_commands,
    build_show_commands,
    load_disclaimer,
    resolve_disclaimer_path,
)
from tradepit.core.http_error import http_error
from tradepit.core.license import LicenseStatus, evaluate_license
from tradepit.core.obs_command import ObsCommand, ObsCommandError, obs_command_from_dict
from tradepit.logging_config import configure_logging

logger = logging.getLogger("tradepit.api")

_MAX_EVENTS = 100
_events: deque[dict[str, Any]] = deque(maxlen=_MAX_EVENTS)
_events_lock = threading.Lock()

_MAX_OBS_COMMANDS = 100
_obs_commands: deque[dict[str, Any]] = deque(maxlen=_MAX_OBS_COMMANDS)
_obs_commands_lock = threading.Lock()

_settings: Settings | None = None
_license_status: LicenseStatus = LicenseStatus(
    ok=False, trade_share_allowed=False, reason="missing"
)
_license_lock = threading.Lock()

_settlement_store: SettlementLogStore | None = None
_settlement_store_lock = threading.Lock()


def init_settlement_store(settings: Settings) -> SettlementLogStore:
    """Open the process-wide settlement log store (H4). Idempotent."""
    global _settlement_store
    with _settlement_store_lock:
        if _settlement_store is not None:
            return _settlement_store
        store = open_sqlite_settlement_store(
            settings.settlement_db_path,
            session_tz=settings.settlement_session_tz,
        )
        _settlement_store = store
        logger.info(
            "settlement store session_date=%s db=%s",
            store.session_date,
            store.db_path,
        )
        return store


def get_settlement_store() -> SettlementLogStore:
    """Return the active settlement log store."""
    if _settlement_store is None:
        raise RuntimeError(
            "settlement store not initialized; call init_settlement_store"
        )
    return _settlement_store


def reset_settlement_store_for_tests() -> None:
    """Close and clear the settlement store (tests only)."""
    global _settlement_store
    with _settlement_store_lock:
        if _settlement_store is not None:
            _settlement_store.close()
        _settlement_store = None


def _get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings


def _store_event(event: ChatEvent) -> dict[str, Any]:
    payload = event.to_dict()
    with _events_lock:
        _events.append(payload)
    return payload


def _list_events() -> list[dict[str, Any]]:
    with _events_lock:
        return list(_events)


def _store_obs_commands(commands: list[ObsCommand]) -> list[dict[str, Any]]:
    stored: list[dict[str, Any]] = []
    with _obs_commands_lock:
        for command in commands:
            payload = command.to_dict()
            _obs_commands.append(payload)
            stored.append(payload)
    return stored


def _list_obs_commands() -> list[dict[str, Any]]:
    with _obs_commands_lock:
        return list(_obs_commands)


def _ack_obs_commands(ids: list[str]) -> list[str]:
    wanted = {item for item in ids if item}
    if not wanted:
        return []
    removed: list[str] = []
    with _obs_commands_lock:
        kept: deque[dict[str, Any]] = deque(maxlen=_MAX_OBS_COMMANDS)
        for item in _obs_commands:
            command_id = item.get("id")
            if isinstance(command_id, str) and command_id in wanted:
                removed.append(command_id)
                continue
            kept.append(item)
        _obs_commands.clear()
        _obs_commands.extend(kept)
    return removed


def clear_events() -> None:
    """Clear the in-memory chat buffer (tests only)."""
    with _events_lock:
        _events.clear()


def clear_obs_commands() -> None:
    """Clear the in-memory OBS command buffer (tests only)."""
    with _obs_commands_lock:
        _obs_commands.clear()


def reset_settings_cache() -> None:
    """Reset cached settings (tests only)."""
    global _settings
    _settings = None


def get_license_status() -> LicenseStatus:
    """Return the last known license status (no raw token)."""
    with _license_lock:
        return _license_status


def set_license_status(status: LicenseStatus) -> None:
    """Update license status from the Discord worker or startup eval."""
    global _license_status
    with _license_lock:
        _license_status = status


def refresh_license_from_settings(settings: Settings | None = None) -> LicenseStatus:
    """Evaluate TRADEPIT_LICENSE_KEY for API-local status (env fallback)."""
    cfg = settings or _get_settings()
    status = evaluate_license(
        cfg.license_key,
        public_key_path=cfg.license_public_key_path or None,
    )
    set_license_status(status)
    return status


class TradePitAPIHandler(BaseHTTPRequestHandler):
    """HTTP handler for health, chat events, disclaimer, and OBS commands."""

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in {"/health", "/healthz"}:
            self._send_json(200, {"status": "ok"})
            return
        if path == "/v1/chat/events":
            self._send_json(200, {"events": _list_events()})
            return
        if path == "/v1/obs/commands":
            self._send_json(200, {"commands": _list_obs_commands()})
            return
        if path == "/v1/license":
            self._send_json(200, get_license_status().to_dict())
            return
        if path == "/v1/disclaimer":
            self._handle_get_disclaimer()
            return
        self._send_json(404, http_error("not_found"))

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/v1/chat/events":
            self._handle_post_chat_event()
            return
        if path == "/v1/disclaimer/show":
            self._handle_disclaimer_show()
            return
        if path == "/v1/disclaimer/hide":
            self._handle_disclaimer_hide()
            return
        if path == "/v1/obs/commands":
            self._handle_post_obs_command()
            return
        if path == "/v1/obs/commands/ack":
            self._handle_obs_ack()
            return
        if path == "/v1/license":
            self._handle_post_license_status()
            return
        self._send_json(404, http_error("not_found"))

    def _read_json_body(self) -> Any:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _handle_post_chat_event(self) -> None:
        try:
            data = self._read_json_body()
            event = chat_event_from_dict(data)
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, http_error("invalid_json"))
            return
        except ChatEventError as exc:
            self._send_json(400, http_error("invalid_chat_event", str(exc)))
            return

        stored = _store_event(event)
        self._send_json(201, {"event": stored})

    def _handle_get_disclaimer(self) -> None:
        settings = _get_settings()
        try:
            path = resolve_disclaimer_path(settings.disclaimer_path)
            document = load_disclaimer(path)
        except DisclaimerError as exc:
            self._send_json(500, http_error("disclaimer_unavailable", str(exc)))
            return
        self._send_json(
            200,
            {
                "title": document.title,
                "body": document.body,
                "text": document.text,
                "occasions": sorted(OCCASIONS),
            },
        )

    def _handle_disclaimer_show(self) -> None:
        settings = _get_settings()
        try:
            data = self._read_json_body()
            if not isinstance(data, dict):
                raise DisclaimerError("request body must be a JSON object")
            occasion = data.get("occasion")
            path = resolve_disclaimer_path(settings.disclaimer_path)
            document = load_disclaimer(path)
            commands = build_show_commands(
                document,
                source_name=settings.obs_disclaimer_source,
                occasion=occasion if isinstance(occasion, str) else "",
            )
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, http_error("invalid_json"))
            return
        except DisclaimerError as exc:
            self._send_json(400, http_error("invalid_disclaimer_request", str(exc)))
            return

        stored = _store_obs_commands(commands)
        self._send_json(
            202,
            {
                "occasion": data.get("occasion"),
                "source": settings.obs_disclaimer_source,
                "commands": stored,
            },
        )

    def _handle_disclaimer_hide(self) -> None:
        settings = _get_settings()
        try:
            commands = build_hide_commands(source_name=settings.obs_disclaimer_source)
        except DisclaimerError as exc:
            self._send_json(400, http_error("invalid_disclaimer_request", str(exc)))
            return
        stored = _store_obs_commands(commands)
        self._send_json(
            202,
            {
                "source": settings.obs_disclaimer_source,
                "commands": stored,
            },
        )

    def _handle_post_obs_command(self) -> None:
        status = get_license_status()
        if not status.trade_share_allowed:
            self._send_json(
                403,
                http_error(
                    "trade_share_restricted",
                    f"license reason={status.reason}",
                ),
            )
            return
        try:
            data = self._read_json_body()
            command = obs_command_from_dict(data)
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, http_error("invalid_json"))
            return
        except ObsCommandError as exc:
            self._send_json(400, http_error("invalid_obs_command", str(exc)))
            return
        stored = _store_obs_commands([command])
        self._send_json(202, {"command": stored[0]})

    def _handle_post_license_status(self) -> None:
        """Accept operator-safe status push from the Discord worker (no token)."""
        try:
            data = self._read_json_body()
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, http_error("invalid_json"))
            return
        if not isinstance(data, dict):
            self._send_json(
                400,
                http_error("invalid_license_status", "body must be object"),
            )
            return
        ok = data.get("ok")
        allowed = data.get("trade_share_allowed")
        reason = data.get("reason")
        if not isinstance(ok, bool) or not isinstance(allowed, bool):
            self._send_json(
                400,
                http_error(
                    "invalid_license_status",
                    "ok and trade_share_allowed must be booleans",
                ),
            )
            return
        if not isinstance(reason, str) or not reason.strip():
            self._send_json(
                400,
                http_error("invalid_license_status", "reason must be a string"),
            )
            return
        period = data.get("period", "")
        tier = data.get("tier", "")
        if period is None:
            period = ""
        if tier is None:
            tier = ""
        if not isinstance(period, str) or not isinstance(tier, str):
            self._send_json(
                400,
                http_error(
                    "invalid_license_status",
                    "period/tier must be strings",
                ),
            )
            return
        status = LicenseStatus(
            ok=ok,
            trade_share_allowed=allowed,
            reason=reason.strip(),
            period=period,
            tier=tier,
        )
        set_license_status(status)
        self._send_json(200, status.to_dict())

    def _handle_obs_ack(self) -> None:
        try:
            data = self._read_json_body()
        except UnicodeDecodeError, json.JSONDecodeError:
            self._send_json(400, http_error("invalid_json"))
            return
        if not isinstance(data, dict):
            self._send_json(400, http_error("invalid_obs_ack", "body must be object"))
            return
        raw_ids = data.get("ids")
        if not isinstance(raw_ids, list) or not raw_ids:
            self._send_json(
                400, http_error("invalid_obs_ack", "ids must be a non-empty array")
            )
            return
        ids: list[str] = []
        for item in raw_ids:
            if not isinstance(item, str) or not item.strip():
                self._send_json(
                    400, http_error("invalid_obs_ack", "ids must be non-empty strings")
                )
                return
            ids.append(item)
        removed = _ack_obs_commands(ids)
        self._send_json(200, {"acked": removed})

    def log_message(self, format: str, *args: object) -> None:
        logger.debug("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run() -> None:
    """Start the API gateway."""
    settings = load_settings()
    configure_logging(settings.log_level)
    global _settings
    _settings = settings
    status = refresh_license_from_settings(settings)
    logger.info(
        "license ok=%s reason=%s trade_share=%s",
        status.ok,
        status.reason,
        status.trade_share_allowed,
    )
    init_settlement_store(settings)
    server = ThreadingHTTPServer((settings.host, settings.port), TradePitAPIHandler)
    logger.info(
        "listening on %s:%s (env=%s, chat_source=%s)",
        settings.host,
        settings.port,
        settings.env,
        settings.chat_source,
    )
    server.serve_forever()
