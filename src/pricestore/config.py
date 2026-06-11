"""Shared configuration — the DB path is the *contract* between pricestore and the daytrade_assist app.

The app does NOT import pricestore code; it only opens this DuckDB file read-only.
Override the path with the PRICESTORE_DB env var (e.g. in CI/Docker or tests).
"""
from __future__ import annotations

import os
from pathlib import Path

# Default shared location (per design decision). Both the ingest module (writer)
# and the daytrade_assist app (reader) agree on this single file.
DEFAULT_DB_PATH = Path(r"D:\projects\_data\prices.duckdb")


def db_path() -> Path:
    """Resolve the shared DuckDB path, honoring the PRICESTORE_DB override."""
    override = os.environ.get("PRICESTORE_DB")
    return Path(override) if override else DEFAULT_DB_PATH
