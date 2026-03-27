from db.connection import execute_query

print("--- ORACLE 23ai VECTOR_DISTANCE TEST ---")

try:
    sql = "SELECT VECTOR_DISTANCE('[1, 1, 1]', '[1, 1, 1.1]', COSINE) FROM DUAL"
    res = execute_query(sql)
    print(f"SUCCESS: Result = {res[0][0]}")
except Exception as e:
    print(f"FAILURE: {e}")
