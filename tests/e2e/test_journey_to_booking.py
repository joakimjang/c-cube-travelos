"""MVP slice (spec Section 27): DNA -> Search -> Ranking -> Journey -> Booking."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

pytestmark = [pytest.mark.e2e, pytest.mark.asyncio]


async def test_companion_v1_flow(client) -> None:
    # 1. Trip Interview -> Traveller DNA -> AI Journey Proposal
    dep = date.today() + timedelta(days=30)
    if dep.weekday() == 0:
        dep += timedelta(days=1)
    proposal_res = await client.post(
        "/journeys/propose",
        json={
            "destination": "Istanbul",
            "country": "TR",
            "start_date": dep.isoformat(),
            "duration_days": 3,
            "interests": ["culture", "history", "food"],
            "budget_total": 900,
        },
    )
    assert proposal_res.status_code == 200
    proposal = proposal_res.json()["proposal"]
    assert proposal["items"], "journey engine produced no items"
    first_item = proposal["items"][0]
    assert first_item["source"] in {"travelshop", "myrealtrip"}
    assert first_item["selling_price"] is not None  # came from supplier data, not invented

    # 2. Review a price for the chosen item
    price_res = await client.get(
        f"/products/{first_item['product_id']}/price",
        params={"product_type": first_item["product_type"], "travel_date": dep.isoformat()},
    )
    assert price_res.status_code == 200
    supplier_total = price_res.json()["supplier_total"]

    # 3. Book it end-to-end
    book_res = await client.post(
        "/bookings",
        json={
            "source": first_item["source"],
            "product_id": first_item["product_id"],
            "product_type": first_item["product_type"],
            "title": first_item["title"],
            "travellers": 2,
            "travel_date": dep.isoformat(),
            "expected_amount": supplier_total,
        },
        headers={"Idempotency-Key": "e2e-companion-1"},
    )
    assert book_res.status_code == 201
    booking = book_res.json()

    if first_item["source"] == "travelshop":
        assert booking["is_confirmed"] is True
        assert booking["supplier_booking_id"]
    else:
        # MyRealTrip has no booking capability yet -> clean failure, not a crash
        assert booking["status"] == "BOOKING_FAILED"
