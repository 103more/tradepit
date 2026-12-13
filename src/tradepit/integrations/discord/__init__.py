"""Discord chat adapter (reserved; implementation pending)."""

from __future__ import annotations

import logging
import time

from tradepit.config import Settings

logger = logging.getLogger("tradepit.chat.discord")


def run(settings: Settings) -> None:
    """Idle until Discord mapping is implemented (see docs/specs/discord-chat.md)."""
    logger.warning(
        "discord source is reserved but not implemented yet "
        "(token set=%s, channel set=%s)",
        bool(settings.discord_bot_token),
        bool(settings.discord_channel_id),
    )
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
