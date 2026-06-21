"""Volume based indicators."""

from __future__ import annotations

import pandas as pd


def volume_ma(volume: pd.Series, period: int = 20) -> pd.Series:
    """Simple moving average of traded volume over ``period`` bars."""
    if period <= 0:
        raise ValueError("Volume MA period must be a positive integer")
    return volume.rolling(window=period, min_periods=1).mean()


def volume_ratio(volume: pd.Series, period: int = 20) -> pd.Series:
    """Ratio of current volume to its moving average (1.0 == average)."""
    ma = volume_ma(volume, period)
    return volume / ma.replace(0, pd.NA)
