"""API contract tests for configurable settlement limits and cooldown (H13)."""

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
from tradepit.api.settlement_limits import set_settlement_cooldown_clock_for_tests
from tradepit.config import Settings, load_settings
from tradepit.core.license import LicenseStatus
from tradepit.core.settlement_command import make_settlement_command
from tradepit.core.settlement_limits import SettlementLimitError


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
        operator_display_name="",
    )


def _start_api(db_path: Path) -> tuple[ThreadingHTTPServer, str]:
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
    return server, f"http://{host}:{port}"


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


def test_load_settings_reads_limit_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MIN", "-100")
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MAX", "250")
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    settings = load_settings()
    assert settings.settlement_pnl_min == -100
    assert settings.settlement_pnl_max == 250
    assert settings.settlement_cooldown_sec == 0.0


def test_load_settings_rejects_inverted_pnl_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MIN", "10")
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MAX", "-10")
    with pytest.raises(SettlementLimitError, match="pnl_min"):
        load_settings()


_NON_FINITE_ENV_VALUES = (
    "nan",
    "inf",
    "+inf",
    "Infinity",
    "+Infinity",
    "1e309",
    "-inf",
    "-Infinity",
    "-1e309",
)


@pytest.mark.parametrize("value", _NON_FINITE_ENV_VALUES)
def test_load_settings_rejects_non_finite_cooldown(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", value)
    with pytest.raises((SettlementLimitError, ValueError)):
        load_settings()


@pytest.mark.parametrize(
    "name",
    ("TRADEPIT_SETTLEMENT_PNL_MIN", "TRADEPIT_SETTLEMENT_PNL_MAX"),
)
@pytest.mark.parametrize("value", _NON_FINITE_ENV_VALUES)
def test_load_settings_rejects_non_finite_pnl_bounds(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises((SettlementLimitError, ValueError)):
        load_settings()


def test_load_settings_rejects_non_numeric_cooldown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "not-a-number")
    with pytest.raises(ValueError):
        load_settings()


def test_default_pnl_limit_rejects_over_max(db_path: Path) -> None:
    server, base = _start_api(db_path)
    try:
        command = make_settlement_command(
            "buy",
            author="alice",
            symbol="7203",
            pnl=500_001,
            command_id="over-max",
        )
        status, body = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=command.to_dict(),
        )
        assert status == 400
        assert body["error"] == "invalid_settlement_command"
        status, snap = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert snap["snapshot"]["grand_trade_count"] == 0
    finally:
        server.shutdown()
        server.server_close()


def test_configured_pnl_max_is_enforced(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MAX", "100")
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    server, base = _start_api(db_path)
    try:
        status, body = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!buy 7203 101", "author": "bob"},
        )
        assert status == 400
        assert body["error"] == "invalid_settlement_command"

        status, created = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!buy 7203 100", "author": "bob"},
        )
        assert status == 201
        assert created["snapshot"]["grand_total_pnl"] == 100
    finally:
        server.shutdown()
        server.server_close()


def test_cooldown_blocks_same_author_buy(db_path: Path) -> None:
    clock = {"now": 1000.0}
    set_settlement_cooldown_clock_for_tests(lambda: clock["now"])
    server, base = _start_api(db_path)
    try:
        first = make_settlement_command(
            "buy",
            author="carol",
            symbol="7203",
            pnl=100,
            command_id="cd-1",
        )
        status, _ = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=first.to_dict(),
        )
        assert status == 201

        second = make_settlement_command(
            "sell",
            author="carol",
            symbol="9984",
            pnl=-50,
            command_id="cd-2",
        )
        status, body = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=second.to_dict(),
        )
        assert status == 429
        assert body["error"] == "settlement_cooldown"

        other = make_settlement_command(
            "buy",
            author="dave",
            symbol="6758",
            pnl=20,
            command_id="cd-other",
        )
        status, created = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=other.to_dict(),
        )
        assert status == 201
        assert created["snapshot"]["grand_trade_count"] == 2

        clock["now"] = 1005.0
        status, later = _request(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=second.to_dict(),
        )
        assert status == 201
        assert later["snapshot"]["grand_trade_count"] == 3
    finally:
        server.shutdown()
        server.server_close()


def test_undo_allowed_during_cooldown(db_path: Path) -> None:
    clock = {"now": 50.0}
    set_settlement_cooldown_clock_for_tests(lambda: clock["now"])
    server, base = _start_api(db_path)
    try:
        status, _ = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!buy 7203 300", "author": "erin"},
        )
        assert status == 201
        status, undone = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!undo", "author": "erin"},
        )
        assert status == 201
        assert undone["snapshot"]["grand_trade_count"] == 0
    finally:
        server.shutdown()
        server.server_close()


def test_duplicate_id_skips_cooldown(db_path: Path) -> None:
    clock = {"now": 10.0}
    set_settlement_cooldown_clock_for_tests(lambda: clock["now"])
    server, base = _start_api(db_path)
    try:
        command = make_settlement_command(
            "buy",
            author="finn",
            symbol="7203",
            pnl=10,
            command_id="dup-cd",
        )
        payload = command.to_dict()
        status, _ = _request(
            f"{base}/v1/settlement/commands", method="POST", payload=payload
        )
        assert status == 201
        status, again = _request(
            f"{base}/v1/settlement/commands", method="POST", payload=payload
        )
        assert status == 200
        assert again["stored"] is False
    finally:
        server.shutdown()
        server.server_close()


def test_zero_cooldown_allows_immediate_second_post(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", "0")
    reset_settings_cache()
    server, base = _start_api(db_path)
    try:
        status, _ = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!buy 7203 1", "author": "gina"},
        )
        assert status == 201
        status, second = _request(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={"text": "!sell 7203 2", "author": "gina"},
        )
        assert status == 201
        assert second["snapshot"]["grand_trade_count"] == 2
    finally:
        server.shutdown()
        server.server_close()
