# Supplier UX / structure analysis

Observations from the three public supplier sites (2026-09-04), and what they
mean for the C-Cube canonical model, adapters, and the three frontends.

| Site | What it is | Feeds which C-Cube app |
|------|------------|------------------------|
| [travelshopbooking.com](travelshop.md) | Consumer OTA — multiday **tours** + day **activities** + transfers + events, global | Companion (product supply), Business (packages) |
| [myrealtrip.com](myrealtrip.md) | Korean consumer OTA — flights + stays + tours/tickets + packages + insurance + eSIM + rental car | Companion (Korea + outbound supply) |
| [sharevaluecorp.com](sharevalue.md) | **B2B**: air booking engine (Smart Booking Plus) + travel-agency back office (Smart BM) | Business & SITE/DMC (air + back office patterns) |

**Read [synthesis.md](synthesis.md) for the actionable output** — canonical
model deltas, per-adapter mapper field lists, and per-app frontend implications.

> Everything here is from public marketing / product pages. Actual API schemas,
> commission / merchant-of-record / settlement terms, rate limits and webhooks
> are still `TODO: VERIFY_EXTERNAL_API` and belong in the §33 / §34 checklist.
