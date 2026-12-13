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
    chat_source: str
    api_url: str
    chat_interval_sec: float
    youtube_api_key: str
    discord_bot_token: str
    discord_channel_id: str
    obs_ws_url: str
    obs_ws_password: str
    obs_scene: str
    obs_disclaimer_source: str
    disclaimer_path: str


def load_settings() -> Settings:
    """Build Settings from the process environment."""
    return Settings(
        env=_env("TRADEPIT_ENV", "development"),
        log_level=_env("TRADEPIT_LOG_LEVEL", "INFO"),
        host=_env("TRADEPIT_HOST", "127.0.0.1"),
        port=int(_env("TRADEPIT_PORT", "8080")),
        chat_source=_env("TRADEPIT_CHAT_SOURCE", "dummy"),
        api_url=_env("TRADEPIT_API_URL", "http://127.0.0.1:8080").rstrip("/"),
        chat_interval_sec=float(_env("TRADEPIT_CHAT_INTERVAL_SEC", "5")),
        youtube_api_key=_env("TRADEPIT_YOUTUBE_API_KEY"),
        discord_bot_token=_env("TRADEPIT_DISCORD_BOT_TOKEN"),
        discord_channel_id=_env("TRADEPIT_DISCORD_CHANNEL_ID"),
        obs_ws_url=_env("TRADEPIT_OBS_WS_URL", "ws://127.0.0.1:4455"),
        obs_ws_password=_env("TRADEPIT_OBS_WS_PASSWORD"),
        obs_scene=_env("TRADEPIT_OBS_SCENE"),
        obs_disclaimer_source=_env("TRADEPIT_OBS_DISCLAIMER_SOURCE", "Disclaimer"),
        disclaimer_path=_env("TRADEPIT_DISCLAIMER_PATH"),
    )
