import streamlit as st
import pandas as pd
import os
import time
from db.connection import execute_query, execute_statement
from app.services.data_service import reset_to_source, validate_all_source
from app.agents.orchestrator import run_agent_for_pmt, resume_after_funding
from app.services.telegram_bot_poller import tg_poller

import streamlit.components.v1 as components

# Start Telegram Poller in background (only once)
if "poller_started" not in st.session_state:
    tg_poller.start_in_background()
    st.session_state.poller_started = True

# --- Browser Refresh Helper ---
def force_browser_refresh():
    if hasattr(st, "rerun"):
        st.rerun()
    else:
        st.experimental_rerun()

# Set TNS_ADMIN
os.environ["TNS_ADMIN"] = os.path.abspath("wallet")

# --- Graphviz Diagram Helper ---
def generate_flow_dot(workflow_id, grey_out=False):
    # Fetch traces for the workflow
    traces = execute_query("SELECT step_name, status, agent_name, action_performed, rationale FROM AGT_AGENT_TRACE WHERE workflow_id = :1 ORDER BY trace_ts", (workflow_id,))
    if not traces:
        # Fallback for empty trace
        return 'digraph G { node [shape=box]; "Awaiting Logs..." }'
    
    # Extract state from traces
    ai_strategy = "PENDING"
    final_decision = "PENDING"
    completed_steps = set()
    awaiting_steps = set()
    
    for row in traces:
        step, status, agent, action, rationale = row # Unpacking matches the query order
        
        if status in ["COMPLETED", "SUCCESS"]:
            completed_steps.add(step)
        if status == "AWAITING":
            awaiting_steps.add(step)
            
        # Strategy Detection
        if step == "PLAN_REPAIR" and status == "COMPLETED":
            if action and action.startswith("Strategy: "):
                ai_strategy = action.replace("Strategy: ", "")
            elif action:
                ai_strategy = action
        if step == "EXECUTE" and status == "COMPLETED":
            if action and "Applying" in action:
                ai_strategy = action.replace("Applying ", "")
        if "ESCALATION" in step:
            ai_strategy = "ESCALATION"
        if step == "FINALIZE" and status in ["SUCCESS", "COMPLETED"]:
            final_decision = action

    if grey_out:
        # Fully greyed out state for Sanctioned Block
        dot = f"""
        digraph G {{
            graph [rankdir=LR, pad=0.3, nodesep=0.6, ranksep=1.0, bgcolor="white"];
            node [shape=box, style="filled,rounded", fontname="Segoe UI Bold", fontsize=20, height=0.9, width=3.5, penwidth=2.5, fillcolor="#e5e7eb", fontcolor="black", color="#cbd5e1"];
            edge [color="#e5e7eb", penwidth=2.5, style="dashed", fontname="Segoe UI Semibold", fontsize=10];

            Start [label="📥 NEW EXCEPTION"];
            Rec [label="🔍 Perception & Context"];
            Plan [label="🧠 Planning\\n[STRATEGY: BLOCK]"];
            Exec [label="⚡ Tools & Execution"];
            Esc [label="👤 Human Collaboration"];
            Fin [label="✅ Reason & Finalize\\n[DECISION: BLOCKED]"];
            End [label="🏁 Payment Blocked"];

            Start -> Rec; Rec -> Plan; Plan -> Exec; Plan -> Esc; Exec -> Fin; Esc -> Exec; Fin -> End;
        }}
        """
        return dot

    completed_steps = {row[0] for row in traces if row[1] in ["COMPLETED", "SUCCESS"]}
    awaiting_steps = {row[0] for row in traces if row[1] == "AWAITING"}
    
    def get_color(step, d_fill="#e5e7eb", d_font="black"):
        if step in completed_steps: return "#9fc7a5", "black" # Pale Green
        if step in awaiting_steps: return "#fde68a", "black" # Light Yellow
        return d_fill, d_font
    
    c_start, f_start = get_color("START")
    c_rec, f_rec = get_color("RECONCILE")
    c_plan, f_plan = get_color("PLAN_REPAIR")
    c_mem, f_mem = get_color("VECTOR_CHECK")
    c_exec, f_exec = get_color("EXECUTE")
    c_esc, f_esc = get_color("ESCALATION")
    c_fin, f_fin = get_color("FINALIZE")
    c_end = "#9fc7a5" if "FINALIZE" in completed_steps else "#e5e7eb"
    f_end = "black"

    # Strategy List with Selection Highlighting (Extracting from Log)
    norm_strat = ai_strategy.upper().replace("_", " ")
    # Also check the 'action' or 'rationale' for the strategy keyword
    found_strat = "PENDING"
    for s in ["DATA", "ROUTING", "FUNDING", "KYC", "COMPLIANCE", "BLOCK", "ESCALAT"]:
        if s in norm_strat:
            found_strat = s
            break
            
    is_esc_active = "ESCALATION" in awaiting_steps
    is_repair_done = "EXECUTE" in completed_steps or "FINALIZE" in completed_steps
    
    def get_strat_color(s_key):
        if found_strat == s_key:
            if is_esc_active: return "#fde68a" # Yellow if awaiting human
            if is_repair_done: return "#9fc7a5" # Green if finished
            return "#fde68a" # Default highlight yellow
        return "#e5e7eb" # Grey default
            
    all_strats = [
        ("DATA REPAIR", get_strat_color("DATA"), "black"),
        ("ROUTING FIX", get_strat_color("ROUTING"), "black"),
        ("FUNDING REQ", get_strat_color("FUNDING"), "black"),
        ("KYC VERIFY", get_strat_color("KYC"), "black"),
        ("COMPLIANCE", get_strat_color("COMPLIANCE"), "black"),
        ("ESCALATE", get_strat_color("ESCALAT"), "black")
    ]

    plan_header_color = "#9fc7a5" if "PLAN_REPAIR" in completed_steps else "#e5e7eb"
    plan_border_color = "#6b7280"
    plan_header_text = "black"

    plan_table = f"""<<TABLE BORDER="3" CELLBORDER="1" CELLSPACING="1" CELLPADDING="3" BGCOLOR="white" COLOR="{plan_border_color}">
      <TR><TD BGCOLOR="{plan_header_color}" HEIGHT="30"><FONT COLOR="{plan_header_text}" POINT-SIZE="16"><B>🧠 AGENTIC PLANNING (LLM)</B></FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[0][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[0][0]}</FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[1][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[1][0]}</FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[2][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[2][0]}</FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[3][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[3][0]}</FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[4][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[4][0]}</FONT></TD></TR>
      <TR><TD BGCOLOR="{all_strats[5][1]}"><FONT POINT-SIZE="15" COLOR="black">{all_strats[5][0]}</FONT></TD></TR>
    </TABLE>>"""

    # Color and Style logic
    c_p_exec = "#9fc7a5" if "EXECUTE" in completed_steps else "#e5e7eb"
    c_p_esc = "#9fc7a5" if "ESCALATION" in completed_steps or "ESCALATION" in awaiting_steps else "#e5e7eb"
    s_p_exec = "solid" if "EXECUTE" in completed_steps else "dashed"
    s_p_esc = "solid" if c_p_esc == "#9fc7a5" else "dashed"
    c_p_appr = "#9fc7a5" if ("EXECUTE" in completed_steps and c_p_esc == "#9fc7a5") else "#e5e7eb"

    # Build Dynamic Graph Definition
    fin_label = f"✅ Reason & Finalize\\n[{final_decision}]"
    lines = [
        'digraph G {',
        'graph [rankdir=LR, pad=0.3, nodesep=0.5, ranksep=1.5, bgcolor="white", layout=dot];',
        'node [shape=box, style="filled,rounded", fontname="Arial", fontsize=20, height=0.9, width=3.5, penwidth=2.5, fixedsize=true];',
        'edge [color="#9fc7a5", penwidth=2.5, fontname="Arial", fontsize=12, arrowsize=0.9];'
    ]

    # Helper for the 'Activation Flow' (All nodes visible, green/yellow on progress)
    def add_node(node_id, label, style_type):
        c_fill, c_font = get_color(style_type)
        if node_id == "Plan":
            lines.append(f'Plan [shape=none, label={plan_table}, fillcolor="white", style="", fixedsize=false];')
        else:
            lines.append(f'{node_id} [label="{label}", fillcolor="{c_fill}", fontcolor="{c_font}"];')

    # Status Definitions (Always visible as per rollback request)
    add_node("Start", "📥 NEW EXCEPTION", "START")
    add_node("Rec", "🔍 Perception & Context", "RECONCILE")
    add_node("Plan", "Agentic Planning", "PLAN_REPAIR")
    add_node("Mem", "🧠 Vector Knowledge Search", "VECTOR_CHECK")
    add_node("Esc", "👤 Human Collaboration", "ESCALATION")
    add_node("Exec", "⚡ Tools & Execution", "EXECUTE")
    add_node("Fin", fin_label, "FINALIZE")
    add_node("End", "🏁 Payment Settled", "FINALIZE")

    # Edge Activation Logic
    def get_e_color(step): return "#9fc7a5" if step in completed_steps else "#e5e7eb"
    def get_e_style(step): return "solid" if step in completed_steps else "dashed"
    
    lines.append(f'Start -> Rec [color="{get_e_color("START")}", style="{get_e_style("START")}"];')
    lines.append(f'Rec -> Plan [color="{get_e_color("RECONCILE")}", style="{get_e_style("RECONCILE")}"];')
    
    # Path Logic (Handles Mem Match vs Escalation vs Auto Repair)
    is_behavior_bypass = any("NEURAL_MATCH" == row[0] for row in traces)
    is_mem_match = "AUTO_MATCH" in completed_steps or is_behavior_bypass
    is_esc = "ESCALATION" in completed_steps or "ESCALATION" in awaiting_steps
    has_mem_check = "VECTOR_CHECK" in completed_steps
    flow_source = "Mem" if has_mem_check else "Plan"

    c_plan_mem = "#9fc7a5" if has_mem_check else "#e5e7eb"
    s_plan_mem = "solid" if has_mem_check else "dashed"
    lines.append(f'Plan -> Mem [color="{c_plan_mem}", style="{s_plan_mem}"];')

    # Define all paths with conditional coloring
    match_label = "[BEHAVIOR_BYPASS]" if is_behavior_bypass else "[MEM_MATCH]"
    lines.append(f'{flow_source} -> Exec [label="{match_label}", color="{get_e_color("AUTO_MATCH") if is_mem_match else "#cbd5e1"}", style="{"solid" if is_mem_match else "dashed"}"];')
    lines.append(f'{flow_source} -> Esc [label="[NEW_PATTERN]", color="{get_e_color("PLAN_REPAIR") if is_esc else "#cbd5e1"}", style="{"solid" if is_esc else "dashed"}"];')
    lines.append(f'Esc -> Exec [label="Approved", color="{get_e_color("EXECUTE") if "EXECUTE" in completed_steps else "#cbd5e1"}", style="{"solid" if ("EXECUTE" in completed_steps and is_esc) else "dashed"}"];')
    lines.append(f'Exec -> Fin [color="{get_e_color("EXECUTE")}"];')
    lines.append(f'Fin -> End [color="{get_e_color("FINALIZE")}"];')

    lines.append('}')
    return "\n".join(lines)

# --- UI Configuration ---
st.set_page_config(page_title="Advance Banking System", layout="wide")

# Wells Fargo Theming (Generic Premium)
st.markdown("""
<style>
    /* Global Anti-Aliasing for High-Res/Zoomed Displays */
    html, body, [class*="css"] {
        -webkit-font-smoothing: antialiased !important;
        -moz-osx-font-smoothing: grayscale !important;
        text-rendering: optimizeLegibility !important;
    }

    .wf-title { color: #D71E28; font-weight: 800; font-size: 2.5rem; margin-bottom: 0; }
    .card { background: white; padding: 20px; border-radius: 12px; border-left: 5px solid #FFD200; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px; }
    .stButton>button { background-color: #D71E28; color: white; border: none; font-weight: bold; border-radius: 8px; padding: 0.5rem 1rem; }
    .stButton>button:hover { background-color: #B31922; color: white; border: none; }
    
    /* Hide Sidebar completely */
    [data-testid="stSidebar"] { display: none; }
    section[data-testid="stSidebar"] { display: none; }
    button[kind="header"] { display: none; }
    
    /* Adjust Main Header and Padding */
    header { visibility: hidden; height: 0; }
    [data-testid="stHeader"] { visibility: hidden; height: 0; }
    
    .block-container {
        padding-top: 0.5rem !important;
        padding-bottom: 0rem !important;
        max-width: 95% !important;
    }
    
    /* Ensure Metric Labels are visible */
    [data-testid="stMetricLabel"] {
        color: #555 !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        font-size: 0.8rem !important;
    }
    
    /* Disable the 'greying out' / loading state globally for the dashboard */
    .stApp > div { opacity: 1 !important; }
    
    /* Completely hide any 'Running' / 'Thinking' / 'Computing' status widgets that cause flicker */
    [data-testid="stStatusWidget"], .stStatusWidget, [data-testid="stStatusWidgetPlaceholder"] { 
        display: none !important; 
        visibility: hidden !important; 
        height: 0 !important;
        margin: 0 !important;
    }
    
    /* Ensure the Graphviz container stays solid during fragment re-runs */
    [data-testid="stGraphvizChart"] {
        min-height: 250px !important;
        overflow: visible !important;
    }
    [data-testid="stGraphvizChart"] > div {
        opacity: 1 !important;
        transition: none !important;
        background: white !important;
        min-height: 250px !important;
    }

    /* Hide the 'Running...' spinner atop of elements */
    [data-testid="stSpinner"] { display: none !important; }
</style>
""", unsafe_allow_html=True)

# --- Reactive State Initialization ---
def update_all_metrics():
    res = execute_query("""
        SELECT 
            (SELECT COUNT(*) FROM SRC_PAYMENTS_RAW), 
            (SELECT COUNT(DISTINCT payment_id) FROM STG_PAYMENT_EXCEPTIONS WHERE action_state != 'SANCTIONED'), 
            (SELECT COUNT(DISTINCT payment_id) FROM STG_PAYMENT_EXCEPTIONS WHERE action_state = 'SANCTIONED'),
            (SELECT COUNT(*) FROM STG_PAYMENTS_VALIDATED),
            (SELECT COUNT(*) FROM OPR_PAYMENTS_CURRENT)
        FROM DUAL
    """)[0]
    st.session_state.metric_src = res[0]
    st.session_state.metric_exc = res[1]
    st.session_state.metric_san = res[2]
    st.session_state.metric_val = res[3]
    st.session_state.metric_set = res[4]

# --- Live Sync Poller (Background Check for External Signals) ---
@st.fragment(run_every="5s")
def sync_agent_background():
    # Only poll if there's something to track
    res = execute_query("SELECT MAX(trace_ts) FROM AGT_AGENT_TRACE")
    latest_ts = res[0][0] if res and res[0][0] else None
    
    if "last_sync_ts" not in st.session_state:
        st.session_state.last_sync_ts = latest_ts
        return
        
    if latest_ts and latest_ts != st.session_state.last_sync_ts:
        st.session_state.last_sync_ts = latest_ts
        update_all_metrics()
        force_browser_refresh()

# Call the background poller at initialization
sync_agent_background()

if "metric_src" not in st.session_state or "metric_exc" not in st.session_state or "metric_san" not in st.session_state or "metric_val" not in st.session_state or "metric_set" not in st.session_state:
    update_all_metrics()

# --- Top Control Bar (Horizontal) ---
b1, b2, b3 = st.columns(3)

with b1:
    if st.button("🔄 System Reset", use_container_width=True):
        with st.spinner("🧹 Resetting..."):
            if reset_to_source():
                update_all_metrics()
                st.success("✅ Reset Complete!")
                time.sleep(1.5)
                force_browser_refresh()

with b2:
    if st.button("🚀 Trigger Validation", use_container_width=True):
        with st.spinner("🕵️ Scanning..."):
            from app.services.data_service import validate_all_source
            validate_all_source()
            update_all_metrics()
            st.success("✅ Scan complete!")
            time.sleep(1.5)
            force_browser_refresh()

with b3:
    if st.button("🌊 Process All Valid", type="primary", use_container_width=True):
        with st.spinner("💸 Settling..."):
            from app.services.data_service import process_all_valid
            count = process_all_valid()
            update_all_metrics()
            st.success(f"✅ Settled {count} payments!")
            time.sleep(1.5)
            force_browser_refresh()

# --- AI Agentic Trigger (Surgical Payment-Wise Repair) ---
query_pending = """
SELECT DISTINCT e.payment_id, p.payer_account, e.exception_code
FROM STG_PAYMENT_EXCEPTIONS e
JOIN SRC_PAYMENTS_RAW p ON e.payment_id = p.payment_id
WHERE e.action_state NOT IN ('COMPLETED', 'PENDING_HUMAN', 'SANCTIONED')
"""
pending_data = execute_query(query_pending)
if pending_data:
    pmt_choices = [f"{row[0]} (Acc: {row[1]})" for row in pending_data]
    a1, a2 = st.columns([3, 1])
    with a1:
        pmt_selection = st.selectbox("🎯 Select Specific Payment for AI Repair", pmt_choices, label_visibility="collapsed")
        target_pmt_id = pmt_selection.split(" ")[0]
    with a2:
        if st.button("🪄 Run AI Repair", use_container_width=True):
            with st.spinner("Analyzing..."):
                # Use current selection
                pmt_id = target_pmt_id
                # Quick check for sanction
                exc_res = execute_query("SELECT exception_code FROM STG_PAYMENT_EXCEPTIONS WHERE payment_id = :1", (pmt_id,))
                exc_code = exc_res[0][0] if exc_res else ""
                
                st.session_state.grey_flow = bool(exc_code == 'ERR_COMPLIANCE_HIT')
                
                import threading, uuid
                wf_id = f"WF-{uuid.uuid4().hex[:8].upper()}"
                st.session_state.last_wf = wf_id
                
                from app.agents.orchestrator import run_agent_for_pmt
                threading.Thread(target=run_agent_for_pmt, args=(pmt_id, wf_id)).start()
                st.toast(f"🚀 AI Repair started for {pmt_id}")

# --- Metrics Display (Compact) ---
m_cols = st.columns(5)
m_cols[0].metric("Total Records", st.session_state.metric_src)
m_cols[1].metric("Exceptions", st.session_state.metric_exc, delta="Action Needed" if st.session_state.metric_exc > 0 else None)
m_cols[2].metric("Sanctioned Hits", st.session_state.metric_san)
m_cols[3].metric("Validated", st.session_state.metric_val)
m_cols[4].metric("Settled", st.session_state.metric_set)

# --- Main Display Tabs ---
tab_agt, tab_exc, tab_bal, tab_val, tab_set = st.tabs(["📑 Agent Trace", "🛰️ Exceptions & Sanctions", "🏦 Live Balances", "🛡️ Logic Hub (Validated)", "✅ Settled Hub"])

with tab_agt:
    # 1. Flow Diagram (Static vs Live)
    if "last_wf" in st.session_state:
        wf_id = st.session_state.last_wf
        
        def render_agent_trace_view(wf_id, traces):
            # Fetch account number for this workflow
            acc_res = execute_query("SELECT DISTINCT p.payer_account FROM AGT_AGENT_TRACE t JOIN SRC_PAYMENTS_RAW p ON t.case_id = p.payment_id WHERE t.workflow_id = :1", (wf_id,))
            acc_num = acc_res[0][0] if acc_res else "N/A"
            
            st.markdown(f"#### 🧬 Orchestration Flow: `{wf_id}` | Account: `{acc_num}`")
            grey_out = st.session_state.get("grey_flow", False)
            
            # Use a persistent container to prevent flicker during polling
            chart_container = st.empty()
            
            try:
                dot_code = generate_flow_dot(wf_id, grey_out=grey_out)
                
                # Update ONLY if changed to suppress the loading/greying overlay
                last_dot = st.session_state.get(f"last_dot_{wf_id}", "")
                if dot_code != last_dot:
                    st.session_state[f"last_dot_{wf_id}"] = dot_code
                
                chart_container.graphviz_chart(st.session_state[f"last_dot_{wf_id}"], use_container_width=True)
            except Exception as e:
                st.error(f"Flow Visualization Error: {str(e)}")
            
            if traces:
                # Optimized Column Order: Timestamp, Account, PmtID, Agent, Step, Rationale, Action, Status
                cols = ["Timestamp", "Agent", "Step", "PmtID", "Account", "Action", "Rationale", "Status"]
                df_traces = pd.DataFrame(traces, columns=cols)
                # Reordering to USER exact request
                df_traces = df_traces[["Timestamp", "Account", "PmtID", "Agent", "Step", "Rationale", "Action", "Status"]]
                st.dataframe(df_traces, use_container_width=True)

        # Check for pre-existing 'Done' state to avoid fragment overhead
        if st.session_state.get(f"done_{wf_id}", False):
            # Static view
            traces = execute_query("""
                SELECT t.trace_ts, t.agent_name, t.step_name, t.case_id, p.payer_account, t.action_performed, t.rationale, t.status 
                FROM AGT_AGENT_TRACE t
                JOIN SRC_PAYMENTS_RAW p ON t.case_id = p.payment_id
                WHERE t.workflow_id = :1 
                ORDER BY t.trace_ts DESC
            """, (wf_id,))
            render_agent_trace_view(wf_id, traces)
        else:
            # Live polling fragment
            @st.fragment(run_every="1s")
            def live_agent_view():
                traces = execute_query("""
                    SELECT t.trace_ts, t.agent_name, t.step_name, t.case_id, p.payer_account, t.action_performed, t.rationale, t.status 
                    FROM AGT_AGENT_TRACE t
                    JOIN SRC_PAYMENTS_RAW p ON t.case_id = p.payment_id
                    WHERE t.workflow_id = :1 
                    ORDER BY t.trace_ts DESC
                """, (wf_id,))
                render_agent_trace_view(wf_id, traces)
                
                # Check for terminal state
                terminal_reached = any(t[2] in ['FINALIZE', 'ESCALATION'] and t[7] in ['SUCCESS', 'COMPLETED', 'AWAITING'] for t in traces)
                if terminal_reached:
                    st.session_state[f"done_{wf_id}"] = True
                    st.rerun()
            
            live_agent_view()
    else:
        st.info("Select a payment and 'Run AI Repair' to see the agentic flow.")

    # 3. Human-in-the-Loop Section
    st.markdown("---")
    st.markdown("#### ⏳ Tasks Awaiting Human Action")
    pending = execute_query("SELECT workflow_id, case_id, action_performed, rationale FROM AGT_AGENT_TRACE WHERE status = 'AWAITING'")
    if pending:
        for wf_id, case_id, action, rationale in pending:
            with st.expander(f"Approval Required: {case_id} (WF: {wf_id})", expanded=True):
                st.write(f"**Action:** {action}")
                st.write(f"**Reason:** {rationale}")
                if st.button(f"✅ Approve Fund Top-up for {case_id}", key=f"btn_{wf_id}"):
                    with st.spinner("Resuming agentic repair..."):
                        from app.agents.orchestrator import resume_after_funding
                        res = resume_after_funding(wf_id, case_id)
                        st.session_state.last_wf = wf_id
                        update_all_metrics()
                        force_browser_refresh()
    else:
        st.success("No pending human actions. All systems automated!")

    # 4. Archival Lookup (Bottom of Agent Trace Tab)
    st.markdown("---")
    acc_with_traces = execute_query("""
        SELECT DISTINCT p.payer_account 
        FROM AGT_AGENT_TRACE t
        JOIN SRC_PAYMENTS_RAW p ON t.case_id = p.payment_id
        ORDER BY p.payer_account
    """)
    if acc_with_traces:
        c1, c2, c3 = st.columns([2, 2, 1])
        with c1:
            sel_acc = st.selectbox("🏦 Filter by Account", [a[0] for a in acc_with_traces], key="hist_acc")
        with c2:
            pmts_for_acc = execute_query("""
                SELECT DISTINCT t.case_id 
                FROM AGT_AGENT_TRACE t
                JOIN SRC_PAYMENTS_RAW p ON t.case_id = p.payment_id
                WHERE p.payer_account = :1
                ORDER BY t.case_id DESC
            """, (sel_acc,))
            pmt_hist = st.selectbox("💳 Select Payment ID", [p[0] for p in pmts_for_acc], key="hist_pmt")
        with c3:
            st.write("") # Padding
            if st.button("👁️ Load History", use_container_width=True):
                # Fetch WF and also check for sanctioned status in history
                hist_res = execute_query("""
                    SELECT t.workflow_id, e.exception_code 
                    FROM AGT_AGENT_TRACE t 
                    LEFT JOIN STG_PAYMENT_EXCEPTIONS e ON t.case_id = e.payment_id 
                    WHERE t.case_id = :1 
                    ORDER BY t.trace_ts DESC 
                    FETCH FIRST 1 ROW ONLY
                """, (pmt_hist,))
                if hist_res:
                    wf_id_hist, exc_code_hist = hist_res[0]
                    st.session_state.last_wf = wf_id_hist
                    st.session_state.grey_flow = bool(exc_code_hist == 'ERR_COMPLIANCE_HIT')
                    force_browser_refresh()

with tab_exc:
    query_exc = """
    SELECT e.payment_id, p.payer_account, e.exception_code, e.severity, e.reason_summary, e.action_state 
    FROM STG_PAYMENT_EXCEPTIONS e 
    LEFT JOIN SRC_PAYMENTS_RAW p ON e.payment_id = p.payment_id
    """
    data_exc = execute_query(query_exc)
    if data_exc:
        df_exc = pd.DataFrame(data_exc, columns=["PmtID", "Account", "Code", "Sev", "Reason", "Action"])
        st.dataframe(df_exc, use_container_width=True)
    else:
        st.success("No active exceptions detected.")

with tab_bal:
    st.markdown("##### 🏦 Live Reconciled Balances")
    balances = execute_query("SELECT account_id, available_balance, currency FROM SRC_ACCOUNT_BALANCE")
    if balances:
        df_bal = pd.DataFrame(balances, columns=["Account", "Balance", "Curr"])
        st.dataframe(df_bal, use_container_width=True, hide_index=True)
    else:
        st.error("Balance data unavailable.")

with tab_val:
    st.markdown("##### Payments Ready for Settlement")
    query_val = """
    SELECT v.payment_id, p.payer_account, p.amount, v.status 
    FROM STG_PAYMENTS_VALIDATED v
    JOIN SRC_PAYMENTS_RAW p ON v.payment_id = p.payment_id
    """
    data_val = execute_query(query_val)
    if data_val:
        df_val = pd.DataFrame(data_val, columns=["PmtID", "Account", "Amount", "Status"])
        st.dataframe(df_val, use_container_width=True)
    else:
        st.info("No validated payments awaiting processing.")

with tab_set:
    data_set = execute_query("SELECT p.payment_id, p.payer_account, p.amount, c.current_status, c.last_updated FROM OPR_PAYMENTS_CURRENT c JOIN SRC_PAYMENTS_RAW p ON c.payment_id = p.payment_id ORDER BY c.last_updated DESC")
    if data_set:
        df_set = pd.DataFrame(data_set, columns=["PmtID", "Payer", "Amount", "Status", "Settled At"])
        st.dataframe(df_set, use_container_width=True)
    else:
        st.info("No payments settled yet.")

# (End of Data Hub tab container)

# --- Footer ---
st.markdown("---")
st.caption("Advances Banking System | PRS Fresh | Internal Development Sandbox")
