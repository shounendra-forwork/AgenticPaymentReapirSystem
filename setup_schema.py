import os
import sys
from db.connection import execute_statement

def setup_schema():
    print("--- Recreating PRS Schema (11 Tables) ---")
    
    # Tables to drop first for a fresh start
    tables_to_drop = [
        "AGT_AGENT_TRACE", "AGT_WORKFLOW_RUN", "AUD_PAYMENT_HISTORY",
        "OPR_PAYMENT_REPLAY_LOG", "OPR_PAYMENTS_CURRENT", "STG_PAYMENT_EXCEPTIONS",
        "STG_PAYMENTS_VALIDATED", "REF_COMPLIANCE_RULES", "REF_ROUTING_MASTER",
        "SRC_PAYMENTS_RAW", "GLD_PAYMENTS_RAW", "SRC_ACCOUNT_BALANCE", "GLD_ACCOUNT_BALANCE",
        "GLD_CUSTOMER_ACCOUNTS"
    ]
    
    for table in tables_to_drop:
        try:
            execute_statement(f"BEGIN EXECUTE IMMEDIATE 'DROP TABLE {table} CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;")
            print(f"Dropped {table} (if it existed)")
        except Exception as e:
            print(f"Error dropping {table}: {e}")

    ddl_statements = [
        # 1. GLD_PAYMENTS_RAW (Golden)
        """
        CREATE TABLE GLD_PAYMENTS_RAW (
            payment_id VARCHAR2(50) PRIMARY KEY,
            trace_number NUMBER,
            transaction_ref VARCHAR2(50),
            source_system VARCHAR2(50),
            payment_type VARCHAR2(20),
            payer_account VARCHAR2(34),
            beneficiary_account VARCHAR2(34),
            routing_code VARCHAR2(20),
            bic_code VARCHAR2(20),
            iban VARCHAR2(34),
            currency VARCHAR2(3),
            amount NUMBER(18, 2),
            value_date DATE,
            status VARCHAR2(20),
            purpose_code VARCHAR2(10),
            batch_id VARCHAR2(50),
            dataset_type VARCHAR2(20) DEFAULT 'OPERATIONAL',
            test_run_id VARCHAR2(50),
            created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 1a. GLD_ACCOUNT_BALANCE
        """
        CREATE TABLE GLD_ACCOUNT_BALANCE (
            account_id VARCHAR2(34) PRIMARY KEY,
            available_balance NUMBER(18, 2),
            currency VARCHAR2(3),
            contact_info VARCHAR2(200),
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 1b. SRC_ACCOUNT_BALANCE
        """
        CREATE TABLE SRC_ACCOUNT_BALANCE (
            account_id VARCHAR2(34) PRIMARY KEY,
            available_balance NUMBER(18, 2),
            currency VARCHAR2(3),
            contact_info VARCHAR2(200),
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 2. SRC_PAYMENTS_RAW
        """
        CREATE TABLE SRC_PAYMENTS_RAW (
            payment_id VARCHAR2(50) PRIMARY KEY,
            trace_number NUMBER,
            transaction_ref VARCHAR2(50),
            source_system VARCHAR2(50),
            payment_type VARCHAR2(20),
            payer_account VARCHAR2(34),
            beneficiary_account VARCHAR2(34),
            routing_code VARCHAR2(20),
            bic_code VARCHAR2(20),
            iban VARCHAR2(34),
            currency VARCHAR2(3),
            amount NUMBER(18, 2),
            value_date DATE,
            status VARCHAR2(20),
            purpose_code VARCHAR2(10),
            batch_id VARCHAR2(50),
            dataset_type VARCHAR2(20) DEFAULT 'OPERATIONAL',
            test_run_id VARCHAR2(50),
            created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 3. REF_ROUTING_MASTER
        """
        CREATE TABLE REF_ROUTING_MASTER (
            routing_code VARCHAR2(20) PRIMARY KEY,
            bank_name VARCHAR2(100),
            branch_name VARCHAR2(100),
            status VARCHAR2(10)
        )
        """,
        # 4. REF_COMPLIANCE_RULES
        """
        CREATE TABLE REF_COMPLIANCE_RULES (
            rule_id VARCHAR2(20) PRIMARY KEY,
            rule_type VARCHAR2(20),
            blocked_value VARCHAR2(100),
            is_active CHAR(1) DEFAULT 'Y'
        )
        """,
        # 5. STG_PAYMENTS_VALIDATED
        """
        CREATE TABLE STG_PAYMENTS_VALIDATED (
            payment_id VARCHAR2(50) PRIMARY KEY,
            validation_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            validation_agent VARCHAR2(50),
            status VARCHAR2(20)
        )
        """,
        # 6. STG_PAYMENT_EXCEPTIONS
        """
        CREATE TABLE STG_PAYMENT_EXCEPTIONS (
            exception_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            payment_id VARCHAR2(50),
            exception_code VARCHAR2(50),
            severity VARCHAR2(10),
            action_state VARCHAR2(20),
            reason_summary VARCHAR2(1000),
            agent_decision_path VARCHAR2(2000),
            created_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 7. OPR_PAYMENTS_CURRENT
        """
        CREATE TABLE OPR_PAYMENTS_CURRENT (
            payment_id VARCHAR2(50) PRIMARY KEY,
            current_status VARCHAR2(20),
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 8. OPR_PAYMENT_REPLAY_LOG
        """
        CREATE TABLE OPR_PAYMENT_REPLAY_LOG (
            replay_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            payment_id VARCHAR2(50),
            idempotency_key VARCHAR2(100),
            retry_count NUMBER DEFAULT 0,
            last_outcome VARCHAR2(100),
            checkpoint_state VARCHAR2(50),
            replay_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 9. AUD_PAYMENT_HISTORY
        """
        CREATE TABLE AUD_PAYMENT_HISTORY (
            history_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            payment_id VARCHAR2(50),
            version NUMBER,
            payload_json CLOB,
            change_type VARCHAR2(20),
            modified_by VARCHAR2(50),
            approver VARCHAR2(50),
            change_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 10. AGT_WORKFLOW_RUN
        """
        CREATE TABLE AGT_WORKFLOW_RUN (
            workflow_id VARCHAR2(50) PRIMARY KEY,
            trigger_source VARCHAR2(50),
            start_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_ts TIMESTAMP,
            status VARCHAR2(20),
            metadata VARCHAR2(1000)
        )
        """,
        # 11. AGT_AGENT_TRACE
        """
        CREATE TABLE AGT_AGENT_TRACE (
            trace_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            workflow_id VARCHAR2(50),
            case_id VARCHAR2(50),
            agent_name VARCHAR2(100),
            step_name VARCHAR2(100),
            action_performed CLOB,
            rationale CLOB,
            status VARCHAR2(20),
            trace_ts TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """,
        # 12. GLD_CUSTOMER_ACCOUNTS
        """
        CREATE TABLE GLD_CUSTOMER_ACCOUNTS (
            account_id VARCHAR2(34) PRIMARY KEY,
            customer_name VARCHAR2(100),
            contact_info VARCHAR2(200),
            telegram_bot_token VARCHAR2(100),
            telegram_chat_id VARCHAR2(100)
        )
        """
    ]

    for stmt in ddl_statements:
        try:
            execute_statement(stmt)
            print(f"Created table successfully.")
        except Exception as e:
            print(f"Error executing DDL: {e}")

    print("✅ Schema recreation complete.")

if __name__ == "__main__":
    setup_schema()
