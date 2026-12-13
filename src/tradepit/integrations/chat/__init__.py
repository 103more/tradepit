"""Chat worker dispatcher (`tradepit chat`)."""

from __future__ import annotations

import logging
import time

from tradepit.config import load_settings
from tradepit.integrations.chat.dummy import DummyChatSource
from tradepit.logging_config import configure_logging

logger = logging.getLogger("tradepit.chat")


def run() -> None:
    """Start the chat worker according to TRADEPIT_CHAT_SOURCE."""
    settings = load_settings()
    configure_logging(settings.log_level)
    source = settings.chat_source.strip().lower() or "dummy"

    if source == "dummy":
        try:
            DummyChatSource(settings.api_url, settings.chat_interval_sec).run()
        except KeyboardInterrupt:
            return
        return

    if source == "discord":
        from tradepit.integrations.discord import run as run_discord

        run_discord(settings)
        return

    if source == "youtube":
        from tradepit.integrations.youtube import run as run_youtube

        run_youtube(settings)
        return

    logger.error("unknown TRADEPIT_CHAT_SOURCE=%r; idle", source)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
