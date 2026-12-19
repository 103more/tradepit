"""Stock master loading and code lookup for sector heatmap aggregation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HEATMAP_GROUPS = frozenset(
    {
        "景気敏感・外需",
        "金融・金利敏感",
        "内需・ディフェンシブ",
        "成長・情報通信",
        "ETF",
    }
)

_CODE_RE = re.compile(r"^[0-9]{4}$")


class StockMasterError(ValueError):
    """Raised when stock master content or requests are invalid."""


@dataclass(frozen=True, slots=True)
class StockEntry:
    """One listed instrument in the heatmap stock master."""

    code: str
    name: str
    sector: str
    group: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "name": self.name,
            "sector": self.sector,
            "group": self.group,
        }


@dataclass(frozen=True, slots=True)
class StockMaster:
    """In-memory stock master index."""

    version: int
    entries: dict[str, StockEntry]

    def lookup(self, code: str) -> StockEntry | None:
        """Resolve a ticker code to master data, or None when unknown."""
        normalized = normalize_stock_code(code)
        if normalized is None:
            return None
        return self.entries.get(normalized)


def normalize_stock_code(value: object) -> str | None:
    """Normalize user or command input to a four-digit code, or None if not possible."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None
    if raw.isdigit() and len(raw) <= 4:
        candidate = raw.zfill(4)
        return candidate if _CODE_RE.fullmatch(candidate) else None
    if _CODE_RE.fullmatch(raw):
        return raw
    return None


def resolve_stock_master_path(configured: str = "") -> Path:
    """Resolve stock master JSON from config or known locations."""
    if configured:
        return Path(configured)

    candidates = (
        Path.cwd() / "content" / "stock_master.json",
        Path("/app/content/stock_master.json"),
        Path(__file__).resolve().parents[3] / "content" / "stock_master.json",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def _parse_stock_entry(code: str, payload: object) -> StockEntry:
    if not isinstance(payload, dict):
        raise StockMasterError(f"stock entry for {code!r} must be an object")

    name = payload.get("name")
    sector = payload.get("sector")
    group = payload.get("group")
    if not isinstance(name, str) or not name.strip():
        raise StockMasterError(f"stock {code!r} name must be a non-empty string")
    if not isinstance(sector, str) or not sector.strip():
        raise StockMasterError(f"stock {code!r} sector must be a non-empty string")
    if not isinstance(group, str) or group not in HEATMAP_GROUPS:
        allowed = ", ".join(sorted(HEATMAP_GROUPS))
        raise StockMasterError(f"stock {code!r} group must be one of: {allowed}")

    normalized = normalize_stock_code(code)
    if normalized is None:
        raise StockMasterError(f"stock key {code!r} must be a four-digit code")

    return StockEntry(
        code=normalized,
        name=name.strip(),
        sector=sector.strip(),
        group=group,
    )


def parse_stock_master(document: dict[str, Any]) -> StockMaster:
    """Parse a stock master JSON object."""
    version = document.get("version")
    if not isinstance(version, int) or version < 1:
        raise StockMasterError("version must be a positive integer")

    stocks = document.get("stocks")
    if not isinstance(stocks, dict) or not stocks:
        raise StockMasterError("stocks must be a non-empty object")

    entries: dict[str, StockEntry] = {}
    for code, payload in stocks.items():
        if not isinstance(code, str):
            raise StockMasterError("stock keys must be strings")
        entry = _parse_stock_entry(code, payload)
        if entry.code in entries:
            raise StockMasterError(f"duplicate stock code: {entry.code}")
        entries[entry.code] = entry

    return StockMaster(version=version, entries=entries)


def load_stock_master(path: str | Path | None = None) -> StockMaster:
    """Load stock master JSON from disk."""
    file_path = Path(path) if path else resolve_stock_master_path()
    if not file_path.is_file():
        raise StockMasterError(f"stock master file not found: {file_path}")

    try:
        document = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise StockMasterError(f"stock master JSON is invalid: {exc}") from exc

    if not isinstance(document, dict):
        raise StockMasterError("stock master root must be an object")

    return parse_stock_master(document)
