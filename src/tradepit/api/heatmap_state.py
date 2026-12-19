"""In-process heatmap aggregation wired to the settlement log store (H5/H12)."""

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


def _rebuild_aggregator_unlocked(
    store: SettlementLogStore,
    *,
    stock_master: StockMaster | None = None,
) -> HeatmapAggregator:
    """Replay the active session log into a fresh aggregator. Caller holds the lock."""
    global _aggregator
    master = stock_master or load_stock_master()
    aggregator = HeatmapAggregator(master)
    for command in store.iter_commands():
        aggregator.apply(command)
    _aggregator = aggregator
    logger.info(
        "heatmap aggregator replay session_date=%s trades=%s",
        store.session_date,
        aggregator.snapshot().grand_trade_count,
    )
    return aggregator


def _sync_session_unlocked(store: SettlementLogStore) -> None:
    """Roll the store to the clock session and rebuild aggregation when needed."""
    rolled = store.ensure_current_session()
    if rolled or _aggregator is None:
        _rebuild_aggregator_unlocked(store)


def init_heatmap_aggregator(
    store: SettlementLogStore,
    *,
    stock_master: StockMaster | None = None,
) -> HeatmapAggregator:
    """Build (or rebuild) the process-wide aggregator from store replay."""
    with _aggregator_lock:
        store.ensure_current_session()
        return _rebuild_aggregator_unlocked(store, stock_master=stock_master)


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


def sync_heatmap_session(store: SettlementLogStore) -> None:
    """Ensure aggregation matches the store's active session date."""
    with _aggregator_lock:
        _sync_session_unlocked(store)


def heatmap_snapshot_dict() -> dict[str, Any]:
    """Return the current aggregation snapshot as a JSON-ready dict."""
    with _aggregator_lock:
        return get_heatmap_aggregator().snapshot().to_dict()


def active_session_snapshot(store: SettlementLogStore) -> tuple[str, dict[str, Any]]:
    """Sync to the clock session and return ``(session_date, snapshot dict)``."""
    with _aggregator_lock:
        _sync_session_unlocked(store)
        snapshot = get_heatmap_aggregator().snapshot().to_dict()
        return store.session_date, snapshot


def apply_settlement_command(
    command: SettlementCommand,
    store: SettlementLogStore,
) -> tuple[bool, HeatmapSnapshot]:
    """Apply one command to the aggregator and persist when new.

    Returns ``(stored, snapshot)`` where ``stored`` is False when ``command.id``
    was already in the log for this session.
    """
    with _aggregator_lock:
        _sync_session_unlocked(store)
        aggregator = get_heatmap_aggregator()
        aggregator.apply(command)
        stored = store.append(command)
        snapshot = aggregator.snapshot()
    return stored, snapshot
