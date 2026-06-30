from __future__ import annotations

import os

import paramiko
import pytest


@pytest.mark.asyncio
@pytest.mark.skipif(
    os.environ.get("SFTP_PROXY_INTEGRATION") != "1",
    reason="Set SFTP_PROXY_INTEGRATION=1 to run integration tests",
)
async def test_real_sftp_backend():
    from sftp_proxy.config import Config
    from sftp_proxy.sftp_backend import SFTPBackend

    config = Config.from_dict(
        {
            "server": {"read_timeout": 10.0},
            "sftp": {"host": "127.0.0.1", "port": 2222},
            "paths": {"root": "/", "allowed": ["/shared/**"]},
        }
    )
    backend = SFTPBackend(config)
    backend.connect({"username": "alice", "password": "pass"})
    try:
        result = await backend.list_dir("/shared", {})
        assert result["total"] >= 0
    finally:
        backend.close()
