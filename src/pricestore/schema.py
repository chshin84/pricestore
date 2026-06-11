"""DuckDB schema for the price store.

Design split:
  * **Priority-1 (built now):** `bars` — OHLCV time series. This alone backs the
    app's only v1 dependency, `recent_prices(tickers)`.
  * **Future (designed, NOT created yet — YAGNI):** `state_snapshot` for the
    vector-ready "moment state" used later by RETRIEVE_ANALOGUES. The DDL is kept
    here as a string so the shape is committed, but `init_db` does not run it.

Everything is timestamped + ticker-keyed so embeddings can be slotted in later
without a redesign (brainstorming-notes: vector-ready schema).
"""
from __future__ import annotations

# --- Priority 1: the only table the first slice needs ------------------------
BARS_DDL = """
CREATE TABLE IF NOT EXISTS bars (
    ticker       VARCHAR     NOT NULL,
    ts           TIMESTAMPTZ NOT NULL,   -- bar START time, normalized to UTC
    interval     VARCHAR     NOT NULL,   -- '1m' | '5m' | '1d'
    open         DOUBLE,
    high         DOUBLE,
    low          DOUBLE,
    close        DOUBLE,
    volume       BIGINT,
    provider     VARCHAR,                -- which adapter produced this row
    ingested_at  TIMESTAMPTZ NOT NULL,   -- when we wrote it (latency / audit)
    PRIMARY KEY (ticker, ts, interval)
);
"""

# DuckDB has no secondary indexes on PK columns by need here; the PK ART index
# on (ticker, ts, interval) already serves recent_prices / window scans.

# --- Future extension (design only — do NOT create in init_db) ---------------
# Vector-ready "moment state" snapshot. Accumulate now (text/features), bolt an
# embedding column on later: ALTER TABLE state_snapshot ADD COLUMN embedding ...
STATE_SNAPSHOT_DDL_FUTURE = """
CREATE TABLE IF NOT EXISTS state_snapshot (
    ticker     VARCHAR     NOT NULL,
    t          TIMESTAMPTZ NOT NULL,     -- snapshot instant (aligned to scan cadence)
    -- deterministic features computed once and shared with the persona panel:
    last       DOUBLE,                   -- current price
    prev_close DOUBLE,
    change_pct DOUBLE,
    vwap       DOUBLE,
    rvol       DOUBLE,                    -- vol vs same-time-of-day prior days
    range_hi   DOUBLE,
    range_lo   DOUBLE,
    rel_strength DOUBLE,                  -- vs sector/index
    features   JSON,                      -- open-ended extra features
    -- embedding vector(N)  <- added later for similarity search (RETRIEVE_ANALOGUES)
    PRIMARY KEY (ticker, t)
);
"""


def init_db(con) -> None:
    """Create the priority-1 schema. Idempotent. `con` is a duckdb connection."""
    con.execute(BARS_DDL)
