# import requests

# TOKEN = "8944044800:AAGlDsL12KQ5ejKcpbnJoJX7YHIYlWiPwts"
# url = f"https://api.telegram.org/bot{TOKEN}/getUpdates"

# print("Checking Telegram servers for your ID...")
# try:
#     response = requests.get(url).json()
#     if response.get("result"):
#         # Extracts your ID automatically from the latest message
#         chat_id = response["result"][-1]["message"]["chat"]["id"]
#         first_name = response["result"][-1]["message"]["chat"]["first_name"]
#         print(f"\n✅ SUCCESS FOUND!")
#         print(f"Your Name: {first_name}")
#         print(f"YOUR ACTUAL CHAT ID: {chat_id}")
#         print(f"\nCopy that number and put it in your .env file!")
#     else:
#         print("\n❌ System connected, but the database is empty.")
#         print("👉 FIX: Open Telegram on your phone, go to @AskZentroBot, type 'Hello' and send it. Then run this script again!")
# except Exception as e:
#     print(f"Network Error: {e}")
import os
import logging
import requests
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# 1. Pull the saved credentials from your secure .env file
load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

if not TOKEN or not CHAT_ID:
    raise RuntimeError(
        "Missing required environment variables. "
        "Set TELEGRAM_TOKEN and TELEGRAM_CHAT_ID in your .env file."
    )

def send_normal_message(text_content):
    """Sends a standard text payload straight to your phone.

    Returns True if the message was delivered, False otherwise.
    """
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": text_content,
        "parse_mode": "Markdown",
    }

    logger.info("Transmitting message package to Telegram servers...")
    try:
        response = requests.post(url, json=payload, timeout=30)
        response.raise_for_status()
    except requests.ConnectionError as e:
        logger.error("Could not connect to Telegram servers: %s", e)
        return False
    except requests.Timeout as e:
        logger.error("Telegram API request timed out: %s", e)
        return False
    except requests.HTTPError as e:
        logger.error("Telegram API HTTP error: %s", e)
        return False

    try:
        result = response.json()
    except ValueError as e:
        logger.error("Invalid JSON in Telegram API response: %s", e)
        return False

    if result.get("ok"):
        logger.info("Success! The message was delivered.")
        return True

    logger.error(
        "Telegram rejected the message: %s",
        result.get("description", "unknown error"),
    )
    return False

if __name__ == "__main__":
    # Define what you want your normal message to say
    message_to_send = (
        "🚀 *Zentro Agent: Connection Verified!*\n\n"
        "Your Python environment, VS Code project workspace, and secure `.env` "
        "variables are completely linked to this chat window. Ready for monitoring!"
    )
    
    send_normal_message(message_to_send)