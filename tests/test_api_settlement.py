"""API contract tests for settlement commands and heatmap snapshot (H5)."""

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


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "settlement.sqlite"


@pytest.fixture(autouse=True)
def _clear_settlement() -> None:
    reset_settlement_store_for_tests()
    yield
    reset_settlement_store_for_tests()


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
        operator_display_name="",
    )


@pytest.fixture
def api_server(db_path: Path) -> str:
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
        reset_settings_cache()
        set_license_status(
            LicenseStatus(ok=False, trade_share_allowed=False, reason="missing"),
        )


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


def test_get_snapshot_empty(api_server: str) -> None:
    status, body = _request(f"{api_server}/v1/settlement/snapshot")
    assert status == 200
    assert isinstance(body["session_date"], str)
    assert len(body["session_date"]) == 10
    snap = body["snapshot"]
    assert snap["grand_total_pnl"] == 0
    assert snap["grand_trade_count"] == 0
    assert snap["symbols"] == []


def test_post_command_updates_snapshot(api_server: str) -> None:
    command = make_settlement_command(
        "buy",
        author="alice",
        symbol="7203",
        pnl=1500,
        command_id="api-buy-1",
    )
    status, created = _request(
        f"{api_server}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )
    assert status == 201
    assert created["stored"] is True
    assert created["snapshot"]["grand_trade_count"] == 1
    assert created["snapshot"]["grand_total_pnl"] == 1500

    status, snap_body = _request(f"{api_server}/v1/settlement/snapshot")
    assert status == 200
    assert snap_body["snapshot"]["grand_total_pnl"] == 1500


def test_parse_endpoint(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!sell 9984 -200", "author": "bob"},
    )
    assert status == 201
    assert body["command"]["action"] == "sell"
    assert body["command"]["symbol"] == "9984"
    assert body["command"]["pnl"] == -200
    assert body["snapshot"]["grand_total_pnl"] == -200


def test_duplicate_command_id_is_idempotent(api_server: str) -> None:
    command = make_settlement_command(
        "buy",
        author="carol",
        symbol="6758",
        pnl=100,
        command_id="dup-1",
    )
    payload = command.to_dict()
    status1, _ = _request(
        f"{api_server}/v1/settlement/commands", method="POST", payload=payload
    )
    assert status1 == 201
    status2, again = _request(
        f"{api_server}/v1/settlement/commands", method="POST", payload=payload
    )
    assert status2 == 200
    assert again["stored"] is False
    assert again["snapshot"]["grand_trade_count"] == 1


def test_undo_via_parse(api_server: str) -> None:
    buy = make_settlement_command(
        "buy",
        author="dave",
        symbol="7203",
        pnl=500,
        command_id="undo-buy",
    )
    _request(
        f"{api_server}/v1/settlement/commands",
        method="POST",
        payload=buy.to_dict(),
    )
    status, body = _request(
        f"{api_server}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!undo", "author": "dave"},
    )
    assert status == 201
    assert body["snapshot"]["grand_trade_count"] == 0


def test_invalid_command_returns_400(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/settlement/commands",
        method="POST",
        payload={"type": "settlement.command"},
    )
    assert status == 400
    assert body["error"] == "invalid_settlement_command"


def test_aggregation_error_returns_400(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/settlement/commands/parse",
        method="POST",
        payload={"text": "!undo", "author": "nobody"},
    )
    assert status == 400
    assert body["error"] == "invalid_settlement_command"
    assert "no settlement" in body.get("detail", "")


def test_replay_after_restart(db_path: Path) -> None:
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
    command = make_settlement_command(
        "buy",
        author="eve",
        symbol="7203",
        pnl=42,
        command_id="replay-1",
    )
    try:
        _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=command.to_dict(),
        )
    finally:
        server.shutdown()
        server.server_close()
        reset_settlement_store_for_tests()

    store2 = init_settlement_store(settings)
    init_heatmap_aggregator(store2)
    server2 = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread2 = threading.Thread(target=server2.serve_forever, daemon=True)
    thread2.start()
    base2 = f"http://{server2.server_address[0]}:{server2.server_address[1]}"
    try:
        status, body = _request(f"{base2}/v1/settlement/snapshot")
        assert status == 200
        assert body["snapshot"]["grand_total_pnl"] == 42
        assert body["snapshot"]["grand_trade_count"] == 1
        assert body["session_date"] == store2.session_date
    finally:
        server2.shutdown()
        server2.server_close()


def test_snapshot_totals_follow_active_session_after_date_change(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """H12: GET snapshot rolls the live process to the new calendar session."""
    current = {"date": "2099-04-01"}
    monkeypatch.setattr(
        "tradepit.api.settlement_store.current_settlement_session_date",
        lambda tz_name="UTC", now=None: current["date"],
    )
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
    command = make_settlement_command(
        "buy",
        author="frank",
        symbol="7203",
        pnl=800,
        command_id="rollover-1",
    )
    try:
        status, created = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=command.to_dict(),
        )
        assert status == 201
        assert created["snapshot"]["grand_total_pnl"] == 800

        status, before = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert before["session_date"] == "2099-04-01"
        assert before["snapshot"]["grand_total_pnl"] == 800
        assert before["snapshot"]["grand_trade_count"] == 1

        current["date"] = "2099-04-02"
        status, after = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert after["session_date"] == "2099-04-02"
        assert after["snapshot"]["grand_total_pnl"] == 0
        assert after["snapshot"]["grand_trade_count"] == 0
        assert after["snapshot"]["symbols"] == []
        assert after["snapshot"]["recent_ticker"] == []
    finally:
        server.shutdown()
        server.server_close()
        reset_settings_cache()


def test_failed_rollover_does_not_publish_previous_totals_as_new_session(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed replay must not return yesterday's totals under the new date."""
    import sqlite3

    current = {"date": "2099-05-01"}
    monkeypatch.setattr(
        "tradepit.api.settlement_store.current_settlement_session_date",
        lambda tz_name="UTC", now=None: current["date"],
    )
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
    command = make_settlement_command(
        "buy",
        author="hank",
        symbol="7203",
        pnl=800,
        command_id="fail-roll-1",
    )
    try:
        status, created = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=command.to_dict(),
        )
        assert status == 201
        assert created["snapshot"]["grand_total_pnl"] == 800

        with sqlite3.connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO settlement_log (session_date, command_id, payload)
                VALUES (?, ?, ?)
                """,
                ("2099-05-02", "corrupt-1", "not-json"),
            )
            conn.commit()

        current["date"] = "2099-05-02"
        status, failed = _request(f"{base}/v1/settlement/snapshot")
        assert status == 503
        assert failed["error"] == "settlement_unavailable"
        assert "detail" not in failed
        assert store.session_date == "2099-05-01"

        status, again = _request(f"{base}/v1/settlement/snapshot")
        assert status == 503
        assert again["error"] == "settlement_unavailable"
        assert store.session_date == "2099-05-01"

        next_command = make_settlement_command(
            "buy",
            author="hank",
            symbol="9984",
            pnl=50,
            command_id="fail-roll-2",
        )
        status, blocked = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=next_command.to_dict(),
        )
        assert status == 503
        assert blocked["error"] == "settlement_unavailable"
        assert store.session_date == "2099-05-01"
    finally:
        server.shutdown()
        server.server_close()
        reset_settings_cache()


def test_stream_start_disclaimer_does_not_clear_session(api_server: str) -> None:
    command = make_settlement_command(
        "buy",
        author="gina",
        symbol="6758",
        pnl=300,
        command_id="keep-1",
    )
    status, _ = _request(
        f"{api_server}/v1/settlement/commands",
        method="POST",
        payload=command.to_dict(),
    )
    assert status == 201

    status, shown = _request(
        f"{api_server}/v1/disclaimer/show",
        method="POST",
        payload={"occasion": "stream_start"},
    )
    assert status == 202
    assert shown["occasion"] == "stream_start"

    status, body = _request(f"{api_server}/v1/settlement/snapshot")
    assert status == 200
    assert body["snapshot"]["grand_total_pnl"] == 300
    assert body["snapshot"]["grand_trade_count"] == 1
