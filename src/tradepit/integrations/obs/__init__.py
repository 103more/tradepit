"""OBS WebSocket integration adapter."""

from __future__ import annotations

from tradepit.config import load_settings


def run() -> None:
    """Start the OBS command bridge (skeleton)."""
    settings = load_settings()
    print(
        f"tradepit-obs skeleton targeting {settings.obs_ws_url} "
        f"(password set={bool(settings.obs_ws_password)})"
    )
