"""Serve the OBS heatmap overlay static files from the repository overlay/ tree."""

from __future__ import annotations

import mimetypes
from pathlib import Path

_OVERLAY_PREFIX = "/v1/overlay/"

_ALLOWED_SUFFIXES = frozenset({".html", ".js", ".css", ".json", ".ico", ".svg"})


def resolve_overlay_root(configured: str = "") -> Path:
    """Resolve the overlay directory from config or known locations."""
    if configured:
        return Path(configured)

    candidates = (
        Path.cwd() / "overlay",
        Path("/app/overlay"),
        Path(__file__).resolve().parents[3] / "overlay",
    )
    for path in candidates:
        if path.is_dir():
            return path
    return candidates[0]


def overlay_url_path(relative: str = "index.html") -> str:
    """Public URL path for an overlay asset (for docs and tests)."""
    clean = relative.lstrip("/")
    return f"{_OVERLAY_PREFIX}{clean}"


def resolve_overlay_file(root: Path, url_path: str) -> Path | None:
    """Map a request path under /v1/overlay/ to a safe file under root."""
    if not url_path.startswith(_OVERLAY_PREFIX):
        return None
    suffix = url_path[len(_OVERLAY_PREFIX) :]
    if suffix == "" or suffix.endswith("/"):
        suffix = "index.html"
    if ".." in suffix.split("/"):
        return None
    candidate = (root / suffix).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return None
    if candidate.suffix.lower() not in _ALLOWED_SUFFIXES:
        return None
    if not candidate.is_file():
        return None
    return candidate


def content_type_for(path: Path) -> str:
    """Guess Content-Type for an overlay file."""
    guessed, _ = mimetypes.guess_type(path.name)
    if guessed:
        return guessed
    return "application/octet-stream"
