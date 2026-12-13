from tradepit.core.trade_command import (
    TradeCommandError,
    parse_trade_command,
    trade_command_to_obs,
)


def test_parse_show_hide_text() -> None:
    show = parse_trade_command("!trade show Disclaimer")
    assert show.action == "source.show"
    assert show.target == "Disclaimer"
    hide = parse_trade_command("!trade hide Disclaimer")
    assert hide.action == "source.hide"
    text = parse_trade_command("!trade text PnL own +12")
    assert text.action == "text.set"
    assert text.target == "PnL"
    assert text.text == "own +12"


def test_trade_command_to_obs() -> None:
    command = parse_trade_command("!trade text Board hello")
    obs = trade_command_to_obs(command)
    assert obs.action == "text.set"
    assert obs.target == "Board"
    assert obs.payload["text"] == "hello"


def test_rejects_non_trade() -> None:
    try:
        parse_trade_command("hello")
    except TradeCommandError:
        return
    raise AssertionError("expected TradeCommandError")
