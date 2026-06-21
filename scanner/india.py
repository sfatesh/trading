"""India (Nifty) market scanner."""

from __future__ import annotations

from scanner.base import MarketScanner


class IndiaScanner(MarketScanner):
    """Scanner for NSE-listed Indian equities (yfinance ``.NS`` suffix)."""

    market = "INDIA"
