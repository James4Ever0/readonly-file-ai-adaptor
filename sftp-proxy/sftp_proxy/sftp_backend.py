from __future__ import annotations

import asyncio
import base64
import fnmatch
import os
import re
import stat
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import paramiko

from .config import Config
from .policy import PathPolicy, PolicyError


class SFTPError(Exception):
    pass


class SFTPBackend:
    def __init__(self, config: Config):
        self.config = config
        self.policy = PathPolicy(config)
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="sftp_worker")
        self._client: paramiko.SFTPClient | None = None
        self._transport: paramiko.Transport | None = None

    def connect(self, credentials: dict[str, str | None]) -> None:
        try:
            self._transport = paramiko.Transport((self.config.sftp.host, self.config.sftp.port))
            if self.config.sftp.key_path:
                pkey = paramiko.RSAKey.from_private_key_file(self.config.sftp.key_path)
                self._transport.connect(username=credentials["username"], pkey=pkey)
            else:
                self._transport.connect(
                    username=credentials["username"],
                    password=credentials.get("password"),
                )
            self._client = paramiko.SFTPClient.from_transport(self._transport)
        except paramiko.SSHException as exc:
            raise SFTPError(f"sftp connection failed: {exc}") from exc

    def close(self) -> None:
        if self._client:
            self._client.close()
            self._client = None
        if self._transport:
            self._transport.close()
            self._transport = None

    async def list_dir(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "list")

        offset = int(args.get("offset", 0))
        limit = int(args.get("limit", 1000))
        sort_by = args.get("sort_by", "name")
        sort_desc = bool(args.get("sort_desc", False))

        entries = await self._run_in_thread(lambda: self._scan_dir(abs_path))
        entries = self._sort_entries(entries, sort_by, sort_desc)
        total = len(entries)
        entries = entries[offset : offset + limit]
        return {"path": path, "total": total, "offset": offset, "limit": limit, "entries": entries}

    def _scan_dir(self, abs_path: str) -> list[dict]:
        if not self._client:
            raise SFTPError("not connected")
        result = []
        for attr in self._client.listdir_attr(abs_path):
            full = os.path.join(abs_path, attr.filename).replace("\\", "/")
            try:
                self.policy.check_path_allowed(full, "list")
                self._check_file_type(attr)
                result.append(self.policy.stat_to_dict(full, attr))
            except PolicyError:
                continue
        return result

    async def stat(self, path: str | None) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "stat")
        attr = await self._run_in_thread(lambda: self._client.stat(abs_path))
        self._check_file_type(attr)
        return self.policy.stat_to_dict(abs_path, attr)

    async def read_file(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "read")

        attr = await self._run_in_thread(lambda: self._client.stat(abs_path))
        self._check_file_type(attr)
        file_size = attr.st_size
        if file_size > self.config.server.max_file_size:
            raise SFTPError("file exceeds maximum allowed size")

        offset = int(args.get("offset", 0))
        limit = int(args.get("limit", file_size))
        encode = args.get("encode", "base64")
        if encode not in ("base64", "hex", "utf-8"):
            raise SFTPError("unsupported encode value")

        data = await self._run_in_thread(lambda: self._read_bytes(abs_path, offset, limit))

        if encode == "base64":
            payload = base64.b64encode(data).decode("ascii")
        elif encode == "hex":
            payload = data.hex()
        else:
            try:
                payload = data.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise SFTPError("file is not valid utf-8") from exc

        return {"path": path, "offset": offset, "size": len(data), "total": file_size, "data": payload, "encode": encode}

    def _read_bytes(self, abs_path: str, offset: int, limit: int) -> bytes:
        if not self._client:
            raise SFTPError("not connected")
        with self._client.open(abs_path, "rb") as f:
            f.seek(offset)
            return f.read(limit)

    async def search(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "search")
        pattern = args.get("pattern", "*")
        regex = args.get("regex")
        max_results = int(args.get("max_results", 1000))
        entries = await self._run_in_thread(
            lambda: self._walk_search(abs_path, pattern, regex, max_results)
        )
        return {"path": path, "pattern": pattern, "regex": regex, "count": len(entries), "entries": entries}

    def _walk_search(self, abs_path: str, pattern: str | None, regex: str | None, max_results: int) -> list[dict]:
        if not self._client:
            raise SFTPError("not connected")
        result = []
        compiled = re.compile(regex) if regex else None

        def _walk(current: str):
            try:
                for attr in self._client.listdir_attr(current):
                    full = (current.rstrip("/") + "/" + attr.filename).replace("\\", "/")
                    if attr.filename.startswith("."):
                        continue
                    if not self._path_allowed_for_walk(full):
                        continue
                    if stat.S_ISDIR(attr.st_mode):
                        _walk(full)
                    elif stat.S_ISREG(attr.st_mode):
                        if compiled and not compiled.search(attr.filename):
                            continue
                        if pattern and not fnmatch.fnmatch(attr.filename, pattern):
                            continue
                        result.append(self.policy.stat_to_dict(full, attr))
                        if len(result) >= max_results:
                            return
            except OSError:
                return

        _walk(abs_path)
        return result

    def _path_allowed_for_walk(self, abs_path: str) -> bool:
        try:
            self.policy.check_path_allowed(abs_path, "search")
            return True
        except PolicyError:
            return False

    async def recent(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "search")
        extension = args.get("extension")
        sort_by = args.get("sort_by", "mtime")
        limit = int(args.get("limit", 20))
        max_results = int(args.get("max_results", 10000))
        entries = await self._run_in_thread(
            lambda: self._walk_recent(abs_path, extension, max_results)
        )
        entries = self._sort_entries(entries, sort_by, True)[:limit]
        return {"path": path, "extension": extension, "limit": limit, "entries": entries}

    def _walk_recent(self, abs_path: str, extension: str | None, max_results: int) -> list[dict]:
        if not self._client:
            raise SFTPError("not connected")
        result = []

        def _walk(current: str):
            try:
                for attr in self._client.listdir_attr(current):
                    full = (current.rstrip("/") + "/" + attr.filename).replace("\\", "/")
                    if attr.filename.startswith("."):
                        continue
                    if not self._path_allowed_for_walk(full):
                        continue
                    if stat.S_ISDIR(attr.st_mode):
                        _walk(full)
                    elif stat.S_ISREG(attr.st_mode):
                        if extension and not attr.filename.endswith(extension):
                            continue
                        result.append(self.policy.stat_to_dict(full, attr))
                        if len(result) >= max_results:
                            return
            except OSError:
                return

        _walk(abs_path)
        return result

    async def sort_entries(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        args.setdefault("sort_by", args.get("by", "name"))
        args.setdefault("sort_desc", args.get("desc", False))
        return await self.list_dir(path, args)

    def _sort_entries(self, entries: list[dict], sort_by: str, desc: bool) -> list[dict]:
        key = sort_by if sort_by in ("name", "size", "mtime", "atime", "ctime") else "name"
        return sorted(entries, key=lambda e: (e.get(key, ""), e.get("name", "")), reverse=desc)

    def _check_file_type(self, attr) -> None:
        mode = getattr(attr, "st_mode", 0)
        if stat.S_ISLNK(mode):
            raise PolicyError("symlinks are forbidden")
        if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
            raise PolicyError("only regular files and directories are accessible")

    async def _run_in_thread(self, fn):
        loop = asyncio.get_running_loop()
        try:
            return await asyncio.wait_for(
                loop.run_in_executor(self.executor, fn),
                timeout=self.config.server.read_timeout,
            )
        except asyncio.TimeoutError as exc:
            raise SFTPError("sftp operation timed out") from exc
