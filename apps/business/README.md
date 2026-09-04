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

Backend: [`backend/business/`](../../backend/business/) — `BusinessService`
(workflow) + `OpsService` (back-office); [`database/models/business.py`](../../database/models/business.py)
(companies, travel_requests, quotes, quote_items, proposals — migration `0002`;
change_requests, inquiries, ledger_entries, business_documents,
insurance_enrolments, message_templates — migration `0004`);
[`backend/api/routers/business.py`](../../backend/api/routers/business.py).

Reuses `SearchService` / `PricingService` / `BookingService` / `JourneyEngine` —
nothing is re-implemented.

## Module map — spec §14 ↔ ShareValue Smart BM

Driven by [docs/supplier-analysis/synthesis.md §C2](../../docs/supplier-analysis/synthesis.md)
and the Smart BM module groups in
[docs/supplier-analysis/sharevalue.md](../../docs/supplier-analysis/sharevalue.md).
`GET /business/api/modules` returns the live status; the dashboard's
**Module map** tab renders it.

**Implemented now**: Companies / 거래처 (per-account fare overrides + bulk
import), Requests + keyword analysis, Quotes + quote_items (commercial
breakdown per line), Proposals + approve→booking, **변경요청 관리** (open →
price → approve/reject; state-machine `CHANGE_REQUESTED` lane — synthesis §A5),
**고객문의 및 답변** (Inquiry thread), **인보이스·일정표·바우처 발송** (Document
generated from the quote), **여행자 보험 가입 관리** (InsuranceEnrolment
scaffold), **결제·입출금 원장 + 미수 + 지급 커미션** (LedgerEntry — mock PG),
**정산서 생성/출력** (per-account statement with net position), Settlement
summary, **카카오 알림톡 / 이메일 템플릿** (config + `{placeholder}` render),
**white-label config** per account.

**Planned** (need live integrations): 항공 예약 요청 관리, 전세기 / 단체항공권
(charter / group block — reuse ShareValue air group path), BSP 발권/환불 DSR ·
BSP 빌링 · ADM/ACM, real PG (card / 가상계좌) + webhooks, hosted-site CMS
(배너/팝업/공지), **BTMS corporate portal + expense approval**.

## Dashboard tabs

`Workflow` (company→request→quote→proposal→approve→settle) · `Operations`
(change requests, documents, insurance, payment ledger — acts on the most
recent proposal) · `Companies` · `Settlement` (all-account summary + per-account
정산서) · `Templates` · `Module map`.

## Known gaps (skeleton)

- **Quote vs booking price reconciliation** — the quote prices `pax ×
  per-person × negotiated markup`; `approve_and_book` currently drives
  `BookingService` with the default commercial engine and unit pricing, so the
  per-booking numbers differ from the quote line. Settlement uses the quote
  totals (the B2B commercial truth). Threading pax + corporate context through
  `BookingService` is a later refinement.
- AI requirement analysis is keyword extraction — the AI engine replaces it.
- The payment ledger is a **mock** — `bill_proposal` raises the deposit /
  balance / supplier-payable schedule on approval, and entries are settled by
  hand. No PG contract, no webhooks, no real money movement.
- Traveller insurance is a scaffold (fixed premium by plan; generated policy
  numbers) — no underwriter integration.
- Documents render to JSON `payload`; "send" just flips status + timestamp.
- No auth/login UI; non-debug access needs a service token.

Do **not** add Companion or SITE/DMC workflows here (spec §14).
