"""Per-post P&L bounds and cooldown remaining time (H13)."""

from __future__ import annotations

import math

DEFAULT_PNL_MIN = -500_000
DEFAULT_PNL_MAX = 500_000
DEFAULT_COOLDOWN_SEC = 5.0


class SettlementLimitError(ValueError):
    """Raised when configured P&L bounds or a posted P&L value is invalid."""


def validate_pnl_bound_config(pnl_min: int, pnl_max: int) -> None:
    """Reject inverted P&L bounds."""
    if pnl_min > pnl_max:
        raise SettlementLimitError("pnl_min must be less than or equal to pnl_max")


def validate_cooldown_config(cooldown_sec: float) -> None:
    """Reject a negative or non-finite cooldown."""
    if not math.isfinite(cooldown_sec):
        raise SettlementLimitError("cooldown_sec must be a finite number")
    if cooldown_sec < 0:
        raise SettlementLimitError("cooldown_sec must be greater than or equal to 0")


def validate_pnl_limits(pnl: int, *, pnl_min: int, pnl_max: int) -> None:
    """Reject P&L outside the inclusive ``[pnl_min, pnl_max]`` range."""
    validate_pnl_bound_config(pnl_min, pnl_max)
    if not isinstance(pnl, int) or isinstance(pnl, bool):
        raise SettlementLimitError("pnl must be an integer")
    if pnl < pnl_min or pnl > pnl_max:
        raise SettlementLimitError(f"pnl must be between {pnl_min} and {pnl_max}")


def cooldown_remaining_sec(elapsed_sec: float, cooldown_sec: float) -> float:
    """Return seconds still to wait. ``cooldown_sec`` of 0 disables the limit."""
    validate_cooldown_config(cooldown_sec)
    if cooldown_sec == 0:
        return 0.0
    remaining = cooldown_sec - elapsed_sec
    return remaining if remaining > 0 else 0.0
