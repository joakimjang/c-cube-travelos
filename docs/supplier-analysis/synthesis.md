# Synthesis — what the three sites mean for C-Cube

Actionable output of the [supplier analysis](README.md). Three parts:
**A. canonical model deltas**, **B. adapter mapper field lists**,
**C. per-frontend implications**.

Nothing here changes production behaviour yet — it's the design input for
Phases 2–6 and for the Companion / Business / SITE frontends.

---

## A. Canonical model deltas

Current models: [`integrations/base/models.py`](../../integrations/base/models.py).
Proposed additions, each tagged with why:

### A1. `Product` — from `list[str]` inclusions to a structured shape

TravelShop's detail page is **not** a flat "what's included" list. Proposed:

```python
class InclusionGroup(BaseModel):
    kind: Literal["guide", "meals", "transport", "entrance", "accommodation", "other"]
    items: list[str]
    attributes: dict[str, Any] = {}     # {"language": "English", "dietary": ["halal"]}

class RouteStop(BaseModel):
    order: int
    name: str
    geo_path: list[str]                 # ["Europe", "Turkey", "Nevsehir"]
    role: Literal["start", "stop", "end"] = "stop"

class Pickup(BaseModel):
    location: str
    time: str | None                    # "04:30"

class ItineraryDay(BaseModel):
    day: int
    title: str
    blocks: list[dict[str, str]]        # [{"when": "Morning", "text": "..."}]

class ReviewSummary(BaseModel):
    rating: float
    count: int
    sources: list[str] = []             # ["Google", "TripAdvisor"]
```

New `Product` fields:

| field | type | source | why |
|-------|------|--------|-----|
| `inclusion_groups` | `list[InclusionGroup]` | TS | replace flat `inclusions` for tours |
| `route` | `list[RouteStop]` | TS | multiday tours have an ordered route |
| `pickup` / `dropoff` | `Pickup \| None` | TS, MRT (transfers) | needed for the day plan + logistics |
| `itinerary` | `list[ItineraryDay]` | TS | Companion journey rendering |
| `attributes` | `dict[str, str]` | TS | max_group_size, physical_level, guiding_method, departure_type, age_requirement, operated_in |
| `service_type` | `Literal["group","private","either"]` | TS, MRT | group vs private is a booking choice |
| `pricing_basis` | `Literal["per_person","per_vehicle","per_group"]` | MRT | MRT prices many products per-vehicle |
| `instant_confirmation` | `bool` | MRT (`즉시 확정`) | booking UX (confirm now vs request) |
| `reviews` | `ReviewSummary \| None` | TS, MRT | ranking + trust signal |
| `tags` | `list[str]` | TS, MRT | already have `metadata` — promote to first class |
| `deposit_policy` | `str \| None` | TS ("25% until 30 days") | Business quotes, Companion payment step |

### A2. Availability — add a **departure** model alongside the slot model

`AvailabilityWindow` (date + slots + times) fits day activities. Multiday tours
are **departure-based**:

```python
class Departure(BaseModel):
    departure_id: str
    start_date: date
    end_date: date
    service_type: Literal["group", "private"]
    price: Money                        # per pricing_basis
    seats_left: int | None
    booking_deadline: datetime | None
```

`AvailabilityResponse` gets `departures: list[Departure]` (either/or with
`windows`).

### A3. `CancellationPolicy` — make the rule machine-readable

TravelShop's policy is uniformly "free cancellation up to N days before". MRT
uses a `무료취소` flag. Proposed:

```python
class CancellationPolicy(BaseModel):
    refundable: bool
    free_until_days_before: int | None = None    # TS: 30
    free_until: datetime | None = None           # absolute, computed per booking
    tiers: list[dict[str, Any]] = []             # [{"days_before": 7, "refund_pct": 50}]
    description: str | None = None
```

### A4. Flight domain — small additions

| field | on | source |
|-------|-----|--------|
| `FlightSearchRequest.direct_only: bool` | request | MRT `직항` toggle |
| `FlightOffer.ticket_type: Literal["regular","lcc","charter","group_block"]` | offer | ShareValue |
| `FlightOffer.fare_context: dict` | offer | ShareValue per-account / per-site fares (§34) |

### A5. Booking state machine — add a change-request lane

ShareValue Smart BM has **변경요청 관리** as a first-class flow, separate from
cancellation. Add to [`booking/state_machine.py`](../../backend/booking/state_machine.py):

```
CONFIRMED ─► CHANGE_REQUESTED ─► CHANGE_PRICED ─► CONFIRMED   (re-confirm)
                              └► CHANGE_REJECTED ─► CONFIRMED
```

### A6. Commercial layer — per-account fares

ShareValue's `거래처별 운임` and Business's corporate clients mean the
`CommercialRule` matcher (already has `corporate_client_id`) needs a companion
concept of **negotiated net fares** per account, not just markup rules. Add a
`NegotiatedRate` store keyed by `(source, corporate_client_id, product_type)`.

---

## B. Adapter mapper field lists

What each adapter's `mapper.py` must produce once real APIs are connected.
(`TODO: VERIFY_EXTERNAL_API` — field names below are the *canonical target*,
not the vendor's.)

### B1. `integrations/travelshop/mapper.py`

`to_product`: id, source, source_product_id, product_type (TOUR/ACTIVITY/
TRANSFER/PACKAGE/EVENT), title, description, breadcrumb→(country, city,
category), duration, images, **attributes** (7 keys), **route**, **pickup/
dropoff**, **itinerary**, **inclusion_groups**, exclusions, **cancellation_policy
(days-before)**, **deposit_policy**, **reviews**, tags, currency=EUR, base_price.

`to_availability`: **departures[]** (start/end date, service_type, per-person
price, seats) — from the "Group Tour Departures" list.

`SearchRequest` → vendor params: query, destination, **duration_bucket**,
**departure_month**, **start_city / end_city**, **operated_language**,
category (hierarchical id), price_band, **age_band**.

### B2. `integrations/myrealtrip/mapper.py`

`to_product`: id, source, source_product_id, product_type, title (strip
`[tag]` prefixes into `tags`/`attributes`), region, images, **pricing_basis**
(per_person / per_vehicle), **instant_confirmation**, **cancellation** (from
`무료취소` flag), rating+count, currency=KRW, base_price, `metadata.deep_link`.

Verticals map to `product_type`: 투어·티켓→ACTIVITY/EVENT, 숙소→HOTEL,
패키지→PACKAGE, 항공→FLIGHT (separate air path), 렌터카→TRANSFER (or new
`RENTAL_CAR`), eSIM→ (new `CONNECTIVITY` or DMC_SERVICE / out of scope).

`FlightSearchRequest` → MRT flights params: routeType, origin, destination,
depart/return, pax, cabin, **direct_only**.

**Open question for §34**: does the Partner API return bookable inventory or
deep-links only? Our mock adapter currently declares `booking=False`.

### B3. `integrations/sharevalue/mapper.py`

Air only. `to_offer`: source, offer_id, validating_carrier, segments, baggage,
fare_family, **ticket_type**, currency, total_price, **ticketing_deadline**
(the "결제시한"), fare_timestamp, **fare_context** (거래처/site), booking_caps
(can_ticket depends on auto-ticketing add-on + PCC).

Booking flow mirrors ShareValue's: search → price → **PNR** → (auto-)ticket →
DSR record. Cancellation/refund → 환불 DSR. Change → 변경요청.

`SupplierCapabilities` for the live adapter depends on the **plan tier**
(EASY/WITH/PRO vs API/CUSTOM) and add-ons — encode in `SupplierIntegration`.

---

## C. Per-frontend implications

### C1. Companion (consumer FIT) — `apps/companion/`

| Observation | Companion change |
|---|---|
| TS itinerary = day → time-of-day blocks | Journey / Today screens should render `itinerary.blocks`, not just a title list (our prototype currently shows title-only) |
| TS pickup/dropoff + times | "Today" screen already mocks a timeline — feed it real `pickup.time` + itinerary blocks |
| TS "Group Tour Departures" (fixed dates) | Q3 "언제 떠나세요?" must reconcile with **available departures**, not free date entry, for departure-based products |
| TS service_type group/private | offer a "make it private" toggle on journey items (TS supports it on every group tour) |
| MRT `무료취소` / `즉시 확정` badges | show these badges on journey + booking cards — they're the trust signals users scan for |
| MRT per-vehicle pricing | Companion price display must say "차량당" vs "1인당"; `estimated_total` math depends on `pricing_basis` |
| MRT killed its own 맞춤여행 | the Companion differentiator has to be the **Traveller DNA + cross-supplier orchestration**, not "we plan trips" alone |
| TS reviews (Google/TripAdvisor) | surface `reviews.rating (count)` on every card (prototype omits it) |
| TS deposit "25% until 30 days" | Booking step needs a "pay deposit now / full later" path, not just full payment |

### C2. C-Cube Business (B2B) — `apps/business/`

ShareValue Smart BM is a near-complete blueprint. Map the spec §14 module list
onto the Smart BM groups:

| Spec §14 module | Smart BM equivalent | Add from Smart BM |
|---|---|---|
| Customers / Companies | 고객 관리 (개인/거래처 회원) | **bulk import** of existing customers |
| Requests → Quotes → Proposals | (implicit in 예약·판매) | **변경요청 관리** as its own object |
| Bookings / Flights | 예약 관리 · 항공 예약 요청 관리 | 전세기/단체항공 (charter/group block) |
| Payments / Invoices | PG 결제·입출금 · 인보이스·일정표 발송 | **traveller insurance enrolment** |
| Settlement | 정산서 생성 · 판매/환불 관리 | **BSP: 발권/환불 DSR, BSP 빌링, ADM/ACM** |
| Reports | 발권/환불 통계 | receivables (`미수`) + commission payable (`지급 커미션`) dashboards |
| — (new) | 기업고객 BTMS | **corporate portal + expense approval + employee mgmt** |
| — (new) | 홈페이지 관리 | white-label config (logo, banner, terms/notice/FAQ templates) per corporate client |
| — (new) | 카카오 알림톡 템플릿 | messaging templates (Kakao / email) as a config surface |

The **admin dashboard we just built** (`/admin`) is the internal-ops view;
Business needs the **agent-facing** version of many of the same panels
(bookings, settlement, receivables) scoped to a corporate client.

**Status (migration `0004`, `OpsService`):** ✅ 변경요청 관리, 고객문의 및 답변,
인보이스·일정표·바우처, 여행자 보험, 결제·입출금 원장 + 미수 + 지급 커미션,
정산서, 메시지 템플릿, white-label config, bulk import — all wired to the
`/business` dashboard (Operations / Settlement / Templates tabs). ⏳ still need
air: 항공 예약 요청, 전세기·단체, BSP DSR/빌링/ADM-ACM; and real PG + BTMS.

### C3. C-Cube SITE / DMC — `apps/site/`

- ShareValue's **charter & group block** (전세기, 거래처 블록, 판매 탑승자목록)
  is exactly SITE's Flight Manifest + Hotel Block need — reuse the air
  adapter's group path.
- **Rooming list / flight manifest / passenger list** = ShareValue's
  `판매 탑승자목록`. Same data object, different label.
- TS's private-tour + custom-request flow is the closest public analogue to
  SITE's RFP → program design.
- Per-account net fares (거래처별 운임) → SITE contract pricing per corporate
  client.

**Status (migration `0005_site`, `SiteService`):** ✅ RFP + objective/theme
analysis, AI program design (Search + Pricing across Hotel/Transport/Event/
Experience + direct Guide/VIP/Dining lines), component editor + reprice,
`GroupBlock` (hold → confirm), `GroupParticipant` → rooming list + flight
manifest, per-supplier `SupplierContract` (deposit/balance, DRAFT→SENT→SIGNED→
PAID), `contract_program` (group booking via `BookingService` + client
receivable / supplier payable via the Business `OpsService` ledger), on-site
run-sheet, `PostTripReport` (planned vs contracted vs paid + NPS). All wired to
the `/site` dashboard. ⏳ still need air: 전세기 좌석 블록 / flight components,
and the real AI program designer.

---

## D. Priority order (feeds Phase 2–6)

1. **Model**: A1 (`Product` structure) + A2 (departures) — ✅ applied
   (`integrations/base/models.py`); TravelShop + MyRealTrip mappers enriched.
2. **Frontend**: ✅ C1 in the Companion prototype (review cards, badges,
   reviews, pickup, itinerary expand, deposit note, Today timeline);
   ✅ C2 module map + workflow skeleton in `/business`.
3. **Flight**: A4 (`direct_only`, `ticket_type`) — small, do with ShareValue Phase 4.
4. **State machine**: A5 (change-request lane) — ✅ applied
   (`CONFIRMED → CHANGE_REQUESTED → CHANGE_PRICED → CONFIRMED`); Business
   "변경요청 관리" wired (`ChangeRequest` + `OpsService`, migration `0004`).
5. **Commercial**: A6 (negotiated rates) — partially in (`Company.fare_overrides`);
   thread pax + corporate context through `BookingService` so quote and booking
   numbers reconcile.

## E. §34 questions this analysis can now pre-fill

- **ShareValue**: API/CUSTOM plan exists · PCC required · agency is ticketing
  agent · BSP settlement · post-ticketing commission · BTMS for corporate ·
  white-label yes. → the call is about **plan tier, monthly fee, auto-ticketing,
  and API scope**, not whether an API exists.
- **MyRealTrip**: the one blocking question is **bookable API vs deep-link**;
  everything else (content, images, categories, KRW, Korean-guide focus) is
  observable.
- **TravelShop**: consumer site only — no B2B/API surface is public, so the
  §34 conversation starts from zero on commercial terms and API model.

---

## F. Strategic read — the space MyRealTrip vacated

MyRealTrip shut down its custom-travel product. The failure was **not** "trip
planning doesn't work"; it was three specific things (see `myrealtrip.md`):

1. **Product structure** — packaged tours, not composable units.
2. **Supply/cost structure** — resident driver-guides (차량+가이드 겸업):
   expensive, unscalable, narrow catalogue. Not a self-directed model.
3. **Demand timing** — too few travellers wanted preference-driven, self-guided
   trips *then*.

What changed: 6–7 years of travel bloggers / YouTubers produced a large **Gen-Z
cohort that already travels DIY** — same route-your-own-day behaviour, at scale.
The demand MRT was early for now exists.

**C-Cube's position:**

| MRT's failure mode | C-Cube's counter |
|---|---|
| packaged tours | **granular supply** — activities, transfers, tickets, local experiences as composable canonical `Product`s (A1 makes them rich enough to schedule) across TravelShop + MyRealTrip + others |
| driver-guide cost base | **self-directed traveller** — Companion + on-the-ground logistics (pickup times, itinerary blocks, transfers), not a paid human escort per trip |
| narrow catalogue | **supplier orchestration** — the strategic asset is the aggregation layer, suppliers are interchangeable (spec §32) |
| weak demand | **Gen-Z FIT with strong preferences** is the explicit target (spec §1) |

### Companion's ceiling — "professional docent + 길라잡이", not a helper

The target is **not** an assistant / itinerary helper. It is:

1. **A professional docent (전문 도슨트) at every stop.** When the traveller
   arrives somewhere or starts an experience, the Companion delivers a
   museum-docent-grade explanation of *that specific place / object / moment* —
   with **photos**, **voice narration**, and **other travellers' first-hand
   accounts (체험담)** woven in. Not a Wikipedia paragraph; the "stand here,
   look at that, here's why it matters, here's what people miss" layer.

2. **A 길라잡이 that goes everywhere with you.** Shopping (what's worth it, how
   to bargain, what's a tourist trap), food (order this, not that; how locals
   eat it), **wayfinding** (turn-by-turn, which exit, which platform), and a
   **local-customs layer** — habits, etiquette, distinctive daily-life patterns,
   what will surprise you and why.

3. **Present, not just pre-planned.** The docent + 길라잡이 run **during** the
   trip against real state — where the traveller actually is, what's open, what
   they already saw, their DNA and prior trips.

If this crosses the *better than a good private guide* line, the addressable
market steps up (people who would never hire a guide, and destinations where
good guides don't exist), not just C-Cube's share of it.

### What that implies for the model / engine

| Need | Where it lands | State |
|------|----------------|-------|
| POI-level content (script per stop/object, not per product) | `PointOfInterest` + `DocentNote` (`backend/content/`); `Product.route[].poi_ref` | ✅ scaffolded (migration `0003`, `/content/*`, mock Istanbul content) |
| audio narration | `DocentNote.audio_url` (TTS / recorded), per-locale | ✅ field present; `audio_url=None` until generation phase |
| photos tied to a viewpoint | `DocentMedia.vantage` (where to stand) | ✅ scaffolded |
| "체험담" — traveller accounts, curated | `DocentNote.review_excerpts` (short, attributed, on-topic) | ✅ scaffolded |
| shopping / food / etiquette / wayfinding / customs | `LocalGuide` keyed by `(city, topic)` | ✅ scaffolded (`/content/cities/{city}/guide/{topic}`) |
| every claim attributed — never invented (spec §12) | `Attribution` on `DocentNote.sources` / `GuideEntry.sources` | ✅ enforced in the model + tests |
| journey card links to its docent | `JourneyItem.docent_poi_ref` in `/journeys/propose` | ✅ wired (`JourneyEngine` + `ContentService`) |
| runs live, position-aware | AI engine gets a "you are here / seen X" context object | ⏳ later |
| offline-capable | per-journey content bundle (audio + text + maps) cached on device | ⏳ later |

The foundation carries the seams: `Product` structure (A1 — route, pickup,
itinerary blocks), the AI engine that never invents facts (spec §12), the
`CONSIDER` block in the proposal, the Today timeline from real pickup +
itinerary data, and now the `backend/content/` layer. The docent / 길라잡이
work is **additive content + sourcing**, not a rewrite — what's left is real
POI ingestion, curation, TTS, and the live position-aware context.
