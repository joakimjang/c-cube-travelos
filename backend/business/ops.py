"""OpsService — C-Cube Business back-office, mirroring the ShareValue Smart BM
module groups (docs/supplier-analysis/sharevalue.md).

Everything here runs on the data the workflow already produces (Quote / Proposal
/ Booking). No live supplier calls: 결제(PG), BSP 발권/환불, 전세기 air still
need real integrations and stay out. What this covers:

  * 변경요청 관리   — ChangeRequest (open → price → approve/reject)
  * 고객문의 및 답변 — Inquiry (open → answer → close)
  * PG 결제·입출금 / 미수 / 지급 커미션 — LedgerEntry + receivables/payables
  * 정산서            — settlement_statement()
  * 인보이스·일정표 발송 — Document (generate → send)
  * 여행자 보험 가입 관리 — InsuranceEnrolment (scaffold policies)
  * 카카오 알림톡 / 이메일 템플릿 — MessageTemplate (config + render)
  * 홈페이지 관리     — Company.white_label config
  * 기존 고객/거래처   — bulk company import
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.logging import get_logger
from database.models import (
    Booking,
    ChangeRequest,
    Company,
    Document,
    Inquiry,
    InsuranceEnrolment,
    LedgerEntry,
    MessageTemplate,
    Proposal,
    Quote,
    QuoteItem,
    TravelRequest,
)

log = get_logger("business.ops")

_CENTS = Decimal("0.01")
_DEPOSIT_PCT = Decimal("0.25")  # matches the Companion deposit default (synthesis C1)

_INSURANCE_PREMIUM = {
    "STANDARD": Decimal("15.00"),
    "PLUS": Decimal("30.00"),
    "PREMIUM": Decimal("55.00"),
}

_DEFAULT_TEMPLATES = [
    ("quote_ready", "EMAIL", "견적 {quote_ref} 준비 완료",
     "안녕하세요 {company}님,\n요청하신 {destination} 견적이 준비되었습니다. "
     "총액 {currency} {customer_total} 입니다."),
    ("proposal_sent", "EMAIL", "제안서 {proposal_ref}",
     "{company}님께 제안서 {proposal_ref}를 보내드립니다. 검토 후 승인 부탁드립니다."),
    ("booking_confirmed", "KAKAO_ALIMTALK", None,
     "[{company}] 예약이 확정되었습니다. 확인번호: {booking_refs}"),
    ("change_priced", "EMAIL", "변경요청 {change_ref} 금액 안내",
     "변경요청 {change_ref}의 추가/환불 금액은 {currency} {price_delta} 입니다."),
]


def _ref(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(4).upper()}"


def _q(v: Decimal) -> Decimal:
    return v.quantize(_CENTS, rounding=ROUND_HALF_UP)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class OpsService:
    session: AsyncSession

    # ---- helpers ------------------------------------------------------ #
    async def _proposal(self, proposal_id: str) -> Proposal:
        p = await self.session.get(Proposal, proposal_id) or await self.session.scalar(
            select(Proposal).where(Proposal.reference == proposal_id)
        )
        if p is None:
            raise KeyError(proposal_id)
        return p

    async def _pid(self, proposal_id: str) -> str:
        """Accept a proposal UUID *or* its PRP- reference, return the UUID."""
        return (await self._proposal(proposal_id)).id

    async def _quote_for_proposal(self, proposal: Proposal) -> Quote:
        quote = await self.session.get(Quote, proposal.quote_id)
        if quote is None:  # pragma: no cover - FK guarantees this
            raise KeyError(proposal.quote_id)
        return quote

    async def _company_for_proposal(self, proposal: Proposal) -> Company:
        quote = await self._quote_for_proposal(proposal)
        req = await self.session.get(TravelRequest, quote.request_id)
        company = await self.session.get(Company, req.company_id) if req else None
        if company is None:  # pragma: no cover
            raise KeyError("company")
        return company

    # ================================================================= #
    # 변경요청 관리 — ChangeRequest
    # ================================================================= #
    async def open_change_request(
        self, *, proposal_id: str, kind: str, detail: str | None = None,
        quote_item_id: str | None = None,
    ) -> ChangeRequest:
        proposal = await self._proposal(proposal_id)
        cr = ChangeRequest(
            proposal_id=proposal.id,
            quote_item_id=quote_item_id,
            reference=_ref("CHG"),
            kind=kind.upper(),
            status="REQUESTED",
            detail=detail,
        )
        self.session.add(cr)
        await self.session.flush()
        return cr

    async def price_change_request(self, *, change_id: str, price_delta: Decimal | str) -> ChangeRequest:
        cr = await self._get_change(change_id)
        if cr.status not in ("REQUESTED", "PRICED"):
            raise ValueError(f"cannot price a change request in {cr.status}")
        cr.price_delta = _q(Decimal(str(price_delta)))
        cr.status = "PRICED"
        cr.priced_at = _now()
        await self.session.flush()
        return cr

    async def resolve_change_request(
        self, *, change_id: str, approve: bool, note: str | None = None
    ) -> ChangeRequest:
        cr = await self._get_change(change_id)
        if cr.status != "PRICED":
            raise ValueError("change request must be PRICED before it is resolved")
        cr.resolution_note = note
        cr.resolved_at = _now()
        if not approve:
            cr.status = "REJECTED"
            await self.session.flush()
            return cr

        cr.status = "APPLIED"
        proposal = await self._proposal(cr.proposal_id)
        quote = await self._quote_for_proposal(proposal)
        delta = cr.price_delta
        quote.customer_total = _q(Decimal(quote.customer_total) + delta)
        quote.margin_total = _q(Decimal(quote.margin_total) + delta)
        # money side: a positive delta is a balance receivable, a negative one a refund
        if delta != 0:
            await self.post_entry(
                company_id=(await self._company_for_proposal(proposal)).id,
                proposal_id=proposal.id,
                kind="BALANCE" if delta > 0 else "REFUND",
                direction="IN" if delta > 0 else "OUT",
                amount=abs(delta),
                status="PENDING",
                memo=f"change {cr.reference}",
            )
        await self.session.flush()
        return cr

    async def _get_change(self, change_id: str) -> ChangeRequest:
        cr = await self.session.get(ChangeRequest, change_id) or await self.session.scalar(
            select(ChangeRequest).where(ChangeRequest.reference == change_id)
        )
        if cr is None:
            raise KeyError(change_id)
        return cr

    async def list_change_requests(
        self, *, proposal_id: str | None = None, status: str | None = None
    ) -> list[ChangeRequest]:
        q = select(ChangeRequest).order_by(ChangeRequest.created_at.desc())
        if proposal_id:
            q = q.where(ChangeRequest.proposal_id == await self._pid(proposal_id))
        if status:
            q = q.where(ChangeRequest.status == status)
        return list((await self.session.scalars(q)).all())

    # ================================================================= #
    # 고객문의 및 답변 — Inquiry
    # ================================================================= #
    async def create_inquiry(
        self, *, company_id: str, subject: str, body: str, request_id: str | None = None
    ) -> Inquiry:
        inq = Inquiry(
            company_id=company_id, request_id=request_id, reference=_ref("INQ"),
            subject=subject, body=body, status="OPEN",
        )
        self.session.add(inq)
        await self.session.flush()
        return inq

    async def answer_inquiry(self, *, inquiry_id: str, answer: str) -> Inquiry:
        inq = await self._get_inquiry(inquiry_id)
        inq.answer = answer
        inq.answered_at = _now()
        inq.status = "ANSWERED"
        await self.session.flush()
        return inq

    async def close_inquiry(self, *, inquiry_id: str) -> Inquiry:
        inq = await self._get_inquiry(inquiry_id)
        inq.status = "CLOSED"
        await self.session.flush()
        return inq

    async def _get_inquiry(self, inquiry_id: str) -> Inquiry:
        inq = await self.session.get(Inquiry, inquiry_id) or await self.session.scalar(
            select(Inquiry).where(Inquiry.reference == inquiry_id)
        )
        if inq is None:
            raise KeyError(inquiry_id)
        return inq

    async def list_inquiries(
        self, *, company_id: str | None = None, status: str | None = None
    ) -> list[Inquiry]:
        q = select(Inquiry).order_by(Inquiry.created_at.desc())
        if company_id:
            q = q.where(Inquiry.company_id == company_id)
        if status:
            q = q.where(Inquiry.status == status)
        return list((await self.session.scalars(q)).all())

    # ================================================================= #
    # PG 결제·입출금 / 미수 / 지급 커미션 — LedgerEntry
    # ================================================================= #
    async def post_entry(
        self, *, company_id: str, kind: str, direction: str, amount: Decimal | str,
        proposal_id: str | None = None, method: str = "PG_CARD",
        status: str = "COMPLETED", memo: str | None = None,
    ) -> LedgerEntry:
        entry = LedgerEntry(
            company_id=company_id, proposal_id=proposal_id, reference=_ref("LDG"),
            kind=kind.upper(), direction=direction.upper(), amount=_q(Decimal(str(amount))),
            method=method, status=status.upper(), memo=memo,
            settled_at=_now() if status.upper() == "COMPLETED" else None,
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def settle_entry(self, *, entry_id: str) -> LedgerEntry:
        entry = await self.session.get(LedgerEntry, entry_id) or await self.session.scalar(
            select(LedgerEntry).where(LedgerEntry.reference == entry_id)
        )
        if entry is None:
            raise KeyError(entry_id)
        entry.status = "COMPLETED"
        entry.settled_at = _now()
        await self.session.flush()
        return entry

    async def bill_proposal(self, *, proposal_id: str) -> list[LedgerEntry]:
        """On approval: raise the receivable schedule (deposit + balance) and the
        supplier payable, plus any introducer commission this account carries."""
        proposal = await self._proposal(proposal_id)
        quote = await self._quote_for_proposal(proposal)
        company = await self._company_for_proposal(proposal)
        if await self.session.scalar(
            select(func.count(LedgerEntry.id)).where(LedgerEntry.proposal_id == proposal.id)
        ):
            return await self.ledger(proposal_id=proposal.id)

        customer = Decimal(quote.customer_total)
        supplier = Decimal(quote.supplier_total)
        margin = Decimal(quote.margin_total)
        deposit = _q(customer * _DEPOSIT_PCT)
        entries = [
            await self.post_entry(
                company_id=company.id, proposal_id=proposal.id, kind="DEPOSIT",
                direction="IN", amount=deposit, status="PENDING", memo="deposit 25%",
            ),
            await self.post_entry(
                company_id=company.id, proposal_id=proposal.id, kind="BALANCE",
                direction="IN", amount=_q(customer - deposit), status="PENDING", memo="balance",
            ),
            await self.post_entry(
                company_id=company.id, proposal_id=proposal.id, kind="SUPPLIER_PAYMENT",
                direction="OUT", amount=supplier, status="PENDING", method="BANK_TRANSFER",
                memo="supplier net",
            ),
        ]
        pct = (company.commercial_terms or {}).get("introducer_commission_pct")
        if pct:
            entries.append(
                await self.post_entry(
                    company_id=company.id, proposal_id=proposal.id, kind="COMMISSION",
                    direction="OUT", amount=_q(margin * Decimal(str(pct)) / 100),
                    status="PENDING", method="BANK_TRANSFER", memo="introducer commission",
                )
            )
        return entries

    async def ledger(
        self, *, company_id: str | None = None, proposal_id: str | None = None
    ) -> list[LedgerEntry]:
        q = select(LedgerEntry).order_by(LedgerEntry.created_at.desc())
        if company_id:
            q = q.where(LedgerEntry.company_id == company_id)
        if proposal_id:
            q = q.where(LedgerEntry.proposal_id == await self._pid(proposal_id))
        return list((await self.session.scalars(q)).all())

    async def _sum(self, *where) -> Decimal:
        total = await self.session.scalar(
            select(func.coalesce(func.sum(LedgerEntry.amount), 0)).where(*where)
        )
        return _q(Decimal(str(total or 0)))

    async def receivables(self, *, company_id: str | None = None) -> dict:
        base = [LedgerEntry.direction == "IN", LedgerEntry.status == "PENDING"]
        if company_id:
            base.append(LedgerEntry.company_id == company_id)
        return {
            "outstanding": str(await self._sum(*base)),
            "received": str(
                await self._sum(
                    LedgerEntry.direction == "IN", LedgerEntry.status == "COMPLETED",
                    *([LedgerEntry.company_id == company_id] if company_id else []),
                )
            ),
        }

    async def payables(self, *, company_id: str | None = None) -> dict:
        scope = [LedgerEntry.company_id == company_id] if company_id else []
        supplier = await self._sum(
            LedgerEntry.direction == "OUT", LedgerEntry.status == "PENDING",
            LedgerEntry.kind.in_(("SUPPLIER_PAYMENT", "REFUND")), *scope,
        )
        commission = await self._sum(
            LedgerEntry.direction == "OUT", LedgerEntry.status == "PENDING",
            LedgerEntry.kind == "COMMISSION", *scope,
        )
        return {
            "supplier_payable": str(supplier),
            "commission_payable": str(commission),
            "total": str(_q(supplier + commission)),
        }

    # ================================================================= #
    # 정산서 — settlement statement
    # ================================================================= #
    async def settlement_statement(self, *, company_id: str) -> dict:
        company = await self.session.get(Company, company_id)
        if company is None:
            raise KeyError(company_id)
        totals = (
            await self.session.execute(
                select(
                    func.count(Quote.id),
                    func.coalesce(func.sum(Quote.supplier_total), 0),
                    func.coalesce(func.sum(Quote.customer_total), 0),
                    func.coalesce(func.sum(Quote.margin_total), 0),
                )
                .join(TravelRequest, TravelRequest.id == Quote.request_id)
                .where(TravelRequest.company_id == company_id)
            )
        ).one()
        n_quotes, supplier_t, customer_t, margin_t = totals
        recv = await self.receivables(company_id=company_id)
        pay = await self.payables(company_id=company_id)
        net = _q(
            Decimal(recv["received"]) - Decimal(pay["supplier_payable"])
            - Decimal(pay["commission_payable"])
        )
        return {
            "company": {"id": company.id, "name": company.name, "account_code": company.account_code},
            "issued_at": _now().isoformat(),
            "quotes": int(n_quotes),
            "supplier_total": str(_q(Decimal(str(supplier_t)))),
            "customer_total": str(_q(Decimal(str(customer_t)))),
            "margin_total": str(_q(Decimal(str(margin_t)))),
            "receivable": recv,
            "payable": pay,
            "net_position": str(net),
        }

    # ================================================================= #
    # 인보이스·일정표 발송 — Document
    # ================================================================= #
    async def generate_document(self, *, proposal_id: str, kind: str) -> Document:
        proposal = await self._proposal(proposal_id)
        quote = await self._quote_for_proposal(proposal)
        company = await self._company_for_proposal(proposal)
        items = list(
            (
                await self.session.scalars(
                    select(QuoteItem).where(QuoteItem.quote_id == quote.id).order_by(QuoteItem.day)
                )
            ).all()
        )
        kind = kind.upper()
        payload = self._render_document(kind, company, quote, proposal, items)
        doc = Document(
            proposal_id=proposal.id, reference=_ref("DOC"), kind=kind,
            status="DRAFT", payload=payload,
        )
        self.session.add(doc)
        await self.session.flush()
        return doc

    @staticmethod
    def _render_document(
        kind: str, company: Company, quote: Quote, proposal: Proposal, items: list[QuoteItem]
    ) -> dict:
        if kind == "INVOICE":
            return {
                "bill_to": company.name,
                "reference": proposal.reference,
                "currency": quote.currency,
                "lines": [
                    {
                        "day": it.day, "title": it.title, "quantity": it.quantity,
                        "unit_price": str(
                            (it.customer_price / it.quantity)
                            if it.customer_price and it.quantity else it.customer_price or 0
                        ),
                        "amount": str(it.customer_price or 0),
                    }
                    for it in items
                ],
                "total": str(quote.customer_total),
            }
        if kind == "ITINERARY":
            days: dict[int, list[str]] = {}
            for it in items:
                days.setdefault(it.day, []).append(f"{it.title} ({it.source})")
            return {
                "title": f"{company.name} — {quote.reference}",
                "days": [{"day": d, "items": days[d]} for d in sorted(days)],
                "notes": proposal.narrative,
            }
        # VOUCHER
        return {
            "reference": proposal.reference,
            "vouchers": [
                {"title": it.title, "booking_reference": it.booking_reference}
                for it in items if it.booking_reference
            ],
        }

    async def send_document(self, *, document_id: str, channel: str = "EMAIL") -> Document:
        doc = await self.session.get(Document, document_id) or await self.session.scalar(
            select(Document).where(Document.reference == document_id)
        )
        if doc is None:
            raise KeyError(document_id)
        doc.status = "SENT"
        doc.channel = channel.upper()
        doc.sent_at = _now()
        await self.session.flush()
        return doc

    async def list_documents(self, *, proposal_id: str) -> list[Document]:
        return list(
            (
                await self.session.scalars(
                    select(Document)
                    .where(Document.proposal_id == await self._pid(proposal_id))
                    .order_by(Document.created_at.desc())
                )
            ).all()
        )

    # ================================================================= #
    # 여행자 보험 가입 관리 — InsuranceEnrolment (scaffold)
    # ================================================================= #
    async def enrol_insurance(
        self, *, proposal_id: str, travellers: list[str], plan: str = "STANDARD"
    ) -> list[InsuranceEnrolment]:
        proposal = await self._proposal(proposal_id)
        quote = await self._quote_for_proposal(proposal)
        plan = plan.upper()
        premium = _INSURANCE_PREMIUM.get(plan, _INSURANCE_PREMIUM["STANDARD"])
        rows = []
        for name in travellers:
            row = InsuranceEnrolment(
                proposal_id=proposal.id, reference=_ref("INS"), traveller_name=name,
                plan=plan, premium=premium, currency=quote.currency, status="ENROLLED",
            )
            self.session.add(row)
            rows.append(row)
        await self.session.flush()
        return rows

    async def issue_policies(self, *, proposal_id: str) -> list[InsuranceEnrolment]:
        pid = await self._pid(proposal_id)
        rows = list(
            (
                await self.session.scalars(
                    select(InsuranceEnrolment).where(InsuranceEnrolment.proposal_id == pid)
                )
            ).all()
        )
        for r in rows:
            if r.status == "ENROLLED":
                r.status = "ISSUED"
                r.policy_no = "POL-" + secrets.token_hex(4).upper()
        await self.session.flush()
        return rows

    async def list_insurance(self, *, proposal_id: str) -> list[InsuranceEnrolment]:
        return list(
            (
                await self.session.scalars(
                    select(InsuranceEnrolment)
                    .where(InsuranceEnrolment.proposal_id == await self._pid(proposal_id))
                    .order_by(InsuranceEnrolment.created_at)
                )
            ).all()
        )

    # ================================================================= #
    # 카카오 알림톡 / 이메일 템플릿 — MessageTemplate
    # ================================================================= #
    async def seed_default_templates(self) -> int:
        made = 0
        for code, channel, subject, body in _DEFAULT_TEMPLATES:
            exists = await self.session.scalar(
                select(MessageTemplate).where(
                    MessageTemplate.code == code, MessageTemplate.company_id.is_(None)
                )
            )
            if not exists:
                self.session.add(
                    MessageTemplate(code=code, channel=channel, subject=subject, body=body)
                )
                made += 1
        await self.session.flush()
        return made

    async def upsert_template(
        self, *, code: str, channel: str, body: str, subject: str | None = None,
        company_id: str | None = None, enabled: bool = True,
    ) -> MessageTemplate:
        existing = await self.session.scalar(
            select(MessageTemplate).where(
                MessageTemplate.code == code,
                MessageTemplate.company_id.is_(None) if company_id is None
                else MessageTemplate.company_id == company_id,
            )
        )
        if existing:
            existing.channel, existing.body = channel, body
            existing.subject, existing.enabled = subject, enabled
            await self.session.flush()
            return existing
        tpl = MessageTemplate(
            code=code, channel=channel, subject=subject, body=body,
            company_id=company_id, enabled=enabled,
        )
        self.session.add(tpl)
        await self.session.flush()
        return tpl

    async def list_templates(self, *, company_id: str | None = None) -> list[MessageTemplate]:
        q = select(MessageTemplate).order_by(MessageTemplate.code)
        if company_id:
            q = q.where(
                (MessageTemplate.company_id == company_id) | (MessageTemplate.company_id.is_(None))
            )
        return list((await self.session.scalars(q)).all())

    async def render_template(
        self, *, code: str, context: dict, company_id: str | None = None
    ) -> dict:
        templates = await self.list_templates(company_id=company_id)
        # a company-specific override wins over the global default
        tpl = next((t for t in templates if t.code == code and t.company_id), None) or next(
            (t for t in templates if t.code == code), None
        )
        if tpl is None:
            raise KeyError(code)

        def _fill(text: str | None) -> str | None:
            if not text:
                return text
            for k, v in context.items():
                text = text.replace("{" + k + "}", str(v))
            return text

        return {
            "code": tpl.code,
            "channel": tpl.channel,
            "subject": _fill(tpl.subject),
            "body": _fill(tpl.body),
            "enabled": tpl.enabled,
        }

    # ================================================================= #
    # 홈페이지 관리 — white-label config
    # ================================================================= #
    async def set_white_label(self, *, company_id: str, config: dict) -> Company:
        company = await self.session.get(Company, company_id)
        if company is None:
            raise KeyError(company_id)
        company.white_label = {**(company.white_label or {}), **config}
        await self.session.flush()
        return company

    # ================================================================= #
    # 기존 고객/거래처 — bulk import
    # ================================================================= #
    async def import_companies(self, rows: list[dict]) -> dict:
        created = skipped = 0
        for row in rows:
            name = (row.get("name") or "").strip()
            if not name:
                skipped += 1
                continue
            code = (row.get("account_code") or "").strip() or None
            dup = await self.session.scalar(
                select(Company).where(
                    (Company.name == name)
                    | ((Company.account_code == code) if code else False)
                )
            )
            if dup:
                skipped += 1
                continue
            self.session.add(
                Company(
                    name=name, account_code=code,
                    contact_email=(row.get("contact_email") or None),
                    contact_name=(row.get("contact_name") or None),
                )
            )
            created += 1
        await self.session.flush()
        return {"created": created, "skipped": skipped}

    # ---- booking-side helper used by tests / dashboards -------------- #
    async def bookings_for_proposal(self, proposal_id: str) -> list[Booking]:
        proposal = await self._proposal(proposal_id)
        quote = await self._quote_for_proposal(proposal)
        refs = [
            it.booking_reference
            for it in (
                await self.session.scalars(
                    select(QuoteItem).where(QuoteItem.quote_id == quote.id)
                )
            ).all()
            if it.booking_reference
        ]
        if not refs:
            return []
        return list(
            (await self.session.scalars(select(Booking).where(Booking.reference.in_(refs)))).all()
        )
