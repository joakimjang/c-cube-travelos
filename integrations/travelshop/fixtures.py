"""Deterministic sample inventory for `TravelShopMockAdapter`.

Global tours & activities, matching the spec's example query
("Istanbul, 8 nights, culture + food + history").
"""

from __future__ import annotations

from integrations.travelshop.models import TSImage, TSProduct

_RAW: list[dict] = [
    {
        "productId": "TS-IST-001",
        "name": "Old City Istanbul: Hagia Sophia, Blue Mosque & Topkapi",
        "summary": "Full-day guided walk through Sultanahmet's Byzantine and Ottoman history.",
        "countryCode": "TR",
        "cityName": "Istanbul",
        "durationText": "PT8H",
        "category": "TOUR",
        "currency": "USD",
        "netPrice": 78.0,
        "freeCancellationHours": 24,
        "freeCancellationDays": 1,
        "depositText": "25% prepayment until 3 days before the tour",
        "serviceType": "EITHER",
        "instantConfirmation": True,
        "tags": ["In-depth Cultural", "History", "Family", "Photography"],
        "attributes": {
            "max_group_size": "20",
            "physical_level": "moderate",
            "guiding_method": "Fully guided",
            "departure_type": "Scheduled",
            "age_requirement": "6 - 99",
            "operated_in": "English",
        },
        "route": [
            {"name": "Hagia Sophia", "geoPath": ["Europe", "Turkey", "Istanbul"], "role": "start"},
            {"name": "Blue Mosque", "geoPath": ["Europe", "Turkey", "Istanbul"]},
            {"name": "Topkapi Palace", "geoPath": ["Europe", "Turkey", "Istanbul"], "role": "end"},
        ],
        "pickup": {"location": "Sultanahmet Square", "time": "08:45"},
        "dropoff": {"location": "Sultanahmet Square", "time": "17:00"},
        "itinerary": [
            {
                "day": 1,
                "title": "Sultanahmet on foot",
                "blocks": [
                    {"when": "Morning", "text": "Hagia Sophia, then the Blue Mosque with a guide."},
                    {"when": "Afternoon", "text": "Topkapi Palace, ending at the Basilica Cistern."},
                ],
            }
        ],
        "inclusions": ["Licensed guide", "Skip-the-line tickets"],
        "exclusions": ["Lunch", "Hotel pickup"],
        "includeGroups": [
            {"kind": "guide", "items": ["Licensed English-speaking guide"],
             "attributes": {"language": "English", "method": "Fully guided"}},
            {"kind": "entrance", "items": ["Hagia Sophia", "Topkapi Palace", "Basilica Cistern"]},
            {"kind": "transport", "items": ["Walking tour — no transfers"]},
        ],
        "rating": 4.8,
        "reviewCount": 214,
        "reviewSources": ["Google", "TripAdvisor"],
    },
    {
        "productId": "TS-IST-002",
        "name": "Istanbul Street Food Evening in Kadikoy",
        "summary": "Taste your way across the Asian side: mezze, balik ekmek, Turkish coffee.",
        "countryCode": "TR",
        "cityName": "Istanbul",
        "durationText": "PT3H30M",
        "category": "EXPERIENCE",
        "currency": "USD",
        "netPrice": 55.0,
        "freeCancellationHours": 48,
        "freeCancellationDays": 2,
        "instantConfirmation": True,
        "serviceType": "GROUP",
        "tags": ["Food & Tasting", "Local", "Evening"],
        "pickup": {"location": "Kadikoy ferry terminal", "time": "18:30"},
        "inclusions": ["All tastings", "Local food guide"],
        "rating": 4.9,
        "reviewCount": 88,
        "reviewSources": ["Google"],
    },
    {
        "productId": "TS-IST-003",
        "name": "Bosphorus Sunset Cruise with Historian",
        "summary": "Small-group boat along the strait with commentary on palaces and fortresses.",
        "countryCode": "TR",
        "cityName": "Istanbul",
        "durationText": "PT2H",
        "category": "ACTIVITY",
        "currency": "USD",
        "netPrice": 42.0,
        "freeCancellationHours": 24,
    },
    {
        "productId": "TS-IST-004",
        "name": "Grand Bazaar & Spice Market Culture Walk",
        "summary": "Merchant history, carpet workshops, and a Turkish delight tasting.",
        "countryCode": "TR",
        "cityName": "Istanbul",
        "durationText": "PT3H",
        "category": "TOUR",
        "currency": "USD",
        "netPrice": 39.0,
        "freeCancellationHours": 24,
        "freeCancellationDays": 1,
        "instantConfirmation": True,
        "serviceType": "EITHER",
        "tags": ["City Sightseeing", "Culture", "Shopping"],
        "pickup": {"location": "Beyazit Square (Grand Bazaar gate 1)", "time": "10:00"},
        "rating": 4.6,
        "reviewCount": 120,
        "reviewSources": ["TripAdvisor"],
    },
    {
        "productId": "TS-IST-005",
        "name": "Turkish Bath (Hammam) Ritual in a 16th-c. Building",
        "summary": "Traditional scrub and foam massage in a restored Ottoman hammam.",
        "countryCode": "TR",
        "cityName": "Istanbul",
        "durationText": "PT1H30M",
        "category": "EXPERIENCE",
        "currency": "USD",
        "netPrice": 65.0,
        "freeCancellationHours": 12,
    },
    {
        "productId": "TS-ROM-001",
        "name": "Rome: Colosseum Underground & Roman Forum",
        "summary": "Access the restored underground and arena floor with an archaeologist.",
        "countryCode": "IT",
        "cityName": "Rome",
        "durationText": "PT3H",
        "category": "TOUR",
        "currency": "USD",
        "netPrice": 92.0,
        "freeCancellationHours": 24,
    },
]

MOCK_PRODUCTS: list[TSProduct] = [
    TSProduct(**{**row, "images": [TSImage(url=f"https://img.example/{row['productId']}.jpg")]})
    for row in _RAW
]

MOCK_BY_ID: dict[str, TSProduct] = {p.productId: p for p in MOCK_PRODUCTS}
