"""Tests for OBS heatmap overlay static delivery (H7)."""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

import pytest

from tradepit.api import TradePitAPIHandler, reset_settings_cache
from tradepit.api.overlay_static import (
    overlay_url_path,
    resolve_overlay_file,
    resolve_overlay_root,
)


def test_resolve_overlay_root_points_at_repo_overlay() -> None:
    root = resolve_overlay_root()
    assert root.is_dir()
    assert (root / "index.html").is_file()


def test_resolve_overlay_file_blocks_traversal() -> None:
    root = resolve_overlay_root()
    bad = "/v1/overlay/../src/tradepit/api/__init__.py"
    assert resolve_overlay_file(root, bad) is None
    assert resolve_overlay_file(root, "/v1/overlay/foo/../../etc/passwd") is None


def test_resolve_overlay_file_maps_assets() -> None:
    root = resolve_overlay_root()
    js = resolve_overlay_file(root, overlay_url_path("app.js"))
    assert js is not None
    assert js.name == "app.js"


@pytest.fixture
def overlay_server() -> str:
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
        reset_settings_cache()


def _get(url: str) -> tuple[int, bytes, str | None]:
    import urllib.request

    with urllib.request.urlopen(url, timeout=5) as response:
        content_type = response.headers.get("Content-Type")
        return response.status, response.read(), content_type


def test_api_serves_overlay_index(overlay_server: str) -> None:
    status, body, content_type = _get(f"{overlay_server}/v1/overlay/")
    assert status == 200
    assert b"treemap-svg" in body
    assert content_type and "text/html" in content_type


def test_api_root_serves_heatmap_html(overlay_server: str) -> None:
    """Issue #41: browser/curl to / must receive the heatmap page."""
    import urllib.request

    request = urllib.request.Request(
        f"{overlay_server}/",
        headers={
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "User-Agent": "Mozilla/5.0",
        },
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        status = response.status
        body = response.read()
        content_type = response.headers.get("Content-Type")
    assert status == 200
    assert b"treemap-svg" in body
    assert b'<base href="/v1/overlay/"' in body
    assert content_type and "text/html" in content_type


def test_api_serves_overlay_js(overlay_server: str) -> None:
    status, body, content_type = _get(f"{overlay_server}/v1/overlay/app.js")
    assert status == 200
    assert b"squarify" in body or b"buildHierarchy" in body
    assert content_type and "javascript" in content_type


def test_overlay_app_polls_snapshot_on_interval() -> None:
    """H8: overlay JS schedules periodic snapshot fetches (OBS reload not required)."""
    js = (resolve_overlay_root() / "app.js").read_text(encoding="utf-8")
    assert "poll_sec" in js
    assert "setInterval" in js
    assert "/v1/settlement/snapshot" in js
    assert "allowDemoFallback" in js


def test_overlay_renders_snapshot_totals_from_poll_payload() -> None:
    """H12: overlay totals come from the polled snapshot for the active session."""
    js = (resolve_overlay_root() / "app.js").read_text(encoding="utf-8")
    assert "body.snapshot" in js
    assert "grand_total_pnl" in js
    assert "renderSnapshot(body.snapshot)" in js


def test_overlay_documents_restricted_own_pnl_snapshot() -> None:
    """H15: overlay still renders the API snapshot, which is own-P&L when restricted."""
    js = (resolve_overlay_root() / "app.js").read_text(encoding="utf-8")
    assert "/v1/settlement/snapshot" in js
    assert "H15" in js
    assert "operator-only own P&L" in js


def test_overlay_index_links_styles_and_script() -> None:
    index = (resolve_overlay_root() / "index.html").read_text(encoding="utf-8")
    assert 'href="styles.css"' in index
    assert 'src="app.js"' in index
    assert '<base href="/v1/overlay/"' in index
    css = (resolve_overlay_root() / "styles.css").read_text(encoding="utf-8")
    assert "1920" in css


def test_dockerfile_copies_overlay_into_image() -> None:
    dockerfile = (resolve_overlay_root().parent / "services" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    assert "COPY --chown=tradepit:tradepit overlay ./overlay" in dockerfile


def test_overlay_demo_controls_post_existing_parse_route() -> None:
    """H9: demo UI is opt-in and posts through the existing settlement parse API."""
    root = resolve_overlay_root()
    index = (root / "index.html").read_text(encoding="utf-8")
    js = (root / "app.js").read_text(encoding="utf-8")
    assert 'id="demo-panel"' in index
    assert "hidden" in index
    assert 'id="demo-author"' in index
    assert 'id="demo-text"' in index
    assert "/v1/settlement/commands/parse" in js
    assert "demo" in js
    assert "chat/events" not in js
    assert "chat.event" not in js
    assert "authorEl.textContent" in js
    assert "span.innerHTML" not in js
