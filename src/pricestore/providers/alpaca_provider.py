"""Alpaca Market Data adapter — the recommended US Tier-A provider (see docs/findings.md).

Why Alpaca for the first build:
  * Free tier = real-time IEX feed + generous deep 1-minute history (RVOL substrate).
  * Official Python SDK (alpaca-py). REST snapshot fits the hourly scan cadence.
  * Full US exchange listing => small caps (ASTS/RKLB/IONQ/OKLO/RGTI) are covered.

Caveat baked into the design: the FREE feed is IEX-only (~2-5% of consolidated
volume). RVOL computed from IEX volume is self-consistent (today vs prior days,
both IEX) and directionally usable for a proof-of-concept, but absolute volume is
unrepresentative — upgrade to the SIP feed (Algo Trader Plus) before trusting
absolute volume. This adapter exposes `feed` so the upgrade is a one-line change.

Install:  pip install "pricestore[alpaca]"
Auth:     env vars APCA_API_KEY_ID / APCA_API_SECRET_KEY (paper or live data keys).
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

from .base import Bar, PriceProvider

_INTERVAL_TO_TF = {"1m": (1, "Min"), "5m": (5, "Min"), "1d": (1, "Day")}
_LOOKBACK_DAYS = {"1d": 1, "5d": 5, "30d": 30}


class AlpacaProvider:
    """Implements PriceProvider against alpaca-py StockHistoricalDataClient."""

    name = "alpaca"

    def __init__(self, api_key: str | None = None, secret_key: str | None = None,
                 feed: str = "iex"):
        self.api_key = api_key or os.environ["APCA_API_KEY_ID"]
        self.secret_key = secret_key or os.environ["APCA_API_SECRET_KEY"]
        self.feed = feed  # 'iex' (free) -> 'sip' (paid) is the upgrade switch.

    def recent_bars(
        self,
        tickers: list[str],
        interval: str = "5m",
        lookback: str = "1d",
    ) -> list[Bar]:
        # Imported lazily so the package installs without alpaca-py unless used.
        from alpaca.data.historical import StockHistoricalDataClient
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

        amount, unit = _INTERVAL_TO_TF[interval]
        tf = TimeFrame(amount, TimeFrameUnit[unit])
        # Free IEX historical must end >= 15 min ago; pad the window accordingly.
        end = datetime.now(timezone.utc) - timedelta(minutes=16)
        start = end - timedelta(days=_LOOKBACK_DAYS.get(lookback, 1))

        client = StockHistoricalDataClient(self.api_key, self.secret_key)
        req = StockBarsRequest(
            symbol_or_symbols=tickers, timeframe=tf,
            start=start, end=end, feed=self.feed,
        )
        barset = client.get_stock_bars(req)

        out: list[Bar] = []
        for symbol, bars in barset.data.items():
            for b in bars:
                out.append(
                    Bar(
                        ticker=symbol,
                        ts=b.timestamp.astimezone(timezone.utc),
                        interval=interval,
                        open=float(b.open), high=float(b.high), low=float(b.low),
                        close=float(b.close), volume=int(b.volume),
                    )
                )
        return out


_check: PriceProvider = AlpacaProvider.__new__(AlpacaProvider)  # structural check only
