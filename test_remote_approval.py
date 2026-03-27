import os
import sys
import subprocess
from db.connection import execute_query
from app.services.data_service import reset_to_source, validate_all_source
from app.agents.orchestrator import run_agent_for_pmt, resume_after_funding
from app.services.telegram_bot_poller import tg_poller

def test_remote_approval():
    print("--- 1. Re-seeding Data ---")
    subprocess.run(['d:\\anaconda3\\python.exe', 'seed_golden_data.py'])
    
    print("--- 2. Reset & Validate ---")
    reset_to_source()
    validate_all_source()
    
    print("--- 3. Trigger AI Agent for PMT-FUND-01 ---")
    res = run_agent_for_pmt('PMT-FUND-01')
    print('Init Result:', res)
    
    if res['status'] == 'AWAITING_FUNDS':
        wf_id = res['wf_id']
        print(f"--- 4. Simulating Remote Telegram Approval (WF: {wf_id}) ---")
        
        # Mock Telegram Callback
        mock_query = {
            'id': '123', 
            'data': f'approve|{wf_id}|PMT-FUND-01', 
            'message': {
                'chat': {'id': 1}, 
                'message_id': 1, 
                'text': 'Insufficient funds found.'
            }
        }
        
        # We need to mock the requests.post inside handle_callback to avoid real API errors during test
        # But since tg_poller just prints error if it fails, it's fine for now.
        tg_poller.handle_callback(mock_query)
        
        print("--- 5. Verifying Final State ---")
        final_status = execute_query("SELECT status FROM AGT_AGENT_TRACE WHERE workflow_id = :1 AND step_name = 'FINALIZE'", (wf_id,))
        if final_status:
            print(f"Final Step Status: {final_status[0][0]}")
        else:
            print("Final Step NOT FOUND!")
            
        balance = execute_query("SELECT available_balance FROM SRC_ACCOUNT_BALANCE WHERE account_id = 'ACC-FUND-LOW'")[0][0]
        print(f"Final Balance: {balance}")

        exc_state = execute_query("SELECT action_state FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = 'PMT-FUND-01'")[0][0]
        print(f"Exception Action State: {exc_state}")

if __name__ == "__main__":
    test_remote_approval()
