"""Field-level encryption (Fernet = AES-128-CBC + HMAC-SHA256, authenticated). Used for secrets and private journal text.
The key comes from DATA_ENCRYPTION_KEY. Without it, a separate key is derived from SECRET_KEY so nothing breaks,
but set a dedicated key in production: losing it makes encrypted data and backups unreadable."""
import base64
import hashlib
import hmac
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings

PREFIX = "enc1:"


@lru_cache
def _fernet() -> Fernet:
    s = get_settings()
    if s.data_encryption_key:
        return Fernet(s.data_encryption_key.encode())
    derived = hashlib.pbkdf2_hmac("sha256", s.secret_key.encode(), b"candlecast-data-key", 200_000, 32)
    return Fernet(base64.urlsafe_b64encode(derived))


def new_key() -> str:
    return Fernet.generate_key().decode()


def encrypt(text: str) -> str:
    return PREFIX + _fernet().encrypt(text.encode()).decode() if text else ""


def decrypt(value: str) -> str:
    """Returns plain text. Values written before encryption existed (no prefix) are returned unchanged."""
    if not value or not value.startswith(PREFIX):
        return value or ""
    try:
        return _fernet().decrypt(value[len(PREFIX):].encode()).decode()
    except InvalidToken:
        return ""  # wrong key: never crash a page over one unreadable field


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(data: bytes) -> bytes:
    return _fernet().decrypt(data)


def keyed_hash(value: str) -> str:
    """Stable hash of a high-entropy secret (recovery codes), keyed so a stolen database alone can't be checked offline."""
    return hmac.new(get_settings().secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()
