"""Core scan orchestration: download -> enrich -> score -> recommend -> persist."""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from config.logging_config import get_logger
from config.settings import MARKETS, settings
from database.session import session_scope
from engine.recommender import Recommendation, build_recommendation
from indicators.compute import enrich
from scanner.base import MarketScanner
from scanner.registry import get_scanner
from services import persistence

logger = get_logger("services.scan")


def analyze_symbol(
    scanner: MarketScanner,
    symbol: str,
    benchmark_df: Optional[pd.DataFrame],
    *,
    intraday: bool = False,
) -> Tuple[Optional[Recommendation], Optional[pd.DataFrame]]:
    """Download, enrich and score a symbol.

    Returns ``(recommendation_or_None, raw_ohlcv_or_None)``. The raw frame is
    returned so callers can cache the latest bar without re-downloading.
    """
    if intraday:
        df = scanner.fetch(symbol, period=settings.intraday_period, interval=settings.intraday_interval)
    else:
        df = scanner.fetch(symbol)

    if df is None or len(df) < 50:
        logger.debug("Skipping %s: insufficient data", symbol)
        return None, df

    try:
        enriched = enrich(df, benchmark_df)
    except ValueError as exc:
        logger.warning("Could not enrich %s: %s", symbol, exc)
        return None, df

    rec = build_recommendation(symbol, scanner.market, enriched)
    return rec, df


def _scan_into(
    scanner: MarketScanner,
    benchmark_df: Optional[pd.DataFrame],
    db: Optional[Session],
    *,
    intraday: bool,
    persist: bool,
    limit: Optional[int] = None,
) -> List[Recommendation]:
    recommendations: List[Recommendation] = []
    universe = scanner.universe()
    if limit:
        universe = universe[:limit]
    for entry in universe:
        symbol = entry["symbol"]
        rec, df = analyze_symbol(scanner, symbol, benchmark_df, intraday=intraday)
        if persist and db is not None and df is not None:
            persistence.cache_latest_bar(db, symbol, scanner.market, df)
        if rec is None:
            continue
        recommendations.append(rec)
        if persist and db is not None and rec.score >= settings.min_score_to_record:
            persistence.save_signal(db, rec)
    recommendations.sort(key=lambda r: r.score, reverse=True)
    return recommendations


def scan_market(
    market: str,
    db: Optional[Session] = None,
    *,
    intraday: bool = False,
    persist: bool = True,
    limit: Optional[int] = None,
) -> List[Recommendation]:
    """Scan every symbol in a market and return recommendations sorted by score.

    ``limit`` caps the number of symbols scanned (useful for quick API tests).
    """
    scanner = get_scanner(market)
    count = len(scanner.universe()) if not limit else min(limit, len(scanner.universe()))
    logger.info("Scanning %s: %d symbols (intraday=%s)", market, count, intraday)

    benchmark_df = scanner.fetch_benchmark()
    if benchmark_df is None:
        logger.warning("Benchmark unavailable for %s; relative strength will be 0.", market)

    if not persist:
        recs = _scan_into(scanner, benchmark_df, None, intraday=intraday, persist=False, limit=limit)
    elif db is not None:
        recs = _scan_into(scanner, benchmark_df, db, intraday=intraday, persist=True, limit=limit)
    else:
        with session_scope() as session:
            recs = _scan_into(scanner, benchmark_df, session, intraday=intraday, persist=True, limit=limit)

    logger.info("%s scan complete: %d recommendations", market, len(recs))
    return recs


def scan_all_markets(*, intraday: bool = False, persist: bool = True) -> Dict[str, List[Recommendation]]:
    """Scan all configured markets. Returns {market: [recommendations]}."""
    results: Dict[str, List[Recommendation]] = {}
    for market in MARKETS:
        try:
            results[market] = scan_market(market, intraday=intraday, persist=persist)
        except Exception as exc:  # noqa: BLE001 - never let one market break the cycle
            logger.exception("Scan failed for %s: %s", market, exc)
            results[market] = []
    return results
