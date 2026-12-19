"""API contract tests for settlement license gate (H6)."""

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
from tradepit.core.settlement_command import make_settlement_command

OPERATOR = "streamer-op"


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


def _make_settings(db_path: Path) -> Settings:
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
        operator_display_name=OPERATOR,
    )


@pytest.fixture
def licensed_api(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", OPERATOR)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    set_license_status(
        LicenseStatus(ok=True, trade_share_allowed=True, reason="ok"),
    )
    settings = _make_settings(db_path)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    base = f"http://{host}:{port}"
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


@pytest.fixture
def restricted_api(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", OPERATOR)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    set_license_status(
        LicenseStatus(ok=False, trade_share_allowed=False, reason="expired"),
    )
    settings = _make_settings(db_path)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    base = f"http://{host}:{port}"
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


def test_licensed_shared_post_ok(licensed_api: str) -> None:
    command = make_settlement_command(
        "buy",
        author="member-1",
        symbol="7203",
        pnl=900,
        command_id="lic-shared-1",
    )
    status, body = _request(
        f"{licensed_api}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )
    assert status == 201
    assert body["snapshot"]["grand_total_pnl"] == 900


def test_restricted_non_operator_rejected_and_snapshot_unchanged(
    restricted_api: str,
) -> None:
    status, snap_before = _request(f"{restricted_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap_before["snapshot"]["grand_total_pnl"] == 0

    command = make_settlement_command(
        "buy",
        author="member-2",
        symbol="7203",
        pnl=500,
        command_id="blocked-1",
    )
    status, body = _request(
        f"{restricted_api}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )
    assert status == 403
    assert body["error"] == "trade_share_restricted"

    status, snap_after = _request(f"{restricted_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap_after["snapshot"]["grand_total_pnl"] == 0


def test_restricted_operator_post_updates_snapshot(restricted_api: str) -> None:
    command = make_settlement_command(
        "buy",
        author=OPERATOR,
        symbol="9984",
        pnl=1200,
        command_id="op-own-1",
    )
    status, body = _request(
        f"{restricted_api}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )
    assert status == 201
    assert body["snapshot"]["grand_total_pnl"] == 1200

    status, body = _request(
        f"{restricted_api}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!sell 6758 -100", "author": OPERATOR},
    )
    assert status == 201
    assert body["snapshot"]["grand_total_pnl"] == 1100


def test_restricted_empty_operator_name_blocks_all_writes(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TRADEPIT_OPERATOR_DISPLAY_NAME", raising=False)
    reset_settings_cache()
    set_license_status(
        LicenseStatus(ok=False, trade_share_allowed=False, reason="missing"),
    )
    settings = Settings(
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
        operator_display_name="",
    )
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://{server.server_address[0]}:{server.server_address[1]}"
    try:
        command = make_settlement_command(
            "buy",
            author="anyone",
            symbol="7203",
            pnl=1,
            command_id="fail-closed-1",
        )
        status, body = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=command.to_dict(),
        )
        assert status == 403
        assert body["error"] == "trade_share_restricted"
    finally:
        server.shutdown()
        server.server_close()
