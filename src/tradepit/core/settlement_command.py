"""Settlement command contract for sector heatmap (!buy / !sell / !undo)."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

ACTIONS = frozenset({"buy", "sell", "undo"})
COMMAND_TYPE = "settlement.command"
_SYMBOL_RE = re.compile(r"^[0-9]{4}$")

_PREFIX_BUY = "!buy"
_PREFIX_SELL = "!sell"
_PREFIX_UNDO = "!undo"


class SettlementCommandError(ValueError):
    """Raised when text or payload does not match the settlement.command contract."""


@dataclass(frozen=True, slots=True)
class ParsedSettlementCommand:
    """Result of parsing raw chat text before wire envelope fields are attached."""

    action: str
    symbol: str = ""
    pnl: int | None = None


@dataclass(frozen=True, slots=True)
class SettlementCommand:
    """Schema-aligned settlement command exchanged across service boundaries."""

    id: str
    timestamp: str
    author: str
    action: str
    type: str = COMMAND_TYPE
    symbol: str = ""
    pnl: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        data = asdict(self)
        if data["action"] == "undo":
            data.pop("symbol", None)
            data.pop("pnl", None)
        return data


def _normalize_whitespace(text: str) -> str:
    """Collapse full-width and half-width spaces to a single ASCII space."""
    replaced = text.replace("\u3000", " ")
    return " ".join(replaced.strip().split())


def _parse_pnl_token(token: str) -> int:
    cleaned = token.strip().replace(",", "").replace("，", "")
    cleaned = cleaned.replace("\uff0b", "+")
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if not cleaned:
        raise SettlementCommandError("pnl is required")
    try:
        value = int(cleaned, 10)
    except ValueError as exc:
        raise SettlementCommandError("pnl must be an integer") from exc
    return value


def _validate_symbol(symbol: str) -> str:
    if not _SYMBOL_RE.match(symbol):
        raise SettlementCommandError("symbol must be exactly four digits")
    return symbol


def _validate_action_fields(action: str, symbol: str, pnl: int | None) -> None:
    if action in {"buy", "sell"}:
        _validate_symbol(symbol)
        if pnl is None:
            raise SettlementCommandError("pnl is required for buy and sell")
        if not isinstance(pnl, int):
            raise SettlementCommandError("pnl must be an integer")
        return
    if action == "undo":
        if symbol:
            raise SettlementCommandError("undo must not include a symbol")
        if pnl is not None:
            raise SettlementCommandError("undo must not include pnl")
        return
    raise SettlementCommandError(f"action must be one of {sorted(ACTIONS)}")


def parse_settlement_command(text: str) -> ParsedSettlementCommand:
    """Parse `!buy` / `!sell` / `!undo` chat text into a normalized command.

    Accepts mixed full-width / half-width spaces, commas, and a leading ``+`` on P&L.
    """
    normalized = _normalize_whitespace(text)
    lowered = normalized.casefold()

    if lowered.startswith(_PREFIX_BUY):
        action = "buy"
        rest = normalized[len(_PREFIX_BUY) :].strip()
    elif lowered.startswith(_PREFIX_SELL):
        action = "sell"
        rest = normalized[len(_PREFIX_SELL) :].strip()
    elif lowered.startswith(_PREFIX_UNDO):
        action = "undo"
        rest = normalized[len(_PREFIX_UNDO) :].strip()
    else:
        raise SettlementCommandError("not a settlement command")

    if action == "undo":
        if rest:
            raise SettlementCommandError("undo does not take arguments")
        return ParsedSettlementCommand(action="undo")

    parts = rest.split(" ")
    if len(parts) != 2:
        raise SettlementCommandError("buy and sell require a symbol and pnl")
    symbol = _validate_symbol(parts[0])
    pnl = _parse_pnl_token(parts[1])
    return ParsedSettlementCommand(action=action, symbol=symbol, pnl=pnl)


def make_settlement_command(
    action: str,
    *,
    author: str,
    symbol: str = "",
    pnl: int | None = None,
    command_id: str | None = None,
    timestamp: str | None = None,
) -> SettlementCommand:
    """Build a valid settlement.command for the given action."""
    if action not in ACTIONS:
        raise SettlementCommandError(f"action must be one of {sorted(ACTIONS)}")
    if not isinstance(author, str) or not author:
        raise SettlementCommandError("author must be a non-empty string")
    _validate_action_fields(action, symbol, pnl)
    return SettlementCommand(
        id=command_id or f"settlement-{uuid4().hex}",
        timestamp=timestamp or datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        author=author,
        action=action,
        symbol=symbol if action in {"buy", "sell"} else "",
        pnl=pnl if action in {"buy", "sell"} else None,
    )


def settlement_command_from_dict(data: object) -> SettlementCommand:
    """Parse and validate a settlement.command mapping."""
    if not isinstance(data, dict):
        raise SettlementCommandError("settlement.command must be a JSON object")

    if data.get("type") != COMMAND_TYPE:
        raise SettlementCommandError(f"type must be {COMMAND_TYPE!r}")

    command_id = data.get("id")
    if not isinstance(command_id, str) or not command_id:
        raise SettlementCommandError("id must be a non-empty string")

    timestamp = data.get("timestamp")
    if not isinstance(timestamp, str) or not timestamp:
        raise SettlementCommandError("timestamp must be a non-empty string")

    author = data.get("author")
    if not isinstance(author, str) or not author:
        raise SettlementCommandError("author must be a non-empty string")

    action = data.get("action")
    if action not in ACTIONS:
        raise SettlementCommandError(f"action must be one of {sorted(ACTIONS)}")

    symbol = data.get("symbol", "")
    if symbol is None:
        symbol = ""
    if not isinstance(symbol, str):
        raise SettlementCommandError("symbol must be a string when present")

    if "pnl" in data:
        pnl = data.get("pnl")
        if isinstance(pnl, bool) or not isinstance(pnl, int):
            raise SettlementCommandError("pnl must be an integer when present")
    else:
        pnl = None

    allowed = {"type", "id", "timestamp", "author", "action", "symbol", "pnl"}
    unknown = set(data) - allowed
    if unknown:
        raise SettlementCommandError(f"unknown fields: {sorted(unknown)}")

    _validate_action_fields(str(action), symbol, pnl)

    return SettlementCommand(
        type=COMMAND_TYPE,
        id=command_id,
        timestamp=timestamp,
        author=author,
        action=str(action),
        symbol=symbol if action in {"buy", "sell"} else "",
        pnl=pnl if action in {"buy", "sell"} else None,
    )
