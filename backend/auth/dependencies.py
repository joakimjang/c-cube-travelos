from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.auth.models import Role, TokenData
from backend.auth.security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> TokenData:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "missing bearer token")
    try:
        return decode_access_token(creds.credentials)
    except jwt.PyJWTError as exc:  # expired / bad signature / malformed
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc


def require_roles(*roles: Role) -> Callable[..., Awaitable[TokenData]]:
    """Dependency factory for RBAC (Section 18)."""
    allowed: Iterable[Role] = roles

    async def _dep(user: TokenData = Depends(get_current_user)) -> TokenData:
        if not any(user.role.satisfies(r) for r in allowed):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient role")
        return user

    return _dep
