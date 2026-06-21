"""Determine whether a market is currently open (local exchange time)."""

from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

from config.settings import MARKET_HOURS


def is_market_open(market: str, now: datetime | None = None) -> bool:
    """Return True if ``market`` is open at ``now`` (Mon-Fri, within hours).

    Note: public holidays are not modelled; this is a best-effort gate for
    live alerts. yfinance simply returns stale data on holidays, which is
    harmless for analysis.
    """
    market = market.upper()
    cfg = MARKET_HOURS.get(market)
    if cfg is None:
        return False

    tz = ZoneInfo(str(cfg["tz"]))
    current = (now.astimezone(tz) if now else datetime.now(tz))

    if current.weekday() >= 5:  # Saturday/Sunday
        return False

    open_h, open_m = cfg["open"]  # type: ignore[misc]
    close_h, close_m = cfg["close"]  # type: ignore[misc]
    return time(open_h, open_m) <= current.time() <= time(close_h, close_m)


def any_market_open(now: datetime | None = None) -> bool:
    return any(is_market_open(m, now) for m in MARKET_HOURS)
