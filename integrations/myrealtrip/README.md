# MyRealTrip integration

Role (spec §2.2): **Korean domestic travel inventory** and Korea-oriented
products via the Marketing Partner API (real-time air / accommodation / tour
pricing, partner revenue tracking).

Adapter: `MyRealTripAdapter` (live) / `MyRealTripMockAdapter` (offline default).

## Important commercial caveats (spec §2.2 / §3 / §34)

- **Do not assume identical terms with TravelShop** — booking ownership,
  cancellation rules and customer-support responsibility differ.
- Air may be **referral / deep-link only**, not API-bookable. Until confirmed,
  the mock adapter declares `booking=False` and exposes a `deep_link` in
  product metadata instead.
- Confirm: partner-API eligibility, enabled inventory categories, data returned
  per booking, image/content usage rights, rate limits + SLA.

## Status

| Piece          | State                                                  |
|----------------|--------------------------------------------------------|
| Mock adapter   | ✅ search / content / availability / pricing (no book)  |
| Live client    | 🚧 skeleton — `TODO: VERIFY_EXTERNAL_API`               |
| Contract tests | ✅ against the mock (booking test expects capability-miss) |
