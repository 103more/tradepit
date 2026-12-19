import pytest

from tradepit.core.settlement_command import (
    ParsedSettlementCommand,
    SettlementCommandError,
    make_settlement_command,
    parse_settlement_command,
    settlement_command_from_dict,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("!buy 7203 1500", ParsedSettlementCommand("buy", "7203", 1500)),
        ("!sell 9984 -200", ParsedSettlementCommand("sell", "9984", -200)),
        ("!buy 7203 +1,500", ParsedSettlementCommand("buy", "7203", 1500)),
        ("!buy 7203 ＋1,500", ParsedSettlementCommand("buy", "7203", 1500)),
        ("!buy　7203　1500", ParsedSettlementCommand("buy", "7203", 1500)),
        ("  !BUY   7203   +2,000  ", ParsedSettlementCommand("buy", "7203", 2000)),
        ("!undo", ParsedSettlementCommand("undo")),
        ("!undo ", ParsedSettlementCommand("undo")),
        ("!UNDO", ParsedSettlementCommand("undo")),
    ],
)
def test_parse_settlement_command(text: str, expected: ParsedSettlementCommand) -> None:
    assert parse_settlement_command(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "hello",
        "!buy 7203",
        "!buy 7203 x",
        "!buy 123 100",
        "!buy abcd 100",
        "!undo 7203",
        "!buy 7203 1.5",
    ],
)
def test_parse_rejects_invalid(text: str) -> None:
    with pytest.raises(SettlementCommandError):
        parse_settlement_command(text)


def test_make_settlement_command_buy_shape() -> None:
    command = make_settlement_command(
        "buy", author="alice", symbol="7203", pnl=1500, command_id="sc-1"
    )
    payload = command.to_dict()
    assert payload == {
        "type": "settlement.command",
        "id": "sc-1",
        "timestamp": command.timestamp,
        "author": "alice",
        "action": "buy",
        "symbol": "7203",
        "pnl": 1500,
    }


def test_make_settlement_command_undo_omits_symbol_and_pnl() -> None:
    command = make_settlement_command("undo", author="alice", command_id="sc-2")
    assert command.to_dict() == {
        "type": "settlement.command",
        "id": "sc-2",
        "timestamp": command.timestamp,
        "author": "alice",
        "action": "undo",
    }


def test_settlement_command_from_dict_roundtrip() -> None:
    original = make_settlement_command(
        "sell", author="bob", symbol="9984", pnl=-300, command_id="sc-3"
    )
    parsed = settlement_command_from_dict(original.to_dict())
    assert parsed == original


def test_settlement_command_from_dict_rejects_buy_without_pnl() -> None:
    payload = make_settlement_command(
        "buy", author="alice", symbol="7203", pnl=1
    ).to_dict()
    del payload["pnl"]
    with pytest.raises(SettlementCommandError, match="pnl"):
        settlement_command_from_dict(payload)


def test_settlement_command_from_dict_rejects_undo_with_symbol() -> None:
    payload = {
        "type": "settlement.command",
        "id": "sc-4",
        "timestamp": "2026-01-01T00:00:00Z",
        "author": "alice",
        "action": "undo",
        "symbol": "7203",
    }
    with pytest.raises(SettlementCommandError, match="symbol"):
        settlement_command_from_dict(payload)


def test_settlement_command_from_dict_rejects_non_integer_pnl() -> None:
    payload = make_settlement_command(
        "buy", author="alice", symbol="7203", pnl=1
    ).to_dict()
    payload["pnl"] = "100"
    with pytest.raises(SettlementCommandError, match="integer"):
        settlement_command_from_dict(payload)
