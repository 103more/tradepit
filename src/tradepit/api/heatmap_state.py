"""In-process heatmap aggregation wired to the settlement log store (H5/H12)."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any

from tradepit.api.settlement_limits import (
    enforce_settlement_cooldown,
    record_settlement_trade,
    reset_settlement_limits_for_tests,
)
from tradepit.api.settlement_store import SettlementLogStore, SettlementStoreError
from tradepit.core.heatmap_aggregation import (
    HeatmapAggregationError,
    HeatmapAggregator,
    HeatmapSnapshot,
)
from tradepit.core.own_pnl import commands_for_own_pnl
from tradepit.core.settlement_command import SettlementCommand, SettlementCommandError
from tradepit.core.settlement_session import SettlementSessionError
from tradepit.core.stock_master import StockMaster, load_stock_master

logger = logging.getLogger("tradepit.api")

_aggregator: HeatmapAggregator | None = None
_aggregator_lock = threading.Lock()

SESSION_SYNC_ERRORS = (
    json.JSONDecodeError,
    SettlementCommandError,
    HeatmapAggregationError,
    SettlementSessionError,
    SettlementStoreError,
    RuntimeError,
)


class SettlementSessionSyncError(RuntimeError):
    """Raised when the active session log cannot be replayed."""


def _replay_aggregator(
    store: SettlementLogStore,
    session_date: str,
    *,
    stock_master: StockMaster | None = None,
) -> HeatmapAggregator:
    """Replay ``session_date`` into a fresh aggregator without publishing it."""
    master = stock_master or load_stock_master()
    aggregator = HeatmapAggregator(master)
    for command in store.iter_commands_for(session_date):
        aggregator.apply(command)
    return aggregator


def _publish_aggregator(
    store: SettlementLogStore,
    aggregator: HeatmapAggregator,
) -> HeatmapAggregator:
    global _aggregator
    _aggregator = aggregator
    logger.info(
        "heatmap aggregator replay session_date=%s trades=%s",
        store.session_date,
        aggregator.snapshot().grand_trade_count,
    )
    return aggregator


def _rebuild_aggregator_unlocked(
    store: SettlementLogStore,
    *,
    stock_master: StockMaster | None = None,
) -> HeatmapAggregator:
    """Replay the active session log into a fresh aggregator. Caller holds the lock."""
    aggregator = _replay_aggregator(
        store,
        store.session_date,
        stock_master=stock_master,
    )
    return _publish_aggregator(store, aggregator)


def _sync_session_unlocked(store: SettlementLogStore) -> None:
    """Replay the clock session and commit the new date only after success."""
    try:
        target = store.clock_session_date()
        needs_replay = target != store.session_date or _aggregator is None
        if not needs_replay:
            return
        aggregator = _replay_aggregator(store, target)
        if target != store.session_date:
            store.commit_session_date(target)
        _publish_aggregator(store, aggregator)
    except SESSION_SYNC_ERRORS as exc:
        logger.warning(
            "settlement session sync failed session_date=%s error=%s",
            store.session_date,
            type(exc).__name__,
        )
        raise SettlementSessionSyncError("settlement session replay failed") from exc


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
    reset_settlement_limits_for_tests()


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


def visible_session_snapshot(
    store: SettlementLogStore,
    *,
    trade_share_allowed: bool,
    operator_display_name: str,
) -> tuple[str, dict[str, Any]]:
    """Return the snapshot the overlay and GET clients should see (H15).

    Licensed mode returns the shared session aggregation. Restricted mode
    replays only the operator's commands. An empty operator name yields an
    empty snapshot.
    """
    with _aggregator_lock:
        _sync_session_unlocked(store)
        if trade_share_allowed:
            snapshot = get_heatmap_aggregator().snapshot().to_dict()
            return store.session_date, snapshot
        master = load_stock_master()
        aggregator = HeatmapAggregator(master)
        own_commands = commands_for_own_pnl(
            store.iter_commands_for(store.session_date),
            operator_display_name,
        )
        for command in own_commands:
            aggregator.apply(command)
        return store.session_date, aggregator.snapshot().to_dict()


def replace_csv_import_commands(
    items: list[tuple[str, SettlementCommand]],
    store: SettlementLogStore,
) -> None:
    """Replace CSV-import rows and rebuild the active-session aggregator."""
    with _aggregator_lock:
        _sync_session_unlocked(store)
        previous = store.list_csv_import_commands()
        store.replace_csv_import_commands(items)
        try:
            _rebuild_aggregator_unlocked(store)
        except SESSION_SYNC_ERRORS as exc:
            logger.warning(
                "heatmap rebuild after CSV import failed session_date=%s error=%s",
                store.session_date,
                type(exc).__name__,
            )
            try:
                store.replace_csv_import_commands(previous)
                _rebuild_aggregator_unlocked(store)
            except SESSION_SYNC_ERRORS:
                logger.warning(
                    "heatmap rollback after CSV import failed session_date=%s",
                    store.session_date,
                )
            raise SettlementSessionSyncError(
                "settlement session replay failed"
            ) from exc


def apply_settlement_command(
    command: SettlementCommand,
    store: SettlementLogStore,
    *,
    cooldown_sec: float = 0.0,
) -> tuple[bool, HeatmapSnapshot]:
    """Apply one command to the aggregator and persist when new.

    Returns ``(stored, snapshot)`` where ``stored`` is False when ``command.id``
    was already in the log for this session.
    """
    with _aggregator_lock:
        _sync_session_unlocked(store)
        aggregator = get_heatmap_aggregator()
        already_applied = aggregator.has_applied(command.id)
        enforce_settlement_cooldown(
            command,
            cooldown_sec=cooldown_sec,
            already_applied=already_applied,
        )
        aggregator.apply(command)
        stored = store.append(command)
        if stored:
            record_settlement_trade(command)
        snapshot = aggregator.snapshot()
    return stored, snapshot
