#!/usr/bin/env python3
"""Simple interactive client for sftp-proxy."""
from __future__ import annotations

import asyncio
import json

import websockets


async def main():
    uri = "ws://127.0.0.1:8766"
    token = "alice-token-123"
    async with websockets.connect(uri) as ws:
        # First message authenticates and connects to SFTP backend
        await ws.send(json.dumps({"id": "auth", "cmd": "ping", "token": token}))
        print(json.dumps(json.loads(await ws.recv()), indent=2))

        commands = [
            {"id": "1", "cmd": "list", "path": "/shared", "token": token},
            {"id": "2", "cmd": "stat", "path": "/shared/hello.txt", "token": token},
            {"id": "3", "cmd": "read", "path": "/shared/hello.txt", "args": {"encode": "utf-8"}, "token": token},
            {"id": "4", "cmd": "access_log", "token": token},
        ]
        for cmd in commands:
            await ws.send(json.dumps(cmd))
            print(json.dumps(json.loads(await ws.recv()), indent=2))


if __name__ == "__main__":
    asyncio.run(main())
