"""Store tests using the FakeProvider — no network, no paid key, no Windows DB path.

Run (in Docker, since local Python is broken):
    pip install -e .[dev] && pytest
"""
from __future__ import annotations

from pricestore.providers.fake import FakeProvider
from pricestore.store import PriceStore


def make_store(tmp_path):
    # In-repo temp DB, never the shared D:\projects\_data path.
    return PriceStore(path=tmp_path / "test.duckdb")


def test_ingest_then_recent_prices(tmp_path):
    store = make_store(tmp_path)
    n = store.ingest(FakeProvider(), ["ASTS", "RKLB"], interval="5m")
    assert n == 6  # 2 tickers * 3 bars

    recent = store.recent_prices(["ASTS", "RKLB"], interval="5m")
    assert {r.ticker for r in recent} == {"ASTS", "RKLB"}
    # recent_prices returns the LATEST bar per ticker (3rd synthetic bar).
    asts = next(r for r in recent if r.ticker == "ASTS")
    assert asts.provider == "fake"
    assert asts.interval == "5m"
    store.close()


def test_ingest_is_idempotent(tmp_path):
    store = make_store(tmp_path)
    store.ingest(FakeProvider(), ["IONQ"], interval="5m")
    store.ingest(FakeProvider(), ["IONQ"], interval="5m")  # re-pull same bars
    # Upsert on PK => still one latest row, no duplicates.
    rows = store.con.execute("SELECT count(*) FROM bars WHERE ticker='IONQ'").fetchone()
    assert rows[0] == 3
    store.close()


def test_recent_prices_empty(tmp_path):
    store = make_store(tmp_path)
    assert store.recent_prices([]) == []
    assert store.recent_prices(["NOPE"]) == []
    store.close()
