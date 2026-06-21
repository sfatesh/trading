"""Combine scoring, probability and ATR targets into a recommendation.

A Recommendation is the canonical analysis object passed to the notifier,
reports and the database layer. Zentro produces recommendations only -- it
never places trades.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd

from config.settings import settings
from engine.probability import confidence_for_score, grade_for_score, is_recommendable
from engine.scoring import ScoreResult, score_dataframe
from engine.targets import TargetPlan, build_target_plan


@dataclass
class Recommendation:
    symbol: str
    market: str
    price: float
    score: int
    grade: str
    confidence: str
    plan: TargetPlan
    reasons: List[str]
    components: Dict[str, int]
    metrics: Dict[str, float]

    @property
    def reasoning(self) -> str:
        return "; ".join(self.reasons)

    def as_dict(self) -> dict:
        data = {
            "symbol": self.symbol,
            "market": self.market,
            "price": round(self.price, 2),
            "score": self.score,
            "grade": self.grade,
            "confidence": self.confidence,
            "reasoning": self.reasoning,
            "reasons": self.reasons,
            "components": self.components,
            "metrics": self.metrics,
        }
        data.update(self.plan.as_dict())
        return data


def build_recommendation(
    symbol: str,
    market: str,
    df: pd.DataFrame,
    *,
    score_result: Optional[ScoreResult] = None,
    enforce_filters: bool = True,
) -> Optional[Recommendation]:
    """Build a Recommendation for the latest bar of an enriched ``df``.

    Returns ``None`` when the setup is not recommendable: score below the
    grade-C floor (60), a non-positive ATR, or (when ``enforce_filters``) a
    risk/reward below the configured minimum (default 1:2).
    """
    result = score_result or score_dataframe(df)

    if enforce_filters and not is_recommendable(result.score):
        return None

    close = result.metrics.get("close", 0.0)
    atr = result.metrics.get("atr", 0.0)
    if close <= 0 or atr <= 0:
        return None

    plan = build_target_plan(entry=close, atr=atr)

    if enforce_filters and not plan.meets_min_risk_reward:
        return None

    return Recommendation(
        symbol=symbol,
        market=market,
        price=close,
        score=result.score,
        grade=grade_for_score(result.score),
        confidence=confidence_for_score(result.score),
        plan=plan,
        reasons=result.reasons,
        components=result.components,
        metrics=result.metrics,
    )
