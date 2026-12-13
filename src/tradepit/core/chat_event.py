"""Normalized chat_event contract shared across services."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

PLATFORMS = frozenset({"dummy", "discord", "youtube", "other"})
EVENT_TYPE = "chat.event"


class ChatEventError(ValueError):
    """Raised when a payload does not match the chat_event contract."""


@dataclass(frozen=True, slots=True)
class ChatEvent:
    """Schema-aligned chat message exchanged between chat and api services."""

    id: str
    timestamp: str
    platform: str
    author: str
    text: str
    type: str = EVENT_TYPE
    meta: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a JSON-compatible dict."""
        payload = asdict(self)
        if not payload["meta"]:
            # Omit empty meta to keep wire payloads compact; schema allows absence.
            payload.pop("meta")
        return payload


def make_dummy_event(
    *, author: str = "dummy-user", text: str | None = None
) -> ChatEvent:
    """Build a valid dummy-platform chat_event for local development."""
    return ChatEvent(
        id=f"dummy-{uuid4().hex}",
        timestamp=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        platform="dummy",
        author=author,
        text=text or "hello from tradepit dummy chat",
        meta={"source": "dummy"},
    )


def chat_event_from_dict(data: object) -> ChatEvent:
    """Parse and validate a chat_event mapping."""
    if not isinstance(data, dict):
        raise ChatEventError("chat_event must be a JSON object")

    event_type = data.get("type")
    if event_type != EVENT_TYPE:
        raise ChatEventError(f"type must be {EVENT_TYPE!r}")

    event_id = data.get("id")
    if not isinstance(event_id, str) or not event_id:
        raise ChatEventError("id must be a non-empty string")

    timestamp = data.get("timestamp")
    if not isinstance(timestamp, str) or not timestamp:
        raise ChatEventError("timestamp must be a non-empty string")

    platform = data.get("platform")
    if platform not in PLATFORMS:
        raise ChatEventError(f"platform must be one of {sorted(PLATFORMS)}")

    author = data.get("author")
    if not isinstance(author, str) or not author:
        raise ChatEventError("author must be a non-empty string")

    text = data.get("text")
    if not isinstance(text, str):
        raise ChatEventError("text must be a string")

    meta = data.get("meta", {})
    if meta is None:
        meta = {}
    if not isinstance(meta, dict):
        raise ChatEventError("meta must be an object when present")

    unknown = set(data) - {
        "type",
        "id",
        "timestamp",
        "platform",
        "author",
        "text",
        "meta",
    }
    if unknown:
        raise ChatEventError(f"unknown fields: {sorted(unknown)}")

    return ChatEvent(
        type=EVENT_TYPE,
        id=event_id,
        timestamp=timestamp,
        platform=str(platform),
        author=author,
        text=text,
        meta=dict(meta),
    )
