# 🤖 Polyglot Autonomous Development Swarm

The Polyglot Autonomous Swarm is a local-first AI engineering pipeline designed to autonomously build, test, and validate software within an isolated Multipass VM (`agent-sandbox`).

## 🏗️ Architecture & How It Works

The swarm is built using **LangGraph**, a stateful orchestration framework. It operates as a directed acyclic graph (DAG) where each node represents a specific AI "Agent" with a unique role.

### Agent Roles

1.  **Product Architect**: Analyzes your request and decides on the tech stack, project structure, and necessary configuration files (Dockerfile, etc.).
2.  **Polyglot Developer**: Uses the `kilo` CLI to generate the actual source code and unit tests based on the architectural plan.
3.  **Sandbox SRE**: (Internal) Ensures the environment is ready for the chosen language stack.
4.  **QA Executor**: Mounts the generated code into an ephemeral Docker sandbox inside the VM and runs the tests, capturing all output.
5.  **Human Reviewer (Breakpoint)**: **Crucial Step.** Execution pauses here. You must review the code and test results via the Dashboard and click **Approve** or **Reject**.
6.  **Security Auditor**: Only runs after human approval. Performs static analysis using `semgrep` to find vulnerabilities.
7.  **Git Integrator**: Final step. Creates a new git branch and a Pull Request via the `gh` CLI for the approved code.

### Core Technologies
- **LangGraph**: State management and orchestration.
- **Kilo CLI / Gemini CLI**: Local LLM interface for code generation and planning.
- **Docker Compose**: Containerized isolation for testing.
- **SQLite**: Persistent storage for swarm threads and state checkpoints.
- **Streamlit**: Web dashboard for human-in-the-loop interaction.

---

## 🚀 Usage Instructions

### 1. Initial Setup
If you haven't already, run the setup script inside the VM:
```bash
multipass launch --name agent-sandbox --cpus 6 --memory 12G --disk 40G
multipass mount ./agents-swarm agent-sandbox:/home/ubuntu/agents-swarm && multipass info agent-sandbox

multipass exec agent-sandbox -- bash /home/ubuntu/agents-swarm/setup_sandbox.sh

multipass shell agent-sandbox # Enter the VM and configure login

multipass exec agent-sandbox -- bash /home/ubuntu/agents-swarm/mcp_configs.sh
```

### 2. Starting a Task
You can initiate tasks via the **Dashboard UI** or the **CLI**.

#### Via CLI:
```bash
./run.sh task "Your task description" [options]
```
**Options:**
- `--arch-model <model>`: Specify the Architect model (default: `gemini-2.0-flash`).
- `--dev-tool <kilo|gemini>`: Specify the developer tool (default: `kilo`).
- `--dev-model <model>`: Override the developer model.
- `--thinking`: Enable Kilo's "Thinking Mode".
- `--common-ws`: Use the shared `sandbox_ws` directory instead of an isolated task folder.
- `--auditor-model <model>`: Model for security analysis.
- `--git-model <model>`: Model for PR generation.

*Example:*
`./run.sh task "Add auth to existing app" --common-ws`

### 3. Using the Dashboard
The dashboard is required for the "Human Review" step and advanced management.
```bash
multipass exec agent-sandbox -- bash -c "/home/ubuntu/agents-swarm/run.sh dashboard"

```
- **➕ New Swarm Task**: Use the sidebar expanders to configure your tech stack visually.
- **📁 Workspace Settings**: Choose between **Unique (Isolated)** for new projects or **Common (Collaborative)** to work on the shared sandbox codebase.
- **🕒 Activity Log**: View detailed background progress, including raw AI outputs.
- **🔄 Interative Refactoring**: Even for finished tasks, use the "Re-open & Request Changes" button to keep iterating.
- **🧹 Cleanup**: Use the "Clear All History" button to reset the swarm state.

---

## 🔒 Security & Isolation
- **Strict Sandbox Rule**: All generation and execution occur *inside* the `agent-sandbox` VM.
- **YOLO/Auto Mode**: Agents run in `--auto` (Kilo) or `--yolo` (Gemini) mode for full autonomy, restricted to the VM sandbox.
- **AI-Enhanced Audit**: The security auditor combined `semgrep` with an LLM analysis for readable vulnerability reports.

## 📁 Project Structure
- `src/graph.py`: The "brain" of the swarm definition.
- `src/nodes/agents.py`: Individual agent logic + AI augmentation.
- `src/tools/cli_wrappers.py`: Wrappers for local CLI tools.
- `src/dashboard.py`: Streamlit UI code.
- `swarm_state.db`: SQLite database for all swarm runs.
- `.env`: Centralized configuration file.
