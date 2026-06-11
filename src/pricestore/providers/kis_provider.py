"""KIS (한국투자증권) adapter — KR market path. DESIGN STUB, not implemented (YAGNI).

Research conclusion (docs/findings.md): US intraday providers (Polygon/Alpaca/
Databento) are US-only, and Twelve Data / EODHD list KOSPI/KOSDAQ but serve only
EOD for Korea — unusable for intraday focus scoring. Therefore KR needs a dedicated
brokerage adapter. KIS Open API is the pick: official KOSPI/KOSDAQ support
(e.g. 000660 SK Hynix), official Python REST/WebSocket samples, free with an account.

This stub proves the pluggable boundary: when KR is needed, implement `recent_bars`
here using the KIS 국내주식 시세 (domestic-stock quote) endpoints — the rest of the
module (PriceStore, schema, app contract) is unchanged. Tickers carry a market
suffix ('000660.KS') so the store stays provider-agnostic.

Refs: github.com/koreainvestment/open-trading-api ; unofficial wrapper github.com/Soju06/python-kis
"""
from __future__ import annotations

from .base import Bar, PriceProvider


class KISProvider:
    """Korea Investment & Securities adapter. Intentionally unimplemented for v1."""

    name = "kis"

    def __init__(self, app_key: str | None = None, app_secret: str | None = None):
        self.app_key = app_key
        self.app_secret = app_secret

    def recent_bars(
        self,
        tickers: list[str],
        interval: str = "5m",
        lookback: str = "1d",
    ) -> list[Bar]:
        raise NotImplementedError(
            "KIS adapter is a designed-but-deferred KR path (YAGNI). "
            "Implement against KIS 국내주식 시세 endpoints when KR coverage is needed; "
            "see docs/findings.md §3 (KR path)."
        )


_check: PriceProvider = KISProvider()  # structural check: satisfies the protocol
