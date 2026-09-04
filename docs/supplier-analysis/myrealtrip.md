# MyRealTrip — structure analysis

`myrealtrip.com` · observed 2026-09-04

## What it is

Korea's largest consumer OTA, **full-stack**. Top-level split: **해외 (overseas)
/ 국내 (domestic)**. Product verticals (icon nav):

| Vertical | URL | Notes |
|----------|-----|-------|
| 항공 Flights | `/main/flights?routeType=oversea` | round / one-way / multi-city |
| 해외 숙소 Stays | `/main/unionstay?stayType=overseas` | + `minbak` (Korean guesthouse) |
| 투어·티켓 Tours & tickets | `/main/experiences` | tours, attraction tickets, shows, restaurant reservations |
| 패키지 Packages | `/pkc` | air + hotel + tour bundles |
| 해외여행보험 Insurance | (Samsung Fire partner) | affiliate |
| 지금특가 Deals | `/promotions/now` | time-boxed promos |
| 글로벌렌터카 Rental car | `/rentalcars` | |
| 간편 eSIM | `/sim` | eSIM / USIM |

Currency: **KRW**. Market: Korean outbound + inbound-to-Korea. Very strong
"한국어 가이드" (Korean-speaking guide) emphasis on tour products.

`파트너 로그인` (Partner login) in the top nav → the Marketing Partner API
relationship. `비회원 예약내역` (guest booking lookup) on flights.

> **맞춤여행 (custom trip planning) was shut down** — `/customized` now returns
> "해당 서비스는 종료되었습니다". Why it failed (per C-Cube's read), and why
> the opening is different now:
>
> 1. **Product structure mismatch** — MRT's catalogue is built around packaged,
>    seller-defined tours; it did not decompose into the granular, mix-and-match
>    units a custom itinerary needs.
> 2. **Cost + supply structure** — the on-the-ground model was Korean residents
>    working as combined driver + guide (차량+가이드 겸업), which is expensive
>    and doesn't scale; the product range was also too narrow to assemble varied
>    itineraries. Not an autonomous "move around and experience it yourself"
>    model.
> 3. **Demand, at the time** — few travellers wanted preference-driven,
>    self-directed trips. That has changed: 6–7 years of personal travel
>    bloggers / YouTubers has produced a large Gen-Z cohort that *already*
>    travels this way. The environment MRT was early for now exists.
>
> **C-Cube's bet**: attack exactly the space MRT vacated — granular supply
> (activities + transfers + local experiences as composable units, not packaged
> tours), a self-directed traveller, and a Companion that plays the role a local
> guide plays — and aims to exceed it (see `synthesis.md` §F).

## Tour / activity product model (cards)

Badges: `무료취소` (free cancellation) · `즉시 확정` (instant confirmation) ·
`최저가 보장제` (lowest-price guarantee) · `9월 특가` (month deal) · `추가 혜택`
(extra benefit) · `인기` (popular).

Card fields: rank (in a ranked list) · image · title (Korean, often
`[operator/lang tag] <name> (<sub-detail>)`) · discount `%` · price `원` ·
rating + `(review count)`.

Per-destination page organises tours by **theme**, not just category:
`교통 해결` (transfers) · `지프투어` · `남부투어` · `우붓/래프팅` · `누사페니다`
· `동부투어` · `길리 여행` — editorial theme clusters.

Pricing nuance: many products are `차량당가격` (per-vehicle) vs `1인 가격`
(per-person) — pricing basis varies per product.

## Flights

Search: 왕복 / 편도 / 다구간 · origin (인천 ICN) · destination · 가는 날 / 오는 날
· 여행자 (pax) · 일반석 (cabin) · 직항 toggle. Plus "최저가 출발일 검색"
(cheapest-departure-date search) and a regional lowest-fare board
(동아시아 / 동남아시아 / 미주 / 유럽 / 대양주 / 중동 / 중남미 / 아프리카).

→ maps 1:1 to our `FlightSearchRequest` (origin, destination, dates, adults,
cabin, trip_type) + a `direct_only` flag we don't have yet.

## Experiences region taxonomy

동남아 · 일본 · 중화권 · 서유럽 · 동유럽 · 호주 · 미국 · 남태평양 · 남유럽 ·
돌로미티 · 중동아프리카 (region buckets, not strict continents).

## Implications (see synthesis.md)

- Confirm via §34: is Partner API **content + booking**, or content + **deep-link**
  only? (Our mock adapter currently assumes deep-link — `booking=False`.)
- Canonical `Product` needs a **pricing basis** field (per-person vs per-vehicle
  vs per-group) and `instant_confirmation` bool.
- `FlightSearchRequest` needs `direct_only`.
- Companion should treat MRT as **primary for Korea + Korean-language guided
  tours**, and its editorial "themes" are a useful ranking/serendipity signal.
