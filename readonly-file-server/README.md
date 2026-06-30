# Read-Only File Server

A configurable, concurrent, WebSocket-based read-only file access server written in Python.

## Features

- WebSocket (and WebSocket Secure) API
- Token-based authentication
- Path whitelist / deny list with glob support
- Dot-folder and sensitive-filename restrictions
- File-type checks (regular files and directories only; no devices, sockets, FIFOs, or symlinks by default)
- Per-path permission matrix (list/read/search)
- Server-side read timeout and file size limits
- Directory listing, stat, file read, search, recent files, sort
- Per-user and global audit logs with sortable/filterable queries
- Optional AES-256-GCM encryption-at-rest

## Quick start

```bash
cd readonly-file-server
pip install -r requirements.txt
cp config/config.example.yml config/config.yml
# Edit config/config.yml as needed
python -m readonly_server.server --config config/config.yml
```

In another terminal:

```bash
python tests/manual_client.py
```

## Configuration

See `config/config.example.yml`.

## Tests

```bash
pytest
```
