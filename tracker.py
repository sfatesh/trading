# ═══════════════════════════════════════════════════════
# Multi-Market Asset Tracker
# Monitors India, US, China, and Crypto markets
# Trailing buy logic + Portfolio exit logic
# Excel persistence + Telegram alerts
# ═══════════════════════════════════════════════════════
# pip install yfinance pandas openpyxl requests
# ═══════════════════════════════════════════════════════

import time
import logging
from datetime import datetime

import pandas as pd
import requests
import yfinance as yf

# ═══════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════

CONFIG = {
    "EXCEL_FILE": "watchlist.xlsx",
    "TELEGRAM_BOT_TOKEN": "YOUR_BOT_TOKEN_HERE",
    "TELEGRAM_CHAT_ID": "YOUR_CHAT_ID_HERE",
    "LOOP_INTERVAL": 300,
    "LOG_FILE": "tracker.log",
}

# ═══════════════════════════════════════════════════════
# CURRENCY SYMBOLS BY MARKET
# ═══════════════════════════════════════════════════════

CURRENCY_SYMBOLS = {
    "India": "₹",
    "US": "$",
    "China": "¥",
    "Crypto": "$",
}

# ═══════════════════════════════════════════════════════
# COLUMN DEFINITIONS
# ═══════════════════════════════════════════════════════

WATCHLIST_COLUMNS = [
    "Asset_Name",
    "Ticker",
    "Market",
    "Target_Buy_Price",
    "Last_Checked_Price",
    "Status",
]

PORTFOLIO_COLUMNS = [
    "Asset_Name",
    "Ticker",
    "Market",
    "Buy_Price",
    "Target_Price",
    "Stop_Loss_Price",
    "Current_Price",
    "Status",
]

# ═══════════════════════════════════════════════════════
# LOGGING SETUP
# ═══════════════════════════════════════════════════════

logger = logging.getLogger("tracker")
logger.setLevel(logging.DEBUG)

formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s",
                              datefmt="%Y-%m-%d %H:%M:%S")

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

file_handler = logging.FileHandler(CONFIG["LOG_FILE"])
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# ═══════════════════════════════════════════════════════
# PRICE FETCHING
# ═══════════════════════════════════════════════════════


def get_live_price(ticker: str) -> float | None:
    """Fetch the latest price for a ticker via yfinance.

    Tries fast_info['last_price'] first, then falls back to
    the last Close from 1-day history. Returns None on failure.
    """
    try:
        t = yf.Ticker(ticker)
        try:
            price = t.fast_info["last_price"]
            if price is not None and price > 0:
                logger.info("Fetched price for %s via fast_info: %s", ticker, price)
                return float(price)
        except (KeyError, AttributeError, TypeError):
            pass

        hist = t.history(period="1d")
        if hist is not None and not hist.empty:
            price = float(hist["Close"].iloc[-1])
            logger.info("Fetched price for %s via history: %s", ticker, price)
            return price

        logger.warning("No price data returned for %s", ticker)
        return None
    except Exception as exc:
        logger.error("Error fetching price for %s: %s", ticker, exc)
        return None


# ═══════════════════════════════════════════════════════
# TELEGRAM ALERTS
# ═══════════════════════════════════════════════════════


def send_telegram_alert(message: str) -> None:
    """Send a Markdown-formatted message via Telegram Bot API."""
    url = (
        f"https://api.telegram.org/bot{CONFIG['TELEGRAM_BOT_TOKEN']}/sendMessage"
    )
    payload = {
        "chat_id": CONFIG["TELEGRAM_CHAT_ID"],
        "text": message,
        "parse_mode": "Markdown",
    }
    try:
        resp = requests.post(url, json=payload, timeout=15)
        if resp.ok and resp.json().get("ok"):
            logger.info("Telegram alert sent successfully.")
        else:
            logger.warning("Telegram API response: %s", resp.text)
    except Exception as exc:
        logger.error("Failed to send Telegram alert: %s", exc)


def _currency(market: str) -> str:
    return CURRENCY_SYMBOLS.get(market, "$")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_watchlist_alert(
    header: str,
    asset_name: str,
    market: str,
    ticker: str,
    target: float,
    current: float,
    prev: float,
) -> str:
    c = _currency(market)
    return (
        f"{header}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🏷 Asset   : {asset_name} ({market})\n"
        f"📌 Ticker  : {ticker}\n"
        f"🎯 Target  : {c}{target:,.2f}\n"
        f"💰 Current : {c}{current:,.2f}\n"
        f"📊 Prev    : {c}{prev:,.2f}\n"
        f"⏰ Time    : {_now_str()}"
    )


def build_portfolio_alert(
    header: str,
    asset_name: str,
    market: str,
    ticker: str,
    buy_price: float,
    target_price: float,
    current: float,
    stop_loss: float,
) -> str:
    c = _currency(market)
    return (
        f"{header}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🏷 Asset      : {asset_name} ({market})\n"
        f"📌 Ticker     : {ticker}\n"
        f"💵 Buy Price  : {c}{buy_price:,.2f}\n"
        f"🎯 Target     : {c}{target_price:,.2f}\n"
        f"💰 Current    : {c}{current:,.2f}\n"
        f"📉 Stop Loss  : {c}{stop_loss:,.2f}\n"
        f"⏰ Time       : {_now_str()}"
    )


# ═══════════════════════════════════════════════════════
# EXCEL PERSISTENCE
# ═══════════════════════════════════════════════════════


def _ensure_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Add any missing columns with sensible defaults."""
    for col in columns:
        if col not in df.columns:
            if col in ("Last_Checked_Price", "Current_Price"):
                df[col] = 0.0
            elif col == "Status":
                df[col] = ""
            else:
                df[col] = ""
    return df[columns]


def load_excel() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load watchlist and portfolio DataFrames from the Excel file.

    Creates the file with empty sheets if it does not exist.
    """
    excel_path = CONFIG["EXCEL_FILE"]
    try:
        watchlist_df = pd.read_excel(
            excel_path, sheet_name="Watchlist", engine="openpyxl"
        )
        watchlist_df = _ensure_columns(watchlist_df, WATCHLIST_COLUMNS)
    except Exception:
        logger.info("Watchlist sheet not found or unreadable; creating empty DataFrame.")
        watchlist_df = pd.DataFrame(columns=WATCHLIST_COLUMNS)

    try:
        portfolio_df = pd.read_excel(
            excel_path, sheet_name="Portfolio", engine="openpyxl"
        )
        portfolio_df = _ensure_columns(portfolio_df, PORTFOLIO_COLUMNS)
    except Exception:
        logger.info("Portfolio sheet not found or unreadable; creating empty DataFrame.")
        portfolio_df = pd.DataFrame(columns=PORTFOLIO_COLUMNS)

    return watchlist_df, portfolio_df


def save_excel(watchlist_df: pd.DataFrame, portfolio_df: pd.DataFrame) -> None:
    """Persist both DataFrames back to the Excel file."""
    try:
        with pd.ExcelWriter(
            CONFIG["EXCEL_FILE"], engine="openpyxl", mode="w"
        ) as writer:
            watchlist_df.to_excel(writer, sheet_name="Watchlist", index=False)
            portfolio_df.to_excel(writer, sheet_name="Portfolio", index=False)
        logger.info("Excel file saved: %s", CONFIG["EXCEL_FILE"])
    except Exception as exc:
        logger.error("Failed to save Excel file: %s", exc)


# ═══════════════════════════════════════════════════════
# SAMPLE DATA HELPER
# ═══════════════════════════════════════════════════════


def create_sample_excel() -> None:
    """Create a sample watchlist.xlsx with demo data for testing."""
    watchlist_data = [
        {"Asset_Name": "Reliance", "Ticker": "RELIANCE.NS", "Market": "India",
         "Target_Buy_Price": 2400, "Last_Checked_Price": 0, "Status": "Watching"},
        {"Asset_Name": "Apple", "Ticker": "AAPL", "Market": "US",
         "Target_Buy_Price": 175, "Last_Checked_Price": 0, "Status": "Watching"},
        {"Asset_Name": "BTC", "Ticker": "BTC-USD", "Market": "Crypto",
         "Target_Buy_Price": 60000, "Last_Checked_Price": 0, "Status": "Watching"},
        {"Asset_Name": "Kweichow", "Ticker": "600519.SS", "Market": "China",
         "Target_Buy_Price": 1500, "Last_Checked_Price": 0, "Status": "Watching"},
    ]

    portfolio_data = [
        {"Asset_Name": "Infosys", "Ticker": "INFY.NS", "Market": "India",
         "Buy_Price": 1400, "Target_Price": 1600, "Stop_Loss_Price": 1300,
         "Current_Price": 0, "Status": "Holding"},
        {"Asset_Name": "Tesla", "Ticker": "TSLA", "Market": "US",
         "Buy_Price": 220, "Target_Price": 280, "Stop_Loss_Price": 190,
         "Current_Price": 0, "Status": "Holding"},
        {"Asset_Name": "ETH", "Ticker": "ETH-USD", "Market": "Crypto",
         "Buy_Price": 2800, "Target_Price": 3500, "Stop_Loss_Price": 2400,
         "Current_Price": 0, "Status": "Holding"},
    ]

    watchlist_df = pd.DataFrame(watchlist_data, columns=WATCHLIST_COLUMNS)
    portfolio_df = pd.DataFrame(portfolio_data, columns=PORTFOLIO_COLUMNS)
    save_excel(watchlist_df, portfolio_df)
    logger.info("Sample Excel file created: %s", CONFIG["EXCEL_FILE"])


# ═══════════════════════════════════════════════════════
# TRAILING BUY LOGIC (Watchlist)
# ═══════════════════════════════════════════════════════


def process_watchlist(watchlist_df: pd.DataFrame) -> pd.DataFrame:
    """Apply trailing-buy logic to every 'Watching' row."""
    for idx, row in watchlist_df.iterrows():
        if row["Status"] != "Watching":
            continue

        ticker = row["Ticker"]
        live_price = get_live_price(ticker)
        if live_price is None:
            logger.warning("Skipping %s — price unavailable.", ticker)
            continue

        target = float(row["Target_Buy_Price"])
        prev = float(row["Last_Checked_Price"])
        asset_name = row["Asset_Name"]
        market = row["Market"]

        if live_price > target:
            # Still above target — just track
            watchlist_df.at[idx, "Last_Checked_Price"] = live_price

        elif prev == 0 or prev > target:
            # First time crossing below target
            watchlist_df.at[idx, "Last_Checked_Price"] = live_price
            watchlist_df.at[idx, "Status"] = "Triggered"
            msg = build_watchlist_alert(
                "📉 TRAILING BUY TRIGGERED",
                asset_name, market, ticker, target, live_price, prev,
            )
            send_telegram_alert(msg)
            logger.info("TRAILING BUY TRIGGERED for %s at %s", ticker, live_price)

        else:
            # Already below target — check direction
            if live_price < prev:
                watchlist_df.at[idx, "Last_Checked_Price"] = live_price
                msg = build_watchlist_alert(
                    "🔻 STILL FALLING – WAIT",
                    asset_name, market, ticker, target, live_price, prev,
                )
                send_telegram_alert(msg)
                logger.info("STILL FALLING for %s: %s -> %s", ticker, prev, live_price)

            elif live_price > prev:
                watchlist_df.at[idx, "Last_Checked_Price"] = live_price
                watchlist_df.at[idx, "Status"] = "Alerted"
                msg = build_watchlist_alert(
                    "🟢 REVERSAL DETECTED – CONSIDER BUYING",
                    asset_name, market, ticker, target, live_price, prev,
                )
                send_telegram_alert(msg)
                logger.info("REVERSAL DETECTED for %s: %s -> %s", ticker, prev, live_price)

            else:
                # Price unchanged — update silently
                watchlist_df.at[idx, "Last_Checked_Price"] = live_price

    return watchlist_df


# ═══════════════════════════════════════════════════════
# PORTFOLIO EXIT LOGIC
# ═══════════════════════════════════════════════════════


def process_portfolio(portfolio_df: pd.DataFrame) -> pd.DataFrame:
    """Check exit conditions for every 'Holding' row."""
    for idx, row in portfolio_df.iterrows():
        if row["Status"] != "Holding":
            continue

        ticker = row["Ticker"]
        live_price = get_live_price(ticker)
        if live_price is None:
            logger.warning("Skipping %s — price unavailable.", ticker)
            continue

        portfolio_df.at[idx, "Current_Price"] = live_price

        target_price = float(row["Target_Price"])
        stop_loss = float(row["Stop_Loss_Price"])
        buy_price = float(row["Buy_Price"])
        asset_name = row["Asset_Name"]
        market = row["Market"]

        if live_price >= target_price:
            portfolio_df.at[idx, "Status"] = "Target Hit"
            msg = build_portfolio_alert(
                "🎯 TARGET HIT – BOOK PROFIT",
                asset_name, market, ticker,
                buy_price, target_price, live_price, stop_loss,
            )
            send_telegram_alert(msg)
            logger.info("TARGET HIT for %s at %s", ticker, live_price)

        elif live_price <= stop_loss:
            portfolio_df.at[idx, "Status"] = "Stop Loss Hit"
            msg = build_portfolio_alert(
                "🛑 STOP LOSS HIT – EXIT IMMEDIATELY",
                asset_name, market, ticker,
                buy_price, target_price, live_price, stop_loss,
            )
            send_telegram_alert(msg)
            logger.info("STOP LOSS HIT for %s at %s", ticker, live_price)

        else:
            logger.debug("No exit signal for %s — current: %s", ticker, live_price)

    return portfolio_df


# ═══════════════════════════════════════════════════════
# MAIN LOOP
# ═══════════════════════════════════════════════════════


def main() -> None:
    logger.info("🚀 Tracker started")

    # Create sample file if it doesn't exist
    import os
    if not os.path.exists(CONFIG["EXCEL_FILE"]):
        logger.info("Excel file not found — creating sample data.")
        create_sample_excel()

    try:
        while True:
            logger.info("🔄 Loop started at %s", _now_str())

            watchlist_df, portfolio_df = load_excel()

            watchlist_df = process_watchlist(watchlist_df)
            portfolio_df = process_portfolio(portfolio_df)

            save_excel(watchlist_df, portfolio_df)

            logger.info("✅ Loop complete. Sleeping %d seconds.",
                        CONFIG["LOOP_INTERVAL"])
            time.sleep(CONFIG["LOOP_INTERVAL"])

    except KeyboardInterrupt:
        logger.info("🛑 Tracker stopped by user (KeyboardInterrupt).")


if __name__ == "__main__":
    main()
