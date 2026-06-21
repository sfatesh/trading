"""Base market scanner: resilient OHLCV download with retry and caching.

The scanner only *reads* market data. It never sends orders.
"""

from __future__ import annotations

import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd
import yfinance as yf

from config.logging_config import get_logger
from config.settings import BENCHMARKS, settings
from scanner.universe import load_csv_universe

logger = get_logger("scanner")

# Module-level in-memory cache: key -> (fetched_at, dataframe).
_CACHE: Dict[Tuple[str, str, str], Tuple[datetime, pd.DataFrame]] = {}
_CACHE_LOCK = threading.Lock()


def _now() -> datetime:
    return datetime.utcnow()


def _normalise(df: pd.DataFrame) -> pd.DataFrame:
    """Flatten yfinance MultiIndex columns and keep the standard OHLCV set."""
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.title)
    keep = [c for c in ("Open", "High", "Low", "Close", "Volume") if c in df.columns]
    df = df[keep].dropna()
    return df


class MarketScanner:
    """Downloads and caches OHLCV data for a single market."""

    market: str = "GENERIC"

    def __init__(self, market: Optional[str] = None) -> None:
        if market:
            self.market = market.upper()
        self.benchmark_ticker = BENCHMARKS.get(self.market)

    # -- universe ---------------------------------------------------------
    def universe(self) -> List[Dict[str, str]]:
        """Return the curated symbol list for this market."""
        return load_csv_universe(self.market)

    # -- data download ----------------------------------------------------
    def fetch(
        self,
        symbol: str,
        period: Optional[str] = None,
        interval: Optional[str] = None,
        use_cache: bool = True,
    ) -> Optional[pd.DataFrame]:
        """Download OHLCV for ``symbol`` with retry, backoff and TTL caching.

        Returns ``None`` when data cannot be retrieved after all retries.
        """
        period = period or settings.history_period
        interval = interval or settings.history_interval
        key = (symbol, period, interval)

        if use_cache:
            cached = self._from_cache(key)
            if cached is not None:
                logger.debug("Cache hit for %s (%s/%s)", symbol, period, interval)
                return cached

        retries = max(1, settings.download_retries)
        for attempt in range(1, retries + 1):
            try:
                raw = yf.download(
                    symbol,
                    period=period,
                    interval=interval,
                    progress=False,
                    auto_adjust=True,
                )
                if raw is not None and not raw.empty:
                    df = _normalise(raw)
                    if not df.empty:
                        self._to_cache(key, df)
                        return df
                logger.warning("Empty data for %s (attempt %d/%d)", symbol, attempt, retries)
            except Exception as exc:  # noqa: BLE001 - upstream raises many types
                logger.warning(
                    "Download failed for %s (attempt %d/%d): %s",
                    symbol, attempt, retries, exc,
                )
            if attempt < retries:
                time.sleep(2 ** (attempt - 1))  # exponential backoff: 1s, 2s, 4s ...

        logger.error("Giving up on %s after %d attempts", symbol, retries)
        return None

    def fetch_benchmark(self, period: Optional[str] = None, interval: Optional[str] = None):
        """Fetch this market's benchmark index series."""
        if not self.benchmark_ticker:
            logger.error("No benchmark configured for market %s", self.market)
            return None
        return self.fetch(self.benchmark_ticker, period=period, interval=interval)

    # -- cache helpers ----------------------------------------------------
    def _from_cache(self, key: Tuple[str, str, str]) -> Optional[pd.DataFrame]:
        ttl = timedelta(minutes=settings.cache_ttl_minutes)
        with _CACHE_LOCK:
            entry = _CACHE.get(key)
            if entry is None:
                return None
            fetched_at, df = entry
            if _now() - fetched_at > ttl:
                _CACHE.pop(key, None)
                return None
            return df.copy()

    def _to_cache(self, key: Tuple[str, str, str], df: pd.DataFrame) -> None:
        with _CACHE_LOCK:
            _CACHE[key] = (_now(), df.copy())


def clear_cache() -> None:
    """Clear the in-memory data cache (used by tests and manual refreshes)."""
    with _CACHE_LOCK:
        _CACHE.clear()
