"""Daily report: top-N setups per market, persisted and sent to Telegram."""

from __future__ import annotations

from datetime import date
from typing import Dict, List

from config.logging_config import get_logger
from config.settings import CURRENCY_SYMBOLS, MARKETS, settings
from database.session import session_scope
from engine.recommender import Recommendation
from notifier.telegram import DISCLAIMER, send_message
from services import persistence
from services.scan_service import scan_market

logger = get_logger("reports.daily")


def _rec_to_row(rec: Recommendation) -> dict:
    return {
        "symbol": rec.symbol,
        "price": round(rec.price, 2),
        "score": rec.score,
        "grade": rec.grade,
        "confidence": rec.confidence,
        "stop_loss": rec.plan.stop_loss,
        "target_1": rec.plan.target_1,
        "target_2": rec.plan.target_2,
        "target_3": rec.plan.target_3,
        "risk_reward": rec.plan.risk_reward_label,
    }


def build_report_payload(top_n: int | None = None) -> Dict[str, List[dict]]:
    """Run a fresh scan of every market and return the top-N rows per market."""
    top_n = top_n or settings.report_top_n
    payload: Dict[str, List[dict]] = {}
    with session_scope() as db:
        for market in MARKETS:
            recs = scan_market(market, db=db)
            payload[market] = [_rec_to_row(r) for r in recs[:top_n]]
    return payload


def format_report(report_date: date, payload: Dict[str, List[dict]]) -> str:
    lines = [
        f"📋 *ZENTRO DAILY REPORT* — {report_date:%d %b %Y}",
        "━━━━━━━━━━━━━━━",
    ]
    for market in MARKETS:
        rows = payload.get(market, [])
        ccy = CURRENCY_SYMBOLS.get(market, "$")
        lines.append(f"\n🔹 *Top {market}*")
        if not rows:
            lines.append("_No qualifying setups today._")
            continue
        for i, r in enumerate(rows, 1):
            lines.append(
                f"{i}. *{r['symbol']}* {ccy}{r['price']:.2f} | "
                f"Score {r['score']} ({r['grade']}, {r['confidence']})\n"
                f"   SL {ccy}{r['stop_loss']:.2f} · "
                f"T {ccy}{r['target_1']:.2f}/{ccy}{r['target_2']:.2f}/{ccy}{r['target_3']:.2f} · "
                f"RR {r['risk_reward']}"
            )
    lines.append(f"\n{DISCLAIMER}")
    return "\n".join(lines)


def generate_daily_report(*, report_date: date | None = None, send: bool = True) -> Dict[str, List[dict]]:
    """Generate, persist and (optionally) dispatch the daily report."""
    report_date = report_date or date.today()
    logger.info("Generating daily report for %s", report_date)

    payload = build_report_payload()

    with session_scope() as db:
        persistence.save_daily_report(db, report_date, payload)

    if send:
        send_message(format_report(report_date, payload))

    logger.info("Daily report complete for %s", report_date)
    return payload
