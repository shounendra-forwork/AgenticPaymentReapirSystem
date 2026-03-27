import os
# Set TNS_ADMIN for wallet lookup
os.environ["TNS_ADMIN"] = os.path.abspath("wallet")

from db.connection import get_connection

def test_conn():
    full_dsn = """(description= (retry_count=20)(retry_delay=3)(address=(protocol=tcps)(port=1522)(host=adb.ap-hyderabad-1.oraclecloud.com))(connect_data=(service_name=g8aad10898e6614_reconcilationdb_low.adb.oraclecloud.com))(security=(ssl_server_dn_match=yes)))"""
    print(f"Testing DB Connection (NO timeout) using Full DSN...")
    try:
        # Override the timeout manually in the test script to see a full error
        import oracledb
        user = os.getenv("ORACLE_USER")
        password = os.getenv("ORACLE_PASSWORD")
        wallet_location = os.getenv("ORACLE_WALLET_LOCATION", "wallet")
        wallet_password = os.getenv("ORACLE_WALLET_PASSWORD")
        
        print("Connecting via oracledb.connect()...")
        conn = oracledb.connect(
            user=user,
            password=password,
            dsn=full_dsn,
            config_dir=wallet_location,
            wallet_location=wallet_location,
            wallet_password=wallet_password
        )
        
        with conn.cursor() as cursor:
            cursor.execute("SELECT 'CONNECTED' FROM DUAL")
            res = cursor.fetchall()
            if res and res[0][0] == 'CONNECTED':
                print("✅ DB Connectivity Test: SUCCESS")
                print(f"Result: {res}")
            else:
                print("❌ DB Connectivity Test: FAILED (Unexpected result)")
    except TimeoutError:
        print("❌ DB Connectivity Test: FAILED (Timeout after 60s)")
    except Exception as e:
        print(f"❌ DB Connectivity Test: FAILED (Error: {str(e)})")

if __name__ == "__main__":
    test_conn()
