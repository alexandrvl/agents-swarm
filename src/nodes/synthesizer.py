import os
from typing import Dict, Any
from src.schema import AgentState
from src.tools.cli_wrappers import run_gemini

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def memory_synthesizer_node(state: AgentState) -> Dict:
    """Post-integration phase. Merges new requirements and design decisions into global memory."""
    synth_model = state.get('config', {}).get('synth_model', 'gemini-1.5-pro')
    
    # Read current state of memory
    from src.utils.meta_engine import load_product_memory
    current_memory = load_product_memory()
    
    prompt = f"""
    Memory Synthesizer Role: You are responsible for keeping the Product Master Docs up to date.
    
    Current Master Memory:
    {current_memory}
    
    New Project Task: {state['task']}
    Functional Requirements Implemented: {state.get('functional_requirements', [])}
    Technical Design Decisions: {state.get('adr_list', [])}
    Architecture Plan: {state.get('plan', 'N/A')}
    
    Task: Update the 'Master ARD' and 'Master Architecture' docs based on these new successful implementations.
    Output the COMPLETE content for the following three files.
    
    ---PRD_MASTER.MD---
    [Updated Functional State]
    
    ---ARCHITECTURE_MASTER.MD---
    [Updated Technical State]
    
    ---DECISION_LOG.MD---
    [Append the new decisions to the end of the existing log]
    """
    
    updates, _ = run_gemini(prompt, state['workspace_path'], model=synth_model)
    
    # Simple splitting and saving
    context_path = os.path.join(_PROJECT_ROOT, "product_context")
    try:
        parts_prd = updates.split("---ARCHITECTURE_MASTER.MD---")
        prd_content = parts_prd[0].replace("---PRD_MASTER.MD---", "").strip()
        
        parts_arch = parts_prd[1].split("---DECISION_LOG.MD---")
        arch_content = parts_arch[0].strip()
        decision_content = parts_arch[1].strip()
        
        with open(os.path.join(context_path, "PRD_MASTER.md"), "w") as f:
            f.write(prd_content)
        with open(os.path.join(context_path, "ARCHITECTURE_MASTER.md"), "w") as f:
            f.write(arch_content)
        with open(os.path.join(context_path, "DECISION_LOG.md"), "a") as f:
            f.write(f"\n\n---\n{decision_content}")
            
        logs = state.get('logs', []) + ["Synthesizer: Global product memory updated successfully."]
    except Exception as e:
        logs = state.get('logs', []) + [f"Synthesizer: Error updating memory: {e}"]
        
    return {"logs": logs, "current_agent": "END"}
