import streamlit as st
import sqlite3
import pandas as pd
import json
from dotenv import load_dotenv
import os
from pathlib import Path

# Load configuration from .env
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

from src.graph import create_swarm_graph

st.set_page_config(page_title="Swarm Swarm Dashboard", layout="wide")

st.title("🤖 Polyglot Autonomous Swarm Dashboard")

db_path = os.getenv("DB_PATH", "swarm_state.db")
graph = create_swarm_graph(db_path)

# Simplified Model List
MODEL_OPTIONS = ["Default (CLI Handled)", "Custom (Write ID)"]
def get_model_val(selection, custom_val=None):
    if selection == "Custom (Write ID)":
        return custom_val if custom_val else None
    return None # Default CLI behavior

st.sidebar.header("Swarm Management")
if st.sidebar.button("🧹 Clear All History"):
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
            st.sidebar.success("Database cleared!")
            st.rerun()
    except Exception as e:
        st.sidebar.error(f"Error clearing DB: {e}")

st.sidebar.divider()
st.sidebar.header("➕ New Swarm Task")

with st.sidebar.form("new_task_form"):
    new_task_desc = st.text_area("Task Description")
    
    with st.expander("📝 Phase 0: Product"):
        pm_model = st.selectbox("Product Manager Model", MODEL_OPTIONS, index=0)
        mgr_model = st.selectbox("Agents Manager Model", MODEL_OPTIONS, index=0)
    
    with st.expander("🏗️ Phase 1: Architecture"):
        arch_model = st.selectbox("Architect Model", MODEL_OPTIONS, index=0)
        rev_model = st.selectbox("Reviewer Model", MODEL_OPTIONS, index=0)
        sre_model = st.selectbox("SRE Model", MODEL_OPTIONS, index=0)
    
    with st.expander("💻 Phase 2: Development"):
        dev_tool = st.radio("Primary Tool", ["kilo", "gemini"], index=0)
        dev_model = st.selectbox("Developer Model", MODEL_OPTIONS, index=0)
        dev_thinking = st.checkbox("Enable Thinking Mode", value=False)
        
    with st.expander("🛡️ Phase 3: Quality & Security"):
        auditor_model = st.selectbox("Auditor Model", MODEL_OPTIONS, index=0)
        qa_model = st.selectbox("QA (Verification) Model", MODEL_OPTIONS, index=0)

    with st.expander("🚀 Phase 4: Integration"):
        git_model = st.selectbox("Integrator Model", MODEL_OPTIONS, index=0)
        synth_model = st.selectbox("Synthesizer (Memory) Model", MODEL_OPTIONS, index=0)

    st.markdown("#### 🛠️ Custom Model Identifiers")
    custom_id = st.text_input("Expert Mode: Custom Model ID", placeholder="e.g. google/gemini-1.5-pro")

    with st.expander("🛠️ Swarm Strategy"):
        max_qa_retries = st.number_input("Max QA Bugfix Retries", min_value=1, max_value=10, value=3)
        mandatory_review = st.checkbox("Mandatory Alignment Gate", value=True, help="Pause after architecture design for manual approval")

    st.markdown("#### 📁 Workspace Settings")
    ws_mode = st.radio("Workspace Mode", ["Unique (Isolated)", "Common (Collaborative)"], index=0)
    
    submit_new_task = st.form_submit_button("🚀 Start Swarm")
    
    if submit_new_task and new_task_desc:
        import uuid
        new_thread_id = str(uuid.uuid4())
        swarm_home = os.getenv("SWARM_HOME", "/home/ubuntu/agents-swarm")
        
        if ws_mode == "Common (Collaborative)":
            workspace_path = os.path.join(swarm_home, "sandbox_ws")
        else:
            workspace_path = os.path.join(swarm_home, "sandbox_ws", new_thread_id)
            
        os.makedirs(workspace_path, exist_ok=True)
        
        initial_state = {
            "task": new_task_desc,
            "workspace_path": workspace_path,
            "review_status": "PENDING",
            "iteration_count": 0,
            "max_qa_retries": max_qa_retries,
            "mandatory_review": mandatory_review,
            "config": {
                "pm_model": get_model_val(pm_model, custom_id),
                "mgr_model": get_model_val(mgr_model, custom_id),
                "arch_model": get_model_val(arch_model, custom_id),
                "reviewer_model": get_model_val(rev_model, custom_id),
                "sre_model": get_model_val(sre_model, custom_id),
                "dev_tool": dev_tool,
                "dev_model": get_model_val(dev_model, custom_id),
                "dev_thinking_mode": dev_thinking,
                "auditor_model": get_model_val(auditor_model, custom_id),
                "qa_model": get_model_val(qa_model, custom_id),
                "git_model": get_model_val(git_model, custom_id),
                "synth_model": get_model_val(synth_model, custom_id)
            },
            "logs": [f"System: Task initialized by user. Thread ID: {new_thread_id}", f"System: Workspace created at {workspace_path}"]
        }
        
        try:
            # We use the same graph object loaded at the top
            graph.invoke(initial_state, {"configurable": {"thread_id": new_thread_id}})
            st.sidebar.success(f"Task started! ID: {new_thread_id[:8]}...")
            st.rerun()
        except Exception as e:
            st.sidebar.error(f"Error starting task: {e}")

st.sidebar.divider()
st.sidebar.header("🧵 Active Threads")

def get_swarm_threads():
    try:
        conn = sqlite3.connect(db_path)
        # Check if table exists first to avoid error on new DB
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='checkpoints'")
        if not cursor.fetchone():
            conn.close()
            return pd.DataFrame()
            
        # LangGraph stores checkpoints in (thread_id, checkpoint_ns, checkpoint_id, ...)
        query = "SELECT DISTINCT thread_id FROM checkpoints"
        df = pd.read_sql_query(query, conn)
        conn.close()
        return df
    except Exception as e:
        # Silently fail for the UI if the DB is just uninitialized
        return pd.DataFrame()

threads = get_swarm_threads()

if threads.empty:
    st.info("No swarm runs found in the database. Start a new run via the sidebar.")
else:
    st.sidebar.header("Recent Swarm Threads")
    selected_thread = st.sidebar.selectbox("Select Thread", threads["thread_id"].unique())
    
    # Fetch state machine for selected thread
    state = graph.get_state({"configurable": {"thread_id": selected_thread}})
    
    if state and state.values:
        val = state.values
        st.subheader(f"Current Phase: {val.get('current_agent', 'N/A')}")
        
        if st.button("🗑️ Delete This Thread", help="Permanently remove this session from history"):
            try:
                conn = sqlite3.connect(db_path)
                cur = conn.cursor()
                cur.execute("DELETE FROM checkpoints WHERE thread_id = ?", (selected_thread,))
                cur.execute("DELETE FROM writes WHERE thread_id = ?", (selected_thread,))
                conn.commit()
                conn.close()
                
                # Deletion logic: only delete if it's a unique folder (not the base sandbox_ws)
                ws_path = val.get("workspace_path")
                if ws_path and os.path.exists(ws_path):
                    # We only delete if exactly one level deeper than 'sandbox_ws' base
                    swarm_home = os.getenv("SWARM_HOME", "/home/ubuntu/agents-swarm")
                    base_ws = os.path.join(swarm_home, "sandbox_ws")
                    
                    if ws_path != base_ws and Path(ws_path).is_relative_to(base_ws):
                        import shutil
                        shutil.rmtree(ws_path)
                        st.success(f"Thread and workspace {selected_thread} deleted.")
                    else:
                        st.success(f"Thread {selected_thread} deleted. (Workspace preserved)")
                else:
                    st.success(f"Thread {selected_thread} deleted.")
                st.rerun()
            except Exception as e:
                st.error(f"Error deleting thread: {e}")

        # Main Workspace View using Tabs
        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["🚀 Roadmap", "📋 Requirements", "🏗️ Design & SRE", "💻 Implementation", "🛡️ Quality & Git", "🧠 Swarm Cognition"])
        
        with tab1:
            st.markdown("### 🗺️ Project Roadmap")
            roadmap = val.get("task_roadmap", [])
            if roadmap:
                df = pd.DataFrame(roadmap)
                st.table(df)
            else:
                st.info("Roadmap is being generated by the Manager...")

        with tab2:
            st.markdown("### 📋 System Requirements")
            col_req1, col_req2 = st.columns(2)
            with col_req1:
                st.markdown("**Functional (Product)**")
                for r in val.get("functional_requirements", ["N/A"]):
                    st.write(f"- {r}")
            with col_req2:
                st.markdown("**Non-Functional (Architecture)**")
                for r in val.get("non_functional_requirements", ["N/A"]):
                    st.write(f"- {r}")

        with tab3:
            st.markdown("### 🏗️ Technical Foundation")
            st.markdown("#### Formal Design Document")
            st.markdown(val.get("design_doc", "Drafting..."))
            st.divider()
            st.markdown("#### SRE Reliability Report")
            st.code(val.get("sre_report", "Pending SRE review..."), language="markdown")
            st.divider()
            st.markdown("#### Architecture Decision Records (ADR)")
            for adr in val.get("adr_list", []):
                st.info(adr)

        with tab4:
            st.markdown("### 📝 Implementation Details")
            st.write(f"**Task Description:** {val.get('task')}")
            st.markdown("#### Developer Plan")
            st.code(val.get("plan", "Plan not started yet"), language="markdown")
            
        with tab5:
            st.markdown("### 🧪 Quality Assurance")
            st.markdown(f"**QA Iteration:** {val.get('iteration_count', 0)} / {val.get('max_qa_retries', 3)}")
            st.markdown("#### Test Execution Logs")
            st.code(val.get("test_results", "Waiting for execution..."), language="log")
            st.divider()
            st.markdown("#### Security Analysis")
            st.code(val.get("security_results", "N/A"), language="log")

        with tab6:
            st.markdown("### 🧠 Swarm Cognition & Long-term Memory")
            from src.utils.meta_engine import load_product_memory, load_skills_and_rules
            
            col_meta1, col_meta2 = st.columns(2)
            with col_meta1:
                st.markdown("#### 📜 Global Rules & Skills")
                st.markdown(load_skills_and_rules())
            
            with col_meta2:
                st.markdown("#### 📖 Persistent Product Memory")
                st.markdown(load_product_memory())

        st.divider()
        st.markdown("### 🔍 Human Review & Alignment Gate")
        
        # Activity History (Logs)
        with st.expander("🕒 Detailed Activity Log"):
            logs = val.get("logs", [])
            if logs:
                for log in reversed(logs):
                    st.write(f"- {log}")
            else:
                st.info("Waiting for agent initialization...")

        feedback = st.text_area("Adjustment Feedback (Optional)", value=val.get("review_feedback", ""), help="Provide feedback if rejecting or requesting changes")
        
        if val.get("review_status") == "PENDING":
            col_btn1, col_btn2 = st.columns(2)
            with col_btn1:
                if st.button("✅ Approve Alignment"):
                     graph.update_state({"configurable": {"thread_id": selected_thread}}, 
                                      {"review_status": "APPROVED", "review_feedback": feedback})
                     st.success("Technical Alignment Approved! Starting parallel implementation...")
                     graph.invoke(None, {"configurable": {"thread_id": selected_thread}})
                     st.rerun()
            with col_btn2:
                if st.button("❌ Request Technical Change"):
                     graph.update_state({"configurable": {"thread_id": selected_thread}}, 
                                      {"review_status": "REJECTED", 
                                       "review_feedback": feedback})
                     st.warning("Feedback sent to Manager. Re-planning...")
                     graph.invoke(None, {"configurable": {"thread_id": selected_thread}})
                     st.rerun()
        else:
            st.info(f"Alignment Gate Status: {val.get('review_status')}")
            if st.button("🔄 Re-open Project & Request Changes"):
                 graph.update_state({"configurable": {"thread_id": selected_thread}}, 
                                  {"review_status": "REJECTED", 
                                   "review_feedback": feedback},
                                  as_node="human_review")
                 st.warning("Project re-opened for adjustments.")
                 graph.invoke(None, {"configurable": {"thread_id": selected_thread}})
                 st.rerun()

    else:
        st.error("Thread state unavailable.")
