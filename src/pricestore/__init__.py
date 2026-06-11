"""pricestore — self-contained price data module (provider + DuckDB + library).

The daytrade_assist app depends ONLY on the DuckDB file (the contract), via
`recent_prices`. It never imports a provider.
"""
from .config import DEFAULT_DB_PATH, db_path
from .store import PriceStore, RecentPrice

__all__ = ["PriceStore", "RecentPrice", "db_path", "DEFAULT_DB_PATH"]
__version__ = "0.1.0"
