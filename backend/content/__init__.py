"""backend.content — the C-Cube docent / 길라잡이 content layer.

C-Cube-owned content (spec §25), *not* supplier-canonical product data:

  * PointOfInterest  — a stop / object / moment (Hagia Sophia, the Harem gate),
                       not a bookable product
  * DocentNote       — a museum-docent-grade script for a POI: text + audio +
                       photos-with-vantage + curated traveller accounts (체험담),
                       every claim attributed (the AI engine never invents facts)
  * LocalGuide       — shopping / food / wayfinding / etiquette / customs, keyed
                       by (city, topic)

See `docs/supplier-analysis/synthesis.md` §F. This is a **scaffold**: models,
service and a small mock content store. Real content sourcing / generation
(TTS, curation, POI ingestion) is a later phase — every stub is marked
`SCAFFOLD_CONTENT`.
"""

from backend.content.service import ContentService

__all__ = ["ContentService"]
