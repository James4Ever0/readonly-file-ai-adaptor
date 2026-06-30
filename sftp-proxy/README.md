# SFTP WebSocket Proxy

A WebSocket-to-SFTP proxy that lets clients access a read-only SFTP backend through a WebSocket API. Includes setup scripts for configuring OpenSSH/SFTP with chroot jails and read-only bind mounts.

## Features

- WebSocket (Secure) frontend
- Token-based authentication
- Back-end SFTP connection via Paramiko
- Path whitelist / deny list
- Dot-folder and sensitive-filename restrictions
- File-type checks
- Read-only command whitelist
- Per-user and global audit logs
- Setup scripts for OpenSSH chroot + read-only bind mounts

## Quick start

### 1. Set up the SFTP backend

Run with root privileges:

```bash
sudo scripts/setup_sftp_server.sh
sudo scripts/create_user.sh alice /path/to/shared/data
```

### 2. Start the WebSocket proxy

```bash
cd sftp-proxy
pip install -r requirements.txt
cp config/sftp_proxy.example.yml config/sftp_proxy.yml
# Edit config/sftp_proxy.yml
python -m sftp_proxy.server --config config/sftp_proxy.yml
```

### 3. Connect a client

```bash
python tests/manual_client.py
```

## Tests

```bash
pytest
```

Integration tests require Docker for a reproducible OpenSSH server.
