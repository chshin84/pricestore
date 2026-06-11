"""PriceStore — the DB contract between the ingest module and the daytrade_assist app.

Two responsibilities, deliberately on one class but conceptually split:
  * WRITE side (ingest module): `ingest(provider, tickers)` pulls bars and upserts.
  * READ side (the app): `recent_prices(tickers)` — the app's ONLY v1 dependency.

The app should construct PriceStore(read_only=True) and call recent_prices only.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from .config import db_path
from .providers.base import PriceProvider
from .schema import init_db


@dataclass(frozen=True)
class RecentPrice:
    ticker: str
    ts: datetime
    close: float
    volume: int
    interval: str
    provider: str


class PriceStore:
    def __init__(self, path: Path | str | None = None, read_only: bool = False):
        self.path = Path(path) if path else db_path()
        if not read_only:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(self.path), read_only=read_only)
        if not read_only:
            init_db(self.con)

    # --- WRITE side (ingest module) -----------------------------------------
    def ingest(
        self,
        provider: PriceProvider,
        tickers: list[str],
        interval: str = "5m",
        lookback: str = "1d",
    ) -> int:
        """Pull recent bars from the injected provider and upsert into DuckDB.
        Returns the number of rows written. Idempotent on (ticker, ts, interval)."""
        bars = provider.recent_bars(tickers, interval=interval, lookback=lookback)
        if not bars:
            return 0
        now = datetime.now(timezone.utc)
        rows = [
            (b.ticker, b.ts, b.interval, b.open, b.high, b.low, b.close,
             b.volume, provider.name, now)
            for b in bars
        ]
        # INSERT OR REPLACE = upsert on the primary key (re-pulling a bar overwrites it).
        self.con.executemany(
            """INSERT OR REPLACE INTO bars
               (ticker, ts, interval, open, high, low, close, volume, provider, ingested_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
        return len(rows)

    # --- READ side (the app — v1 contract) ----------------------------------
    def recent_prices(
        self, tickers: list[str], interval: str = "5m"
    ) -> list[RecentPrice]:
        """Latest bar per ticker. This is the app's single v1 data dependency."""
        if not tickers:
            return []
        placeholders = ", ".join("?" for _ in tickers)
        sql = f"""
            SELECT ticker, ts, close, volume, interval, provider
            FROM (
                SELECT *, row_number() OVER (
                    PARTITION BY ticker ORDER BY ts DESC
                ) AS rn
                FROM bars
                WHERE interval = ? AND ticker IN ({placeholders})
            )
            WHERE rn = 1
            ORDER BY ticker
        """
        rows = self.con.execute(sql, [interval, *tickers]).fetchall()
        return [
            RecentPrice(ticker=r[0], ts=r[1], close=r[2], volume=r[3],
                        interval=r[4], provider=r[5])
            for r in rows
        ]

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> "PriceStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
