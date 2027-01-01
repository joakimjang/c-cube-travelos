export const STYLES = ['액티비티', '관광', '명소 방문', '맛집 투어', '순례', '트래킹', '휴양', '출장', '견학'];
export const DIET = ['비건', '베지테리안', '견과류 알러지', '해산물 알러지', '해산물 안 좋아함', '글루텐 프리', '할랄', '매운 음식 못 먹음'];
export const MOBILITY = [
  '오래 걷기 불편', '아이 동반', '노년 부모 동반', '애완견 동반', '버스 장거리 불편',
  '눈이 어두움', '청력 불편', '시각장애인 동반', '휠체어 이용',
];
export const COMPANIONS = [
  { k: 'couple', l: '부부/연인' }, { k: 'friends', l: '친구' }, { k: 'colleagues', l: '동료' }, { k: 'family', l: '가족' },
] as const;
export type Companion = (typeof COMPANIONS)[number]['k'];
export type Half = 'AM' | 'PM';

export type Profile = {
  travelers: number; companion: Companion; rooms: number;
  depDate: string; depHalf: Half; retDate: string; retHalf: Half;
  // 출발지에서 목적지를 순서대로 돌아 다시 출발지로 오는 여정 — destinations가 여러 곳이면
  // 마지막 한 곳이 최종 도착지, 그 앞은 전부 경유지가 된다 (buildLegs 참고)
  origin: string; destinations: string[];
  styles: string[]; diet: string[]; mobility: string[]; notes: string;
};
export type Booking = { at: string; site: string; total: number; lines: { name: string; amount: number }[] };
// 실제 예약에 필요한 탑승자 정보 — 데모 단계에서는 입력란만 보여주고 필수는 아니다(가상 값도 괜찮음)
export type TravelerInfo = { name: string; gender: string; age: string; rrn: string; passport: string; phone: string };
export const emptyTravelerInfo = (): TravelerInfo => ({ name: '', gender: '', age: '', rrn: '', passport: '', phone: '' });
export type Trip = {
  destination: string; profile: Profile; step: number;
  itineraryId: string | null; selected: string[]; bookings: Booking[];
  checked: number[]; contacts: { name: string; phone: string }[];
  travelerInfos: TravelerInfo[];
};
export type SavedPlan = { id: string; label: string; trip: Trip; total: number; savedAt: string; archived?: boolean };

export const fmtDate = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
export const parseDate = (s: string) => new Date(`${s}T00:00:00`);
const addDays = (n: number) => { const d = new Date(); d.setDate(d.getDate() + n); return fmtDate(d); };
export const nightsBetween = (a: string, b: string) =>
  Math.round((parseDate(b).getTime() - parseDate(a).getTime()) / 86400000);

export const emptyTrip = (): Trip => ({
  destination: '이스탄불', step: 0, itineraryId: null, selected: [], bookings: [], checked: [], contacts: [], travelerInfos: [],
  profile: {
    travelers: 2, companion: 'couple', rooms: 1,
    depDate: addDays(30), depHalf: 'AM', retDate: addDays(38), retHalf: 'PM',
    origin: '인천', destinations: ['이스탄불'],
    styles: [], diet: [], mobility: [], notes: '',
  },
});

// 출발지 → 목적지(들) → 출발지 순으로 항공편 구간을 만든다. 목적지가 여러 곳이면
// 앞쪽은 전부 경유지, 마지막 한 곳만 최종 도착지가 된다.
export function buildLegs(p: Profile): { from: string; to: string }[] {
  const chain = [p.origin, ...p.destinations.filter(d => d.trim()), p.origin];
  const legs: { from: string; to: string }[] = [];
  for (let i = 0; i < chain.length - 1; i++) legs.push({ from: chain[i], to: chain[i + 1] });
  return legs;
}

// ---------- 카탈로그 (시연용 샘플 · 실제 서비스에서는 선택한 사이트 API로 대체) ----------
export type Kind = 'flight' | 'transit' | 'hotel' | 'tour' | 'ticket';
export type Item = {
  id: string; kind: Kind; city?: string; icon: string; name: string; detail: string; price: number;
  unit: 'person' | 'group' | 'roomNight'; tags: string[]; avoid?: string[]; good?: string[];
};
const it = (id: string, kind: Kind, city: string | undefined, icon: string, name: string, detail: string,
  price: number, unit: Item['unit'], tags: string[], avoid?: string[], good?: string[]): Item =>
  ({ id, kind, city, icon, name, detail, price, unit, tags, avoid, good });

const SOFT = ['아이 동반', '노년 부모 동반', '애완견 동반', '휠체어 이용', '시각장애인 동반', '청력 불편', '눈이 어두움'];
const ADVENTURE_AVOID = ['아이 동반', '노년 부모 동반', '눈이 어두움', '시각장애인 동반', '휠체어 이용'];
const WALK_AVOID = ['오래 걷기 불편', '노년 부모 동반', '휠체어 이용', '시각장애인 동반'];
const VEG = ['비건', '베지테리안', '할랄', '글루텐 프리'];

export const CATALOG: Item[] = [
  it('tr-ist-card', 'transit', '이스탄불', '🚇', '이스탄불 메트로·트램 교통카드', '3일권', 18000, 'person', [], ['휠체어 이용']),
  it('tr-cap-flight', 'transit', '카파도키아', '🛫', '이스탄불 → 카파도키아 국내선', '호텔 픽업 포함 · 1시간 20분', 98000, 'person', [], undefined, ['버스 장거리 불편', ...SOFT]),
  it('tr-cap-bus', 'transit', '카파도키아', '🚌', '이스탄불 → 카파도키아 야간버스', '10시간 · 리클라이닝', 34000, 'person', [], ['버스 장거리 불편', '노년 부모 동반', '아이 동반', '애완견 동반', '휠체어 이용']),
  it('tr-ant-flight', 'transit', '안탈리아', '🛫', '카파도키아 → 안탈리아 국내선', '경유 없음 · 1시간 10분', 110000, 'person', [], undefined, ['버스 장거리 불편', ...SOFT]),
  it('tr-ant-van', 'transit', '안탈리아', '🚐', '카파도키아 → 안탈리아 전용 차량', '4시간 30분 · 휴게소 경유', 62000, 'person', [], ['버스 장거리 불편']),
  it('tr-rent', 'transit', '카파도키아', '🚗', '렌터카 (소형 3일)', '완전 면책 보험 포함 · 일행 공동', 210000, 'group', [], ['눈이 어두움', '시각장애인 동반']),

  it('h-이스탄불-c', 'hotel', '이스탄불', '🏨', '이스탄불 구시가 부티크 호텔', '아야소피아 도보 10분 · 조식', 156000, 'roomNight', ['관광', '명소 방문', '휴양'], undefined, ['휠체어 이용', ...SOFT]),
  it('h-이스탄불-b', 'hotel', '이스탄불', '🏨', '이스탄불 신시가 비즈니스 호텔', '지하철역 인접 · 업무 공간', 80000, 'roomNight', ['출장']),
  it('h-카파도키아-c', 'hotel', '카파도키아', '🏨', '카파도키아 케이브 호텔', '테라스 조식 · 계곡 전망', 92000, 'roomNight', ['관광', '휴양'], ['휠체어 이용', '오래 걷기 불편']),
  it('h-카파도키아-b', 'hotel', '카파도키아', '🏨', '카파도키아 가성비 게스트하우스', '조식 포함', 48000, 'roomNight', ['트래킹', '액티비티']),
  it('h-안탈리아-c', 'hotel', '안탈리아', '🏨', '안탈리아 5성 올인클루시브 리조트', '프라이빗 비치 · 키즈클럽', 165000, 'roomNight', ['휴양'], undefined, ['아이 동반', '노년 부모 동반', '휠체어 이용', ...VEG]),
  it('h-안탈리아-b', 'hotel', '안탈리아', '🏨', '안탈리아 구시가 부티크', '칼레이치 도보 5분', 70000, 'roomNight', ['관광']),

  it('o-ist-walk', 'tour', '이스탄불', '🚶', '구시가 역사 도보 투어', '한국어 가이드 · 4시간', 65000, 'person', ['관광', '명소 방문', '견학'], WALK_AVOID),
  it('o-ist-food', 'tour', '이스탄불', '🍢', '로컬 미식 투어', '시장·길거리 음식 6곳', 78000, 'person', ['맛집 투어'], ['해산물 알러지', '견과류 알러지'], VEG),
  it('o-ist-cruise', 'tour', '이스탄불', '⛴', '보스포러스 크루즈', '앉아서 즐기는 2시간', 45000, 'person', ['관광', '휴양'], ['휠체어 이용'], ['오래 걷기 불편', '노년 부모 동반', '아이 동반', '청력 불편']),
  it('o-ist-biz', 'tour', '이스탄불', '💼', '비즈니스 통역·차량 서비스', '하루 8시간 · 전용 기사', 150000, 'group', ['출장']),
  it('k-ist-aya', 'ticket', '이스탄불', '🎟', '아야소피아·톱카프 통합 입장권', '하렘 구역 포함', 41000, 'person', ['명소 방문', '관광', '견학', '순례'], ['오래 걷기 불편']),

  it('o-cap-balloon', 'tour', '카파도키아', '🎈', '카파도키아 열기구 투어', '새벽 비행 · 세리머니', 145000, 'person', ['액티비티', '관광'], ['아이 동반', '휠체어 이용', '노년 부모 동반']),
  it('o-cap-hike', 'tour', '카파도키아', '🥾', '로즈밸리 트래킹', '가이드 동행 · 4시간', 58000, 'person', ['트래킹', '액티비티'], [...WALK_AVOID, '애완견 동반']),
  it('o-cap-atv', 'tour', '카파도키아', '🏍', 'ATV 사막 투어', '레드밸리 1.5시간', 70000, 'person', ['액티비티'], ADVENTURE_AVOID),
  it('o-cap-cook', 'tour', '카파도키아', '🍽', '현지 가정식 쿠킹 체험', '만티·괴즐레메', 52000, 'person', ['맛집 투어', '견학'], ['견과류 알러지'], VEG),
  it('o-cap-pilgrim', 'tour', '카파도키아', '⛪', '초기 기독교 동굴교회 순례 투어', '한국어 해설 · 3시간', 60000, 'person', ['순례', '견학', '명소 방문'], ['오래 걷기 불편', '휠체어 이용']),
  it('k-cap-goreme', 'ticket', '카파도키아', '🎟', '괴레메 야외박물관 입장권', '한국어 오디오 가이드', 38000, 'person', ['명소 방문', '순례', '견학', '관광'], ['휠체어 이용', '오래 걷기 불편']),

  it('o-ant-boat', 'tour', '안탈리아', '⛵', '지중해 보트 투어', '점심 포함 · 6시간', 55000, 'person', ['휴양', '관광'], ['휠체어 이용']),
  it('o-ant-para', 'tour', '안탈리아', '🪂', '패러세일링', '기상에 따라 변경 가능', 80000, 'person', ['액티비티'], ADVENTURE_AVOID),
  it('o-ant-trek', 'tour', '안탈리아', '🥾', '리키안 웨이 트래킹', '해안 코스 5시간', 75000, 'person', ['트래킹'], [...WALK_AVOID, '애완견 동반']),
  it('k-ant-aspendos', 'ticket', '안탈리아', '🎟', '아스펜도스 원형극장 입장권', '로마 시대 극장', 28000, 'person', ['명소 방문', '견학', '관광']),
];

// ---------- 일정 후보 ----------
export type Itin = {
  id: string; title: string; summary: string; styles: string[]; avoid: string[]; good: string[];
  cities: { city: string; w: number; plan: string[] }[]; pick: string[];
};
export const ITINERARIES: Itin[] = [
  {
    id: 'cul', title: '문화·미식 일주', summary: '역사 명소와 로컬 음식을 느긋하게', styles: ['관광', '명소 방문', '맛집 투어', '견학', '순례'],
    avoid: [], good: ['노년 부모 동반', '오래 걷기 불편'],
    cities: [
      { city: '이스탄불', w: 4, plan: ['아야소피아·톱카프 궁전', '구시가 도보 역사 투어', '로컬 미식 투어와 보스포러스 크루즈'] },
      { city: '카파도키아', w: 3, plan: ['괴레메 야외박물관', '현지 가정식 쿠킹 체험', '동굴 레스토랑에서 저녁'] },
    ],
    pick: ['tr-ist-card', 'tr-cap-flight', 'h-이스탄불-c', 'h-카파도키아-c', 'o-ist-walk', 'o-ist-food', 'o-ist-cruise', 'k-ist-aya', 'o-cap-cook', 'k-cap-goreme'],
  },
  {
    id: 'act', title: '액티비티·트래킹', summary: '몸으로 즐기는 모험 위주', styles: ['액티비티', '트래킹', '관광'],
    avoid: ['오래 걷기 불편', '아이 동반', '노년 부모 동반', '휠체어 이용', '시각장애인 동반'], good: [],
    cities: [
      { city: '카파도키아', w: 3, plan: ['새벽 열기구 투어', '로즈밸리 트래킹', 'ATV 사막 투어'] },
      { city: '안탈리아', w: 3, plan: ['리키안 웨이 트래킹', '패러세일링', '지중해 보트 투어'] },
      { city: '이스탄불', w: 2, plan: ['갈라타 일대 자유 탐방', '로컬 미식 투어'] },
    ],
    pick: ['tr-cap-flight', 'tr-ant-flight', 'tr-ist-card', 'h-카파도키아-b', 'h-안탈리아-b', 'h-이스탄불-b', 'o-cap-balloon', 'o-cap-hike', 'o-cap-atv', 'o-ant-trek', 'o-ant-para', 'o-ant-boat', 'o-ist-food'],
  },
  {
    id: 'rest', title: '휴양·여유 일정', summary: '이동은 줄이고 쉼을 늘린 일정', styles: ['휴양', '관광', '맛집 투어'],
    avoid: [], good: ['아이 동반', '노년 부모 동반', '오래 걷기 불편', '휠체어 이용', '버스 장거리 불편'],
    cities: [
      { city: '안탈리아', w: 4, plan: ['리조트 해변에서 온전한 휴식', '지중해 보트 투어', '구시가 카페 산책'] },
      { city: '이스탄불', w: 3, plan: ['보스포러스 크루즈', '아야소피아 관람', '전통 터키탕 체험·휴식'] },
    ],
    pick: ['tr-ist-card', 'tr-ant-flight', 'h-안탈리아-c', 'h-이스탄불-c', 'o-ant-boat', 'k-ant-aspendos', 'o-ist-cruise', 'k-ist-aya', 'o-ist-food'],
  },
];

// ---------- 추천 ----------
export type Rec = Item & { cost: number; score: number; warns: string[]; goods: string[] };

export const totalNights = (p: Profile) => Math.max(0, nightsBetween(p.depDate, p.retDate));
const flagsOf = (p: Profile) => [...p.diet, ...p.mobility];
const halfL = (h: Half) => (h === 'AM' ? '오전' : '오후');

export function flightItems(p: Profile): Item[] {
  const when = `가는 편 ${p.depDate} ${halfL(p.depHalf)} · 오는 편 ${p.retDate} ${halfL(p.retHalf)}`;
  const route = buildLegs(p).map(l => `${l.from}→${l.to}`).join(' / ');
  return [
    it('f-direct', 'flight', undefined, '✈️', `직항 왕복 · ${route}`,
      `${when} · 수하물 23kg×2`, 1280000, 'person', [], undefined, ['아이 동반', '노년 부모 동반', '애완견 동반', '휠체어 이용', '시각장애인 동반', '청력 불편', '눈이 어두움', '오래 걷기 불편']),
    it('f-via', 'flight', undefined, '🛫', `경유 1회 왕복 · ${route}`,
      `${when} · 수하물 20kg`, 890000, 'person', [], ['아이 동반', '노년 부모 동반', '애완견 동반', '휠체어 이용', '시각장애인 동반', '오래 걷기 불편']),
  ];
}

export function nightsByCity(itin: Itin, total: number) {
  const cities = itin.cities.slice(0, Math.max(1, total));
  const sw = cities.reduce((a, c) => a + c.w, 0);
  const n = cities.map(c => Math.max(1, Math.floor((total * c.w) / sw)));
  let diff = total - n.reduce((a, b) => a + b, 0);
  for (let i = 0; diff > 0; i++, diff--) n[i % n.length]++;
  while (diff < 0) { const j = n.indexOf(Math.max(...n)); if (n[j] <= 1) break; n[j]--; diff++; }
  return cities.map((c, i) => ({ ...c, nights: n[i] }));
}

export function evalItem(item: Item, p: Profile, nights: Record<string, number>): Rec {
  const f = flagsOf(p);
  const warns = (item.avoid ?? []).filter(a => f.includes(a));
  const goods = (item.good ?? []).filter(a => f.includes(a));
  const score = item.tags.filter(t => p.styles.includes(t)).length * 2 + goods.length * 2 - warns.length * 3;
  const mult = item.unit === 'person' ? p.travelers
    : item.unit === 'roomNight' ? p.rooms * (nights[item.city ?? ''] ?? 1) : 1;
  return { ...item, cost: item.price * mult, score, warns, goods };
}

export function rankItineraries(p: Profile) {
  const f = flagsOf(p);
  return ITINERARIES.map(i => {
    const warns = i.avoid.filter(a => f.includes(a));
    const goods = i.good.filter(a => f.includes(a));
    const score = i.styles.filter(s => p.styles.includes(s)).length * 2 + goods.length * 2 - warns.length * 3;
    return { itin: i, score, warns, goods };
  }).sort((a, b) => b.score - a.score);
}

export function defaultSelection(itin: Itin, p: Profile, flightId: string | undefined) {
  const f = flagsOf(p);
  const nights = nightsByCity(itin, totalNights(p));
  const cities = nights.map(n => n.city);
  const ids = itin.pick.filter(id => {
    const c = CATALOG.find(x => x.id === id);
    return c && cities.includes(c.city ?? '') && !(c.avoid ?? []).some(a => f.includes(a));
  });
  const pickedHotels = new Set(ids.filter(id => id.startsWith('h-')).map(id => CATALOG.find(x => x.id === id)!.city));
  for (const c of cities) {
    if (!pickedHotels.has(c)) ids.push(`h-${c}-c`);
  }
  return [...(flightId ? [flightId] : []), ...ids];
}
