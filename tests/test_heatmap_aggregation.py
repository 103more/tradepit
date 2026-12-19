import pytest

from tradepit.core.heatmap_aggregation import (
    DEFAULT_UNKNOWN_GROUP,
    HeatmapAggregationError,
    HeatmapAggregator,
    resolve_symbol_metadata,
)
from tradepit.core.settlement_command import make_settlement_command
from tradepit.core.stock_master import load_stock_master, parse_stock_master


def _minimal_master():
    return parse_stock_master(
        {
            "version": 1,
            "stocks": {
                "7203": {
                    "name": "トヨタ自動車",
                    "sector": "輸送用機器",
                    "group": "景気敏感・外需",
                },
                "8306": {
                    "name": "三菱UFJ",
                    "sector": "銀行業",
                    "group": "金融・金利敏感",
                },
            },
        }
    )


def test_three_level_rollups_and_grand_total() -> None:
    master = _minimal_master()
    agg = HeatmapAggregator(master)

    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="7203", pnl=1000, command_id="t1"
        )
    )
    agg.apply(
        make_settlement_command(
            "sell", author="bob", symbol="8306", pnl=-200, command_id="t2"
        )
    )
    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="7203", pnl=500, command_id="t3"
        )
    )

    snap = agg.snapshot()
    assert snap.grand_total_pnl == 1300
    assert snap.grand_trade_count == 3

    groups = {row.group: row for row in snap.groups}
    assert groups["景気敏感・外需"].total_pnl == 1500
    assert groups["景気敏感・外需"].trade_count == 2
    assert groups["金融・金利敏感"].total_pnl == -200
    assert groups["金融・金利敏感"].trade_count == 1

    sectors = {(row.group, row.sector): row for row in snap.sectors}
    assert sectors[("景気敏感・外需", "輸送用機器")].total_pnl == 1500
    assert sectors[("景気敏感・外需", "輸送用機器")].trade_count == 2
    assert sectors[("金融・金利敏感", "銀行業")].total_pnl == -200

    symbols = {row.code: row for row in snap.symbols}
    assert symbols["7203"].total_pnl == 1500
    assert symbols["7203"].trade_count == 2
    assert symbols["8306"].total_pnl == -200


def test_recent_ticker_newest_first() -> None:
    agg = HeatmapAggregator(_minimal_master())
    agg.apply(
        make_settlement_command(
            "buy", author="a", symbol="7203", pnl=1, command_id="first"
        )
    )
    agg.apply(
        make_settlement_command(
            "sell", author="b", symbol="8306", pnl=2, command_id="second"
        )
    )

    ticker = agg.snapshot().recent_ticker
    assert [row.command_id for row in ticker] == ["second", "first"]
    assert ticker[0].action == "sell"
    assert ticker[0].pnl == 2


def test_unknown_symbol_uses_fallback_metadata() -> None:
    master = _minimal_master()
    code, name, sector, group = resolve_symbol_metadata(master, "9999")
    assert code == "9999"
    assert name == "銘柄(9999)"
    assert sector == "不明"
    assert group == DEFAULT_UNKNOWN_GROUP

    agg = HeatmapAggregator(master)
    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="9999", pnl=42, command_id="u1"
        )
    )
    snap = agg.snapshot()
    assert snap.symbols[0].name == "銘柄(9999)"
    assert snap.symbols[0].group == DEFAULT_UNKNOWN_GROUP
    assert snap.groups[0].group == DEFAULT_UNKNOWN_GROUP


def test_undo_only_same_author_latest() -> None:
    agg = HeatmapAggregator(_minimal_master())
    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="7203", pnl=100, command_id="a1"
        )
    )
    agg.apply(
        make_settlement_command(
            "buy", author="bob", symbol="8306", pnl=50, command_id="b1"
        )
    )
    agg.apply(
        make_settlement_command(
            "sell", author="alice", symbol="7203", pnl=25, command_id="a2"
        )
    )

    agg.apply(make_settlement_command("undo", author="alice", command_id="u1"))

    snap = agg.snapshot()
    # Undoes alice's latest post (a2), not her earlier buy (a1).
    assert snap.grand_total_pnl == 150
    assert snap.grand_trade_count == 2
    symbols = {row.code: row for row in snap.symbols}
    assert symbols["7203"].total_pnl == 100
    assert symbols["7203"].trade_count == 1
    assert [row.command_id for row in snap.recent_ticker] == ["b1", "a1"]

    agg.apply(make_settlement_command("undo", author="alice", command_id="u2"))
    assert agg.snapshot().grand_total_pnl == 50

    with pytest.raises(HeatmapAggregationError, match="no settlement"):
        agg.apply(make_settlement_command("undo", author="alice", command_id="u3"))

    agg.apply(make_settlement_command("undo", author="bob", command_id="u4"))
    assert agg.snapshot().grand_trade_count == 0


def test_undo_does_not_remove_other_users_post() -> None:
    agg = HeatmapAggregator(_minimal_master())
    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="7203", pnl=10, command_id="a1"
        )
    )
    agg.apply(
        make_settlement_command(
            "buy", author="bob", symbol="8306", pnl=20, command_id="b1"
        )
    )

    agg.apply(make_settlement_command("undo", author="bob", command_id="u1"))

    snap = agg.snapshot()
    assert snap.grand_total_pnl == 10
    assert len(snap.symbols) == 1
    assert snap.symbols[0].code == "7203"


def test_idempotent_command_ids() -> None:
    agg = HeatmapAggregator(_minimal_master())
    command = make_settlement_command(
        "buy", author="alice", symbol="7203", pnl=100, command_id="dup"
    )
    agg.apply(command)
    agg.apply(command)
    snap = agg.snapshot()
    assert snap.grand_trade_count == 1
    assert snap.grand_total_pnl == 100


def test_snapshot_to_dict_shape() -> None:
    agg = HeatmapAggregator(_minimal_master())
    agg.apply(
        make_settlement_command(
            "buy", author="alice", symbol="7203", pnl=1, command_id="t1"
        )
    )
    data = agg.snapshot().to_dict()
    assert data["grand_total_pnl"] == 1
    assert data["groups"][0]["group"] == "景気敏感・外需"
    assert data["recent_ticker"][0]["symbol"] == "7203"


def test_bundled_stock_master_integration() -> None:
    master = load_stock_master()
    agg = HeatmapAggregator(master)
    agg.apply(
        make_settlement_command(
            "buy", author="viewer", symbol="7203", pnl=100, command_id="live-1"
        )
    )
    entry = agg.snapshot().symbols[0]
    assert entry.name == "トヨタ自動車"
