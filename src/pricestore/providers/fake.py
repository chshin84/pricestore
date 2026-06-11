"""In-memory fake provider — lets the app skeleton and the store be developed/tested
without any network or paid key (invest_note2 fake-injection pattern)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .base import Bar, PriceProvider


class FakeProvider:
    """Deterministic synthetic bars. Implements the PriceProvider protocol."""

    name = "fake"

    def __init__(self, base_price: float = 100.0, seed_ts: datetime | None = None):
        self._base = base_price
        # Fixed anchor so tests are deterministic (no wall-clock).
        self._anchor = seed_ts or datetime(2026, 6, 11, 14, 0, tzinfo=timezone.utc)

    def recent_bars(
        self,
        tickers: list[str],
        interval: str = "5m",
        lookback: str = "1d",
    ) -> list[Bar]:
        step = timedelta(minutes=5 if interval == "5m" else 1)
        out: list[Bar] = []
        for ti, ticker in enumerate(tickers):
            for i in range(3):  # 3 synthetic bars per ticker
                px = self._base + ti + i
                ts = self._anchor + step * i
                out.append(
                    Bar(
                        ticker=ticker,
                        ts=ts,
                        interval=interval,
                        open=px,
                        high=px + 0.5,
                        low=px - 0.5,
                        close=px + 0.2,
                        volume=1000 + 10 * i,
                    )
                )
        return out


# Static type check: FakeProvider satisfies the protocol.
_check: PriceProvider = FakeProvider()
