"""SCAFFOLD_CONTENT — deterministic Istanbul docent + 길라잡이 content.

Hand-written stand-in so the layer is demonstrable. Real content is ingested /
generated (and attributed) in a later phase. `is_scaffold=True` on every item.
"""

from __future__ import annotations

from backend.content.models import (
    Attribution,
    DocentMedia,
    DocentNote,
    GuideEntry,
    GuideTopic,
    LocalGuide,
    POICategory,
    PointOfInterest,
    ReviewExcerpt,
)

POIS: list[PointOfInterest] = [
    PointOfInterest(
        ref="poi:istanbul:hagia-sophia",
        name="Hagia Sophia",
        city="Istanbul",
        country="TR",
        geo_path=["Europe", "Turkey", "Istanbul", "Sultanahmet"],
        category=POICategory.MONUMENT,
        summary="537 CE Byzantine cathedral, later mosque, museum, and mosque again.",
        seen_in_products=["travelshop:TS-IST-001"],
    ),
    PointOfInterest(
        ref="poi:istanbul:blue-mosque",
        name="Sultan Ahmed (Blue) Mosque",
        city="Istanbul",
        country="TR",
        geo_path=["Europe", "Turkey", "Istanbul", "Sultanahmet"],
        category=POICategory.RELIGIOUS,
        summary="Early-17th-century imperial mosque facing Hagia Sophia across a park.",
        seen_in_products=["travelshop:TS-IST-001"],
    ),
    PointOfInterest(
        ref="poi:istanbul:grand-bazaar",
        name="Grand Bazaar (Kapalıçarşı)",
        city="Istanbul",
        country="TR",
        geo_path=["Europe", "Turkey", "Istanbul", "Beyazıt"],
        category=POICategory.MARKET,
        summary="One of the world's oldest covered markets — 60+ streets, 4,000 shops.",
        seen_in_products=["travelshop:TS-IST-004"],
    ),
]

DOCENT_NOTES: list[DocentNote] = [
    DocentNote(
        poi_ref="poi:istanbul:hagia-sophia",
        locale="en",
        headline="Stand under the dome before you look at anything else",
        script=(
            "Walk to the centre of the nave and look straight up. The dome is 31 metres "
            "across and seems to float — the architects hid its weight in 40 windows around "
            "the base, so it reads as light rather than mass. That trick was 900 years ahead "
            "of its time. Now look at the four pendentives, the curved triangles in the "
            "corners: the seraphim on them were plastered over for centuries and uncovered "
            "only recently. To your right, the mihrab sits slightly off the building's axis "
            "— it points to Mecca, not to the old apse."
        ),
        highlights=[
            "The 'floating' dome and its ring of windows",
            "Deesis mosaic in the upper south gallery (worth the climb)",
            "The Viking runes scratched into a marble parapet upstairs",
        ],
        dont_miss=[
            "Most visitors never go up to the gallery — that's where the best mosaics are.",
            "The 'weeping column' near the entrance: locals still queue to touch it.",
        ],
        audio_url=None,  # SCAFFOLD_CONTENT — TTS generated later
        duration_seconds=150,
        media=[
            DocentMedia(
                kind="photo",
                url="https://img.example/poi/hagia-sophia-dome.jpg",
                caption="The dome from the centre of the nave",
                vantage="Centre of the ground floor, facing up",
            )
        ],
        review_excerpts=[
            ReviewExcerpt(
                text="Go early — by 10am the queue for the gallery stairs is 30 minutes.",
                source="Google",
                rating=5.0,
            ),
        ],
        sources=[
            Attribution(
                text="Dome span and window count",
                source="UNESCO World Heritage nomination file, Historic Areas of Istanbul",
            ),
        ],
    ),
    DocentNote(
        poi_ref="poi:istanbul:grand-bazaar",
        locale="en",
        headline="Learn the layout before you're lost in it",
        script=(
            "The bazaar is a grid, not a maze — the trick is the two main streets. "
            "Kalpakçılar Caddesi runs the length of it and is where the gold shops are; "
            "Sipahi Sokak crosses it and is older, quieter, and where the antique dealers "
            "sit. Trades still cluster by street, a medieval guild habit: one lane for "
            "lamps, one for leather, one for carpets. If you want to leave, walk downhill — "
            "every exit is at the edge and the ground slopes toward them."
        ),
        highlights=[
            "The İç Bedesten — the fortified stone core, oldest part, best jewellery",
            "Şark Kahvesi — a working coffee house used by dealers, not tourists",
        ],
        dont_miss=[
            "The hans (courtyard workshops) behind the shops — Zincirli Han for silver.",
        ],
        duration_seconds=110,
        review_excerpts=[
            ReviewExcerpt(
                text="First price is roughly double. Smile, name half, meet near the middle.",
                source="TripAdvisor",
            ),
        ],
        sources=[
            Attribution(
                text="Guild-by-street organisation",
                source="Çelik Gülersoy, 'The Story of the Grand Bazaar'",
            )
        ],
    ),
]

LOCAL_GUIDES: list[LocalGuide] = [
    LocalGuide(
        city="Istanbul",
        topic=GuideTopic.SHOPPING,
        locale="en",
        intro="Bargaining is expected in the bazaars, fixed-price everywhere else.",
        entries=[
            GuideEntry(
                title="Where prices are fixed vs. negotiable",
                body="Grand Bazaar, Spice Bazaar and street stalls: negotiable. Malls, "
                "supermarkets, chain shops, museum stores: fixed. Carpet and jewellery "
                "shops: always negotiable, often steeply.",
                tips=[
                    "Pay cash for a better price; cards add ~3-5%.",
                    "Walking away is the strongest move — you'll usually be called back.",
                ],
            ),
            GuideEntry(
                title="Tax refund",
                body="Non-residents can claim VAT back over ~₺500 in one shop that offers "
                "Global Blue / tax-free forms. Get the form in-store, stamped at the "
                "airport before check-in.",
            ),
        ],
    ),
    LocalGuide(
        city="Istanbul",
        topic=GuideTopic.FOOD,
        locale="en",
        intro="Eat where the turnover is high; the best simit and balık ekmek are from carts.",
        entries=[
            GuideEntry(
                title="Order like a local",
                body="Breakfast (kahvaltı) is a spread, not a dish — order 'serpme kahvaltı' "
                "for two. Tea (çay) comes after, not with. For kebab, 'Adana' is spicy, "
                "'Urfa' is not.",
                tips=["Lokantas (steam-table places) are cheapest and fast at lunch."],
            ),
            GuideEntry(
                title="Balık ekmek at Eminönü",
                body="Fish sandwich from the boats at the Galata Bridge foot. Squeeze the "
                "lemon, add the raw onion and the pul biber (pepper flakes) on the table.",
            ),
        ],
    ),
    LocalGuide(
        city="Istanbul",
        topic=GuideTopic.ETIQUETTE,
        locale="en",
        intro="Mosques are working places of worship, not monuments — dress and time matter.",
        entries=[
            GuideEntry(
                title="Visiting a mosque",
                body="Shoes off (bags provided), shoulders and knees covered, women cover "
                "hair (scarves lent at the door). Avoid the five prayer times and all of "
                "Friday midday. Don't photograph people praying.",
            ),
            GuideEntry(
                title="Small things",
                body="Tea offered by a shopkeeper is hospitality, not obligation — accepting "
                "doesn't commit you to buy. Tipping ~10% in restaurants; round up for taxis.",
            ),
        ],
    ),
]

POI_BY_REF = {p.ref: p for p in POIS}
DOCENT_BY_KEY = {(d.poi_ref, d.locale): d for d in DOCENT_NOTES}
GUIDE_BY_KEY = {(g.city.lower(), g.topic, g.locale): g for g in LOCAL_GUIDES}
