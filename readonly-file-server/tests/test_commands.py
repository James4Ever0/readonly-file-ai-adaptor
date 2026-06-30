import pytest

from readonly_server.commands import CommandHandler
from readonly_server.config import Config
from readonly_server.models import Request


@pytest.mark.asyncio
async def test_list_command(sample_config: Config):
    handler = CommandHandler(sample_config)
    req = Request(id="1", cmd="list", path="/shared/public", token="alice-token")
    resp = await handler.handle(req, "127.0.0.1")
    assert resp.ok
    assert resp.data["total"] == 2


@pytest.mark.asyncio
async def test_read_command(sample_config: Config):
    handler = CommandHandler(sample_config)
    req = Request(id="2", cmd="read", path="/shared/public/hello.txt", args={"encode": "utf-8"}, token="alice-token")
    resp = await handler.handle(req, "127.0.0.1")
    assert resp.ok
    assert resp.data["data"] == "hello world"


@pytest.mark.asyncio
async def test_forbidden_path(sample_config: Config):
    handler = CommandHandler(sample_config)
    req = Request(id="3", cmd="read", path="/passwords.txt", token="alice-token")
    resp = await handler.handle(req, "127.0.0.1")
    assert not resp.ok
    assert "forbidden" in resp.error.lower() or "denied" in resp.error.lower()


@pytest.mark.asyncio
async def test_invalid_token(sample_config: Config):
    handler = CommandHandler(sample_config)
    req = Request(id="4", cmd="list", path="/shared/public", token="bad-token")
    resp = await handler.handle(req, "127.0.0.1")
    assert not resp.ok
    assert "invalid" in resp.error.lower() or "missing" in resp.error.lower()


@pytest.mark.asyncio
async def test_audit_log(sample_config: Config):
    handler = CommandHandler(sample_config)
    req = Request(id="5", cmd="list", path="/shared/public", token="alice-token")
    await handler.handle(req, "127.0.0.1")
    req2 = Request(id="6", cmd="access_log", token="alice-token")
    resp = await handler.handle(req2, "127.0.0.1")
    assert resp.ok
    assert len(resp.data["entries"]) >= 1
    assert resp.data["entries"][0]["username"] == "alice"
