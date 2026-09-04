"""Deterministic Korea inventory for `MyRealTripMockAdapter`."""

from __future__ import annotations

from integrations.myrealtrip.models import MRTOffer

_RAW: list[dict] = [
    {
        "offerId": "MRT-SEL-1001",
        "title": "Seoul Palace & Hanok Village Culture Walk",
        "description": "Gyeongbokgung, Bukchon Hanok Village, and a guardsmen ceremony.",
        "region": "Seoul",
        "category": "tour",
        "price": 65000,
        "partnerCommissionRate": 0.10,
        "deepLink": "https://myrealtrip.example/offer/1001",
    },
    {
        "offerId": "MRT-SEL-1002",
        "title": "Korean Night Market Food Tour (Gwangjang)",
        "description": "Bindaetteok, mayak gimbap, live octopus for the brave.",
        "region": "Seoul",
        "category": "activity",
        "price": 48000,
        "partnerCommissionRate": 0.12,
        "deepLink": "https://myrealtrip.example/offer/1002",
    },
    {
        "offerId": "MRT-BUS-2001",
        "title": "Busan Coastal Day: Gamcheon, Haedong Yonggungsa, Market",
        "description": "Colourful hillside village, seaside temple, and Jagalchi fish market.",
        "region": "Busan",
        "category": "tour",
        "price": 72000,
        "partnerCommissionRate": 0.10,
        "deepLink": "https://myrealtrip.example/offer/2001",
    },
    {
        "offerId": "MRT-JEJU-3001",
        "title": "Jeju Island East Course Private Car",
        "description": "Seongsan Ilchulbong, Manjanggul lava tube, Seopjikoji.",
        "region": "Jeju",
        "category": "activity",
        "price": 120000,
        "partnerCommissionRate": 0.08,
        "deepLink": "https://myrealtrip.example/offer/3001",
    },
    {
        "offerId": "MRT-AIR-9001",
        "title": "GMP-CJU one-way (LCC)",
        "description": "Gimpo to Jeju, low-cost carrier. Deep-link booking only.",
        "region": "Seoul",
        "category": "air",
        "price": 55000,
        "partnerCommissionRate": 0.02,
        "deepLink": "https://myrealtrip.example/air/9001",
        "instantConfirm": False,
    },
]

MOCK_OFFERS = [MRTOffer(**row) for row in _RAW]
MOCK_BY_ID = {o.offerId: o for o in MOCK_OFFERS}
