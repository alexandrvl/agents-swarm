import json
import os
from typing import Dict, List, Any
from src.schema import AgentState
from src.tools.cli_wrappers import run_gemini
from src.utils.meta_engine import get_meta_context

def product_manager_node(state: AgentState) -> Dict:
    """The PM sits at the start and translates user vision into functional requirements."""
    pm_model = state.get('config', {}).get('pm_model', 'gemini-1.5-flash')
    meta_context = get_meta_context()
    prompt = f"""
    {meta_context}
    
    Product Manager Role: You are an expert Product Manager.
    User Vision: {state['task']}
    
    Task: Break down this vision into a clear, numbered list of Functional Requirements.
    Focus on user stories, features, and core functionality. 
    Output only the list of requirements.
    """
    functional_specs, _ = run_gemini(prompt, state['workspace_path'], model=pm_model)
    
    # Process the output into a list of strings
    reqs = [line.strip() for line in functional_specs.split('\n') if line.strip().startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.', '-'))]
    
    new_logs = state.get('logs', []) + ["PM: Functional requirements defined."]
    return {"functional_requirements": reqs, "current_agent": "Manager", "logs": new_logs}

def manager_node(state: AgentState) -> Dict:
    """Operational phase. Deconstructs goals into a task roadmap and manages work streams."""
    mgr_model = state.get('config', {}).get('mgr_model', 'gemini-1.5-pro')
    
    # If starting, create the roadmap
    if not state.get('task_roadmap'):
        meta_context = get_meta_context()
        prompt = f"""
        {meta_context}
        
        Manager Role: You are a Senior Project Manager.
        User Task: {state['task']}
        Functional Requirements: {state.get('functional_requirements', [])}
        Non-Functional Requirements: {state.get('non_functional_requirements', [])}
        
        Task: Create a Project Roadmap consisting of independent, non-blocking sub-tasks.
        Each task must have:
        1. A clear 'title'
        2. Suggested 'owner' (Architect, Developer, SRE, QA)
        3. A 'description' of the work.
        
        Format as a JSON list: [{{"title": "...", "owner": "...", "description": "..."}}, ...]
        Make sure tasks are granular so they can run in parallel where possible.
        """
        roadmap_json, _ = run_gemini(prompt, state['workspace_path'], model=mgr_model)
        try:
            # Attempt to extract JSON
            start = roadmap_json.find('[')
            end = roadmap_json.rfind(']') + 1
            roadmap = json.loads(roadmap_json[start:end])
            for t in roadmap: t["status"] = "PENDING"
        except Exception as e:
            roadmap = [{"title": "Main Implementation", "owner": "Developer", "description": "Implement the core logic", "status": "PENDING"}]
        
        new_logs = state.get('logs', []) + ["Manager: Roadmap generated."]
        return {"task_roadmap": roadmap, "current_agent": "Architect", "logs": new_logs}
    
    # Otherwise, update progress (placeholder for now, will be used in dispatcher loops)
    return {"current_agent": "END"}

def reviewer_architect_node(state: AgentState) -> Dict:
    """Quality phase. Peer-reviews plans and NFRs."""
    rev_model = state.get('config', {}).get('reviewer_model', 'gemini-1.5-pro')
    
    prompt = f"""
    Reviewer Architect Role: You are the Lead Architect reviewing a peer's plan.
    Task: {state['task']}
    Primary Plan: {state.get('plan', 'No plan yet')}
    
    Task: Evaluate the plan for:
    1. Technical soundness
    2. Adherence to best practices
    3. Completeness of the NFRs (Performance, Security, Reliability)
    
    Provide constructive feedback or approve with "APPROVED".
    """
    review_output, _ = run_gemini(prompt, state['workspace_path'], model=rev_model)
    
    new_logs = state.get('logs', []) + ["Architect_Reviewer: Plan evaluation completed."]
    return {"review_feedback": f"Architect Review: {review_output}", "logs": new_logs}

def sre_node(state: AgentState) -> Dict:
    """Reliability phase. Focuses on scalability and infrastructure stability."""
    sre_model = state.get('config', {}).get('sre_model', 'gemini-1.5-flash')
    
    prompt = f"""
    SRE (Site Reliability Engineer) Role: Evaluate the architecture for production readiness.
    Plan: {state.get('plan', 'No plan yet')}
    
    Task: Identify potential reliability risks, suggest logging/monitoring strategies, and review the infrastructure (Docker/Compose) requirements.
    Return a concise SRE report.
    """
    sre_report, _ = run_gemini(prompt, state['workspace_path'], model=sre_model)
    
    new_logs = state.get('logs', []) + ["SRE: Reliability analysis completed."]
    return {"sre_report": sre_report, "logs": new_logs}
