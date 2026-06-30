#!/usr/bin/env bash
set -euo pipefail

# Teardown a chrooted SFTP user and unmount bind mounts.
# Usage: teardown_user.sh USERNAME

READONLY_ROOT="${READONLY_ROOT:-/srv/readonly}"

if [ "$#" -ne 1 ]; then
    echo "Usage: $0 USERNAME"
    exit 1
fi

USERNAME="$1"
USER_HOME="$READONLY_ROOT/$USERNAME"

if [ -d "$USER_HOME" ]; then
    for mp in "$USER_HOME"/*; do
        [ -d "$mp" ] || continue
        if mountpoint -q "$mp"; then
            umount "$mp" || true
        fi
    done
    rm -rf "$USER_HOME"
fi

if id "$USERNAME" &>/dev/null; then
    userdel "$USERNAME" || true
fi

echo "User $USERNAME removed"
