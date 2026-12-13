"""Minimal Discord REST helpers (stdlib urllib; no discord.py)."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

logger = logging.getLogger("tradepit.discord.rest")

API_BASE = "https://discord.com/api/v10"


class DiscordRestError(RuntimeError):
    """Raised when a Discord REST call fails."""


def _request(
    method: str,
    path: str,
    *,
    token: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    data = None
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "TradePit (https://github.com/103more/tradepit)",
        "Content-Type": "application/json",
    }
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{API_BASE}{path}",
        data=data,
        headers=headers,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = response.read().decode("utf-8")
            if not body:
                return None
            return json.loads(body)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise DiscordRestError(f"HTTP {exc.code}: {detail[:200]}") from exc
    except urllib.error.URLError as exc:
        raise DiscordRestError(str(exc)) from exc


def fetch_channel_messages(
    token: str,
    channel_id: str,
    *,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """GET recent messages from a channel (newest first)."""
    if not token.strip() or not channel_id.strip():
        raise DiscordRestError("bot token and channel id are required")
    capped = max(1, min(limit, 100))
    raw = _request(
        "GET",
        f"/channels/{channel_id}/messages?limit={capped}",
        token=token,
    )
    if not isinstance(raw, list):
        raise DiscordRestError("messages response must be a list")
    return [item for item in raw if isinstance(item, dict)]


def member_has_role(
    token: str,
    guild_id: str,
    user_id: str,
    role_id: str,
) -> bool:
    """Return True if the guild member has the given role id."""
    if not role_id.strip():
        return True
    raw = _request(
        "GET",
        f"/guilds/{guild_id}/members/{user_id}",
        token=token,
    )
    if not isinstance(raw, dict):
        return False
    roles = raw.get("roles", [])
    if not isinstance(roles, list):
        return False
    return role_id in roles
