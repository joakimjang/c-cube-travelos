"""Operational admin surface (spec §6 / §18 / §20 / §35).

`GET /admin` serves the dashboard; `GET /admin/api/*` are its JSON feeds.

Access: when `CCUBE_DEBUG=true` the surface is open (local ops). Otherwise every
endpoint requires an `ADMIN` / `SUPER_ADMIN` bearer token. A real admin login
flow is a later task — for now non-debug production would drive this with a
service token.
"""

from __future__ import annotations

from pathlib import Path

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.admin.service import AdminService
from backend.api.deps import registry_dep
from backend.auth.models import Role
from backend.auth.security import decode_access_token
from backend.core.config import settings
from backend.suppliers.registry import SupplierRegistry
from database.session import get_session

router = APIRouter(prefix="/admin", tags=["admin"])

_DASHBOARD_FILE = Path(__file__).resolve().parent.parent / "dev" / "admin.html"
_DASHBOARD = _DASHBOARD_FILE.read_text("utf-8")
_bearer = HTTPBearer(auto_error=False)


def _dashboard_html() -> str:
    # re-read on every request in debug so edits show without a restart
    return _DASHBOARD_FILE.read_text("utf-8") if settings.debug else _DASHBOARD


async def admin_guard(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    """Open when CCUBE_DEBUG=true; ADMIN / SUPER_ADMIN bearer token otherwise."""
    if settings.debug:
        return
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "admin token required")
    try:
        data = decode_access_token(creds.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    if not data.role.satisfies(Role.ADMIN):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "admin role required")


def _svc(registry: SupplierRegistry = Depends(registry_dep)) -> AdminService:
    return AdminService(registry=registry)


@router.get("", response_class=HTMLResponse, include_in_schema=False)
async def dashboard() -> HTMLResponse:
    return HTMLResponse(_dashboard_html(), headers={"Cache-Control": "no-store"})


@router.get("/api/system")
async def system(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    return svc.system()


@router.get("/api/suppliers")
async def suppliers(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    return {"suppliers": svc.suppliers()}


@router.get("/api/routing")
async def routing(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    return svc.routing_view()


@router.get("/api/commercial")
async def commercial(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    return svc.commercial_view()


@router.get("/api/telemetry")
async def telemetry(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    return svc.telemetry()


@router.get("/api/bookings")
async def bookings(
    limit: int = Query(50, ge=1, le=200),
    svc: AdminService = Depends(_svc),
    session: AsyncSession = Depends(get_session),
    _: object = Depends(admin_guard),
) -> dict:
    return await svc.bookings(session, limit=limit)


@router.get("/api/coverage")
async def coverage(svc: AdminService = Depends(_svc), _: object = Depends(admin_guard)) -> dict:
    cov = await svc.coverage()
    return {**cov, "phases": svc.phase_map()}
