"""OBS command contract shared across services."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

ACTIONS = frozenset({"scene.switch", "source.show", "source.hide", "text.set"})
COMMAND_TYPE = "obs.command"


class ObsCommandError(ValueError):
    """Raised when a payload does not match the obs.command contract."""


@dataclass(frozen=True, slots=True)
class ObsCommand:
    """Schema-aligned OBS command exchanged between api and obs services."""

    id: str
    timestamp: str
    action: str
    target: str = ""
    type: str = COMMAND_TYPE
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        data = asdict(self)
        if not data["target"]:
            data.pop("target")
        if not data["payload"]:
            data.pop("payload")
        return data


def make_obs_command(
    action: str,
    *,
    target: str = "",
    payload: dict[str, Any] | None = None,
) -> ObsCommand:
    """Build a valid obs.command for the given action."""
    if action not in ACTIONS:
        raise ObsCommandError(f"action must be one of {sorted(ACTIONS)}")
    return ObsCommand(
        id=f"obs-{uuid4().hex}",
        timestamp=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        action=action,
        target=target,
        payload=dict(payload or {}),
    )


def obs_command_from_dict(data: object) -> ObsCommand:
    """Parse and validate an obs.command mapping."""
    if not isinstance(data, dict):
        raise ObsCommandError("obs.command must be a JSON object")

    if data.get("type") != COMMAND_TYPE:
        raise ObsCommandError(f"type must be {COMMAND_TYPE!r}")

    command_id = data.get("id")
    if not isinstance(command_id, str) or not command_id:
        raise ObsCommandError("id must be a non-empty string")

    timestamp = data.get("timestamp")
    if not isinstance(timestamp, str) or not timestamp:
        raise ObsCommandError("timestamp must be a non-empty string")

    action = data.get("action")
    if action not in ACTIONS:
        raise ObsCommandError(f"action must be one of {sorted(ACTIONS)}")

    target = data.get("target", "")
    if target is None:
        target = ""
    if not isinstance(target, str):
        raise ObsCommandError("target must be a string when present")

    payload = data.get("payload", {})
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ObsCommandError("payload must be an object when present")

    allowed = {"type", "id", "timestamp", "action", "target", "payload"}
    unknown = set(data) - allowed
    if unknown:
        raise ObsCommandError(f"unknown fields: {sorted(unknown)}")

    return ObsCommand(
        type=COMMAND_TYPE,
        id=command_id,
        timestamp=timestamp,
        action=str(action),
        target=target,
        payload=dict(payload),
    )
