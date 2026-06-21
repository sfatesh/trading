"""Shared pytest fixtures and synthetic data builders."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def make_ohlcv(closes: list[float], volume: float = 1_000_000.0) -> pd.DataFrame:
    """Build a daily OHLCV frame from a list of close prices."""
    idx = pd.date_range("2023-01-01", periods=len(closes), freq="D")
    close = pd.Series(closes, index=idx, dtype="float64")
    high = close * 1.01
    low = close * 0.99
    open_ = close.shift(1).fillna(close.iloc[0])
    vol = pd.Series([volume] * len(closes), index=idx, dtype="float64")
    return pd.DataFrame(
        {"Open": open_, "High": high, "Low": low, "Close": close, "Volume": vol}
    )


@pytest.fixture
def uptrend_df() -> pd.DataFrame:
    """A clean rising series long enough for EMA200."""
    closes = list(np.linspace(100, 200, 260))
    return make_ohlcv(closes)


@pytest.fixture
def flat_df() -> pd.DataFrame:
    closes = [100.0] * 260
    return make_ohlcv(closes)
