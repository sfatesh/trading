"""Average True Range (ATR) -- Wilder's smoothing, implemented manually."""

from __future__ import annotations

import pandas as pd


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """Return the True Range series."""
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    return pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)


def atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    """Return Wilder's ATR over ``period`` bars."""
    if period <= 0:
        raise ValueError("ATR period must be a positive integer")
    tr = true_range(high, low, close)
    # Wilder's ATR is an EMA of TR with alpha = 1 / period.
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
