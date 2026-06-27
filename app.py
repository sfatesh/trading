"""Zentro Trading Assistant -- FastAPI application and CLI entry point.

IMPORTANT: Zentro is a research and education tool. It analyses markets and
produces probability-based recommendations. It NEVER places trades.
"""

from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.status import HTTP_403_FORBIDDEN

from config.logging_config import get_logger
from config.settings import MARKETS, settings
from database.models import DailyReport, Signal, Watchlist
from database.session import get_db

logger = get_logger("app")


# ----------------------------------------------------------------------------
# Pydantic response / request schemas
# ----------------------------------------------------------------------------
class SignalOut(BaseModel):
    id: int
    symbol: str
    market: str
    created_at: Optional[datetime]
    price: float
    score: int
    grade: str
    confidence: str
    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    target_3: float
    risk_reward: float
    risk_reward_label: str
    reasoning: str
    is_live_alert: bool

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "example": {
                "id": 9, "symbol": "INTC", "market": "USA",
                "created_at": "2026-06-21T15:04:13", "price": 133.99, "score": 100,
                "grade": "A+", "confidence": "High", "entry": 133.99,
                "stop_loss": 124.13, "target_1": 153.71, "target_2": 163.57,
                "target_3": 183.29, "risk_reward": 2.0, "risk_reward_label": "1:2.0",
                "reasoning": "EMA Bullish; RSI 64; Volume 1.8x; Outperforming index; Breakout Confirmed",
                "is_live_alert": False,
            }
        },
    }


class RecommendationOut(BaseModel):
    symbol: str
    market: str
    price: float
    score: int
    grade: str
    confidence: str
    entry: float
    stop_loss: float
    target_1: float
    target_2: float
    target_3: float
    risk: float
    reward: float
    risk_reward: float
    risk_reward_label: str
    reasoning: str
    reasons: List[str]


class ScanRequest(BaseModel):
    market: str = Field("USA", description="INDIA, USA or CHINA")
    intraday: bool = Field(False, description="Use intraday (15m) data instead of daily")
    persist: bool = Field(True, description="Save qualifying signals to the database")
    limit: int = Field(10, ge=1, le=500, description="Max symbols to scan (keep small for quick tests)")

    model_config = {
        "json_schema_extra": {
            "example": {"market": "USA", "intraday": False, "persist": True, "limit": 10}
        }
    }


class ScanResponse(BaseModel):
    market: str
    scanned_limit: int
    recommendation_count: int
    recommendations: List[RecommendationOut]


class BacktestOut(BaseModel):
    symbol: str
    market: str
    bars: int
    trades_count: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    avg_holding_days: float
    total_return_pct: float


class UniverseOut(BaseModel):
    market: str
    count: int
    symbols: List[dict]


class MessageOut(BaseModel):
    status: str
    detail: str


class DailyReportOut(BaseModel):
    id: int
    report_date: date
    created_at: Optional[datetime]
    payload: dict

    model_config = {"from_attributes": True}


class WatchlistIn(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=50)
    market: str = Field(..., min_length=2, max_length=20)

    model_config = {"json_schema_extra": {"example": {"symbol": "TCS.NS", "market": "INDIA"}}}


class WatchlistOut(BaseModel):
    id: int
    symbol: str
    market: str
    added_at: Optional[datetime]

    model_config = {"from_attributes": True}


def _validate_market(market: str) -> str:
    m = market.upper()
    if m not in MARKETS:
        raise HTTPException(status_code=400, detail=f"Invalid market '{market}'. Choose from {MARKETS}.")
    return m


# ----------------------------------------------------------------------------
# App + lifespan
# ----------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    from database.session import init_db
    from services.scheduler import shutdown_scheduler, start_scheduler

    init_db()
    if settings.enable_scheduler:
        start_scheduler()
    yield
    shutdown_scheduler()


TAGS_METADATA = [
    {"name": "System", "description": "Service identity and health checks."},
    {"name": "Signals", "description": "Stored probability-based recommendations."},
    {"name": "Analysis", "description": "Run scans, backtests and live-alert sweeps on demand. "
                                        "These call market data providers and may take a few seconds."},
    {"name": "Reports", "description": "Daily top-setup reports per market."},
    {"name": "Watchlist", "description": "Curated symbols to always include."},
]

DESCRIPTION = """
**Zentro Trading Assistant** — probability-based market analysis for India, USA and China.

> ⚠️ Research & education only. Zentro analyses markets and produces recommendations.
> It **never places trades**.

Use the **Analysis** endpoints to trigger a scan or backtest live, then inspect the
results under **Signals** and **Reports**. Keep `limit` small on `/scan` for fast responses.
"""

app = FastAPI(
    title="Zentro Trading Assistant",
    version="1.0.0",
    description=DESCRIPTION,
    openapi_tags=TAGS_METADATA,
    contact={"name": "Zentro", "url": "https://github.com/"},
    license_info={"name": "Educational use only"},
    lifespan=lifespan,
)

# -- CORS: only allow explicitly configured origins (deny all by default) ------
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "X-API-Key", "Content-Type"],
    )

# -- API key authentication ----------------------------------------------------
_API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(_API_KEY_HEADER)) -> str:
    """Reject requests without a valid API key when one is configured."""
    if not settings.api_key:
        # No key configured — auth disabled (development mode).
        return ""
    if api_key and api_key == settings.api_key:
        return api_key
    raise HTTPException(status_code=HTTP_403_FORBIDDEN, detail="Invalid or missing API key.")


@app.get("/", tags=["System"], summary="Service identity")
def root() -> dict:
    return {
        "name": "Zentro Trading Assistant",
        "version": "1.0.0",
        "disclaimer": "Research & education only. Zentro never places trades.",
        "markets": MARKETS,
        "docs": "/docs",
    }


@app.get("/health", tags=["System"], summary="Health check")
def health() -> dict:
    return {"status": "ok"}


@app.get("/signals", response_model=List[SignalOut], tags=["Signals"], summary="List recent signals")
def list_signals(
    market: Optional[str] = Query(None, description="Filter by market (INDIA/USA/CHINA)"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _key: str = Depends(verify_api_key),
) -> List[Signal]:
    stmt = select(Signal)
    if market:
        stmt = stmt.where(Signal.market == market.upper())
    stmt = stmt.order_by(Signal.created_at.desc()).limit(limit)
    return list(db.scalars(stmt).all())


@app.get("/signals/top", response_model=List[SignalOut], tags=["Signals"],
         summary="Today's high-conviction setups")
def top_signals(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _key: str = Depends(verify_api_key),
) -> List[Signal]:
    """Today's high-conviction setups (score >= the live-alert threshold)."""
    start = datetime.combine(date.today(), datetime.min.time())
    stmt = (
        select(Signal)
        .where(Signal.created_at >= start, Signal.score >= settings.live_alert_min_score)
        .order_by(Signal.score.desc())
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


@app.get("/signals/{symbol}", response_model=List[SignalOut], tags=["Signals"],
         summary="Signal history for a symbol")
def signals_for_symbol(symbol: str, db: Session = Depends(get_db), _key: str = Depends(verify_api_key)) -> List[Signal]:
    stmt = (
        select(Signal)
        .where(Signal.symbol == symbol.upper())
        .order_by(Signal.created_at.desc())
        .limit(100)
    )
    return list(db.scalars(stmt).all())


# ----------------------------------------------------------------------------
# Analysis (on-demand, network-backed)
# ----------------------------------------------------------------------------
@app.get("/universe/{market}", response_model=UniverseOut, tags=["Analysis"],
         summary="List the scan universe for a market")
def get_universe(market: str, _key: str = Depends(verify_api_key)) -> UniverseOut:
    m = _validate_market(market)
    from scanner.universe import load_csv_universe
    symbols = load_csv_universe(m)
    return UniverseOut(market=m, count=len(symbols), symbols=symbols)


@app.post("/scan", response_model=ScanResponse, tags=["Analysis"],
          summary="Run a market scan now")
def run_scan(req: ScanRequest, _key: str = Depends(verify_api_key)) -> ScanResponse:
    """Scan a market on demand and return recommendations sorted by score.

    Hits the market-data provider, so it can take a few seconds. Keep `limit`
    small (e.g. 5–10) for a fast interactive test.
    """
    m = _validate_market(req.market)
    from services.scan_service import scan_market
    recs = scan_market(m, intraday=req.intraday, persist=req.persist, limit=req.limit)
    items = [RecommendationOut(**r.as_dict()) for r in recs]
    return ScanResponse(
        market=m, scanned_limit=req.limit,
        recommendation_count=len(items), recommendations=items,
    )


@app.get("/backtest/{symbol}", response_model=BacktestOut, tags=["Analysis"],
         summary="Backtest the strategy on a symbol")
def run_symbol_backtest(
    symbol: str,
    market: str = Query("USA", description="INDIA/USA/CHINA"),
    period: str = Query("2y", description="History window, e.g. 1y, 2y, 5y"),
    entry_score: int = Query(70, ge=0, le=100, description="Minimum score to open a trade"),
    _key: str = Depends(verify_api_key),
) -> BacktestOut:
    m = _validate_market(market)
    from backtesting.backtester import run_backtest
    result = run_backtest(symbol.upper(), m, period=period, entry_score=entry_score)
    data = result.as_dict()
    data.pop("trades", None)
    return BacktestOut(**data)


@app.post("/alerts/run", response_model=MessageOut, tags=["Analysis"],
          summary="Run a live-alert sweep now")
def run_alerts(force: bool = Query(False, description="Ignore market hours (for testing)"), _key: str = Depends(verify_api_key)) -> MessageOut:
    from services.alert_service import scan_all_for_live_alerts
    fired = scan_all_for_live_alerts(force=force)
    return MessageOut(status="ok", detail=f"{len(fired)} live alert(s) fired.")


# ----------------------------------------------------------------------------
# Reports
# ----------------------------------------------------------------------------
@app.get("/reports/daily", response_model=List[DailyReportOut], tags=["Reports"],
         summary="List recent daily reports")
def daily_reports(
    limit: int = Query(10, ge=1, le=60),
    db: Session = Depends(get_db),
    _key: str = Depends(verify_api_key),
) -> List[DailyReport]:
    stmt = select(DailyReport).order_by(DailyReport.report_date.desc()).limit(limit)
    return list(db.scalars(stmt).all())


@app.post("/reports/daily/generate", response_model=DailyReportOut, tags=["Reports"],
          summary="Generate today's report now")
def generate_report(
    send: bool = Query(False, description="Also dispatch to Telegram (if configured)"),
    db: Session = Depends(get_db),
    _key: str = Depends(verify_api_key),
) -> DailyReport:
    """Run a full scan of every market and build/persist today's report.

    This scans all three markets, so it is the slowest endpoint (tens of seconds).
    """
    from reports.daily_report import generate_daily_report
    generate_daily_report(send=send)
    report = db.scalar(
        select(DailyReport).order_by(DailyReport.report_date.desc()).limit(1)
    )
    if report is None:
        raise HTTPException(status_code=500, detail="Report generation produced no report.")
    return report


# ----------------------------------------------------------------------------
# Watchlist
# ----------------------------------------------------------------------------
@app.get("/watchlist", response_model=List[WatchlistOut], tags=["Watchlist"],
         summary="List watchlist entries")
def list_watchlist(db: Session = Depends(get_db), _key: str = Depends(verify_api_key)) -> List[Watchlist]:
    return list(db.scalars(select(Watchlist).order_by(Watchlist.added_at.desc())).all())


@app.post("/watchlist", response_model=WatchlistOut, status_code=201, tags=["Watchlist"],
          summary="Add a symbol to the watchlist")
def add_watchlist(item: WatchlistIn, db: Session = Depends(get_db), _key: str = Depends(verify_api_key)) -> Watchlist:
    market = _validate_market(item.market)
    symbol = item.symbol.upper()

    existing = db.scalar(select(Watchlist).where(Watchlist.symbol == symbol))
    if existing:
        raise HTTPException(status_code=409, detail=f"{symbol} is already on the watchlist.")

    row = Watchlist(symbol=symbol, market=market)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def _print_backtest(result) -> None:
    print("\n" + "=" * 48)
    print(result.summary())
    print("=" * 48 + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Zentro Trading Assistant")
    parser.add_argument("--server", action="store_true", help="Run the FastAPI server")
    parser.add_argument("--init-db", action="store_true", help="Create database tables and exit")
    parser.add_argument("--scan", action="store_true", help="Run a daily scan of all markets")
    parser.add_argument("--intraday", action="store_true", help="Use intraday data for --scan")
    parser.add_argument("--alerts", action="store_true", help="Run a live-alert sweep now")
    parser.add_argument("--force-alerts", action="store_true", help="Ignore market hours for --alerts")
    parser.add_argument("--report", action="store_true", help="Generate and send the daily report")
    parser.add_argument("--backtest", metavar="SYMBOL", help="Backtest a single symbol")
    parser.add_argument("--market", default="USA", help="Market for --backtest (INDIA/USA/CHINA)")
    parser.add_argument("--period", default="2y", help="History window for --backtest")
    args = parser.parse_args()

    from database.session import init_db

    if args.init_db:
        init_db()
        return

    if args.server:
        import uvicorn
        uvicorn.run("app:app", host=settings.api_host, port=settings.api_port, reload=False)
        return

    if args.scan:
        init_db()
        from services.scan_service import scan_all_markets
        results = scan_all_markets(intraday=args.intraday)
        for market, recs in results.items():
            print(f"\n{market}: {len(recs)} recommendation(s)")
            for r in recs[:10]:
                print(f"  {r.symbol:12} score={r.score:3d} {r.grade:2} {r.confidence:6} RR={r.plan.risk_reward_label}")
        return

    if args.alerts:
        init_db()
        from services.alert_service import scan_all_for_live_alerts
        fired = scan_all_for_live_alerts(force=args.force_alerts)
        print(f"Live alerts fired: {len(fired)}")
        return

    if args.report:
        init_db()
        from reports.daily_report import generate_daily_report
        generate_daily_report()
        print("Daily report generated.")
        return

    if args.backtest:
        init_db()
        from backtesting.backtester import run_backtest
        result = run_backtest(args.backtest.upper(), args.market.upper(), period=args.period)
        _print_backtest(result)
        return

    parser.print_help()


if __name__ == "__main__":
    main()
