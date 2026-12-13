"""Chat source Protocol shared by dummy / Discord / YouTube adapters."""

from __future__ import annotations

from typing import Protocol


class ChatSource(Protocol):
    """Blocking chat worker contract for `tradepit chat`.

    Adapters may use asyncio internally, but the process entrypoint is sync
    `run()` and must emit `core.chat_event.ChatEvent` over HTTP.
    """

    name: str

    def run(self) -> None:
        """Run until KeyboardInterrupt or fatal error."""
        ...
