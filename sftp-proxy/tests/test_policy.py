import pytest

from sftp_proxy.config import Config
from sftp_proxy.policy import PathPolicy, PolicyError


def test_resolve_relative(sample_config: Config):
    policy = PathPolicy(sample_config)
    assert policy.resolve("shared/public") == "/shared/public"


def test_resolve_absolute(sample_config: Config):
    policy = PathPolicy(sample_config)
    assert policy.resolve("/shared/public") == "/shared/public"


def test_resolve_traversal(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.resolve("/../etc/passwd")


def test_dot_folder_denied(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed("/shared/.git", "list")


def test_forbidden_filename_keyword(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed("/shared/passwords.txt", "read")


def test_whitelist(sample_config: Config):
    policy = PathPolicy(sample_config)
    with pytest.raises(PolicyError):
        policy.check_path_allowed("/notallowed", "list")
