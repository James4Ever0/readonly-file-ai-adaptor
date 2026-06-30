#!/usr/bin/env bash
set -euo pipefail

# Create a chrooted SFTP user with read-only bind mounts.
# Usage: create_user.sh USERNAME SOURCE_DIR [SOURCE_DIR...]

SFTP_GROUP="${SFTP_GROUP:-sftponly}"
READONLY_ROOT="${READONLY_ROOT:-/srv/readonly}"

if [ "$#" -lt 2 ]; then
    echo "Usage: $0 USERNAME SOURCE_DIR [SOURCE_DIR...]"
    exit 1
fi

USERNAME="$1"
shift
SOURCE_DIRS=("$@")

getent group "$SFTP_GROUP" >/dev/null || groupadd "$SFTP_GROUP"

if id "$USERNAME" &>/dev/null; then
    echo "User $USERNAME already exists"
else
    useradd -g "$SFTP_GROUP" -d "$READONLY_ROOT/$USERNAME" -s /sbin/nologin "$USERNAME"
fi

USER_HOME="$READONLY_ROOT/$USERNAME"
mkdir -p "$USER_HOME"
chown root:root "$USER_HOME"
chmod 755 "$USER_HOME"

mkdir -p "$USER_HOME/.ssh"
chmod 755 "$USER_HOME/.ssh"

for src in "${SOURCE_DIRS[@]}"; do
    src="$(realpath "$src")"
    name="$(basename "$src")"
    mount_point="$USER_HOME/$name"
    mkdir -p "$mount_point"
    mountpoint -q "$mount_point" || mount --bind "$src" "$mount_point"
    mount -o remount,ro,bind "$mount_point"
    echo "Mounted $src -> $mount_point (read-only)"
done

echo "User $USERNAME configured with chroot at $USER_HOME"
