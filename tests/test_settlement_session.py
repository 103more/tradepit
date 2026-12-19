"""Unit tests for the settlement session calendar boundary (H12)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone

import pytest

from tradepit.core.settlement_session import (
    SettlementSessionError,
    parse_session_date,
    resolve_session_timezone,
    session_date_for,
)


def test_tokyo_midnight_starts_new_session() -> None:
    tokyo = timezone(timedelta(hours=9))
    before = datetime(2026, 12, 19, 23, 59, 59, tzinfo=tokyo)
    start = datetime(2026, 12, 20, 0, 0, 0, tzinfo=tokyo)
    assert session_date_for(before, "Asia/Tokyo") == "2026-12-19"
    assert session_date_for(start, "Asia/Tokyo") == "2026-12-20"


def test_utc_instant_converts_into_tokyo_session() -> None:
    # 15:00 UTC is 00:00 the next calendar day in Asia/Tokyo.
    before = datetime(2026, 12, 19, 14, 59, 59, tzinfo=UTC)
    start = datetime(2026, 12, 19, 15, 0, 0, tzinfo=UTC)
    assert session_date_for(before, "Asia/Tokyo") == "2026-12-19"
    assert session_date_for(start, "Asia/Tokyo") == "2026-12-20"


def test_naive_datetime_is_interpreted_in_session_tz() -> None:
    naive = datetime(2026, 12, 19, 0, 0, 0)
    assert session_date_for(naive, "UTC") == "2026-12-19"


def test_empty_timezone_defaults_to_tokyo() -> None:
    tz = resolve_session_timezone("")
    assert str(tz) == "Asia/Tokyo"


def test_unknown_timezone_raises() -> None:
    with pytest.raises(SettlementSessionError, match="unknown session timezone"):
        resolve_session_timezone("Not/A_Zone")


def test_parse_session_date_accepts_iso_day() -> None:
    assert parse_session_date("2026-12-19") == "2026-12-19"


def test_parse_session_date_rejects_invalid() -> None:
    with pytest.raises(SettlementSessionError):
        parse_session_date("2026-13-01")
    with pytest.raises(SettlementSessionError):
        parse_session_date("19-12-2026")
