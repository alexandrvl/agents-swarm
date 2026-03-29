from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import StateGraph, END
from src.schema import AgentState
from src.nodes.agents import (
    architect_node,
    developer_node,
    qa_node,
    security_auditor_node,
    git_integrator_node
)
from src.nodes.collaboration import (
    product_manager_node,
    manager_node,
    reviewer_architect_node,
    sre_node
)
from src.nodes.documentation import documentation_node
from src.nodes.synthesizer import memory_synthesizer_node
from dotenv import load_dotenv
import os

# Load configuration from .env
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

def create_swarm_graph(db_path: str = None):
    """Creates the Advanced Collaborative SDLC state machine."""
    if db_path is None:
        db_path = os.getenv("DB_PATH", "swarm_state.db")
        
    workflow = StateGraph(AgentState)
    
    # Discovery Phase
    workflow.add_node("product_manager", product_manager_node)
    workflow.add_node("manager", manager_node)
    
    # Design Phase
    workflow.add_node("architect", architect_node)
    workflow.add_node("reviewer_architect", reviewer_architect_node)
    workflow.add_node("sre", sre_node)
    workflow.add_node("documentation", documentation_node)
    
    # Gate & Execution Phase
    workflow.add_node("developer", developer_node)
    workflow.add_node("qa", qa_node)
    workflow.add_node("security", security_auditor_node)
    workflow.add_node("git", git_integrator_node)
    workflow.add_node("synthesizer", memory_synthesizer_node)
    workflow.add_node("human_review", lambda x: x) # Human Review Gate
    workflow.add_node("final_review", lambda x: x) # Implementation Gate
    
    # Edges - Planning & Design
    workflow.set_entry_point("product_manager")
    workflow.add_edge("product_manager", "manager")
    workflow.add_edge("manager", "architect")
    workflow.add_edge("architect", "reviewer_architect")
    workflow.add_edge("reviewer_architect", "sre")
    workflow.add_edge("sre", "documentation")
    workflow.add_edge("documentation", "human_review")
    
    # Gate Logic
    def routing_gate(state: AgentState):
        if state["review_status"] == "APPROVED":
            return "developer"
        return "manager" # Return to PM/Mgr for adjustments

    workflow.add_conditional_edges("human_review", routing_gate, {"developer": "developer", "manager": "manager"})
    
    # Implementation Loop (Developer <-> QA)
    def routing_qa(state: AgentState):
        # If tests passed (no feedback)
        if not state.get("qa_feedback"):
            return "secure"
            
        # If bugs found and under retry limit
        if state.get("iteration_count", 0) < state.get("max_qa_retries", 3):
            return "rebuild"
            
        # If max retries reached and still failing/skipping
        return "fail"

    workflow.add_conditional_edges("qa", routing_qa, {"rebuild": "developer", "secure": "security", "fail": "manager"})
    
    workflow.add_edge("developer", "qa")
    
    # Final Implementation Gate
    def routing_final_gate(state: AgentState):
        if state["review_status"] == "APPROVED":
            return "git"
        return "developer" # Return to Developer for fixes

    workflow.add_conditional_edges("final_review", routing_final_gate, {"git": "git", "developer": "developer"})
    
    workflow.add_edge("security", "final_review")
    workflow.add_edge("git", "synthesizer")
    workflow.add_edge("synthesizer", END)

    # Persistence
    import sqlite3
    conn = sqlite3.connect(db_path, check_same_thread=False)
    memory = SqliteSaver(conn)
    app = workflow.compile(checkpointer=memory, interrupt_before=["human_review", "final_review"])
    app._db_conn = conn  # Keep connection alive with the graph object
    return app

if __name__ == "__main__":
    app = create_swarm_graph()
    print("Swarm Graph Compiled Successfully.")
