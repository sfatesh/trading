"""Relative Strength Index (RSI) -- Wilder's smoothing, implemented manually."""

from __future__ import annotations

import numpy as np
import pandas as pd


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Return Wilder's RSI of ``series`` over ``period`` bars.

    RSI oscillates between 0 and 100. Neutral (50) is returned where the
    calculation is undefined (e.g. the warm-up window or flat price).
    """
    if period <= 0:
        raise ValueError("RSI period must be a positive integer")

    delta = series.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    # Wilder's smoothing is an EMA with alpha = 1 / period.
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    out = 100 - (100 / (1 + rs))

    # Pure uptrend (avg_loss == 0, avg_gain > 0) -> RSI 100.
    # Flat price (both zero) is undefined -> treat as neutral 50 via fillna.
    out = out.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    return out.fillna(50.0)
