"""Encryption of OAuth tokens at rest.

Social-Hoppa-2 stored access/refresh tokens as plain-text columns. Batch 0
fixes that: tokens are encrypted with Fernet (AES-128-CBC + HMAC) before they
touch the database, using a key supplied via the TOKEN_ENCRYPTION_KEY
environment variable. The database only ever holds ciphertext.
"""
from cryptography.fernet import Fernet, InvalidToken

_fernet = None


def init_crypto(key: str) -> None:
    """Initialize the module-level Fernet instance from an env-provided key."""
    global _fernet
    # Fernet() raises ValueError on a malformed key — fail fast at boot.
    _fernet = Fernet(key.encode("utf-8") if isinstance(key, str) else key)


def _get() -> Fernet:
    if _fernet is None:
        raise RuntimeError("Crypto not initialized; call init_crypto() at app boot.")
    return _fernet


def encrypt_token(plaintext):
    """Encrypt a token string for storage. None passes through as None."""
    if plaintext is None:
        return None
    return _get().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext):
    """Decrypt a stored token. None passes through as None.

    Raises InvalidToken if the stored value is not valid Fernet ciphertext
    (e.g. legacy plain-text rows) — callers must not silently accept plaintext.
    """
    if ciphertext is None:
        return None
    return _get().decrypt(ciphertext.encode("utf-8")).decode("utf-8")


__all__ = ["init_crypto", "encrypt_token", "decrypt_token", "InvalidToken"]
