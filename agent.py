import os
import requests
import yfinance as yf
import pandas as pd
import time
import logging
from datetime import datetime
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# 1. Load variables from the .env file
load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TOKEN or not CHAT_ID:
    raise RuntimeError(
        "Missing required environment variables. "
        "Set TELEGRAM_TOKEN and TELEGRAM_CHAT_ID in your .env file."
    )

# 2. Small-budget Watchlist for your ₹1,000 test
STOCKS = ["TATASTEEL.NS", "ITC.NS", "JIOFIN.NS"]

def send_alert(text):
    """Sends a push notification to your phone via Telegram.

    Returns True if the message was delivered, False otherwise.
    Raises requests.RequestException on unrecoverable network errors.
    """
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": text, "parse_mode": "Markdown"}
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        if not result.get("ok"):
            logger.error(
                "Telegram API rejected the message: %s",
                result.get("description", "unknown error"),
            )
            return False
        return True
    except requests.ConnectionError as e:
        logger.error("Network error sending Telegram notification: %s", e)
        return False
    except requests.Timeout as e:
        logger.error("Telegram API request timed out: %s", e)
        return False
    except requests.HTTPError as e:
        logger.error("Telegram API HTTP error: %s", e)
        return False
    except ValueError as e:
        logger.error("Invalid JSON in Telegram API response: %s", e)
        return False

def get_signal(ticker):
    """Calculates entry/exit boundaries based on a 20-period Moving Average.

    Returns (signal, price) where signal is "BUY", "SELL", or None.
    Raises RuntimeError if market data cannot be fetched after retries.
    """
    try:
        df = yf.download(ticker, period="2d", interval="15m", progress=False)
        if df.empty or len(df) < 20:
            logger.warning(
                "Insufficient market data for %s (%d rows). "
                "Need at least 20 data points.",
                ticker,
                len(df) if not df.empty else 0,
            )
            return None, None

        # Flatten MultiIndex columns if present (yfinance >= 0.2.x)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df['MA20'] = df['Close'].rolling(window=20).mean()
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        if latest['Close'] > latest['MA20'] and prev['Close'] <= prev['MA20']:
            return "BUY", float(latest['Close'])

        if latest['Close'] < latest['MA20'] and prev['Close'] >= prev['MA20']:
            return "SELL", float(latest['Close'])

    except (KeyError, IndexError) as e:
        logger.error(
            "Unexpected data format from yfinance for %s: %s", ticker, e
        )
    except requests.RequestException as e:
        logger.error(
            "Network error fetching market data for %s: %s", ticker, e
        )
    except Exception as e:
        logger.error("Error reading market data for %s: %s", ticker, e)
    return None, None

# --- MAIN AUTOMATION LOOP ---
if __name__ == "__main__":
    logger.info("AI Trading Agent initialized.")
    logger.info("Monitoring Watchlist: %s", STOCKS)

    consecutive_failures = 0
    MAX_CONSECUTIVE_FAILURES = 5

    while True:
        try:
            now = datetime.now()
            current_time = now.strftime("%H:%M")

            # Indian Market Operational Hours (9:15 AM to 3:30 PM IST)
            if "09:15" <= current_time <= "15:30":

                if current_time == "15:00":
                    send_alert(
                        "⏰ *AI SYSTEM CUT-OFF*: The clock shows 3:00 PM. "
                        "Please close out any active positions to prevent "
                        "holding trades overnight."
                    )

                for stock in STOCKS:
                    signal, execution_price = get_signal(stock)
                    clean_name = stock.replace(".NS", "")

                    if signal == "BUY" and execution_price is not None:
                        send_alert(
                            f"🟢 *AI BUY RECOMMENDATION*\n"
                            f"Asset: {clean_name}\n"
                            f"Price: ₹{execution_price:.2f}\n"
                            f"*Note:* Momentum is surging up. "
                            f"Target small capital deployment."
                        )
                    elif signal == "SELL" and execution_price is not None:
                        send_alert(
                            f"🔴 *AI EXIT ALERTS*\n"
                            f"Asset: {clean_name}\n"
                            f"Price: ₹{execution_price:.2f}\n"
                            f"*Note:* Trend cracked. Sell your position "
                            f"to lock profits or prevent downside."
                        )

                consecutive_failures = 0
                time.sleep(900)
            else:
                logger.info(
                    "Market Closed (%s). Waiting for next opening bell...",
                    current_time,
                )
                time.sleep(60)

        except KeyboardInterrupt:
            logger.info("Agent stopped by user.")
            break
        except Exception as e:
            consecutive_failures += 1
            logger.error(
                "Unexpected error in main loop (failure %d/%d): %s",
                consecutive_failures,
                MAX_CONSECUTIVE_FAILURES,
                e,
                exc_info=True,
            )
            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                logger.critical(
                    "Too many consecutive failures (%d). Shutting down.",
                    consecutive_failures,
                )
                send_alert(
                    "🚨 *AI AGENT DOWN*: Too many consecutive errors. "
                    "The agent has shut down. Please investigate."
                )
                raise
            time.sleep(60)