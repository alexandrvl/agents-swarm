#!/bin/bash
set -e

# Define local paths
export SWARM_HOME="/home/ubuntu/agents-swarm"
export VENV_HOME="/home/ubuntu/venv-swarm/venv"

# npm global bin directory — used throughout this script and persisted system-wide
NPM_GLOBAL_PREFIX="/home/ubuntu/.npm-global"
NPM_GLOBAL_BIN="$NPM_GLOBAL_PREFIX/bin"

echo "Updating APT..."
sudo apt-get update -y

echo "Installing Docker..."
# Install Docker per official Ubuntu guidelines for older/bare-metal if needed,
# but usually `apt-get install -y docker.io docker-compose-v2` works nicely on Ubuntu 24.04
sudo apt-get install -y docker.io docker-buildx docker-compose-v2 unzip curl python3-venv python3-pip libsecret-1-0

echo "Starting Docker service & enabling..."
sudo systemctl enable --now docker
# Add ubuntu user to docker group
sudo usermod -aG docker ubuntu

echo "Installing Node.js LTS via NodeSource (system-wide, no nvm)..."
# Use NodeSource to install Node.js system-wide so it is available in all shell types
# (interactive, non-interactive, login, non-login — including `multipass exec`)
if ! command -v node &> /dev/null; then
  curl -fsSL https://deb.nodesource.com/setup_lts.x | sudo -E bash -
  sudo apt-get install -y nodejs
fi

echo "Configuring npm global prefix to $NPM_GLOBAL_PREFIX ..."
mkdir -p "$NPM_GLOBAL_BIN"
npm config set prefix "$NPM_GLOBAL_PREFIX"

# Persist npm global bin PATH to /etc/environment so it is available in ALL shell
# types, including non-interactive shells used by `multipass exec`.
if ! grep -q "$NPM_GLOBAL_BIN" /etc/environment 2>/dev/null; then
  # /etc/environment uses KEY="value" format (no export, no shell syntax)
  # We need to append to the PATH line if it exists, or add a new line.
  if grep -q "^PATH=" /etc/environment 2>/dev/null; then
    sudo sed -i "s|^PATH=\"\(.*\)\"|PATH=\"$NPM_GLOBAL_BIN:\1\"|" /etc/environment
  else
    echo "PATH=\"$NPM_GLOBAL_BIN:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/usr/games:/usr/local/games:/snap/bin\"" | sudo tee -a /etc/environment
  fi
fi

# Write GOOGLE_CLOUD_PROJECT* and other required env vars to /etc/environment
# so they are available in non-interactive shells (multipass exec, cron, etc.).
# Source the .env file if it already exists on the VM (mounted from host).
if [ -f "$SWARM_HOME/.env" ]; then
  echo "Writing env vars from $SWARM_HOME/.env to /etc/environment..."
  # Parse KEY=VALUE lines (skip comments and blank lines), strip quotes, write to /etc/environment
  while IFS= read -r line; do
    # Skip blank lines and comments
    [[ -z "$line" || "$line" =~ ^# ]] && continue
    # Extract key name (everything before first =)
    key="${line%%=*}"
    # Extract value (everything after first =), strip surrounding quotes
    val="${line#*=}"
    val="${val%\"}"
    val="${val#\"}"
    # Remove existing entry for this key in /etc/environment, then append
    sudo sed -i "/^${key}=/d" /etc/environment
    echo "${key}=\"${val}\"" | sudo tee -a /etc/environment > /dev/null
  done < <(grep -v '^#' "$SWARM_HOME/.env" | grep -v '^$')
fi

# Also persist to ~/.bashrc and ~/.profile for interactive/login shells
if ! grep -q "npm-global" ~/.bashrc; then
  echo "export PATH=\"$NPM_GLOBAL_BIN:\$PATH\"" >> ~/.bashrc
fi
if ! grep -q "npm-global" ~/.profile; then
  echo "export PATH=\"$NPM_GLOBAL_BIN:\$PATH\"" >> ~/.profile
fi

export PATH="$NPM_GLOBAL_BIN:$PATH"

# Source .env file if it exists for environment variables (use SWARM_HOME path)
if ! grep -q "SWARM_HOME/.env" ~/.bashrc; then
  echo "[ -f \"\$SWARM_HOME/.env\" ] && \\\. \"\$SWARM_HOME/.env\"" >> ~/.bashrc
fi

echo "Installing github and context7 MCP servers via npm..."
npm install -g @upstash/context7-mcp || echo "If context7 requires a different package name, ignoring failure for now"

echo "Installing gemini-cli and kilo-cli..."
echo "NPM global bin directory: $NPM_GLOBAL_BIN"

# Install the CLI tools
npm install -g @google/gemini-cli
npm install -g @kilocode/cli

# Verify installations
echo "Verifying gemini installation..."
which gemini || ls -la "$NPM_GLOBAL_BIN/gemini" 2>/dev/null || echo "gemini not found in $NPM_GLOBAL_BIN"
echo "Verifying kilo installation..."
which kilo || ls -la "$NPM_GLOBAL_BIN/kilo" 2>/dev/null || echo "kilo not found in $NPM_GLOBAL_BIN"

echo "Configuring gemini cli and kilo cli MCP..."
mkdir -p ~/.kilocode
mkdir -p ~/.gemini

# Resolve absolute paths for MCP server commands so they work in non-interactive
# shells where PATH may not include npm-global/bin or /usr/bin.
DOCKER_BIN="$(which docker)"
CONTEXT7_BIN="$NPM_GLOBAL_BIN/context7-mcp"

# Pre-pull the github MCP server Docker image so it is available offline / fast.
echo "Pre-pulling github-mcp-server Docker image..."
docker pull ghcr.io/github/github-mcp-server || echo "WARNING: Could not pull github-mcp-server image. It will be pulled on first use."

# --- Gemini CLI MCP config ---
# gemini-cli reads from ~/.gemini/settings.json (NOT ~/.config/gemini/settings.json).
# Use `gemini mcp add --scope user` so gemini manages the file correctly.
# Remove existing entries first to avoid duplicates on re-run.
gemini mcp remove context7 2>/dev/null || true
gemini mcp remove github 2>/dev/null || true
gemini mcp add context7 "$CONTEXT7_BIN" --scope user --trust
gemini mcp add github "$DOCKER_BIN" --scope user --trust \
  run -i --rm \
  -e GITHUB_PERSONAL_ACCESS_TOKEN \
  -e GITHUB_HOST \
  ghcr.io/github/github-mcp-server

# Fix the github args: gemini mcp add strips -e flags, so patch settings.json directly.
python3 - << 'PYEOF'
import json, os
path = os.path.expanduser("~/.gemini/settings.json")
with open(path) as f:
    s = json.load(f)
s.setdefault("mcpServers", {})["github"]["args"] = [
    "run", "-i", "--rm",
    "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
    "-e", "GITHUB_HOST",
    "ghcr.io/github/github-mcp-server"
]
with open(path, "w") as f:
    json.dump(s, f, indent=2)
print("Patched ~/.gemini/settings.json github args")
PYEOF

echo "Gemini MCP config:"
cat ~/.gemini/settings.json

# --- Kilo CLI MCP config ---
# kilo-cli reads from ~/.kilocode/mcp.json per official documentation:
# https://kilo.ai/docs/automate/mcp/using-in-kilo-code
cat > ~/.kilocode/mcp.json << MCPEOF
{
  "mcpServers": {
    "github": {
      "command": "$DOCKER_BIN",
      "args": [
        "run",
        "-i",
        "--rm",
        "-e",
        "GITHUB_PERSONAL_ACCESS_TOKEN",
        "-e",
        "GITHUB_HOST",
        "ghcr.io/github/github-mcp-server"
      ],
      "env": {},
      "disabled": false
    },
    "context7": {
      "command": "$CONTEXT7_BIN",
      "args": [],
      "env": {},
      "disabled": false
    }
  }
}
MCPEOF

echo "Kilo MCP config:"
cat ~/.kilocode/mcp.json

echo "Setting up Python environment..."
# Create venv outside of the mounted directory to avoid filesystem issues
mkdir -p ~/venv-swarm
cd ~/venv-swarm

rm -rf venv
python3 -m venv --copies venv
source venv/bin/activate
pip install -U pip
pip install langgraph langgraph-checkpoint-sqlite langchain-community streamlit semgrep pydantic python-dotenv

# Create .env if it doesn't exist
if [ ! -f "$SWARM_HOME/.env" ]; then
    echo "Creating .env template..."
    cat <<EOF > "$SWARM_HOME/.env"
GOOGLE_CLOUD_PROJECT_ID="your-gcp-project-id"
GOOGLE_CLOUD_PROJECT="your-gcp-project-id"
SWARM_HOME="/home/ubuntu/agents-swarm"
VENV_HOME="/home/ubuntu/venv-swarm/venv"
DB_PATH="swarm_state.db"
EOF
fi

# Export environment variables from .env for this session
if [ -f "$SWARM_HOME/.env" ]; then
    set -a
    source "$SWARM_HOME/.env"
    set +a
fi

echo "Setup completed successfully."
