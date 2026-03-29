from typing import List, Dict
import os
import tempfile
from src.schema import AgentState
from src.tools.cli_wrappers import run_kilo, run_gemini, run_docker_qa, run_security_scan, run_git_cmd, run_gh_cmd
from src.utils.meta_engine import get_meta_context

def architect_node(state: AgentState) -> Dict:
    """Analyze the prompt and decide the architecture + files to create including NFRs."""
    task_desc = state['task']
    if state.get('review_feedback'):
        task_desc = f"{task_desc}\n\nREFACTORING FEEDBACK: {state['review_feedback']}"
        
    log_entry = f"Architect: Analyzing task and planning technology stack..."
    meta_context = get_meta_context()
    prompt = f"""
    {meta_context}
    
    System Architect Role: {task_desc}
    Functional Requirements: {state.get('functional_requirements', 'N/A')}
    
    Tasks:
    1. Suggest a tech stack and list of files.
    2. Explicitly define Non-Functional Requirements (NFRs) like security, performance, and reliability.
    3. Include a Dockerfile and docker-compose.yml for test isolated execution. THIS IS MANDATORY.
    
    Output format:
    ---PLAN---
    [Plan text including file list with docker-compose.yml]
    ---NFRS---
    [List of NFRs]
    """
    
    # Use config if available
    arch_config = state.get('config', {})
    full_output, _ = run_gemini(prompt, state['workspace_path'], model=arch_config.get('arch_model'))
    
    try:
        parts = full_output.split("---NFRS---")
        plan = parts[0].replace("---PLAN---", "").strip()
        nfrs = [n.strip() for n in parts[1].split('\n') if n.strip()]
    except Exception as e:
        plan = full_output
        nfrs = ["Standard reliability"]
    
    new_logs = state.get('logs', []) + [log_entry, "Architect: Plan and NFRs generated successfully."]
    return {"plan": plan, "non_functional_requirements": nfrs, "current_agent": "Reviewer_Architect", "review_feedback": "", "logs": new_logs}

def developer_node(state: AgentState) -> Dict:
    """Implement the source code and tests based on the plan via kilo."""
    task_desc = state['task']
    if state.get('qa_feedback'):
        task_desc = f"{task_desc}\n\nURGENT: QA Reported Bugs/Failures:\n{state['qa_feedback']}"
    elif state.get('review_feedback'):
        task_desc = f"{task_desc}\n\nREFACTORING FEEDBACK: {state['review_feedback']}"

    log_entry = f"Developer: Starting code generation/fixing... (Iteration: {state.get('iteration_count', 0)})"
    meta_context = get_meta_context()
    prompt = f"""
    {meta_context}
    
    Senior Developer Role: Based on this plan: {state['plan']} and these NFRs: {state.get('non_functional_requirements', [])}, implement the application.
    Functional Requirements: {state.get('functional_requirements', [])}
    
    Current Task Context: {task_desc}
    
    MANDATORY: Implement the application code, unit tests, AND all necessary configuration files (Dockerfile, docker-compose.yml). The docker-compose.yml MUST be created.
    """
    
    # Use config if available
    dev_config = state.get('config', {})
    extra_args = []
    if dev_config.get('dev_thinking_mode'):
        extra_args.append("--thinking")
        
    dev_tool = dev_config.get('dev_tool', 'kilo')
    if dev_tool == 'gemini':
        output, success = run_gemini(prompt, state['workspace_path'], model=dev_config.get('dev_model'))
    else:
        output, success = run_kilo(prompt, state['workspace_path'], model=dev_config.get('dev_model'), extra_args=extra_args)
    
    new_logs = state.get('logs', []) + [log_entry]
    if not success:
        new_logs.append(f"Developer: Error during code generation: {output[:100]}...")
    else:
        new_logs.append("Developer: Source code and tests implemented/updated.")
    
    # Simple logic to find files in workspace
    files = []
    if os.path.exists(state['workspace_path']):
        for root, dirs, filenames in os.walk(state['workspace_path']):
            for f in filenames:
                files.append(os.path.join(root, f))
            
    return {"code_files": files, "current_agent": "QA_Node", "qa_feedback": "", "logs": new_logs}

def qa_node(state: AgentState) -> Dict:
    """Execute tests inside Docker and report bugs if found."""
    results, success = run_docker_qa(state['workspace_path'])
    
    # Check for success
    if success and "FAILED" not in results:
        new_logs = state.get('logs', []) + ["QA: All tests PASSED."]
        return {"test_results": results, "qa_feedback": "", "current_agent": "Security_Auditor", "logs": new_logs}
    else:
        # Report bugs back to developer
        new_logs = state.get('logs', []) + [f"QA: Tests FAILED or SKIPPED. Reporting to Developer. Details: {results[:100]}"]
        iteration = state.get('iteration_count', 0) + 1
        return {"test_results": results, "qa_feedback": results, "iteration_count": iteration, "current_agent": "Developer", "logs": new_logs}

def security_auditor_node(state: AgentState) -> Dict:
    """Run semgrep security scans and summarize findings with AI."""
    results, success = run_security_scan(state['workspace_path'])
    
    if not success:
        full_report = f"Security Scan SYSTEM ERROR: {results}. Please ensure semgrep is installed and workspace is accessible."
        new_logs = state.get('logs', []) + ["Security: scan failed due to system error."]
        return {"security_results": full_report, "current_agent": "Human_Review", "logs": new_logs}

    # Use auditor model to summarize
    aud_config = state.get('config', {})
    model = aud_config.get('auditor_model', 'gemini-1.5-flash')
    summary_prompt = f"Security Auditor Role: Analyze these semgrep results and provide a concise, actionable summary of any vulnerabilities found. Results:\n{results}"
    analysis, _ = run_gemini(summary_prompt, state['workspace_path'], model=model)
    
    full_report = f"Security Scan Results:\n{results}\n\nAI Analysis:\n{analysis}"
    
    new_logs = state.get('logs', []) + ["Security: scan completed and analyzed by AI."]
    return {"security_results": full_report, "current_agent": "Human_Review", "logs": new_logs}

def git_integrator_node(state: AgentState) -> Dict:
    """Standalone Git Repository Integration: Init, Commit, and PR."""
    if "APPROVED" in state['review_status']:
        workspace = state['workspace_path']
        
        # 1. Initialize Git if not already present
        if not os.path.exists(os.path.join(workspace, ".git")):
            run_git_cmd(["init"], workspace)
            run_git_cmd(["branch", "-M", "main"], workspace)
            
        # 2. Stage all changes
        run_git_cmd(["add", "."], workspace)
        
        # 3. Use AI to generate a professional commit message
        git_config = state.get('config', {})
        model = git_config.get('git_model', 'gemini-1.5-flash')
        
        commit_prompt = f"""
        Git Integrator Role: Generate a concise, professional Git commit message for the following implementation.
        Task: {state['task']}
        Plan: {state.get('plan', 'N/A')}
        
        Output only the commit message text.
        """
        commit_msg_raw, _ = run_gemini(commit_prompt, workspace, model=model)
        commit_msg = commit_msg_raw.strip()

        # 4. Commit changes — write message to a temp file to avoid injection via -m
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False, dir='/tmp') as f:
            f.write(commit_msg)
            msg_file = f.name

        try:
            run_git_cmd(["commit", "-F", msg_file], workspace)
        finally:
            os.unlink(msg_file)
        
        # 5. Handle PR creation if requested (requires remote configured)
        pr_prompt = f"Git Integrator Role: Write a technical PR description for: {state['task']}."
        pr_body, _ = run_gemini(pr_prompt, workspace, model=model)
        
        # This will fail if no remote is set, which is expected for purely local sandboxes
        run_gh_cmd(["pr", "create", "--title", f"feat: {state['task'][:50]}", "--body", pr_body], workspace)
        
        new_logs = state.get('logs', []) + ["Git: Standalone repository initialized and changes committed."]
        return {"current_agent": "Synthesizer_Node", "logs": new_logs}
    
    new_logs = state.get('logs', []) + ["Git: PR rejected or pending approval, looping back."]
    return {"current_agent": "Developer", "logs": new_logs}
