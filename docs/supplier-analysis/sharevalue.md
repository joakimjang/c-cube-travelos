# ShareValue — structure analysis

`sharevaluecorp.com` · observed 2026-09-04 · IATA member, Seoul

**Not a consumer OTA.** Two B2B products for travel agencies:

1. **Smart Booking Plus** (`부킹엔진`) — a white-label **air booking engine**
2. **Smart BM** (`백오피스`) — a travel-agency **back office / ERP**

This is the §34 answer surface for our ShareValue integration, and a strong
reference for **C-Cube Business** (and parts of SITE/DMC).

## Smart Booking Plus — air booking engine

"모든 고객이 직접 검색, 예약, 결제, 발권까지 가능한 항공 부킹 엔진" — customers
self-serve search → book → pay → **ticket**.

- **Ticket types**: 일반 (regular) · 출장 (business travel) · 저비용 항공사 전용
  (LCC) · 전세기 (charter) · 단체좌석/블록 (group block)
- **Customer types**: 개인/일반 · 출장 · 기업체 (corporate) · 여행사 (agency)
- **Devices**: PC / mobile / tablet
- **기업고객 (BTMS)** — corporate travel management: admin page, reservation /
  settlement lists + stats, **expense approval (비용 승인 처리)**, employee
  management, per-company dedicated site
- **Self-serve ops**: per-account fares (`거래처별 운임`), per-site fares,
  banner / popup / notice / FAQ config
- **Sales & revenue**: cash in/out + receivables (`미수`), sales profit,
  discount & surcharge, service fee, **발권 & 환불 DSR**, **BSP 빌링/금액 관리**
- **Integrations**: PG card, PG virtual account, KakaoTalk 알림톡, SSO login,
  multilingual site

### Onboarding process (→ §34 Q2/Q3/Q7)

```
01 협약서 체결 (contract)
02 GDS 계정 생성 (GDS account)
03 항공전용 사이트 설정 (air site)
04 백오피스 설정 (back office)
05 서비스 오픈 테스트
06 관리자(사용자) 교육
07 서비스 오픈
```

### Plans (→ §34 Q2/Q8)

`EASY · WITH · PRO · PMS · API · CUSTOM` — target `ATR / BSP / BSP / ALL / ALL /
ALL`. **An `API` tier and a `CUSTOM` tier exist**, both requiring a
**GDS 웹서비스 PCC** ("문의" = contact-us). Add-ons behind "문의": 자동 발권
(auto-ticketing), 전세기/단체항공, **항공사 API 연동**, PG, multilingual, SSO,
월 사용 수수료 (monthly fee).

### What this tells us before contacting them

| §34 question | Public-site answer (verify) |
|---|---|
| API-first vs web-engine? | Both. `API` / `CUSTOM` plans exist; default is the hosted web engine |
| search → price → PNR → ticketing via API? | Yes on `API`/`CUSTOM` with auto-ticketing add-on |
| PCC / GDS credentials? | **Required** — "GDS 계정 생성" is step 02; agency's own PCC |
| Who is ticketing agent? | The agency (its PCC) — ShareValue provides the engine + settlement |
| BSP / settlement? | BSP 빌링 관리, 발권/환불 DSR, ADM/ACM — standard BSP model |
| Commission settlement? | Yes — "발권 후 커미션 정산" (FAQ), 지급 커미션 관리 |
| Corporate / B2B air? | Yes — full BTMS with expense approval |
| White-label backend? | Yes — "항공전용 사이트", per-company dedicated sites |
| Ticketing deadline config? | Yes — "고객의 항공권 결제시한 설정" (FAQ) |

## Smart BM — back office / ERP module map

Directly informs **C-Cube Business** module list. Grouped as ShareValue groups it:

| Group | Modules |
|-------|---------|
| **고객 관리** | 고객 통합 검색 · 온라인 개인 회원 · 온라인 거래처 회원 · 기존 고객/거래처 (bulk import) |
| **홈페이지 관리** | 로고/파비콘 · 배너/팝업 · SNS 아이콘 · 이용약관 / 공지 / FAQ 템플릿 |
| **운임 및 메시지** | 운임 할인/할증 · 발권 수수료 설정 · 사용자 계정 · 카카오 알림톡 / 메시지 / 이메일 템플릿 |
| **예약・판매관리** | 예약 관리 · 판매/환불 관리 · **변경요청 관리** · 고객문의 및 답변 · 항공 예약 요청 관리 |
| **전세기 및 단체항공권** | 항공 스케줄 생성 · 거래처 블록 생성 · 판매 탑승자목록 · 판매 정산 목록 · 운임/규정 생성 · 수수료 생성 |
| **항공 BSP 관리** | 발권 DSR · 환불 DSR · BSP 빌링 · BSP 증빙 · ADM/ACM · 발권/환불 통계 |
| **여행상품 판매관리** | 여행상품 판매관리 · 인보이스·일정표 발송 · 여행자 보험 가입 관리 · 항공 예약 관리 |
| **정산 / 마감** | 정산서 생성/출력 · PG 결제 및 입출금 관리 |
| **PG 결제·입출금** | PG 결제 목록 · 입/출금 관리 · 입금/출금 완료 리스트 |
| **미수 / 미지급** | 지급 커미션 관리 |

Sold as a subscription: 홈페이지 미연동 / 연동 / 타 판매채널 연동 tiers +
per-item add-ons (웹호스팅, PG, 알림톡, 다국어, 월 수수료).

## Implications (see synthesis.md)

- Treat ShareValue as the **air specialist + settlement reference**, not a
  product supplier — matches our `AirSupplierAdapter` split.
- `FlightOffer` / booking needs: **ticket type** (regular/LCC/charter/group),
  **ticketing deadline**, DSR-style records, per-account fare context.
- **C-Cube Business** module list should mirror the Smart BM groups almost 1:1
  (customers, quotes/sales, change requests, BSP/settlement, receivables,
  commission payable, invoice+itinerary send, traveller insurance).
- **BTMS / expense approval** is a concrete feature for corporate clients in
  Business — currently not in our spec's module list.
- Our booking state machine should add a **CHANGE_REQUESTED** lane
  (ShareValue has 변경요청 관리 as a first-class flow, distinct from cancel).
