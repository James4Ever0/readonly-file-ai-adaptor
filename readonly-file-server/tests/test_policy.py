import pytest

from readonly_server.config import Config
from readonly_server.policy import PathPolicy, PolicyError


def test_resolve_under_root(sample_config: Config):
    policy = PathPolicy(sample_config)
    assert policy.resolve("/shared/public").endswith("shared/public")


def test_resolve_traversal(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.resolve("/../etc/passwd")


def test_dot_folder_denied(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed(policy.resolve("/.hidden"), "list")


def test_forbidden_filename_keyword(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed(policy.resolve("/passwords.txt"), "read")


def test_whitelist(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed(policy.resolve("/notallowed"), "list")


def test_permission_read_denied(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed(policy.resolve("/shared/private/secret.txt"), "read")
