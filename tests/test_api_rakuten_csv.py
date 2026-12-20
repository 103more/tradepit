"""API contract tests for Rakuten realized P&L CSV upload."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from tradepit.api import (
    TradePitAPIHandler,
    init_heatmap_aggregator,
    init_settlement_store,
    reset_settings_cache,
    reset_settlement_store_for_tests,
    set_license_status,
)
from tradepit.config import Settings
from tradepit.core.license import LicenseStatus
from tradepit.core.settlement_command import make_settlement_command

FIXTURE = Path(__file__).parent / "fixtures" / "rakuten_realized_pnl_sample.csv"
OPERATOR = "streamer-op"
SESSION = "2026-12-18"
LICENSED = LicenseStatus(ok=True, trade_share_allowed=True, reason="ok")
RESTRICTED = LicenseStatus(ok=False, trade_share_allowed=False, reason="expired")


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "settlement.sqlite"


@pytest.fixture(autouse=True)
def _clear_settlement() -> None:
    reset_settlement_store_for_tests()
    reset_settings_cache()
    yield
    reset_settlement_store_for_tests()
    reset_settings_cache()
    set_license_status(
        LicenseStatus(ok=False, trade_share_allowed=False, reason="missing"),
    )


def _make_settings(db_path: Path, *, operator_display_name: str) -> Settings:
    return Settings(
        env="test",
        log_level="WARNING",
        host="127.0.0.1",
        port=0,
        chat_source="dummy",
        api_url="http://127.0.0.1:8080",
        chat_interval_sec=5.0,
        youtube_api_key="",
        discord_bot_token="",
        discord_channel_id="",
        discord_license_channel_id="",
        discord_guild_id="",
        discord_command_role_id="",
        license_key="",
        license_public_key_path="",
        license_refresh_sec=21600.0,
        obs_ws_url="ws://127.0.0.1:4455",
        obs_ws_password="",
        obs_scene="",
        obs_disclaimer_source="Disclaimer",
        disclaimer_path="",
        settlement_db_path=str(db_path),
        settlement_session_tz="UTC",
        operator_display_name=operator_display_name,
        settlement_cooldown_sec=0.0,
    )


def _start_api(
    db_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    operator_display_name: str,
    license_status: LicenseStatus = LICENSED,
    pnl_max: str | None = None,
    cooldown_sec: str = "0",
) -> tuple[str, ThreadingHTTPServer]:
    monkeypatch.setattr(
        "tradepit.api.settlement_store.current_settlement_session_date",
        lambda tz_name="UTC", now=None: SESSION,
    )
    monkeypatch.setenv("TRADEPIT_OPERATOR_DISPLAY_NAME", operator_display_name)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_COOLDOWN_SEC", cooldown_sec)
    monkeypatch.setenv("TRADEPIT_SETTLEMENT_SESSION_TZ", "UTC")
    if pnl_max is not None:
        monkeypatch.setenv("TRADEPIT_SETTLEMENT_PNL_MAX", pnl_max)
    reset_settings_cache()
    set_license_status(license_status)
    settings = _make_settings(db_path, operator_display_name=operator_display_name)
    store = init_settlement_store(settings)
    init_heatmap_aggregator(store)
    server = ThreadingHTTPServer(("127.0.0.1", 0), TradePitAPIHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return f"http://{host}:{port}", server


def _request_json(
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


def _upload_csv(url: str, data: bytes) -> tuple[int, dict]:
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "text/csv"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
            return response.status, body
    except urllib.error.HTTPError as exc:
        body = json.loads(exc.read().decode("utf-8"))
        return exc.code, body


def test_sample_upload_loads_and_second_upload_replaces(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, monkeypatch, operator_display_name=OPERATOR)
    try:
        status, first = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        assert first["imported_count"] == 37
        assert first["skipped_count"] == 0
        assert first["session_date"] == SESSION
        assert first["snapshot"]["grand_trade_count"] == 37
        assert first["snapshot"]["grand_total_pnl"] == -5740

        status, second = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        assert second["imported_count"] == 37
        assert second["snapshot"]["grand_trade_count"] == 37
        assert second["snapshot"]["grand_total_pnl"] == -5740
    finally:
        server.shutdown()
        server.server_close()


def test_replace_keeps_viewer_posts(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, monkeypatch, operator_display_name=OPERATOR)
    try:
        viewer = make_settlement_command(
            "buy",
            author="viewer-a",
            symbol="7203",
            pnl=500,
            command_id="viewer-1",
        )
        status, _ = _request_json(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=viewer.to_dict(),
        )
        assert status == 201

        status, uploaded = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        assert uploaded["snapshot"]["grand_trade_count"] == 38
        assert uploaded["snapshot"]["grand_total_pnl"] == -5740 + 500

        smaller = "\n".join(
            [
                "約定日,コード/ティッカー,取引,実現損益(円),"
                "実現損益(ドル/その他外貨),CFD口座",
                "2026/12/18,1570,売埋,+10,-,-",
            ]
        ).encode("utf-8")
        status, replaced = _upload_csv(f"{base}/v1/settlement/rakuten-csv", smaller)
        assert status == 200
        assert replaced["imported_count"] == 1
        assert replaced["snapshot"]["grand_trade_count"] == 2
        assert replaced["snapshot"]["grand_total_pnl"] == 510
    finally:
        server.shutdown()
        server.server_close()


def test_empty_operator_name_is_fail_closed(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, monkeypatch, operator_display_name="")
    try:
        status, body = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 403
        assert body["error"] == "trade_share_restricted"
        status, snap = _request_json(f"{base}/v1/settlement/snapshot")
        assert status == 200
        assert snap["snapshot"]["grand_trade_count"] == 0
    finally:
        server.shutdown()
        server.server_close()


def test_restricted_mode_allows_own_csv_upload(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(
        db_path,
        monkeypatch,
        operator_display_name=OPERATOR,
        license_status=RESTRICTED,
    )
    try:
        status, body = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        assert body["imported_count"] == 37
        assert body["snapshot"]["grand_trade_count"] == 37
        assert body["snapshot"]["grand_total_pnl"] == -5740
    finally:
        server.shutdown()
        server.server_close()


def test_pnl_limit_rejects_whole_file(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(
        db_path,
        monkeypatch,
        operator_display_name=OPERATOR,
        pnl_max="50",
    )
    try:
        status, body = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 400
        assert body["error"] == "invalid_settlement_command"
        status, snap = _request_json(f"{base}/v1/settlement/snapshot")
        assert snap["snapshot"]["grand_trade_count"] == 0
    finally:
        server.shutdown()
        server.server_close()


def test_bulk_upload_does_not_apply_or_start_cooldown(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(
        db_path,
        monkeypatch,
        operator_display_name=OPERATOR,
        cooldown_sec="30",
    )
    try:
        status, first = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        status, second = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv", FIXTURE.read_bytes()
        )
        assert status == 200
        assert second["snapshot"]["grand_trade_count"] == 37

        own = make_settlement_command(
            "buy",
            author=OPERATOR,
            symbol="7203",
            pnl=100,
            command_id="operator-after-csv",
        )
        status, posted = _request_json(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=own.to_dict(),
        )
        assert status == 201
        assert posted["snapshot"]["grand_trade_count"] == 38
    finally:
        server.shutdown()
        server.server_close()


def test_reserved_csv_command_id_is_rejected(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, monkeypatch, operator_display_name=OPERATOR)
    try:
        reserved = make_settlement_command(
            "buy",
            author=OPERATOR,
            symbol="7203",
            pnl=100,
            command_id="CSV-RAKUTEN:manual",
        )
        status, body = _request_json(
            f"{base}/v1/settlement/commands",
            method="POST",
            payload=reserved.to_dict(),
        )
        assert status == 400
        assert body["error"] == "invalid_settlement_command"

        status, parsed = _request_json(
            f"{base}/v1/settlement/commands/parse",
            method="POST",
            payload={
                "text": "!buy 7203 100",
                "author": OPERATOR,
                "id": "csv-rakuten:manual",
            },
        )
        assert status == 400
        assert parsed["error"] == "invalid_settlement_command"
    finally:
        server.shutdown()
        server.server_close()


def test_oversize_csv_is_rejected(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    base, server = _start_api(db_path, monkeypatch, operator_display_name=OPERATOR)
    try:
        status, body = _upload_csv(
            f"{base}/v1/settlement/rakuten-csv",
            b"x" * (1_048_576 + 1),
        )
        assert status == 400
        assert body["error"] == "invalid_rakuten_csv"
    finally:
        server.shutdown()
        server.server_close()
