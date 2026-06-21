"""China (CSI 300 / major liquid Chinese stocks) market scanner."""

from __future__ import annotations

from scanner.base import MarketScanner


class ChinaScanner(MarketScanner):
    """Scanner for major liquid Chinese equities (Shanghai/Shenzhen/HK/ADR)."""

    market = "CHINA"
