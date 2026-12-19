"""Core tests for own-P&L author matching (H15)."""

from __future__ import annotations

from tradepit.core.own_pnl import commands_for_own_pnl, operator_author_matches
from tradepit.core.settlement_command import make_settlement_command

OPERATOR = "streamer-op"


def test_operator_author_matches_after_strip() -> None:
    assert operator_author_matches("  streamer-op  ", "streamer-op")
    assert operator_author_matches("streamer-op", "  streamer-op  ")
    assert not operator_author_matches("member-1", OPERATOR)


def test_empty_operator_name_never_matches() -> None:
    assert not operator_author_matches(OPERATOR, "")
    assert not operator_author_matches(OPERATOR, "   ")
    assert not operator_author_matches("", "")


def test_commands_for_own_pnl_keeps_operator_only() -> None:
    commands = [
        make_settlement_command(
            "buy",
            author="member-1",
            symbol="7203",
            pnl=100,
            command_id="m1",
        ),
        make_settlement_command(
            "sell",
            author=OPERATOR,
            symbol="9984",
            pnl=200,
            command_id="o1",
        ),
        make_settlement_command("undo", author=OPERATOR, command_id="o2"),
        make_settlement_command("undo", author="member-1", command_id="m2"),
    ]
    kept = list(commands_for_own_pnl(commands, OPERATOR))
    assert [item.id for item in kept] == ["o1", "o2"]


def test_commands_for_own_pnl_empty_operator_yields_nothing() -> None:
    commands = [
        make_settlement_command(
            "buy",
            author=OPERATOR,
            symbol="7203",
            pnl=1,
            command_id="o1",
        )
    ]
    assert list(commands_for_own_pnl(commands, "")) == []
    assert list(commands_for_own_pnl(commands, "  ")) == []
