"""Tests for the settlement command persistence port (H4)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tradepit.api import init_settlement_store, reset_settlement_store_for_tests
from tradepit.api.settlement_store import (
    SqliteSettlementLogStore,
    open_sqlite_settlement_store,
)
from tradepit.config import Settings
from tradepit.core.heatmap_aggregation import HeatmapAggregator
from tradepit.core.settlement_command import make_settlement_command
from tradepit.core.stock_master import load_stock_master


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "session.sqlite"


@pytest.fixture(autouse=True)
def _clear_api_store() -> None:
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


def test_append_list_and_idempotency(db_path: Path) -> None:
    store = open_sqlite_settlement_store(db_path, session_date="2099-01-02")
    buy = make_settlement_command(
        "buy", author="alice", symbol="7203", pnl=1000, command_id="cmd-1"
    )
    undo = make_settlement_command("undo", author="alice", command_id="cmd-2")

    assert store.append(buy) is True
    assert store.append(undo) is True
    assert store.append(buy) is False

    records = store.list_records()
    assert [item["id"] for item in records] == ["cmd-1", "cmd-2"]
    assert records[0]["action"] == "buy"
    assert records[0]["symbol"] == "7203"
    store.close()


def test_survives_process_restart(db_path: Path) -> None:
    session_date = "2099-06-15"
    commands = [
        make_settlement_command(
            "buy", author="bob", symbol="9984", pnl=-500, command_id="r1"
        ),
        make_settlement_command(
            "sell", author="carol", symbol="6758", pnl=2500, command_id="r2"
        ),
    ]

    writer = open_sqlite_settlement_store(db_path, session_date=session_date)
    for command in commands:
        writer.append(command)
    writer.close()

    reader = open_sqlite_settlement_store(db_path, session_date=session_date)
    replayed = list(reader.iter_commands())
    reader.close()

    assert [cmd.id for cmd in replayed] == ["r1", "r2"]
    assert replayed[1].action == "sell"
    assert replayed[1].pnl == 2500


def test_replay_rebuilds_heatmap(db_path: Path) -> None:
    session_date = "2099-07-01"
    master = load_stock_master()
    store = open_sqlite_settlement_store(db_path, session_date=session_date)

    store.append(
        make_settlement_command(
            "buy", author="dave", symbol="7203", pnl=100, command_id="h1"
        )
    )
    store.append(make_settlement_command("undo", author="dave", command_id="h2"))
    store.close()

    reopened = open_sqlite_settlement_store(db_path, session_date=session_date)
    aggregator = HeatmapAggregator(master)
    for command in reopened.iter_commands():
        aggregator.apply(command)
    snapshot = aggregator.snapshot()
    reopened.close()

    assert snapshot.grand_trade_count == 0
    assert snapshot.grand_total_pnl == 0


def test_clock_rollover_switches_active_session(db_path: Path) -> None:
    current = {"date": "2099-08-01"}
    store = open_sqlite_settlement_store(db_path, clock=lambda: current["date"])
    store.append(
        make_settlement_command(
            "buy", author="roll", symbol="7203", pnl=10, command_id="roll-1"
        )
    )
    assert store.session_date == "2099-08-01"
    assert store.ensure_current_session() is False

    current["date"] = "2099-08-02"
    assert store.ensure_current_session() is True
    assert store.session_date == "2099-08-02"
    assert store.list_records() == []
    store.append(
        make_settlement_command(
            "buy", author="roll", symbol="9984", pnl=20, command_id="roll-2"
        )
    )
    store.close()

    previous = open_sqlite_settlement_store(db_path, session_date="2099-08-01")
    assert [row["id"] for row in previous.list_records()] == ["roll-1"]
    previous.close()


def test_pinned_session_date_does_not_follow_clock(db_path: Path) -> None:
    store = open_sqlite_settlement_store(db_path, session_date="2099-01-02")
    assert store.ensure_current_session() is False
    assert store.session_date == "2099-01-02"
    store.close()


def test_session_date_isolation(db_path: Path) -> None:
    first = open_sqlite_settlement_store(db_path, session_date="2099-03-01")
    first.append(
        make_settlement_command(
            "buy", author="x", symbol="1234", pnl=1, command_id="day-a"
        )
    )
    first.close()

    second = open_sqlite_settlement_store(db_path, session_date="2099-03-02")
    assert second.list_records() == []
    second.append(
        make_settlement_command(
            "buy", author="y", symbol="5678", pnl=2, command_id="day-b"
        )
    )
    assert [row["id"] for row in second.list_records()] == ["day-b"]
    second.close()

    reopen_first = open_sqlite_settlement_store(db_path, session_date="2099-03-01")
    assert [row["id"] for row in reopen_first.list_records()] == ["day-a"]
    reopen_first.close()


def test_api_init_wires_sqlite_store(db_path: Path) -> None:
    from tradepit.api import get_settlement_store

    settings = _make_settings(db_path)
    store = init_settlement_store(settings)
    assert store is get_settlement_store()
    assert isinstance(store, SqliteSettlementLogStore)
    assert store.db_path.resolve() == db_path.resolve()


def test_core_does_not_import_sqlite() -> None:
    core_dir = Path(__file__).resolve().parents[1] / "src" / "tradepit" / "core"
    for path in core_dir.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "sqlite" not in text.lower(), path.name
