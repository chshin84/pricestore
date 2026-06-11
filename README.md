# pricestore

Self-contained **price data module** for the `daytrade_assist` project: a
*(provider → DuckDB → access library)* store that **accumulates intraday price
history** as the substrate for focus scoring.

It is a **separate repo**. The `daytrade_assist` app does **not** import this
code — it connects to the DuckDB file only. The DB is the contract.

## The contract

- **Shared DB file:** `D:\projects\_data\prices.duckdb` (override with `PRICESTORE_DB`).
- **App's only v1 dependency:** `recent_prices(tickers)` (read-only).

```python
# Ingest side (this module, the writer):
from pricestore import PriceStore
from pricestore.providers import FakeProvider          # swap for a real adapter

with PriceStore() as store:
    store.ingest(FakeProvider(), ["ASTS", "RKLB", "IONQ"], interval="5m")

# App side (reader — opens the same file read-only):
with PriceStore(read_only=True) as store:
    for p in store.recent_prices(["ASTS", "RKLB"]):
        print(p.ticker, p.close, p.ts)
```

## Scope (YAGNI)

- **Built now (priority 1):** minimal `recent-price → DuckDB` path + `recent_prices` read API.
- **Designed only (later):** RVOL, VWAP, relative strength, and the **vector-ready
  `state_snapshot`** (see `src/pricestore/schema.py` `*_FUTURE` DDL and `docs/findings.md`).

## Status

Local Python is broken on this machine — code is written to be run in Docker
(invest_note2 pattern). See `docs/findings.md` for the provider research, DB
rationale, library API design, and the Tier-A / KR recommendations.

## Layout

```
src/pricestore/
  config.py            # shared DB path (the contract)
  schema.py            # DuckDB DDL: bars (now) + state_snapshot (future)
  store.py             # PriceStore: ingest (write) + recent_prices (read)
  providers/
    base.py            # PriceProvider protocol + Bar (injection boundary)
    fake.py            # FakeProvider (tests / app-skeleton dev, no network)
tests/test_store.py
docs/findings.md
```
