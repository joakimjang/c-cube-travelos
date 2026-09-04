# TravelShop integration

Role (spec §2.1): **global tours & activities**, international inventory, hotels
/ transfers where the commercial arrangement allows. White-label / API / B2B.

Adapter: `TravelShopAdapter` (live) / `TravelShopMockAdapter` (offline default).

## Status

| Piece            | State                                             |
|------------------|---------------------------------------------------|
| Mock adapter     | ✅ implemented — deterministic canonical products  |
| Live client      | 🚧 skeleton only — `TODO: VERIFY_EXTERNAL_API`     |
| Contract tests   | ✅ run against the mock                            |

## Before enabling `live` (spec §33 / §34)

Record the answers first — do **not** guess field names in `mapper.py`:

- Which partner model — Wholesale or Direct? Search & Content API + Booking API?
- Can C-Cube be merchant of record? Commission / markup / service-fee rights?
- Booking + cancellation API scope. Rate limits. Webhooks?
- Can hotels/transfers ride the same integration?
- Auth scheme, base URLs (sandbox + production), API version, error codes, SLA.

Populate `SupplierIntegration` (source=`travelshop`) per environment and set
`CCUBE_ENABLE_TRAVELSHOP=true` + `CCUBE_SUPPLIER_MODE=live`. Credentials go in
the secret manager referenced by `credential_reference`, never in `.env`.

## Files

- `config.py`  — env-driven settings for this integration
- `client.py`  — thin async HTTP client (auth, retries, timeouts, logging)
- `models.py`  — vendor response shapes (as far as verified)
- `mapper.py`  — vendor → C-Cube canonical
- `adapter.py` — implements `SupplierAdapter`
- `errors.py`  — vendor error → `SupplierError`
