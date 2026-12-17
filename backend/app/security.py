import time

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.config import get_settings

_hasher = PasswordHasher()
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(subject: str, version: int = 0) -> tuple[str, int]:
    s = get_settings()
    expires = int(time.time()) + s.access_token_minutes * 60
    token = jwt.encode({"sub": subject, "exp": expires, "tv": version}, s.secret_key, algorithm=ALGORITHM)
    return token, s.access_token_minutes * 60


def decode_token(token: str) -> tuple[str, int] | None:
    try:
        payload = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    sub = payload.get("sub")
    return (sub, int(payload.get("tv", 0))) if sub else None
