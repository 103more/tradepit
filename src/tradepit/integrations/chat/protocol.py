"""Chat source Protocol shared by dummy / Discord / YouTube adapters."""

from __future__ import annotations

from typing import Protocol


class ChatSource(Protocol):
    """Blocking worker that intentionally emits `chat.event`.

    Use this for smoke producers such as `dummy`. Discord license fetch and
    trade commands are not `ChatSource`s — see `tradepit-adapters` rules.
    Adapters may use asyncio internally; `run()` stays sync.
    """

    name: str

    def run(self) -> None:
        """Run until KeyboardInterrupt or fatal error."""
        ...
