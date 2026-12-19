"""Discord adapter: license fetch from channel ② + trade/settlement commands."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request

from tradepit.config import Settings, load_settings
from tradepit.core.license import LicenseStatus
from tradepit.integrations.discord.commands import process_command_messages
from tradepit.integrations.discord.license_fetch import resolve_license_token
from tradepit.logging_config import configure_logging

logger = logging.getLogger("tradepit.discord")


def _push_license_status(api_url: str, payload: dict[str, object]) -> None:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{api_url}/v1/license",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def run(settings: Settings | None = None) -> None:
    """Refresh license and poll trade/settlement commands until interrupted."""
    cfg = settings or load_settings()
    configure_logging(cfg.log_level)
    logger.info(
        "discord worker starting (license_channel set=%s, command_channel set=%s)",
        bool(cfg.discord_license_channel_id),
        bool(cfg.discord_channel_id),
    )

    seen_ids: set[str] = set()
    status: LicenseStatus | None = None
    last_license_check = 0.0
    refresh_sec = max(cfg.license_refresh_sec, 60.0)
    poll_sec = max(cfg.chat_interval_sec, 1.0)

    try:
        while True:
            now = time.monotonic()
            if status is None or (now - last_license_check) >= refresh_sec:
                status = resolve_license_token(
                    env_token=cfg.license_key,
                    bot_token=cfg.discord_bot_token,
                    license_channel_id=cfg.discord_license_channel_id,
                    public_key_path=cfg.license_public_key_path,
                )
                try:
                    _push_license_status(cfg.api_url, status.to_dict())
                except urllib.error.URLError as exc:
                    logger.warning("license status push failed: %s", exc)
                last_license_check = now

            process_command_messages(
                bot_token=cfg.discord_bot_token,
                command_channel_id=cfg.discord_channel_id,
                command_role_id=cfg.discord_command_role_id,
                guild_id=cfg.discord_guild_id,
                api_url=cfg.api_url,
                license_status=status,
                seen_ids=seen_ids,
                operator_display_name=cfg.operator_display_name,
            )
            if len(seen_ids) > 500:
                seen_ids = set(sorted(seen_ids)[-200:])
            time.sleep(poll_sec)
    except KeyboardInterrupt:
        return
