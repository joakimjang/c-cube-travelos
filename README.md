# C-Cube TravelOS

API aggregation & orchestration layer behind **C-Cube Companion**, **C-Cube
Business** and **C-Cube SITE/DMC**. Suppliers (TravelShop, MyRealTrip,
ShareValue) sit behind adapters; the backend decides what is real, available,
bookable and payable; the AI engine decides what is relevant.

> This repository is the **Phase 0 + "First Codex Task" foundation** (spec §26 /
> §30). It runs entirely on **mock** supplier adapters — no production
> credentials, no live external calls.

## What's here

```
apps/            companion | business | site         (reserved mount points)
backend/
  api/           FastAPI app, routers, middleware, error envelope
  core/          config, structured logging + redaction, cache, correlation id
  auth/          JWT, password hashing, RBAC roles + dependencies
  suppliers/     registry (feature-flagged) + Source Routing Engine
  search/        SearchService — fan-out, dedupe, rank, commercial layer
  pricing/       PricingService + configurable CommercialRuleEngine
  booking/       BookingService + booking state machine + idempotency
  flights/       FlightSearchService (fare timestamp / revalidation safeguards)
  ai/            JourneyEngine (never calls suppliers, never invents facts)
  travellers/    Traveller DNA (Companion V1 concept preserved)
integrations/
  base/          SupplierAdapter + AirSupplierAdapter contracts, canonical models,
                 error taxonomy, capability declaration
  travelshop/    global tours & activities   (mock + live skeleton)
  myrealtrip/    Korea inventory              (mock + live skeleton, no booking yet)
  sharevalue/    air specialist              (mock + live skeleton)
database/        SQLAlchemy models + Alembic migrations
tests/           unit | contract | integration | e2e
```

Architecture rationale and the delta from the spec: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
Supplier-site structure analysis + canonical-model / frontend deltas:
[docs/supplier-analysis/](docs/supplier-analysis/).

## Local setup

Requires Python 3.11+. [`uv`](https://docs.astral.sh/uv/) recommended.

```bash
uv venv
uv pip install ".[dev]"
cp .env.example .env
```

The repo root is on `sys.path` via `pythonpath` (pytest) / `prepend_sys_path`
(alembic) / cwd (uvicorn), so an editable install is not required.

> **Windows + non-ASCII repo path:** if the path to this repo contains
> non-ASCII characters (e.g. Hangul), set `PYTHONUTF8=1` in the environment so
> Python reads `.pth`/`.py` files as UTF-8. Add it to your shell profile or a
> `.env`-style loader for the venv.

### Run the tests (no infra needed — uses in-memory SQLite)

```bash
pytest
```

### Run the API against Postgres + Redis

```bash
docker compose up -d db redis
uv run alembic upgrade head
uv run python -m scripts.seed
uv run uvicorn backend.api.main:app --reload
```

Open http://localhost:8000/docs (Swagger). Health + capability snapshot at
`/health`. When `CCUBE_DEBUG=true`, two developer scaffolds are also served
(debug-only, never imported by the services layer):

| URL | What |
|-----|------|
| `/admin` | **Operational dashboard** — system/flags, supplier capability matrix, routing rules + resolution, commercial rules + worked example, bookings & state trails, supplier-call telemetry, and a live **Definition-of-Done probe** (spec §35) + phase map. Open in debug; `ADMIN` bearer token otherwise. |
| `/demo` | Bare click-through console — every endpoint, raw responses |
| `/companion` | **Companion V1 UI** (reconstructed from the design canvas) wired to the API: Landing → Trip Interview → Traveller DNA → Journey → Review → Booking → My Journey. See [apps/companion/README.md](apps/companion/README.md) |
| `/business` | **C-Cube Business** workflow scaffold (spec §14): Company → Request → Quote → Proposal → Approve+Book → Settlement, + the §14↔Smart BM module map. RBAC-gated (`B2B_MANAGER`) off debug. See [apps/business/README.md](apps/business/README.md) |

`/demo` and `/companion` are debug-only scaffolds; neither is the shipping
Companion app (spec §13). `/admin` and `/business` are real routers (RBAC-gated
off debug).

### Or run everything in Docker

```bash
docker compose up --build
```

## Supplier feature flags

Every supplier ships **disabled**. Turn one on only after its
`SupplierIntegration` row and commercial checklist (spec §33/§34) are complete.

```bash
CCUBE_ENABLE_TRAVELSHOP=true
CCUBE_ENABLE_MYREALTRIP=false
CCUBE_ENABLE_SHAREVALUE=false
CCUBE_SUPPLIER_MODE=mock      # mock | live
```

`live` mode is intentionally not wired to real endpoints — the live client
classes raise `NotImplementedError` with `TODO: VERIFY_EXTERNAL_API` until the
real API contracts are confirmed.

## Key rules enforced in code

| Rule (spec) | Where |
|---|---|
| Apps never call supplier APIs directly | `backend/suppliers/registry.py` is the only constructor of adapters |
| No `예약 확정` without a supplier reference | `booking.state_machine.is_confirmed_state` + `bookings.supplier_booking_id` |
| Revalidate price before payment/ticketing | `PricingService.quote(raise_on_change=…)`, `FlightSearchService.revalidate` |
| Idempotency for booking | `Idempotency-Key` header (required) + `idempotency_keys` table |
| One supplier outage can't crash the platform | `SearchService` / `FlightSearchService` isolate + mark `partial` |
| Secrets never logged / never on the client | redaction processor in `core/logging.py`, `credential_reference` indirection |
| AI never invents price/availability/policy | `backend/ai/journey_engine.py` only consumes `SearchService` output |

## Definition of Done

See [docs/DEFINITION_OF_DONE.md](docs/DEFINITION_OF_DONE.md) for the spec §35
checklist mapped to files and tests.


## Public deployment and mobile access

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the Render Blueprint, production settings, current cost estimate, and phone installation steps. The SITE dashboard is installable as a PWA on Android and iPhone. Workflow APIs remain role-protected when debug mode is disabled.
