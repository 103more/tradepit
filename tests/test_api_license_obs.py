import json
import threading
import urllib.error
import urllib.request
from datetime import UTC, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from tradepit.api import (
    TradePitAPIHandler,
    clear_events,
    clear_obs_commands,
    refresh_license_from_settings,
    reset_settings_cache,
    set_license_status,
)
from tradepit.core.license import LicenseStatus, issue_token
from tradepit.core.obs_command import make_obs_command


@pytest.fixture
def api_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    clear_events()
    clear_obs_commands()
    reset_settings_cache()
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    pub.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    token = issue_token(private_key, period="2026-04")
    monkeypatch.setenv("TRADEPIT_LICENSE_KEY", token)
    monkeypatch.setenv("TRADEPIT_LICENSE_PUBLIC_KEY_PATH", str(pub))
    # Freeze evaluate via status set after refresh with patched now — use direct set.
    set_license_status(
        LicenseStatus(
            ok=True,
            trade_share_allowed=True,
            reason="ok",
            period="2026-04",
            tier="streamer",
        )
    )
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


def test_get_license_status(api_server: str) -> None:
    status, body = _request(f"{api_server}/v1/license")
    assert status == 200
    assert body["ok"] is True
    assert body["trade_share_allowed"] is True
    assert "token" not in body


def test_post_obs_command_requires_license(api_server: str) -> None:
    command = make_obs_command("source.show", target="Disclaimer").to_dict()
    status, body = _request(
        f"{api_server}/v1/obs/commands", method="POST", payload=command
    )
    assert status == 202
    assert body["command"]["action"] == "source.show"

    set_license_status(
        LicenseStatus(ok=False, trade_share_allowed=False, reason="expired")
    )
    status, body = _request(
        f"{api_server}/v1/obs/commands", method="POST", payload=command
    )
    assert status == 403
    assert body["error"] == "trade_share_restricted"


def test_refresh_license_from_settings_uses_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    private_key = Ed25519PrivateKey.generate()
    pub = tmp_path / "pub.pem"
    pub.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    # Use real current month so evaluate_license passes without freezing time.
    now = datetime.now(UTC)
    period = f"{now.year:04d}-{now.month:02d}"
    token = issue_token(private_key, period=period)
    monkeypatch.setenv("TRADEPIT_LICENSE_KEY", token)
    monkeypatch.setenv("TRADEPIT_LICENSE_PUBLIC_KEY_PATH", str(pub))
    reset_settings_cache()
    status = refresh_license_from_settings()
    assert status.ok is True
