from __future__ import annotations

import asyncio
import json

import pytest
import websockets

from readonly_server.config import Config
from readonly_server.server import Server


@pytest.mark.asyncio
async def test_integration(sample_config: Config):
    server = Server(sample_config)
    # Use port 0 to let OS assign a port
    stop_server = await websockets.serve(
        server.handle,
        sample_config.server.host,
        0,
    )
    port = stop_server.sockets[0].getsockname()[1]

    try:
        uri = f"ws://{sample_config.server.host}:{port}"
        async with websockets.connect(uri) as ws:
            # list
            await ws.send(json.dumps({"id": "i1", "cmd": "list", "path": "/shared/public", "token": "alice-token"}))
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            assert msg["ok"]
            assert msg["data"]["total"] == 2

            # read
            await ws.send(json.dumps({"id": "i2", "cmd": "read", "path": "/shared/public/hello.txt", "args": {"encode": "utf-8"}, "token": "alice-token"}))
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            assert msg["ok"]
            assert msg["data"]["data"] == "hello world"

            # forbidden
            await ws.send(json.dumps({"id": "i3", "cmd": "read", "path": "/passwords.txt", "token": "alice-token"}))
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            assert not msg["ok"]

            # access_log
            await ws.send(json.dumps({"id": "i4", "cmd": "access_log", "token": "alice-token"}))
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            assert msg["ok"]
            assert len(msg["data"]["entries"]) >= 2
    finally:
        stop_server.close()
        await stop_server.wait_closed()
