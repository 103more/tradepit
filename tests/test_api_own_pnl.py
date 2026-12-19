"""API contract tests for own-P&L only mode (H15)."""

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
LICENSED = LicenseStatus(ok=True, trade_share_allowed=True, reason="ok")
RESTRICTED = LicenseStatus(ok=False, trade_share_allowed=False, reason="expired")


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


def _make_settings(db_path: Path, *, operator_display_name: str) -> Settings:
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
    db_path: Path, *, operator_display_name: str
) -> tuple[str, ThreadingHTTPServer]:
    settings = _make_settings(db_path, operator_display_name=operator_display_name)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return f"http://{host}:{port}", server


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


def _post_buy(base: str, *, author: str, pnl: int, command_id: str) -> tuple[int, dict]:
    command = make_settlement_command(
        "buy",
        author=author,
        symbol="7203",
        pnl=pnl,
        command_id=command_id,
    )
    return _request(
        f"{base}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )


@pytest.fixture
def licensed_api(db_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", OPERATOR)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    set_license_status(LICENSED)
    base, server = _start_api(db_path, operator_display_name=OPERATOR)
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()


def test_restricted_snapshot_hides_prior_shared_posts(licensed_api: str) -> None:
    status, body = _post_buy(
        licensed_api, author="member-1", pnl=500, command_id="shared-1"
    )
    assert status == 201
    status, body = _post_buy(
        licensed_api, author=OPERATOR, pnl=1200, command_id="own-1"
    )
    assert status == 201
    assert body["snapshot"]["grand_total_pnl"] == 1700

    set_license_status(RESTRICTED)
    status, snap = _request(f"{licensed_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap["snapshot"]["grand_total_pnl"] == 1200
    assert snap["snapshot"]["grand_trade_count"] == 1
    authors = [row["author"] for row in snap["snapshot"]["recent_ticker"]]
    assert authors == [OPERATOR]


def test_restricted_operator_post_updates_own_snapshot(licensed_api: str) -> None:
    status, _body = _post_buy(
        licensed_api, author="member-1", pnl=500, command_id="shared-2"
    )
    assert status == 201
    set_license_status(RESTRICTED)

    status, body = _post_buy(
        licensed_api, author="member-2", pnl=300, command_id="blocked-2"
    )
    assert status == 403
    assert body["error"] == "trade_share_restricted"

    status, body = _post_buy(licensed_api, author=OPERATOR, pnl=800, command_id="own-2")
    assert status == 201
    assert body["snapshot"]["grand_total_pnl"] == 800
    assert body["snapshot"]["recent_ticker"][0]["author"] == OPERATOR

    status, snap = _request(f"{licensed_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap["snapshot"]["grand_total_pnl"] == 800


def test_license_restore_returns_shared_snapshot(licensed_api: str) -> None:
    status, _body = _post_buy(licensed_api, author="member-1", pnl=500, command_id="s3")
    assert status == 201
    status, _body = _post_buy(licensed_api, author=OPERATOR, pnl=200, command_id="o3")
    assert status == 201
    set_license_status(RESTRICTED)
    status, snap = _request(f"{licensed_api}/v1/settlement/snapshot")
    assert snap["snapshot"]["grand_total_pnl"] == 200

    set_license_status(LICENSED)
    status, snap = _request(f"{licensed_api}/v1/settlement/snapshot")
    assert status == 200
    assert snap["snapshot"]["grand_total_pnl"] == 700
    assert snap["snapshot"]["grand_trade_count"] == 2


def test_restricted_empty_operator_snapshot_is_empty(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", OPERATOR)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    set_license_status(LICENSED)
    base, server = _start_api(db_path, operator_display_name=OPERATOR)
    try:
        assert _post_buy(base, author="member-1", pnl=500, command_id="s4")[0] == 201
        monkeypatch.delenv("TRADEPIT_OPERATOR_DISPLAY_NAME", raising=False)
        reset_settings_cache()
        set_license_status(RESTRICTED)
        status, snap = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert snap["snapshot"]["grand_total_pnl"] == 0
        assert snap["snapshot"]["grand_trade_count"] == 0
        assert snap["snapshot"]["recent_ticker"] == []
    finally:
        server.shutdown()
        server.server_close()
