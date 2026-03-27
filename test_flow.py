import os
import sys

# Ensure PRS_Fresh is in path
sys.path.append(os.path.abspath("."))

from app.services.data_service import reset_to_source, validate_all_source
from db.connection import execute_query

def test_flow():
    print("--- Testing Data Flow (Reset -> Validate) ---")
    
    # 1. Reset
    print("Executing Reset (GLD -> SRC)...")
    reset_to_source()
    src_count = execute_query("SELECT COUNT(*) FROM SRC_PAYMENTS_RAW")[0][0]
    print(f"SRC Count after reset: {src_count}")
    
    # 2. Validate
    print("Executing Validation (SRC -> STG)...")
    exc, val = validate_all_source()
    print(f"Validation results: {exc} exceptions, {val} valid payments.")
    
    # 3. Check STG table
    exc_data = execute_query("SELECT exception_code from STG_PAYMENT_EXCEPTIONS")
    print(f"Detected Exception Codes: {set([e[0] for e in exc_data])}")
    
    if src_count > 0 and exc > 0:
        print("✅ Data Flow Test Successful.")
    else:
        print("❌ Data Flow Test Failed.")

if __name__ == "__main__":
    test_flow()
