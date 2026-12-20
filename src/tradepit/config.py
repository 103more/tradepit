"""Load TradePit configuration from TRADEPIT_* environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass

from tradepit.core.settlement_limits import (
    DEFAULT_COOLDOWN_SEC,
    DEFAULT_PNL_MAX,
    DEFAULT_PNL_MIN,
    validate_cooldown_config,
    validate_pnl_bound_config,
)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def _env_int(name: str, default: int) -> int:
    raw = _env(name).strip()
    if not raw:
        return default
    return int(raw)


def _env_float(name: str, default: float) -> float:
    raw = _env(name).strip()
    if not raw:
        return default
    return float(raw)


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
    discord_license_channel_id: str
    discord_guild_id: str
    discord_command_role_id: str
    license_key: str
    license_public_key_path: str
    license_refresh_sec: float
    obs_ws_url: str
    obs_ws_password: str
    obs_scene: str
    obs_disclaimer_source: str
    disclaimer_path: str
    settlement_db_path: str
    settlement_session_tz: str
    operator_display_name: str
    settlement_pnl_min: int = DEFAULT_PNL_MIN
    settlement_pnl_max: int = DEFAULT_PNL_MAX
    settlement_cooldown_sec: float = DEFAULT_COOLDOWN_SEC


def load_settings() -> Settings:
    """Build Settings from the process environment."""
    settings = Settings(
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
        discord_license_channel_id=_env("TRADEPIT_DISCORD_LICENSE_CHANNEL_ID"),
        discord_guild_id=_env("TRADEPIT_DISCORD_GUILD_ID"),
        discord_command_role_id=_env("TRADEPIT_DISCORD_COMMAND_ROLE_ID"),
        license_key=_env("TRADEPIT_LICENSE_KEY"),
        license_public_key_path=_env("TRADEPIT_LICENSE_PUBLIC_KEY_PATH"),
        license_refresh_sec=float(_env("TRADEPIT_LICENSE_REFRESH_SEC", "21600")),
        obs_ws_url=_env("TRADEPIT_OBS_WS_URL") or "ws://127.0.0.1:4455",
        obs_ws_password=_env("TRADEPIT_OBS_WS_PASSWORD"),
        obs_scene=_env("TRADEPIT_OBS_SCENE"),
        obs_disclaimer_source=_env("TRADEPIT_OBS_DISCLAIMER_SOURCE", "Disclaimer"),
        disclaimer_path=_env("TRADEPIT_DISCLAIMER_PATH"),
        settlement_db_path=_env("TRADEPIT_SETTLEMENT_DB_PATH")
        or "var/settlement/session.sqlite",
        settlement_session_tz=_env("TRADEPIT_SETTLEMENT_SESSION_TZ") or "Asia/Tokyo",
        operator_display_name=_env("TRADEPIT_OPERATOR_DISPLAY_NAME"),
        settlement_pnl_min=_env_int("TRADEPIT_SETTLEMENT_PNL_MIN", DEFAULT_PNL_MIN),
        settlement_pnl_max=_env_int("TRADEPIT_SETTLEMENT_PNL_MAX", DEFAULT_PNL_MAX),
        settlement_cooldown_sec=_env_float(
            "TRADEPIT_SETTLEMENT_COOLDOWN_SEC", DEFAULT_COOLDOWN_SEC
        ),
    )
    validate_pnl_bound_config(settings.settlement_pnl_min, settings.settlement_pnl_max)
    validate_cooldown_config(settings.settlement_cooldown_sec)
    return settings
