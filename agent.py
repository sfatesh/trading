import time
from datetime import datetime

import yfinance as yf

from telegram_utils import send_telegram_message

# Small-budget Watchlist for your ₹1,000 test
STOCKS = ["TATASTEEL.NS", "ITC.NS", "JIOFIN.NS"]


def get_signal(ticker):
    """Calculates entry/exit boundaries based on a 20-period Moving Average."""
    try:
        df = yf.download(ticker, period="2d", interval="15m", progress=False)
        if df.empty or len(df) < 20:
            return None, None

        df['MA20'] = df['Close'].rolling(window=20).mean()
        latest = df.iloc[-1]
        prev = df.iloc[-2]

        if latest['Close'] > latest['MA20'] and prev['Close'] <= prev['MA20']:
            return "BUY", latest['Close']

        elif latest['Close'] < latest['MA20'] and prev['Close'] >= prev['MA20']:
            return "SELL", latest['Close']

    except Exception as e:
        print(f"Error reading market data for {ticker}: {e}")
    return None, None


# --- MAIN AUTOMATION LOOP ---
if __name__ == "__main__":
    print("AI Trading Agent initialized inside VS Code.")
    print("Monitoring Watchlist:", STOCKS)
    print("--- Running in the background ---")

    while True:
        now = datetime.now()
        current_time = now.strftime("%H:%M")

        # Indian Market Operational Hours (9:15 AM to 3:30 PM IST)
        if "09:15" <= current_time <= "15:30":

            # Forced exit warning at 3:00 PM to close intraday trades safely
            if current_time == "15:00":
                send_telegram_message(
                    "*AI SYSTEM CUT-OFF*: The clock shows 3:00 PM. "
                    "Please close out any active positions to prevent "
                    "holding trades overnight."
                )

            for stock in STOCKS:
                signal, execution_price = get_signal(stock)
                clean_name = stock.replace(".NS", "")

                if signal == "BUY":
                    send_telegram_message(
                        f"*AI BUY RECOMMENDATION*\n"
                        f"Asset: {clean_name}\n"
                        f"Price: ₹{execution_price:.2f}\n"
                        f"*Note:* Momentum is surging up. "
                        f"Target small capital deployment."
                    )
                elif signal == "SELL":
                    send_telegram_message(
                        f"*AI EXIT ALERT*\n"
                        f"Asset: {clean_name}\n"
                        f"Price: ₹{execution_price:.2f}\n"
                        f"*Note:* Trend cracked. Sell your position to "
                        f"lock profits or prevent downside."
                    )

            time.sleep(900)
        else:
            print(f"Market Closed ({current_time}). Waiting for next opening bell...")
            time.sleep(60)
