#!/usr/bin/env bash
set -euo pipefail

# Setup script for OpenSSH SFTP server with chroot jail.
# Run as root.

SFTP_GROUP="${SFTP_GROUP:-sftponly}"
READONLY_ROOT="${READONLY_ROOT:-/srv/readonly}"

echo "Installing OpenSSH server..."
if command -v apt-get &>/dev/null; then
    apt-get update -qq
    apt-get install -y -qq openssh-server
elif command -v yum &>/dev/null; then
    yum install -y openssh-server
elif command -v dnf &>/dev/null; then
    dnf install -y openssh-server
else
    echo "Unsupported package manager. Please install openssh-server manually."
    exit 1
fi

echo "Creating sftponly group..."
getent group "$SFTP_GROUP" >/dev/null || groupadd "$SFTP_GROUP"

echo "Creating readonly root directory..."
mkdir -p "$READONLY_ROOT"
chown root:root "$READONLY_ROOT"
chmod 755 "$READONLY_ROOT"

echo "Configuring sshd..."
python3 "$(dirname "$0")/configure_sshd.py" --group "$SFTP_GROUP" --root "$READONLY_ROOT"

echo "Restarting sshd..."
if command -v systemctl &>/dev/null; then
    systemctl restart sshd || service ssh restart || true
else
    service ssh restart || true
fi

echo "SFTP server setup complete."
