# Strict Exec Sandbox Rule

All CLI and shell work must run inside the Multipass VM named `agent-sandbox` using the existing wrapper script at `mp-env.sh`.

- The canonical wrapper is `mp-env.sh`. No other VM names, hosts, or shell wrappers may be introduced.
- Never run normal `bash` or direct shell commands on the host when project work could be done in the sandbox.
- Never execute model-generated commands (e.g., from the AI assistant, tools, or automation) directly in the host environment. Route every generated command through the sandbox wrapper before execution.
- Prefer the sandbox wrapper for reads, writes, installs, builds, tests, and git operations that touch project files.
- Treat the wrapper as non-negotiable unless the user explicitly asks for host-level execution.

## Java / Maven in the Sandbox

The VM has Java installed via SDKMAN. The wrapper's login shell does not automatically activate SDKMAN, so prefix Maven commands with SDKMAN initialization:

```bash
mp-env.sh -c 'source ~/.sdkman/bin/sdkman-init.sh && sdk use java 26-tem >/dev/null && ./mvnw test'
```

For other Java versions available in the VM, list them with:

```bash
mp-env.sh -c 'source ~/.sdkman/bin/sdkman-init.sh && sdk list java'
```
