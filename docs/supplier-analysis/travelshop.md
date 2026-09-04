# TravelShop Booking — structure analysis

`travelshopbooking.com` · observed 2026-09-04

## What it sells

Consumer OTA, **tours-first** (not activities-first): "15,000+ handpicked
multiday tours worldwide". One catalogue mixes:

- **Day tours / activities** — "Daily", 1 destination (Bosphorus dinner cruise €35)
- **Multiday tours** — "9 Days · 4 Destinations", route across cities (€2,333)
- **Packages** — "5 Days Cappadocia Vacation Package"
- **Transfers** — "Cappadocia Private VIP Airport Transfers One Way" €35
- **Events** — "New Year's Eve 2027 Cappadocia Turkish Night Show"

Currency: **EUR**. Heavy Turkey/Europe weighting (Turkey 2,700+ tours).

## Information architecture

```
Home
 ├─ Things to do (category)   /{country}-{city}-{category}-tours
 │    Culture & Historical (13,625) · City Sightseeing (4,110) ·
 │    Adrenaline & Extreme Sport · Family Holidays · Adventure · Eco Tours ·
 │    Healthy Thermal & Beauty · Food & Tasting · Gulet Cruise · Luxury Travel ·
 │    National Park · Event Tours …  (15 categories)
 ├─ Destinations (continent → country → city)   /{country}-{city}-tours
 │    EUROPE / ASIA / AFRICA / SOUTH AMERICA
 ├─ Deals ("Steal of the week", up to 50% off, weekly email)
 └─ Help & support
```

URL patterns: `/{country}-{city}-tours`, `/{country}-{city}-{category}-tours`,
`/tour/{slug}`.

## Search / listing filters

| Filter | Values |
|--------|--------|
| Duration | Daily · 2–7 days · 1–2 weeks · Around 3 weeks · 1+ month |
| Departure date | month picker (rolling ~8 months) |
| **Start city + End city** | separate — multiday tours have a route |
| Operated language | English, Turkish, Spanish, Russian, German, French, Georgian, Italian (with counts) |
| Categories & activities | hierarchical, 15 top-level, expandable |
| Price per person | € bands |
| Age range | 18–39 / 40+ / 50+ / 60+ / 70+ |
| Sort | Featured (default) |

## Product detail page — field inventory

Breadcrumb encodes taxonomy: `Home / Europe Tours / Turkey Tours / Cappadocia
Tours / City Sightseeing Tours / <tour>`.

- **Header**: title · rating + review count · "Daily, 2 Destinations" · "Starts from <city>"
- **Cancellation**: "Free Cancellation — Full refund up to 30 days before the tour"
- **Payment terms**: "Early Booking Advantage — Only 25% prepayment until 30 days before departure"
- **Attributes** (key/value grid):
  Duration · Max Group Size (35) · Departure Type (Scheduled) · Guiding Method
  (Fully guided) · Physical level (easy) · Operated In (English) ·
  Age Requirement (11–99)
- **Tags**: Discovery, Family, Hot Air Balloon, In-depth Cultural, Solo Travel, Explorer, Photography …
- **Route**: ordered stops, each with `name` + geo path `Continent › Country › Province`, START / END markers, **pickup location + time**, **dropoff location + time**, "Download Brochure"
- **Highlights**: bullet list
- **Itinerary**: per day → time-of-day blocks (Morning / During / After / Evening) + "Optional Activities"
- **Includes** (structured, not a flat list):
  - Guide — "Professional English-speaking", Guiding Method, language
  - Meals — "Snack Breakfast" + dietary tags (Vegan / Vegetarian / Halal)
  - Transport — hotel pickup, A/C non-smoking coach
  - Other included
- **Excludes**: Insurance (typed)
- **Availability**:
  - Service Type: **Group Tour / Private Tour**
  - Traveler(s): 1–35
  - Departure Month picker
  - **Group Tour Departures**: list of `STARTS <date> · ENDS <date> · €270 * Per person · [Book Now]` — departure-slot model, per-departure price
- **Reviews**: aggregated, each tagged with source (Google / TripAdvisor)
- **"Make this journey exclusively yours"**: request a private/customised version

## Commercial signals (verify in §34)

- "Free Cancellation" ubiquitous; policy is a **days-before-departure** rule
- Prepayment / deposit model ("25% until 30 days before")
- Discount presentation: `X% OFF` badge + strike-through original + `from €<discounted>`
- "Best price guarantee", weekly deal email
- Private-tour upsell on every group tour

## Implications (see synthesis.md)

- Our `Product` needs: structured inclusions, route/stops, pickup/dropoff,
  itinerary, attributes, service-type (group/private), **departure-based
  availability** (not just slot-based), review aggregate.
- `SearchRequest` needs: duration bucket, start/end city, operated language,
  age band.
