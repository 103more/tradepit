"""OBS WebSocket integration adapter."""

from __future__ import annotations

import time

from tradepit.config import load_settings


def run() -> None:
    """Start the OBS command bridge skeleton and keep the process alive."""
    settings = load_settings()
    print(
        f"tradepit-obs skeleton targeting {settings.obs_ws_url} "
        f"(password set={bool(settings.obs_ws_password)})"
    )
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
