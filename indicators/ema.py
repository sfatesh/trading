"""Exponential Moving Average (EMA) -- implemented manually with pandas."""

from __future__ import annotations

import pandas as pd


def ema(series: pd.Series, period: int) -> pd.Series:
    """Return the EMA of ``series`` over ``period`` bars.

    Uses the standard recursive smoothing where alpha = 2 / (period + 1).
    """
    if period <= 0:
        raise ValueError("EMA period must be a positive integer")
    return series.ewm(span=period, adjust=False).mean()
