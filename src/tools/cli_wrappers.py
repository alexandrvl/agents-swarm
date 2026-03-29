from dotenv import load_dotenv
import os
import shutil
import subprocess
from typing import List, Tuple

# Load configuration from .env
load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../.env"))

# Global CLI commands
NODE_CMD = "node"
GEMINI_CMD = "gemini"
KILO_CMD = "kilo"

def run_cli_command(cmd: List[str], cwd: str = None, use_node: bool = False, env_overrides: dict = None) -> Tuple[str, bool]:
    """Helper to run CLI commands with correct env and error handling. Returns (output, success)."""
    env = os.environ.copy()
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT_ID")
    if project_id:
        env["GOOGLE_CLOUD_PROJECT_ID"] = project_id
        env["GOOGLE_CLOUD_PROJECT"] = project_id # Fallback
        env["GCA_PROJECT_ID"] = project_id # Fallback
    if env_overrides:
        env.update(env_overrides)
    
    # Prepend node command if requested
    full_cmd = [NODE_CMD] + cmd if use_node else cmd
    
    try:
        result = subprocess.run(full_cmd, cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=600)
        output = result.stdout + result.stderr
        return output, result.returncode == 0
    except subprocess.TimeoutExpired:
        return "Execution Error: Command timed out after 600 seconds.", False
    except Exception as e:
        return f"Execution Error: {str(e)}", False

def run_kilo(prompt: str, workspace: str, model: str = None, extra_args: List[str] = None) -> Tuple[str, bool]:
    """Executes kilo in autonomous mode (--auto)."""
    cmd = [KILO_CMD, "--auto"]
    if extra_args:
        cmd += extra_args
    cmd += [prompt]
    # Pass model via environment variable (Kilo does not support --model flag)
    env_overrides = {}
    if model:
        env_overrides["KILOCODE_MODEL"] = model
    return run_cli_command(cmd, cwd=workspace, use_node=True, env_overrides=env_overrides)

def run_gemini(prompt: str, workspace: str, model: str = None, extra_args: List[str] = None) -> Tuple[str, bool]:
    """Executes gemini with --yolo for full autonomy."""
    cmd = [GEMINI_CMD, "-p", prompt, "--yolo"]
    if model:
        cmd += ["-m", model]
    if extra_args:
        cmd += extra_args
    return run_cli_command(cmd, cwd=workspace, use_node=True)

def run_docker_qa(workspace: str) -> Tuple[str, bool]:
    """Runs docker compose inside the workspace sandbox."""
    # Assumption: A docker-compose.yml exists in the workspace
    if not os.path.exists(os.path.join(workspace, "docker-compose.yml")):
        return "Skipping QA: No docker-compose.yml found.", False
    
    cmd = ["docker", "compose", "up", "--build", "--abort-on-container-exit"]
    return run_cli_command(cmd, cwd=workspace)

def run_security_scan(workspace: str) -> Tuple[str, bool]:
    """Runs semgrep on the workspace."""
    cmd = ["semgrep", "--config=auto", "."]
    return run_cli_command(cmd, cwd=workspace)

def run_gh_cmd(args: List[str], workspace: str) -> Tuple[str, bool]:
    """Wraps GitHub (gh) CLI commands."""
    cmd = ["gh"] + args
    return run_cli_command(cmd, cwd=workspace)

def run_git_cmd(args: List[str], workspace: str) -> Tuple[str, bool]:
    """Wraps native Git CLI commands."""
    cmd = ["git"] + args
    return run_cli_command(cmd, cwd=workspace)
