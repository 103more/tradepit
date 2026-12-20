"""Persistence port for the current-session settlement command log (H4/H12)."""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

from tradepit.core.rakuten_realized_pnl_csv import CSV_IMPORT_ID_PREFIX
from tradepit.core.settlement_command import (
    SettlementCommand,
    settlement_command_from_dict,
)
from tradepit.core.settlement_session import (
    DEFAULT_SESSION_TZ,
    parse_session_date,
    resolve_session_timezone,
    session_date_for,
)

logger = logging.getLogger("tradepit.api")

DEFAULT_SETTLEMENT_DB_PATH = "var/settlement/session.sqlite"

SessionClock = Callable[[], str]

_CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS settlement_log (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    session_date TEXT NOT NULL,
    command_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE (session_date, command_id)
);
CREATE INDEX IF NOT EXISTS idx_settlement_log_session_seq
    ON settlement_log (session_date, seq);
"""


class SettlementStoreError(RuntimeError):
    """Raised when the settlement log store cannot complete an operation."""


class SettlementLogStore(ABC):
    """Replaceable port: append and replay settlement.command for one session day."""

    @property
    @abstractmethod
    def session_date(self) -> str:
        """ISO calendar date (YYYY-MM-DD) for the active session bucket."""

    @abstractmethod
    def append(self, command: SettlementCommand) -> bool:
        """Persist one command. Returns False when ``command.id`` was already stored."""

    def replace_csv_import_commands(
        self,
        items: list[tuple[str, SettlementCommand]],
    ) -> None:
        """Replace CSV-import rows with ``items`` of ``(session_date, command)``."""
        raise SettlementStoreError("this store cannot replace CSV import commands")

    def list_csv_import_commands(self) -> list[tuple[str, SettlementCommand]]:
        """Return stored CSV-import commands as ``(session_date, command)``."""
        raise SettlementStoreError("this store cannot list CSV import commands")

    @abstractmethod
    def list_records(self) -> list[dict[str, Any]]:
        """Return stored command dicts for the current session in apply order."""

    def list_records_for(self, session_date: str) -> list[dict[str, Any]]:
        """Return stored command dicts for ``session_date`` in apply order."""
        if session_date != self.session_date:
            raise SettlementStoreError(
                "this store can only list the active session date"
            )
        return self.list_records()

    def iter_commands(self) -> Iterator[SettlementCommand]:
        """Replay validated commands for the current session in apply order."""
        yield from self.iter_commands_for(self.session_date)

    def iter_commands_for(self, session_date: str) -> Iterator[SettlementCommand]:
        """Replay validated commands for ``session_date`` in apply order."""
        for record in self.list_records_for(session_date):
            yield settlement_command_from_dict(record)

    def clock_session_date(self) -> str:
        """Return the session date this store should be on."""
        return self.session_date

    def commit_session_date(self, session_date: str) -> None:
        """Set the active session date after a successful replay."""
        if session_date != self.session_date:
            raise SettlementStoreError("cannot commit a different session date")

    def ensure_current_session(self) -> bool:
        """Advance to the clock's session date when this store follows the clock.

        Returns True when the active ``session_date`` changed.
        Store-only callers may use this. HTTP sync commits only after replay.
        """
        return False

    @abstractmethod
    def close(self) -> None:
        """Release resources (idempotent)."""


def current_settlement_session_date(
    tz_name: str = DEFAULT_SESSION_TZ,
    *,
    now: datetime | None = None,
) -> str:
    """Return today's session key in the given IANA timezone."""
    tz = resolve_session_timezone(tz_name)
    instant = datetime.now(tz) if now is None else now
    return session_date_for(instant, tz_name)


def resolve_settlement_db_path(path: str) -> Path:
    """Normalize and ensure parent directories exist for the SQLite file."""
    resolved = Path(path).expanduser()
    if not resolved.is_absolute():
        resolved = Path.cwd() / resolved
    resolved.parent.mkdir(parents=True, exist_ok=True)
    return resolved


class SqliteSettlementLogStore(SettlementLogStore):
    """SQLite-backed settlement log for a single session day."""

    def __init__(
        self,
        db_path: Path | str,
        *,
        session_date: str | None = None,
        session_tz: str = DEFAULT_SESSION_TZ,
        clock: SessionClock | None = None,
    ) -> None:
        self._session_tz = session_tz
        self._clock = clock
        self._follow_clock = clock is not None or session_date is None
        if session_date is not None:
            self._session_date = parse_session_date(session_date)
        elif clock is not None:
            self._session_date = parse_session_date(clock())
        else:
            self._session_date = current_settlement_session_date(session_tz)
        self._db_path = (
            db_path
            if isinstance(db_path, Path)
            else resolve_settlement_db_path(str(db_path))
        )
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL;")
        with self._conn:
            self._conn.executescript(_CREATE_TABLE_SQL)
        logger.debug(
            "opened settlement store path=%s session_date=%s",
            self._db_path,
            self._session_date,
        )

    @property
    def session_date(self) -> str:
        return self._session_date

    @property
    def db_path(self) -> Path:
        return self._db_path

    def _clock_session_date(self) -> str:
        if self._clock is not None:
            return parse_session_date(self._clock())
        return current_settlement_session_date(self._session_tz)

    def clock_session_date(self) -> str:
        if not self._follow_clock:
            return self._session_date
        return self._clock_session_date()

    def commit_session_date(self, session_date: str) -> None:
        target = parse_session_date(session_date)
        with self._lock:
            previous = self._session_date
            self._session_date = target
        if previous != target:
            logger.info(
                "settlement session rollover from=%s to=%s",
                previous,
                target,
            )

    def ensure_current_session(self) -> bool:
        if not self._follow_clock:
            return False
        current = self._clock_session_date()
        if current == self._session_date:
            return False
        self.commit_session_date(current)
        return True

    def append(self, command: SettlementCommand) -> bool:
        payload = json.dumps(
            command.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        with self._lock:
            try:
                with self._conn:
                    cursor = self._conn.execute(
                        """
                        INSERT INTO settlement_log (session_date, command_id, payload)
                        VALUES (?, ?, ?)
                        """,
                        (self._session_date, command.id, payload),
                    )
            except sqlite3.IntegrityError:
                return False
            return cursor.rowcount == 1

    def replace_csv_import_commands(
        self,
        items: list[tuple[str, SettlementCommand]],
    ) -> None:
        """Delete previous CSV-import rows and insert ``items`` in one transaction."""
        prepared: list[tuple[str, str, str]] = []
        for session_date, command in items:
            target = parse_session_date(session_date)
            payload = json.dumps(
                command.to_dict(),
                ensure_ascii=False,
                separators=(",", ":"),
            )
            prepared.append((target, command.id, payload))
        prefix_len = len(CSV_IMPORT_ID_PREFIX)
        with self._lock:
            try:
                with self._conn:
                    self._conn.execute(
                        """
                        DELETE FROM settlement_log
                        WHERE substr(command_id, 1, ?) = ?
                        """,
                        (prefix_len, CSV_IMPORT_ID_PREFIX),
                    )
                    self._conn.executemany(
                        """
                        INSERT INTO settlement_log (session_date, command_id, payload)
                        VALUES (?, ?, ?)
                        """,
                        prepared,
                    )
            except sqlite3.Error as exc:
                raise SettlementStoreError(
                    "failed to replace CSV import commands"
                ) from exc

    def list_csv_import_commands(self) -> list[tuple[str, SettlementCommand]]:
        prefix_len = len(CSV_IMPORT_ID_PREFIX)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT session_date, payload FROM settlement_log
                WHERE substr(command_id, 1, ?) = ?
                ORDER BY seq ASC
                """,
                (prefix_len, CSV_IMPORT_ID_PREFIX),
            ).fetchall()
        items: list[tuple[str, SettlementCommand]] = []
        for session_date, raw in rows:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise SettlementStoreError(
                    "stored settlement payload must be an object"
                )
            items.append((str(session_date), settlement_command_from_dict(data)))
        return items

    def list_records(self) -> list[dict[str, Any]]:
        return self.list_records_for(self._session_date)

    def list_records_for(self, session_date: str) -> list[dict[str, Any]]:
        target = parse_session_date(session_date)
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT payload FROM settlement_log
                WHERE session_date = ?
                ORDER BY seq ASC
                """,
                (target,),
            ).fetchall()
        records: list[dict[str, Any]] = []
        for (raw,) in rows:
            data = json.loads(raw)
            if not isinstance(data, dict):
                raise SettlementStoreError(
                    "stored settlement payload must be an object"
                )
            records.append(data)
        return records

    def close(self) -> None:
        with self._lock:
            self._conn.close()


def open_sqlite_settlement_store(
    db_path: str,
    *,
    session_date: str | None = None,
    session_tz: str = DEFAULT_SESSION_TZ,
    clock: SessionClock | None = None,
) -> SqliteSettlementLogStore:
    """Open (or create) the SQLite settlement log at ``db_path``."""
    resolved = resolve_settlement_db_path(db_path)
    return SqliteSettlementLogStore(
        resolved,
        session_date=session_date,
        session_tz=session_tz,
        clock=clock,
    )
