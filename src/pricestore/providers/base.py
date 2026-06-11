"""Provider injection boundary (invest_note2 pattern).

A Provider only knows how to *fetch* recent bars from some upstream API. It does
NOT touch the DB. The ingest layer (store.ingest) pulls from a Provider and writes
to DuckDB. Swapping Alpaca <-> Tiingo <-> KIS is swapping the injected Provider.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class Bar:
    """One OHLCV bar, provider-normalized. ts is the bar START, UTC-aware."""
    ticker: str
    ts: datetime
    interval: str          # '1m' | '5m' | '1d'
    open: float
    high: float
    low: float
    close: float
    volume: int


@runtime_checkable
class PriceProvider(Protocol):
    """What every concrete adapter must implement.

    name: short key stored in bars.provider (e.g. 'alpaca', 'tiingo', 'fake').
    """

    name: str

    def recent_bars(
        self,
        tickers: list[str],
        interval: str = "5m",
        lookback: str = "1d",
    ) -> list[Bar]:
        """Return recent bars for each ticker. Near-real-time REST snapshot is fine
        (hourly scan cadence tolerates minutes of delay — see price-data-research)."""
        ...
