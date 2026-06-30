import pytest

from sftp_proxy.protocol import Request


@pytest.mark.asyncio
async def test_list_command(connected_handler):
    handler = connected_handler
    req = Request(id="1", cmd="list", path="/shared/public", token="alice-token")
    resp = await handler.handle(req, {"username": "alice"}, "127.0.0.1")
    assert resp.ok
    assert resp.data["total"] == 3
    names = {e["name"] for e in resp.data["entries"]}


@pytest.mark.asyncio
async def test_read_command(connected_handler):
    handler = connected_handler
    req = Request(id="2", cmd="read", path="/shared/public/hello.txt", args={"encode": "utf-8"}, token="alice-token")
    resp = await handler.handle(req, {"username": "alice"}, "127.0.0.1")
    assert resp.ok
    assert resp.data["data"] == "hello world"


@pytest.mark.asyncio
async def test_search_command(connected_handler):
    handler = connected_handler
    req = Request(id="3", cmd="search", path="/shared/public", args={"pattern": "*.txt"}, token="alice-token")
    resp = await handler.handle(req, {"username": "alice"}, "127.0.0.1")
    assert resp.ok
    assert resp.data["count"] == 2


@pytest.mark.asyncio
async def test_forbidden_path(connected_handler):
    handler = connected_handler
    req = Request(id="4", cmd="read", path="/shared/private/secret.txt", token="alice-token")
    resp = await handler.handle(req, {"username": "alice"}, "127.0.0.1")
    assert not resp.ok
    assert "denied" in resp.error.lower() or "forbidden" in resp.error.lower()


@pytest.mark.asyncio
async def test_audit_log(connected_handler):
    handler = connected_handler
    req = Request(id="5", cmd="list", path="/shared/public", token="alice-token")
    await handler.handle(req, {"username": "alice"}, "127.0.0.1")
    req2 = Request(id="6", cmd="access_log", token="alice-token")
    resp = await handler.handle(req2, {"username": "alice"}, "127.0.0.1")
    assert resp.ok
    assert len(resp.data["entries"]) >= 1
    assert resp.data["entries"][0]["username"] == "alice"
