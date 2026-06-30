# Project: Read-Only File AI Adaptor

## Python environment

Always use the following Python interpreter for this project:

```
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python
```

This is a Conda environment named `ro_fileserv` with Python 3.10. Install all dependencies into this environment only. Do not use the system Python or any other interpreter unless explicitly instructed.

## Projects

- `readonly-file-server/` — custom Python asyncio WebSocket read-only file server.
- `sftp-proxy/` — WebSocket-to-SFTP proxy plus OpenSSH setup scripts.

## Commands

Install deps and packages (run from each project directory):

```bash
cd readonly-file-server
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -r requirements.txt
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -e .

cd ../sftp-proxy
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -r requirements.txt
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pip install -e .
```

Run tests (from each project directory):

```bash
cd readonly-file-server
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pytest tests/ -q

cd ../sftp-proxy
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m pytest tests/ -q
```

Run the read-only file server:

```bash
cd readonly-file-server
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m readonly_server.server --config config/config.example.yml
```

Run the SFTP proxy (after setting up an SFTP backend):

```bash
cd sftp-proxy
/home/jamesbrown/miniforge3/envs/ro_fileserv/bin/python -m sftp_proxy.server --config config/sftp_proxy.example.yml
```
