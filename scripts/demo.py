"""Walk the MVP slice against a running API (spec §27):

    unified search  ->  Traveller DNA + AI journey  ->  price review
                    ->  booking (idempotent)  ->  booking status
    plus a flight search.

    python -m scripts.demo            # uses http://127.0.0.1:8000
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from datetime import date, timedelta

BASE = os.environ.get("CCUBE_DEMO_BASE", "http://127.0.0.1:8000")


def call(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def show(title: str, payload: object) -> None:
    print(f"\n{'=' * 70}\n {title}\n{'=' * 70}")
    print(json.dumps(payload, indent=2, ensure_ascii=False)[:2600])


def main() -> None:
    dep = date.today() + timedelta(days=30)
    if dep.weekday() == 0:
        dep += timedelta(days=1)

    show("GET /health", call("GET", "/health"))

    search = call(
        "POST",
        "/search",
        {
            "destination": "Istanbul",
            "country": "TR",
            "product_types": ["TOUR", "ACTIVITY", "EXPERIENCE"],
            "interests": ["culture", "food", "history"],
        },
    )
    show(
        "POST /search  (Istanbul, culture+food+history)",
        {
            "total": search["total"],
            "partial": search["partial"],
            "diagnostics": search["diagnostics"],
            "top_3": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "source": p["source"],
                    "base_price": p["base_price"],
                    "selling_price": p["selling_price"],
                }
                for p in search["products"][:3]
            ],
        },
    )

    journey = call(
        "POST",
        "/journeys/propose",
        {
            "destination": "Istanbul",
            "country": "TR",
            "start_date": dep.isoformat(),
            "duration_days": 3,
            "interests": ["culture", "history", "food"],
            "budget_total": 900,
        },
    )
    show("POST /journeys/propose  (Trip Interview -> Traveller DNA -> AI Journey)", journey)

    item = journey["proposal"]["items"][0]
    price = call(
        "GET",
        f"/products/{item['product_id']}/price"
        f"?product_type={item['product_type']}&travel_date={dep.isoformat()}",
    )
    show(f"GET /products/{item['product_id']}/price  (commercial breakdown)", price)

    headers = {"Idempotency-Key": "demo-run-1"}
    booking = call(
        "POST",
        "/bookings",
        {
            "source": item["source"],
            "product_id": item["product_id"],
            "product_type": item["product_type"],
            "title": item["title"],
            "travellers": 2,
            "travel_date": dep.isoformat(),
            "expected_amount": price["supplier_total"],
        },
        headers,
    )
    show("POST /bookings  (Idempotency-Key: demo-run-1)", booking)

    replay = call("POST", "/bookings", {
        "source": item["source"],
        "product_id": item["product_id"],
        "product_type": item["product_type"],
        "title": item["title"],
        "travellers": 2,
        "travel_date": dep.isoformat(),
        "expected_amount": price["supplier_total"],
    }, headers)
    print(f"\n>>> replay with same Idempotency-Key returns same booking? "
          f"{replay['reference'] == booking['reference']}  ({booking['reference']})")

    flights = call(
        "POST",
        "/flights/search",
        {
            "origin": "ICN",
            "destination": "IST",
            "departure_date": dep.isoformat(),
            "return_date": (dep + timedelta(days=8)).isoformat(),
        },
    )
    show(
        "POST /flights/search  (ShareValue air)",
        [
            {
                "offer_id": o["offer_id"],
                "carrier": o["validating_carrier"],
                "total_price": o["total_price"],
                "fare_timestamp": o["fare_timestamp"],
                "ticketing_deadline": o["ticketing_deadline"],
            }
            for o in flights["offers"]
        ],
    )


if __name__ == "__main__":
    try:
        main()
    except urllib.error.URLError as exc:  # pragma: no cover
        print(f"cannot reach {BASE} — is the API running?  ({exc})")
        sys.exit(1)
