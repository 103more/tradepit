"""HTTP / WebSocket gateway for TradePit clients."""

from __future__ import annotations

from tradepit.config import load_settings


def run() -> None:
    """Start the API gateway (skeleton)."""
    settings = load_settings()
    print(
        f"tradepit-api skeleton listening intent: "
        f"{settings.host}:{settings.port} (env={settings.env})"
    )
