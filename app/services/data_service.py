from db.connection import execute_statement, execute_query, execute_batch

def reset_to_source():
    """Wipes SRC and reloads from GLD."""
    # Ensure Golden schema is properly initialized (including Vector Brain)
    from seed_golden_data import seed_golden
    seed_golden()
    
    # Wipe STG and OPR first to avoid orphaned references or constraints
    tables_to_wipe = [
        "STG_PAYMENT_EXCEPTIONS", "STG_PAYMENTS_VALIDATED", 
        "OPR_PAYMENTS_CURRENT", "AUD_PAYMENT_HISTORY", 
        "AGT_AGENT_TRACE", "AGT_WORKFLOW_RUN",
        "SRC_PAYMENTS_RAW", "SRC_ACCOUNT_BALANCE"
    ]
    for t in tables_to_wipe:
        execute_statement(f"DELETE FROM {t}")
    
    # Reload from GLD
    execute_statement("INSERT INTO SRC_PAYMENTS_RAW SELECT * FROM GLD_PAYMENTS_RAW")
    execute_statement("INSERT INTO SRC_ACCOUNT_BALANCE SELECT * FROM GLD_ACCOUNT_BALANCE")
    
    return True

def validate_all_source():
    """Performs static validation on SRC and populates STAGING tables in a single transaction."""
    from db.connection import get_connection
    
    with get_connection() as conn:
        with conn.cursor() as cursor:
            # 1. Clear previous validation state atomically
            cursor.execute("DELETE FROM STG_PAYMENT_EXCEPTIONS")
            cursor.execute("DELETE FROM STG_PAYMENTS_VALIDATED")
            
            # 2. Fetch payments
            cursor.execute("SELECT * FROM SRC_PAYMENTS_RAW")
            payments = cursor.fetchall()
            
            exceptions = []
            validated = []
            
            for p in payments:
                p_id = p[0]
                payer = p[5]
                routing = p[7]
                bic = p[8]
                iban = p[9]
                amount = p[11]
                purpose = p[14]
                
                has_error = False
                
                # Rule 1: Missing Data
                if not iban or not bic:
                    exceptions.append((p_id, "ERR_DATA_INVALID", "HIGH", "NEW", "Missing IBAN or BIC code in raw record."))
                    has_error = True
                    
                # Rule 2: Invalid Routing
                if routing == "000000000":
                    exceptions.append((p_id, "ERR_ROUTING_VAL", "CRITICAL", "NEW", "Routing number failed checksum validation (All Zeros)."))
                    has_error = True
        
                # Rule 3: Compliance Check
                if purpose == "BK-999":
                    exceptions.append((p_id, "ERR_COMPLIANCE_HIT", "CRITICAL", "NEW", "Purpose code BK-999 is on the sanctioned list."))
                    has_error = True
        
                # Rule 4: Fund Check
                cursor.execute("SELECT available_balance FROM SRC_ACCOUNT_BALANCE WHERE account_id = :1", (payer,))
                balance_res = cursor.fetchone()
                if balance_res:
                    balance = balance_res[0]
                    if balance < amount:
                        exceptions.append((p_id, "ERR_INSUFFICIENT_FUNDS", "HIGH", "NEW", f"Account {payer} balance ({balance}) insufficient for payment ({amount})."))
                        has_error = True

                # Rule 5: KYC Check
                cursor.execute("SELECT kyc_status FROM GLD_CUSTOMER_ACCOUNTS WHERE account_id = :1", (payer,))
                kyc_res = cursor.fetchone()
                if kyc_res and kyc_res[0] == 'EXPIRED':
                    exceptions.append((p_id, "ERR_KYC_EXPIRED", "CRITICAL", "NEW", f"KYC for account {payer} has expired. Document upload required."))
                    has_error = True

                # Rule 6: Ambiguous Purpose
                if purpose and "UNKWN" in purpose:
                    exceptions.append((p_id, "ERR_AMBIGUOUS_DATA", "MEDIUM", "NEW", f"Purpose code {purpose} is not recognized. Flagged for enhanced AI review."))
                    has_error = True
                
                if not has_error:
                    validated.append((p_id, "STG_VALIDATOR", "VALIDATED"))
        
            # 3. Bulk Insert
            if exceptions:
                stmt_exc = "INSERT INTO STG_PAYMENT_EXCEPTIONS (payment_id, exception_code, severity, action_state, reason_summary) VALUES (:1, :2, :3, :4, :5)"
                cursor.executemany(stmt_exc, exceptions)
                
            if validated:
                stmt_val = "INSERT INTO STG_PAYMENTS_VALIDATED (payment_id, validation_agent, status) VALUES (:1, :2, :3)"
                cursor.executemany(stmt_val, validated)
            
            conn.commit()
            
    return len(exceptions), len(validated)

def settle_payment(pmt_id):
    """Moves a payment to SETTLED and deducts balance from SRC_ACCOUNT_BALANCE."""
    from db.connection import execute_statement, execute_query
    # 1. Fetch amount and payer
    res = execute_query("SELECT payer_account, amount FROM SRC_PAYMENTS_RAW WHERE payment_id = :1", (pmt_id,))
    if not res: return False
    payer_acc, amount = res[0]
    
    # 2. Update Balance
    execute_statement("UPDATE SRC_ACCOUNT_BALANCE SET available_balance = available_balance - :1 WHERE account_id = :2", (amount, payer_acc))
    
    # 3. Update Status
    execute_statement("MERGE INTO OPR_PAYMENTS_CURRENT t USING (SELECT :1 as id, 'SETTLED' as st FROM dual) s ON (t.payment_id = s.id) WHEN MATCHED THEN UPDATE SET current_status = s.st, last_updated = CURRENT_TIMESTAMP WHEN NOT MATCHED THEN INSERT (payment_id, current_status) VALUES (s.id, s.st)", (pmt_id,))
    
    # 4. Remove from staging
    execute_statement("DELETE FROM STG_PAYMENTS_VALIDATED WHERE payment_id = :1", (pmt_id,))
    execute_statement("DELETE FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", (pmt_id,))
    
    return True

def process_all_valid():
    """Settles all payments currently in STG_PAYMENTS_VALIDATED using bulk operations."""
    from db.connection import get_connection
    
    with get_connection() as conn:
        with conn.cursor() as cursor:
            # 1. Fetch all valid payments with their details
            fetch_query = """
            SELECT v.payment_id, p.payer_account, p.amount 
            FROM STG_PAYMENTS_VALIDATED v
            JOIN SRC_PAYMENTS_RAW p ON v.payment_id = p.payment_id
            """
            cursor.execute(fetch_query)
            valid_items = cursor.fetchall()
            
            if not valid_items:
                return 0
            
            # Prepare batch data
            # Format: (amount, account_id) for balance update
            balance_data = [(item[2], item[1]) for item in valid_items]
            # Format: (payment_id, 'SETTLED', payment_id, 'SETTLED') for MERGE
            merge_data = [(item[0], 'SETTLED') for item in valid_items]
            # Format: (payment_id,) for deletions
            id_data = [(item[0],) for item in valid_items]
            
            # 2. Bulk Update Balances
            cursor.executemany("UPDATE SRC_ACCOUNT_BALANCE SET available_balance = available_balance - :1 WHERE account_id = :2", balance_data)
            
            # 3. Bulk Merge Statuses into OPR_PAYMENTS_CURRENT
            merge_stmt = """
            MERGE INTO OPR_PAYMENTS_CURRENT t 
            USING (SELECT :1 as id, :2 as st FROM dual) s 
            ON (t.payment_id = s.id) 
            WHEN MATCHED THEN UPDATE SET current_status = s.st, last_updated = CURRENT_TIMESTAMP 
            WHEN NOT MATCHED THEN INSERT (payment_id, current_status) VALUES (s.id, s.st)
            """
            cursor.executemany(merge_stmt, merge_data)
            
            # 4. Bulk Remove from Staging
            cursor.executemany("DELETE FROM STG_PAYMENTS_VALIDATED WHERE payment_id = :1", id_data)
            cursor.executemany("DELETE FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", id_data)
            
            conn.commit()
            return len(valid_items)
