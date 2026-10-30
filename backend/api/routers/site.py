"""C-Cube SITE / DMC (incentive + inbound) — workflow API + dashboard (spec §15).

`GET /site` serves the dashboard; `GET|POST /site/api/*` are its feeds.
Access: open when `CCUBE_DEBUG=true`, else `SITE_MANAGER` / `DMC_OPERATOR` /
`ADMIN` bearer token.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend.api.deps import registry_dep
from backend.auth.models import Role
from backend.auth.security import decode_access_token
from backend.core.config import settings
from backend.pricing.service import PricingService
from backend.site.service import SiteService
from backend.suppliers.registry import SupplierRegistry
from database.models import (
    GroupBlock,
    GroupParticipant,
    OnsiteTask,
    PostTripReport,
    Program,
    ProgramComponent,
    SiteRFP,
    SupplierContract,
)
from database.session import get_session

router = APIRouter(prefix="/site", tags=["site"])

_SITE_DIR = Path(__file__).resolve().parents[3] / "apps" / "site"
_DASHBOARD_FILE = _SITE_DIR / "index.html"
_MANIFEST_FILE = _SITE_DIR / "manifest.webmanifest"
_WORKER_FILE = _SITE_DIR / "sw.js"
_ICON_FILE = _SITE_DIR / "icon.svg"
_bearer = HTTPBearer(auto_error=False)


async def site_guard(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    if settings.debug:
        return
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "site token required")
    try:
        data = decode_access_token(creds.credentials)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token") from exc
    if not (
        data.role.satisfies(Role.SITE_MANAGER)
        or data.role.satisfies(Role.DMC_OPERATOR)
        or data.role.satisfies(Role.ADMIN)
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "SITE_MANAGER / DMC_OPERATOR role required")


def _svc(
    session: AsyncSession = Depends(get_session),
    registry: SupplierRegistry = Depends(registry_dep),
) -> SiteService:
    return SiteService(session=session, registry=registry, pricing=PricingService(registry))


# ---- payloads ------------------------------------------------------------- #
class ClientIn(BaseModel):
    name: str
    account_code: str | None = None
    contact_email: str | None = None


class RFPIn(BaseModel):
    company_id: str
    title: str
    objective: str | None = None
    destination: str | None = None
    country: str | None = None
    arrival_date: date | None = None
    departure_date: date | None = None
    pax: int = Field(default=1, ge=1)
    budget_per_pax: float | None = None
    brief: str | None = None


class ComponentIn(BaseModel):
    day: int = 1
    category: str
    title: str
    unit_cost: float | None = None
    unit_price: float | None = None
    pax: int | None = None


class ComponentCostIn(BaseModel):
    unit_cost: float
    unit_price: float


class BlockIn(BaseModel):
    kind: str = Field(description="HOTEL_BLOCK | FLIGHT_MANIFEST | COACH")
    detail: dict = Field(default_factory=dict)
    held: int = 0


class ParticipantsIn(BaseModel):
    rows: list[dict] = Field(min_length=1)


class RoomIn(BaseModel):
    room_type: str
    share_with: str | None = None


class ContractStepIn(BaseModel):
    to: str = Field(description="SENT | SIGNED | PAID")


class TaskIn(BaseModel):
    day: int = 1
    title: str
    category: str = "LOGISTICS"
    at: str | None = None
    owner: str | None = None


class CloseIn(BaseModel):
    summary: str | None = None
    nps: float | None = None
    objectives_result: dict | None = None


# ---- installable mobile shell --------------------------------------------- #
@router.get("/manifest.webmanifest", include_in_schema=False)
async def site_manifest() -> FileResponse:
    return FileResponse(_MANIFEST_FILE, media_type="application/manifest+json")


@router.get("/sw.js", include_in_schema=False)
async def site_service_worker() -> FileResponse:
    return FileResponse(
        _WORKER_FILE,
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/site/", "Cache-Control": "no-cache"},
    )


@router.get("/icon.svg", include_in_schema=False)
async def site_icon() -> FileResponse:
    return FileResponse(_ICON_FILE, media_type="image/svg+xml")


# ---- dashboard ---------------------------------------------------------- #
@router.get("", response_class=HTMLResponse, include_in_schema=False)
async def dashboard() -> HTMLResponse:
    if not _DASHBOARD_FILE.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "site dashboard not available")
    return HTMLResponse(_DASHBOARD_FILE.read_text("utf-8"), headers={"Cache-Control": "no-store"})


# ---- serialisers ------------------------------------------------------ #
def _rfp_dict(r: SiteRFP) -> dict:
    return {
        "id": r.id, "reference": r.reference, "company_id": r.company_id, "title": r.title,
        "objective": r.objective, "status": r.status, "destination": r.destination,
        "country": r.country, "pax": r.pax,
        "arrival_date": r.arrival_date.isoformat() if r.arrival_date else None,
        "departure_date": r.departure_date.isoformat() if r.departure_date else None,
        "budget_per_pax": str(r.budget_per_pax) if r.budget_per_pax is not None else None,
        "currency": r.currency, "brief": r.brief, "analysis": r.analysis,
    }


def _comp_dict(c: ProgramComponent) -> dict:
    return {
        "id": c.id, "day": c.day, "category": c.category, "title": c.title, "source": c.source,
        "product_id": c.product_id, "pax": c.pax,
        "unit_cost": str(c.unit_cost) if c.unit_cost is not None else None,
        "unit_price": str(c.unit_price) if c.unit_price is not None else None,
        "margin": str(c.margin) if c.margin is not None else None,
        "supplier_contract_id": c.supplier_contract_id,
        "booking_reference": c.booking_reference,
    }


def _program_dict(p: Program) -> dict:
    return {
        "id": p.id, "reference": p.reference, "rfp_id": p.rfp_id, "status": p.status,
        "days": p.days, "currency": p.currency, "narrative": p.narrative,
        "cost_total": str(p.cost_total), "price_total": str(p.price_total),
        "margin_total": str(p.margin_total),
        "components": [_comp_dict(c) for c in p.components],
        "blocks": [_block_dict(b) for b in p.blocks],
        "contracts": [_contract_dict(c) for c in p.contracts],
        "participant_count": len(p.participants),
        "tasks": [_task_dict(t) for t in p.tasks],
        "report": _report_dict(p.report) if p.report else None,
    }


def _block_dict(b: GroupBlock) -> dict:
    return {
        "id": b.id, "reference": b.reference, "kind": b.kind, "detail": b.detail,
        "held": b.held, "confirmed": b.confirmed,
    }


def _participant_dict(p: GroupParticipant) -> dict:
    return {
        "id": p.id, "full_name": p.full_name, "role": p.role, "room_type": p.room_type,
        "room_share_with": p.room_share_with, "flight_in": p.flight_in, "flight_out": p.flight_out,
        "dietary": p.dietary, "emergency_contact": p.emergency_contact,
    }


def _contract_dict(c: SupplierContract) -> dict:
    return {
        "id": c.id, "reference": c.reference, "supplier_name": c.supplier_name,
        "category": c.category, "currency": c.currency, "total_cost": str(c.total_cost),
        "deposit_due": str(c.deposit_due), "balance_due": str(c.balance_due), "status": c.status,
    }


def _task_dict(t: OnsiteTask) -> dict:
    return {
        "id": t.id, "day": t.day, "at": t.at, "title": t.title, "category": t.category,
        "owner": t.owner, "status": t.status,
    }


def _report_dict(r: PostTripReport) -> dict:
    return {
        "id": r.id, "reference": r.reference, "summary": r.summary, "budget": r.budget,
        "objectives_result": r.objectives_result,
        "nps": str(r.nps) if r.nps is not None else None, "status": r.status,
    }


def _nf(exc: KeyError) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"not found: {exc}")


# ---- modules --------------------------------------------------------- #
@router.get("/api/modules")
async def modules(_: object = Depends(site_guard)) -> dict:
    return {"modules": SiteService.module_map()}


# ---- clients + RFP -------------------------------------------------- #
@router.post("/api/clients", status_code=status.HTTP_201_CREATED)
async def create_client(
    body: ClientIn, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    c = await svc.create_client(
        name=body.name, account_code=body.account_code, contact_email=body.contact_email
    )
    return {"id": c.id, "name": c.name}


@router.get("/api/rfps")
async def list_rfps(svc: SiteService = Depends(_svc), _: object = Depends(site_guard)) -> dict:
    return {"rfps": [_rfp_dict(r) for r in await svc.list_rfps()]}


@router.post("/api/rfps", status_code=status.HTTP_201_CREATED)
async def create_rfp(
    body: RFPIn, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    r = await svc.create_rfp(
        company_id=body.company_id, title=body.title, objective=body.objective,
        destination=body.destination, country=body.country,
        arrival_date=body.arrival_date, departure_date=body.departure_date,
        pax=body.pax, budget_per_pax=body.budget_per_pax, brief=body.brief,
    )
    return _rfp_dict(r)


@router.post("/api/rfps/{rfp_id}/design", status_code=status.HTTP_201_CREATED)
async def design_program(
    rfp_id: str,
    days: int = Query(3, ge=1, le=10),
    svc: SiteService = Depends(_svc),
    _: object = Depends(site_guard),
) -> dict:
    try:
        p = await svc.design_program(rfp_id=rfp_id, days=days)
    except KeyError as exc:
        raise _nf(exc) from exc
    return _program_dict(p)


# ---- program ------------------------------------------------------- #
@router.get("/api/programs/{program_id}")
async def get_program(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return _program_dict(await svc.get_program(program_id))
    except KeyError as exc:
        raise _nf(exc) from exc


@router.post("/api/programs/{program_id}/components", status_code=status.HTTP_201_CREATED)
async def add_component(
    program_id: str, body: ComponentIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        c = await svc.add_component(
            program_id=program_id, day=body.day, category=body.category, title=body.title,
            unit_cost=body.unit_cost, unit_price=body.unit_price, pax=body.pax,
        )
    except KeyError as exc:
        raise _nf(exc) from exc
    return _comp_dict(c)


@router.post("/api/components/{component_id}/cost")
async def set_component_cost(
    component_id: str, body: ComponentCostIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        c = await svc.set_component_cost(
            component_id=component_id, unit_cost=body.unit_cost, unit_price=body.unit_price
        )
    except KeyError as exc:
        raise _nf(exc) from exc
    return _comp_dict(c)


@router.delete("/api/components/{component_id}")
async def remove_component(
    component_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        await svc.remove_component(component_id=component_id)
    except KeyError as exc:
        raise _nf(exc) from exc
    return {"deleted": component_id}


# ---- group block / participants ---------------------------------- #
@router.post("/api/programs/{program_id}/blocks", status_code=status.HTTP_201_CREATED)
async def set_block(
    program_id: str, body: BlockIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        b = await svc.set_group_block(
            program_id=program_id, kind=body.kind, detail=body.detail, held=body.held
        )
    except KeyError as exc:
        raise _nf(exc) from exc
    return _block_dict(b)


@router.post("/api/blocks/{block_id}/confirm")
async def confirm_block(
    block_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return _block_dict(await svc.confirm_block(block_id=block_id))
    except KeyError as exc:
        raise _nf(exc) from exc


@router.post("/api/programs/{program_id}/participants", status_code=status.HTTP_201_CREATED)
async def import_participants(
    program_id: str, body: ParticipantsIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        return await svc.import_participants(program_id=program_id, rows=body.rows)
    except KeyError as exc:
        raise _nf(exc) from exc


@router.post("/api/participants/{participant_id}/room")
async def assign_room(
    participant_id: str, body: RoomIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        return _participant_dict(
            await svc.assign_room(
                participant_id=participant_id, room_type=body.room_type, share_with=body.share_with
            )
        )
    except KeyError as exc:
        raise _nf(exc) from exc


@router.get("/api/programs/{program_id}/participants")
async def list_participants(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    rows = await svc.list_participants(program_id=program_id)
    return {"participants": [_participant_dict(p) for p in rows]}


@router.get("/api/programs/{program_id}/rooming-list")
async def rooming_list(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    return await svc.rooming_list(program_id=program_id)


@router.get("/api/programs/{program_id}/flight-manifest")
async def flight_manifest(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    return {"manifest": await svc.flight_manifest(program_id=program_id)}


# ---- supplier contracts ---------------------------------------- #
@router.post("/api/programs/{program_id}/contracts", status_code=status.HTTP_201_CREATED)
async def build_contracts(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        made = await svc.build_supplier_contracts(program_id=program_id)
    except KeyError as exc:
        raise _nf(exc) from exc
    return {"contracts": [_contract_dict(c) for c in made]}


@router.post("/api/contracts/{contract_id}/step")
async def step_contract(
    contract_id: str, body: ContractStepIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        return _contract_dict(await svc.advance_contract(contract_id=contract_id, to=body.to))
    except KeyError as exc:
        raise _nf(exc) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


# ---- contract + group booking -------------------------------- #
@router.post("/api/programs/{program_id}/confirm")
async def contract_program(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return await svc.contract_program(program_id=program_id)
    except KeyError as exc:
        raise _nf(exc) from exc


# ---- on-site ------------------------------------------------- #
@router.post("/api/programs/{program_id}/start")
async def start_operation(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        await svc.start_operation(program_id=program_id)
        return _program_dict(await svc.get_program(program_id))
    except KeyError as exc:
        raise _nf(exc) from exc


@router.post("/api/programs/{program_id}/tasks", status_code=status.HTTP_201_CREATED)
async def add_task(
    program_id: str, body: TaskIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        t = await svc.add_task(
            program_id=program_id, day=body.day, title=body.title,
            category=body.category, at=body.at, owner=body.owner,
        )
    except KeyError as exc:
        raise _nf(exc) from exc
    return _task_dict(t)


@router.post("/api/tasks/{task_id}/advance")
async def advance_task(
    task_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return _task_dict(await svc.advance_task(task_id=task_id))
    except KeyError as exc:
        raise _nf(exc) from exc


@router.get("/api/programs/{program_id}/tasks")
async def list_tasks(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    return {"tasks": [_task_dict(t) for t in await svc.list_tasks(program_id=program_id)]}


# ---- budget + post-trip ------------------------------------ #
@router.get("/api/programs/{program_id}/budget")
async def program_budget(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return await svc.program_budget(program_id=program_id)
    except KeyError as exc:
        raise _nf(exc) from exc


@router.post("/api/programs/{program_id}/close")
async def close_program(
    program_id: str, body: CloseIn,
    svc: SiteService = Depends(_svc), _: object = Depends(site_guard),
) -> dict:
    try:
        r = await svc.close_program(
            program_id=program_id, summary=body.summary, nps=body.nps,
            objectives_result=body.objectives_result,
        )
    except KeyError as exc:
        raise _nf(exc) from exc
    return _report_dict(r)


@router.post("/api/programs/{program_id}/report/finalize")
async def finalize_report(
    program_id: str, svc: SiteService = Depends(_svc), _: object = Depends(site_guard)
) -> dict:
    try:
        return _report_dict(await svc.finalize_report(program_id=program_id))
    except KeyError as exc:
        raise _nf(exc) from exc
