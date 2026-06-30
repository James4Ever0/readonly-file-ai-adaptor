# Read-Only File AI Adaptor

This repository contains two complementary implementations of a read-only remote file access service.

## Projects

- **`readonly-file-server/`** — A standalone Python asyncio WebSocket read-only file server. This is the most feature-complete implementation and natively supports search, recent files, sorting, per-path permissions, per-read auth, and flexible audit queries.
- **`sftp-proxy/`** — A WebSocket-to-SFTP proxy plus OpenSSH setup scripts. This reuses battle-tested OpenSSH/SFTP for transport and chroot isolation, bridging to a WebSocket API for clients.

## Python environment

Always use:

```
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python
```

Install dependencies per project:

```bash
cd readonly-file-server
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -r requirements.txt

cd ../sftp-proxy
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -r requirements.txt
```

## Running tests

```bash
cd readonly-file-server
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pytest tests/ -q

cd ../sftp-proxy
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pytest tests/ -q
```

## Documentation

See each project's `README.md` for setup and usage instructions.
