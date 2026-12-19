"""Calendar-day settlement session boundary (H12)."""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_SESSION_TZ = "Asia/Tokyo"
_SESSION_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class SettlementSessionError(ValueError):
    """Raised when a session timezone or date key is invalid."""


def resolve_session_timezone(tz_name: str) -> ZoneInfo:
    """Return a ZoneInfo for ``tz_name`` (empty uses ``Asia/Tokyo``)."""
    name = tz_name.strip() or DEFAULT_SESSION_TZ
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise SettlementSessionError(f"unknown session timezone: {name}") from exc


def session_date_for(
    instant: datetime,
    tz_name: str = DEFAULT_SESSION_TZ,
) -> str:
    """Return the session key for ``instant`` in ``tz_name``.

    Naive datetimes are interpreted as already being in ``tz_name``.
    Aware datetimes are converted into ``tz_name`` before taking the calendar date.
    The new session starts at 00:00:00 in that timezone.
    """
    tz = resolve_session_timezone(tz_name)
    if instant.tzinfo is None:
        local = instant.replace(tzinfo=tz)
    else:
        local = instant.astimezone(tz)
    return local.date().isoformat()


def parse_session_date(value: str) -> str:
    """Validate and return a ``YYYY-MM-DD`` session key."""
    if not isinstance(value, str) or not _SESSION_DATE_RE.fullmatch(value):
        raise SettlementSessionError("session_date must be YYYY-MM-DD")
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise SettlementSessionError(
            "session_date must be a real calendar date"
        ) from exc
    return value
