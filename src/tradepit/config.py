"""Load TradePit configuration from TRADEPIT_* environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime settings sourced exclusively from TRADEPIT_* variables."""

    env: str
    log_level: str
    host: str
    port: int
    youtube_api_key: str
    obs_ws_url: str
    obs_ws_password: str


def load_settings() -> Settings:
    """Build Settings from the process environment."""
    return Settings(
        env=_env("TRADEPIT_ENV", "development"),
        log_level=_env("TRADEPIT_LOG_LEVEL", "INFO"),
        host=_env("TRADEPIT_HOST", "127.0.0.1"),
        port=int(_env("TRADEPIT_PORT", "8080")),
        youtube_api_key=_env("TRADEPIT_YOUTUBE_API_KEY"),
        obs_ws_url=_env("TRADEPIT_OBS_WS_URL", "ws://127.0.0.1:4455"),
        obs_ws_password=_env("TRADEPIT_OBS_WS_PASSWORD"),
    )
