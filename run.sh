#!/bin/bash
set -e

# Determine current directory of the script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Load configuration from .env if it exists
if [ -f "$SCRIPT_DIR/.env" ]; then
    set -a
    source "$SCRIPT_DIR/.env"
    set +a
fi

# Ensure defaults if not in .env
export SWARM_HOME=${SWARM_HOME:-"/home/ubuntu/agents-swarm"}
export VENV_HOME=${VENV_HOME:-"/home/ubuntu/venv-swarm/venv"}

# Add npm global bin to PATH (Node.js installed system-wide via NodeSource; no nvm needed)
NPM_GLOBAL_BIN="${HOME}/.npm-global/bin"
export PATH="$NPM_GLOBAL_BIN:$PATH"

# Check for mode
MODE=$1

# Ensure virtual environment exists
if [ ! -f "$VENV_HOME/bin/activate" ]; then
    echo "Virtual environment not found at $VENV_HOME, creating..."
    mkdir -p "$(dirname "$VENV_HOME")"
    python3 -m venv "$VENV_HOME"
    source "$VENV_HOME/bin/activate"
    pip install -U pip
    pip install langgraph langgraph-checkpoint-sqlite langchain-community streamlit semgrep pydantic python-dotenv
else
    source "$VENV_HOME/bin/activate"
fi

if [ "$MODE" == "dashboard" ]; then
    echo "Starting Streamlit Dashboard..."
    cd $SWARM_HOME
    export PYTHONPATH=$SWARM_HOME
    streamlit run src/dashboard.py --server.address 0.0.0.0 --server.port 8501
    
elif [ "$MODE" == "task" ]; then
    TASK=$2
    shift 2

    # Default Config (Empty means CLI choice)
    ARCH_MODEL=""
    DEV_TOOL="kilo"
    DEV_MODEL=""
    DEV_THINKING="False"
    AUDITOR_MODEL=""
    GIT_MODEL=""
    COMMON_WS="False"

    # Minimalist CLI parser
    while [[ "$#" -gt 0 ]]; do
        case $1 in
            --arch-model) ARCH_MODEL="$2"; shift ;;
            --dev-tool) DEV_TOOL="$2"; shift ;;
            --dev-model) DEV_MODEL="$2"; shift ;;
            --thinking) DEV_THINKING="True" ;;
            --auditor-model) AUDITOR_MODEL="$2"; shift ;;
            --git-model) GIT_MODEL="$2"; shift ;;
            --common-ws) COMMON_WS="True" ;;
        esac
        shift
    done

    echo "Starting Swarm Task: $TASK"
    cd $SWARM_HOME
    export PYTHONPATH=$SWARM_HOME
    
    # Pass all shell variables via environment to avoid shell injection
    export SWARM_TASK="$TASK"
    export SWARM_COMMON_WS="$COMMON_WS"
    export SWARM_ARCH_MODEL="$ARCH_MODEL"
    export SWARM_DEV_TOOL="$DEV_TOOL"
    export SWARM_DEV_MODEL="$DEV_MODEL"
    export SWARM_DEV_THINKING="$DEV_THINKING"
    export SWARM_AUDITOR_MODEL="$AUDITOR_MODEL"
    export SWARM_GIT_MODEL="$GIT_MODEL"

    # Run the main task entry point
    python3 -c "
import uuid
import os
from src.graph import create_swarm_graph

thread_id = str(uuid.uuid4())
graph = create_swarm_graph()

task        = os.environ['SWARM_TASK']
common_ws   = os.environ.get('SWARM_COMMON_WS', 'False')
swarm_home  = os.environ.get('SWARM_HOME', '')
arch_model  = os.environ.get('SWARM_ARCH_MODEL', '') or None
dev_tool    = os.environ.get('SWARM_DEV_TOOL', 'kilo')
dev_model   = os.environ.get('SWARM_DEV_MODEL', '') or None
dev_thinking = os.environ.get('SWARM_DEV_THINKING', 'False') == 'True'
auditor_model = os.environ.get('SWARM_AUDITOR_MODEL', '') or None
git_model   = os.environ.get('SWARM_GIT_MODEL', '') or None

if common_ws == 'True':
    workspace_path = os.path.join(swarm_home, 'sandbox_ws')
else:
    workspace_path = os.path.join(swarm_home, 'sandbox_ws', thread_id)

os.makedirs(workspace_path, exist_ok=True)

initial_state = {
    'task': task,
    'workspace_path': workspace_path,
    'review_status': 'PENDING',
    'iteration_count': 0,
    'max_qa_retries': 3,
    'mandatory_review': True,
    'config': {
        'arch_model': arch_model,
        'dev_tool': dev_tool,
        'dev_model': dev_model,
        'dev_thinking_mode': dev_thinking,
        'auditor_model': auditor_model,
        'git_model': git_model
    },
    'logs': [f'System: Task started via CLI. Thread ID: {thread_id}', f'System: Workspace initialized at {workspace_path}']
}

config = {'configurable': {'thread_id': thread_id}}
graph.invoke(initial_state, config)

print(f'\nSwarm task started successfully. Initial thread ID: {thread_id}')
print(f'Execution paused at Human Review. Visit the dashboard to approve/reject.')
"
elif [ "$MODE" == "cleanup" ]; then
    echo "Cleaning up old tasks and workspace..."
    # Config from .env is already loaded
    rm -f $SWARM_HOME/${DB_PATH:-"swarm_state.db"}
    rm -rf $SWARM_HOME/sandbox_ws/*
    echo "Cleanup complete. Started fresh."
else
    echo "Usage: ./run.sh [dashboard|task 'description'|cleanup]"
fi
