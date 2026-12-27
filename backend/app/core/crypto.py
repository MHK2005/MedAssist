"""Encryption for identity data.

CNIC numbers and identity documents are encrypted before they reach the
database or the disk. The key lives in the environment, never in the code
or the database, so a stolen database file or upload folder is unreadable
on its own.

`blind_index` gives a stable keyed hash of a value. It lets the database
enforce "one CNIC, one doctor" without being able to read the CNIC.
"""

from __future__ import annotations

import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class DecryptionError(Exception):
    """The stored value is damaged, or the encryption key has changed."""


@lru_cache
def _fernet() -> Fernet:
    return Fernet(get_settings().DATA_ENCRYPTION_KEY.encode())


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    try:
        return _fernet().decrypt(token)
    except InvalidToken as exc:
        raise DecryptionError from exc


def encrypt_text(value: str) -> str:
    return encrypt_bytes(value.encode("utf-8")).decode("ascii")


def decrypt_text(token: str) -> str:
    return decrypt_bytes(token.encode("ascii")).decode("utf-8")


def blind_index(value: str, purpose: str) -> str:
    key = get_settings().DATA_ENCRYPTION_KEY.encode()
    return hmac.new(key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()
