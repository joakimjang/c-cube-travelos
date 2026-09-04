"""C-Cube SITE / DMC — RFP → program → group → contract → on-site → report."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _future_non_monday(days: int = 40) -> str:
    d = date.today() + timedelta(days=days)
    if d.weekday() == 0:
        d += timedelta(days=1)
    return d.isoformat()


async def _program(client) -> dict:
    """client → RFP → designed, costed program."""
    co = await client.post(
        "/site/api/clients", json={"name": "Northwind Pharma", "account_code": "NWP"}
    )
    company_id = co.json()["id"]
    rfp = await client.post(
        "/site/api/rfps",
        json={
            "company_id": company_id,
            "title": "APAC sales kickoff — Istanbul",
            "destination": "Istanbul",
            "country": "TR",
            "arrival_date": _future_non_monday(),
            "pax": 40,
            "budget_per_pax": 3200,
            "brief": "Sales kickoff with a gala dinner, some culture, premium hotel.",
        },
    )
    assert rfp.status_code == 201
    body = rfp.json()
    assert body["objective"] == "KICKOFF"
    assert body["status"] == "ANALYSED"
    rfp_ref = body["reference"]

    program = await client.post(f"/site/api/rfps/{rfp_ref}/design?days=3")
    assert program.status_code == 201
    p = program.json()
    return {"company_id": company_id, "rfp_ref": rfp_ref, **p}


async def test_design_program_buckets_and_costs(client) -> None:
    p = await _program(client)
    assert p["status"] == "COSTED"
    cats = {c["category"] for c in p["components"]}
    # supplier-priced categories + the three direct lines
    assert {"GUIDE", "VIP", "DINING"} <= cats
    priced = [c for c in p["components"] if c["unit_price"] is not None]
    assert priced, "at least one supplier component should be priced"
    assert float(p["price_total"]) > float(p["cost_total"]) > 0
    # direct lines carry no invented price
    direct = [c for c in p["components"] if c["source"] == "direct"]
    assert all(c["unit_price"] is None for c in direct)


async def test_operator_fills_direct_line_cost_and_reprices(client) -> None:
    p = await _program(client)
    before = float(p["price_total"])
    guide = next(c for c in p["components"] if c["category"] == "GUIDE")

    r = await client.post(
        f"/site/api/components/{guide['id']}/cost",
        json={"unit_cost": 120, "unit_price": 150},
    )
    assert r.json()["margin"] == "30.00"

    prog = (await client.get(f"/site/api/programs/{p['reference']}")).json()
    # +150 * 40 pax
    assert float(prog["price_total"]) == pytest.approx(before + 150 * 40)


async def test_group_block_and_rooming_list(client) -> None:
    p = await _program(client)
    ref = p["reference"]
    blk = await client.post(
        f"/site/api/programs/{ref}/blocks",
        json={
            "kind": "HOTEL_BLOCK",
            "detail": {"hotel": "Grand Tarabya", "nights": 3,
                       "room_types": [{"type": "TWIN", "count": 15}, {"type": "KING", "count": 10}]},
            "held": 25,
        },
    )
    assert blk.status_code == 201
    block_id = blk.json()["id"]
    assert (await client.post(f"/site/api/blocks/{block_id}/confirm")).json()["confirmed"] is True

    imp = await client.post(
        f"/site/api/programs/{ref}/participants",
        json={"rows": [
            {"full_name": "Aisha Khan", "role": "VIP", "room_type": "KING",
             "flight_in": "EK121", "emergency_contact": "+1 555 0100"},
            {"full_name": "Bob Lee", "room_type": "TWIN", "room_share_with": "Carl Ng"},
            {"full_name": "Carl Ng", "room_type": "TWIN", "room_share_with": "Bob Lee"},
            {"full_name": "Dana Park"},
        ]},
    )
    assert imp.json()["imported"] == 4

    rl = (await client.get(f"/site/api/programs/{ref}/rooming-list")).json()
    assert rl["pax"] == 4
    assert rl["unassigned"] == ["Dana Park"]
    twin = next(r for r in rl["rooms"] if r["type"] == "TWIN")
    assert twin["count"] == 2

    mf = (await client.get(f"/site/api/programs/{ref}/flight-manifest")).json()["manifest"]
    assert any(row["flight_in"] == "EK121" and row["emergency_contact"] for row in mf)


async def test_supplier_contracts_then_confirm_books_and_bills(client) -> None:
    p = await _program(client)
    ref, company_id = p["reference"], p["company_id"]

    contracts = (await client.post(f"/site/api/programs/{ref}/contracts")).json()["contracts"]
    assert contracts
    c0 = contracts[0]
    assert float(c0["deposit_due"]) == pytest.approx(float(c0["total_cost"]) * 0.25)

    # DRAFT -> SENT -> SIGNED
    assert (await client.post(f"/site/api/contracts/{c0['id']}/step",
                              json={"to": "SENT"})).json()["status"] == "SENT"
    assert (await client.post(f"/site/api/contracts/{c0['id']}/step",
                              json={"to": "SIGNED"})).json()["status"] == "SIGNED"
    # cannot skip
    assert (await client.post(f"/site/api/contracts/{c0['id']}/step",
                              json={"to": "DRAFT"})).status_code == 409

    confirmed = await client.post(f"/site/api/programs/{ref}/confirm")
    assert confirmed.status_code == 200
    out = confirmed.json()
    assert out["program"] == ref
    assert {e["kind"] for e in out["ledger"]} == {"DEPOSIT", "BALANCE", "SUPPLIER_PAYMENT"}
    assert any(b["status"] == "CONFIRMED" for b in out["bookings"])

    prog = (await client.get(f"/site/api/programs/{ref}")).json()
    assert prog["status"] == "CONTRACTED"

    # the client's receivables (shared Business ledger) now show the program
    recv = (await client.get(f"/business/api/companies/{company_id}/receivables")).json()
    assert float(recv["outstanding"]) > 0

    # confirm is idempotent on the ledger
    again = (await client.post(f"/site/api/programs/{ref}/confirm")).json()
    assert again["ledger"] == []


async def test_onsite_tasks_and_post_trip_report(client) -> None:
    p = await _program(client)
    ref = p["reference"]
    await client.post(f"/site/api/programs/{ref}/contracts")
    await client.post(f"/site/api/programs/{ref}/confirm")
    await client.post(f"/site/api/programs/{ref}/start")

    t = await client.post(
        f"/site/api/programs/{ref}/tasks",
        json={"day": 1, "at": "08:00", "title": "Airport greeters in position", "category": "VIP"},
    )
    tid = t.json()["id"]
    assert (await client.post(f"/site/api/tasks/{tid}/advance")).json()["status"] == "DOING"
    assert (await client.post(f"/site/api/tasks/{tid}/advance")).json()["status"] == "DONE"

    budget = (await client.get(f"/site/api/programs/{ref}/budget")).json()
    assert float(budget["contracted_cost"]) > 0

    rep = await client.post(
        f"/site/api/programs/{ref}/close",
        json={"summary": "Delivered on plan.", "nps": 72,
              "objectives_result": {"engagement": "high"}},
    )
    assert rep.status_code == 200
    body = rep.json()
    assert body["status"] == "DRAFT"
    assert body["budget"]["planned_price"]
    assert body["nps"] == "72.0"

    final = (await client.post(f"/site/api/programs/{ref}/report/finalize")).json()
    assert final["status"] == "FINAL"

    prog = (await client.get(f"/site/api/programs/{ref}")).json()
    assert prog["report"]["status"] == "FINAL"


async def test_dashboard_served(client) -> None:
    r = await client.get("/site")
    assert r.status_code == 200
    assert "C-Cube SITE / DMC" in r.text
    assert r.headers["cache-control"] == "no-store"


async def test_module_map(client) -> None:
    mods = (await client.get("/site/api/modules")).json()["modules"]
    statuses = {m["status"] for m in mods}
    assert statuses == {"implemented", "planned"}
    impl = {m["module"] for m in mods if m["status"] == "implemented"}
    assert "RFP 접수 + 목표 분석" in impl
    assert "Flight manifest / Rooming list" in impl


async def test_requires_site_token_when_not_debug(monkeypatch, session_factory, mock_registry) -> None:
    from httpx import ASGITransport, AsyncClient

    from backend.api.deps import registry_dep
    from backend.api.main import create_app
    from backend.auth.models import Role
    from backend.auth.security import create_access_token
    from backend.core.config import settings
    from database.session import get_session

    monkeypatch.setattr(settings, "debug", False)
    app = create_app()
    app.dependency_overrides[registry_dep] = lambda: mock_registry

    async def _sess():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_session] = _sess

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        assert (await c.get("/site/api/modules")).status_code == 401
        b2b, _ = create_access_token(subject="u", email="a@b.io", role=Role.B2B_MANAGER)
        assert (
            await c.get("/site/api/modules", headers={"Authorization": f"Bearer {b2b}"})
        ).status_code == 403
        sm, _ = create_access_token(subject="u2", email="s@b.io", role=Role.SITE_MANAGER)
        assert (
            await c.get("/site/api/modules", headers={"Authorization": f"Bearer {sm}"})
        ).status_code == 200
        dmc, _ = create_access_token(subject="u3", email="d@b.io", role=Role.DMC_OPERATOR)
        assert (
            await c.get("/site/api/modules", headers={"Authorization": f"Bearer {dmc}"})
        ).status_code == 200
