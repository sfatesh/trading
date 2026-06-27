import requests

from config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID


def send_telegram_message(text, verbose=False):
    """Sends a text message to the configured Telegram chat."""
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
    }

    if verbose:
        print("Transmitting message package to Telegram servers...")

    try:
        response = requests.post(url, json=payload)
        result = response.json()

        if verbose:
            if result.get("ok"):
                print("Success! Check your phone. The message landed safely.")
            else:
                print(
                    f"Telegram rejected the message. Error details: "
                    f"{result.get('description')}"
                )

        return result.get("ok", False)
    except Exception as e:
        print(f"Network error sending Telegram notification: {e}")
        return False
