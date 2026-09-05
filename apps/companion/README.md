# C-Cube Companion

Consumer-facing AI personalized FIT travel app (spec §1 / §13).

    Home → Trip Interview (10 short-answer questions) → Traveller DNA
         → 여행 추천하기 (4 candidate schedules) → Journey Detail
         (grounded rationale + swappable alternates + live cost)
         → 상품예약 대기 → Flight Search/Book (ShareValue) → My Journey
         (final combined flight + itinerary schedule)

## Product vision (beyond this prototype)

The Companion is aimed at **"professional docent + 길라잡이"**, not an itinerary
helper — a museum-docent-grade explanation of every place/experience (photos,
voice narration, other travellers' 체험담) plus a live pathfinder for shopping,
food, wayfinding and local customs. It attacks the space MyRealTrip's
custom-travel product vacated. See
[docs/supplier-analysis/synthesis.md §F](../../docs/supplier-analysis/synthesis.md).
The content layer for it is **scaffolded** — `backend/content/`
(`PointOfInterest` / `DocentNote` / `LocalGuide`), served at `/content/*`,
with mock Istanbul content. Journey items carry `docent_poi_ref`, and the
"여행 추천하기" detail screen now surfaces `DocentNote.highlights`/`.dont_miss`
directly as Kick-spot / 주의사항. Real POI ingestion / curation / TTS is the
next content phase.

## What's in this directory

`index.html` — **Companion V1, reconstructed from the design canvas**
("C-Cube Journey Companion (Android)") and wired to the C-Cube TravelOS API.

It is a **developer scaffold**: a single self-contained HTML file, served by the
backend at `GET /companion` when `CCUBE_DEBUG=true`. The shipping Companion app
will be a separate codebase (React Native / native Android); this exists so the
end-to-end journey can be exercised against real backend data today.

### Trip Interview — one short-answer question per screen

10 questions (9 for a solo traveller — "who's coming" is skipped), each a pick
or a number so the interview stays quick without giving up signal. The
traveller is never asked to name a destination — the mock catalogue is
Istanbul-only for now (see "Known gaps"), so C-Cube silently targets it and
the interview instead spends its questions on *how* to travel, not *where*:

1. 어떤 여행을 꿈꾸시나요? (dream trip type, multi-select + free text)
2. 몇 명이 함께 하나요? (party size)
3. 누구랑 함께 가세요? (relation — skipped when party size is 1)
4. 계획하고 있는 일정을 알려주세요 (출국일 / 귀국일 / 출발하는 곳— duration is
   derived from the two dates; origin feeds the flight search step later)
5. 1인당 여행 예산 (feeds `SearchRequest.budget_max`, so it actually shapes
   ranking, not just displayed)
6. 필요한 호텔 객실 (room mix)
7. 동반자 중 도움이 필요한 분이 있나요? (accessibility / care needs)
8. 이번 여행이 특별한 이유 (free text)
9. 특별한 음식 취향이 있으신가요? (dietary)
10. 피하고 싶은 것 (avoid — long walking, hiking, long transfers, crowded
    walking tours) → **여행 추천하기**

`POST /journeys/propose-variants` (`backend/api/routers/journeys.py`) carries
every field through to `TravellerProfile` (`backend/travellers/dna.py`).
**Pace / walking level / comfort** are derived server-side from the dream
type + relation + avoid answers (`derive_traits`), not a client-side lookup
table. The Traveller DNA screen renders a `traveller_profile` "여행 조건 요약"
card so the traveller can confirm what was captured.

Dietary / accessibility / room needs are captured and returned for display and
SITE/Business hand-off, but **do not yet filter or rank supplier products** —
the mock inventory carries no reliable attribute data to back a compliance
claim (never invent, spec §12). That's a documented seam, not an oversight.

### 여행 추천하기 — 4 candidate schedules, then book

`JourneyEngine.propose_variants` (`backend/ai/journey_engine.py`) runs **one**
search and produces 4 differently-themed schedules from the same pool —
균형 잡힌 / 취향 저격 / 가성비 좋은 / 프리미엄 일정. With a small mock catalogue
they can share items; density (1 vs 2 items/day) is varied by theme so totals
genuinely diverge rather than just reshuffling the same set.

Tapping a card opens **Journey Detail**:
- **추천 이유** — templated from the interview answers actually given (dream
  types, special occasion, avoid) — never a generic marketing line
- **장점** — templated from real item flags (free cancellation, instant
  confirmation, average review rating)
- **Kick-spot / 눈여겨 볼 점·주의사항** — `DocentNote.highlights` / `.dont_miss`
  where a stop has docent content (today: 2 Istanbul POIs); silently omitted
  elsewhere rather than invented
- **식도락** — `LocalGuide(topic=food)` entries for the destination
- Each day's item is a `<select>` of that slot's real alternates (same
  product_type, drawn from the same search pool) — swapping recomputes the
  total **live, client-side**, no extra round trip

"이 일정으로 진행하기" → **상품예약 대기**: the chosen schedule is held, not yet
booked, while the flight is confirmed first.

### Flights (ShareValue) → final combined schedule

"항공편 확인하기" calls `POST /flights/search` (origin from the interview,
mapped through a small city→IATA table; defaults to ICN if unrecognised) and
lists real `FlightOffer`s. Confirming one calls `POST /flights/book`
(`backend/flights/booking.py`) — **ShareValue's mock adapter**, the same one
already in the registry; this is explicitly *not* a live external connection
(spec's live-supplier-integration work is intentionally on hold). The fare is
revalidated immediately before ticketing, exactly like the generic booking
pipeline — a price move parks the booking in `PRICE_CHANGED` rather than
silently re-ticketing.

Once the flight is `TICKETED`, the held itinerary items go through the
existing per-item booking pipeline (`POST /bookings`, real price-check →
processing → confirm). **My Journey** then shows the "최종 여행 스케줄표": a
flight card (carrier, route, PNR, ticketing status) on top of the confirmed
day-by-day itinerary.

> When the production design is exported (or the `.dc.html` artboards are
> handed over), replace this file with the real build — the `/companion`
> route and the backend contract below stay the same.

## Backend contract (same for the real app)

| Step | Endpoint |
|------|----------|
| Trip Interview → DNA + 4 schedules | `POST /journeys/propose-variants` |
| (legacy) single-proposal flow      | `POST /journeys/propose` |
| Price review (per item)            | `GET /products/{id}/price` |
| Flight search                      | `POST /flights/search` |
| Flight booking (ShareValue mock)   | `POST /flights/book` + `Idempotency-Key` header |
| Item booking                       | `POST /bookings` + `Idempotency-Key` header |
| Booking status                     | `GET /bookings/{reference}` / `GET /flights/bookings/{reference}` |

Do **not** add B2B or SITE/DMC workflows to this app (spec §13).

## Reflected from the supplier analysis (`docs/supplier-analysis/`)

The Journey Detail + Booking + Today screens surface the structure seen on
TravelShop / MyRealTrip:

- per-item **badges**: 무료취소 (free cancellation), 즉시확정 (instant
  confirmation), 그룹·프라이빗 선택 (service type)
- **review** stars — `★ 4.8 (214)` from `Product.reviews`
- **pricing basis** label — `$44 / 인` vs `/ 차량` vs `/ 그룹` (MRT prices
  many products per-vehicle)
- **pickup** location + time on the review card and the Today timeline
- **itinerary** — "상세 일정 보기" expands the day into time-of-day blocks
  (Morning / Afternoon …); the Today screen interleaves them
- **deposit option** note on Booking when a product has a prepayment policy
  ("25% until 3 days before")

## Known gaps vs. the design (intentional — foundation phase)

- **The 4 recommended schedules are 4 selection strategies over one Istanbul
  catalogue, not 4 different destinations.** The mock supply is essentially
  single-city; genuine multi-destination recommendation needs a broader
  catalogue first (this is exactly the "wait on supplier API" constraint).
- The design shows multi-city **segments** (Istanbul 3N → Cappadocia 2N …);
  the foundation's `SearchService` returns individual **activities**, so the
  itinerary renders per-day activity groups instead. Segment planning is a
  later AI-engine scenario.
- **Departure-based availability** (TravelShop's "Group Tour Departures") —
  the `Departure` model exists (`integrations/base/models.py`) but the mock
  adapter still returns day-activity slots.
- Prices show in **USD** (mock TravelShop inventory) rather than KRW.
- Only TravelShop items are bookable end-to-end (MyRealTrip has no booking
  capability yet — spec §2.2).
- Kick-spot / 주의사항 / 식도락 content is only rich where docent/local-guide
  content has been authored (today: Istanbul). Other stops still get a
  grounded (not invented) rationale from the interview + product fields, just
  without the docent detail.
- Flight passengers are a placeholder ("Guest Traveller") — no passenger
  detail form yet.
