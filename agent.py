import os
import time
import logging
import requests
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple
from dotenv import load_dotenv

# Set up clean logging structure
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("ZentroActiveAnalyst")

# Load environment configuration
load_dotenv()
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# Global Multi-Market Watchlist
WATCHLIST = {
    "INDIA": ["TATASTEEL.NS", "ITC.NS", "JIOFIN.NS", "RELIANCE.NS"],
    "USA": ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN"],
    "CHINA": ["0700.HK", "9988.HK", "1810.HK", "BYDDF"],
    "CRYPTO": ["BTC-USD", "ETH-USD", "SOL-USD"]
}

# Excel Storage Configuration
EXCEL_FILE = "active_positions.xlsx"

# Master State Dictionary to Track Active Signals/Positions
# Loaded from Excel on startup, written back to Excel on any change.
active_positions: Dict[str, Dict[str, Any]] = {}


class ExcelDatabaseManager:
    """Manages persistent tracking of active positions using an Excel (.xlsx) spreadsheet."""

    @staticmethod
    def load_positions() -> Dict[str, Dict[str, Any]]:
        """Loads open tracking positions from Excel into active memory on script start."""
        positions = {}
        if not os.path.exists(EXCEL_FILE):
            logger.info("No existing persistent storage found. Starting with clean tracking logs.")
            return positions

        try:
            df = pd.read_excel(EXCEL_FILE)
            if df.empty:
                return positions

            for _, row in df.iterrows():
                ticker = str(row['Ticker'])
                positions[ticker] = {
                    "entry": float(row['Entry']),
                    "sl": float(row['Stop_Loss']),
                    "initial_sl": float(row['Initial_SL']),
                    "t1": float(row['T1']) if pd.notna(row['T1']) else None,
                    "t2": float(row['T2']) if pd.notna(row['T2']) else None,
                    "t3": float(row['T3']) if pd.notna(row['T3']) else None,
                    "peak": float(row['Peak_Price']),
                    "status": str(row['Status']),
                    "market": str(row['Market']),
                    "timestamp": str(row['Timestamp'])
                }
            logger.info(f"Loaded {len(positions)} active positions from '{EXCEL_FILE}'.")
        except Exception as e:
            logger.error(f"Failed to read from persistent Excel database: {e}")
        return positions

    @staticmethod
    def save_positions(positions: Dict[str, Dict[str, Any]]) -> None:
        """Saves current memory positions list back to the persistent Excel sheet."""
        try:
            if not positions:
                df = pd.DataFrame(columns=[
                    "Ticker", "Market", "Entry", "Stop_Loss", "Initial_SL",
                    "T1", "T2", "T3", "Peak_Price", "Status", "Timestamp"
                ])
            else:
                records = []
                for ticker, data in positions.items():
                    records.append({
                        "Ticker": ticker,
                        "Market": data.get("market", "UNKNOWN"),
                        "Entry": data["entry"],
                        "Stop_Loss": data["sl"],
                        "Initial_SL": data["initial_sl"],
                        "T1": data["t1"],
                        "T2": data["t2"],
                        "T3": data["t3"],
                        "Peak_Price": data["peak"],
                        "Status": data["status"],
                        "Timestamp": data.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
                    })
                df = pd.DataFrame(records)

            df.to_excel(EXCEL_FILE, index=False)
            logger.info(f"Persistent storage sync complete: '{EXCEL_FILE}' updated.")
        except PermissionError:
            logger.error(f"PERMISSION ERROR: Could not write to '{EXCEL_FILE}'. Close the file if open!")
        except Exception as e:
            logger.error(f"Failed to write to persistent Excel database: {e}")


class TelegramNotifier:
    """Manages high-grade Markdown notification formatting and transmissions to Telegram."""

    @staticmethod
    def send_notification(message: str) -> bool:
        if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
            logger.warning("Telegram credentials not found. Notification skipped.")
            return False

        url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        payload = {
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown",
            "disable_web_page_preview": True
        }

        for attempt in range(3):
            try:
                response = requests.post(url, json=payload, timeout=10)
                if response.status_code == 200:
                    return True
                logger.error(f"Telegram API Error (Status {response.status_code}): {response.text}")
                if response.status_code == 400 and payload.get("parse_mode"):
                    payload.pop("parse_mode", None)
                    plain = requests.post(url, json=payload, timeout=10)
                    if plain.status_code == 200:
                        logger.warning("Markdown rejected; delivered as plain text instead.")
                        return True
                    logger.error(f"Plain-text fallback failed (Status {plain.status_code}): {plain.text}")
                    return False
            except Exception as e:
                logger.error(f"Connection attempt {attempt + 1} failed: {e}")
                time.sleep(2)
        return False


class TechnicalIndicatorEngine:
    """Calculates all indicators manually from Pandas Series to ensure absolute mathematical compliance."""

    @staticmethod
    def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()

        # 1. Exponential Moving Averages (EMA)
        df['EMA20'] = df['Close'].ewm(span=20, adjust=False).mean()
        df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
        df['EMA200'] = df['Close'].ewm(span=200, adjust=False).mean()

        # 2. RSI (14) using Wilder's exponential smoothing (alpha=1/14)
        #    Standard RSI uses ewm, NOT simple rolling mean.
        delta = df['Close'].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)
        avg_gain = gain.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / 14, min_periods=14, adjust=False).mean()
        rs = avg_gain / (avg_loss + 1e-10)
        df['RSI'] = 100.0 - (100.0 / (1.0 + rs))

        # 3. Average True Range (ATR - 14) for volatility-adjusted bounds
        high_low = df['High'] - df['Low']
        high_close = (df['High'] - df['Close'].shift()).abs()
        low_close = (df['Low'] - df['Close'].shift()).abs()

        true_range = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        df['ATR'] = true_range.rolling(window=14).mean()

        # 4. Volume Moving Average
        df['Vol_MA20'] = df['Volume'].rolling(window=20).mean()

        return df


class MarketScheduler:
    """Checks the active hours of global stock markets using standard system offsets."""

    @staticmethod
    def is_market_open(market: str) -> bool:
        now_utc = datetime.now(timezone.utc)

        if market == "CRYPTO":
            return True

        elif market == "INDIA":
            ist_now = now_utc + timedelta(hours=5, minutes=30)
            if ist_now.weekday() >= 5:
                return False
            market_start = ist_now.replace(hour=9, minute=15, second=0, microsecond=0)
            market_end = ist_now.replace(hour=15, minute=30, second=0, microsecond=0)
            return market_start <= ist_now <= market_end

        elif market == "USA":
            est_now = now_utc - timedelta(hours=4)
            if est_now.weekday() >= 5:
                return False
            market_start = est_now.replace(hour=9, minute=30, second=0, microsecond=0)
            market_end = est_now.replace(hour=16, minute=0, second=0, microsecond=0)
            return market_start <= est_now <= market_end

        elif market == "CHINA":
            cst_now = now_utc + timedelta(hours=8)
            if cst_now.weekday() >= 5:
                return False
            market_start = cst_now.replace(hour=9, minute=30, second=0, microsecond=0)
            market_end = cst_now.replace(hour=16, minute=0, second=0, microsecond=0)
            return market_start <= cst_now <= market_end

        return False


def get_live_data(ticker: str) -> Optional[pd.DataFrame]:
    """Fetches historical data with enough depth for EMA200 to stabilize.

    Uses period='1mo' (~520 candles on 15m) instead of '5d' (~130 candles).
    EMA200 needs 200+ data points to converge to meaningful values.
    """
    try:
        df = yf.download(ticker, period="1mo", interval="15m", progress=False)
        if df.empty or len(df) < 50:
            return None
        return df
    except Exception as e:
        logger.error(f"Failed to fetch market data for {ticker}: {e}")
        return None


def monitor_active_positions(ticker: str, current_price: float, current_ema20: float) -> None:
    """Implements position tracking, dynamic trailing stops, and profit-protection exits."""
    if ticker not in active_positions:
        return

    pos = active_positions[ticker]
    entry = pos["entry"]
    stop_loss = pos["sl"]
    peak_price = pos["peak"]

    # 1. Update peak and trailing stop
    state_changed = False
    if current_price > peak_price:
        pos["peak"] = current_price
        state_changed = True

        potential_profit = current_price - entry
        if potential_profit > 0:
            new_sl = entry + (potential_profit * 0.50)
            if new_sl > stop_loss:
                pos["sl"] = new_sl
                logger.info(f"Trailing profit stop updated for {ticker} to {new_sl:.2f}")

    # 2. Target checks
    for target_key in ["t1", "t2", "t3"]:
        target_val = pos[target_key]
        if target_val and current_price >= target_val:
            profit_pct = ((current_price - entry) / entry) * 100
            TelegramNotifier.send_notification(
                f"🎉 *TARGET HIT ALERT ({target_key.upper()})* 🎉\n\n"
                f"Asset: *{ticker}*\n"
                f"Entry Price: {entry:.2f}\n"
                f"Exit Price: {current_price:.2f}\n"
                f"Estimated Returns: *+{profit_pct:.2f}%*\n\n"
                f"Profit locked in. Cleared target level."
            )
            pos[target_key] = None
            state_changed = True

    # 3. Trailing stop-loss hit
    if current_price <= pos["sl"]:
        result_pct = ((current_price - entry) / entry) * 100
        result_emoji = "Profit Locked" if result_pct >= 0 else "Stop Out"

        TelegramNotifier.send_notification(
            f"⚠️ *RISK EXIT TRIGGERED ({result_emoji})* ⚠️\n\n"
            f"Asset: *{ticker}*\n"
            f"Bought At: {entry:.2f}\n"
            f"Peak Reached: {peak_price:.2f}\n"
            f"Exit Price: {current_price:.2f}\n"
            f"Final Outcome: *{result_pct:+.2f}%*\n\n"
            f"Position closed and cleared from active tracker."
        )
        del active_positions[ticker]
        ExcelDatabaseManager.save_positions(active_positions)
        return

    # 4. Emergency momentum reversal exit
    gain_at_peak = ((peak_price - entry) / entry) * 100

    profit_retracement_trigger = False
    if gain_at_peak > 1.5:
        retrace_threshold = entry + ((peak_price - entry) * 0.60)
        if current_price < retrace_threshold:
            profit_retracement_trigger = True

    trend_broken = current_price < current_ema20

    if (profit_retracement_trigger or trend_broken) and pos["status"] == "HEALTHY":
        exit_pct = ((current_price - entry) / entry) * 100

        reason = "Trend broke below 15m EMA20" if trend_broken else f"Retraced from peak of {peak_price:.2f}"

        TelegramNotifier.send_notification(
            f"🚨 *MOMENTUM REVERSAL - MANDATORY EXIT* 🚨\n\n"
            f"Asset: *{ticker}*\n"
            f"Bought At: {entry:.2f}\n"
            f"Peak Reached: {peak_price:.2f}\n"
            f"Current Price: {current_price:.2f}\n\n"
            f"Reason: {reason}\n"
            f"Estimated P/L: *{exit_pct:+.2f}%*\n\n"
            f"Exit position immediately."
        )
        del active_positions[ticker]
        ExcelDatabaseManager.save_positions(active_positions)
        return

    if state_changed:
        ExcelDatabaseManager.save_positions(active_positions)


def _detect_recent_crossover(df: pd.DataFrame, lookback: int = 3) -> bool:
    """Check if price crossed above EMA20 within the last `lookback` closed candles.

    Instead of requiring the exact crossover at the current candle (which is a
    single-candle event easily missed), this scans backward. A crossover is
    detected when a candle's Close <= EMA20 and the next candle's Close > EMA20.
    """
    if len(df) < lookback + 2:
        return False

    # Evaluate over the last `lookback` closed candles (skip -1 which is still forming)
    for i in range(2, 2 + lookback):
        prev_idx = len(df) - i - 1
        curr_idx = len(df) - i
        if prev_idx < 0:
            break
        prev_close = float(df.iloc[prev_idx]['Close'])
        prev_ema = float(df.iloc[prev_idx]['EMA20'])
        curr_close = float(df.iloc[curr_idx]['Close'])
        curr_ema = float(df.iloc[curr_idx]['EMA20'])
        if prev_close <= prev_ema and curr_close > curr_ema:
            return True
    return False


def scan_markets_for_opportunities():
    """Main execution engine processing technical checks across all assigned global assets."""
    logger.info("Scanning global watchlists for tactical opportunities...")

    for market_category, tickers in WATCHLIST.items():
        market_open = MarketScheduler.is_market_open(market_category)

        if not market_open:
            logger.info(f"Market {market_category} is currently CLOSED. Skipping scanner.")
            continue

        logger.info(f"Market {market_category} is OPEN. Processing trackers...")

        for ticker in tickers:
            df_raw = get_live_data(ticker)
            if df_raw is None:
                continue

            df = TechnicalIndicatorEngine.calculate_indicators(df_raw)

            if len(df) < 5:
                continue

            # The last row (-1) is the candle still forming on a live feed,
            # so evaluate signals on the last CLOSED candle (-2).
            latest = df.iloc[-2]
            prev = df.iloc[-3]

            price = float(latest['Close'].item())
            ema20 = float(latest['EMA20'].item())
            ema50 = float(latest['EMA50'].item())
            ema200 = float(latest['EMA200'].item())
            rsi = float(latest['RSI'].item())
            atr = float(latest['ATR'].item())
            volume = float(latest['Volume'].item())
            vol_ma = float(latest['Vol_MA20'].item())

            # Live price (in-progress candle) for monitoring open positions
            live_price = float(df.iloc[-1]['Close'].item())

            # Track any active positions first
            if ticker in active_positions:
                monitor_active_positions(ticker, live_price, ema20)
                continue

            # ── BREAKOUT DECISION MATRIX ──────────────────────────────

            # FIX 1: EMA trend alignment (now reliable with 1mo of 15m data)
            trend_aligned = ema20 > ema50 > ema200

            # FIX 2: Detect crossover within the last 3 closed candles instead
            #         of requiring exact crossover at the current candle.
            #         Also accept price holding above EMA20 with rising EMA20
            #         as a continuation breakout signal.
            recent_crossover = _detect_recent_crossover(df, lookback=3)
            ema20_rising = float(df.iloc[-2]['EMA20'].item()) > float(df.iloc[-4]['EMA20'].item())
            price_above_ema = price > ema20
            price_breakout = recent_crossover or (price_above_ema and ema20_rising)

            # FIX 3: Volume threshold lowered from 1.5x to 1.2x.
            #         1.5x is too strict for 15m candles — most normal trading
            #         candles don't reach that level outside market open/close.
            volume_confirmed = volume > (1.2 * vol_ma)

            # FIX 4: RSI now uses Wilder's smoothing (see TechnicalIndicatorEngine),
            #         so the 50-70 range maps correctly to standard RSI charts.
            momentum_bullish = 50 <= rsi <= 70

            # Diagnostic log
            logger.info(
                f"[SCAN] {ticker:12} | Price: {price:8.2f} | EMA20: {ema20:8.2f} | "
                f"RSI: {rsi:5.1f} | Trend: {trend_aligned} | Breakout: {price_breakout} | "
                f"Volume: {volume_confirmed} | Momentum: {momentum_bullish}"
            )

            if trend_aligned and price_breakout and volume_confirmed and momentum_bullish:
                # Volatility-adjusted targets
                stop_loss = price - (1.5 * atr)
                target_1 = price + (2.0 * atr)
                target_2 = price + (3.5 * atr)
                target_3 = price + (5.0 * atr)

                risk = price - stop_loss
                reward = target_2 - price
                risk_reward_ratio = reward / (risk if risk > 0 else 1e-5)

                if risk_reward_ratio >= 2.0:
                    active_positions[ticker] = {
                        "entry": price,
                        "sl": stop_loss,
                        "initial_sl": stop_loss,
                        "t1": target_1,
                        "t2": target_2,
                        "t3": target_3,
                        "peak": price,
                        "status": "HEALTHY",
                        "market": market_category,
                        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    }

                    ExcelDatabaseManager.save_positions(active_positions)

                    TelegramNotifier.send_notification(
                        f"🟢 *HIGH-CONVICTION TRADE SETUP* 🟢\n\n"
                        f"Asset: *{ticker}* ({market_category})\n"
                        f"Trigger Price: *{price:.2f}*\n\n"
                        f"🎯 Target 1 (Scalp): {target_1:.2f}\n"
                        f"🎯 Target 2 (Swing): {target_2:.2f}\n"
                        f"🎯 Target 3 (Extended): {target_3:.2f}\n"
                        f"🛡️ Stop Loss (ATR): {stop_loss:.2f}\n\n"
                        f"📊 Risk-Reward: *1:{risk_reward_ratio:.1f}*\n"
                        f"📈 RSI: {rsi:.1f} | Volume: {(volume / vol_ma):.1f}x MA\n\n"
                        f"Breakout above EMA20 backed by volume on trend-supported structure."
                    )


if __name__ == "__main__":
    logger.info("==============================================")
    logger.info("   ZENTRO ACTIVE MARKET ANALYST INITIALIZED   ")
    logger.info("==============================================")

    active_positions = ExcelDatabaseManager.load_positions()

    TelegramNotifier.send_notification(
        f"🚀 *Zentro Trading Analyst Online (Persistent Mode)!*\n\n"
        f"Loaded *{len(active_positions)}* active trades from spreadsheet.\n\n"
        f"Global watchlists successfully mapped:\n"
        f"🇮🇳 *India Stock Markets*\n"
        f"🇺🇸 *USA Stock Markets*\n"
        f"🇨🇳 *China Stock Markets*\n"
        f"🪙 *Crypto & Digital Currencies (24/7)*"
    )

    try:
        while True:
            scan_markets_for_opportunities()
            logger.info("Scan completed. Next check in 15 seconds...")
            time.sleep(15)
    except KeyboardInterrupt:
        logger.info("System gracefully terminated by administrator.")
