import pytest

from tradepit.core.license import LicenseStatus
from tradepit.integrations.discord import commands as cmd_mod

LICENSED = LicenseStatus(
    ok=True,
    trade_share_allowed=True,
    reason="ok",
    period="2026-04",
    tier="streamer",
)
RESTRICTED = LicenseStatus(ok=False, trade_share_allowed=False, reason="missing")


def test_restricted_still_fetches_for_own_pnl(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    called = {"fetch": 0}

    def fake_fetch(*args, **kwargs):
        called["fetch"] += 1
        return []

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=RESTRICTED,
        seen_ids=set(),
        operator_display_name="streamer-op",
    )
    assert handled == 0
    assert called["fetch"] == 1


def test_process_commands_enqueues_when_licensed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [
            {
                "id": "m1",
                "content": "!trade show Disclaimer",
                "author": {"id": "u1", "bot": False, "username": "member"},
            }
        ]

    def fake_post(api_url: str, payload: dict) -> None:
        posted.append(payload)

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_obs_command", fake_post)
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
    assert posted[0]["action"] == "source.show"
    assert posted[0]["target"] == "Disclaimer"


def test_restricted_skips_trade_obs_commands(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    posted: list[dict] = []

    def fake_fetch(*args, **kwargs):
        return [
            {
                "id": "m-trade",
                "content": "!trade show Disclaimer",
                "author": {"id": "u1", "bot": False, "username": "member"},
            }
        ]

    def fake_post(api_url: str, payload: dict) -> None:
        posted.append(payload)

    monkeypatch.setattr(cmd_mod, "fetch_channel_messages", fake_fetch)
    monkeypatch.setattr(cmd_mod, "_post_obs_command", fake_post)
    handled = cmd_mod.process_command_messages(
        bot_token="token",
        command_channel_id="1",
        command_role_id="",
        guild_id="",
        api_url="http://127.0.0.1:8080",
        license_status=RESTRICTED,
        seen_ids=set(),
    )
    assert handled == 0
    assert posted == []
