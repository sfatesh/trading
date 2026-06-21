"""USA (S&P 500) market scanner."""

from __future__ import annotations

from scanner.base import MarketScanner


class USAScanner(MarketScanner):
    """Scanner for US-listed equities."""

    market = "USA"
