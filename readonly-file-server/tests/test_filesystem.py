import pytest

from readonly_server.config import Config
from readonly_server.filesystem import FileSystem
from readonly_server.policy import PathPolicy


@pytest.mark.asyncio
async def test_list_dir(sample_config: Config):
    policy = PathPolicy(sample_config)
    fs = FileSystem(sample_config, policy)
    result = await fs.list_dir("/shared/public", {})
    assert result["total"] == 2
    names = {e["name"] for e in result["entries"]}
    assert names == {"hello.txt", "data.json"}


@pytest.mark.asyncio
async def test_stat(sample_config: Config):
    policy = PathPolicy(sample_config)
    fs = FileSystem(sample_config, policy)
    result = await fs.stat("/shared/public/hello.txt")
    assert result["name"] == "hello.txt"
    assert result["size"] == 11


@pytest.mark.asyncio
async def test_read_file(sample_config: Config):
    policy = PathPolicy(sample_config)
    fs = FileSystem(sample_config, policy)
    result = await fs.read_file("/shared/public/hello.txt", {"encode": "utf-8"})
    assert result["data"] == "hello world"


@pytest.mark.asyncio
async def test_search(sample_config: Config):
    policy = PathPolicy(sample_config)
    fs = FileSystem(sample_config, policy)
    result = await fs.search("/shared/public", {"pattern": "*.txt"})
    assert result["count"] == 1
    assert result["entries"][0]["name"] == "hello.txt"


@pytest.mark.asyncio
async def test_recent(sample_config: Config):
    policy = PathPolicy(sample_config)
    fs = FileSystem(sample_config, policy)
    result = await fs.recent("/shared/public", {"extension": ".txt"})
    assert len(result["entries"]) == 1
    assert result["entries"][0]["name"] == "hello.txt"
