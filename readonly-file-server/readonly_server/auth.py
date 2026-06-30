from __future__ import annotations

import hmac
import secrets

import jwt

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
        if self.config.method == "jwt":
            return self._jwt_auth(token)
        raise AuthError("unsupported auth method")

    def _token_auth(self, token: str) -> dict[str, str]:
        for username, expected in self.config.tokens.items():
            if hmac.compare_digest(token, expected):
                return {"username": username, "role": "user"}
        raise AuthError("invalid token")

    def _jwt_auth(self, token: str) -> dict[str, str]:
        if not self.config.jwt_secret:
            raise AuthError("jwt secret not configured")
        try:
            payload = jwt.decode(token, self.config.jwt_secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise AuthError(f"invalid jwt: {exc}") from exc
        return {
            "username": payload.get("sub", "unknown"),
            "role": payload.get("role", "user"),
        }

    def is_admin(self, user: dict[str, str]) -> bool:
        return user.get("role") == "admin"


def generate_token() -> str:
    return secrets.token_urlsafe(32)
