"""Fetch monthly license messages from Discord channel ②."""

from __future__ import annotations

import logging

from tradepit.core.license import (
    MESSAGE_HEADER,
    LicenseError,
    LicenseStatus,
    evaluate_license,
    parse_license_message,
)
from tradepit.integrations.discord.rest import DiscordRestError, fetch_channel_messages

logger = logging.getLogger("tradepit.discord.license")


def resolve_license_token(
    *,
    env_token: str,
    bot_token: str,
    license_channel_id: str,
    public_key_path: str = "",
) -> LicenseStatus:
    """Prefer Discord channel ②; fall back to TRADEPIT_LICENSE_KEY."""
    if bot_token.strip() and license_channel_id.strip():
        try:
            messages = fetch_channel_messages(bot_token, license_channel_id, limit=30)
        except DiscordRestError as exc:
            logger.warning("license channel fetch failed: %s", exc)
            if env_token.strip():
                logger.info("falling back to TRADEPIT_LICENSE_KEY")
                return evaluate_license(
                    env_token, public_key_path=public_key_path or None
                )
            return LicenseStatus(
                ok=False,
                trade_share_allowed=False,
                reason="fetch_failed",
            )
        for message in messages:
            content = message.get("content")
            if not isinstance(content, str) or MESSAGE_HEADER not in content:
                continue
            try:
                _period, token = parse_license_message(content)
            except LicenseError:
                continue
            status = evaluate_license(token, public_key_path=public_key_path or None)
            logger.info(
                "license from discord: ok=%s reason=%s period=%s",
                status.ok,
                status.reason,
                status.period or "-",
            )
            return status
        logger.warning("no TRADEPIT_LICENSE message found in license channel")
        if env_token.strip():
            return evaluate_license(env_token, public_key_path=public_key_path or None)
        return LicenseStatus(
            ok=False,
            trade_share_allowed=False,
            reason="missing",
        )

    status = evaluate_license(env_token, public_key_path=public_key_path or None)
    logger.info(
        "license from env: ok=%s reason=%s period=%s",
        status.ok,
        status.reason,
        status.period or "-",
    )
    return status
