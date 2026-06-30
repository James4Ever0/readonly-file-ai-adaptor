from __future__ import annotations

import os
import tempfile

import pytest

from readonly_server.config import Config


@pytest.fixture
def temp_root():
    with tempfile.TemporaryDirectory() as tmp:
        # Create some test files and directories
        os.makedirs(os.path.join(tmp, "shared", "public"))
        os.makedirs(os.path.join(tmp, "shared", "private"))
        os.makedirs(os.path.join(tmp, "public"))
        os.makedirs(os.path.join(tmp, ".hidden"))

        with open(os.path.join(tmp, "shared", "public", "hello.txt"), "w") as f:
            f.write("hello world")
        with open(os.path.join(tmp, "shared", "public", "data.json"), "w") as f:
            f.write('{"x": 1}')
        with open(os.path.join(tmp, "shared", "private", "secret.txt"), "w") as f:
            f.write("secret")
        with open(os.path.join(tmp, "public", "readme.md"), "w") as f:
            f.write("# readme")
        with open(os.path.join(tmp, "passwords.txt"), "w") as f:
            f.write("hunter2")
        yield tmp


@pytest.fixture
def sample_config(temp_root: str) -> Config:
    return Config.from_dict(
        {
            "server": {"host": "127.0.0.1", "port": 0, "read_timeout": 5.0},
            "auth": {"method": "token", "tokens": {"alice": "alice-token", "admin": "admin-token"}},
            "paths": {
                "root": temp_root,
                "allowed": ["/shared/**", "/public/**"],
                "denied": ["/shared/private", "**/.hidden"],
            },
            "forbidden_filename_keywords": ["password", "secret"],
            "permissions": [
                {"path": "/shared/public", "list": True, "read": True, "search": True},
                {"path": "/public", "list": True, "read": True, "search": True},
                {"path": "/shared/private", "list": True, "read": False, "search": False},
            ],
            "audit": {"backend": "sqlite", "sqlite_path": os.path.join(temp_root, "audit.db")},
        }
    )
