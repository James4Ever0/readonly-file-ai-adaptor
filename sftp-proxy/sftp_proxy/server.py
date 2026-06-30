from __future__ import annotations

import argparse
import asyncio
import json
import logging
import ssl

import websockets

from .commands import CommandHandler
from .config import Config
from .protocol import Request, Response

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Server:
    def __init__(self, config: Config):
        self.config = config

    async def handle(self, websocket: websockets.WebSocketServerProtocol) -> None:
        peer = websocket.remote_address
        source_ip = peer[0] if peer else None
        handler = CommandHandler(self.config)

        # Authenticate and connect to SFTP backend on connection open
        first_msg = None
        try:
            first_msg = await asyncio.wait_for(websocket.recv(), timeout=10.0)
            data = json.loads(first_msg)
            request = Request.model_validate(data)
            user = await handler.connect(request.token)
            await websocket.send(json.dumps({"id": request.id, "ok": True, "data": {"authenticated": True}}))
        except Exception as exc:
            logger.warning("authentication/connection failed from %s: %s", source_ip, exc)
            await websocket.send(json.dumps({"id": "", "ok": False, "error": f"auth failed: {exc}"}))
            await handler.close()
            return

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
                        handler.handle(request, user, source_ip),
                        timeout=self.config.server.read_timeout * 2,
                    )
                except asyncio.TimeoutError:
                    response = Response(id=request.id, ok=False, error="request timed out")

                await websocket.send(json.dumps(response.model_dump_json_safe()))
        except websockets.exceptions.ConnectionClosed:
            pass
        except Exception as exc:
            logger.exception("unexpected error handling websocket: %s", exc)
        finally:
            await handler.close()

    def run(self) -> None:
        ssl_context: ssl.SSLContext | None = None
        if self.config.server.ssl_cert and self.config.server.ssl_key:
            ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ssl_context.load_cert_chain(
                self.config.server.ssl_cert, self.config.server.ssl_key
            )

        logger.info(
            "Starting SFTP proxy on %s:%d (TLS=%s)",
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
    parser = argparse.ArgumentParser(description="WebSocket-to-SFTP read-only proxy")
    parser.add_argument("--config", "-c", required=True, help="path to config YAML")
    args = parser.parse_args(argv)
    config = Config.from_file(args.config)
    Server(config).run()


if __name__ == "__main__":
    main()
