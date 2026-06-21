"""Persistence helpers bridging engine objects and the database layer."""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from config.logging_config import get_logger
from database.models import DailyReport, MarketData, Signal
from engine.recommender import Recommendation

logger = get_logger("services.persistence")


def save_signal(db: Session, rec: Recommendation, *, is_live_alert: bool = False) -> Signal:
    """Persist a Recommendation as a Signal row."""
    signal = Signal(
        symbol=rec.symbol,
        market=rec.market,
        price=rec.price,
        score=rec.score,
        grade=rec.grade,
        confidence=rec.confidence,
        entry=rec.plan.entry,
        stop_loss=rec.plan.stop_loss,
        target_1=rec.plan.target_1,
        target_2=rec.plan.target_2,
        target_3=rec.plan.target_3,
        risk=rec.plan.risk,
        reward=rec.plan.reward,
        risk_reward=rec.plan.risk_reward,
        risk_reward_label=rec.plan.risk_reward_label,
        reasoning=rec.reasoning,
        is_live_alert=is_live_alert,
    )
    db.add(signal)
    db.commit()
    db.refresh(signal)
    return signal


def cache_latest_bar(db: Session, symbol: str, market: str, df: pd.DataFrame) -> None:
    """Upsert the latest OHLCV bar for ``symbol`` into the market_data cache."""
    if df is None or df.empty:
        return
    ts = df.index[-1]
    bar_timestamp = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else datetime.utcnow()
    last = df.iloc[-1]

    existing = db.scalar(
        select(MarketData).where(
            MarketData.symbol == symbol,
            MarketData.bar_timestamp == bar_timestamp,
        )
    )
    if existing:
        existing.open = float(last["Open"])
        existing.high = float(last["High"])
        existing.low = float(last["Low"])
        existing.close = float(last["Close"])
        existing.volume = float(last["Volume"])
        existing.cached_at = datetime.utcnow()
    else:
        db.add(
            MarketData(
                symbol=symbol,
                market=market,
                bar_timestamp=bar_timestamp,
                open=float(last["Open"]),
                high=float(last["High"]),
                low=float(last["Low"]),
                close=float(last["Close"]),
                volume=float(last["Volume"]),
            )
        )
    db.commit()


def save_daily_report(db: Session, report_date: date, payload: dict) -> DailyReport:
    """Upsert the daily report for ``report_date``."""
    existing = db.scalar(select(DailyReport).where(DailyReport.report_date == report_date))
    if existing:
        existing.payload = payload
        existing.created_at = datetime.utcnow()
        db.commit()
        db.refresh(existing)
        return existing
    report = DailyReport(report_date=report_date, payload=payload)
    db.add(report)
    db.commit()
    db.refresh(report)
    return report
