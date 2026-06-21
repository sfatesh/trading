"""Rolling support and resistance levels."""

from __future__ import annotations

from typing import Tuple

import pandas as pd


def support_resistance(
    high: pd.Series,
    low: pd.Series,
    period: int = 20,
) -> Tuple[pd.Series, pd.Series]:
    """Return (support, resistance) as rolling lowest-low / highest-high.

    The window is *closed on the left* (``.shift(1)``) so that the level at
    bar ``t`` reflects only prior bars -- this lets a breakout be detected when
    the current close exceeds the resistance established before it.
    """
    if period <= 0:
        raise ValueError("Support/resistance period must be a positive integer")

    resistance = high.rolling(window=period, min_periods=1).max().shift(1)
    support = low.rolling(window=period, min_periods=1).min().shift(1)
    return support.bfill(), resistance.bfill()
