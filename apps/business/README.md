# C-Cube Business (B2B)

Separate B2B travel-management application (spec §1 / §14). Shares the TravelOS
backend but keeps its own UX and workflow.

## What's here (Phase 7 skeleton)

`index.html` — a **workflow scaffold**, served at `GET /business` (debug open;
`B2B_MANAGER` / `ADMIN` bearer token otherwise). It drives the spec §14
pipeline end-to-end against real backend data:

```
Company (거래처)  →  Request  →  AI analysis  →  Quote  →  Proposal
        →  Approval + Booking  →  Operation  →  Settlement
```

Backend: [`backend/business/`](../../backend/business/) (`BusinessService`),
[`database/models/business.py`](../../database/models/business.py) (companies,
travel_requests, quotes, quote_items, proposals — migration `0002`),
[`backend/api/routers/business.py`](../../backend/api/routers/business.py).

Reuses `SearchService` / `PricingService` / `BookingService` / `JourneyEngine` —
nothing is re-implemented.

## Module map — spec §14 ↔ ShareValue Smart BM

Driven by [docs/supplier-analysis/synthesis.md §C2](../../docs/supplier-analysis/synthesis.md).
`GET /business/api/modules` returns the live status; the dashboard's
**Module map** tab renders it.

**Implemented now**: Companies / 거래처 (with per-account fare overrides),
Requests + keyword analysis, Quotes + quote_items (commercial breakdown per
line), Proposals + approve→booking, Settlement summary (supplier / customer /
margin totals per account).

**Planned** (later phases): 변경요청 관리 (CHANGE_REQUESTED state-machine lane —
synthesis §A5), charter / group block (reuse ShareValue air group path),
BSP / DSR / ADM-ACM, invoice + itinerary send, traveller insurance enrolment,
PG payment + receivables + commission payable, **BTMS corporate portal +
expense approval**, white-label config per client, Kakao 알림톡 / email templates.

## Known gaps (skeleton)

- **Quote vs booking price reconciliation** — the quote prices `pax ×
  per-person × negotiated markup`; `approve_and_book` currently drives
  `BookingService` with the default commercial engine and unit pricing, so the
  per-booking numbers differ from the quote line. Settlement uses the quote
  totals (the B2B commercial truth). Threading pax + corporate context through
  `BookingService` is a later refinement.
- AI requirement analysis is keyword extraction — the AI engine replaces it.
- No auth/login UI; non-debug access needs a service token.

Do **not** add Companion or SITE/DMC workflows here (spec §14).
