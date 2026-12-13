import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from tradepit.api import (
    TradePitAPIHandler,
    clear_events,
    clear_obs_commands,
    reset_settings_cache,
)


@pytest.fixture
def api_server() -> str:
    clear_events()
    clear_obs_commands()
    reset_settings_cache()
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
        clear_obs_commands()
        reset_settings_cache()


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


def test_get_disclaimer(api_server: str) -> None:
    status, body = _request(f"{api_server}/v1/disclaimer")
    assert status == 200
    assert "免責事項" in body["title"]
    assert "投資助言" in body["body"]
    assert "stream_start" in body["occasions"]


def test_show_and_hide_disclaimer(api_server: str) -> None:
    status, shown = _request(
        f"{api_server}/v1/disclaimer/show",
        method="POST",
        payload={"occasion": "lunch_break"},
    )
    assert status == 202
    assert [item["action"] for item in shown["commands"]] == [
        "text.set",
        "source.show",
    ]

    status, hidden = _request(
        f"{api_server}/v1/disclaimer/hide",
        method="POST",
        payload={},
    )
    assert status == 202
    assert [item["action"] for item in hidden["commands"]] == ["source.hide"]

    status, queued = _request(f"{api_server}/v1/obs/commands")
    assert status == 200
    assert len(queued["commands"]) == 3


def test_show_disclaimer_rejects_invalid_occasion(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/disclaimer/show",
        method="POST",
        payload={"occasion": "coffee_break"},
    )
    assert status == 400
    assert body["error"] == "invalid_disclaimer_request"
