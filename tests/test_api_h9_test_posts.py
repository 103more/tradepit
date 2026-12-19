"""API contract tests for H9 test posts without chat."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from tradepit.api import (
    TradePitAPIHandler,
    init_heatmap_aggregator,
    init_settlement_store,
    reset_settings_cache,
    reset_settlement_store_for_tests,
    set_license_status,
)
from tradepit.config import Settings
from tradepit.core.license import LicenseStatus

OPERATOR = "streamer-op"
DEMO_AUTHOR = "demo"


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "settlement.sqlite"


@pytest.fixture(autouse=True)
def _clear_settlement() -> None:
    reset_settlement_store_for_tests()
    reset_settings_cache()
    yield
    reset_settlement_store_for_tests()
    reset_settings_cache()
    set_license_status(
        LicenseStatus(ok=False, trade_share_allowed=False, reason="missing"),
    )


def _make_settings(db_path: Path, *, operator_display_name: str = OPERATOR) -> Settings:
    return Settings(
        env="test",
        log_level="WARNING",
        host="127.0.0.1",
        port=0,
        chat_source="dummy",
        api_url="http://127.0.0.1:8080",
        chat_interval_sec=5.0,
        youtube_api_key="",
        discord_bot_token="",
        discord_channel_id="",
        discord_license_channel_id="",
        discord_guild_id="",
        discord_command_role_id="",
        license_key="",
        license_public_key_path="",
        license_refresh_sec=21600.0,
        obs_ws_url="ws://127.0.0.1:4455",
        obs_ws_password="",
        obs_scene="",
        obs_disclaimer_source="Disclaimer",
        disclaimer_path="",
        settlement_db_path=str(db_path),
        settlement_session_tz="UTC",
        operator_display_name=operator_display_name,
    )


def _start_api(
    db_path: Path,
    *,
    licensed: bool,
    operator_display_name: str = OPERATOR,
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[ThreadingHTTPServer, str]:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", operator_display_name)
    reset_settings_cache()
    if licensed:
        set_license_status(
            LicenseStatus(ok=True, trade_share_allowed=True, reason="ok"),
        )
    else:
        set_license_status(
            LicenseStatus(ok=False, trade_share_allowed=False, reason="expired"),
        )
    settings = _make_settings(db_path, operator_display_name=operator_display_name)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


@pytest.fixture
def licensed_api(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    server, base = _start_api(db_path, licensed=True, monkeypatch=monkeypatch)
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def restricted_api(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    server, base = _start_api(db_path, licensed=False, monkeypatch=monkeypatch)
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


def _request(
    url: str, method: str = "GET", payload: dict | None = None
) -> tuple[int, dict]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            return response.status, body
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8"))
        return exc.code, body


def _assert_overlay_fields(snapshot: dict) -> None:
    assert snapshot["grand_trade_count"] >= 1
    assert snapshot["symbols"]
    assert snapshot["sectors"]
    assert snapshot["groups"]
    assert snapshot["recent_ticker"]
    ticker = snapshot["recent_ticker"][-1]
    assert ticker["author"]
    assert ticker["symbol"]
    assert "pnl" in ticker


def test_licensed_test_parse_updates_overlay_snapshot(licensed_api: str) -> None:
    status, created = _request(
        f"{licensed_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!buy 7203 1000", "author": DEMO_AUTHOR},
    )
    assert status == 201
    assert created["stored"] is True
    _assert_overlay_fields(created["snapshot"])
    assert created["snapshot"]["grand_total_pnl"] == 1000

    status, snap_body = _request(f"{licensed_api}/v1/settlement/snapshot")
    assert status == 200
    _assert_overlay_fields(snap_body["snapshot"])
    assert snap_body["snapshot"]["grand_total_pnl"] == 1000

    status, events = _request(f"{licensed_api}/v1/chat/events")
    assert status == 200
    assert events["events"] == []


def test_licensed_test_sell_and_undo(licensed_api: str) -> None:
    status, _ = _request(
        f"{licensed_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!sell 9984 -200", "author": DEMO_AUTHOR},
    )
    assert status == 201
    status, undone = _request(
        f"{licensed_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!undo", "author": DEMO_AUTHOR},
    )
    assert status == 201
    assert undone["snapshot"]["grand_trade_count"] == 0
    assert undone["snapshot"]["recent_ticker"] == []


def test_restricted_shared_test_post_rejected(restricted_api: str) -> None:
    status, snap_before = _request(f"{restricted_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap_before["snapshot"]["grand_trade_count"] == 0

    status, body = _request(
        f"{restricted_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!buy 7203 1000", "author": DEMO_AUTHOR},
    )
    assert status == 403
    assert body["error"] == "trade_share_restricted"

    status, snap_after = _request(f"{restricted_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap_after["snapshot"]["grand_trade_count"] == 0
    assert snap_after["snapshot"]["recent_ticker"] == []


def test_restricted_operator_test_post_updates_snapshot(restricted_api: str) -> None:
    status, body = _request(
        f"{restricted_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!buy 7203 1500", "author": OPERATOR},
    )
    assert status == 201
    _assert_overlay_fields(body["snapshot"])
    assert body["snapshot"]["grand_total_pnl"] == 1500
    assert body["snapshot"]["recent_ticker"][-1]["author"] == OPERATOR
