from __future__ import annotations

import asyncio
from typing import Any

from .audit import AuditLogger
from .auth import AuthError, Authenticator
from .config import Config
from .policy import PathPolicy, PolicyError
from .protocol import Request, Response
from .sftp_backend import SFTPBackend, SFTPError


class CommandHandler:
    def __init__(self, config: Config):
        self.config = config
        self.policy = PathPolicy(config)
        self.auth = Authenticator(config.auth)
        self.audit = AuditLogger(config.audit)
        self.backend = SFTPBackend(config)

    async def connect(self, token: str | None) -> dict[str, str]:
        user = self.auth.authenticate(token)
        credentials = self.auth.sftp_credentials(user, self.config.sftp)
        await self._run_async(lambda: self.backend.connect(credentials))
        return user

    async def handle(self, request: Request, user: dict[str, str], source_ip: str | None) -> Response:
        username = user["username"]
        resolved: str | None = None
        file_size: int | None = None
        success = False
        reason: str | None = None
        data: Any = None

        try:
            if request.cmd in ("list", "sort"):
                data = await self.backend.list_dir(request.path, request.args)
            elif request.cmd == "stat":
                data = await self.backend.stat(request.path)
            elif request.cmd == "read":
                data = await self.backend.read_file(request.path, request.args)
                file_size = data.get("size")
            elif request.cmd == "search":
                data = await self.backend.search(request.path, request.args)
            elif request.cmd == "recent":
                data = await self.backend.recent(request.path, request.args)
            elif request.cmd == "access_log":
                is_admin = self.auth.is_admin(user)
                args = dict(request.args)
                args["caller"] = username
                data = {"entries": await self.audit.query(args, is_admin=is_admin)}
            elif request.cmd == "ping":
                data = {"pong": True}
            else:
                raise ValueError(f"unknown command: {request.cmd}")

            success = True
            if request.path:
                try:
                    resolved = self.policy.resolve(request.path)
                except Exception:
                    resolved = None

        except (PolicyError, SFTPError, AuthError, PermissionError) as exc:
            reason = str(exc)
        except Exception as exc:
            reason = f"internal error: {exc}"

        await self.audit.log(
            username=username,
            source_ip=source_ip,
            command=request.cmd,
            requested_path=request.path,
            resolved_path=resolved,
            file_size=file_size,
            success=success,
            reason=reason,
        )

        if not success:
            return Response(id=request.id, ok=False, error=reason)
        return Response(id=request.id, ok=True, data=data)

    async def close(self) -> None:
        await self._run_async(self.backend.close)

    async def _run_async(self, fn):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, fn)
