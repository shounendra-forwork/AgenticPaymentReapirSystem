import os
from db.connection import execute_query

try:
    res = execute_query("SELECT table_name FROM user_tables WHERE table_name = 'GLD_ROUTING_AI_MEMORY'")
    if res:
        print(f"Table exists: {res[0][0]}")
    else:
        print("Table GLD_ROUTING_AI_MEMORY NOT found in user_tables.")
except Exception as e:
    print(f"Error checking table: {e}")
