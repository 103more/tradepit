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


def test_ack_removes_applied_commands(api_server: str) -> None:
    status, shown = _request(
        f"{api_server}/v1/disclaimer/show",
        method="POST",
        payload={"occasion": "stream_start"},
    )
    assert status == 202
    ids = [item["id"] for item in shown["commands"]]
    assert ids

    status, queued = _request(f"{api_server}/v1/obs/commands")
    assert status == 200
    assert len(queued["commands"]) == len(ids)

    status, acked = _request(
        f"{api_server}/v1/obs/commands/ack",
        method="POST",
        payload={"ids": ids},
    )
    assert status == 200
    assert set(acked["acked"]) == set(ids)

    status, queued = _request(f"{api_server}/v1/obs/commands")
    assert status == 200
    assert queued["commands"] == []


def test_ack_rejects_empty_ids(api_server: str) -> None:
    status, body = _request(
        f"{api_server}/v1/obs/commands/ack",
        method="POST",
        payload={"ids": []},
    )
    assert status == 400
    assert body["error"] == "invalid_obs_ack"
