import os
import sys
from db.connection import get_connection

def validate():
    print("--- Oracle Connectivity Validation ---")
    try:
        conn = get_connection(timeout=30)
        print("✅ Connection established successfully!")
        
        with conn.cursor() as cursor:
            cursor.execute("SELECT USER, SYSDATE FROM DUAL")
            user, sysdate = cursor.fetchone()
            print(f"Connected as: {user}")
            print(f"Database time: {sysdate}")
            
            cursor.execute("SELECT table_name FROM user_tables FETCH FIRST 5 ROWS ONLY")
            tables = cursor.fetchall()
            print(f"Existing tables (first 5): {[t[0] for t in tables]}")
            
        conn.close()
        print("✅ Validation complete.")
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    validate()
