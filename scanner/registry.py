"""Factory / registry mapping markets to their scanner instances."""

from __future__ import annotations

from typing import Dict

from scanner.base import MarketScanner
from scanner.china import ChinaScanner
from scanner.india import IndiaScanner
from scanner.usa import USAScanner

_SCANNERS: Dict[str, MarketScanner] = {
    "INDIA": IndiaScanner(),
    "USA": USAScanner(),
    "CHINA": ChinaScanner(),
}


def get_scanner(market: str) -> MarketScanner:
    """Return the scanner instance for ``market`` (case-insensitive)."""
    market = market.upper()
    if market not in _SCANNERS:
        raise ValueError(f"Unsupported market: {market}")
    return _SCANNERS[market]


def all_scanners() -> Dict[str, MarketScanner]:
    """Return every registered scanner keyed by market."""
    return dict(_SCANNERS)
