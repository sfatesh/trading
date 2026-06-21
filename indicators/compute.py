"""Enrich an OHLCV DataFrame with the full indicator set in one pass."""

from __future__ import annotations

from typing import Optional

import pandas as pd

from indicators.atr import atr
from indicators.ema import ema
from indicators.relative_strength import relative_strength
from indicators.rsi import rsi
from indicators.support_resistance import support_resistance
from indicators.volume import volume_ma, volume_ratio

REQUIRED_COLUMNS = ("Open", "High", "Low", "Close", "Volume")


def enrich(df: pd.DataFrame, benchmark_df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """Return a copy of ``df`` with all Zentro indicators attached.

    Adds: EMA20, EMA50, EMA200, RSI, ATR, Vol_MA, Vol_Ratio, Support,
    Resistance and (when a benchmark is supplied) RS.
    """
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"DataFrame is missing required columns: {missing}")

    out = df.copy()

    out["EMA20"] = ema(out["Close"], 20)
    out["EMA50"] = ema(out["Close"], 50)
    out["EMA200"] = ema(out["Close"], 200)

    out["RSI"] = rsi(out["Close"], 14)
    out["ATR"] = atr(out["High"], out["Low"], out["Close"], 14)

    out["Vol_MA"] = volume_ma(out["Volume"], 20)
    out["Vol_Ratio"] = volume_ratio(out["Volume"], 20).fillna(1.0)

    support, resistance = support_resistance(out["High"], out["Low"], 20)
    out["Support"] = support
    out["Resistance"] = resistance

    if benchmark_df is not None and "Close" in benchmark_df.columns:
        out["RS"] = relative_strength(out["Close"], benchmark_df["Close"], 20)
    else:
        out["RS"] = 0.0

    return out
