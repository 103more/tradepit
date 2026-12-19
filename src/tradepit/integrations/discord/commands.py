"""Poll streamer Discord command channel and ingest licensed trade commands."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from tradepit.core.license import LicenseStatus, trade_share_allowed
from tradepit.core.settlement_command import (
    ParsedSettlementCommand,
    SettlementCommandError,
    make_settlement_command,
    parse_settlement_command,
)
from tradepit.core.trade_command import (
    TradeCommand,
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


def _post_json(api_url: str, path: str, payload: dict[str, object]) -> int:
    """POST JSON to the local API and return the HTTP status."""
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{api_url}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
            return int(response.status)
    except urllib.error.HTTPError as exc:
        exc.read()
        return int(exc.code)


def _post_obs_command(api_url: str, payload: dict[str, object]) -> None:
    status = _post_json(api_url, "/v1/obs/commands", payload)
    if status >= 400:
        raise urllib.error.URLError(f"obs.command HTTP {status}")


def _post_settlement_command(api_url: str, payload: dict[str, object]) -> int:
    """POST a settlement.command. Never uses /v1/chat/events."""
    return _post_json(api_url, "/v1/settlement/commands", payload)


def process_command_messages(
    *,
    bot_token: str,
    command_channel_id: str,
    command_role_id: str,
    guild_id: str,
    api_url: str,
    license_status: LicenseStatus,
    seen_ids: set[str],
    operator_display_name: str = "",
) -> int:
    """Fetch new messages and ingest allowed commands. Returns handled count.

    Settlement ``!buy`` / ``!sell`` / ``!undo`` map to ``settlement.command``.
    ``!trade`` still maps to ``obs.command``. Neither path emits ``chat.event``.
    Restricted mode drops shared settlement posts and ``!trade`` actions; the
    operator's own P&L stays allowed when ``operator_display_name`` matches.
    """
    if not bot_token.strip() or not command_channel_id.strip():
        return 0

    share_ok = trade_share_allowed(license_status)
    if not share_ok:
        logger.info(
            "trade-share restricted (license reason=%s); own P&L still allowed",
            license_status.reason,
        )

    try:
        messages = fetch_channel_messages(bot_token, command_channel_id, limit=20)
    except DiscordRestError as exc:
        logger.warning("command channel fetch failed: %s", exc)
        return 0

    handled = 0
    base_url = api_url.rstrip("/")
    for message in reversed(messages):
        message_id = message.get("id")
        if not isinstance(message_id, str) or message_id in seen_ids:
            continue
        seen_ids.add(message_id)
        content = message.get("content")
        if not isinstance(content, str):
            continue

        author = message.get("author")
        if not isinstance(author, dict) or author.get("bot") is True:
            continue
        user_id = author.get("id")
        if not isinstance(user_id, str):
            continue

        settlement = _try_parse_settlement(content)
        trade = None if settlement is not None else _try_parse_trade(content)
        if settlement is None and trade is None:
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

        if settlement is not None:
            display_name = _author_display_name(message)
            if not display_name:
                logger.info("skip settlement: author display name missing")
                continue
            if not share_ok and not _is_operator(display_name, operator_display_name):
                logger.info("drop shared settlement post (restricted mode)")
                continue
            command = make_settlement_command(
                settlement.action,
                author=display_name,
                symbol=settlement.symbol,
                pnl=settlement.pnl,
                command_id=f"discord-{message_id}",
                timestamp=_message_timestamp(message),
            )
            try:
                status = _post_settlement_command(base_url, command.to_dict())
            except urllib.error.URLError as exc:
                logger.warning("settlement.command post failed: %s", exc)
                seen_ids.discard(message_id)
                break
            if status in {200, 201}:
                handled += 1
                logger.info(
                    "ingested settlement command action=%s author=%r",
                    command.action,
                    command.author,
                )
                continue
            if status == 403:
                logger.info("drop shared settlement post (api restricted)")
                continue
            if status >= 500:
                logger.warning("settlement.command HTTP %s; will retry", status)
                seen_ids.discard(message_id)
                break
            logger.warning("settlement.command rejected HTTP %s", status)
            continue

        if not share_ok:
            logger.info("skip !trade command (restricted mode)")
            continue

        if trade is None:
            continue
        obs = trade_command_to_obs(trade)
        try:
            _post_obs_command(base_url, obs.to_dict())
        except urllib.error.URLError as exc:
            logger.warning("obs.command enqueue failed: %s", exc)
            seen_ids.discard(message_id)
            break
        handled += 1
        logger.info(
            "enqueued trade command action=%s target=%r",
            trade.action,
            trade.target,
        )
    return handled


def _try_parse_settlement(content: str) -> ParsedSettlementCommand | None:
    try:
        return parse_settlement_command(content)
    except SettlementCommandError:
        return None


def _try_parse_trade(content: str) -> TradeCommand | None:
    try:
        return parse_trade_command(content)
    except TradeCommandError:
        return None


def _author_display_name(message: dict[str, Any]) -> str:
    """Prefer guild nick, then global name, then username."""
    member = message.get("member")
    if isinstance(member, dict):
        nick = member.get("nick")
        if isinstance(nick, str) and nick.strip():
            return nick.strip()
    author = message.get("author")
    if not isinstance(author, dict):
        return ""
    for key in ("global_name", "username"):
        value = author.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _is_operator(author: str, operator_display_name: str) -> bool:
    operator = operator_display_name.strip()
    if not operator:
        return False
    return author.strip() == operator


def _message_timestamp(message: dict[str, Any]) -> str | None:
    timestamp = message.get("timestamp")
    if isinstance(timestamp, str) and timestamp.strip():
        return timestamp.strip()
    return None


def _guild_id_from_message(message: dict[str, Any]) -> str:
    guild_id = message.get("guild_id")
    return guild_id if isinstance(guild_id, str) else ""
