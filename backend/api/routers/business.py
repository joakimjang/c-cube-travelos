"""C-Cube Business (B2B) — workflow API + dashboard (spec §14).

`GET /business` serves the dashboard; `GET|POST /business/api/*` are its feeds.
Access: open when `CCUBE_DEBUG=true`, else `B2B_MANAGER` / `ADMIN` bearer token.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import registry_dep
from backend.auth.models import Role
from backend.auth.security import decode_access_token
from backend.business.service import BusinessService
from backend.core.config import settings
from backend.pricing.service import PricingService
from backend.suppliers.registry import SupplierRegistry
from database.models import Company, Quote
from database.session import get_session

router = APIRouter(prefix="/business", tags=["business"])

_DASHBOARD_FILE = Path(__file__).resolve().parents[3] / "apps" / "business" / "index.html"
_bearer = HTTPBearer(auto_error=False)


async def business_guard(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> None:
    if settings.debug:
        return
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "b2b token required")
    try:
        data = decode_access_token(creds.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    if not (data.role.satisfies(Role.B2B_MANAGER) or data.role.satisfies(Role.ADMIN)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "B2B_MANAGER role required")


def _svc(
    session: AsyncSession = Depends(get_session),
    registry: SupplierRegistry = Depends(registry_dep),
) -> BusinessService:
    return BusinessService(session=session, registry=registry, pricing=PricingService(registry))


# ---- payloads --------------------------------------------------------------- #
class CompanyIn(BaseModel):
    name: str
    account_code: str | None = None
    contact_email: str | None = None
    markup_pct: float | None = Field(default=None, description="negotiated flat markup for this account")


class RequestIn(BaseModel):
    company_id: str
    title: str
    destination: str | None = None
    country: str | None = None
    start_date: date | None = None
    pax: int = Field(default=1, ge=1)
    brief: str | None = None


class ProposalIn(BaseModel):
    narrative: str | None = None


# ---- dashboard ------------------------------------------------------------- #
@router.get("", response_class=HTMLResponse, include_in_schema=False)
async def dashboard() -> HTMLResponse:
    if not _DASHBOARD_FILE.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "business dashboard not available")
    return HTMLResponse(_DASHBOARD_FILE.read_text("utf-8"), headers={"Cache-Control": "no-store"})


# ---- api ----------------------------------------------------------------- #
def _company_dict(c: Company) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "account_code": c.account_code,
        "contact_email": c.contact_email,
        "fare_overrides": c.fare_overrides,
        "requests": [
            {"reference": r.reference, "title": r.title, "status": r.status,
             "destination": r.destination, "pax": r.pax}
            for r in c.requests
        ],
    }


@router.get("/api/modules")
async def modules(_: object = Depends(business_guard)) -> dict:
    return {"modules": BusinessService.module_map()}


@router.get("/api/companies")
async def list_companies(
    svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    return {"companies": [_company_dict(c) for c in await svc.list_companies()]}


@router.post("/api/companies", status_code=status.HTTP_201_CREATED)
async def create_company(
    body: CompanyIn, svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    c = await svc.create_company(
        name=body.name, account_code=body.account_code,
        contact_email=body.contact_email, markup_pct=body.markup_pct,
    )
    return _company_dict(c)


@router.post("/api/requests", status_code=status.HTTP_201_CREATED)
async def create_request(
    body: RequestIn, svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    r = await svc.create_request(
        company_id=body.company_id, title=body.title, destination=body.destination,
        country=body.country, start_date=body.start_date, pax=body.pax, brief=body.brief,
    )
    return {"reference": r.id, "ref": r.reference, "status": r.status, "analysis": r.analysis}


@router.post("/api/requests/{request_id}/quote", status_code=status.HTTP_201_CREATED)
async def build_quote(
    request_id: str,
    duration_days: int = Query(3, ge=1, le=14),
    svc: BusinessService = Depends(_svc),
    _: object = Depends(business_guard),
) -> dict:
    try:
        q = await svc.build_quote(request_id=request_id, duration_days=duration_days)
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "request not found") from exc
    return _quote_dict(q)


@router.get("/api/quotes/{quote_id}")
async def get_quote(
    quote_id: str, svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    q = await svc.session.get(Quote, quote_id)
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "quote not found")
    return _quote_dict(q)


@router.post("/api/quotes/{quote_id}/proposal", status_code=status.HTTP_201_CREATED)
async def create_proposal(
    quote_id: str,
    body: ProposalIn,
    svc: BusinessService = Depends(_svc),
    _: object = Depends(business_guard),
) -> dict:
    try:
        p = await svc.create_proposal(quote_id=quote_id, narrative=body.narrative)
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "quote not found") from exc
    return {"id": p.id, "reference": p.reference, "status": p.status, "narrative": p.narrative}


@router.post("/api/proposals/{proposal_id}/approve")
async def approve(
    proposal_id: str, svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    try:
        return await svc.approve_and_book(proposal_id=proposal_id)
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "proposal not found") from exc


@router.get("/api/companies/{company_id}/bookings")
async def company_bookings(
    company_id: str, svc: BusinessService = Depends(_svc), _: object = Depends(business_guard)
) -> dict:
    return {"bookings": await svc.company_bookings(company_id)}


@router.get("/api/settlement")
async def settlement(
    company_id: str | None = Query(None),
    svc: BusinessService = Depends(_svc),
    _: object = Depends(business_guard),
) -> dict:
    return await svc.settlement_summary(company_id)


def _quote_dict(q: Quote) -> dict:
    return {
        "id": q.id,
        "reference": q.reference,
        "status": q.status,
        "currency": q.currency,
        "supplier_total": str(q.supplier_total),
        "customer_total": str(q.customer_total),
        "margin_total": str(q.margin_total),
        "items": [
            {
                "day": it.day,
                "title": it.title,
                "source": it.source,
                "quantity": it.quantity,
                "supplier_price": str(it.supplier_price) if it.supplier_price is not None else None,
                "customer_price": str(it.customer_price) if it.customer_price is not None else None,
                "margin": str(it.margin) if it.margin is not None else None,
                "booking_reference": it.booking_reference,
            }
            for it in q.items
        ],
        "proposal": (
            {"reference": q.proposal.reference, "status": q.proposal.status}
            if q.proposal
            else None
        ),
    }
