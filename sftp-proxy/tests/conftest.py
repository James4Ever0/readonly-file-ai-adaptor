from __future__ import annotations

import os
import tempfile

import pytest

from sftp_proxy.config import Config


@pytest.fixture
def sample_config() -> Config:
    return Config.from_dict(
        {
            "server": {"host": "127.0.0.1", "port": 0, "read_timeout": 5.0},
            "auth": {"method": "token", "tokens": {"alice": "alice-token"}},
            "sftp": {"host": "127.0.0.1", "port": 22, "username_env": "SFTP_USER", "password_env": "SFTP_PASS"},
            "paths": {
                "root": "/",
                "allowed": ["/shared/**", "/public/**"],
                "denied": ["/shared/private", "**/.git"],
            },
            "forbidden_filename_keywords": ["password", "secret"],
            "permissions": [
                {"path": "/shared/public", "list": True, "read": True, "search": True},
                {"path": "/public", "list": True, "read": True, "search": True},
            ],
            "audit": {"backend": "sqlite", "sqlite_path": os.path.join(tempfile.gettempdir(), "sftp_proxy_audit_test.db")},
        }
    )


@pytest.fixture
def connected_handler(sample_config: Config, monkeypatch):
    from sftp_proxy.commands import CommandHandler
    from sftp_proxy.sftp_backend import SFTPBackend

    handler = CommandHandler(sample_config)

    class FakeAttr:
        def __init__(self, filename, mode, size=0, mtime=0):
            self.filename = filename
            self.st_mode = mode
            self.st_size = size
            self.st_mtime = mtime
            self.st_atime = mtime

    class FakeClient:
        def __init__(self):
            self.files = {
                "/shared/public": [
                    FakeAttr("hello.txt", 0o100644, 11, 1000),
                    FakeAttr("data.json", 0o100644, 8, 2000),
                    FakeAttr("sub", 0o040755, 0, 1500),
                ],
                "/shared/public/sub": [
                    FakeAttr("nested.txt", 0o100644, 7, 3000),
                ],
                "/shared/public/sub/sub2": [],
                "/public": [FakeAttr("readme.md", 0o100644, 8, 4000)],
                "/shared/private": [FakeAttr("secret.txt", 0o100644, 6, 5000)],
            }
            self.file_contents = {
                "/shared/public/hello.txt": b"hello world",
                "/shared/public/data.json": b'{"x": 1}',
                "/shared/public/sub/nested.txt": b"nested",
                "/public/readme.md": b"# readme",
            }

        def listdir_attr(self, path):
            return self.files.get(path, [])

        def stat(self, path):
            for folder, attrs in self.files.items():
                for attr in attrs:
                    full = folder.rstrip("/") + "/" + attr.filename
                    if full == path:
                        return attr
            raise OSError(f"no such file: {path}")

        def open(self, path, mode):
            class FakeFile:
                def __init__(self, data):
                    self.data = data
                    self.pos = 0

                def seek(self, pos):
                    self.pos = pos

                def read(self, size):
                    start = self.pos
                    self.pos = start + size
                    return self.data[start : start + size]

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    pass

            return FakeFile(self.file_contents[path])

    fake_client = FakeClient()
    handler.backend._client = fake_client
    handler.backend._transport = True  # type: ignore
    yield handler
