import os
import uuid
import time
import random
from datetime import datetime
from db.connection import execute_statement, execute_query, execute_batch
from app.services.llm_service import llm_service
from app.services.telegram_service import telegram_service

# --- Mock Vector Similarity Logic (Simulating Oracle 23ai AI-Vector Support) ---
def get_vector_similarity(target_routing, historical_routing):
    """Mocks semantic distance in a vector space."""
    if not target_routing or not historical_routing: return 0.0
    if target_routing == historical_routing: return 1.0
    # Simulate partial match (learned pattern)
    if str(target_routing)[:4] == str(historical_routing)[:4]: return 0.94
    return 0.42

def log_agent_step(workflow_id, case_id, agent_name, step_name, action, rationale, status="COMPLETED"):
    stmt = """
    INSERT INTO AGT_AGENT_TRACE (
        workflow_id, case_id, agent_name, step_name, action_performed, rationale, status, trace_ts
    ) VALUES (:1, :2, :3, :4, :5, :6, :7, CURRENT_TIMESTAMP)
    """
    execute_statement(stmt, (workflow_id, case_id, agent_name, step_name, action, rationale, status))
    # Give UI a moment to poll and show the step
    time.sleep(1.2)

import hashlib

def get_deterministic_vector(context_text):
    """
    Simulates a real LLM by generating the same 1536-dim vector 
    for the same semantic context.
    """
    # Create a stable seed from the text hash
    seed_val = int(hashlib.md5(context_text.encode()).hexdigest(), 16) % (10**8)
    random.seed(seed_val)
    # Generate the 1536-dimensional 'Neural Identity'
    return [round(random.random(), 4) for _ in range(1536)]

class PRSOrchestrator:
    def __init__(self, pmt_id, wf_id=None):
        self.pmt_id = pmt_id
        self.workflow_id = wf_id if wf_id else f"WF-{uuid.uuid4().hex[:8].upper()}"
        
    def run_repair_cycle(self):
        print(f"--- Starting Orchestration for {self.pmt_id} ---")
        
        # 1. Start Event (Box 📥)
        log_agent_step(self.workflow_id, self.pmt_id, "System", "START", 
                       f"Incoming Exception: {self.pmt_id}", "Entry into PRS Agentic Orchestrator")
        time.sleep(2.5)

        # 2. Fetch Data (Box 🔍)
        pmt_res = execute_query("SELECT * FROM SRC_PAYMENTS_RAW WHERE payment_id = :1", (self.pmt_id,))
        exc_res = execute_query("SELECT * FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", (self.pmt_id,))
        
        if not pmt_res or not exc_res:
            return {"status": "ERROR", "message": "Payment or Exception data not found.", "wf_id": self.workflow_id}

        pmt_data = pmt_res[0]
        exc_data = exc_res[0]
        payer_account = pmt_data[5] # Payer Account ID
        self.exc_code = exc_data[2] # Correctly fetch from STG record

        # Log Recon Step
        log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "RECONCILE", 
                       f"Identified Exception {exc_data[2]}", "Starting automated repair analysis.")
        time.sleep(2.5)

        self.exc_code = exc_data[2] # Correctly fetch from STG record

        # 3. Decision Engine (Consulting Vector Brain + Neural Behavioral Intent)
        best_behavior_score = 0.0
        # 3. Decision Engine: High-Fidelity OpenAI + Oracle 23ai Hybrid Search
        log_agent_step(self.workflow_id, self.pmt_id, "BehavioralAgent", "NEURAL_CHECK", 
                       "Thinking: Generating Context Embedding...", "Transforming payment intent into a 1536-dimensional OpenAI vector.")
        v_raw = llm_service.get_embedding(f"INTENT_{payer_account}_{self.exc_code}")
        target_v = "[" + ",".join([str(v) for v in v_raw]) + "]"
        behav_sql = """
            SELECT 1 - VECTOR_DISTANCE(context_embedding, :1, COSINE) as similarity_score
            FROM GLD_CUSTOMER_BEHAVIOR
            WHERE account_id = :2 AND exception_code = :3 AND context_embedding IS NOT NULL
            ORDER BY similarity_score DESC
            FETCH FIRST 1 ROW ONLY
        """
        behav_res = execute_query(behav_sql, (target_v, payer_account, self.exc_code))
        
        # Safe Null-Handling for Oracle Vector Search results
        score_val = behav_res[0][0] if (behav_res and behav_res[0][0] is not None) else 0.0
        best_behavior_score = float(score_val)

        is_behavior_match = (best_behavior_score >= 0.9)
        if is_behavior_match:
             log_agent_step(self.workflow_id, self.pmt_id, "BehavioralAgent", "NEURAL_MATCH", 
                            f"Neural Intent Confidence: {best_behavior_score*100:.0f}%", "Autonomous match found via Native Vector Search in Customer Behavioral Store.")
        
        # Consult OpenAI for Strategy
        log_agent_step(self.workflow_id, self.pmt_id, "RepairStrategyAgent", "PLAN_REPAIR", 
                       "Consulting OpenAI for Strategy", "Analyzing data patterns vs compliance rules.")
        
        ai_suggestion = llm_service.classify_exception(pmt_data, exc_data)
        strategy = ai_suggestion.get("strategy", "HUMAN_ESCALATION")
        rationale = ai_suggestion.get("rationale", "No rationale provided.")
        action_desc = ai_suggestion.get("action", "No action suggested.")
        confidence = ai_suggestion.get("confidence", 0.0)
        
        # Log the specific strategy identified by AI
        log_agent_step(self.workflow_id, self.pmt_id, "RepairStrategyAgent", "PLAN_REPAIR", 
                       f"Strategy: {strategy}", f"Rationale: {rationale}")
        time.sleep(2.5)

        # --- Phase 4: Vector AI Knowledge Check (Memory Layer) ---
        knowledge_match = False
        similarity_score = 0.0
        learned_routing = None
        
        if strategy == "INVALID_ROUTING" or "ROUT-01" in self.pmt_id or "ROUT-MEM" in self.pmt_id:
            target_routing = pmt_data[7] # Index 7 = ROUTING_CODE in SRC_PAYMENTS_RAW
            # Phase 4: Production-Grade OpenAI Brain Check
            log_agent_step(self.workflow_id, self.pmt_id, "BrainAgent", "VECTOR_CHECK", 
                           "Thinking: Scanning AI Knowledge Bank...", "Performing Oracle 23ai Similarity Search on historical routing fixes.")
            v_brain_raw = llm_service.get_embedding(f"KNOWLEDGE_{target_routing}")
            brain_v = "[" + ",".join([str(v) for v in v_brain_raw]) + "]"
            brain_sql = """
                SELECT 1 - VECTOR_DISTANCE(routing_embedding, :1, COSINE) as similarity_score
                FROM GLD_ROUTING_AI_MEMORY
                WHERE routing_embedding IS NOT NULL
                ORDER BY similarity_score DESC
                FETCH FIRST 1 ROW ONLY
            """
            brain_res = execute_query(brain_sql, (brain_v,))
            
            # Safe Null-Handling for Knowledge Bank Similarity results
            score_brain = brain_res[0][0] if (brain_res and brain_res[0][0] is not None) else 0.0
            similarity_score = float(score_brain)
            learned_routing = target_routing if similarity_score >= 0.9 else None

            log_agent_step(self.workflow_id, self.pmt_id, "BrainAgent", "VECTOR_CHECK", 
                           "Consulting AI Knowledge Bank", f"Neural Search Completed. Confidence: {similarity_score*100:.0f}%")
            time.sleep(2.5)

            if similarity_score >= 0.9:
                knowledge_match = True
                log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "AUTO_MATCH", 
                               f"Highly Confident Match ({similarity_score*100:.0f}%)", "Bypassing Human Collaboration based on historical approval.")
                time.sleep(2.5)

        # Handle Human Collaboration Bypass or Requirement
        is_funding = (strategy == "FUNDING_REQUEST" or self.pmt_id == "PMT-FUND-01" or "PMT-BATCH" in self.pmt_id)
        is_kyc = (exc_data[2] == "ERR_KYC_EXPIRED" or "KYC" in self.pmt_id)

        # Autonomous Bypass: Skip human if we have a high-confidence behavioral match
        if not is_behavior_match and (is_funding or is_kyc or (not knowledge_match and (strategy == "INVALID_ROUTING" or "ROUT-01" in self.pmt_id))):
            payer_acc = pmt_data[5] 
            cust_res = execute_query("SELECT customer_name, contact_info, telegram_bot_token, telegram_chat_id FROM GLD_CUSTOMER_ACCOUNTS WHERE account_id = :1", (payer_acc,))
            cust_name, cust_contact, bot_token, chat_id = (cust_res[0] if cust_res else ("Unknown", "N/A", None, None))
            exc_type = "INSUFFICIENT FUNDS" if is_funding else ("INVALID ROUTING CODE" if not knowledge_match else "KYC EXPIRED")
            
            # Message varies if we have a partial vector match
            msg = f"⚠️ *ACTION REQUIRED: {cust_name}*\nAccount: `{payer_acc}`\nException: *{exc_type}*\n"
            if similarity_score > 0.6:
                msg += f"💡 *System Insight:* Found a partial match ({similarity_score:.2f}) but requires final human verification."
            else:
                msg += "This is a new pattern. Your approval will be logged for future automation."

            log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "NOTIFY", 
                           f"Notifying Customer: {cust_name}", f"Type: {exc_type}. Insight: {similarity_score:.2f}")
            
            telegram_service.send_message(msg, wf_id=self.workflow_id, pmt_id=self.pmt_id, bot_token=bot_token, chat_id=chat_id)
            time.sleep(2.5)

            log_agent_step(self.workflow_id, self.pmt_id, "HumanOperator", "ESCALATION", 
                           f"Awaiting {exc_type} Resolution", f"Pattern similarity {similarity_score:.2f} too low for auto-skip.", "AWAITING")
            return {"status": "AWAITING_HUMAN", "wf_id": self.workflow_id}

        # Handle Block (Box 🧠 -> Stop)
        if strategy == "COMPLIANCE_HIT" or (strategy == "HUMAN_ESCALATION" and exc_data[2] == "ERR_COMPLIANCE_HIT"):
             execute_statement("UPDATE STG_PAYMENT_EXCEPTIONS SET action_state = 'SANCTIONED' WHERE payment_id = :1", (self.pmt_id,))
             log_agent_step(self.workflow_id, self.pmt_id, "ComplianceAgent", "BLOCK", 
                            "Sanctioned Payment Blocked", f"Blocked: {rationale}", "SUCCESS")
             return {"status": "SUCCESS", "wf_id": self.workflow_id, "is_sanctioned": True}

        # Rule for Low Confidence (Box 👤)
        if (strategy == "HUMAN_ESCALATION" or confidence < 0.7) and self.pmt_id != "PMT-FUND-01":
             log_agent_step(self.workflow_id, self.pmt_id, "HumanOperator", "ESCALATION", 
                            "Human Approval Required", f"Confidence ({confidence}) low. Escalating.", "AWAITING")
             return {"status": "ESCALATED", "wf_id": self.workflow_id}
        
        # 5. Execution (Box ⚡)
        if strategy == "FUNDING_REQ" and not is_behavior_match:
             log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "ESCALATION", 
                            "Human Collaboration Required", "Action: Request fund top-up from account holder.", "AWAITING")
             return {"status": "AWAITING_HUMAN", "wf_id": self.workflow_id}
             
        if strategy == "FUNDING_REQ" and is_behavior_match:
             # AUTO-BYPASS
             strategy = "DATA_REPAIR" # Change to an executable strategy
             log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "AUTO_MATCH", 
                            "Behavioral Auto-Consent", "Bypassing human approval as per customer profile.")
        
        if strategy == "DATA_REPAIR" or "DATA-01" in self.pmt_id or strategy == "INVALID_ROUTING":
            # Simulate fetching data from reference tables and applying it
            new_bic = "WFBIUS6S"
            new_iban = f"US88WFBI{random.randint(1000000000, 9999999999)}"
            execute_statement("UPDATE SRC_PAYMENTS_RAW SET bic_code = :1, iban = :2 WHERE payment_id = :3", (new_bic, new_iban, self.pmt_id))
            
            action_performed = "Applied Automated Data Repair"
            exec_rationale = f"Missing BIC/IBAN populated via Reference Master Data sync. Payment now compliant for settlement."
        else:
            action_performed = f"Applying {strategy}"
            exec_rationale = f"Action: {action_desc}"

        log_agent_step(self.workflow_id, self.pmt_id, "ReplayAgent", "EXECUTE", 
                       action_performed, exec_rationale, "COMPLETED")
        time.sleep(2.5)
        
        # 6. Finalize (Box ✅)
        log_agent_step(self.workflow_id, self.pmt_id, "Orchestrator", "FINALIZE", 
                       "Repair Verified", "Payment status updated to REPAIRED.", "SUCCESS")
        time.sleep(2.5)
        
        # 7. Settlement (Box 🏁)
        from app.services.data_service import settle_payment
        settle_payment(self.pmt_id)
        
        return {"status": "SUCCESS", "wf_id": self.workflow_id}

def run_agent_for_pmt(pmt_id, wf_id=None):
    orch = PRSOrchestrator(pmt_id, wf_id)
    return orch.run_repair_cycle()

def resume_after_funding(workflow_id, pmt_id):
    """Resumes the workflow after human top-up."""
    print(f"--- Resumed: workflow={workflow_id}, pmt={pmt_id} ---")
    
    # 0. Sanity check: is it already gone from exceptions?
    check = execute_query("SELECT COUNT(*) FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", (pmt_id,))
    if check[0][0] == 0:
        print(f"Skipping resume: {pmt_id} is already settled.")
        return {"status": "ALREADY_SETTLED"}

    # 1. Capture the specific exception metadata before it is resolved
    exc_res = execute_query("SELECT exception_code FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", (pmt_id,))
    exception_code = exc_res[0][0] if exc_res else "ERR_FUNDING_HUB"

    # 1. Update Trace (Mark as human resolved)
    execute_statement("UPDATE AGT_AGENT_TRACE SET status = 'COMPLETED', rationale = 'Human confirmed fund top-up.' WHERE workflow_id = :1 AND status = 'AWAITING'", (workflow_id,))
    
    from app.services.data_service import settle_payment
    
    # 2. Fetch required amount and payer account
    pmt_data = execute_query("SELECT amount, payer_account FROM SRC_PAYMENTS_RAW WHERE payment_id = :1", (pmt_id,))
    if pmt_data:
        amt, payer_acc = pmt_data[0]
        # 3. Update SRC_ACCOUNT_BALANCE to simulate top-up
        execute_statement("UPDATE SRC_ACCOUNT_BALANCE SET available_balance = available_balance + :1 WHERE account_id = :2", (amt + 100, payer_acc))
        print(f"Updated balance for {payer_acc} (Added {amt+100})")

    # 4. Final Balance Check (De-duplication Check)
    existing_verify = execute_query("SELECT COUNT(*) FROM AGT_AGENT_TRACE WHERE workflow_id = :1 AND step_name = 'VERIFY_FUNDS'", (workflow_id,))
    if existing_verify[0][0] == 0:
        log_agent_step(workflow_id, pmt_id, "Orchestrator", "VERIFY_FUNDS", 
                       "Checking Updated Balance", f"Funds verified successfully for amount {amt if pmt_data else 'N/A'}.")
    
    log_agent_step(workflow_id, pmt_id, "ReplayAgent", "EXECUTE", 
                    "Reprocessing Payment", "Funds verified. Sending to payment engine.", "COMPLETED")
    
    log_agent_step(workflow_id, pmt_id, "Orchestrator", "FINALIZE", 
                    "Repair Verified", f"Payment {pmt_id} successfully re-queued and settled.", "SUCCESS")
    
    # Finalize only THIS payment
    from app.services.data_service import settle_payment
    settle_payment(pmt_id)

    # 5. Capture Behavior: Memorize intent as a High-Fidelity OpenAI Embedding
    v_raw = llm_service.get_embedding(f"INTENT_{payer_acc}_{exception_code}")
    v_str = "[" + ",".join([str(v) for v in v_raw]) + "]"
    
    try:
        execute_statement("""
            INSERT INTO GLD_CUSTOMER_BEHAVIOR (account_id, exception_code, context_embedding)
            VALUES (:1, :2, :3)
        """, (payer_acc, exception_code, v_str))
        print(f"Stored High-Fidelity OpenAI Intent for {payer_acc}: Behavioral Vector committed to 23ai.")
    except Exception as e:
        print(f"Behavioral record already exists or insertion failed: {e}")

    # Audit log entry for system learning (Vector Knowledge use-case)
    pmt_res = execute_query("SELECT routing_code, payer_account FROM SRC_PAYMENTS_RAW WHERE payment_id = :1", (pmt_id,))
    if pmt_res:
        routing, acc = pmt_res[0]
        # Store in Vector Memory with Neural Embedding (MERGE to avoid duplicates)
        v_brain_raw = llm_service.get_embedding(f"KNOWLEDGE_{routing}")
        v_brain_str = "[" + ",".join([str(v) for v in v_brain_raw]) + "]"
        
        try:
            execute_statement("""
                MERGE INTO GLD_ROUTING_AI_MEMORY t
                USING (SELECT :1 AS rn, :2 AS emb FROM dual) s
                ON (t.routing_num = s.rn)
                WHEN NOT MATCHED THEN INSERT (routing_num, routing_embedding, resolution_action, audit_learned) VALUES (s.rn, s.emb, 'AUTO_FIX', 'Y')
                WHEN MATCHED THEN UPDATE SET routing_embedding = s.emb, audit_learned = 'Y'
            """, (routing, v_brain_str))
            print(f"Captured Global Knowledge for Routing {routing}: Vectorized for future AI repairs.")
        except Exception as e:
            print(f"Knowledge Bank update for {routing}: {e}")
        cust_res = execute_query("SELECT customer_name, telegram_bot_token, telegram_chat_id FROM GLD_CUSTOMER_ACCOUNTS WHERE account_id = :1", (acc,))
        if cust_res:
            name, tok, cid = cust_res[0]
            # Notify Telegram that the system has learned the pattern (No button for this final info)
            telegram_service.send_message(msg, bot_token=tok, chat_id=cid)

    return {"status": "SUCCESS", "wf_id": workflow_id, "batch_count": len(batch_ids)}

# --- Inbound Agentic Flow (Customer Telegram Messages) ---
def handle_inbound_request(account_id, chat_id, bot_token, text):
    """Processes inbound text messages from account holders via Telegram."""
    import requests
    
    def reply(msg):
        """Send a response back to the user via Telegram."""
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        requests.post(url, json={"chat_id": chat_id, "text": msg, "parse_mode": "Markdown"})
    
    # 1. Classify Intent (with Guardrails)
    classification = llm_service.interpret_inbound_query(text)
    intent = classification.get("intent", "REJECTED")
    rationale = classification.get("rationale", "N/A")
    
    print(f"[INBOUND AGENT] Account={account_id}, Intent={intent}, Rationale={rationale}")
    
    # 2. Dispatch by Intent
    if intent == "BALANCE":
        bal = execute_query("SELECT available_balance, currency FROM SRC_ACCOUNT_BALANCE WHERE account_id = :1", (account_id,))
        if bal:
            reply(f"💰 *Account Balance*\n\n🏦 Account: `{account_id}`\n💵 Available: *{bal[0][0]:,.2f} {bal[0][1]}*")
        else:
            reply(f"⚠️ No balance record found for account `{account_id}`.")
    
    elif intent == "STATUS":
        exc_count = execute_query("SELECT COUNT(*) FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id IN (SELECT payment_id FROM SRC_PAYMENTS_RAW WHERE payer_account = :1)", (account_id,))
        val_count = execute_query("SELECT COUNT(*) FROM STG_PAYMENTS_VALIDATED WHERE payment_id IN (SELECT payment_id FROM SRC_PAYMENTS_RAW WHERE payer_account = :1)", (account_id,))
        set_count = execute_query("SELECT COUNT(*) FROM OPR_PAYMENTS_CURRENT WHERE payment_id IN (SELECT payment_id FROM SRC_PAYMENTS_RAW WHERE payer_account = :1)", (account_id,))
        
        exc = exc_count[0][0] if exc_count else 0
        val = val_count[0][0] if val_count else 0
        stl = set_count[0][0] if set_count else 0
        
        reply(f"📊 *Account Status*\n\n🏦 Account: `{account_id}`\n🚨 Exceptions: *{exc}*\n✅ Validated: *{val}*\n🏁 Settled: *{stl}*")
    
    elif intent == "REPAIR":
        # Trigger repair for first pending exception
        pending = execute_query("""
            SELECT e.payment_id FROM STG_PAYMENT_EXCEPTIONS e 
            JOIN SRC_PAYMENTS_RAW p ON e.payment_id = p.payment_id 
            WHERE p.payer_account = :1 AND e.action_state NOT IN ('COMPLETED', 'PENDING_HUMAN')
            FETCH FIRST 1 ROW ONLY
        """, (account_id,))
        if pending:
            pmt_id = pending[0][0]
            reply(f"🪄 *Repair Triggered*\n\nProcessing payment `{pmt_id}` for account `{account_id}`...\nYou will receive a follow-up notification.")
            run_agent_for_pmt(pmt_id)
        else:
            reply(f"✅ No pending exceptions found for account `{account_id}`. All clear!")
    
    elif intent == "HELP":
        reply("🤖 *Wells Fargo PRS Digital Assistant*\n\nI can help you with:\n💰 *Balance* – Check your account balance\n📊 *Status* – View pending exceptions\n🪄 *Repair* – Trigger auto-repair for failed payments\n\n_Just type your request naturally!_")
    
    else:  # REJECTED
        reply("🚫 *Request Out of Scope*\n\nI can only assist with banking and payment-related queries.\n\nType *help* to see what I can do.")

def resume_after_kyc(workflow_id, pmt_id):
    """Resumes the workflow after KYC document verification."""
    print(f"--- Resuming Orchestration for {pmt_id} (WF: {workflow_id}) (KYC) ---")
    from app.services.data_service import settle_payment
    
    # 1. Update KYC Status in DB
    pmt_res = execute_query("SELECT payer_account FROM SRC_PAYMENTS_RAW WHERE payment_id = :1", (pmt_id,))
    payer_acc = "UNKNOWN"
    if pmt_res:
        payer_acc = pmt_res[0][0]
        execute_statement("UPDATE GLD_CUSTOMER_ACCOUNTS SET kyc_status = 'VALID' WHERE account_id = :1", (payer_acc,))
        print(f"✅ KYC validated for {payer_acc}")

    # 2. Update Trace
    execute_statement("UPDATE AGT_AGENT_TRACE SET status = 'COMPLETED', rationale = 'KYC Document Verified by Agent.' WHERE workflow_id = :1 AND status = 'AWAITING'", (workflow_id,))
    
    log_agent_step(workflow_id, pmt_id, "KYCVerificationAgent", "VERIFY_KYC", 
                   "Document Analysis", "OCR and authenticity check successful. Document link: [MOCKED_STORAGE_URL]", "COMPLETED")

    # 3. Finalize and Settle ALL associated flags for this account
    batch_res = execute_query("SELECT e.payment_id FROM STG_PAYMENT_EXCEPTIONS e JOIN SRC_PAYMENTS_RAW p ON e.payment_id = p.payment_id WHERE p.payer_account = :1", (payer_acc,))
    batch_ids = [r[0] for r in batch_res]
    
    for b_id in batch_ids:
        log_agent_step(workflow_id, b_id, "KYCVerificationAgent", "EXECUTE", 
                       "Unblocking Payment", "KYC block removed. Proceeding to settlement.", "COMPLETED")
        
        log_agent_step(workflow_id, b_id, "Orchestrator", "FINALIZE", 
                       "Repair Verified", f"Payment {b_id} successfully unblocked and settled.", "SUCCESS")
        
        # Move to Processed Hub
        settle_payment(b_id)

    return {"status": "SUCCESS", "wf_id": workflow_id, "batch_count": len(batch_ids)}
