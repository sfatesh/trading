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

from telegram_utils import send_telegram_message

if __name__ == "__main__":
    message_to_send = (
        "🚀 *Zentro Agent: Connection Verified!*\n\n"
        "Your Python environment, VS Code project workspace, and secure `.env` "
        "variables are completely linked to this chat window. Ready for monitoring!"
    )

    send_telegram_message(message_to_send, verbose=True)
