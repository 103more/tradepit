"""Dummy chat source that posts synthetic chat_event payloads."""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request

from tradepit.core.chat_event import make_dummy_event

logger = logging.getLogger("tradepit.chat.dummy")


class DummyChatSource:
    """Periodic synthetic chat events for local smoke tests."""

    name = "dummy"

    def __init__(self, api_url: str, interval_sec: float) -> None:
        self._api_url = api_url.rstrip("/")
        self._interval_sec = max(interval_sec, 0.1)

    def run(self) -> None:
        logger.info(
            "dummy source posting to %s every %ss",
            self._api_url,
            self._interval_sec,
        )
        while True:
            event = make_dummy_event()
            try:
                self._post_event(event.to_dict())
                logger.info("posted dummy chat_event id=%s", event.id)
            except urllib.error.URLError as exc:
                logger.warning("dummy post failed: %s", exc)
            time.sleep(self._interval_sec)

    def _post_event(self, payload: dict[str, object]) -> None:
        data = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self._api_url}/v1/chat/events",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
