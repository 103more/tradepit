"""Core tests for Rakuten MarketSpeed realized P&L CSV parsing."""

from __future__ import annotations

from pathlib import Path

import pytest

from tradepit.core.rakuten_realized_pnl_csv import (
    RakutenCsvError,
    decode_rakuten_csv_bytes,
    parse_rakuten_realized_pnl_csv,
    parse_rakuten_realized_pnl_csv_bytes,
)

FIXTURE = Path(__file__).parent / "fixtures" / "rakuten_realized_pnl_sample.csv"
AUTHOR = "streamer-op"

_HEADER = "約定日,コード/ティッカー,取引,実現損益(円),実現損益(ドル/その他外貨),CFD口座"


def test_sample_fixture_maps_37_rows_and_total() -> None:
    result = parse_rakuten_realized_pnl_csv_bytes(
        FIXTURE.read_bytes(),
        author=AUTHOR,
    )
    assert result.skipped_count == 0
    assert len(result.trades) == 37
    assert sum(trade.command.pnl or 0 for trade in result.trades) == -5740
    assert {trade.session_date for trade in result.trades} == {"2026-12-18"}
    assert all(trade.command.author == AUTHOR for trade in result.trades)
    actions = [trade.command.action for trade in result.trades]
    assert actions.count("buy") == 32
    assert actions.count("sell") == 5
    first = result.trades[0]
    assert first.command.action == "buy"
    assert first.command.symbol == "1570"
    assert first.command.pnl == 10
    cover = next(trade for trade in result.trades if trade.command.symbol == "8306")
    sells = [
        trade
        for trade in result.trades
        if trade.command.action == "sell" and trade.command.symbol == "8306"
    ]
    assert cover.command.symbol == "8306"
    assert len(sells) == 3
    assert all(trade.command.id.startswith("csv-rakuten:") for trade in result.trades)


def test_cp932_bytes_are_accepted() -> None:
    text = FIXTURE.read_text(encoding="utf-8-sig")
    decoded = decode_rakuten_csv_bytes(text.encode("cp932"))
    result = parse_rakuten_realized_pnl_csv(decoded, author=AUTHOR)
    assert len(result.trades) == 37
    assert sum(trade.command.pnl or 0 for trade in result.trades) == -5740


def test_skips_non_four_digit_fx_and_cfd_rows() -> None:
    text = "\n".join(
        [
            _HEADER,
            "2026/12/18,1570,売埋,+10,-,-",
            "2026/12/18,AAPL,売埋,+10,-,-",
            "2026/12/18,7203,売埋,-,12.5,-",
            "2026/12/18,9984,買埋,+100,-,CFD1",
        ]
    )
    result = parse_rakuten_realized_pnl_csv(text, author=AUTHOR)
    assert result.skipped_count == 3
    assert len(result.trades) == 1
    assert result.trades[0].command.symbol == "1570"


def test_rejects_unknown_trade_type() -> None:
    text = "\n".join([_HEADER, "2026/12/18,1570,売,+10,-,-"])
    with pytest.raises(RakutenCsvError, match="売埋 or 買埋"):
        parse_rakuten_realized_pnl_csv(text, author=AUTHOR)


def test_rejects_missing_header() -> None:
    with pytest.raises(RakutenCsvError, match="missing required column"):
        parse_rakuten_realized_pnl_csv("約定日,銘柄名\n2026/12/18,foo\n", author=AUTHOR)


def test_empty_author_is_rejected() -> None:
    with pytest.raises(RakutenCsvError, match="author"):
        parse_rakuten_realized_pnl_csv_bytes(FIXTURE.read_bytes(), author="  ")
