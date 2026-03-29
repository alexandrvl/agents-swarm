#!/bin/bash
# Fix MCP configs on the running sandbox.
#
# Root causes fixed:
# 1. gemini-cli reads ~/.gemini/settings.json (NOT ~/.config/gemini/settings.json)
#    and must be configured via `gemini mcp add --scope user`.
# 2. kilo-cli reads ~/.kilocode/mcp.json (NOT ~/.kilocode/mcp_config.json)
#    per official docs: https://kilo.ai/docs/automate/mcp/using-in-kilo-code
# 3. All commands use absolute paths so MCP clients can find executables
#    in non-interactive shells where PATH may be minimal.

set -e

NPM_GLOBAL_BIN="/home/ubuntu/.npm-global/bin"
DOCKER_BIN="/usr/bin/docker"
CONTEXT7_BIN="$NPM_GLOBAL_BIN/context7-mcp"

echo "=== Verifying executables exist ==="
ls -la "$DOCKER_BIN"
ls -la "$CONTEXT7_BIN"

echo "=== Pre-pulling github-mcp-server Docker image ==="
docker pull ghcr.io/github/github-mcp-server || echo "WARNING: Could not pull image. Will be pulled on first use."

# -----------------------------------------------------------------------
# GEMINI CLI
# gemini-cli stores MCP servers in ~/.gemini/settings.json via its own
# `gemini mcp add` command. Writing to ~/.config/gemini/settings.json
# has NO effect.
# -----------------------------------------------------------------------
echo "=== Configuring Gemini CLI MCP servers ==="
mkdir -p ~/.gemini

# Remove existing entries to avoid duplicates on re-run
gemini mcp remove context7 2>/dev/null || true
gemini mcp remove github   2>/dev/null || true

# Add context7 (direct binary, no npx needed since it's installed globally)
gemini mcp add context7 "$CONTEXT7_BIN" --scope user --trust

# Add github (docker-based); gemini mcp add strips -e flags so we patch after
gemini mcp add github "$DOCKER_BIN" --scope user --trust \
  run -i --rm \
  -e GITHUB_PERSONAL_ACCESS_TOKEN \
  -e GITHUB_HOST \
  ghcr.io/github/github-mcp-server

# Patch the github args back in (gemini mcp add drops -e flags)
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

echo "--- ~/.gemini/settings.json ---"
cat ~/.gemini/settings.json

echo ""
echo "=== Verifying Gemini MCP servers ==="
gemini mcp list

# -----------------------------------------------------------------------
# KILO CLI
# kilo-cli reads from ~/.kilocode/mcp.json per official documentation.
# The previously used ~/.kilocode/mcp_config.json is NOT read by kilo.
# -----------------------------------------------------------------------
echo ""
echo "=== Configuring Kilo CLI MCP servers ==="
mkdir -p ~/.kilocode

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

echo "--- ~/.kilocode/mcp.json ---"
cat ~/.kilocode/mcp.json

echo ""
echo "=== MCP config fix complete ==="
echo "Gemini: ~/.gemini/settings.json"
echo "Kilo:   ~/.kilocode/mcp.json"
