# backend.content — docent / 길라잡이 layer

C-Cube-owned content (spec §25) that makes the Companion a **professional
docent + 길라잡이**, not an itinerary helper. See
[docs/supplier-analysis/synthesis.md §F](../../docs/supplier-analysis/synthesis.md).

## Models (`models.py` / `database/models/content.py`)

| Model | What |
|-------|------|
| `PointOfInterest` | a place / object / moment (Hagia Sophia, the Harem gate) — **not** a bookable product. `ref` like `poi:istanbul:hagia-sophia`; `seen_in_products` links it to supplier products |
| `DocentNote` | the museum-docent script for one POI + locale: `script`, `highlights`, `dont_miss`, `audio_url`, `media` (with **`vantage`** = where to stand), `review_excerpts` (체험담), `sources` (**every claim attributed** — the AI engine never invents facts, spec §12) |
| `LocalGuide` | 길라잡이 content for `(city, topic)` where topic ∈ shopping / food / wayfinding / etiquette / customs / safety / money / transport |

Everything is `is_scaffold=True` — hand-written stand-in content. Real
ingestion / curation / TTS is a later phase.

## API (`GET /content/*`, public read)

- `GET /content/cities/{city}/pois`
- `GET /content/pois/{ref}`
- `GET /content/docent/{poi_ref}?locale=en` (falls back to `en`)
- `GET /content/cities/{city}/guide/topics`
- `GET /content/cities/{city}/guide/{topic}?locale=en`

## Journey wiring

`JourneyEngine(search, content)` annotates each `JourneyItem` with
`docent_poi_ref`; `/journeys/propose` emits it. A Companion client then calls
`GET /content/docent/{poi_ref}` when the traveller opens a stop.

`ContentService` is DB-first with a fixtures fallback, so it runs with no
session (tests, offline bundle building). `scripts/seed.py` persists the
fixtures (idempotent).

## Migration

`database/migrations/versions/0003_content.py` — `points_of_interest`,
`docent_notes`, `local_guides`.
