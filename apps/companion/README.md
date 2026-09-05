# C-Cube Companion

Consumer-facing AI personalized FIT travel app (spec §1 / §13).

    Home → Trip Interview (12 short-answer questions) → Traveller DNA
         → AI Journey Proposal → Journey Review → Booking → My Journey

## Product vision (beyond this prototype)

The Companion is aimed at **"professional docent + 길라잡이"**, not an itinerary
helper — a museum-docent-grade explanation of every place/experience (photos,
voice narration, other travellers' 체험담) plus a live pathfinder for shopping,
food, wayfinding and local customs. It attacks the space MyRealTrip's
custom-travel product vacated. See
[docs/supplier-analysis/synthesis.md §F](../../docs/supplier-analysis/synthesis.md).
The content layer for it is **scaffolded** — `backend/content/`
(`PointOfInterest` / `DocentNote` / `LocalGuide`), served at `/content/*`,
with mock Istanbul content. `/journeys/propose` items now carry
`docent_poi_ref`; a client fetches `GET /content/docent/{poi_ref}`. Real POI
ingestion / curation / TTS is the next content phase.

## What's in this directory

`index.html` — **Companion V1, reconstructed from the design canvas**
("C-Cube Journey Companion (Android)") and wired to the C-Cube TravelOS API.

It is a **developer scaffold**: a single self-contained HTML file, served by the
backend at `GET /companion` when `CCUBE_DEBUG=true`. The shipping Companion app
will be a separate codebase (React Native / native Android); this exists so the
end-to-end journey can be exercised against real backend data today.

Screens reproduced from the design: Landing · Trip Interview Q1–Q12
(destination / dream trip type / party size / who's coming / date / duration /
per-person budget / hotel rooms / accessibility needs / special occasion /
dietary / things to avoid) · Traveller DNA · AI Journey Proposal · Journey
Review · Booking · Booking Processing · My Journey (Booked) · Today. Visual
language: the "Modernist" theme (off-white, near-black, red `#e5401e`,
bordered blocks, Android phone frame).

### Trip Interview — one short-answer question per screen

12 questions (11 for a solo traveller — "who's coming" is skipped), each a
pick or a number so the interview stays quick without giving up signal:

1. 어디로 여행하고 싶으세요? (destination)
2. 어떤 여행을 꿈꾸시나요? (dream trip type, multi-select + free text)
3. 몇 명이 함께 하나요? (party size)
4. 누구랑 함께 가세요? (relation — skipped when party size is 1)
5. 언제 떠나세요? (date)
6. 얼마나 오래 여행하세요? (duration)
7. 1인당 여행 예산 (per-person budget — flight/transport, hotel, local
   bookings; feeds `SearchRequest.budget_max`, so it actually shapes ranking,
   not just displayed)
8. 필요한 호텔 객실 (room mix)
9. 동반자 중 도움이 필요한 분이 있나요? (accessibility / care needs)
10. 이번 여행이 특별한 이유 (free text)
11. 가려야 하는 음식 (dietary)
12. 피하고 싶은 것 (avoid — long walking, hiking, long transfers, crowded
    walking tours)

`POST /journeys/propose` (`backend/api/routers/journeys.py`) carries every
field through to `TravellerProfile` (`backend/travellers/dna.py`) and returns
a `traveller_profile` block the Traveller DNA screen renders back as a
"여행 조건 요약" card, so the traveller can confirm what was captured.
**Pace / walking level / comfort** are now derived server-side from the dream
type + relation + avoid answers (`derive_traits`) instead of a client-side
lookup table keyed by companion type — this closes the gap noted below.

Dietary / accessibility / room needs are captured and returned for display and
SITE/Business hand-off, but **do not yet filter or rank supplier products** —
the mock inventory carries no reliable attribute data to back a compliance
claim (never invent, spec §12). That's a documented seam, not an oversight.

> When the production design is exported (or the `.dc.html` artboards are
> handed over), replace this file with the real build — the `/companion`
> route and the backend contract below stay the same.

## Backend contract (same for the real app)

| Step | Endpoint |
|------|----------|
| Trip Interview → DNA → Proposal | `POST /journeys/propose` |
| Price review (per item)         | `GET /products/{id}/price` |
| Availability                    | `GET /products/{id}/availability` |
| Booking (per item)              | `POST /bookings` + `Idempotency-Key` header |
| Booking status                  | `GET /bookings/{reference}` |

Do **not** add B2B or SITE/DMC workflows to this app (spec §13).

## Reflected from the supplier analysis (`docs/supplier-analysis/`)

The Journey Review + Booking + Today screens now surface the structure seen on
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

- The design shows multi-city **segments** (Istanbul 3N → Cappadocia 2N …);
  the foundation's `SearchService` returns individual **activities**, so the
  itinerary renders per-day activity groups instead. Segment planning is a
  later AI-engine scenario.
- **Departure-based availability** (TravelShop's "Group Tour Departures") —
  the `Departure` model exists (`integrations/base/models.py`) but the mock
  adapter still returns day-activity slots, so Q3 "언제 떠나세요?" is still
  free date entry, not a departure picker.
- Prices show in **USD** (mock TravelShop inventory) rather than KRW.
- Only TravelShop items are bookable end-to-end (MyRealTrip has no booking
  capability yet — spec §2.2).
- ~~`TravelPace / Walking / Comfort` are inferred client-side~~ — **closed**:
  the interview now captures dream type / relation / avoid directly and
  `derive_traits` computes these server-side.
