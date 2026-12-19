"""In-process heatmap aggregation wired to the settlement log store (H5)."""

from __future__ import annotations

import logging
import threading
from typing import Any

from tradepit.api.settlement_store import SettlementLogStore
from tradepit.core.heatmap_aggregation import HeatmapAggregator, HeatmapSnapshot
from tradepit.core.settlement_command import SettlementCommand
from tradepit.core.stock_master import StockMaster, load_stock_master

logger = logging.getLogger("tradepit.api")

_aggregator: HeatmapAggregator | None = None
_aggregator_lock = threading.Lock()


def init_heatmap_aggregator(
    store: SettlementLogStore,
    *,
    stock_master: StockMaster | None = None,
) -> HeatmapAggregator:
    """Build (or rebuild) the process-wide aggregator from store replay."""
    global _aggregator
    master = stock_master or load_stock_master()
    aggregator = HeatmapAggregator(master)
    for command in store.iter_commands():
        aggregator.apply(command)
    with _aggregator_lock:
        _aggregator = aggregator
    logger.info(
        "heatmap aggregator replay session_date=%s trades=%s",
        store.session_date,
        aggregator.snapshot().grand_trade_count,
    )
    return aggregator


def get_heatmap_aggregator() -> HeatmapAggregator:
    """Return the active heatmap aggregator."""
    if _aggregator is None:
        raise RuntimeError(
            "heatmap aggregator not initialized; call init_heatmap_aggregator"
        )
    return _aggregator


def reset_heatmap_aggregator_for_tests() -> None:
    """Clear the in-memory aggregator (tests only)."""
    global _aggregator
    with _aggregator_lock:
        _aggregator = None


def heatmap_snapshot_dict() -> dict[str, Any]:
    """Return the current aggregation snapshot as a JSON-ready dict."""
    return get_heatmap_aggregator().snapshot().to_dict()


def apply_settlement_command(
    command: SettlementCommand,
    store: SettlementLogStore,
) -> tuple[bool, HeatmapSnapshot]:
    """Apply one command to the aggregator and persist when new.

    Returns ``(stored, snapshot)`` where ``stored`` is False when ``command.id``
    was already in the log for this session.
    """
    with _aggregator_lock:
        aggregator = get_heatmap_aggregator()
        aggregator.apply(command)
        stored = store.append(command)
        snapshot = aggregator.snapshot()
    return stored, snapshot
