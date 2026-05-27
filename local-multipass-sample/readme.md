# Multipass AI Agent Sandbox

This repository contains a seamless bridge for running development tasks and AI coding assistants (like Kilo AI) inside a fully isolated Ubuntu VM. 

Instead of letting AI agents run commands directly on your host machine, this setup routes everything into a Multipass virtual machine (`agent-sandbox`). It automatically handles provisioning, directory mounting, and real-time path translation between the host and the VM.

## 🧠 How It Works (The Logic)

The environment relies on two main files to handle infrastructure and routing:

### 1. `cloud-init.yaml` (The Infrastructure)
This is an industry-standard cloud-init configuration file. If the `agent-sandbox` VM does not exist, Multipass uses this file to provision a fresh Ubuntu instance. 
* **Pre-installed Tools:** Python3, Docker (global), Node.js (via NVM), Rust (via Rustup), and Java 26 (via SDKMAN).
* **Live Debugging:** The installation script runs with `set -x`, and the wrapper script tails the log file so you can watch the installation stream in real-time.

### 2. `mp-env.sh` (The Bridge)
This is the core wrapper script. Whenever you run a command prefixed with `mp` (or when VS Code uses it as a terminal), the script performs the following safety checks and routing:
* **Auto-Start & Mount:** Ensures the VM is running and mounts your current host directory to `/home/ubuntu/<your-folder-name>` inside the VM.
* **Environment Firewall:** VS Code naturally tries to pass host-specific tracking variables (`VSCODE_CWD`, `VSCODE_INJECTION`, `VSCODE_IPC_HOOK_CLI`) to the terminal. The script strips these out (`unset`) so the VM boots a clean, isolated shell without crashing.
* **Dynamic Path Translation:** AI agents and VS Code often attempt to run commands using absolute host paths (e.g., `/home/user/agents-swarm/...`). The script intercepts these commands, translates the host path to the VM's mount target path, and executes them via a login shell (`bash -l -c`).

---

## 🚀 Setup Instructions

### 1. Install Dependencies
You must have [Multipass](https://multipass.run/) installed on your host machine.
```bash
sudo snap install multipass
```

### 2. Configure the Scripts

Place mp-env.sh and cloud-init.yaml in a directory on your host machine (e.g., ~/bin/).

Make the wrapper script executable:

```bash
chmod +x ~/bin/mp-env.sh
```

Add an alias to your ~/.bashrc or ~/.zshrc:

```bash
alias mp="~/bin/mp-env.sh"
```

### 3. Usage

Once configured, you can interact with the VM natively from any folder on your host:

Interactive Shell: mp (Drops you into a bash shell inside the VM).

Single Command: mp npm install or mp cargo run.

Provisioning: If the VM doesn't exist, running mp for the first time will automatically trigger the build process and stream the logs.

### 4. VS Code Integration

To use the VM as your VS Code terminal, update your settings.json:

```json
{
    "terminal.integrated.profiles.linux": {
        "Multipass VM": {
            "path": "/home/alexandrs/bin/mp-env.sh",
            "icon": "vm",
            "args": [],
            "overrideName": true
        }
    },
    "terminal.integrated.defaultProfile.linux": "Multipass VM"
}
```

### 5. Cleanup

To delete the VM and all associated resources:

```bash
multipass delete agent-sandbox
multipass purge