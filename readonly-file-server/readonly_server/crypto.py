from __future__ import annotations

import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import CryptoConfig


class CryptoError(Exception):
    pass


class CryptoManager:
    def __init__(self, config: CryptoConfig):
        self.config = config
        self._key: bytes | None = None
        if config.enabled:
            key_hex = os.environ.get(config.aes_key_env)
            if not key_hex:
                raise CryptoError(f"AES encryption enabled but {config.aes_key_env} not set")
            self._key = bytes.fromhex(key_hex)
            if len(self._key) not in (16, 24, 32):
                raise CryptoError("AES key must be 16, 24, or 32 bytes")

    def encrypt(self, plaintext: bytes) -> bytes:
        if not self._key:
            raise CryptoError("encryption not enabled")
        aesgcm = AESGCM(self._key)
        nonce = os.urandom(12)
        ciphertext = aesgcm.encrypt(nonce, plaintext, None)
        return nonce + ciphertext

    def decrypt(self, ciphertext: bytes) -> bytes:
        if not self._key:
            raise CryptoError("encryption not enabled")
        if len(ciphertext) < 12:
            raise CryptoError("ciphertext too short")
        aesgcm = AESGCM(self._key)
        nonce = ciphertext[:12]
        return aesgcm.decrypt(nonce, ciphertext[12:], None)
