# ShareValue — Smart Booking / Air backend

Role (spec §2.3): **air specialist** — search, fare availability, reservation,
ticketing, cancel/refund/exchange where supported, corporate/B2B air. GDS /
airline API connectivity via ShareValue's backend.

Adapter: `ShareValueAirAdapter` (live) / `ShareValueAirMockAdapter` (offline
default). Implements `AirSupplierAdapter` (`integrations/base/air_adapter.py`),
**not** the generic product adapter — flight is its own domain (spec §7).

## Safeguards baked into the adapter/service

- every `FlightOffer` carries `fare_timestamp` + `ticketing_deadline`
- `FlightSearchService.revalidate()` must run before payment/ticketing; a
  changed fare raises `SupplierPriceChangedError`
- supplier credentials (PCC/GDS) never leave the server (spec §7 / §17)

## Before enabling `live` (spec §34)

- API-first or Smart Booking Plus web-engine for C-Cube?
- search → price → PNR → ticketing through API? Who is ticketing agent?
- BSP/settlement model, refund/exchange ownership, PCC/GDS credentials, API cost
- corporate/B2B air supported? white-label backend allowed?

## Status

| Piece          | State                                             |
|----------------|---------------------------------------------------|
| Mock adapter   | ✅ flight search / reprice / PNR+ticket / cancel   |
| Live client    | 🚧 skeleton — `TODO: VERIFY_EXTERNAL_API`          |
| Contract tests | ✅ air contract suite against the mock             |
