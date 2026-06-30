#!/usr/bin/env python3
"""Smoke test for readonly-file-server."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile

# Add project root to path when running script directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import websockets

from readonly_server.config import Config
from readonly_server.server import Server


async def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "shared", "public"))
        with open(os.path.join(tmp, "shared", "public", "hello.txt"), "w") as f:
            f.write("hello world")

        config = Config.from_dict(
            {
                "server": {"host": "127.0.0.1", "port": 0},
                "auth": {"method": "token", "tokens": {"alice": "alice-token"}},
                "paths": {"root": tmp, "allowed": ["/shared/**"]},
                "audit": {"sqlite_path": os.path.join(tmp, "audit.db")},
            }
        )
        server = Server(config)
        stop = await websockets.serve(server.handle, config.server.host, 0)
        port = stop.sockets[0].getsockname()[1]

        try:
            async with websockets.connect(f"ws://127.0.0.1:{port}") as ws:
                await ws.send(json.dumps({"id": "1", "cmd": "list", "path": "/shared/public", "token": "alice-token"}))
                msg = json.loads(await ws.recv())
                assert msg["ok"], msg
                assert msg["data"]["total"] == 1

                await ws.send(json.dumps({"id": "2", "cmd": "read", "path": "/shared/public/hello.txt", "args": {"encode": "utf-8"}, "token": "alice-token"}))
                msg = json.loads(await ws.recv())
                assert msg["ok"], msg
                assert msg["data"]["data"] == "hello world"

                print("smoke test passed")
        finally:
            stop.close()
            await stop.wait_closed()


if __name__ == "__main__":
    asyncio.run(main())
