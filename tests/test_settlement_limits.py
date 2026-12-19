"""Core tests for settlement P&L bounds and cooldown remaining time (H13)."""

import pytest

from tradepit.core.settlement_limits import (
    DEFAULT_COOLDOWN_SEC,
    DEFAULT_PNL_MAX,
    DEFAULT_PNL_MIN,
    SettlementLimitError,
    cooldown_remaining_sec,
    validate_cooldown_config,
    validate_pnl_bound_config,
    validate_pnl_limits,
)


def test_default_bounds_match_spec_example() -> None:
    assert DEFAULT_PNL_MIN == -500_000
    assert DEFAULT_PNL_MAX == 500_000
    assert DEFAULT_COOLDOWN_SEC == 5.0


@pytest.mark.parametrize("pnl", [-500_000, 0, 500_000, 1, -1])
def test_validate_pnl_limits_accepts_inclusive_bounds(pnl: int) -> None:
    validate_pnl_limits(pnl, pnl_min=DEFAULT_PNL_MIN, pnl_max=DEFAULT_PNL_MAX)


@pytest.mark.parametrize("pnl", [-500_001, 500_001])
def test_validate_pnl_limits_rejects_outside_bounds(pnl: int) -> None:
    with pytest.raises(SettlementLimitError, match="pnl must be between"):
        validate_pnl_limits(pnl, pnl_min=DEFAULT_PNL_MIN, pnl_max=DEFAULT_PNL_MAX)


def test_validate_pnl_bound_config_rejects_inverted_range() -> None:
    with pytest.raises(SettlementLimitError, match="pnl_min"):
        validate_pnl_bound_config(10, -10)


def test_validate_cooldown_config_rejects_negative() -> None:
    with pytest.raises(SettlementLimitError, match="cooldown"):
        validate_cooldown_config(-0.1)


@pytest.mark.parametrize(
    "cooldown_sec",
    [float("nan"), float("inf"), float("-inf")],
)
def test_validate_cooldown_config_rejects_non_finite(cooldown_sec: float) -> None:
    with pytest.raises(SettlementLimitError, match="finite"):
        validate_cooldown_config(cooldown_sec)


def test_cooldown_remaining_counts_down() -> None:
    assert cooldown_remaining_sec(0.0, 5.0) == 5.0
    assert cooldown_remaining_sec(2.0, 5.0) == 3.0
    assert cooldown_remaining_sec(5.0, 5.0) == 0.0
    assert cooldown_remaining_sec(9.0, 5.0) == 0.0


def test_cooldown_zero_disables_wait() -> None:
    assert cooldown_remaining_sec(0.0, 0.0) == 0.0
