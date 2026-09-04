# C-Cube SITE / DMC

Separate application for corporate **incentive (SITE)** and **inbound DMC**
operations (spec §1 / §15). Shares the TravelOS backend but keeps its own
workflow and UX.

## What's here (skeleton)

`index.html` — a **workflow scaffold**, served at `GET /site` (debug open;
`SITE_MANAGER` / `DMC_OPERATOR` / `ADMIN` bearer token otherwise). It drives
the spec §15 pipeline end-to-end against real backend data:

```
Corporate Client → RFP → objective analysis → AI program design
  → Hotel / Transport / Event / Dining / Experience / Guide / VIP
  → Quotation → Contract → Group Booking → On-site → Post-trip Report
```

Backend: [`backend/site/`](../../backend/site/) (`SiteService`),
[`database/models/site.py`](../../database/models/site.py) (migration `0005`),
[`backend/api/routers/site.py`](../../backend/api/routers/site.py).

Reuses `SearchService` / `PricingService` / `BookingService` and — for the
money ledger — the Business `OpsService`, keyed to the client `Company`.
Nothing is re-implemented.

## Data model (migration `0005_site`)

| Model | Role |
|-------|------|
| `SiteRFP` | the client brief + keyword objective/theme analysis |
| `Program` + `ProgramComponent` | the designed program; components are HOTEL / TRANSPORT / EVENT / DINING / EXPERIENCE / GUIDE / VIP, each `direct` or from a supplier, priced where a supplier product backs it. Cost/price/margin roll up. |
| `GroupBlock` | hotel block / coach hold / flight-manifest container (held → confirmed) — ShareValue 거래처 블록 |
| `GroupParticipant` | one traveller: rooming + flight manifest + VIP + emergency contact (ShareValue 판매 탑승자목록) → `rooming_list()` / `flight_manifest()` |
| `SupplierContract` | per-supplier contract with deposit + balance; `DRAFT → SENT → SIGNED → PAID` |
| `OnsiteTask` | on-site run sheet (`TODO → DOING → DONE`) |
| `PostTripReport` | budget planned vs contracted vs paid + NPS + objectives (`DRAFT → FINAL`) |

## Workflow

`create_rfp` → `design_program` (Search + Pricing across categories) →
operator fills the direct (Guide / VIP / Dining) line costs → `reprice` →
`build_supplier_contracts` → step each contract → `contract_program`
(books every online-bookable component via `BookingService` + raises the
client receivable / supplier-payable ledger via `OpsService`) →
`start_operation` + on-site tasks → `close_program` → `finalize_report`.

## Dashboard tabs

`Workflow` (RFP → design → contract → confirm) · `Program` (component editor) ·
`Group / Rooming` (blocks, participant import, rooming list, flight manifest) ·
`Contracts` · `On-site` (run sheet) · `Budget / Report` · `Module map`.

## Known gaps (skeleton)

- **Air is out.** 전세기 좌석 블록 and any flight component need the ShareValue
  air group path — `GroupBlock` of kind `FLIGHT_MANIFEST` is a container only.
- AI program design is keyword bucketing over search results — the real AI
  program designer replaces `design_program`.
- The money ledger is the **mock** Business ledger (no PG, settled by hand).
- No `SupplierContract` document generation / e-sign — status flags only.
- No auth/login UI; non-debug access needs a service token.

The shipping SITE/DMC app is a separate codebase; this scaffold exists so the
incentive/DMC flow can be exercised against real backend data today.
