from __future__ import annotations

import time

import jwt
import pytest

from backend.auth.models import Role
from backend.auth.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

pytestmark = pytest.mark.unit


def test_password_hash_roundtrip() -> None:
    h = hash_password("correct horse battery staple")
    assert h != "correct horse battery staple"
    assert verify_password("correct horse battery staple", h)
    assert not verify_password("wrong", h)


def test_token_roundtrip() -> None:
    token, ttl = create_access_token(subject="u1", email="u1@x.io", role=Role.B2B_MANAGER)
    assert ttl > 0
    data = decode_access_token(token)
    assert data.sub == "u1"
    assert data.role is Role.B2B_MANAGER


def test_expired_token_rejected() -> None:
    token, _ = create_access_token(subject="u1", email="u1@x.io", role=Role.CUSTOMER)
    payload = jwt.decode(token, options={"verify_signature": False})
    payload["exp"] = int(time.time()) - 10
    import backend.auth.security as sec

    forged = jwt.encode(payload, sec.settings.jwt_secret, algorithm=sec.settings.jwt_algorithm)
    with pytest.raises(jwt.PyJWTError):
        decode_access_token(forged)


def test_role_satisfies() -> None:
    assert Role.ADMIN.satisfies(Role.B2B_MANAGER)
    assert Role.SUPER_ADMIN.satisfies(Role.SITE_MANAGER)
    assert Role.B2B_MANAGER.satisfies(Role.B2B_MANAGER)
    assert not Role.SITE_MANAGER.satisfies(Role.B2B_MANAGER)
