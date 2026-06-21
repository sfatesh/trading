"""Unit tests for scoring, probability, targets and the recommender."""

from __future__ import annotations

import numpy as np
import pytest

from engine.probability import confidence_for_score, grade_for_score, is_recommendable
from engine.recommender import build_recommendation
from engine.scoring import score_dataframe
from engine.targets import build_target_plan
from indicators.compute import enrich
from tests.conftest import make_ohlcv


# -- targets -----------------------------------------------------------------
def test_target_plan_ratios():
    plan = build_target_plan(entry=100.0, atr=5.0)
    assert plan.stop_loss == 95.0
    assert plan.target_1 == 110.0
    assert plan.target_2 == 115.0
    assert plan.target_3 == 125.0
    assert plan.risk == 5.0
    assert plan.reward == 10.0
    assert plan.risk_reward == pytest.approx(2.0)
    assert plan.meets_min_risk_reward is True
    assert plan.risk_reward_label == "1:2.0"


def test_target_plan_rejects_bad_input():
    with pytest.raises(ValueError):
        build_target_plan(entry=0, atr=5)
    with pytest.raises(ValueError):
        build_target_plan(entry=100, atr=0)


# -- probability -------------------------------------------------------------
@pytest.mark.parametrize(
    "score,grade",
    [(95, "A+"), (85, "A"), (75, "B"), (65, "C"), (50, "IGNORE")],
)
def test_grade_thresholds(score, grade):
    assert grade_for_score(score) == grade


@pytest.mark.parametrize(
    "score,conf",
    [(85, "High"), (75, "Medium"), (65, "Low")],
)
def test_confidence_thresholds(score, conf):
    assert confidence_for_score(score) == conf


def test_is_recommendable():
    assert is_recommendable(60) is True
    assert is_recommendable(59) is False


# -- scoring -----------------------------------------------------------------
def test_score_uptrend_is_high(uptrend_df):
    enriched = enrich(uptrend_df)
    result = score_dataframe(enriched)
    # Trend + RS should be present in a clean rising series.
    assert result.components["trend"] == 30
    assert result.score >= 30


def test_score_insufficient_data():
    df = make_ohlcv([100.0])  # single bar -> below the 2-bar guard
    result = score_dataframe(enrich(df))
    assert result.score == 0
    assert "Insufficient" in " ".join(result.reasons)


def test_score_components_sum():
    closes = list(np.linspace(50, 150, 260))
    enriched = enrich(make_ohlcv(closes))
    result = score_dataframe(enriched)
    assert result.score == sum(result.components.values())


# -- recommender -------------------------------------------------------------
def test_recommendation_or_none(uptrend_df):
    enriched = enrich(uptrend_df)
    rec = build_recommendation("TEST", "USA", enriched, enforce_filters=False)
    assert rec is not None
    assert rec.plan.risk_reward == pytest.approx(2.0)
    # ATR target plan always yields exactly 1:2 to Target 1.
    assert rec.plan.meets_min_risk_reward


def test_recommendation_filtered_when_low_score(flat_df):
    enriched = enrich(flat_df)
    rec = build_recommendation("FLAT", "USA", enriched, enforce_filters=True)
    # Flat series scores below 60 and/or has zero ATR -> no recommendation.
    assert rec is None
