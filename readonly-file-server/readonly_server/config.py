from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8765
    ssl_cert: str | None = None
    ssl_key: str | None = None
    idle_timeout: int = 300
    read_timeout: float = 30.0
    max_file_size: int = 104_857_600
    read_chunk_size: int = 65_536


class AuthConfig(BaseModel):
    method: str = "token"
    tokens: dict[str, str] = Field(default_factory=dict)
    jwt_secret: str | None = None


class PathsConfig(BaseModel):
    root: str = "/srv/readonly"
    allowed: list[str] = Field(default_factory=list)
    denied: list[str] = Field(default_factory=list)

    @field_validator("root")
    @classmethod
    def _abs_root(cls, v: str) -> str:
        return os.path.abspath(v)


class PermissionConfig(BaseModel):
    path: str
    list: bool = False
    read: bool = False
    search: bool = False


class AuditConfig(BaseModel):
    backend: str = "sqlite"
    sqlite_path: str = "/tmp/readonly_server_audit.db"
    retention_days: int = 90


class CryptoConfig(BaseModel):
    enabled: bool = False
    aes_key_env: str = "READONLY_SERVER_AES_KEY"


class Config(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    auth: AuthConfig = Field(default_factory=AuthConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)
    forbidden_filename_keywords: list[str] = Field(
        default_factory=lambda: ["password", "pwd", "secret", "token", "key"]
    )
    permissions: list[PermissionConfig] = Field(default_factory=list)
    audit: AuditConfig = Field(default_factory=AuditConfig)
    crypto: CryptoConfig = Field(default_factory=CryptoConfig)

    @classmethod
    def from_file(cls, path: str | Path) -> "Config":
        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls.model_validate(data)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Config":
        return cls.model_validate(data)
