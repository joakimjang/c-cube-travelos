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
from backend.business.ops import OpsService
from backend.business.service import BusinessService
from backend.core.config import settings
from backend.pricing.service import PricingService
from backend.suppliers.registry import SupplierRegistry
from database.models import (
    ChangeRequest,
    Company,
    Document,
    Inquiry,
    InsuranceEnrolment,
    LedgerEntry,
    MessageTemplate,
    Quote,
)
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


def _ops(session: AsyncSession = Depends(get_session)) -> OpsService:
    return OpsService(session=session)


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


class ChangeOpenIn(BaseModel):
    kind: str = Field(description="DATE | PAX | PRODUCT | OTHER")
    detail: str | None = None
    quote_item_id: str | None = None


class ChangePriceIn(BaseModel):
    price_delta: float = Field(description="+ charge / - refund, in the quote currency")


class ChangeResolveIn(BaseModel):
    approve: bool
    note: str | None = None


class InquiryIn(BaseModel):
    subject: str
    body: str
    request_id: str | None = None


class AnswerIn(BaseModel):
    answer: str


class DocumentIn(BaseModel):
    kind: str = Field(description="INVOICE | ITINERARY | VOUCHER")


class SendIn(BaseModel):
    channel: str = "EMAIL"


class InsuranceIn(BaseModel):
    travellers: list[str] = Field(min_length=1)
    plan: str = "STANDARD"


class TemplateIn(BaseModel):
    code: str
    channel: str = "EMAIL"
    body: str
    subject: str | None = None
    company_id: str | None = None
    enabled: bool = True


class TemplateRenderIn(BaseModel):
    code: str
    context: dict = Field(default_factory=dict)
    company_id: str | None = None


class WhiteLabelIn(BaseModel):
    config: dict


class CompanyImportIn(BaseModel):
    rows: list[dict] = Field(min_length=1)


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
        "white_label": c.white_label,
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
                "id": it.id,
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


# --------------------------------------------------------------------------- #
# Ops / back-office — ShareValue Smart BM module groups
# --------------------------------------------------------------------------- #
def _cr_dict(c: ChangeRequest) -> dict:
    return {
        "id": c.id, "reference": c.reference, "proposal_id": c.proposal_id,
        "quote_item_id": c.quote_item_id, "kind": c.kind, "status": c.status,
        "detail": c.detail, "price_delta": str(c.price_delta), "currency": c.currency,
        "resolution_note": c.resolution_note,
    }


def _inq_dict(i: Inquiry) -> dict:
    return {
        "id": i.id, "reference": i.reference, "company_id": i.company_id,
        "request_id": i.request_id, "subject": i.subject, "body": i.body,
        "status": i.status, "answer": i.answer,
        "answered_at": i.answered_at.isoformat() if i.answered_at else None,
    }


def _ldg_dict(e: LedgerEntry) -> dict:
    return {
        "id": e.id, "reference": e.reference, "company_id": e.company_id,
        "proposal_id": e.proposal_id, "kind": e.kind, "direction": e.direction,
        "amount": str(e.amount), "currency": e.currency, "method": e.method,
        "status": e.status, "memo": e.memo,
        "settled_at": e.settled_at.isoformat() if e.settled_at else None,
    }


def _doc_dict(d: Document) -> dict:
    return {
        "id": d.id, "reference": d.reference, "proposal_id": d.proposal_id,
        "kind": d.kind, "status": d.status, "channel": d.channel, "payload": d.payload,
        "sent_at": d.sent_at.isoformat() if d.sent_at else None,
    }


def _ins_dict(r: InsuranceEnrolment) -> dict:
    return {
        "id": r.id, "reference": r.reference, "traveller_name": r.traveller_name,
        "plan": r.plan, "premium": str(r.premium), "currency": r.currency,
        "policy_no": r.policy_no, "status": r.status,
    }


def _tpl_dict(t: MessageTemplate) -> dict:
    return {
        "id": t.id, "code": t.code, "channel": t.channel, "subject": t.subject,
        "body": t.body, "enabled": t.enabled, "company_id": t.company_id,
    }


def _not_found(exc: KeyError) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"not found: {exc}")


# ---- 변경요청 관리 -------------------------------------------------------- #
@router.post("/api/proposals/{proposal_id}/changes", status_code=status.HTTP_201_CREATED)
async def open_change(
    proposal_id: str, body: ChangeOpenIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        cr = await ops.open_change_request(
            proposal_id=proposal_id, kind=body.kind, detail=body.detail,
            quote_item_id=body.quote_item_id,
        )
    except KeyError as exc:
        raise _not_found(exc) from exc
    return _cr_dict(cr)


@router.post("/api/changes/{change_id}/price")
async def price_change(
    change_id: str, body: ChangePriceIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        cr = await ops.price_change_request(change_id=change_id, price_delta=str(body.price_delta))
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _cr_dict(cr)


@router.post("/api/changes/{change_id}/resolve")
async def resolve_change(
    change_id: str, body: ChangeResolveIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        cr = await ops.resolve_change_request(
            change_id=change_id, approve=body.approve, note=body.note
        )
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return _cr_dict(cr)


@router.get("/api/proposals/{proposal_id}/changes")
async def list_changes(
    proposal_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    rows = await ops.list_change_requests(proposal_id=proposal_id)
    return {"change_requests": [_cr_dict(c) for c in rows]}


# ---- 고객문의 및 답변 --------------------------------------------------- #
@router.post("/api/companies/{company_id}/inquiries", status_code=status.HTTP_201_CREATED)
async def create_inquiry(
    company_id: str, body: InquiryIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    inq = await ops.create_inquiry(
        company_id=company_id, subject=body.subject, body=body.body, request_id=body.request_id
    )
    return _inq_dict(inq)


@router.post("/api/inquiries/{inquiry_id}/answer")
async def answer_inquiry(
    inquiry_id: str, body: AnswerIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        inq = await ops.answer_inquiry(inquiry_id=inquiry_id, answer=body.answer)
    except KeyError as exc:
        raise _not_found(exc) from exc
    return _inq_dict(inq)


@router.post("/api/inquiries/{inquiry_id}/close")
async def close_inquiry(
    inquiry_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    try:
        inq = await ops.close_inquiry(inquiry_id=inquiry_id)
    except KeyError as exc:
        raise _not_found(exc) from exc
    return _inq_dict(inq)


@router.get("/api/inquiries")
async def list_inquiries(
    company_id: str | None = Query(None), status_: str | None = Query(None, alias="status"),
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    rows = await ops.list_inquiries(company_id=company_id, status=status_)
    return {"inquiries": [_inq_dict(i) for i in rows]}


# ---- PG 결제·입출금 / 미수 / 지급 커미션 / 정산서 --------------------- #
@router.get("/api/proposals/{proposal_id}/ledger")
async def proposal_ledger(
    proposal_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return {"ledger": [_ldg_dict(e) for e in await ops.ledger(proposal_id=proposal_id)]}


@router.post("/api/ledger/{entry_id}/settle")
async def settle_ledger_entry(
    entry_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    try:
        return _ldg_dict(await ops.settle_entry(entry_id=entry_id))
    except KeyError as exc:
        raise _not_found(exc) from exc


@router.get("/api/companies/{company_id}/receivables")
async def company_receivables(
    company_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return await ops.receivables(company_id=company_id)


@router.get("/api/companies/{company_id}/payables")
async def company_payables(
    company_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return await ops.payables(company_id=company_id)


@router.get("/api/companies/{company_id}/statement")
async def company_statement(
    company_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    try:
        return await ops.settlement_statement(company_id=company_id)
    except KeyError as exc:
        raise _not_found(exc) from exc


# ---- 인보이스·일정표 발송 --------------------------------------------- #
@router.post("/api/proposals/{proposal_id}/documents", status_code=status.HTTP_201_CREATED)
async def generate_document(
    proposal_id: str, body: DocumentIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        doc = await ops.generate_document(proposal_id=proposal_id, kind=body.kind)
    except KeyError as exc:
        raise _not_found(exc) from exc
    return _doc_dict(doc)


@router.post("/api/documents/{document_id}/send")
async def send_document(
    document_id: str, body: SendIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        return _doc_dict(await ops.send_document(document_id=document_id, channel=body.channel))
    except KeyError as exc:
        raise _not_found(exc) from exc


@router.get("/api/proposals/{proposal_id}/documents")
async def list_documents(
    proposal_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return {"documents": [_doc_dict(d) for d in await ops.list_documents(proposal_id=proposal_id)]}


# ---- 여행자 보험 가입 관리 ------------------------------------------- #
@router.post("/api/proposals/{proposal_id}/insurance", status_code=status.HTTP_201_CREATED)
async def enrol_insurance(
    proposal_id: str, body: InsuranceIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        rows = await ops.enrol_insurance(
            proposal_id=proposal_id, travellers=body.travellers, plan=body.plan
        )
    except KeyError as exc:
        raise _not_found(exc) from exc
    return {"enrolments": [_ins_dict(r) for r in rows]}


@router.post("/api/proposals/{proposal_id}/insurance/issue")
async def issue_insurance(
    proposal_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    rows = await ops.issue_policies(proposal_id=proposal_id)
    return {"enrolments": [_ins_dict(r) for r in rows]}


@router.get("/api/proposals/{proposal_id}/insurance")
async def list_insurance(
    proposal_id: str, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return {"enrolments": [_ins_dict(r) for r in await ops.list_insurance(proposal_id=proposal_id)]}


# ---- 카카오 알림톡 / 이메일 템플릿 --------------------------------- #
@router.get("/api/templates")
async def list_templates(
    company_id: str | None = Query(None),
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    return {"templates": [_tpl_dict(t) for t in await ops.list_templates(company_id=company_id)]}


@router.post("/api/templates", status_code=status.HTTP_201_CREATED)
async def upsert_template(
    body: TemplateIn, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    tpl = await ops.upsert_template(
        code=body.code, channel=body.channel, body=body.body, subject=body.subject,
        company_id=body.company_id, enabled=body.enabled,
    )
    return _tpl_dict(tpl)


@router.post("/api/templates/render")
async def render_template(
    body: TemplateRenderIn, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    try:
        return await ops.render_template(
            code=body.code, context=body.context, company_id=body.company_id
        )
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"no template '{exc}'") from exc


# ---- 홈페이지 관리 / bulk import ----------------------------------- #
@router.put("/api/companies/{company_id}/white-label")
async def set_white_label(
    company_id: str, body: WhiteLabelIn,
    ops: OpsService = Depends(_ops), _: object = Depends(business_guard),
) -> dict:
    try:
        c = await ops.set_white_label(company_id=company_id, config=body.config)
    except KeyError as exc:
        raise _not_found(exc) from exc
    return {"id": c.id, "white_label": c.white_label}


@router.post("/api/companies/import")
async def import_companies(
    body: CompanyImportIn, ops: OpsService = Depends(_ops), _: object = Depends(business_guard)
) -> dict:
    return await ops.import_companies(body.rows)
