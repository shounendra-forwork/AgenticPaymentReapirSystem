import os
import requests
from dotenv import load_dotenv

load_dotenv()

# Bot Name mapping for security (Don't store tokens in DB)
BOT_MAP = {
    "customer_prs_bot": "8744301373:AAHvJUpmociV5pxYZLxmdXeAUHn7kQl2aII",
    "customer_prs_2_bot": "8632698860:AAGA5LMkooh3OXrgqUFE7Wz2RoR-RWeH_BI"
}

class TelegramService:
    def __init__(self):
        self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        self.chat_id = os.getenv("TELEGRAM_CHAT_ID")
        self.enabled = bool(self.bot_token and self.chat_id)

    def send_message(self, text, wf_id=None, pmt_id=None, bot_token=None, chat_id=None):
        """Sends a notification with an inline Approve button."""
        # Resolve bot name to token if needed
        actual_token = bot_token
        if bot_token in BOT_MAP:
            actual_token = BOT_MAP[bot_token]
            
        # Use .env credentials by default to ensure local testing works
        active_token = self.bot_token or actual_token
        active_chat = self.chat_id or chat_id
        
        if not active_token or not active_chat:
            print(f"[MOCK TELEGRAM] No credentials found. Message: {text}")
            return False

        url = f"https://api.telegram.org/bot{active_token}/sendMessage"
        
        reply_markup = {
            "inline_keyboard": [[
                {"text": "✅ Approve Top-up", "callback_data": f"approve|{wf_id}|{pmt_id}"}
            ]]
        } if wf_id and pmt_id else None

        payload = {
            "chat_id": active_chat,
            "text": f"🔔 *PRS ALERT: HUMAN ACTION REQUIRED*\n\n{text}",
            "parse_mode": "Markdown",
            "reply_markup": reply_markup
        }
        
        try:
            response = requests.post(url, json=payload, timeout=5)
            response.raise_for_status()
            return True
        except Exception as e:
            print(f"[TELEGRAM ERROR] {e}")
            return False

telegram_service = TelegramService()
