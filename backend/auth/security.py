from __future__ import annotations

import time

import jwt
from passlib.context import CryptContext

from backend.auth.models import Role, TokenData
from backend.core.config import settings

# pbkdf2_sha256: pure-Python, no native dep, no 72-byte cap. bcrypt can be added
# to `schemes` later without breaking existing hashes.
_pwd = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(raw: str) -> str:
    return _pwd.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    return _pwd.verify(raw, hashed)


def create_access_token(*, subject: str, email: str, role: Role) -> tuple[str, int]:
    ttl = settings.access_token_ttl_minutes * 60
    now = int(time.time())
    payload = {"sub": subject, "email": email, "role": role.value, "iat": now, "exp": now + ttl}
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, ttl


def decode_access_token(token: str) -> TokenData:
    """Raises `jwt.PyJWTError` on any invalid / expired token."""
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    return TokenData(
        sub=payload["sub"],
        email=payload["email"],
        role=Role(payload["role"]),
        exp=payload.get("exp"),
    )
