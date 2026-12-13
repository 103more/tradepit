import pytest

from tradepit.core.chat_event import (
    ChatEventError,
    chat_event_from_dict,
    make_dummy_event,
)


def test_make_dummy_event_shape() -> None:
    event = make_dummy_event(text="ping")
    payload = event.to_dict()
    assert payload["type"] == "chat.event"
    assert payload["platform"] == "dummy"
    assert payload["text"] == "ping"
    assert payload["id"]
    assert payload["timestamp"]
    assert payload["author"]


def test_chat_event_from_dict_roundtrip() -> None:
    original = make_dummy_event(author="alice", text="hi")
    parsed = chat_event_from_dict(original.to_dict())
    assert parsed.id == original.id
    assert parsed.author == "alice"
    assert parsed.text == "hi"
    assert parsed.platform == "dummy"


def test_chat_event_rejects_unknown_platform() -> None:
    payload = make_dummy_event().to_dict()
    payload["platform"] = "slack"
    with pytest.raises(ChatEventError, match="platform"):
        chat_event_from_dict(payload)


def test_chat_event_accepts_discord_platform() -> None:
    payload = make_dummy_event().to_dict()
    payload["platform"] = "discord"
    event = chat_event_from_dict(payload)
    assert event.platform == "discord"
