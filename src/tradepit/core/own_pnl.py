"""Own-P&L author matching for restricted license mode (H15)."""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from tradepit.core.settlement_command import SettlementCommand


def operator_author_matches(author: str, operator_display_name: str) -> bool:
    """True when ``author`` matches the configured streamer display name.

    Both sides are stripped. An empty operator name never matches (fail-closed).
    """
    operator = operator_display_name.strip()
    if not operator:
        return False
    return author.strip() == operator


def commands_for_own_pnl(
    commands: Iterable[SettlementCommand],
    operator_display_name: str,
) -> Iterator[SettlementCommand]:
    """Yield commands whose author is the streamer.

    Empty ``operator_display_name`` yields nothing so restricted reads stay
    fail-closed until the operator sets a display name.
    """
    for command in commands:
        if operator_author_matches(command.author, operator_display_name):
            yield command
