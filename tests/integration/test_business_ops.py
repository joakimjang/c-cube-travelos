"""C-Cube Business back-office (ShareValue Smart BM module groups)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _future_non_monday(days: int = 30) -> str:
    d = date.today() + timedelta(days=days)
    if d.weekday() == 0:
        d += timedelta(days=1)
    return d.isoformat()


async def _workflow_to_proposal(client) -> dict:
    """company → request → quote → proposal (not yet approved)."""
    co = await client.post(
        "/business/api/companies",
        json={"name": "Meridian Incentives", "markup_pct": 10},
    )
    company_id = co.json()["id"]
    req = await client.post(
        "/business/api/requests",
        json={
            "company_id": company_id,
            "title": "Incentive scouting — Istanbul",
            "destination": "Istanbul",
            "country": "TR",
            "start_date": _future_non_monday(),
            "pax": 8,
            "brief": "Culture and food focused, relaxed pace.",
        },
    )
    request_ref = req.json()["ref"]
    quote = (
        await client.post(f"/business/api/requests/{request_ref}/quote?duration_days=3")
    ).json()
    proposal = (
        await client.post(f"/business/api/quotes/{quote['id']}/proposal", json={})
    ).json()
    return {"company_id": company_id, "quote": quote, "proposal_id": proposal["id"]}


# --------------------------------------------------------------------------- #
# 변경요청 관리
# --------------------------------------------------------------------------- #
async def test_change_request_priced_and_approved_adjusts_quote(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid = ctx["proposal_id"]
    before = float(ctx["quote"]["customer_total"])

    opened = await client.post(
        f"/business/api/proposals/{pid}/changes",
        json={"kind": "pax", "detail": "8 → 10 travellers"},
    )
    assert opened.status_code == 201
    cid = opened.json()["id"]
    assert opened.json()["status"] == "REQUESTED"

    priced = await client.post(f"/business/api/changes/{cid}/price", json={"price_delta": 450})
    assert priced.json()["status"] == "PRICED"

    # cannot resolve before pricing is done a second time — but can approve now
    resolved = await client.post(
        f"/business/api/changes/{cid}/resolve", json={"approve": True, "note": "client confirmed"}
    )
    assert resolved.json()["status"] == "APPLIED"

    q2 = (await client.get(f"/business/api/quotes/{ctx['quote']['id']}")).json()
    assert float(q2["customer_total"]) == pytest.approx(before + 450)

    # a positive delta shows up as a pending receivable on the ledger
    ledger = (await client.get(f"/business/api/proposals/{pid}/ledger")).json()["ledger"]
    assert any(e["kind"] == "BALANCE" and e["direction"] == "IN" and e["status"] == "PENDING"
               for e in ledger)


async def test_change_request_rejected_leaves_quote_untouched(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid = ctx["proposal_id"]
    before = float(ctx["quote"]["customer_total"])
    cid = (
        await client.post(f"/business/api/proposals/{pid}/changes", json={"kind": "date"})
    ).json()["id"]
    await client.post(f"/business/api/changes/{cid}/price", json={"price_delta": 200})
    rej = await client.post(f"/business/api/changes/{cid}/resolve", json={"approve": False})
    assert rej.json()["status"] == "REJECTED"
    q2 = (await client.get(f"/business/api/quotes/{ctx['quote']['id']}")).json()
    assert float(q2["customer_total"]) == before


async def test_resolve_before_pricing_is_conflict(client) -> None:
    ctx = await _workflow_to_proposal(client)
    cid = (
        await client.post(
            f"/business/api/proposals/{ctx['proposal_id']}/changes", json={"kind": "other"}
        )
    ).json()["id"]
    r = await client.post(f"/business/api/changes/{cid}/resolve", json={"approve": True})
    assert r.status_code == 409


# --------------------------------------------------------------------------- #
# 고객문의 및 답변
# --------------------------------------------------------------------------- #
async def test_inquiry_thread(client) -> None:
    ctx = await _workflow_to_proposal(client)
    co = ctx["company_id"]
    inq = await client.post(
        f"/business/api/companies/{co}/inquiries",
        json={"subject": "비자 안내", "body": "터키 입국에 비자가 필요한가요?"},
    )
    assert inq.status_code == 201
    iid = inq.json()["id"]
    assert inq.json()["status"] == "OPEN"

    answered = await client.post(
        f"/business/api/inquiries/{iid}/answer",
        json={"answer": "전자비자(e-Visa)로 입국 가능합니다."},
    )
    assert answered.json()["status"] == "ANSWERED"
    assert answered.json()["answered_at"]

    await client.post(f"/business/api/inquiries/{iid}/close")
    open_only = (await client.get(f"/business/api/inquiries?company_id={co}&status=OPEN")).json()
    assert open_only["inquiries"] == []


# --------------------------------------------------------------------------- #
# PG 결제·입출금 / 미수 / 지급 커미션 / 정산서
# --------------------------------------------------------------------------- #
async def test_approval_raises_ledger_and_statement(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid, co = ctx["proposal_id"], ctx["company_id"]
    customer = float(ctx["quote"]["customer_total"])
    supplier = float(ctx["quote"]["supplier_total"])

    approved = await client.post(f"/business/api/proposals/{pid}/approve")
    assert approved.status_code == 200
    kinds = {e["kind"] for e in approved.json()["ledger"]}
    assert {"DEPOSIT", "BALANCE", "SUPPLIER_PAYMENT"} <= kinds

    recv = (await client.get(f"/business/api/companies/{co}/receivables")).json()
    assert float(recv["outstanding"]) == pytest.approx(customer)
    assert float(recv["received"]) == 0

    pay = (await client.get(f"/business/api/companies/{co}/payables")).json()
    assert float(pay["supplier_payable"]) == pytest.approx(supplier)

    # settle the deposit → receivable drops, received rises
    ledger = (await client.get(f"/business/api/proposals/{pid}/ledger")).json()["ledger"]
    deposit = next(e for e in ledger if e["kind"] == "DEPOSIT")
    await client.post(f"/business/api/ledger/{deposit['id']}/settle")
    recv2 = (await client.get(f"/business/api/companies/{co}/receivables")).json()
    assert float(recv2["received"]) == pytest.approx(float(deposit["amount"]))

    stmt = (await client.get(f"/business/api/companies/{co}/statement")).json()
    assert stmt["quotes"] == 1
    assert stmt["company"]["id"] == co
    assert "net_position" in stmt


async def test_approve_is_idempotent_on_ledger(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid = ctx["proposal_id"]
    await client.post(f"/business/api/proposals/{pid}/approve")
    first = (await client.get(f"/business/api/proposals/{pid}/ledger")).json()["ledger"]
    await client.post(f"/business/api/proposals/{pid}/approve")
    second = (await client.get(f"/business/api/proposals/{pid}/ledger")).json()["ledger"]
    assert len(first) == len(second)  # no duplicate billing


# --------------------------------------------------------------------------- #
# 인보이스·일정표 발송
# --------------------------------------------------------------------------- #
async def test_documents_generate_and_send(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid = ctx["proposal_id"]
    await client.post(f"/business/api/proposals/{pid}/approve")

    inv = await client.post(f"/business/api/proposals/{pid}/documents", json={"kind": "invoice"})
    assert inv.status_code == 201
    body = inv.json()
    assert body["kind"] == "INVOICE"
    assert body["payload"]["lines"] and body["payload"]["total"]

    itin = await client.post(f"/business/api/proposals/{pid}/documents", json={"kind": "itinerary"})
    assert itin.json()["payload"]["days"]

    voucher = await client.post(f"/business/api/proposals/{pid}/documents", json={"kind": "voucher"})
    assert voucher.json()["payload"]["vouchers"]  # travelshop lines booked on approve

    sent = await client.post(
        f"/business/api/documents/{body['id']}/send", json={"channel": "EMAIL"}
    )
    assert sent.json()["status"] == "SENT" and sent.json()["sent_at"]

    docs = (await client.get(f"/business/api/proposals/{pid}/documents")).json()["documents"]
    assert len(docs) == 3


# --------------------------------------------------------------------------- #
# 여행자 보험 가입 관리
# --------------------------------------------------------------------------- #
async def test_insurance_enrol_and_issue(client) -> None:
    ctx = await _workflow_to_proposal(client)
    pid = ctx["proposal_id"]
    enrol = await client.post(
        f"/business/api/proposals/{pid}/insurance",
        json={"travellers": ["Kim", "Lee", "Park"], "plan": "PLUS"},
    )
    assert enrol.status_code == 201
    rows = enrol.json()["enrolments"]
    assert len(rows) == 3 and all(r["status"] == "ENROLLED" for r in rows)
    assert all(float(r["premium"]) == 30.0 for r in rows)

    issued = (await client.post(f"/business/api/proposals/{pid}/insurance/issue")).json()
    assert all(r["status"] == "ISSUED" and r["policy_no"] for r in issued["enrolments"])


# --------------------------------------------------------------------------- #
# 카카오 알림톡 / 이메일 템플릿
# --------------------------------------------------------------------------- #
async def test_message_template_upsert_and_render(client) -> None:
    made = await client.post(
        "/business/api/templates",
        json={
            "code": "quote_ready",
            "channel": "KAKAO_ALIMTALK",
            "subject": None,
            "body": "[{company}] 견적 {quote_ref} 준비 완료",
        },
    )
    assert made.status_code == 201

    rendered = await client.post(
        "/business/api/templates/render",
        json={"code": "quote_ready", "context": {"company": "Acme", "quote_ref": "QUO-1234"}},
    )
    body = rendered.json()
    assert body["body"] == "[Acme] 견적 QUO-1234 준비 완료"
    assert body["channel"] == "KAKAO_ALIMTALK"

    assert (await client.post(
        "/business/api/templates/render", json={"code": "does_not_exist", "context": {}}
    )).status_code == 404


# --------------------------------------------------------------------------- #
# 홈페이지 관리 / bulk import
# --------------------------------------------------------------------------- #
async def test_white_label_config(client) -> None:
    ctx = await _workflow_to_proposal(client)
    co = ctx["company_id"]
    r = await client.put(
        f"/business/api/companies/{co}/white-label",
        json={"config": {"primary_color": "#2f5bea", "logo_url": "https://x/logo.png"}},
    )
    assert r.json()["white_label"]["primary_color"] == "#2f5bea"
    companies = (await client.get("/business/api/companies")).json()["companies"]
    mine = next(c for c in companies if c["id"] == co)
    assert mine["white_label"]["logo_url"] == "https://x/logo.png"


async def test_bulk_company_import_dedupes(client) -> None:
    r = await client.post(
        "/business/api/companies/import",
        json={
            "rows": [
                {"name": "Globex Travel", "account_code": "GLX"},
                {"name": "Initech Tours"},
                {"name": "Globex Travel", "account_code": "GLX"},  # dup
                {"name": ""},  # skipped
            ]
        },
    )
    assert r.json() == {"created": 2, "skipped": 2}


async def test_module_map_reflects_new_modules(client) -> None:
    mods = (await client.get("/business/api/modules")).json()["modules"]
    impl = {m["module"] for m in mods if m["status"] == "implemented"}
    assert "변경요청 관리 (change requests)" in impl
    assert "고객문의 및 답변" in impl
    assert "정산서 생성/출력" in impl
    assert "인보이스·일정표 발송" in impl
