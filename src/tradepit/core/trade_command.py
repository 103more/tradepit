"""Parse streamer Discord trade-share text commands into obs.command actions."""

from __future__ import annotations

from dataclasses import dataclass

from tradepit.core.obs_command import ObsCommand, ObsCommandError, make_obs_command

PREFIX = "!trade"


class TradeCommandError(ValueError):
    """Raised when a Discord message is not a valid trade command."""


@dataclass(frozen=True, slots=True)
class TradeCommand:
    """Normalized trade-share command before OBS mapping."""

    action: str
    target: str
    text: str = ""


def parse_trade_command(text: str) -> TradeCommand:
    """Parse `!trade show|hide|text ...` messages.

    Examples:
      !trade show Disclaimer
      !trade hide Disclaimer
      !trade text Disclaimer hello world
    """
    raw = " ".join(text.strip().split())
    if not raw.lower().startswith(PREFIX):
        raise TradeCommandError("not a trade command")
    rest = raw[len(PREFIX) :].strip()
    if not rest:
        raise TradeCommandError("missing trade action")
    parts = rest.split(" ", 2)
    verb = parts[0].lower()
    if verb == "show":
        if len(parts) < 2 or not parts[1].strip():
            raise TradeCommandError("show requires a source name")
        return TradeCommand(action="source.show", target=parts[1].strip())
    if verb == "hide":
        if len(parts) < 2 or not parts[1].strip():
            raise TradeCommandError("hide requires a source name")
        return TradeCommand(action="source.hide", target=parts[1].strip())
    if verb == "text":
        if len(parts) < 3 or not parts[1].strip() or not parts[2].strip():
            raise TradeCommandError("text requires a source name and body")
        return TradeCommand(
            action="text.set",
            target=parts[1].strip(),
            text=parts[2].strip(),
        )
    raise TradeCommandError(f"unknown trade action: {verb}")


def trade_command_to_obs(command: TradeCommand) -> ObsCommand:
    """Map a trade command to obs.command."""
    try:
        if command.action == "text.set":
            return make_obs_command(
                "text.set",
                target=command.target,
                payload={"text": command.text},
            )
        return make_obs_command(command.action, target=command.target)
    except ObsCommandError as exc:
        raise TradeCommandError(str(exc)) from exc
