"""Poll streamer Discord command channel and enqueue obs.command when licensed."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from tradepit.core.license import LicenseStatus, trade_share_allowed
from tradepit.core.trade_command import (
    TradeCommandError,
    parse_trade_command,
    trade_command_to_obs,
)
from tradepit.integrations.discord.rest import (
    DiscordRestError,
    fetch_channel_messages,
    member_has_role,
)

logger = logging.getLogger("tradepit.discord.commands")


def _post_obs_command(api_url: str, payload: dict[str, object]) -> None:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{api_url}/v1/obs/commands",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def process_command_messages(
    *,
    bot_token: str,
    command_channel_id: str,
    command_role_id: str,
    guild_id: str,
    api_url: str,
    license_status: LicenseStatus,
    seen_ids: set[str],
) -> int:
    """Fetch new messages and enqueue allowed trade commands. Returns handled count."""
    if not trade_share_allowed(license_status):
        logger.info(
            "trade-share blocked (license reason=%s); skipping command apply",
            license_status.reason,
        )
        return 0
    if not bot_token.strip() or not command_channel_id.strip():
        return 0

    try:
        messages = fetch_channel_messages(bot_token, command_channel_id, limit=20)
    except DiscordRestError as exc:
        logger.warning("command channel fetch failed: %s", exc)
        return 0

    handled = 0
    for message in reversed(messages):
        message_id = message.get("id")
        if not isinstance(message_id, str) or message_id in seen_ids:
            continue
        seen_ids.add(message_id)
        content = message.get("content")
        if not isinstance(content, str):
            continue
        try:
            command = parse_trade_command(content)
        except TradeCommandError:
            continue

        author = message.get("author")
        if not isinstance(author, dict) or author.get("bot") is True:
            continue
        user_id = author.get("id")
        if not isinstance(user_id, str):
            continue

        if command_role_id.strip():
            resolved_guild = guild_id.strip() or _guild_id_from_message(message)
            if not resolved_guild:
                logger.warning("skip command: guild id missing for role check")
                continue
            try:
                allowed = member_has_role(
                    bot_token, resolved_guild, user_id, command_role_id
                )
            except DiscordRestError as exc:
                logger.warning("role check failed: %s", exc)
                continue
            if not allowed:
                logger.info("skip command: author lacks command role")
                continue

        obs = trade_command_to_obs(command)
        try:
            _post_obs_command(api_url.rstrip("/"), obs.to_dict())
        except urllib.error.URLError as exc:
            logger.warning("obs.command enqueue failed: %s", exc)
            seen_ids.discard(message_id)
            break
        handled += 1
        logger.info(
            "enqueued trade command action=%s target=%r",
            command.action,
            command.target,
        )
    return handled


def _guild_id_from_message(message: dict[str, Any]) -> str:
    guild_id = message.get("guild_id")
    return guild_id if isinstance(guild_id, str) else ""
