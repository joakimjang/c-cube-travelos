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


async def test_flight_book_endpoint_tickets_and_persists(client) -> None:
    dep = date.today() + timedelta(days=30)
    ret = dep + timedelta(days=8)
    search = await client.post(
        "/flights/search",
        json={"origin": "ICN", "destination": "IST", "departure_date": dep.isoformat(),
              "return_date": ret.isoformat()},
    )
    # the "1STOP" fare deterministically reprices on revalidation (mock
    # exercises the price-changed lane, see the test below) — pick a stable one
    offer = next(o for o in search.json()["offers"] if not o["offer_id"].endswith("1STOP"))

    r = await client.post(
        "/flights/book",
        json={
            "offer": offer,
            "passengers": [{"first_name": "Min", "last_name": "Kim", "is_lead": True}],
            "contact_email": "min@example.com",
        },
        headers={"Idempotency-Key": "test-flight-book-1"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["is_confirmed"] is True
    assert body["supplier_booking_id"]
    assert body["source"] == "sharevalue"
    ref = body["reference"]

    # a replay with the same key never calls the supplier twice
    r2 = await client.post(
        "/flights/book",
        json={
            "offer": offer,
            "passengers": [{"first_name": "Min", "last_name": "Kim", "is_lead": True}],
            "contact_email": "min@example.com",
        },
        headers={"Idempotency-Key": "test-flight-book-1"},
    )
    assert r2.json()["reference"] == ref

    fetched = await client.get(f"/flights/bookings/{ref}")
    assert fetched.status_code == 200
    assert fetched.json()["reference"] == ref


async def test_flight_book_parks_on_price_change(client) -> None:
    dep = date.today() + timedelta(days=30)
    search = await client.post(
        "/flights/search",
        json={"origin": "ICN", "destination": "IST", "departure_date": dep.isoformat()},
    )
    # the mock adapter deterministically reprices this fare on revalidation
    offer = next(o for o in search.json()["offers"] if o["offer_id"].endswith("1STOP"))
    r = await client.post(
        "/flights/book",
        json={"offer": offer, "passengers": [{"first_name": "Min", "last_name": "Kim"}]},
        headers={"Idempotency-Key": "test-flight-price-changed"},
    )
    assert r.status_code == 201  # the call succeeds; the booking is parked, not ticketed
    body = r.json()
    assert body["is_confirmed"] is False
    assert body["status"] == "PRICE_CHANGED"
    assert body["supplier_booking_id"] is None


async def test_flight_book_requires_idempotency_key(client) -> None:
    dep = date.today() + timedelta(days=30)
    search = await client.post(
        "/flights/search",
        json={"origin": "ICN", "destination": "IST", "departure_date": dep.isoformat()},
    )
    offer = search.json()["offers"][0]
    r = await client.post(
        "/flights/book",
        json={"offer": offer, "passengers": [{"first_name": "Min", "last_name": "Kim"}]},
    )
    assert r.status_code == 422  # missing required header


async def test_journey_propose_variants_endpoint(client) -> None:
    r = await client.post(
        "/journeys/propose-variants",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "duration_days": 3,
            "dream_types": ["adventure", "food"],
            "special_occasion": "생일 여행",
            "avoid": ["long_walking"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    variants = body["variants"]
    assert len(variants) == 4
    themes = {v["theme"] for v in variants}
    assert len(themes) == 4  # 4 distinct strategies, not duplicates

    for v in variants:
        assert v["items"], f"variant '{v['theme']}' produced no items"
        assert v["theme_reason"]  # grounded in the interview, never blank
        # the interview signals actually show up in the templated reason
        assert "생일 여행" in v["theme_reason"]
        for it in v["items"]:
            assert it["selling_price"] is None or float(it["selling_price"]) >= 0
            # alternates, when present, are real pool products with real prices
            for alt in it["alternates"]:
                assert alt["product_id"] != it["product_id"]

    # totals differ across at least one pair of variants (small mock catalog
    # can still coincide on some pairs, but not on every pair)
    totals = {v["estimated_total"] for v in variants}
    assert len(totals) > 1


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
    # richer interview fields are optional — defaults come back sane
    prof = body["traveller_profile"]
    assert prof["travel_pace"] == "balanced"
    assert prof["walking_level"] == 3
    assert prof["party_size"] == 1


async def test_journey_proposal_carries_the_full_interview_through(client) -> None:
    r = await client.post(
        "/journeys/propose",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "duration_days": 3,
            "dream_types": ["adventure", "food", "other"],
            "dream_other": "폐허 탐방",
            "party_size": 4,
            "party_relation": "spouse_kids",
            "rooms": {"single": 0, "double": 1, "triple": 1},
            "rooms_other": "유아용 침대 필요",
            "accessibility_needed": True,
            "accessibility_notes": ["갓난아이 동반"],
            "special_occasion": "아이 첫 해외여행",
            "dietary": "halal",
            "avoid": ["long_walking", "hiking"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    # dream types feed the DNA (adventure axis boosted; "other" invents nothing)
    assert body["traveller_dna"]["adventure"] == 90

    prof = body["traveller_profile"]
    assert prof["party_size"] == 4
    assert prof["party_relation"] == "spouse_kids"
    assert prof["rooms"] == {"single": 0, "double": 1, "triple": 1}
    assert prof["rooms_other"] == "유아용 침대 필요"
    assert prof["accessibility_needed"] is True
    assert prof["accessibility_notes"] == ["갓난아이 동반"]
    assert prof["special_occasion"] == "아이 첫 해외여행"
    assert prof["dietary"] == "halal"
    assert prof["avoid"] == ["long_walking", "hiking"]
    # spouse_kids + accessibility -> slower pace, higher comfort (derive_traits)
    assert prof["travel_pace"] == "slow"
    assert prof["comfort_level"] == "premium"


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
