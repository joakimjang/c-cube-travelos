"""Auth foundation endpoints.

`/auth/token` issues a JWT for a seeded/registered user. User self-registration
with password entry is out of scope for the foundation and, per platform policy,
credential capture flows are handled by the client, not automated here.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth.dependencies import get_current_user
from backend.auth.models import LoginRequest, Role, TokenData, TokenResponse
from backend.auth.security import create_access_token, verify_password
from backend.core.config import settings
from database.models import User
from database.session import get_session

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
async def issue_token(
    body: LoginRequest, session: AsyncSession = Depends(get_session)
) -> TokenResponse:
    user = await session.scalar(select(User).where(User.email == body.email))
    if user is None or not user.is_active or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid credentials")
    token, ttl = create_access_token(subject=user.id, email=user.email, role=Role(user.role))
    return TokenResponse(access_token=token, expires_in=ttl, role=Role(user.role))


@router.get("/me", response_model=TokenData)
async def me(user: TokenData = Depends(get_current_user)) -> TokenData:
    return user


@router.get("/roles")
async def roles() -> dict:
    return {"roles": [r.value for r in Role], "jwt_algorithm": settings.jwt_algorithm}
