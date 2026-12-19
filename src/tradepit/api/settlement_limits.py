"""API enforcement of settlement P&L limits and per-author cooldown (H13)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from tradepit.config import Settings
from tradepit.core.http_error import http_error
from tradepit.core.settlement_command import SettlementCommand
from tradepit.core.settlement_limits import (
    SettlementLimitError,
    cooldown_remaining_sec,
    validate_pnl_limits,
)

_clock: Callable[[], float] = time.monotonic
_last_trade_at: dict[str, float] = {}
_lock = threading.Lock()


class SettlementCooldownError(Exception):
    """Raised when the same author posts buy/sell inside the cooldown window."""


def reset_settlement_limits_for_tests() -> None:
    """Clear in-memory cooldown state and restore the monotonic clock."""
    global _clock
    with _lock:
        _last_trade_at.clear()
        _clock = time.monotonic


def set_settlement_cooldown_clock_for_tests(clock: Callable[[], float]) -> None:
    """Replace the cooldown clock (tests only)."""
    global _clock
    with _lock:
        _clock = clock


def settlement_pnl_limit_error(
    command: SettlementCommand,
    settings: Settings,
) -> dict[str, str] | None:
    """Return a 400 payload when buy/sell P&L is outside configured bounds."""
    if command.action not in {"buy", "sell"}:
        return None
    if command.pnl is None:
        return http_error(
            "invalid_settlement_command",
            "pnl is required for buy and sell",
        )
    try:
        validate_pnl_limits(
            command.pnl,
            pnl_min=settings.settlement_pnl_min,
            pnl_max=settings.settlement_pnl_max,
        )
    except SettlementLimitError as exc:
        return http_error("invalid_settlement_command", str(exc))
    return None


def enforce_settlement_cooldown(
    command: SettlementCommand,
    *,
    cooldown_sec: float,
    already_applied: bool,
) -> None:
    """Reject buy/sell when ``author`` is still inside the cooldown window."""
    if already_applied or command.action not in {"buy", "sell"}:
        return
    if cooldown_sec <= 0:
        return
    now = _clock()
    with _lock:
        last = _last_trade_at.get(command.author)
        if last is None:
            return
        remaining = cooldown_remaining_sec(now - last, cooldown_sec)
        if remaining > 0:
            raise SettlementCooldownError(
                f"author is cooling down for {remaining:.3f}s"
            )


def record_settlement_trade(command: SettlementCommand) -> None:
    """Start cooldown after a newly stored buy/sell."""
    if command.action not in {"buy", "sell"}:
        return
    now = _clock()
    with _lock:
        _last_trade_at[command.author] = now


def settlement_cooldown_http_error(exc: SettlementCooldownError) -> dict[str, str]:
    """429 payload for a cooldown rejection."""
    return http_error("settlement_cooldown", str(exc))
