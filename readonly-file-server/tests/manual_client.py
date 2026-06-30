#!/usr/bin/env python3
"""Simple interactive client for readonly-file-server."""
from __future__ import annotations

import asyncio
import json

import websockets


async def main():
    uri = "ws://127.0.0.1:8765"
    token = "alice-token-123"
    async with websockets.connect(uri) as ws:
        commands = [
            {"id": "1", "cmd": "list", "path": "/shared/public", "token": token},
            {"id": "2", "cmd": "stat", "path": "/shared/public/hello.txt", "token": token},
            {"id": "3", "cmd": "read", "path": "/shared/public/hello.txt", "args": {"encode": "utf-8"}, "token": token},
            {"id": "4", "cmd": "access_log", "token": token},
        ]
        for cmd in commands:
            await ws.send(json.dumps(cmd))
            print(json.dumps(json.loads(await ws.recv()), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
