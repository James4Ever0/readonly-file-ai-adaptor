from __future__ import annotations

import argparse
import asyncio
import json
import logging
import ssl
from typing import Any

import websockets

from .commands import CommandHandler
from .config import Config
from .models import Request, Response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Server:
    def __init__(self, config: Config):
        self.config = config
        self.handler = CommandHandler(config)

    async def handle(self, websocket: websockets.WebSocketServerProtocol) -> None:
        peer = websocket.remote_address
        source_ip = peer[0] if peer else None
        try:
            async for message in websocket:
                try:
                    data = json.loads(message)
                    request = Request.model_validate(data)
                except Exception as exc:
                    await websocket.send(
                        json.dumps({"id": "", "ok": False, "error": f"invalid request: {exc}"})
                    )
                    continue

                try:
                    response = await asyncio.wait_for(
                        self.handler.handle(request, source_ip),
                        timeout=self.config.server.read_timeout * 2,
                    )
                except asyncio.TimeoutError:
                    response = Response(
                        id=request.id, ok=False, error="request timed out"
                    )

                await websocket.send(json.dumps(response.model_dump_json_safe()))
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as exc:
            logger.exception("unexpected error handling websocket: %s", exc)

    def run(self) -> None:
        ssl_context: ssl.SSLContext | None = None
        if self.config.server.ssl_cert and self.config.server.ssl_key:
            ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ssl_context.load_cert_chain(
                self.config.server.ssl_cert, self.config.server.ssl_key
            )

        logger.info(
            "Starting server on %s:%d (TLS=%s)",
            self.config.server.host,
            self.config.server.port,
            bool(ssl_context),
        )
        start_server = websockets.serve(
            self.handle,
            self.config.server.host,
            self.config.server.port,
            ssl=ssl_context,
        )
        asyncio.get_event_loop().run_until_complete(start_server)
        asyncio.get_event_loop().run_forever()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Read-only WebSocket file server")
    parser.add_argument("--config", "-c", required=True, help="path to config YAML")
    args = parser.parse_args(argv)
    config = Config.from_file(args.config)
    Server(config).run()


if __name__ == "__main__":
    main()
