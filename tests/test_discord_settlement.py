"""Discord adapter tests for H11 settlement ingest (!buy / !sell / !undo)."""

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
from tradepit.integrations.discord import commands as cmd_mod

LICENSED = LicenseStatus(
    ok=True,
    trade_share_allowed=True,
    reason="ok",
    period="2026-04",
    tier="streamer",
)
RESTRICTED = LicenseStatus(ok=False, trade_share_allowed=False, reason="expired")
OPERATOR = "streamer-op"


def _message(
    message_id: str,
    content: str,
    *,
    username: str = "member-1",
    nick: str | None = None,
    bot: bool = False,
) -> dict:
    payload: dict = {
        "id": message_id,
        "content": content,
        "timestamp": "2026-12-19T04:00:00.000000+00:00",
        "author": {
            "id": f"user-{message_id}",
            "bot": bot,
            "username": username,
            "global_name": username,
        },
    }
    if nick is not None:
        payload["member"] = {"nick": nick}
    return payload


def test_licensed_buy_posts_settlement_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-buy", "!buy 7203 1500", username="alice")]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    def fake_obs(api_url: str, payload: dict) -> None:
        raise AssertionError("settlement must not enqueue obs.command")

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    monkeypatch.setattr(cmd_mod, "_post_obs_command", fake_obs)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=LICENSED,
        seen_ids=set(),
    )
    assert handled == 1
    assert posted[0]["type"] == "settlement.command"
    assert posted[0]["id"] == "discord-m-buy"
    assert posted[0]["author"] == "alice"
    assert posted[0]["action"] == "buy"
    assert posted[0]["symbol"] == "7203"
    assert posted[0]["pnl"] == 1500


def test_licensed_sell_and_undo(monkeypatch: pytest.MonkeyPatch) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [
            _message("m-undo", "!undo", username="bob"),
            _message("m-sell", "!sell 9984 -200", username="bob"),
        ]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=LICENSED,
        seen_ids=set(),
    )
    assert handled == 2
    assert posted[0]["action"] == "sell"
    assert posted[0]["symbol"] == "9984"
    assert posted[0]["pnl"] == -200
    assert posted[1]["action"] == "undo"
    assert "symbol" not in posted[1]
    assert "pnl" not in posted[1]


def test_nick_is_preferred_author(monkeypatch: pytest.MonkeyPatch) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-nick", "!buy 6758 10", username="login", nick="表示名")]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=LICENSED,
        seen_ids=set(),
    )
    assert posted[0]["author"] == "表示名"


def test_restricted_drops_shared_settlement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-shared", "!buy 7203 500", username="member-2")]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=RESTRICTED,
        seen_ids=set(),
        operator_display_name=OPERATOR,
    )
    assert handled == 0
    assert posted == []


def test_restricted_allows_operator_own_pnl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-own", "!sell 7203 -80", username=OPERATOR)]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=RESTRICTED,
        seen_ids=set(),
        operator_display_name=OPERATOR,
    )
    assert handled == 1
    assert posted[0]["author"] == OPERATOR
    assert posted[0]["action"] == "sell"


def test_restricted_empty_operator_drops_all_settlement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-any", "!buy 7203 1", username="anyone")]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=RESTRICTED,
        seen_ids=set(),
        operator_display_name="",
    )
    assert handled == 0
    assert posted == []


def test_bot_messages_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [_message("m-bot", "!buy 7203 1", username="bot", bot=True)]

    def fake_settlement(api_url: str, payload: dict) -> int:
        posted.append(payload)
        return 201

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_settlement_command", fake_settlement)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=LICENSED,
        seen_ids=set(),
    )
    assert handled == 0
    assert posted == []


def test_settlement_post_targets_settlement_route(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_paths: list[str] = []

    def fake_post_json(api_url: str, path: str, payload: dict) -> int:
        seen_paths.append(path)
        return 201

    monkeypatch.setattr(cmd_mod, "_post_json", fake_post_json)
    status = cmd_mod._post_settlement_command(
        "http://127.0.0.1:8080",
        {"type": "settlement.command"},
    )
    assert status == 201
    assert seen_paths == ["/v1/settlement/commands"]
    assert "/v1/chat/events" not in seen_paths


def _make_settings(db_path: Path, operator: str) -> Settings:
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
        operator_display_name=operator,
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


def _start_api(db_path: Path, *, licensed: bool, operator: str) -> tuple[str, object]:
    set_license_status(LICENSED if licensed else RESTRICTED)
    settings = _make_settings(db_path, operator)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return f"http://{host}:{port}", server


def test_adapter_updates_snapshot_when_licensed(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, licensed=True, operator=OPERATOR)
    try:

        def fake_fetch(*args, **kwargs):
            return [_message("live-1", "!buy 7203 1500", username="alice")]

        monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
        handled = cmd_mod.process_command_messages(
            bot_token="token",
            command_channel_id="1",
            command_role_id="",
            guild_id="",
            api_url=base,
            license_status=LICENSED,
            seen_ids=set(),
        )
        assert handled == 1
        status, snap = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert snap["snapshot"]["grand_total_pnl"] == 1500
        status, events = _request(f"{base}/v1/chat/events")
        assert status == 200
        assert events["events"] == []
    finally:
        server.shutdown()
        server.server_close()


def test_adapter_restricted_shared_does_not_change_snapshot(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", OPERATOR)
    reset_settings_cache()
    base, server = _start_api(db_path, licensed=False, operator=OPERATOR)
    try:

        def fake_fetch(*args, **kwargs):
            return [
                _message("live-shared", "!buy 7203 500", username="member-2"),
                _message("live-own", "!buy 9984 1200", username=OPERATOR),
            ]

        monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
        handled = cmd_mod.process_command_messages(
            bot_token="token",
            command_channel_id="1",
            command_role_id="",
            guild_id="",
            api_url=base,
            license_status=RESTRICTED,
            seen_ids=set(),
            operator_display_name=OPERATOR,
        )
        assert handled == 1
        status, snap = _request(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert snap["snapshot"]["grand_total_pnl"] == 1200
        status, events = _request(f"{base}/v1/chat/events")
        assert status == 200
        assert events["events"] == []
    finally:
        server.shutdown()
        server.server_close()
