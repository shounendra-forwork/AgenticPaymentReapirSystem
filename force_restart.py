import os
import subprocess

print("--- [SYSTEM MAINTENANCE]: Surgical Application Reset ---")

# Step 1: Stop any existing Streamlit/Python processes surgically
try:
    # Use taskkill with filter to avoid killing the agent itself
    # We look for processes running 'streamlit' 
    subprocess.run(['taskkill', '/F', '/FI', 'WINDOWTITLE eq Streamlit*', '/IM', 'python.exe'], capture_output=True)
    subprocess.run(['taskkill', '/F', '/IM', 'streamlit.exe'], capture_output=True)
    print("1. Previous Application Instances Terminated.")
except Exception as e:
    print(f"Warning during stop: {e}")

# Step 2: Clear any port 8501/8502 locks if possible (not trivial in batch, just skip)

# Step 3: Start fresh
print("2. Starting Fresh High-Fidelity Infrastructure...")
subprocess.Popen(['D:\\anaconda3\\python.exe', '-m', 'streamlit', 'run', 'app.py', '--server.port', '8501'], shell=True)

print("--- RESET COMPLETE: Dashboard is restarting on Port 8501 ---")
