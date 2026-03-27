import os
import time
import requests
import threading
from dotenv import load_dotenv
from db.connection import execute_statement
from app.agents.orchestrator import resume_after_funding

load_dotenv()

class SingleBotPoller:
    def __init__(self, bot_token):
        self.bot_token = bot_token
        self.offset = 0
        self.running = False

    def handle_callback(self, callback_query):
        data = callback_query.get("data", "")
        chat_id = callback_query["message"]["chat"]["id"]
        msg_id = callback_query["message"]["message_id"]
        
        if data.startswith("approve|"):
            _, wf_id, pmt_id = data.split("|")
            print(f"[POLLER-{self.bot_token[:5]}] Remote Approval Received: WF={wf_id}, PMT={pmt_id}")
            
            # Execute resume logic
            result = resume_after_funding(wf_id, pmt_id)
            
            # 1. Answer Callback
            requests.post(f"https://api.telegram.org/bot{self.bot_token}/answerCallbackQuery", 
                          json={"callback_query_id": callback_query["id"], "text": "✅ Payment Approved!"})
            
            # 2. Edit Message
            new_text = callback_query["message"]["text"] + "\n\n✅ *APPROVED REMOTELY*"
            requests.post(f"https://api.telegram.org/bot{self.bot_token}/editMessageText", 
                          json={"chat_id": chat_id, "message_id": msg_id, "text": new_text, "parse_mode": "Markdown"})

    def handle_message(self, message):
        """Handle inbound text messages from account holders."""
        chat_id = str(message["chat"]["id"])
        text = message.get("text", "").strip()
        
        if not text or text.startswith("/start"):
            return
        
        # Reverse lookup: chat_id -> account_id
        from db.connection import execute_query as eq
        from app.services.telegram_service import BOT_MAP
        
        # Find the bot name for this token
        bot_name = None
        for name, token in BOT_MAP.items():
            if token == self.bot_token:
                bot_name = name
                break
        
        # Look up by chat_id first, then also check bot_token name
        acc_res = eq("SELECT account_id FROM GLD_CUSTOMER_ACCOUNTS WHERE telegram_chat_id = :1", (chat_id,))
        if not acc_res and bot_name:
            acc_res = eq("SELECT account_id FROM GLD_CUSTOMER_ACCOUNTS WHERE telegram_bot_token = :1", (bot_name,))
        
        if acc_res:
            account_id = acc_res[0][0]
            print(f"[INBOUND] Chat {chat_id} -> Account {account_id}: '{text}'")
            from app.agents.orchestrator import handle_inbound_request
            handle_inbound_request(account_id, chat_id, self.bot_token, text)
        else:
            # Unrecognized sender
            requests.post(f"https://api.telegram.org/bot{self.bot_token}/sendMessage",
                          json={"chat_id": chat_id, "text": "⚠️ Your account is not linked to this bot. Please contact support."})

    def handle_photo(self, message):
        """Handle incoming photo uploads for KYC verification."""
        chat_id = str(message["chat"]["id"])
        print(f"[POLLER] Photo upload detected from {chat_id}")
        
        # Reverse lookup: chat_id -> account_id
        from db.connection import execute_query as eq
        acc_res = eq("SELECT account_id FROM GLD_CUSTOMER_ACCOUNTS WHERE telegram_chat_id = :1", (chat_id,))
        if acc_res:
            payer_acc = acc_res[0][0]
            # Find the active PENDING_KYC workflow
            from db.connection import execute_query as eq2
            wf_res = eq2("SELECT workflow_id, case_id FROM AGT_AGENT_TRACE WHERE case_id IN (SELECT payment_id FROM SRC_PAYMENTS_RAW WHERE payer_account = :1) AND status = 'AWAITING' FETCH FIRST 1 ROW ONLY", (payer_acc,))
            
            if wf_res:
                wf_id, pmt_id = wf_res[0]
                print(f"[KYC AGENT] Processing photo for {payer_acc}. Resuming WF {wf_id}")
                from app.agents.orchestrator import resume_after_kyc
                resume_after_kyc(wf_id, pmt_id)
                
                # Feedback to user
                requests.post(f"https://api.telegram.org/bot{self.bot_token}/sendMessage",
                              json={"chat_id": chat_id, "text": "📸 *Document Received*\n\nOur KYC AI Agent is verifying your document. Payments will be unblocked shortly.", "parse_mode": "Markdown"})
            else:
                requests.post(f"https://api.telegram.org/bot{self.bot_token}/sendMessage",
                              json={"chat_id": chat_id, "text": "✅ Your KYC is already current or no pending verification found."})

    def poll(self):
        print(f"[POLLER] Starting thread for Bot: {self.bot_token[:10]}...")
        self.running = True
        while self.running:
            try:
                url = f"https://api.telegram.org/bot{self.bot_token}/getUpdates"
                params = {"offset": self.offset, "timeout": 20}
                response = requests.get(url, params=params, timeout=25)
                updates = response.json().get("result", [])
                
                for update in updates:
                    self.offset = update["update_id"] + 1
                    if "callback_query" in update:
                        self.handle_callback(update["callback_query"])
                    elif "message" in update:
                        msg = update["message"]
                        if "photo" in msg:
                            self.handle_photo(msg)
                        elif "text" in msg:
                            self.handle_message(msg)
            except Exception as e:
                print(f"[POLLER ERROR] Bot {self.bot_token[:5]}: {e}")
                time.sleep(10)

class MultiBotLitePoller:
    def __init__(self):
        self.pollers = {}

    def start_in_background(self):
        # 1. Get default token
        default_token = os.getenv("TELEGRAM_BOT_TOKEN")
        tokens = set()
        if default_token: tokens.add(default_token)
        
        # 2. Get tokens/names from DB
        from db.connection import execute_query
        from app.services.telegram_service import BOT_MAP
        db_bots = execute_query("SELECT DISTINCT telegram_bot_token FROM GLD_CUSTOMER_ACCOUNTS WHERE telegram_bot_token IS NOT NULL")
        for (bot_ref,) in db_bots:
            # Resolve name to token if it exists in map, else assume it's a token
            token = BOT_MAP.get(bot_ref, bot_ref)
            tokens.add(token)
            
        print(f"[POLLER MANAGER] Identified {len(tokens)} unique bots to poll.")
        
        for token in tokens:
            if token not in self.pollers:
                poller = SingleBotPoller(token)
                self.pollers[token] = poller
                thread = threading.Thread(target=poller.poll, daemon=True)
                thread.start()

tg_poller = MultiBotLitePoller()
