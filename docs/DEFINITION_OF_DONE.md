# Definition of Done — foundation (spec §35)

| # | Criterion | Status | Evidence |
|---|-----------|--------|----------|
| 1 | Existing Companion V1 preserved | ✅ (n/a — none existed) | `apps/companion/README.md`, `docs/ARCHITECTURE.md` |
| 2 | Backend starts locally | ✅ | `uvicorn backend.api.main:app`; `README.md` |
| 3 | PostgreSQL migrations run | ✅ | `database/migrations/versions/0001_initial.py`; CI `alembic upgrade head && alembic downgrade base` |
| 4 | Authentication works | ✅ | `backend/auth/*`; `tests/unit/test_auth.py`, `tests/integration/test_api.py::test_auth_token_flow` |
| 5 | Canonical Product model works | ✅ | `integrations/base/models.py`; `tests/unit/test_mappers.py` |
| 6 | Supplier model works | ✅ | `database/models/supplier.py`; `scripts/seed.py` |
| 7 | Adapter interface works | ✅ | `integrations/base/supplier_adapter.py`; `tests/contract/*` |
| 8 | TravelShop mock adapter works | ✅ | `integrations/travelshop/adapter.py`; contract suite |
| 9 | MyRealTrip mock adapter works | ✅ | `integrations/myrealtrip/adapter.py`; contract suite |
| 10 | ShareValue mock adapter works | ✅ | `integrations/sharevalue/adapter.py`; `tests/contract/test_air_adapter_contract.py` |
| 11 | Unified search returns normalized products | ✅ | `backend/search/service.py`; `tests/integration/test_search_service.py` |
| 12 | Flight model returns normalized offers | ✅ | `backend/flights/service.py`; `tests/integration/test_flight_service.py` |
| 13 | Price validation represented | ✅ | `PricingService.quote(raise_on_change)`, `FlightSearchService.revalidate/is_stale` |
| 14 | Booking state machine works | ✅ | `backend/booking/state_machine.py`; `tests/unit/test_state_machine.py` |
| 15 | Idempotency implemented | ✅ | `idempotency_keys` table + `Idempotency-Key` header; `tests/integration/test_booking_flow.py` |
| 16 | Supplier failures isolated | ✅ | `SearchService` / `FlightSearchService` try/except + `partial`; `test_supplier_failure_is_isolated` |
| 17 | Tests pass | ✅ | `pytest` (unit/contract/integration/e2e) |
| 18 | No credentials committed | ✅ | `.gitignore`, `.env.example` placeholders only, `credential_reference` indirection |
| 19 | External API assumptions marked | ✅ | `TODO: VERIFY_EXTERNAL_API` in every `integrations/*/{config,models,client,adapter}.py` |
| 20 | README has local setup | ✅ | `README.md` |

## Live verification

`GET /admin` → **Coverage** tab runs every item above as a live probe against
the running system (search / flight / pricing actually execute). Each row shows
a status — **정상 / 지연 / 에러, 조치 필요 / 확인** (`ok` / `degraded` / `error`
/ `info`) — and a `지연` / `에러` row expands to the cause + a remediation
checklist ("점검 항목"). Overview carries the roll-up count and there is a
per-phase status map (spec §26 / §31). `backend/admin/`.

## First Codex Task checklist (spec §30)

1–21 all addressed. Items 11–14 (adapter skeletons + mocks) → `integrations/*`.
Item 15 (PG models/migrations) → `database/`. Item 16 (cache) →
`backend/core/cache.py`. Item 17 (auth) → `backend/auth/`. Item 18 (logging +
correlation ids) → `backend/core/logging.py` + `backend/api/middleware.py`.
Item 21 (no production credentials) → `CCUBE_SUPPLIER_MODE=mock` default, live
clients inert.
