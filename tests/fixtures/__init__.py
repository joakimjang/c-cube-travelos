"""Reusable integration-test fixtures / builders (spec Section 30 item 20).

Keeps request payloads and mock supplier responses in one place so contract and
integration tests stay consistent.
"""

from __future__ import annotations

from datetime import date, timedelta

from integrations.base.models import FlightSearchRequest, ProductType, SearchRequest


def future_non_monday(days: int = 21) -> date:
    """A future date that TravelShop's mock will not treat as sold-out."""
    d = date.today() + timedelta(days=days)
    return d + timedelta(days=1) if d.weekday() == 0 else d


def istanbul_culture_search() -> SearchRequest:
    return SearchRequest(
        destination="Istanbul",
        country="TR",
        product_types=[ProductType.TOUR, ProductType.ACTIVITY, ProductType.EXPERIENCE],
        interests=["culture", "food", "history"],
    )


def seoul_search() -> SearchRequest:
    return SearchRequest(
        destination="Seoul", country="KR", product_types=[ProductType.ACTIVITY, ProductType.TOUR]
    )


def icn_ist_roundtrip() -> FlightSearchRequest:
    dep = future_non_monday(30)
    return FlightSearchRequest(
        origin="ICN", destination="IST", departure_date=dep, return_date=dep + timedelta(days=8)
    )


TRAVELSHOP_RAW_SEARCH_RESPONSE = {
    "results": [
        {
            "productId": "TS-TEST-1",
            "name": "Test City Walking Tour",
            "summary": "A fixture product for contract tests.",
            "countryCode": "TR",
            "cityName": "Istanbul",
            "category": "TOUR",
            "currency": "USD",
            "netPrice": 50.0,
            "freeCancellationHours": 24,
        }
    ],
    "totalResults": 1,
}

SHAREVALUE_RAW_MALFORMED = {"offers": [{"offerKey": "X", "segments": []}]}  # missing required fields
