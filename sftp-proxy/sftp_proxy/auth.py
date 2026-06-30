from __future__ import annotations

import hmac

from .config import AuthConfig


class AuthError(Exception):
    pass


class Authenticator:
    def __init__(self, config: AuthConfig):
        self.config = config

    def authenticate(self, token: str | None) -> dict[str, str]:
        if not token:
            raise AuthError("missing token")
        if self.config.method == "token":
            return self._token_auth(token)
        raise AuthError("unsupported auth method")

    def _token_auth(self, token: str) -> dict[str, str]:
        for username, expected in self.config.tokens.items():
            if hmac.compare_digest(token, expected):
                return {"username": username, "role": "user"}
        raise AuthError("invalid token")

    def is_admin(self, user: dict[str, str]) -> bool:
        return user.get("role") == "admin"

    def sftp_credentials(self, user: dict[str, str], sftp_config) -> dict[str, str | None]:
        import os
        username = os.environ.get(sftp_config.username_env) or user["username"]
        password = os.environ.get(sftp_config.password_env)
        return {"username": username, "password": password}
