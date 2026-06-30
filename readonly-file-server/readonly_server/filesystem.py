from __future__ import annotations

import asyncio
import fnmatch
import os
import re
import stat
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .config import Config
from .policy import PathPolicy, PolicyError


class FileSystemError(Exception):
    pass


class FileSystem:
    def __init__(self, config: Config, policy: PathPolicy):
        self.config = config
        self.policy = policy
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="fs_worker")

    async def list_dir(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "list")
        self.policy.check_file_type(abs_path)
        if not os.path.isdir(abs_path):
            raise FileSystemError("not a directory")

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
        result = []
        for name in os.listdir(abs_path):
            full = os.path.join(abs_path, name)
            try:
                self.policy.check_path_allowed(full, "list")
                self.policy.check_file_type(full)
                result.append(self.policy.stat_to_dict(full))
            except PolicyError:
                continue
        return result

    async def stat(self, path: str | None) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "stat")
        self.policy.check_file_type(abs_path)
        return self.policy.stat_to_dict(abs_path)

    async def read_file(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "read")
        self.policy.check_file_type(abs_path)
        if not os.path.isfile(abs_path):
            raise FileSystemError("not a file")

        file_size = os.path.getsize(abs_path)
        if file_size > self.config.server.max_file_size:
            raise FileSystemError("file exceeds maximum allowed size")

        offset = int(args.get("offset", 0))
        limit = int(args.get("limit", file_size))
        encode = args.get("encode", "base64")

        if encode not in ("base64", "hex", "utf-8"):
            raise FileSystemError("unsupported encode value")

        data = await self._read_chunk(abs_path, offset, min(limit, self.config.server.max_file_size))

        if encode == "base64":
            import base64
            payload = base64.b64encode(data).decode("ascii")
        elif encode == "hex":
            payload = data.hex()
        else:
            try:
                payload = data.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise FileSystemError("file is not valid utf-8") from exc

        return {"path": path, "offset": offset, "size": len(data), "total": file_size, "data": payload, "encode": encode}

    async def _read_chunk(self, abs_path: str, offset: int, limit: int) -> bytes:
        loop = asyncio.get_running_loop()

        def _read() -> bytes:
            with open(abs_path, "rb") as f:
                f.seek(offset)
                return f.read(limit)

        try:
            return await asyncio.wait_for(
                loop.run_in_executor(self.executor, _read),
                timeout=self.config.server.read_timeout,
            )
        except asyncio.TimeoutError as exc:
            raise FileSystemError("read timeout") from exc

    async def search(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        abs_path = self.policy.resolve(path)
        self.policy.check_path_allowed(abs_path, "search")
        self.policy.check_file_type(abs_path)
        if not os.path.isdir(abs_path):
            raise FileSystemError("not a directory")

        pattern = args.get("pattern", "*")
        regex = args.get("regex")
        max_results = int(args.get("max_results", 1000))

        entries = await self._run_in_thread(
            lambda: self._walk_search(abs_path, pattern, regex, max_results)
        )
        return {"path": path, "pattern": pattern, "regex": regex, "count": len(entries), "entries": entries}

    def _walk_search(self, abs_path: str, pattern: str | None, regex: str | None, max_results: int) -> list[dict]:
        result = []
        compiled = re.compile(regex) if regex else None
        for root, dirs, files in os.walk(abs_path):
            # Filter out dot dirs and denied paths to avoid descending into them
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".")
                and self._path_allowed_for_walk(os.path.join(root, d))
            ]
            for name in files:
                full = os.path.join(root, name)
                if not self._path_allowed_for_walk(full):
                    continue
                if compiled and not compiled.search(name):
                    continue
                if pattern and not fnmatch.fnmatch(name, pattern):
                    continue
                try:
                    self.policy.check_file_type(full)
                    result.append(self.policy.stat_to_dict(full))
                    if len(result) >= max_results:
                        return result
                except PolicyError:
                    continue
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
        self.policy.check_file_type(abs_path)
        if not os.path.isdir(abs_path):
            raise FileSystemError("not a directory")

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
        result = []
        for root, dirs, files in os.walk(abs_path):
            dirs[:] = [
                d for d in dirs
                if not d.startswith(".")
                and self._path_allowed_for_walk(os.path.join(root, d))
            ]
            for name in files:
                full = os.path.join(root, name)
                if not self._path_allowed_for_walk(full):
                    continue
                if extension and not name.endswith(extension):
                    continue
                try:
                    self.policy.check_file_type(full)
                    result.append(self.policy.stat_to_dict(full))
                    if len(result) >= max_results:
                        return result
                except PolicyError:
                    continue
        return result

    async def sort_entries(self, path: str | None, args: dict[str, Any]) -> dict[str, Any]:
        # Sort is effectively a list with explicit ordering
        args.setdefault("sort_by", args.get("by", "name"))
        args.setdefault("sort_desc", args.get("desc", False))
        return await self.list_dir(path, args)

    def _sort_entries(self, entries: list[dict], sort_by: str, desc: bool) -> list[dict]:
        key = sort_by if sort_by in ("name", "size", "mtime", "atime", "ctime") else "name"
        return sorted(entries, key=lambda e: (e.get(key, ""), e.get("name", "")), reverse=desc)

    async def _run_in_thread(self, fn):
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self.executor, fn)
