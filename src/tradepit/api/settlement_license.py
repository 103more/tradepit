"""License gate for shared settlement posts (H6)."""

from __future__ import annotations

from tradepit.config import Settings
from tradepit.core.http_error import http_error
from tradepit.core.license import LicenseStatus


def settlement_share_error(status: LicenseStatus) -> dict[str, str]:
    """403 payload when a shared settlement write is blocked."""
    return http_error(
        "trade_share_restricted",
        f"license reason={status.reason}",
    )


def is_operator_settlement_author(author: str, settings: Settings) -> bool:
    """True when author matches the configured streamer display name."""
    operator = settings.operator_display_name.strip()
    if not operator:
        return False
    return author.strip() == operator


def settlement_write_blocked(
    author: str,
    *,
    status: LicenseStatus,
    settings: Settings,
) -> dict[str, str] | None:
    """Return a 403 error body when this author may not persist, else None."""
    if status.trade_share_allowed:
        return None
    if is_operator_settlement_author(author, settings):
        return None
    return settlement_share_error(status)
