"""Load the scan universe (curated CSV + user watchlist) per market."""

from __future__ import annotations

import csv
from typing import Dict, List

from config.logging_config import get_logger
from config.settings import UNIVERSE_FILES

logger = get_logger("scanner.universe")


def load_csv_universe(market: str) -> List[Dict[str, str]]:
    """Return [{symbol, name}, ...] from the curated CSV for ``market``."""
    market = market.upper()
    path = UNIVERSE_FILES.get(market)
    if path is None:
        raise ValueError(f"Unknown market: {market}")
    if not path.exists():
        logger.warning("Universe file missing for %s: %s", market, path)
        return []

    rows: List[Dict[str, str]] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            symbol = (row.get("symbol") or "").strip()
            if not symbol:
                continue
            rows.append({"symbol": symbol, "name": (row.get("name") or symbol).strip()})
    logger.debug("Loaded %d symbols for %s", len(rows), market)
    return rows


def load_symbols(market: str) -> List[str]:
    """Return just the ticker symbols for ``market``."""
    return [r["symbol"] for r in load_csv_universe(market)]
