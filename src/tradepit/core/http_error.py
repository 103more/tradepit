"""Standard HTTP error payload for tradepit-api."""

from __future__ import annotations

from typing import Any


def http_error(error: str, detail: str | None = None) -> dict[str, Any]:
    """Build a schema-aligned error body (`schemas/http_error.schema.json`)."""
    code = error.strip()
    if not code:
        raise ValueError("error code must be non-empty")
    payload: dict[str, Any] = {"error": code}
    if detail is not None and detail != "":
        payload["detail"] = detail
    return payload
