from db.connection import execute_statement, get_connection
import random

print("--- [ORACLE 23ai UPGRADE]: Deep Neural Seeding for ACC-8814 ---")

# Seed a variety of "Historical Consents" for the demo account
scenarios = [
    ('ACC-8814', 'ERR_FUNDING_HUB', 'Recurring rent payment top-up.'),
    ('ACC-8814', 'ERR_DATA_HUB', 'Missing BIC/IBAN for frequent counterparty.'),
    ('ACC-8814', 'ERR_COMPLIANCE_HIT', 'False positive sanction manual override.'),
]

with get_connection() as conn:
    for acc, exc, rationale in scenarios:
        v_str = "[" + ",".join([str(round(random.random(), 4)) for _ in range(1536)]) + "]"
        
        # Using Named Variables to avoid positional issues in MERGE
        stmt = """
        MERGE INTO GLD_CUSTOMER_BEHAVIOR b
        USING (SELECT :acc as acc, :exc as exc FROM dual) s
        ON (b.account_id = s.acc AND b.exception_code = s.exc)
        WHEN MATCHED THEN UPDATE SET 
            b.context_embedding = :v_ctx, 
            b.last_approved_at = CURRENT_TIMESTAMP,
            b.approval_count = b.approval_count + 1
        WHEN NOT MATCHED THEN INSERT (account_id, exception_code, context_embedding) 
            VALUES (:acc, :exc, :v_ctx)
        """
        with conn.cursor() as cursor:
             cursor.execute(stmt, {"acc": acc, "exc": exc, "v_ctx": v_str})
        print(f"   - Seeded/Updated Neural Intent: {acc} | {exc} | {rationale}")
    conn.commit()

print("\n--- SEED COMPLETE: ACC-8814 is now a high-fidelity 'Trusted' customer ---")
