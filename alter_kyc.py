from db.connection import execute_statement

def add_kyc_column():
    print("--- Adding KYC Column to GLD_CUSTOMER_ACCOUNTS ---")
    try:
        # Check if column exists first? Oracle doesn't have an easy "IF NOT EXISTS" for columns.
        # We can just try and catch.
        execute_statement("ALTER TABLE GLD_CUSTOMER_ACCOUNTS ADD (kyc_status VARCHAR2(20) DEFAULT 'VALID')")
        print("✅ Added kyc_status column.")
    except Exception as e:
        if "ORA-01430" in str(e): # Column already exists
            print("ℹ️ kyc_status column already exists.")
        else:
            print(f"❌ Error adding column: {e}")

if __name__ == "__main__":
    add_kyc_column()
