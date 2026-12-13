"""Chat integration entrypoint (dummy now; Discord/YouTube later)."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

from tradepit.config import load_settings
from tradepit.core.chat_event import make_dummy_event


def _post_event(api_url: str, payload: dict[str, object]) -> None:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{api_url}/v1/chat/events",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def _run_dummy(api_url: str, interval_sec: float) -> None:
    print(f"tradepit-chat dummy source posting to {api_url} every {interval_sec}s")
    while True:
        event = make_dummy_event()
        try:
            _post_event(api_url, event.to_dict())
            print(f"posted dummy chat_event id={event.id}")
        except urllib.error.URLError as exc:
            print(f"dummy post failed: {exc}")
        time.sleep(interval_sec)


def run() -> None:
    """Start the chat worker according to TRADEPIT_CHAT_SOURCE."""
    settings = load_settings()
    source = settings.chat_source.strip().lower() or "dummy"

    if source == "dummy":
        try:
            _run_dummy(settings.api_url, max(settings.chat_interval_sec, 0.1))
        except KeyboardInterrupt:
            return
        return

    if source == "discord":
        print(
            "tradepit-chat discord source is reserved but not implemented yet "
            f"(token set={bool(settings.discord_bot_token)}, "
            f"channel set={bool(settings.discord_channel_id)})"
        )
    elif source == "youtube":
        print(
            "tradepit-chat youtube source is reserved but not implemented yet "
            f"(api key set={bool(settings.youtube_api_key)})"
        )
    else:
        print(f"tradepit-chat unknown TRADEPIT_CHAT_SOURCE={source!r}; idle")

    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        return
