"""SiteService — the SITE / DMC workflow, on the shared orchestration layer.

    create_rfp → analyse → design_program (Search + Pricing) → supplier
    contracts → contract_program (Booking + ledger) → on-site tasks →
    post-trip report

Reuses `SearchService`, `PricingService`, `BookingService`, and `OpsService`
(money ledger). Group block / rooming list / flight manifest mirror
ShareValue's 전세기·단체 module (synthesis §C3).
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.booking.service import BookingService, CreateBookingCommand
from backend.core.logging import get_logger
from backend.pricing.service import PricingService
from backend.search.service import SearchService
from backend.suppliers.registry import SupplierRegistry
from database.models import (
    Company,
    GroupBlock,
    GroupParticipant,
    OnsiteTask,
    PostTripReport,
    Program,
    ProgramComponent,
    SiteRFP,
    SupplierContract,
)
from integrations.base.models import ProductType, SearchRequest, SupplierSource

log = get_logger("site")

_CENTS = Decimal("0.01")
_DEPOSIT_PCT = Decimal("0.25")

_OBJECTIVE_WORDS = {
    "INCENTIVE": ["incentive", "reward", "포상", "인센티브"],
    "CONFERENCE": ["conference", "convention", "컨퍼런스", "총회", "seminar"],
    "PRODUCT_LAUNCH": ["launch", "unveil", "런칭", "출시"],
    "KICKOFF": ["kickoff", "kick-off", "킥오프", "sales kickoff"],
}

# canonical product_type -> SITE program category
_CATEGORY_OF = {
    ProductType.HOTEL: "HOTEL",
    ProductType.TRANSFER: "TRANSPORT",
    ProductType.EVENT: "EVENT",
    ProductType.ACTIVITY: "EXPERIENCE",
    ProductType.EXPERIENCE: "EXPERIENCE",
    ProductType.TOUR: "EXPERIENCE",
    ProductType.PACKAGE: "EXPERIENCE",
    ProductType.DMC_SERVICE: "EXPERIENCE",
}

# direct (non-supplier) lines every incentive program carries — cost is filled
# by the operator, never invented (spec §12)
_DIRECT_LINES = [
    ("GUIDE", "전담 가이드 / 통역 (직접 수배)"),
    ("VIP", "VIP 의전 · 공항 패스트트랙"),
    ("DINING", "갈라 디너 (직접 수배)"),
]


def _ref(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(4).upper()}"


def _q(v: Decimal) -> Decimal:
    return v.quantize(_CENTS, rounding=ROUND_HALF_UP)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass
class SiteService:
    session: AsyncSession
    registry: SupplierRegistry
    pricing: PricingService

    # ---- corporate client -------------------------------------------- #
    async def create_client(
        self, *, name: str, account_code: str | None = None, contact_email: str | None = None
    ) -> Company:
        company = Company(name=name, account_code=account_code, contact_email=contact_email)
        self.session.add(company)
        await self.session.flush()
        await self.session.refresh(company, ["requests"])
        return company

    # ---- RFP + analysis -------------------------------------------- #
    async def list_rfps(self) -> list[SiteRFP]:
        return list(
            (await self.session.scalars(select(SiteRFP).order_by(SiteRFP.created_at.desc()))).all()
        )

    async def create_rfp(
        self, *, company_id: str, title: str, objective: str | None,
        destination: str | None, country: str | None,
        arrival_date: date | None, departure_date: date | None,
        pax: int, budget_per_pax: Decimal | float | str | None, brief: str | None,
    ) -> SiteRFP:
        text = f"{title} {brief or ''}"
        rfp = SiteRFP(
            company_id=company_id,
            reference=_ref("RFP"),
            title=title,
            objective=(objective or self._objective(text)).upper(),
            destination=destination, country=country,
            arrival_date=arrival_date, departure_date=departure_date,
            pax=pax,
            budget_per_pax=Decimal(str(budget_per_pax)) if budget_per_pax is not None else None,
            brief=brief,
            status="NEW",
        )
        rfp.analysis = self._analyse(text)
        rfp.status = "ANALYSED"
        self.session.add(rfp)
        await self.session.flush()
        return rfp

    @staticmethod
    def _objective(text: str) -> str:
        low = text.lower()
        for obj, words in _OBJECTIVE_WORDS.items():
            if any(w in low for w in words):
                return obj
        return "INCENTIVE"

    @staticmethod
    def _analyse(text: str) -> dict:
        low = text.lower()
        themes = []
        for theme, words in {
            "culture": ["culture", "museum", "heritage", "문화", "역사"],
            "gala": ["gala", "dinner", "awards", "ceremony", "갈라", "시상"],
            "teambuilding": ["team", "teambuilding", "workshop", "팀빌딩"],
            "luxury": ["luxury", "premium", "5-star", "vip", "럭셔리"],
            "wellness": ["wellness", "spa", "retreat", "웰니스"],
            "adventure": ["adventure", "outdoor", "active", "액티비티"],
        }.items():
            if any(w in low for w in words):
                themes.append(theme)
        return {
            "themes": themes or ["culture", "gala"],
            "notes": "keyword analysis — replace with the AI program designer later",
        }

    # ---- program design ------------------------------------------- #
    async def design_program(self, *, rfp_id: str, days: int = 3) -> Program:
        rfp = await self._rfp(rfp_id)
        rfp.status = "DESIGNING"

        program = Program(
            rfp_id=rfp.id, reference=_ref("PGM"), status="DRAFT",
            days=days, currency=rfp.currency,
            narrative=f"{rfp.title} — {days}일 {rfp.objective.title()} 프로그램 (초안)",
        )
        self.session.add(program)
        await self.session.flush()

        search = SearchService(self.registry)
        result = await search.search(
            SearchRequest(
                destination=rfp.destination or "Istanbul",
                country=rfp.country,
                product_types=[
                    ProductType.HOTEL, ProductType.TRANSFER, ProductType.EVENT,
                    ProductType.ACTIVITY, ProductType.EXPERIENCE, ProductType.TOUR,
                ],
                start_date=rfp.arrival_date,
                travellers=rfp.pax,
                interests=list(rfp.analysis.get("themes", [])),
                limit=40,
            )
        )
        # one product per category per day, cheapest-first within category
        by_cat: dict[str, list] = {}
        for p in result.products:
            cat = _CATEGORY_OF.get(p.product_type, "EXPERIENCE")
            by_cat.setdefault(cat, []).append(p)

        day = 1
        for cat in ("HOTEL", "TRANSPORT", "EXPERIENCE", "EVENT"):
            for p in by_cat.get(cat, [])[: (days if cat == "EXPERIENCE" else 1)]:
                await self._add_priced_component(
                    program, day=day if cat == "EXPERIENCE" else 1, category=cat,
                    product=p, company_id=rfp.company_id, pax=rfp.pax,
                )
                if cat == "EXPERIENCE":
                    day = day % days + 1

        for cat, title in _DIRECT_LINES:
            self.session.add(
                ProgramComponent(
                    program_id=program.id, day=1, category=cat, title=title,
                    source="direct", pax=rfp.pax, commercial={},
                )
            )

        await self.session.flush()
        await self._reprice(program)
        program.status = "COSTED"
        rfp.status = "QUOTED"
        await self.session.flush()
        await self.session.refresh(program, ["components", "blocks", "participants",
                                             "contracts", "tasks", "report"])
        return program

    async def _add_priced_component(
        self, program: Program, *, day: int, category: str, product, company_id: str, pax: int
    ) -> None:
        unit_cost = unit_price = None
        commercial: dict = {}
        try:
            q = await self.pricing.quote(
                source=product.source,
                product_id=product.id,
                product_type=product.product_type,
                travellers=pax,
                channel="site",
                customer_type="corporate",
                corporate_client_id=company_id,
            )
            unit_cost = Decimal(q.breakdown.supplier_price)
            unit_price = Decimal(q.breakdown.customer_price)
            commercial = q.breakdown.as_dict()
        except Exception as exc:  # pragma: no cover - probe guard
            log.warning("site_component_price_failed", product=product.id, error=str(exc))

        self.session.add(
            ProgramComponent(
                program_id=program.id, day=day, category=category, title=product.title,
                source=product.source.value, product_id=product.id,
                product_type=product.product_type.value, pax=pax,
                unit_cost=_q(unit_cost) if unit_cost is not None else None,
                unit_price=_q(unit_price) if unit_price is not None else None,
                margin=_q(unit_price - unit_cost) if unit_price is not None and unit_cost is not None
                else None,
                commercial=commercial,
            )
        )

    async def _reprice(self, program: Program) -> None:
        rows = list(
            (
                await self.session.scalars(
                    select(ProgramComponent).where(ProgramComponent.program_id == program.id)
                )
            ).all()
        )
        cost = price = Decimal("0")
        for c in rows:
            if c.unit_price is None:
                continue
            price += Decimal(c.unit_price) * c.pax
            cost += Decimal(c.unit_cost or 0) * c.pax
        program.cost_total = _q(cost)
        program.price_total = _q(price)
        program.margin_total = _q(price - cost)

    async def reprice_program(self, *, program_id: str) -> Program:
        program = await self._program(program_id)
        await self._reprice(program)
        await self.session.flush()
        return program

    # ---- component edits ----------------------------------------- #
    async def add_component(
        self, *, program_id: str, day: int, category: str, title: str,
        unit_cost: Decimal | float | str | None = None, unit_price: Decimal | float | str | None = None,
        pax: int | None = None,
    ) -> ProgramComponent:
        program = await self._program(program_id)
        rfp = await self.session.get(SiteRFP, program.rfp_id)
        c = ProgramComponent(
            program_id=program.id, day=day, category=category.upper(), title=title,
            source="direct", pax=pax or (rfp.pax if rfp else 1),
            unit_cost=_q(Decimal(str(unit_cost))) if unit_cost is not None else None,
            unit_price=_q(Decimal(str(unit_price))) if unit_price is not None else None,
            commercial={},
        )
        if c.unit_price is not None and c.unit_cost is not None:
            c.margin = _q(Decimal(c.unit_price) - Decimal(c.unit_cost))
        self.session.add(c)
        await self.session.flush()
        await self._reprice(program)
        await self.session.flush()
        return c

    async def set_component_cost(
        self, *, component_id: str, unit_cost: Decimal | float | str, unit_price: Decimal | float | str
    ) -> ProgramComponent:
        c = await self.session.get(ProgramComponent, component_id)
        if c is None:
            raise KeyError(component_id)
        c.unit_cost = _q(Decimal(str(unit_cost)))
        c.unit_price = _q(Decimal(str(unit_price)))
        c.margin = _q(c.unit_price - c.unit_cost)
        program = await self._program(c.program_id)
        await self.session.flush()
        await self._reprice(program)
        await self.session.flush()
        return c

    async def remove_component(self, *, component_id: str) -> None:
        c = await self.session.get(ProgramComponent, component_id)
        if c is None:
            raise KeyError(component_id)
        program_id = c.program_id
        await self.session.delete(c)
        await self.session.flush()
        await self._reprice(await self._program(program_id))
        await self.session.flush()

    # ---- group block / rooming / manifest ---------------------- #
    async def set_group_block(
        self, *, program_id: str, kind: str, detail: dict, held: int = 0
    ) -> GroupBlock:
        program = await self._program(program_id)
        block = GroupBlock(
            program_id=program.id, reference=_ref("BLK"), kind=kind.upper(),
            detail=detail, held=held,
        )
        self.session.add(block)
        await self.session.flush()
        return block

    async def confirm_block(self, *, block_id: str) -> GroupBlock:
        block = await self.session.get(GroupBlock, block_id) or await self.session.scalar(
            select(GroupBlock).where(GroupBlock.reference == block_id)
        )
        if block is None:
            raise KeyError(block_id)
        block.confirmed = True
        await self.session.flush()
        return block

    async def list_blocks(self, *, program_id: str) -> list[GroupBlock]:
        pid = (await self._program(program_id)).id
        return list(
            (await self.session.scalars(
                select(GroupBlock).where(GroupBlock.program_id == pid)
            )).all()
        )

    async def import_participants(self, *, program_id: str, rows: list[dict]) -> dict:
        program = await self._program(program_id)
        made = 0
        for row in rows:
            name = (row.get("full_name") or "").strip()
            if not name:
                continue
            self.session.add(
                GroupParticipant(
                    program_id=program.id, full_name=name,
                    role=(row.get("role") or "DELEGATE").upper(),
                    room_type=row.get("room_type"),
                    room_share_with=row.get("room_share_with"),
                    flight_in=row.get("flight_in"), flight_out=row.get("flight_out"),
                    dietary=row.get("dietary"), passport_name=row.get("passport_name"),
                    emergency_contact=row.get("emergency_contact"), notes=row.get("notes"),
                )
            )
            made += 1
        await self.session.flush()
        return {"imported": made}

    async def assign_room(
        self, *, participant_id: str, room_type: str, share_with: str | None = None
    ) -> GroupParticipant:
        p = await self.session.get(GroupParticipant, participant_id)
        if p is None:
            raise KeyError(participant_id)
        p.room_type = room_type
        p.room_share_with = share_with
        await self.session.flush()
        return p

    async def list_participants(self, *, program_id: str) -> list[GroupParticipant]:
        pid = (await self._program(program_id)).id
        return list(
            (
                await self.session.scalars(
                    select(GroupParticipant)
                    .where(GroupParticipant.program_id == pid)
                    .order_by(GroupParticipant.full_name)
                )
            ).all()
        )

    async def rooming_list(self, *, program_id: str) -> dict:
        parts = await self.list_participants(program_id=program_id)
        rooms: dict[str, list[str]] = {}
        unassigned: list[str] = []
        for p in parts:
            if not p.room_type:
                unassigned.append(p.full_name)
                continue
            rooms.setdefault(p.room_type, []).append(p.full_name)
        return {
            "rooms": [{"type": k, "occupants": v, "count": len(v)} for k, v in sorted(rooms.items())],
            "unassigned": unassigned,
            "pax": len(parts),
        }

    async def flight_manifest(self, *, program_id: str) -> list[dict]:
        parts = await self.list_participants(program_id=program_id)
        return [
            {
                "name": p.passport_name or p.full_name, "role": p.role,
                "flight_in": p.flight_in, "flight_out": p.flight_out,
                "emergency_contact": p.emergency_contact,
            }
            for p in parts
        ]

    # ---- supplier contracts ----------------------------------- #
    async def build_supplier_contracts(self, *, program_id: str) -> list[SupplierContract]:
        program = await self._program(program_id)
        components = list(
            (
                await self.session.scalars(
                    select(ProgramComponent).where(ProgramComponent.program_id == program.id)
                )
            ).all()
        )
        existing = {
            c.supplier_name: c
            for c in (
                await self.session.scalars(
                    select(SupplierContract).where(SupplierContract.program_id == program.id)
                )
            ).all()
        }
        buckets: dict[str, list[ProgramComponent]] = {}
        for c in components:
            if c.unit_cost is None:
                continue
            name = c.source if c.source != "direct" else f"Direct — {c.category}"
            buckets.setdefault(name, []).append(c)

        made: list[SupplierContract] = []
        for name, rows in buckets.items():
            total = _q(sum((Decimal(r.unit_cost or 0) * r.pax for r in rows), Decimal("0")))
            contract = existing.get(name)
            if contract is None:
                contract = SupplierContract(
                    program_id=program.id, reference=_ref("SC"), supplier_name=name,
                    category=rows[0].category, currency=program.currency, status="DRAFT",
                )
                self.session.add(contract)
                await self.session.flush()
            contract.total_cost = total
            contract.deposit_due = _q(total * _DEPOSIT_PCT)
            contract.balance_due = _q(total - contract.deposit_due)
            for r in rows:
                r.supplier_contract_id = contract.id
            made.append(contract)
        await self.session.flush()
        return made

    async def advance_contract(self, *, contract_id: str, to: str) -> SupplierContract:
        contract = await self.session.get(SupplierContract, contract_id) or await self.session.scalar(
            select(SupplierContract).where(SupplierContract.reference == contract_id)
        )
        if contract is None:
            raise KeyError(contract_id)
        to = to.upper()
        allowed = {"DRAFT": {"SENT"}, "SENT": {"SIGNED"}, "SIGNED": {"PAID"}}
        if to not in allowed.get(contract.status, set()):
            raise ValueError(f"cannot move contract {contract.status} -> {to}")
        contract.status = to
        if to == "SIGNED":
            contract.signed_at = _now()
        if to == "PAID":
            contract.paid_at = _now()
        await self.session.flush()
        return contract

    async def list_contracts(self, *, program_id: str) -> list[SupplierContract]:
        pid = (await self._program(program_id)).id
        return list(
            (await self.session.scalars(
                select(SupplierContract).where(SupplierContract.program_id == pid)
            )).all()
        )

    # ---- contract + group booking ---------------------------- #
    async def contract_program(self, *, program_id: str) -> dict:
        program = await self._program(program_id)
        rfp = await self.session.get(SiteRFP, program.rfp_id)
        program.status = "CONTRACTED"
        program.contract_signed_at = _now()
        if rfp:
            rfp.status = "CONTRACTED"

        booking_svc = BookingService(self.session, self.registry, self.pricing)
        results: list[dict] = []
        components = list(
            (
                await self.session.scalars(
                    select(ProgramComponent).where(ProgramComponent.program_id == program.id)
                )
            ).all()
        )
        for c in components:
            if c.source != SupplierSource.TRAVELSHOP.value or not c.product_id:
                results.append({"component": c.title, "status": "NO_ONLINE_BOOKING"})
                continue
            cmd = CreateBookingCommand(
                source=SupplierSource(c.source),
                product_id=c.product_id,
                product_type=ProductType(c.product_type),
                title=c.title,
                idempotency_key=f"site-{program.reference}-{c.id}",
                travellers=c.pax,
                travel_date=rfp.arrival_date if rfp else None,
                channel="site",
            )
            booking = await booking_svc.create(cmd)
            c.booking_reference = booking.reference
            results.append(
                {"component": c.title, "reference": booking.reference, "status": booking.status}
            )

        # money side — reuse the Business ledger, keyed to the client company
        from backend.business.ops import OpsService

        ops = OpsService(self.session)
        ledger: list = []
        if rfp:
            price = Decimal(program.price_total)
            cost = Decimal(program.cost_total)
            already = await ops.ledger(company_id=rfp.company_id)
            tagged = {e.memo for e in already}
            if f"program {program.reference}" not in tagged:
                deposit = _q(price * _DEPOSIT_PCT)
                ledger = [
                    await ops.post_entry(
                        company_id=rfp.company_id, kind="DEPOSIT", direction="IN",
                        amount=deposit, status="PENDING", memo=f"program {program.reference}",
                    ),
                    await ops.post_entry(
                        company_id=rfp.company_id, kind="BALANCE", direction="IN",
                        amount=_q(price - deposit), status="PENDING",
                        memo=f"program {program.reference}",
                    ),
                    await ops.post_entry(
                        company_id=rfp.company_id, kind="SUPPLIER_PAYMENT", direction="OUT",
                        amount=cost, status="PENDING", method="BANK_TRANSFER",
                        memo=f"program {program.reference}",
                    ),
                ]
        await self.session.flush()
        return {
            "program": program.reference,
            "bookings": results,
            "ledger": [{"kind": e.kind, "direction": e.direction, "amount": str(e.amount)}
                       for e in ledger],
        }

    # ---- on-site operation ---------------------------------- #
    async def add_task(
        self, *, program_id: str, day: int, title: str, category: str = "LOGISTICS",
        at: str | None = None, owner: str | None = None,
    ) -> OnsiteTask:
        program = await self._program(program_id)
        task = OnsiteTask(
            program_id=program.id, day=day, title=title, category=category.upper(),
            at=at, owner=owner, status="TODO",
        )
        self.session.add(task)
        await self.session.flush()
        return task

    async def advance_task(self, *, task_id: str) -> OnsiteTask:
        task = await self.session.get(OnsiteTask, task_id)
        if task is None:
            raise KeyError(task_id)
        task.status = {"TODO": "DOING", "DOING": "DONE", "DONE": "DONE"}[task.status]
        await self.session.flush()
        return task

    async def list_tasks(self, *, program_id: str) -> list[OnsiteTask]:
        pid = (await self._program(program_id)).id
        return list(
            (
                await self.session.scalars(
                    select(OnsiteTask)
                    .where(OnsiteTask.program_id == pid)
                    .order_by(OnsiteTask.day, OnsiteTask.at)
                )
            ).all()
        )

    async def start_operation(self, *, program_id: str) -> Program:
        program = await self._program(program_id)
        rfp = await self.session.get(SiteRFP, program.rfp_id)
        if rfp:
            rfp.status = "OPERATING"
        await self.session.flush()
        return program

    # ---- budget + post-trip report ------------------------- #
    async def program_budget(self, *, program_id: str) -> dict:
        program = await self._program(program_id)
        contracts = await self.list_contracts(program_id=program.id)
        contracted = _q(sum((Decimal(c.total_cost) for c in contracts), Decimal("0")))
        paid = _q(sum((Decimal(c.total_cost) for c in contracts if c.status == "PAID"), Decimal("0")))
        planned_cost = Decimal(program.cost_total)
        return {
            "currency": program.currency,
            "planned_price": str(program.price_total),
            "planned_cost": str(planned_cost),
            "planned_margin": str(program.margin_total),
            "contracted_cost": str(contracted),
            "paid_cost": str(paid),
            "cost_variance": str(_q(contracted - planned_cost)),
        }

    async def close_program(
        self, *, program_id: str, summary: str | None = None, nps: float | None = None,
        objectives_result: dict | None = None,
    ) -> PostTripReport:
        program = await self._program(program_id)
        rfp = await self.session.get(SiteRFP, program.rfp_id)
        budget = await self.program_budget(program_id=program.id)
        existing = await self.session.scalar(
            select(PostTripReport).where(PostTripReport.program_id == program.id)
        )
        if existing:
            existing.summary = summary or existing.summary
            existing.budget = budget
            existing.objectives_result = objectives_result or existing.objectives_result
            existing.nps = Decimal(str(nps)) if nps is not None else existing.nps
            report = existing
        else:
            report = PostTripReport(
                program_id=program.id, reference=_ref("RPT"), summary=summary,
                budget=budget, objectives_result=objectives_result or {},
                nps=Decimal(str(nps)) if nps is not None else None, status="DRAFT",
            )
            self.session.add(report)
        if rfp:
            rfp.status = "CLOSED"
        await self.session.flush()
        return report

    async def finalize_report(self, *, program_id: str) -> PostTripReport:
        program = await self._program(program_id)
        report = await self.session.scalar(
            select(PostTripReport).where(PostTripReport.program_id == program.id)
        )
        if report is None:
            raise KeyError("no report")
        report.status = "FINAL"
        await self.session.flush()
        return report

    # ---- lookups ------------------------------------------- #
    async def _rfp(self, rfp_id: str) -> SiteRFP:
        r = await self.session.get(SiteRFP, rfp_id) or await self.session.scalar(
            select(SiteRFP).where(SiteRFP.reference == rfp_id)
        )
        if r is None:
            raise KeyError(rfp_id)
        return r

    async def _program(self, program_id: str) -> Program:
        p = await self.session.get(Program, program_id) or await self.session.scalar(
            select(Program).where(Program.reference == program_id)
        )
        if p is None:
            raise KeyError(program_id)
        return p

    async def get_program(self, program_id: str) -> Program:
        p = await self._program(program_id)
        await self.session.refresh(
            p, ["components", "blocks", "participants", "contracts", "tasks", "report"]
        )
        return p

    # ---- module map (SITE workflow ↔ ShareValue 전세기·단체) ---- #
    @staticmethod
    def module_map() -> list[dict]:
        rows: list[tuple[str, str, bool, str]] = [
            ("고객 · RFP", "Corporate clients / 거래처", True, "reuses business.Company"),
            ("고객 · RFP", "RFP 접수 + 목표 분석", True, "SiteRFP + keyword analysis"),
            ("프로그램 설계", "AI 프로그램 설계 (초안)", True,
             "design_program: Search across HOTEL/TRANSPORT/EVENT/EXPERIENCE, priced"),
            ("프로그램 설계", "구성요소 편집 · 재가격", True, "add/set/remove component + reprice"),
            ("프로그램 설계", "Hotel / Transport / Event / Experience", True, "priced from suppliers"),
            ("프로그램 설계", "Dining / Guide / VIP (직접 수배)", True, "direct lines; operator fills cost"),
            ("견적 · 제안", "Quotation (원가·판매가·마진 롤업)", True, "program cost/price/margin totals"),
            ("견적 · 제안", "제안서 · 계약", True, "contract_program → status CONTRACTED"),
            ("단체 · 전세기", "Hotel block / Coach hold", True, "GroupBlock (held → confirmed)"),
            ("단체 · 전세기", "Flight manifest / Rooming list", True,
             "GroupParticipant → rooming_list() / flight_manifest()"),
            ("단체 · 전세기", "전세기 좌석 블록 (air)", False, "needs ShareValue air group path"),
            ("공급사 계약", "공급사별 계약 (deposit + balance)", True,
             "build_supplier_contracts; DRAFT→SENT→SIGNED→PAID"),
            ("예약 · 정산", "Group booking", True, "BookingService per travelshop component"),
            ("예약 · 정산", "결제·입출금 원장", True, "reuses business OpsService ledger, keyed to client"),
            ("현장 운영", "On-site 런시트 / 태스크", True, "OnsiteTask (TODO→DOING→DONE)"),
            ("현장 운영", "긴급 연락 · 비상 대응", True, "participant emergency_contact on the manifest"),
            ("사후 관리", "Post-trip 리포트 (예산 대비 실적)", True,
             "PostTripReport: planned vs contracted vs paid + NPS + objectives"),
            ("사후 관리", "BTMS / 정산 자동화", False, "shared with Business BTMS (synthesis C2)"),
        ]
        return [
            {"group": g, "module": m, "status": "implemented" if ok else "planned", "note": n}
            for g, m, ok, n in rows
        ]
