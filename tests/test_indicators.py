"""Unit tests for the pure-pandas indicators."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from indicators.atr import atr, true_range
from indicators.compute import enrich
from indicators.ema import ema
from indicators.relative_strength import relative_strength
from indicators.rsi import rsi
from indicators.support_resistance import support_resistance
from indicators.volume import volume_ma, volume_ratio
from tests.conftest import make_ohlcv


def test_ema_tracks_constant_series():
    s = pd.Series([5.0] * 50)
    assert ema(s, 10).iloc[-1] == pytest.approx(5.0)


def test_ema_rejects_bad_period():
    with pytest.raises(ValueError):
        ema(pd.Series([1.0, 2.0]), 0)


def test_rsi_bounds_and_uptrend():
    closes = pd.Series(np.linspace(10, 100, 100))
    r = rsi(closes, 14)
    assert (r >= 0).all() and (r <= 100).all()
    # A monotonic uptrend should push RSI high.
    assert r.iloc[-1] > 70


def test_rsi_flat_is_neutral():
    r = rsi(pd.Series([50.0] * 60), 14)
    assert r.iloc[-1] == pytest.approx(50.0, abs=1e-6)


def test_true_range_non_negative():
    df = make_ohlcv(list(np.linspace(100, 120, 60)))
    tr = true_range(df["High"], df["Low"], df["Close"])
    assert (tr.dropna() >= 0).all()


def test_atr_positive_for_volatile_series():
    df = make_ohlcv(list(np.linspace(100, 200, 60)))
    a = atr(df["High"], df["Low"], df["Close"], 14)
    assert a.iloc[-1] > 0


def test_volume_ratio_detects_spike():
    vol = pd.Series([100.0] * 20 + [500.0])
    ratio = volume_ratio(vol, 20)
    assert ratio.iloc[-1] > 1.5


def test_relative_strength_sign():
    idx = pd.date_range("2023-01-01", periods=60, freq="D")
    strong = pd.Series(np.linspace(100, 200, 60), index=idx)
    weak = pd.Series(np.linspace(100, 110, 60), index=idx)
    rs = relative_strength(strong, weak, 20)
    assert rs.iloc[-1] > 0


def test_support_resistance_shifted():
    df = make_ohlcv(list(np.linspace(100, 150, 60)))
    support, resistance = support_resistance(df["High"], df["Low"], 20)
    assert (resistance.dropna() >= support.dropna()).all()


def test_enrich_adds_all_columns(uptrend_df):
    out = enrich(uptrend_df)
    for col in ("EMA20", "EMA50", "EMA200", "RSI", "ATR", "Vol_MA", "Vol_Ratio", "Support", "Resistance", "RS"):
        assert col in out.columns


def test_enrich_requires_columns():
    with pytest.raises(ValueError):
        enrich(pd.DataFrame({"Close": [1, 2, 3]}))
