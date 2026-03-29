import os
from typing import Dict, Any
from src.schema import AgentState
from src.tools.cli_wrappers import run_gemini

def documentation_node(state: AgentState) -> Dict:
    """Artifact generation phase. Synthesizes work into a formal DESIGN.md and ADR.md."""
    doc_model = state.get('config', {}).get('doc_model', 'gemini-1.5-pro')
    
    prompt = f"""
    Technical Writer Role: Create professional engineering documentation.
    
    Functional Requirements: {state.get('functional_requirements', [])}
    Architecture Plan: {state.get('plan', 'No plan yet')}
    SRE Report: {state.get('sre_report', 'N/A')}
    Reviewer Feedback: {state.get('review_feedback', 'N/A')}
    
    Tasks:
    1.  Design Document: Synthesize all this information into a comprehensive DESIGN.md.
    2.  ADR (Architecture Decision Record): Document a formal ADR for the choice of tech stack and design patterns.
    
    Output format: 
    ---DESIGN.MD---
    [Markdown content]
    
    ---ADR.MD---
    [Markdown content]
    """
    full_docs, _ = run_gemini(prompt, state['workspace_path'], model=doc_model)
    
    # Simple splitting logic
    try:
        parts = full_docs.split("---ADR.MD---")
        design_md = parts[0].replace("---DESIGN.MD---", "").strip()
        adr_md = parts[1].strip()
    except Exception as e:
        design_md = full_docs
        adr_md = "# Architecture Decision Record\n(Drafted)"
    
    # Save files to workspace
    with open(os.path.join(state['workspace_path'], "DESIGN.md"), "w") as f:
        f.write(design_md)
    with open(os.path.join(state['workspace_path'], "ADR.md"), "w") as f:
        f.write(adr_md)
        
    new_logs = state.get('logs', []) + ["DocNode: DESIGN.md and ADR.md generated in workspace."]
    return {"design_doc": design_md, "adr_list": [adr_md], "current_agent": "Human_Review_Alignment", "logs": new_logs}
