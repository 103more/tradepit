"""Parse Rakuten MarketSpeed realized P&L CSV into settlement commands."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date

from tradepit.core.settlement_command import (
    SettlementCommand,
    SettlementCommandError,
    make_settlement_command,
)

CSV_IMPORT_ID_PREFIX = "csv-rakuten:"
MAX_CSV_BYTES = 1_048_576

REQUIRED_HEADERS = (
    "約定日",
    "コード/ティッカー",
    "取引",
    "実現損益(円)",
    "実現損益(ドル/その他外貨)",
    "CFD口座",
)

_ACTION_BY_TRADE = {
    "売埋": "buy",
    "買埋": "sell",
}
_SYMBOL_RE = re.compile(r"^[0-9]{4}$")
_PLACEHOLDERS = frozenset({"", "-", "－", "―"})
_DATE_RE = re.compile(r"^([0-9]{4})[/-]([0-9]{2})[/-]([0-9]{2})$")


class RakutenCsvError(ValueError):
    """Raised when the CSV cannot be imported as a whole."""


@dataclass(frozen=True, slots=True)
class RakutenCsvTrade:
    """One accepted CSV row mapped onto a settlement session."""

    session_date: str
    command: SettlementCommand


@dataclass(frozen=True, slots=True)
class RakutenCsvParseResult:
    """Accepted trades plus the number of skipped rows."""

    trades: tuple[RakutenCsvTrade, ...]
    skipped_count: int


def decode_rakuten_csv_bytes(data: bytes) -> str:
    """Decode MarketSpeed CSV bytes as UTF-8 (BOM allowed) or CP932."""
    if len(data) > MAX_CSV_BYTES:
        raise RakutenCsvError("CSV exceeds the 1 MiB upload limit")
    for encoding in ("utf-8-sig", "cp932"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise RakutenCsvError("CSV must be UTF-8 or CP932")


def parse_rakuten_realized_pnl_csv(
    text: str,
    *,
    author: str,
) -> RakutenCsvParseResult:
    """Map a realized-P&L CSV to settlement commands for the streamer."""
    if not isinstance(author, str) or not author.strip():
        raise RakutenCsvError("author must be a non-empty string")
    operator = author.strip()

    try:
        reader = csv.DictReader(io.StringIO(text))
        if reader.fieldnames is None:
            raise RakutenCsvError("CSV is missing a header row")

        headers = [_normalize_header(name) for name in reader.fieldnames]
        reader.fieldnames = headers
        missing = [name for name in REQUIRED_HEADERS if name not in headers]
        if missing:
            raise RakutenCsvError(f"CSV is missing required column: {missing[0]}")

        trades: list[RakutenCsvTrade] = []
        skipped = 0
        row_number = 1
        saw_data = False
        for raw in reader:
            row_number += 1
            if _row_is_empty(raw):
                continue
            saw_data = True
            mapped = _map_row(raw, row_number=row_number, author=operator)
            if mapped is None:
                skipped += 1
                continue
            trades.append(mapped)
    except csv.Error as exc:
        raise RakutenCsvError("CSV could not be parsed") from exc

    if not saw_data:
        raise RakutenCsvError("CSV has no data rows")

    return RakutenCsvParseResult(trades=tuple(trades), skipped_count=skipped)


def parse_rakuten_realized_pnl_csv_bytes(
    data: bytes,
    *,
    author: str,
) -> RakutenCsvParseResult:
    """Decode and parse MarketSpeed realized-P&L CSV bytes."""
    return parse_rakuten_realized_pnl_csv(
        decode_rakuten_csv_bytes(data),
        author=author,
    )


def is_csv_import_command_id(command_id: str) -> bool:
    """True when ``command_id`` belongs to a Rakuten CSV import."""
    return command_id.casefold().startswith(CSV_IMPORT_ID_PREFIX)


def _normalize_header(name: str | None) -> str:
    if name is None:
        return ""
    return name.replace("\ufeff", "").strip()


def _row_is_empty(raw: dict[str, str | None]) -> bool:
    return all(not _cell(raw, key) for key in raw)


def _cell(raw: dict[str, str | None], key: str) -> str:
    value = raw.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise RakutenCsvError("CSV cells must be strings")
    return value.strip()


def _is_placeholder(value: str) -> bool:
    return value in _PLACEHOLDERS


def _map_row(
    raw: dict[str, str | None],
    *,
    row_number: int,
    author: str,
) -> RakutenCsvTrade | None:
    symbol = _cell(raw, "コード/ティッカー")
    yen_pnl = _cell(raw, "実現損益(円)")
    fx_pnl = _cell(raw, "実現損益(ドル/その他外貨)")
    cfd_account = _cell(raw, "CFD口座")
    trade = _cell(raw, "取引")
    trade_date = _cell(raw, "約定日")

    if not _SYMBOL_RE.match(symbol):
        return None
    if _is_placeholder(yen_pnl):
        return None
    if not _is_placeholder(fx_pnl):
        return None
    if not _is_placeholder(cfd_account):
        return None

    action = _ACTION_BY_TRADE.get(trade)
    if action is None:
        raise RakutenCsvError(f"CSV row {row_number}: 取引 must be 売埋 or 買埋")

    session_date = _parse_trade_date(trade_date, row_number=row_number)
    pnl = _parse_yen_pnl(yen_pnl, row_number=row_number)
    command_id = f"{CSV_IMPORT_ID_PREFIX}{session_date}:{row_number}"
    try:
        command = make_settlement_command(
            action,
            author=author,
            symbol=symbol,
            pnl=pnl,
            command_id=command_id,
            timestamp=f"{session_date}T00:00:00Z",
        )
    except SettlementCommandError as exc:
        raise RakutenCsvError(f"CSV row {row_number}: {exc}") from exc
    return RakutenCsvTrade(session_date=session_date, command=command)


def _parse_trade_date(value: str, *, row_number: int) -> str:
    match = _DATE_RE.fullmatch(value)
    if match is None:
        raise RakutenCsvError(f"CSV row {row_number}: 約定日 must be a calendar date")
    year, month, day = (int(part) for part in match.groups())
    try:
        parsed = date(year, month, day)
    except ValueError as exc:
        raise RakutenCsvError(
            f"CSV row {row_number}: 約定日 must be a calendar date"
        ) from exc
    return parsed.isoformat()


def _parse_yen_pnl(value: str, *, row_number: int) -> int:
    cleaned = value.replace(",", "").replace("，", "").replace("\uff0b", "+")
    if cleaned.startswith("+"):
        cleaned = cleaned[1:]
    if not cleaned:
        raise RakutenCsvError(f"CSV row {row_number}: 実現損益(円) must be an integer")
    try:
        return int(cleaned, 10)
    except ValueError as exc:
        raise RakutenCsvError(
            f"CSV row {row_number}: 実現損益(円) must be an integer"
        ) from exc
