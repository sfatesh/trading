"""Live alert service.

During market hours, scans intraday data and dispatches a Telegram alert
for any high-conviction setup that:
  * breaks resistance,
  * shows a volume spike,
  * has bullish RSI, and
  * has a bullish trend.

A setup qualifies when its score clears ``live_alert_min_score`` AND the
breakout, volume, momentum and trend components are all present.
"""

from __future__ import annotations

from typing import List

from config.logging_config import get_logger
from config.settings import MARKETS, settings
from database.session import session_scope
from engine.recommender import Recommendation
from notifier.telegram import send_recommendation
from scanner.registry import get_scanner
from services import persistence
from services.market_hours import is_market_open
from services.scan_service import analyze_symbol

logger = get_logger("services.alert")


def _is_high_conviction(rec: Recommendation) -> bool:
    c = rec.components
    return (
        rec.score >= settings.live_alert_min_score
        and c.get("breakout", 0) > 0
        and c.get("volume", 0) > 0
        and c.get("momentum", 0) > 0
        and c.get("trend", 0) > 0
    )


def scan_for_live_alerts(market: str, *, force: bool = False) -> List[Recommendation]:
    """Intraday-scan ``market`` and dispatch alerts for high-conviction setups.

    Skips entirely when the market is closed unless ``force`` is set.
    """
    if not force and not is_market_open(market):
        logger.debug("%s closed; skipping live alert scan.", market)
        return []

    scanner = get_scanner(market)
    benchmark_df = scanner.fetch_benchmark(
        period=settings.intraday_period, interval=settings.intraday_interval
    )

    fired: List[Recommendation] = []
    with session_scope() as db:
        for entry in scanner.universe():
            symbol = entry["symbol"]
            rec, _ = analyze_symbol(scanner, symbol, benchmark_df, intraday=True)
            if rec and _is_high_conviction(rec):
                persistence.save_signal(db, rec, is_live_alert=True)
                send_recommendation(rec, live=True)
                fired.append(rec)
                logger.info("LIVE ALERT fired for %s (%s) score=%d", symbol, market, rec.score)
    return fired


def scan_all_for_live_alerts(*, force: bool = False) -> List[Recommendation]:
    fired: List[Recommendation] = []
    for market in MARKETS:
        try:
            fired.extend(scan_for_live_alerts(market, force=force))
        except Exception as exc:  # noqa: BLE001
            logger.exception("Live alert scan failed for %s: %s", market, exc)
    return fired
