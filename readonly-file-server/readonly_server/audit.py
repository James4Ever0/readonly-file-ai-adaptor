from __future__ import annotations

import os
import sqlite3
import time
from typing import Any

import aiosqlite

from .config import AuditConfig


class AuditLogger:
    def __init__(self, config: AuditConfig):
        self.config = config
        self._db_path = config.sqlite_path
        self._init_done = False

    async def _ensure_db(self) -> None:
        if self._init_done:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self._db_path)) or ".", exist_ok=True)
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS access_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL,
                    source_ip TEXT,
                    command TEXT NOT NULL,
                    requested_path TEXT,
                    resolved_path TEXT,
                    timestamp REAL NOT NULL,
                    file_size INTEGER,
                    success INTEGER NOT NULL,
                    reason TEXT
                )
                """
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_access_log_username ON access_log(username)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_access_log_timestamp ON access_log(timestamp)"
            )
            await db.execute(
                "CREATE INDEX IF NOT EXISTS idx_access_log_command ON access_log(command)"
            )
            await db.commit()
        self._init_done = True

    async def log(
        self,
        username: str,
        source_ip: str | None,
        command: str,
        requested_path: str | None,
        resolved_path: str | None,
        file_size: int | None,
        success: bool,
        reason: str | None = None,
    ) -> None:
        await self._ensure_db()
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute(
                """
                INSERT INTO access_log
                (username, source_ip, command, requested_path, resolved_path, timestamp, file_size, success, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    username,
                    source_ip,
                    command,
                    requested_path,
                    resolved_path,
                    time.time(),
                    file_size,
                    1 if success else 0,
                    reason,
                ),
            )
            await db.commit()

    async def query(self, args: dict[str, Any], is_admin: bool = False) -> list[dict[str, Any]]:
        await self._ensure_db()
        username = args.get("username")
        if username and not is_admin and username != args.get("caller"):
            raise PermissionError("cannot query other users' logs")

        where = ["1=1"]
        params: list[Any] = []
        if username:
            where.append("username = ?")
            params.append(username)
        if "command" in args:
            where.append("command = ?")
            params.append(args["command"])
        if "path_prefix" in args:
            where.append("resolved_path LIKE ?")
            params.append(args["path_prefix"] + "%")
        if "since" in args:
            where.append("timestamp >= ?")
            params.append(args["since"])
        if "until" in args:
            where.append("timestamp <= ?")
            params.append(args["until"])

        sort_by = args.get("sort_by", "timestamp")
        sort_desc = args.get("sort_desc", True)
        order = "DESC" if sort_desc else "ASC"
        limit = int(args.get("limit", 1000))

        # Frequency sort requires aggregation
        if sort_by == "frequency":
            sql = f"""
                SELECT resolved_path, COUNT(*) as frequency
                FROM access_log
                WHERE {" AND ".join(where)}
                GROUP BY resolved_path
                ORDER BY frequency {order}
                LIMIT ?
            """
            params.append(limit)
        else:
            col = sort_by if sort_by in (
                "timestamp", "file_size", "command", "username", "resolved_path"
            ) else "timestamp"
            sql = f"""
                SELECT id, username, source_ip, command, requested_path, resolved_path,
                       timestamp, file_size, success, reason
                FROM access_log
                WHERE {" AND ".join(where)}
                ORDER BY {col} {order}
                LIMIT ?
            """
            params.append(limit)

        async with aiosqlite.connect(self._db_path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(sql, params) as cursor:
                rows = await cursor.fetchall()

        if sort_by == "frequency":
            return [{"path": row["resolved_path"], "frequency": row["frequency"]} for row in rows]
        return [dict(row) for row in rows]

    async def prune(self) -> None:
        await self._ensure_db()
        cutoff = time.time() - self.config.retention_days * 86400
        async with aiosqlite.connect(self._db_path) as db:
            await db.execute("DELETE FROM access_log WHERE timestamp < ?", (cutoff,))
            await db.commit()
