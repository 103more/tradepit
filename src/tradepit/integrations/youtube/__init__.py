"""YouTube live chat adapter (reserved; implementation pending)."""

from __future__ import annotations

import logging
import time

from tradepit.config import Settings

logger = logging.getLogger("tradepit.chat.youtube")


def run(settings: Settings) -> None:
    """Idle until YouTube mapping is implemented (see docs/specs/youtube-chat.md)."""
    logger.warning(
        "youtube source is reserved but not implemented yet (api key set=%s)",
        bool(settings.youtube_api_key),
    )
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
