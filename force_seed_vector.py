from db.connection import execute_statement
import random

print("--- [ORACLE 23ai UPGRADE]: Neural Knowledge & Behavioral Seeding ---")

# 1. Seed the Golden AI Memory (Routing Brain)
try:
    execute_statement("DROP TABLE GLD_ROUTING_AI_MEMORY")
except:
    pass

execute_statement("""
CREATE TABLE GLD_ROUTING_AI_MEMORY (
    routing_num VARCHAR2(20) PRIMARY KEY,
    routing_embedding VECTOR(1536, FLOAT32),
    resolution_action VARCHAR2(50),
    audit_learned CHAR(1) DEFAULT 'Y',
    learned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")
print("1. Table GLD_ROUTING_AI_MEMORY (BRAIN) initialized.")

v_brain = "[" + ",".join([str(round(random.random(), 4)) for _ in range(1536)]) + "]"
execute_statement("INSERT INTO GLD_ROUTING_AI_MEMORY (routing_num, routing_embedding, resolution_action) VALUES ('445566778', :1, 'AUTO_FIX')", (v_brain,))
print("   - Seeded 1536-dim routing brain pattern (445566778).")

# 2. Seed Customer Behavioral Store (Neural Intent)
try:
    execute_statement("DROP TABLE GLD_CUSTOMER_BEHAVIOR")
except:
    pass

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
print("2. Table GLD_CUSTOMER_BEHAVIOR (INTENT) initialized.")

# Seed an "Auto-Consent" behavior for ACC-8814 (Funding Request)
v_intent = "[" + ",".join([str(round(random.random(), 4)) for _ in range(1536)]) + "]"
execute_statement("""
    INSERT INTO GLD_CUSTOMER_BEHAVIOR (account_id, exception_code, context_embedding)
    VALUES ('ACC-8814', 'ERR_FUNDING_HUB', :1)
""", (v_intent,))
print("   - Neural Intent seeded for ACC-8814: Historically approved funding requests.")

print("\n--- SEED COMPLETE: Neural Engine Online ---")
