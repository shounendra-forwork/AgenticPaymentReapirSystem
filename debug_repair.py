import sys
import os
import time

# Ensure we can import from the app directory
sys.path.append(os.getcwd())

from db.connection import execute_query
from app.agents.orchestrator import run_agent_for_pmt

print("--- [BEHIND THE SCENES]: Agentic Repair Diagnostic ---")

# Step 1: Identify a valid payment to test for ACC-8814
sql = """
    SELECT e.payment_id, e.exception_code
    FROM STG_PAYMENT_EXCEPTIONS e
    JOIN SRC_PAYMENTS_RAW p ON e.payment_id = p.payment_id
    WHERE p.payer_account = 'ACC-8814' 
    AND e.action_state != 'COMPLETED'
    FETCH FIRST 1 ROW ONLY
"""
res = execute_query(sql)

if not res:
    print("No pending exceptions found for ACC-8814. Let's check ALL exceptions.")
    res = execute_query("SELECT payment_id, exception_code FROM STG_PAYMENT_EXCEPTIONS WHERE action_state != 'COMPLETED' FETCH FIRST 1 ROW ONLY")

if not res:
    print("CRITICAL: No active exceptions found in STG_PAYMENT_EXCEPTIONS.")
    sys.exit(1)

pmt_id, exc_code = res[0]
print(f"1. Target Identified: {pmt_id} (Code: {exc_code})")

# Step 2: Trigger the Repair Cycle Manually
print(f"2. Launching Repair Thread for {pmt_id}...")
try:
    # We call it synchronously to see ALL print statements and logs directly here
    result = run_agent_for_pmt(pmt_id, wf_id="DIAG-MANUAL-X1")
    print(f"3. Repair Cycle Finished. Status: {result.get('status')}")
except Exception as e:
    print(f"CRITICAL ERROR during execution: {e}")
    import traceback
    traceback.print_exc()

print("--- DIAGNOSTIC COMPLETE ---")
