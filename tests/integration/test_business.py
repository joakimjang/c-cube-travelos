from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_dashboard_and_modules(client) -> None:
    r = await client.get("/business")
    assert r.status_code == 200
    assert "C-Cube Business" in r.text

    mods = (await client.get("/business/api/modules")).json()["modules"]
    statuses = {m["status"] for m in mods}
    assert statuses == {"implemented", "planned"}
    impl = {m["module"] for m in mods if m["status"] == "implemented"}
    assert {"Quotes / 견적", "Proposals / 제안서", "Settlement summary"} <= impl


def _future_non_monday(days: int = 30) -> str:
    d = date.today() + timedelta(days=days)
    if d.weekday() == 0:
        d += timedelta(days=1)
    return d.isoformat()


async def test_full_b2b_workflow(client) -> None:
    # 1. company with a negotiated 8% markup
    co = await client.post(
        "/business/api/companies", json={"name": "Acme Corp", "markup_pct": 8}
    )
    assert co.status_code == 201
    company_id = co.json()["id"]

    # 2. request → auto keyword analysis
    req = await client.post(
        "/business/api/requests",
        json={
            "company_id": company_id,
            "title": "Q4 incentive — Istanbul",
            "destination": "Istanbul",
            "country": "TR",
            "start_date": _future_non_monday(),
            "pax": 10,
            "brief": "Culture and food focused, relaxed pace, small group.",
        },
    )
    assert req.status_code == 201
    body = req.json()
    assert body["status"] == "ANALYSED"
    assert "culture" in body["analysis"]["interests"]
    request_ref = body["ref"]

    # 3. quote — priced with the account's negotiated markup
    quote = await client.post(f"/business/api/requests/{request_ref}/quote?duration_days=3")
    assert quote.status_code == 201
    q = quote.json()
    assert q["items"]
    assert float(q["customer_total"]) > float(q["supplier_total"])
    assert float(q["margin_total"]) > 0
    quote_id = q["id"]

    # 4. proposal
    prop = await client.post(f"/business/api/quotes/{quote_id}/proposal", json={})
    assert prop.status_code == 201
    proposal_id = prop.json()["id"]

    # 5. approve → books every travelshop line
    approved = await client.post(f"/business/api/proposals/{proposal_id}/approve")
    assert approved.status_code == 200
    results = approved.json()["bookings"]
    assert results and all(
        r["status"] in ("CONFIRMED", "SKIPPED_NO_BOOKING_CAPABILITY") for r in results
    )
    assert any("reference" in r for r in results)

    # 6. operation + settlement views
    bookings = (await client.get(f"/business/api/companies/{company_id}/bookings")).json()["bookings"]
    assert bookings and bookings[0]["status"] == "CONFIRMED"

    settle = (await client.get(f"/business/api/settlement?company_id={company_id}")).json()
    assert settle["quotes"] == 1
    assert float(settle["margin_total"]) > 0

    # the quote items now carry their booking references
    q2 = (await client.get(f"/business/api/quotes/{quote_id}")).json()
    assert any(it["booking_reference"] for it in q2["items"])


async def test_requires_b2b_token_when_not_debug(monkeypatch, session_factory, mock_registry) -> None:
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
        assert (await c.get("/business/api/modules")).status_code == 401
        agent, _ = create_access_token(subject="u", email="a@b.io", role=Role.TRAVEL_AGENT)
        assert (
            await c.get("/business/api/modules", headers={"Authorization": f"Bearer {agent}"})
        ).status_code == 403
        mgr, _ = create_access_token(subject="u2", email="m@b.io", role=Role.B2B_MANAGER)
        assert (
            await c.get("/business/api/modules", headers={"Authorization": f"Bearer {mgr}"})
        ).status_code == 200
