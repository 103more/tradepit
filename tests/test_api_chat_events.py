import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from tradepit.api import TradePitAPIHandler, clear_events
from tradepit.core.chat_event import make_dummy_event


@pytest.fixture
def api_server() -> str:
    clear_events()
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    base = f"http://{host}:{port}"
    try:
        yield base
    finally:
        server.shutdown()
        server.server_close()
        clear_events()


def _request(
    url: str, method: str = "GET", payload: dict | None = None
) -> tuple[int, dict]:
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            return response.status, body
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8"))
        return exc.code, body


def test_health(api_server: str) -> None:
    status, body = _request(f"{api_server}/health")
    assert status == 200
    assert body == {"status": "ok"}


def test_post_and_list_chat_events(api_server: str) -> None:
    event = make_dummy_event(text="from-test").to_dict()
    status, created = _request(
        f"{api_server}/v1/chat/events", method="POST", payload=event
    )
    assert status == 201
    assert created["event"]["text"] == "from-test"

    status, listed = _request(f"{api_server}/v1/chat/events")
    assert status == 200
    assert len(listed["events"]) == 1
    assert listed["events"][0]["id"] == event["id"]


def test_post_invalid_chat_event(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/chat/events",
        method="POST",
        payload={"type": "chat.event"},
    )
    assert status == 400
    assert body["error"] == "invalid_chat_event"
