from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_fernet: Fernet | None = None


def _fernet_key() -> bytes:
    raw = get_settings().encryption_key.strip()
    if not raw:
        digest = hashlib.sha256(get_settings().secret_key.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)
    if len(raw) == 44:
        return raw.encode("ascii")
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def _client() -> Fernet:
    global _fernet
    if _fernet is None:
        _fernet = Fernet(_fernet_key())
    return _fernet


def encrypt_text(plain: str) -> str:
    return _client().encrypt(plain.encode("utf-8")).decode("ascii")


def decrypt_text(token: str) -> str:
    try:
        return _client().decrypt(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return token
