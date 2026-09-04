# C-Cube Companion

Consumer-facing AI personalized FIT travel app (spec §1 / §13).

    Home → Trip Interview → Traveller DNA → AI Journey Proposal
         → Journey Review → Booking → My Journey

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

Screens reproduced from the design: Landing · Trip Interview Q1–Q5
(destination / companions / date / duration / interests) · Traveller DNA ·
AI Journey Proposal · Journey Review · Booking · Booking Processing ·
My Journey (Booked) · Today. Visual language: the "Modernist" theme
(off-white, near-black, red `#e5401e`, bordered blocks, Android phone frame).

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
- `TravelPace / Walking / Comfort` are inferred client-side from the
  "누구와 함께" answer; the interview will capture them directly later.
- Only TravelShop items are bookable end-to-end (MyRealTrip has no booking
  capability yet — spec §2.2).
