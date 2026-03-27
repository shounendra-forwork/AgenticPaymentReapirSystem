import os
import uuid
import random
from datetime import datetime
from db.connection import execute_statement, execute_batch

# Set TNS_ADMIN
os.environ["TNS_ADMIN"] = os.path.abspath("wallet")

def seed_golden():
    print("--- Seeding Golden Tables (GLD) ---")
    
    # 1. Clear existing Golden data
    execute_statement("DELETE FROM GLD_PAYMENTS_RAW")
    execute_statement("DELETE FROM SRC_ACCOUNT_BALANCE") 
    
    # --- Knowledge Bank: GLD_ROUTING_AI_MEMORY (Persistent - NOT destroyed on reset) ---
    try:
        execute_statement("""
        CREATE TABLE GLD_ROUTING_AI_MEMORY (
            routing_num VARCHAR2(20) PRIMARY KEY,
            routing_embedding VECTOR(1536, FLOAT32),
            resolution_action VARCHAR2(50),
            audit_learned CHAR(1) DEFAULT 'Y',
            learned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        print("Knowledge Bank initialized (New Table).")
    except:
        print("Knowledge Bank exists - preserving learned intelligence.")
    
    # Pre-populate with ALL known routing codes using OpenAI embeddings
    from app.services.llm_service import LLMService
    _llm = LLMService()
    
    all_routing_codes = ["123456789", "000000000", "111222333", "444555666", "987654321", "445500000"]
    for rc in all_routing_codes:
        v_raw = _llm.get_embedding(f"KNOWLEDGE_{rc}")
        v_str = "[" + ",".join([str(v) for v in v_raw]) + "]"
        try:
            execute_statement("""
                MERGE INTO GLD_ROUTING_AI_MEMORY t
                USING (SELECT :1 AS rn, :2 AS emb FROM dual) s
                ON (t.routing_num = s.rn)
                WHEN NOT MATCHED THEN INSERT (routing_num, routing_embedding, resolution_action) VALUES (s.rn, s.emb, 'AUTO_FIX')
                WHEN MATCHED THEN UPDATE SET routing_embedding = s.emb
            """, (rc, v_str))
        except Exception as e:
            print(f"  Knowledge seed for {rc}: {e}")
    print(f"  Vectorized {len(all_routing_codes)} routing codes into Knowledge Bank.")

    
    # --- Neural Behavioral Memory (Persistent Brain Layer) ---
    try:
        # Create ONLY if it doesn't exist - ensuring long-term memory persists 
        execute_statement("""
        CREATE TABLE GLD_CUSTOMER_BEHAVIOR (
            account_id VARCHAR2(20),
            exception_code VARCHAR2(30),
            context_embedding VECTOR(1536, FLOAT32),
            last_action VARCHAR2(20) DEFAULT 'APPROVED',
            approval_count NUMBER DEFAULT 1,
            last_approved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        print("Neural Behavioral Store initialized (Persistent).")
    except:
        print("Customer Brain exists - persisting memory.")

    # 2. Mock Payment Data for GLD_PAYMENTS_RAW
    batch_id = f"GOLDEN-{datetime.now().strftime('%Y%M%D')}"
    
    demo_cases = [
        # Case 1: Data Invalid (Missing IBAN/BIC)
        {
            "payment_id": "PMT-DATA-01", "trace_number": 10001, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-8812", "beneficiary_account": "BEN-9901", "routing_code": "123456789", 
            "bic_code": None, "iban": None, "currency": "USD", "amount": 1250.00, "status": "RAW", "batch_id": batch_id, "purpose_code": "COMMERCIAL"
        },
        # Case 3: Invalid Routing (All Zeros)
        {
            "payment_id": "PMT-ROUT-01", "trace_number": 10003, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-8814", "beneficiary_account": "BEN-9903", "routing_code": "000000000", 
            "bic_code": "CHASUS33", "iban": "US44CHAS1234567890", "currency": "USD", "amount": 45.20, "status": "RAW", "batch_id": batch_id, "purpose_code": "COMMERCIAL"
        },
        # Case 4: Compliance Block (BK-999)
        {
            "payment_id": "PMT-CMPL-01", "trace_number": 10004, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-SANCTIONED", "beneficiary_account": "BEN-9904", "routing_code": "111222333", 
            "bic_code": "CITIUS33", "iban": "US11CITI1234567890", "currency": "USD", "amount": 10000.00, "status": "RAW", "batch_id": batch_id, "purpose_code": "BK-999"
        },
        # Case 5: Healthy Payment
        {
            "payment_id": "PMT-OK-01", "trace_number": 10005, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-GOOD-01", "beneficiary_account": "BEN-9905", "routing_code": "444555666", 
            "bic_code": "WFBIUS6S", "iban": "US88WFBI0987654321", "currency": "USD", "amount": 250.00, "status": "RAW", "batch_id": batch_id, "purpose_code": "COMMERCIAL"
        },
        # Case 6: Ambiguous High-Value (Triggers Low Confidence)
        {
            "payment_id": "PMT-AMBIG-01", "trace_number": 10006, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-GOOD-01", "beneficiary_account": "BEN-AMBIG-99", "routing_code": "111222333", 
            "bic_code": "CITIUS33", "iban": "US11CITI_AMBIG_777", "currency": "USD", "amount": 95000.00, "status": "RAW", "batch_id": batch_id, "purpose_code": "UNKWN-TX"
        },
        # Case 7: Vector Memory Match (Learned Pattern '4455...' prefix)
        {
            "payment_id": "PMT-ROUT-MEM", "trace_number": 10007, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-8814", "beneficiary_account": "BEN-9907", "routing_code": "445500000", 
            "bic_code": "WFBIUS6S", "iban": "US88WFBI_MEM_MATCH", "currency": "USD", "amount": 850.00, "status": "RAW", "batch_id": batch_id, "purpose_code": "LEARNED"
        }
    ]
    
    # Generate 3 payments for ACC-FUND-LOW (Alpha Corp) to trigger cumulative notification
    for i in range(1, 4):
        demo_cases.append({
            "payment_id": f"PMT-BATCH-{i:02d}", "trace_number": 20000 + i, "source_system": "ERP_SOUTH", "payment_type": "ACH",
            "payer_account": "ACC-FUND-LOW", "beneficiary_account": f"BEN-BATCH-{i:02d}", "routing_code": "987654321", 
            "bic_code": "WFBIUS6S", "iban": f"US88WFBI_BATCH_{i:02d}", "currency": "USD", "amount": 100.00 * i, "status": "RAW", "batch_id": batch_id, "purpose_code": "FUND_TEST"
        })

    # Generate 3 payments for ACC-KYC-EXP (KYC Suspended Account)
    for i in range(1, 4):
        demo_cases.append({
            "payment_id": f"PMT-KYC-{i:02d}", "trace_number": 40000 + i, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": "ACC-KYC-EXP", "beneficiary_account": f"BEN-KYC-{i:02d}", "routing_code": "111222333", 
            "bic_code": "CITIUS33", "iban": f"US11CITI_KYC_{i:02d}", "currency": "USD", "amount": 500.00 * i, "status": "RAW", "batch_id": batch_id, "purpose_code": "COMMERCIAL"
        })

    # Generate 100 HEALTHY payments for various accounts
    acc_list = ["ACC-8812", "ACC-8814", "ACC-GOOD-01", "ACC-FUND-LOW"]
    for i in range(1, 101):
        payer = acc_list[i % len(acc_list)]
        # For ACC-FUND-LOW, keep amounts very small so they are valid
        amt = 1.00 + (i * 0.5) if payer != "ACC-FUND-LOW" else 0.10
        demo_cases.append({
            "payment_id": f"PMT-OK-VOL-{i:03d}", "trace_number": 30000 + i, "source_system": "ERP_NORTH", "payment_type": "ACH",
            "payer_account": payer, "beneficiary_account": f"BEN-VOL-{i:03d}", "routing_code": "123456789", 
            "bic_code": "WFBIUS6S", "iban": f"US88WFBI_VOL_{i:03d}", "currency": "USD", "amount": amt, "status": "RAW", "batch_id": batch_id, "purpose_code": "COMMERCIAL"
        })

    stmt = """
    INSERT INTO GLD_PAYMENTS_RAW (payment_id, trace_number, source_system, payment_type, payer_account, beneficiary_account, routing_code, bic_code, iban, currency, amount, status, batch_id, purpose_code)
    VALUES (:payment_id, :trace_number, :source_system, :payment_type, :payer_account, :beneficiary_account, :routing_code, :bic_code, :iban, :currency, :amount, :status, :batch_id, :purpose_code)
    """
    execute_batch(stmt, demo_cases)
    
    # 3. Seed Reference Rules for Validation
    execute_statement("DELETE FROM REF_COMPLIANCE_RULES")
    execute_statement("INSERT INTO REF_COMPLIANCE_RULES (rule_id, rule_type, blocked_value, is_active) VALUES ('R1', 'BLOCKED_PURPOSE', 'BK-999', 'Y')")

    # 4. Seed GLD_ACCOUNT_BALANCE
    execute_statement("DELETE FROM GLD_ACCOUNT_BALANCE")
    # Mapping bot names to accounts as requested
    # ACC-FUND-LOW -> customer_prs_bot
    # ACC-8814 -> customer_prs_2_bot
    balances = [
        ("ACC-8812", 5000.00, "USD", "mimic:beta@mail.com"),
        ("ACC-FUND-LOW", 5.00, "USD", "bot:customer_prs_bot"),
        ("ACC-8814", 5000.00, "USD", "bot:customer_prs_2_bot"),
        ("ACC-SANCTIONED", 5000.00, "USD", "mimic:sanctioned@mail.com"),
        ("ACC-GOOD-01", 10000.00, "USD", "mimic:delta@mail.com"),
        ("ACC-KYC-EXP", 8000.00, "USD", "bot:customer_prs_bot") # Linking to same bot for demo
    ]
    for acc, amt, curr, contact in balances:
        execute_statement("INSERT INTO GLD_ACCOUNT_BALANCE (account_id, available_balance, currency, contact_info) VALUES (:1, :2, :3, :4)", (acc, amt, curr, contact))

    # 5. Seed GLD_CUSTOMER_ACCOUNTS
    execute_statement("DELETE FROM GLD_CUSTOMER_ACCOUNTS")
    
    # Use actual environment values for ACC-FUND-LOW to ensure visibility
    env_chat_id = os.getenv("TELEGRAM_CHAT_ID", "7649511671")
    
    customers = [
        ("ACC-FUND-LOW", "Alpha Corp", "alpha.contact@mail.com", "customer_prs_bot", env_chat_id, "VALID"),
        ("ACC-KYC-EXP", "Zeta Logistics", "zeta.finance@mail.com", "customer_prs_bot", env_chat_id, "EXPIRED"),
        ("ACC-8812", "Beta Solutions", "beta.ops@mail.com", "customer_prs_2_bot", "7649511671", "VALID"),
        ("ACC-8814", "Gamma Systems", "gamma.support@mail.com", "customer_prs_2_bot", None, "VALID"),
        ("ACC-GOOD-01", "Delta Global", "delta.finance@mail.com", None, None, "VALID")
    ]
    for acc, name, contact, token, chat, kyc in customers:
        execute_statement("INSERT INTO GLD_CUSTOMER_ACCOUNTS (account_id, customer_name, contact_info, telegram_bot_token, telegram_chat_id, kyc_status) VALUES (:1, :2, :3, :4, :5, :6)", (acc, name, contact, token, chat, kyc))

    print("✅ Golden data seeded successfully.")

if __name__ == "__main__":
    seed_golden()
