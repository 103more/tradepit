"""In-memory settlement aggregation for the sector heatmap (H3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from tradepit.core.settlement_command import SettlementCommand
from tradepit.core.stock_master import StockMaster, normalize_stock_code

UNKNOWN_SECTOR = "不明"
DEFAULT_UNKNOWN_GROUP = "内需・ディフェンシブ"


class HeatmapAggregationError(ValueError):
    """Raised when a settlement command cannot be applied to the aggregator."""


@dataclass(frozen=True, slots=True)
class RollupTotals:
    """Cumulative realized P&L and trade count for one aggregation bucket."""

    total_pnl: int
    trade_count: int

    def to_dict(self) -> dict[str, int]:
        return {"total_pnl": self.total_pnl, "trade_count": self.trade_count}


@dataclass(frozen=True, slots=True)
class GroupRollup:
    """Totals for one of the five heatmap groups."""

    group: str
    total_pnl: int
    trade_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "group": self.group,
            "total_pnl": self.total_pnl,
            "trade_count": self.trade_count,
        }


@dataclass(frozen=True, slots=True)
class SectorRollup:
    """Totals for a TSE sector (scoped under a heatmap group)."""

    group: str
    sector: str
    total_pnl: int
    trade_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "group": self.group,
            "sector": self.sector,
            "total_pnl": self.total_pnl,
            "trade_count": self.trade_count,
        }


@dataclass(frozen=True, slots=True)
class SymbolRollup:
    """Totals for one four-digit security code."""

    code: str
    name: str
    sector: str
    group: str
    total_pnl: int
    trade_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "sector": self.sector,
            "group": self.group,
            "total_pnl": self.total_pnl,
            "trade_count": self.trade_count,
        }


@dataclass(frozen=True, slots=True)
class TickerEntry:
    """One recent buy/sell line for the overlay ticker."""

    command_id: str
    timestamp: str
    author: str
    action: str
    symbol: str
    name: str
    pnl: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "command_id": self.command_id,
            "timestamp": self.timestamp,
            "author": self.author,
            "action": self.action,
            "symbol": self.symbol,
            "name": self.name,
            "pnl": self.pnl,
        }


@dataclass(frozen=True, slots=True)
class HeatmapSnapshot:
    """Read model for API and overlay consumers."""

    grand_total_pnl: int
    grand_trade_count: int
    groups: tuple[GroupRollup, ...]
    sectors: tuple[SectorRollup, ...]
    symbols: tuple[SymbolRollup, ...]
    recent_ticker: tuple[TickerEntry, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "grand_total_pnl": self.grand_total_pnl,
            "grand_trade_count": self.grand_trade_count,
            "groups": [item.to_dict() for item in self.groups],
            "sectors": [item.to_dict() for item in self.sectors],
            "symbols": [item.to_dict() for item in self.symbols],
            "recent_ticker": [item.to_dict() for item in self.recent_ticker],
        }


@dataclass(slots=True)
class _MutableTotals:
    total_pnl: int = 0
    trade_count: int = 0

    def add(self, pnl: int) -> None:
        self.total_pnl += pnl
        self.trade_count += 1

    def subtract(self, pnl: int) -> None:
        self.total_pnl -= pnl
        self.trade_count -= 1


@dataclass(slots=True)
class _AppliedTrade:
    command: SettlementCommand
    symbol: str
    name: str
    sector: str
    group: str
    pnl: int
    active: bool = True


def resolve_symbol_metadata(
    stock_master: StockMaster, symbol: str
) -> tuple[str, str, str, str]:
    """Return (normalized_code, display_name, sector, group) for aggregation."""
    normalized = normalize_stock_code(symbol)
    if normalized is None:
        raise HeatmapAggregationError("symbol must be a four-digit code")

    entry = stock_master.lookup(normalized)
    if entry is not None:
        return entry.code, entry.name, entry.sector, entry.group

    return (
        normalized,
        f"銘柄({normalized})",
        UNKNOWN_SECTOR,
        DEFAULT_UNKNOWN_GROUP,
    )


class HeatmapAggregator:
    """Applies settlement.command events and maintains three-level rollups."""

    def __init__(
        self,
        stock_master: StockMaster,
        *,
        ticker_limit: int = 50,
    ) -> None:
        if ticker_limit < 1:
            raise ValueError("ticker_limit must be at least 1")
        self._stock_master = stock_master
        self._ticker_limit = ticker_limit
        self._grand = _MutableTotals()
        self._groups: dict[str, _MutableTotals] = {}
        self._sectors: dict[tuple[str, str], _MutableTotals] = {}
        self._symbols: dict[str, SymbolRollup] = {}
        self._symbol_meta: dict[str, tuple[str, str, str]] = {}
        self._ticker: list[TickerEntry] = []
        self._trades: list[_AppliedTrade] = []
        self._applied_command_ids: set[str] = set()

    def has_applied(self, command_id: str) -> bool:
        """Return True when ``command_id`` was already applied this session."""
        return command_id in self._applied_command_ids

    def apply(self, command: SettlementCommand) -> None:
        """Apply one validated settlement.command (buy, sell, or undo)."""
        if command.id in self._applied_command_ids:
            return

        if command.action == "undo":
            self._apply_undo(command)
            self._applied_command_ids.add(command.id)
            return

        if command.action in {"buy", "sell"}:
            self._apply_trade(command)
            self._applied_command_ids.add(command.id)
            return

        raise HeatmapAggregationError(f"unsupported action: {command.action!r}")

    def snapshot(self) -> HeatmapSnapshot:
        """Return the current aggregation read model."""
        groups = tuple(
            GroupRollup(
                group=name,
                total_pnl=totals.total_pnl,
                trade_count=totals.trade_count,
            )
            for name, totals in sorted(self._groups.items())
        )
        sectors = tuple(
            SectorRollup(
                group=group,
                sector=sector,
                total_pnl=totals.total_pnl,
                trade_count=totals.trade_count,
            )
            for (group, sector), totals in sorted(self._sectors.items())
        )
        symbols = tuple(
            SymbolRollup(
                code=item.code,
                name=item.name,
                sector=item.sector,
                group=item.group,
                total_pnl=item.total_pnl,
                trade_count=item.trade_count,
            )
            for item in sorted(self._symbols.values(), key=lambda row: row.code)
        )
        return HeatmapSnapshot(
            grand_total_pnl=self._grand.total_pnl,
            grand_trade_count=self._grand.trade_count,
            groups=groups,
            sectors=sectors,
            symbols=symbols,
            recent_ticker=tuple(self._ticker),
        )

    def _apply_trade(self, command: SettlementCommand) -> None:
        assert command.pnl is not None
        code, name, sector, group = resolve_symbol_metadata(
            self._stock_master, command.symbol
        )
        pnl = command.pnl

        self._grand.add(pnl)
        self._bucket(self._groups, group).add(pnl)
        self._bucket(self._sectors, (group, sector)).add(pnl)

        existing = self._symbols.get(code)
        if existing is None:
            self._symbol_meta[code] = (name, sector, group)
            self._symbols[code] = SymbolRollup(
                code=code,
                name=name,
                sector=sector,
                group=group,
                total_pnl=pnl,
                trade_count=1,
            )
        else:
            meta_name, meta_sector, meta_group = self._symbol_meta[code]
            self._symbols[code] = SymbolRollup(
                code=code,
                name=meta_name,
                sector=meta_sector,
                group=meta_group,
                total_pnl=existing.total_pnl + pnl,
                trade_count=existing.trade_count + 1,
            )

        ticker_row = TickerEntry(
            command_id=command.id,
            timestamp=command.timestamp,
            author=command.author,
            action=command.action,
            symbol=code,
            name=name,
            pnl=pnl,
        )
        self._ticker.insert(0, ticker_row)
        if len(self._ticker) > self._ticker_limit:
            del self._ticker[self._ticker_limit :]

        self._trades.append(
            _AppliedTrade(
                command=command,
                symbol=code,
                name=name,
                sector=sector,
                group=group,
                pnl=pnl,
            )
        )

    def _apply_undo(self, command: SettlementCommand) -> None:
        target: _AppliedTrade | None = None
        for trade in reversed(self._trades):
            if not trade.active:
                continue
            if trade.command.author != command.author:
                continue
            target = trade
            break

        if target is None:
            raise HeatmapAggregationError("no settlement to undo for this author")

        target.active = False
        pnl = target.pnl
        group = target.group
        sector = target.sector
        code = target.symbol

        self._grand.subtract(pnl)
        self._bucket(self._groups, group).subtract(pnl)
        self._bucket(self._sectors, (group, sector)).subtract(pnl)

        existing = self._symbols[code]
        new_count = existing.trade_count - 1
        new_pnl = existing.total_pnl - pnl
        meta_name, meta_sector, meta_group = self._symbol_meta[code]
        if new_count <= 0:
            del self._symbols[code]
            del self._symbol_meta[code]
        else:
            self._symbols[code] = SymbolRollup(
                code=code,
                name=meta_name,
                sector=meta_sector,
                group=meta_group,
                total_pnl=new_pnl,
                trade_count=new_count,
            )

        self._ticker = [
            row for row in self._ticker if row.command_id != target.command.id
        ]

    @staticmethod
    def _bucket[T](mapping: dict[T, _MutableTotals], key: T) -> _MutableTotals:
        totals = mapping.get(key)
        if totals is None:
            totals = _MutableTotals()
            mapping[key] = totals
        return totals
