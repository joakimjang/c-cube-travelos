from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _future_non_monday(days: int = 21) -> str:
    d = date.today() + timedelta(days=days)
    if d.weekday() == 0:
        d += timedelta(days=1)
    return d.isoformat()


async def test_health(client) -> None:
    r = await client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "travelshop" in body["suppliers"]
    assert r.headers.get("X-Correlation-ID")


async def test_unified_search_endpoint(client) -> None:
    r = await client.post(
        "/search",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "product_types": ["TOUR", "ACTIVITY", "EXPERIENCE"],
            "interests": ["culture", "food"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total"] > 0
    assert body["partial"] is False


async def test_flight_search_endpoint(client) -> None:
    dep = date.today() + timedelta(days=30)
    r = await client.post(
        "/flights/search",
        json={
            "origin": "ICN",
            "destination": "IST",
            "departure_date": dep.isoformat(),
            "return_date": (dep + timedelta(days=8)).isoformat(),
        },
    )
    assert r.status_code == 200
    offers = r.json()["offers"]
    assert offers and offers[0]["fare_timestamp"]


async def test_journey_proposal_endpoint(client) -> None:
    r = await client.post(
        "/journeys/propose",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "duration_days": 3,
            "interests": ["culture", "history", "food"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["traveller_dna"]["culture"] == 90
    assert body["proposal"]["items"]


async def test_booking_endpoint_requires_idempotency_key(client) -> None:
    r = await client.post(
        "/bookings",
        json={
            "source": "travelshop",
            "product_id": "travelshop:TS-IST-001",
            "product_type": "TOUR",
            "title": "Old City Istanbul",
            "travel_date": _future_non_monday(),
        },
    )
    assert r.status_code == 422  # missing required header


async def test_booking_endpoint_confirms_and_is_idempotent(client) -> None:
    payload = {
        "source": "travelshop",
        "product_id": "travelshop:TS-IST-001",
        "product_type": "TOUR",
        "title": "Old City Istanbul",
        "travellers": 2,
        "travel_date": _future_non_monday(),
    }
    headers = {"Idempotency-Key": "api-bk-1"}
    r1 = await client.post("/bookings", json=payload, headers=headers)
    assert r1.status_code == 201
    b1 = r1.json()
    assert b1["is_confirmed"] is True
    assert b1["supplier_booking_id"]
    assert b1["commercial"]["customer_price"]

    r2 = await client.post("/bookings", json=payload, headers=headers)
    assert r2.json()["reference"] == b1["reference"]

    r3 = await client.get(f"/bookings/{b1['reference']}")
    assert r3.status_code == 200
    assert r3.json()["status"] == "CONFIRMED"


async def test_auth_token_flow(client, seed_user) -> None:
    r = await client.post(
        "/auth/token", json={"email": "agent@ccube.test", "password": "s3cret-pass"}
    )
    assert r.status_code == 200
    token = r.json()["access_token"]

    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["role"] == "TRAVEL_AGENT"

    bad = await client.get("/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert bad.status_code == 401
