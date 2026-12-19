"""Build H1 stock master documents from a JPX listed-issues CSV."""

from __future__ import annotations

import csv
import io
from typing import Any

from tradepit.core.stock_master import (
    HEATMAP_GROUPS,
    StockMasterError,
    normalize_stock_code,
    parse_stock_master,
)

STOCK_MASTER_VERSION = 1

# JPX 東証上場銘柄一覧 CSV headers (operator-exported from the official Excel).
_CODE_HEADERS = ("コード", "code")
_NAME_HEADERS = ("銘柄名", "name")
_SECTOR_HEADERS = ("33業種区分", "sector")
_MARKET_HEADERS = ("市場・商品区分", "market")

_PLACEHOLDER_SECTORS = frozenset({"", "-", "－", "―"})

# 東証33業種 → ヒートマップ5分野。H1 同梱マスタの対応と揃える。
SECTOR_TO_GROUP: dict[str, str] = {
    "水産・農林業": "内需・ディフェンシブ",
    "鉱業": "景気敏感・外需",
    "建設業": "内需・ディフェンシブ",
    "食料品": "内需・ディフェンシブ",
    "繊維製品": "景気敏感・外需",
    "パルプ・紙": "景気敏感・外需",
    "化学": "景気敏感・外需",
    "医薬品": "内需・ディフェンシブ",
    "石油・石炭製品": "景気敏感・外需",
    "ゴム製品": "景気敏感・外需",
    "ガラス・土石製品": "景気敏感・外需",
    "鉄鋼": "景気敏感・外需",
    "非鉄金属": "景気敏感・外需",
    "金属製品": "景気敏感・外需",
    "機械": "景気敏感・外需",
    "電気機器": "成長・情報通信",
    "輸送用機器": "景気敏感・外需",
    "精密機器": "景気敏感・外需",
    "その他製品": "成長・情報通信",
    "電気・ガス業": "内需・ディフェンシブ",
    "陸運業": "内需・ディフェンシブ",
    "海運業": "景気敏感・外需",
    "空運業": "景気敏感・外需",
    "倉庫・運輸関連業": "内需・ディフェンシブ",
    "情報・通信業": "成長・情報通信",
    "卸売業": "景気敏感・外需",
    "小売業": "内需・ディフェンシブ",
    "銀行業": "金融・金利敏感",
    "証券、商品先物取引業": "金融・金利敏感",
    "保険業": "金融・金利敏感",
    "その他金融業": "金融・金利敏感",
    "不動産業": "金融・金利敏感",
    "サービス業": "成長・情報通信",
}


def decode_jpx_csv_bytes(data: bytes) -> str:
    """Decode operator-supplied JPX CSV bytes as UTF-8 or CP932."""
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise StockMasterError("JPX CSV must be UTF-8 or CP932")


def stock_master_document_from_jpx_csv(text: str) -> dict[str, Any]:
    """Convert JPX listed-issues CSV text into an H1 stock master document."""
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise StockMasterError("JPX CSV is missing a header row")

    headers = [_normalize_header(name) for name in reader.fieldnames]
    code_key = _require_header(headers, _CODE_HEADERS, "コード")
    name_key = _require_header(headers, _NAME_HEADERS, "銘柄名")
    sector_key = _require_header(headers, _SECTOR_HEADERS, "33業種区分")
    market_key = _optional_header(headers, _MARKET_HEADERS)

    stocks: dict[str, dict[str, str]] = {}
    for row_number, raw_row in enumerate(reader, start=2):
        row = {
            _normalize_header(key): (value or "").strip()
            for key, value in raw_row.items()
            if key is not None
        }
        code_raw = row.get(code_key, "")
        name = row.get(name_key, "")
        sector_raw = row.get(sector_key, "")
        market = row.get(market_key, "") if market_key else ""

        if not code_raw and not name and not sector_raw:
            continue

        code = _listed_code(code_raw)
        if code is None:
            continue
        if not name:
            raise StockMasterError(f"JPX CSV row {row_number}: name is empty")
        if code in stocks:
            raise StockMasterError(f"duplicate stock code: {code}")

        sector, group = _sector_and_group(sector_raw, market, row_number)
        stocks[code] = {"name": name, "sector": sector, "group": group}

    if not stocks:
        raise StockMasterError("JPX CSV produced no four-digit stock codes")

    document: dict[str, Any] = {
        "version": STOCK_MASTER_VERSION,
        "stocks": dict(sorted(stocks.items())),
    }
    parse_stock_master(document)
    return document


def _normalize_header(value: str | None) -> str:
    if value is None:
        return ""
    return value.replace("\ufeff", "").strip()


def _require_header(headers: list[str], aliases: tuple[str, ...], label: str) -> str:
    found = _optional_header(headers, aliases)
    if found is None:
        raise StockMasterError(f"JPX CSV is missing required column: {label}")
    return found


def _optional_header(headers: list[str], aliases: tuple[str, ...]) -> str | None:
    lowered = {alias.casefold(): alias for alias in aliases}
    for header in headers:
        if header in aliases or header.casefold() in lowered:
            return header
    return None


def _listed_code(value: str) -> str | None:
    """Return a four-digit numeric code, or None when H1 cannot load the row."""
    raw = value.strip()
    if raw.isdigit() and 1 <= len(raw) <= 4:
        return normalize_stock_code(raw.zfill(4))
    return normalize_stock_code(raw)


def _sector_and_group(sector_raw: str, market: str, row_number: int) -> tuple[str, str]:
    if _is_etf_market(market):
        return "ETF", "ETF"

    if sector_raw in _PLACEHOLDER_SECTORS:
        if _is_reit_market(market):
            return "不動産業", "金融・金利敏感"
        raise StockMasterError(
            f"JPX CSV row {row_number}: 33業種区分 is missing for a non-ETF row"
        )

    group = SECTOR_TO_GROUP.get(sector_raw)
    if group is None or group not in HEATMAP_GROUPS:
        raise StockMasterError(
            f"JPX CSV row {row_number}: unknown 33業種区分 {sector_raw!r}"
        )
    return sector_raw, group


def _is_etf_market(market: str) -> bool:
    upper = market.upper()
    return "ETF" in upper or "ETN" in upper


def _is_reit_market(market: str) -> bool:
    return "REIT" in market.upper() or "ファンド" in market
