"""The 0-100 scoring engine.

Components (max 100):
  Trend             +30  EMA20 > EMA50 > EMA200
  Momentum          +20  RSI in [55, 70]
  Volume            +20  Volume > 1.5x its 20-bar average
  Relative Strength +20  Outperforming the benchmark index (RS > 0)
  Breakout          +10  Close above the prior resistance level
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

import pandas as pd

# Component weights (kept here so they are documented in one place).
W_TREND = 30
W_MOMENTUM = 20
W_VOLUME = 20
W_REL_STRENGTH = 20
W_BREAKOUT = 10

RSI_LOWER, RSI_UPPER = 55.0, 70.0
VOLUME_SPIKE_MULT = 1.5


@dataclass
class ScoreResult:
    """Outcome of scoring the latest bar of an enriched DataFrame."""

    score: int
    components: Dict[str, int]
    reasons: List[str] = field(default_factory=list)
    metrics: Dict[str, float] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "score": self.score,
            "components": self.components,
            "reasons": self.reasons,
            "metrics": self.metrics,
        }


def _f(value) -> float:
    """Coerce a (possibly numpy) scalar to float, NaN-safe."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def score_dataframe(df: pd.DataFrame) -> ScoreResult:
    """Score the most recent bar of an indicator-enriched DataFrame.

    ``df`` is expected to already contain the indicator columns produced by
    :func:`indicators.compute.enrich`.
    """
    if df is None or df.empty or len(df) < 2:
        return ScoreResult(score=0, components={}, reasons=["Insufficient data"], metrics={})

    latest = df.iloc[-1]

    components: Dict[str, int] = {
        "trend": 0,
        "momentum": 0,
        "volume": 0,
        "relative_strength": 0,
        "breakout": 0,
    }
    reasons: List[str] = []

    ema20, ema50, ema200 = _f(latest["EMA20"]), _f(latest["EMA50"]), _f(latest["EMA200"])
    rsi_val = _f(latest["RSI"])
    vol_ratio = _f(latest.get("Vol_Ratio", float("nan")))
    rs_val = _f(latest.get("RS", 0.0))
    close = _f(latest["Close"])
    resistance = _f(latest.get("Resistance", float("nan")))

    # 1. Trend (+30)
    if ema20 > ema50 > ema200:
        components["trend"] = W_TREND
        reasons.append("EMA Bullish (EMA20 > EMA50 > EMA200)")

    # 2. Momentum (+20)
    if RSI_LOWER <= rsi_val <= RSI_UPPER:
        components["momentum"] = W_MOMENTUM
        reasons.append(f"RSI {rsi_val:.0f}")

    # 3. Volume (+20)
    if vol_ratio == vol_ratio and vol_ratio > VOLUME_SPIKE_MULT:  # NaN-safe
        components["volume"] = W_VOLUME
        reasons.append(f"Volume {vol_ratio:.1f}x")

    # 4. Relative Strength (+20)
    if rs_val > 0:
        components["relative_strength"] = W_REL_STRENGTH
        reasons.append(f"Outperforming index (RS {rs_val * 100:+.1f}%)")

    # 5. Breakout (+10)
    if resistance == resistance and close > resistance:  # NaN-safe
        components["breakout"] = W_BREAKOUT
        reasons.append("Breakout Confirmed")

    total = int(sum(components.values()))

    metrics = {
        "close": round(close, 2),
        "atr": round(_f(latest["ATR"]), 4),
        "rsi": round(rsi_val, 2),
        "volume_ratio": round(vol_ratio, 2) if vol_ratio == vol_ratio else 0.0,
        "relative_strength": round(rs_val, 4),
        "resistance": round(resistance, 2) if resistance == resistance else 0.0,
    }

    return ScoreResult(score=total, components=components, reasons=reasons, metrics=metrics)
