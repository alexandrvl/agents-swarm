#!/bin/bash

INSTANCE_NAME="agent-sandbox"
HOST_DIR="$PWD"
DIR_NAME=$(basename "$HOST_DIR")
MOUNT_TARGET="/home/ubuntu/$DIR_NAME"

# Automatically find the directory where this script lives
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
CLOUD_INIT_FILE="$SCRIPT_DIR/cloud-init.yaml"

export PATH=$PATH:/snap/bin:/usr/local/bin:/usr/bin:/bin

# 1. Provision & Launch if missing
if ! multipass info "$INSTANCE_NAME" >/dev/null 2>&1; then
    echo "Instance '$INSTANCE_NAME' does not exist. Provisioning a new environment..."
    
    # Safety check
    if [ ! -f "$CLOUD_INIT_FILE" ]; then
        echo "Error: Could not find provisioning file at $CLOUD_INIT_FILE"
        exit 1
    fi

    echo "(This will take a few minutes to download tools and configure the VM. Grab a coffee!)"
    
    # Launch referencing the external file
    multipass launch --name "$INSTANCE_NAME" --cpus 4 --memory 8G --disk 40G --cloud-init "$CLOUD_INIT_FILE" --timeout 1200
    
    # Wait for background cloud-init to finish
    echo "Waiting for package installations to finish..."
    multipass exec "$INSTANCE_NAME" -- cloud-init status --wait
    
    echo "Provisioning complete!"
fi

# 2. Start (if stopped)
multipass start "$INSTANCE_NAME" >/dev/null 2>&1

# 3. Mount
if ! multipass info "$INSTANCE_NAME" | grep -q "$HOST_DIR"; then
    multipass mount "$HOST_DIR" "$INSTANCE_NAME":"$MOUNT_TARGET"
fi


if ! multipass exec "$INSTANCE_NAME" -- bash -l -c "[ -d '$MOUNT_TARGET' ]"; then
    multipass exec "$INSTANCE_NAME" -- bash -l -c "mkdir -p '$MOUNT_TARGET'"
fi

# 4. Strip VS Code variables
unset VSCODE_CWD
unset VSCODE_INJECTION
unset VSCODE_IPC_HOOK_CLI

# 5. Execute with Path Translation and Login Shell (-l)
if [ "$1" = "-c" ]; then
    shift
    CMD_STRING="$*"
    TRANSLATED_CMD="${CMD_STRING//$HOST_DIR/$MOUNT_TARGET}"
    multipass exec "$INSTANCE_NAME" --working-directory "$MOUNT_TARGET" -- bash -l -c "$TRANSLATED_CMD"

elif [[ "$1" == "--init-file"* ]] || [[ "$1" == "-"* ]] || [ $# -eq 0 ]; then
    multipass exec "$INSTANCE_NAME" --working-directory "$MOUNT_TARGET" -- bash -l

else
    ARGS_STRING="$*"
    TRANSLATED_ARGS="${ARGS_STRING//$HOST_DIR/$MOUNT_TARGET}"
    multipass exec "$INSTANCE_NAME" --working-directory "$MOUNT_TARGET" -- bash -l -c "$TRANSLATED_ARGS"
fi
