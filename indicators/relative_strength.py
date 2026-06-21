"""Relative Strength of an asset versus its benchmark index.

This is *price* relative strength (return divergence), distinct from RSI.
A positive value means the asset outperformed the benchmark over the window.
"""

from __future__ import annotations

import pandas as pd


def relative_strength(
    asset_close: pd.Series,
    benchmark_close: pd.Series,
    period: int = 20,
) -> pd.Series:
    """Return the rolling return divergence of asset minus benchmark.

    Both series are aligned on the asset's index (benchmark is forward-filled
    onto the asset calendar before the comparison).
    """
    if period <= 0:
        raise ValueError("Relative strength period must be a positive integer")

    aligned_benchmark = benchmark_close.reindex(asset_close.index).ffill()
    asset_return = asset_close.pct_change(periods=period)
    benchmark_return = aligned_benchmark.pct_change(periods=period)
    return (asset_return - benchmark_return).fillna(0.0)
