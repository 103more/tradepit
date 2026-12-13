"""YouTube chat integration adapter."""

from __future__ import annotations

import time

from tradepit.config import load_settings


def run() -> None:
    """Start the chat integration worker skeleton and keep the process alive."""
    settings = load_settings()
    configured = bool(settings.youtube_api_key)
    print(
        f"tradepit-chat skeleton (youtube key configured={configured}, "
        f"log_level={settings.log_level})"
    )
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
