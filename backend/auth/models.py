from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Role(str, Enum):
    """Section 18 role set."""

    CUSTOMER = "CUSTOMER"
    TRAVEL_AGENT = "TRAVEL_AGENT"
    B2B_MANAGER = "B2B_MANAGER"
    SITE_MANAGER = "SITE_MANAGER"
    DMC_OPERATOR = "DMC_OPERATOR"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"

    def satisfies(self, required: Role) -> bool:
        """Exact-role match, with ADMIN / SUPER_ADMIN as wildcards.

        The operational roles (agent / B2B / SITE / DMC) are deliberately
        siloed — a SITE_MANAGER is not a B2B_MANAGER. Cross-grants, when
        needed, are added explicitly rather than inferred from a hierarchy.
        """
        if self in (Role.ADMIN, Role.SUPER_ADMIN):
            return True
        return self == required


class TokenData(BaseModel):
    sub: str
    email: str
    role: Role
    exp: int | None = None


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    role: Role
