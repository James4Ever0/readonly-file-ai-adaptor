from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Request(BaseModel):
    id: str = ""
    cmd: Literal["list", "stat", "read", "search", "recent", "sort", "access_log", "ping"]
    path: str | None = None
    args: dict[str, Any] = Field(default_factory=dict)
    token: str | None = None


class Response(BaseModel):
    id: str = ""
    ok: bool = True
    data: Any = None
    error: str | None = None

    def model_dump_json_safe(self) -> dict[str, Any]:
        return {"id": self.id, "ok": self.ok, "data": self.data, "error": self.error}
