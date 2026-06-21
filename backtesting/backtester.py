"""Historical backtesting of the Zentro long-only strategy.

The simulation walks the price history bar by bar. With no open position it
re-scores the data available *up to that bar*; when the score clears the entry
threshold it opens a hypothetical long with an ATR stop and ATR targets. It
then manages the position until a stop, target or time-out exit.

No orders are ever sent -- this is a pure simulation for research.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from config.logging_config import get_logger
from config.settings import settings
from engine.scoring import score_dataframe
from engine.targets import build_target_plan
from indicators.compute import enrich
from scanner.registry import get_scanner

logger = get_logger("backtesting")

TRADING_DAYS_PER_YEAR = 252


@dataclass
class BacktestTrade:
    symbol: str
    entry_time: str
    entry_price: float
    stop_loss: float
    target_1: float
    exit_time: Optional[str] = None
    exit_price: Optional[float] = None
    pnl_pct: Optional[float] = None
    holding_days: Optional[int] = None
    status: str = "ACTIVE"


@dataclass
class BacktestResult:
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
    trades: List[Dict]

    def as_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        return (
            f"Backtest {self.symbol} ({self.market}) over {self.bars} bars\n"
            f"  Trades            : {self.trades_count}\n"
            f"  Win rate          : {self.win_rate * 100:.1f}%\n"
            f"  Profit factor     : {self.profit_factor:.2f}\n"
            f"  Max drawdown      : {self.max_drawdown * 100:.2f}%\n"
            f"  Sharpe ratio      : {self.sharpe_ratio:.2f}\n"
            f"  Avg holding (days): {self.avg_holding_days:.1f}\n"
            f"  Total return      : {self.total_return_pct * 100:.2f}%"
        )


def _empty_result(symbol: str, market: str, bars: int) -> BacktestResult:
    return BacktestResult(
        symbol=symbol, market=market, bars=bars, trades_count=0,
        win_rate=0.0, profit_factor=0.0, max_drawdown=0.0, sharpe_ratio=0.0,
        avg_holding_days=0.0, total_return_pct=0.0, trades=[],
    )


def _to_iso(ts) -> str:
    if hasattr(ts, "isoformat"):
        return ts.isoformat()
    return str(ts)


def run_backtest(
    symbol: str,
    market: str,
    *,
    period: str = "2y",
    entry_score: int = 70,
    max_holding_days: int = 15,
) -> BacktestResult:
    """Backtest one symbol. ``entry_score`` is the minimum score to open a trade."""
    market = market.upper()
    scanner = get_scanner(market)

    df = scanner.fetch(symbol, period=period, use_cache=False)
    benchmark_df = scanner.fetch_benchmark(period=period)
    if df is None or len(df) < 60:
        logger.warning("Not enough data to backtest %s", symbol)
        return _empty_result(symbol, market, 0 if df is None else len(df))

    enriched = enrich(df, benchmark_df)

    trades: List[BacktestTrade] = []
    open_trade: Optional[BacktestTrade] = None

    for i in range(50, len(enriched)):
        bar = enriched.iloc[i]
        ts = enriched.index[i]

        if open_trade is not None:
            entry_ts = pd.Timestamp(open_trade.entry_time)
            held_days = (pd.Timestamp(ts) - entry_ts).days
            low, high, close = float(bar["Low"]), float(bar["High"]), float(bar["Close"])

            exit_price = exit_status = None
            if low <= open_trade.stop_loss:
                exit_price, exit_status = open_trade.stop_loss, "STOP_LOSS_HIT"
            elif high >= open_trade.target_1:
                exit_price, exit_status = open_trade.target_1, "TARGET_1_HIT"
            elif held_days >= max_holding_days:
                exit_price, exit_status = close, "TIME_OUT"

            if exit_price is not None:
                open_trade.exit_time = _to_iso(ts)
                open_trade.exit_price = round(exit_price, 2)
                open_trade.pnl_pct = (exit_price - open_trade.entry_price) / open_trade.entry_price
                open_trade.holding_days = held_days
                open_trade.status = exit_status
                trades.append(open_trade)
                open_trade = None
            continue

        # Flat: look for an entry using only data up to and including this bar.
        window = enriched.iloc[: i + 1]
        result = score_dataframe(window)
        if result.score >= entry_score:
            close = result.metrics.get("close", 0.0)
            atr = result.metrics.get("atr", 0.0)
            if close <= 0 or atr <= 0:
                continue
            plan = build_target_plan(close, atr)
            open_trade = BacktestTrade(
                symbol=symbol,
                entry_time=_to_iso(ts),
                entry_price=round(close, 2),
                stop_loss=round(plan.stop_loss, 2),
                target_1=round(plan.target_1, 2),
            )

    return _compute_metrics(symbol, market, len(enriched), trades)


def _compute_metrics(symbol: str, market: str, bars: int, trades: List[BacktestTrade]) -> BacktestResult:
    if not trades:
        return _empty_result(symbol, market, bars)

    pnl = pd.Series([t.pnl_pct for t in trades], dtype="float64")
    wins = pnl[pnl > 0]
    losses = pnl[pnl <= 0]

    win_rate = len(wins) / len(pnl)
    gross_profit = wins.sum()
    gross_loss = abs(losses.sum())
    profit_factor = float(gross_profit / gross_loss) if gross_loss > 0 else float(gross_profit)

    std = pnl.std(ddof=1)
    sharpe = float((pnl.mean() / std) * np.sqrt(TRADING_DAYS_PER_YEAR)) if std and std > 0 else 0.0

    equity = (1 + pnl).cumprod()
    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    max_dd = float(drawdown.min()) if not drawdown.empty else 0.0

    holding = [t.holding_days for t in trades if t.holding_days is not None]
    avg_holding = float(np.mean(holding)) if holding else 0.0
    total_return = float(equity.iloc[-1] - 1)

    return BacktestResult(
        symbol=symbol,
        market=market,
        bars=bars,
        trades_count=len(trades),
        win_rate=round(win_rate, 4),
        profit_factor=round(profit_factor, 2),
        max_drawdown=round(max_dd, 4),
        sharpe_ratio=round(sharpe, 2),
        avg_holding_days=round(avg_holding, 2),
        total_return_pct=round(total_return, 4),
        trades=[asdict(t) for t in trades],
    )


def backtest_market(market: str, *, period: str = "2y", limit: Optional[int] = None) -> Dict[str, BacktestResult]:
    """Backtest every symbol in a market's universe (optionally capped)."""
    scanner = get_scanner(market)
    symbols = [e["symbol"] for e in scanner.universe()]
    if limit:
        symbols = symbols[:limit]
    results: Dict[str, BacktestResult] = {}
    for sym in symbols:
        try:
            results[sym] = run_backtest(sym, market, period=period)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Backtest failed for %s: %s", sym, exc)
    return results
