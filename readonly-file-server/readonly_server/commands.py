from __future__ import annotations

import asyncio
from typing import Any

from .audit import AuditLogger
from .auth import AuthError, Authenticator
from .config import Config
from .crypto import CryptoManager
from .filesystem import FileSystem, FileSystemError
from .models import Request, Response
from .policy import PathPolicy, PolicyError


class CommandHandler:
    def __init__(self, config: Config):
        self.config = config
        self.policy = PathPolicy(config)
        self.fs = FileSystem(config, self.policy)
        self.auth = Authenticator(config.auth)
        self.audit = AuditLogger(config.audit)
        self.crypto = CryptoManager(config.crypto)

    async def handle(self, request: Request, source_ip: str | None) -> Response:
        user: dict[str, str] | None = None
        username = "anonymous"
        resolved: str | None = None
        file_size: int | None = None
        success = False
        reason: str | None = None
        data: Any = None

        try:
            user = self.auth.authenticate(request.token)
            username = user["username"]

            if request.cmd in ("list", "sort"):
                data = await self.fs.list_dir(request.path, request.args)
            elif request.cmd == "stat":
                data = await self.fs.stat(request.path)
            elif request.cmd == "read":
                data = await self.fs.read_file(request.path, request.args)
                file_size = data.get("size")
            elif request.cmd == "search":
                data = await self.fs.search(request.path, request.args)
            elif request.cmd == "recent":
                data = await self.fs.recent(request.path, request.args)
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
            if isinstance(data, dict) and "resolved_path" in data:
                resolved = data["resolved_path"]
            elif request.path:
                try:
                    resolved = self.policy.resolve(request.path)
                except Exception:
                    resolved = None

        except (PolicyError, FileSystemError, AuthError, PermissionError) as exc:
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
