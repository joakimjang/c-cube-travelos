import React, { useState } from 'react';
import { Modal, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import DateTimePicker, { DateTimePickerAndroid } from '@react-native-community/datetimepicker';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { won } from './data';
import {
  CATALOG, COMPANIONS, DIET, ITINERARIES, MOBILITY, Profile, Rec, SavedPlan, STYLES, Trip, TravelerInfo,
  buildLegs, defaultSelection, emptyTravelerInfo, evalItem, fmtDate, flightItems, nightsByCity, parseDate, rankItineraries, totalNights,
} from './plan';
import { Bar, Btn, C, Card, Chip, Eyebrow, H, ListRow, Stepper, s } from './ui';

// 한 화면에 한 가지 결정만 — 단계를 잘게 나눠 각 화면이 하나의 질문에 집중하게 한다
// 목적지(DEST)와 날짜는 한 화면("여행 일정 · 가고 싶은 곳")으로 합쳐져 있다
export const STEP = {
  DEST: 0, TRAVELERS: 1, FLIGHTS: 2, STYLE: 3, DNA: 4, CONSIDER: 5, RECOMMEND: 6, REVIEW: 7,
} as const;
const STEP_LABELS = ['여행 일정·목적지', '인원·동반자', '항공편', '여행 스타일', 'TRAVELLER DNA', '특별 고려', '추천', '최종 확인'];
const LAST_STEP = STEP_LABELS.length - 1;

// 특정 여행사 하나를 고르는 대신, 여러 제휴 여행사 상품을 모아 하나의 일정으로 구성한다는 것을 알려준다
const PARTNER_NOTICE = '이 여정은 여러 제휴 여행사의 상품을 오케스트레이션한 것입니다.';
const PARTNER_LABEL = '제휴 여행사 통합';

const toggleIn = (arr: string[], v: string) => (arr.includes(v) ? arr.filter(x => x !== v) : [...arr, v]);

// 선택한 스타일 + 배려 사항으로 Traveller DNA 점수를 계산한다 — 축을 세분화해 참고 디자인만큼 풍부하게 보여준다
const DNA_AXES: { k: string; from: string[] }[] = [
  { k: 'CULTURE', from: ['관광', '명소 방문'] },
  { k: 'HISTORY', from: ['견학', '순례'] },
  { k: 'FOOD', from: ['맛집 투어'] },
  { k: 'ADVENTURE', from: ['액티비티'] },
  { k: 'ACTIVITY', from: ['트래킹'] },
  { k: 'RELAXATION', from: ['휴양'] },
  { k: 'BUSINESS', from: ['출장'] },
];
export function dnaScores(p: Profile) {
  const rows = DNA_AXES.map(a => {
    const hit = a.from.filter(x => p.styles.includes(x)).length;
    return { k: a.k, v: hit ? Math.min(98, 70 + hit * 20) : 22 };
  });
  rows.push({ k: 'FOR KIDS', v: p.mobility.includes('아이 동반') ? 88 : 20 });
  rows.push({ k: 'FOR SENIORS', v: p.mobility.includes('노년 부모 동반') ? 88 : 20 });
  const easy = p.mobility.some(m => ['오래 걷기 불편', '노년 부모 동반', '휠체어 이용', '아이 동반'].includes(m));
  const active = p.styles.includes('액티비티') || p.styles.includes('트래킹');
  return {
    rows: rows.sort((a, b) => b.v - a.v),
    pace: active ? 'Active' : easy || p.styles.includes('휴양') ? 'Relaxed' : 'Balanced',
    walking: easy ? 'Low' : active ? 'High' : 'Medium',
    comfort: easy || p.travelers > 1 ? 'High' : 'Medium',
  };
}
function Dna({ p }: { p: Profile }) {
  const d = dnaScores(p);
  return (
    <Card>
      <Text style={s.eyebrow}>TRAVELLER DNA</Text>
      {d.rows.map(r => <Bar key={r.k} label={r.k} v={r.v} />)}
      <View style={s.row}>
        {[
          ['TRAVEL PACE', d.pace, d.pace === 'Active' ? '쉬는 시간보다 활동이 많아요' : d.pace === 'Relaxed' ? '오후엔 쉬는 시간' : '활동과 휴식의 균형'],
          ['WALKING', d.walking, d.walking === 'Low' ? '이동을 최소화해요' : d.walking === 'High' ? '하루 6km 이상' : '적당히 걸어요'],
          ['COMFORT', d.comfort, d.comfort === 'High' ? '가족실·짧은 이동' : '기본 편의 수준'],
        ].map(([k, v, c]) => (
          <View key={k} style={{ flex: 1, minWidth: 90 }}>
            <Text style={s.label}>{k}</Text>
            <Text style={s.title}>{v}</Text>
            <Text style={s.mute}>{c}</Text>
          </View>
        ))}
      </View>
    </Card>
  );
}

function DateField({ value, onChange, min }: { value: string; onChange: (v: string) => void; min?: string }) {
  const pick = (_: unknown, d?: Date) => { if (d) onChange(fmtDate(d)); };
  if (Platform.OS === 'web') {
    // @react-native-community/datetimepicker has no web implementation; fall back to a plain editable field.
    return <TextInput style={s.input} value={value} placeholder="YYYY-MM-DD" onChangeText={onChange} />;
  }
  if (Platform.OS === 'ios') {
    return <DateTimePicker value={parseDate(value)} mode="date" display="compact" minimumDate={min ? parseDate(min) : undefined} onChange={pick} />;
  }
  return (
    <Pressable style={s.input} onPress={() => DateTimePickerAndroid.open({
      value: parseDate(value), mode: 'date', minimumDate: min ? parseDate(min) : undefined, onChange: pick,
    })}>
      <Text style={{ color: C.ink, fontSize: 15 }}>{value}</Text>
    </Pressable>
  );
}

// 참고 디자인의 "01 ISTANBUL · 3N" 형태 — 일정 후보 미리보기와 최종 확인 화면에서 함께 쓴다
const CityRow = ({ idx, city, nights, desc }: { idx: number; city: string; nights: number; desc: string }) => (
  <View style={s.cityRow}>
    <Text style={s.cityNo}>{String(idx + 1).padStart(2, '0')}</Text>
    <View style={{ flex: 1 }}>
      <Text style={s.title}>{city.toUpperCase()}</Text>
      <Text style={s.mute}>{desc}</Text>
    </View>
    <Text style={s.cityBadge}>{nights}N</Text>
  </View>
);

// 참고 디자인 07(최종 확인)의 "DAY 1 … DAY N" 형태 — 도시별 박수를 날짜별 행으로 펼친다.
// plan.ts는 도시당 활동 설명만 주고 "어느 날 무엇"까지는 안 주므로, 도시 체류일 동안
// 그 도시의 활동 목록을 순서대로 돌려써서 하루에 하나씩 보여주는 근사치다.
export type DayEntry = { day: number; title: string; date: string; count: number; bookings: number };
export function buildDayRows(p: Profile, plan: { city: string; nights: number; plan: string[] }[], chosen: Rec[]): DayEntry[] {
  const rows: DayEntry[] = [];
  const flights = chosen.filter(r => r.kind === 'flight').length;
  let day = 0;
  plan.forEach(c => {
    // 호텔은 그 도시에 머무는 모든 밤에 걸려 있고, 교통편은 도착일에만, 투어·입장권은 각 날짜에 하나씩만 잡힌다
    const hotels = chosen.filter(r => r.kind === 'hotel' && r.city === c.city).length;
    const arrival = chosen.filter(r => r.kind === 'transit' && r.city === c.city).length;
    const activities = chosen.filter(r => (r.kind === 'tour' || r.kind === 'ticket') && r.city === c.city);
    for (let i = 0; i < c.nights; i++) {
      day++;
      const todays = activities.filter((_, ai) => ai % c.nights === i).length;
      rows.push({
        day, date: addDaysStr(p.depDate, day - 1),
        title: i === 0 ? `${c.city} 도착` : (c.plan[i % c.plan.length] ?? c.city),
        count: 1, bookings: hotels + todays + (i === 0 ? arrival : 0) + (day === 1 ? flights : 0),
      });
    }
  });
  day++;
  const lastLeg = buildLegs(p).at(-1)!;
  rows.push({
    day, date: addDaysStr(p.depDate, day - 1),
    title: `${lastLeg.from} → ${lastLeg.to}`,
    count: 1, bookings: flights,
  });
  return rows;
}
export const koDate = (iso: string) => {
  const d = parseDate(iso);
  return `${d.getMonth() + 1}월 ${d.getDate()}일(${d.toLocaleDateString('ko-KR', { weekday: 'short' })})`;
};
const DayRow = ({ row, today }: { row: DayEntry; today: string }) => (
  <View style={[s.cityRow, row.date === today && { backgroundColor: C.accentSoft }]}>
    <Text style={s.cityNo}>DAY {row.day}</Text>
    <View style={{ flex: 1 }}>
      <Text style={s.title}>{row.title}</Text>
      <Text style={s.mute}>{koDate(row.date)} · {row.count}개 일정{row.bookings ? ` · ${row.bookings}건 예약 확정` : ''}</Text>
    </View>
    <Text style={s.mute}>›</Text>
  </View>
);

// 플랜 비교 화면에서 Recommend와 같은 방식으로 선택 항목·일자별 일정을 다시 계산한다 (중복 로직 방지)
export function resolveTripDetails(trip: Trip) {
  const p = trip.profile;
  const itin = ITINERARIES.find(x => x.id === trip.itineraryId);
  const plan = itin ? nightsByCity(itin, totalNights(p)) : [];
  const nightsMap = Object.fromEntries(plan.map(x => [x.city, x.nights]));
  const flights = flightItems(p).map(i => evalItem(i, p, {}));
  const inPlan = CATALOG.filter(c => c.city && nightsMap[c.city] !== undefined).map(c => evalItem(c, p, nightsMap));
  const chosen = [...flights, ...inPlan].filter(r => trip.selected.includes(r.id));
  const dayRows = itin ? buildDayRows(p, plan, chosen) : [];
  return { itin, plan, chosen, dayRows };
}

const STYLE_EN: Record<string, string> = {
  관광: 'SIGHTSEEING', '명소 방문': 'LANDMARKS', '맛집 투어': 'FOOD', 순례: 'PILGRIMAGE',
  트래킹: 'TREKKING', 휴양: 'RELAXATION', 출장: 'BUSINESS', 액티비티: 'ACTIVITY', 견학: 'TOUR',
};

// 출발일을 귀가일 이후로 옮기면 귀가일을 함께 밀어준다
function nightsBetweenSafe(dep: string, ret: string) {
  if (parseDate(ret) > parseDate(dep)) return ret;
  const d = parseDate(dep); d.setDate(d.getDate() + 7);
  return fmtDate(d);
}
const addDaysStr = (base: Date | string, n: number) => {
  const d = typeof base === 'string' ? parseDate(base) : new Date(base);
  d.setDate(d.getDate() + n);
  return fmtDate(d);
};

// 1단계: 여행 일정(가는 날·오는 날)을 위에, 가고 싶은 곳(출발지 + 목적지 체인)을 아래에 받는다.
// 목적지를 여러 곳 적으면 마지막 한 곳이 최종 도착지, 그 앞은 전부 경유지가 되어
// 출발지 → 경유지 → 도착지 → 출발지 순으로 항공편이 정해진다 (plan.ts의 buildLegs 참고)
function TripBasicsStep({ trip, setTrip }: { trip: Trip; setTrip: (t: Trip) => void }) {
  const p = trip.profile;
  const nights = totalNights(p);
  const setP = (patch: Partial<Profile>) => setTrip({ ...trip, profile: { ...p, ...patch }, itineraryId: null, selected: [] });

  const rows = p.destinations.length ? p.destinations : [''];
  const commitDest = (next: string[]) => {
    const cleaned = next.map(x => x.trim());
    setTrip({ ...trip, destination: cleaned.filter(Boolean).join(' · '), profile: { ...p, destinations: cleaned }, itineraryId: null, selected: [] });
  };
  const setRow = (i: number, v: string) => { const next = [...rows]; next[i] = v; commitDest(next); };

  return (
    <>
      <Card>
        <Text style={s.label}>여행 일정</Text>
        <Text style={s.mute}>가는 날과 오는 날을 정해주세요.</Text>
        <Text style={[s.title, { marginTop: 8 }]}>가는 날</Text>
        <DateField value={p.depDate} onChange={v => setP({ depDate: v, retDate: nightsBetweenSafe(v, p.retDate) })} />
        <Text style={[s.title, { marginTop: 8 }]}>오는 날</Text>
        <DateField value={p.retDate} min={p.depDate} onChange={v => setP({ retDate: v })} />
        <Text style={nights >= 1 ? s.sub : s.warn}>
          {nights >= 1 ? `${nights}박 ${nights + 1}일 · ${p.depDate} → ${p.retDate}` : '오는 날은 가는 날보다 뒤여야 해요'}
        </Text>
      </Card>
      <Card>
        <Text style={s.label}>가고 싶은 곳</Text>
        <Text style={s.mute}>출발지와, 가고 싶은 곳을 순서대로 적어주세요. 마지막 한 곳이 최종 도착지가 되고 그 앞은 경유지가 돼요. 비워두어도 괜찮아요.</Text>
        <Text style={[s.title, { marginTop: 8 }]}>출발지</Text>
        <TextInput style={s.input} value={p.origin} placeholder="예: 인천" onChangeText={v => setP({ origin: v })} />
        {rows.map((v, i) => (
          <View key={i} style={[s.row, { marginTop: 8 }]}>
            <Text style={[s.label, { marginTop: 0 }]}>{rows.length > 1 && i < rows.length - 1 ? '경유' : '도착'}</Text>
            <TextInput style={[s.input, { flex: 1 }]} value={v} placeholder={`목적지 ${i + 1} (선택)`} onChangeText={t => setRow(i, t)} />
          </View>
        ))}
        {rows.length < 5 && (
          <Pressable onPress={() => commitDest([...rows, ''])} style={[s.row, { justifyContent: 'space-between', marginTop: 8 }]}>
            <Text style={[s.title, { color: C.soft }]}>+ 더 입력하기</Text>
            <Text style={s.label}>ADD FIELD</Text>
          </Pressable>
        )}
      </Card>
    </>
  );
}

const ItemRow = ({ r, on, onPress, hint }: { r: Rec; on: boolean; onPress: () => void; hint: string }) => (
  <Pressable onPress={onPress} accessibilityRole="checkbox" accessibilityState={{ checked: on }}>
    <Card style={on && s.sel}>
      <Text style={s.title}>{on ? '☑' : '☐'} {r.icon} {r.name}</Text>
      <Text style={s.mute}>{r.detail}</Text>
      {r.score >= 2 && r.warns.length === 0 && <Text style={s.good}>⭐ 내 여행 DNA에 맞춤 추천</Text>}
      {r.goods.length > 0 && <Text style={s.good}>👍 {r.goods.join(' · ')} 에 적합</Text>}
      {r.warns.length > 0 && <Text style={s.warn}>⚠ {r.warns.join(' · ')} 에는 부담될 수 있어요</Text>}
      <Text style={[s.title, { color: C.accent }]}>{won(r.cost)} <Text style={s.mute}>({hint})</Text></Text>
    </Card>
  </Pressable>
);

type PlanBookingProps = {
  plans: SavedPlan[];
  onSavePlan: (total: number, overwriteId?: string) => void;
  autoPay: boolean;
  onAutoPayHandled: () => void;
  onReviewAgain: () => void;
};

export function PlanScreen({ trip, setTrip, ...booking }: { trip: Trip; setTrip: (t: Trip) => void } & PlanBookingProps) {
  const p = trip.profile;
  const step = trip.step;
  const setStep = (n: number) => setTrip({ ...trip, step: n });
  // 프로필이 바뀌면 이전 추천 선택은 무효가 된다
  const setP = (patch: Partial<Profile>) =>
    setTrip({ ...trip, profile: { ...p, ...patch }, itineraryId: null, selected: [] });
  const nights = totalNights(p);

  // 목적지는 "비워두어도 괜찮아요" 안내대로 비워도 다음으로 넘어갈 수 있어야 한다 (항공편은 자동으로 정해지므로 별도 검증이 없다)
  const canNext =
    step === STEP.DEST ? nights >= 1
      : step === STEP.STYLE ? p.styles.length > 0
      : step === STEP.RECOMMEND ? trip.itineraryId != null
      : true;

  return (
    <>
      <Eyebrow>STEP {step + 1} / {STEP_LABELS.length} · {STEP_LABELS[step]}</Eyebrow>
      <H>여행 일정 만들기</H>
      <View style={s.progress}>{STEP_LABELS.map((t, i) => <View key={t} style={[s.seg, i <= step && { backgroundColor: C.accent }]} />)}</View>

      {step === STEP.DEST && <TripBasicsStep trip={trip} setTrip={setTrip} />}

      {step === STEP.TRAVELERS && (
        <Card>
          <Text style={s.label}>여행자 수 (본인 포함)</Text>
          <Stepper value={p.travelers} min={1} max={20} unit="명" onChange={n => setP({ travelers: n, rooms: Math.min(p.rooms, n) })} />
          <Text style={s.label}>동반자와의 관계</Text>
          <View style={s.row}>{COMPANIONS.map(c => <Chip key={c.k} label={c.l} on={p.companion === c.k} onPress={() => setP({ companion: c.k })} />)}</View>
          <Text style={s.label}>필요 객실 수</Text>
          <Stepper value={p.rooms} min={1} max={p.travelers} unit="실" onChange={n => setP({ rooms: n })} />
        </Card>
      )}

      {step === STEP.FLIGHTS && (
        <Card>
          <Text style={s.label}>항공편 일정</Text>
          <Text style={s.mute}>앞 화면에서 입력한 출발지·목적지 순서대로 정해져요. 바꾸려면 “이전”을 눌러 다시 입력하세요.</Text>
          {buildLegs(p).map((leg, i, arr) => (
            <View key={i} style={[s.row, { flexWrap: 'nowrap', marginTop: 8, alignItems: 'center' }]}>
              <Text style={s.label}>{i === 0 ? '가는 편' : i === arr.length - 1 ? '오는 편' : `경유 ${i}`}</Text>
              <Text style={[s.title, { flex: 1 }]}>{leg.from || '(미정)'} → {leg.to || '(미정)'}</Text>
            </View>
          ))}
        </Card>
      )}

      {step === STEP.STYLE && (
        <Card>
          <Text style={s.title}>어떤 여행을 원하세요? (복수 선택)</Text>
          <Text style={s.mute}>선택하면 “여행 DNA”로 저장되어 추천에 반영돼요.</Text>
          <View style={s.listWrap}>
            {STYLES.map(x => (
              <ListRow key={x} label={x} caption={STYLE_EN[x]} on={p.styles.includes(x)} onPress={() => setP({ styles: toggleIn(p.styles, x) })} />
            ))}
          </View>
        </Card>
      )}

      {step === STEP.DNA && (
        <>
          <Text style={s.mute}>답해주신 내용을 이렇게 읽었어요. 언제든 “이전”을 눌러 다시 바꿀 수 있어요.</Text>
          <Dna p={p} />
          <Text style={[s.title, { marginTop: 4 }]}>이게 당신의 여행 스타일인가요?</Text>
        </>
      )}

      {step === STEP.CONSIDER && (
        <>
          <Card>
            <Text style={s.title}>🍽 가리는 음식</Text>
            <View style={s.row}>{DIET.map(x => <Chip key={x} label={x} on={p.diet.includes(x)} onPress={() => setP({ diet: toggleIn(p.diet, x) })} />)}</View>
          </Card>
          <Card>
            <Text style={s.title}>🩺 신체 · 동반 사항</Text>
            <View style={s.row}>{MOBILITY.map(x => <Chip key={x} label={x} on={p.mobility.includes(x)} onPress={() => setP({ mobility: toggleIn(p.mobility, x) })} />)}</View>
          </Card>
          <Card>
            <Text style={s.title}>✍ 직접 입력 (배려할 사항)</Text>
            <TextInput style={[s.input, { minHeight: 80, textAlignVertical: 'top' }]} multiline value={p.notes}
              placeholder="예: 어머니가 계단 오르기 힘드세요 / 땅콩 알러지가 심해요" onChangeText={v => setP({ notes: v })} />
          </Card>
        </>
      )}

      {(step === STEP.RECOMMEND || step === STEP.REVIEW) && <Recommend trip={trip} setTrip={setTrip} {...booking} />}

      <View style={s.row}>
        {step > 0 && <Btn kind="ghost" label={step === STEP.DNA ? '수정하기' : '이전'} onPress={() => setStep(step - 1)} />}
        {step < LAST_STEP && (
          <Btn
            label={
              step === STEP.CONSIDER ? '확인하고 추천 받기'
                : step === STEP.DNA ? '맞아요, 여행 만들어주세요'
                : step === STEP.STYLE && p.styles.length > 0 ? `${p.styles.length}개 선택 · 다음`
                : step === STEP.DEST && trip.destination.trim() ? `${trip.destination.split('·').map(x => x.trim()).filter(Boolean).length}곳 입력 · 다음`
                : '다음'
            }
            disabled={!canNext} onPress={() => setStep(step + 1)} />
        )}
      </View>
    </>
  );
}

// RECOMMEND(항목 고르기)와 REVIEW(최종 확인 · 예약)는 같은 파생 데이터를 쓰므로
// 한 컴포넌트 안에서 trip.step으로 분기한다 — 훅 순서를 흔들지 않기 위해서다.
function Recommend({ trip, setTrip, plans, onSavePlan, autoPay, onAutoPayHandled, onReviewAgain }: { trip: Trip; setTrip: (t: Trip) => void } & PlanBookingProps) {
  const insets = useSafeAreaInsets();
  const p = trip.profile;
  const itin = ITINERARIES.find(x => x.id === trip.itineraryId);
  const plan = itin ? nightsByCity(itin, totalNights(p)) : [];
  const nightsMap = Object.fromEntries(plan.map(x => [x.city, x.nights]));
  const byScore = (a: Rec, b: Rec) => b.score - a.score;

  const flights = flightItems(p).map(i => evalItem(i, p, {})).sort(byScore);
  const ranked = rankItineraries(p);
  const inPlan = CATALOG.filter(c => c.city && nightsMap[c.city] !== undefined).map(c => evalItem(c, p, nightsMap));
  const allRecs = [...flights, ...inPlan];
  const chosen = allRecs.filter(r => trip.selected.includes(r.id));
  const total = chosen.reduce((a, r) => a + r.cost, 0);
  const chosenRank = ranked.find(r => r.itin.id === trip.itineraryId);
  const matchPct = chosenRank ? Math.max(50, Math.min(99, 70 + chosenRank.score * 4)) : null;

  const [pay, setPay] = useState(false);
  const [method, setMethod] = useState('카드');
  const [agree, setAgree] = useState(false);
  const [state, setState] = useState<'ready' | 'busy' | 'done' | 'saved'>('ready');
  const [pickSlot, setPickSlot] = useState(false);

  const toggle = (r: Rec) => {
    let sel = trip.selected;
    if (sel.includes(r.id)) sel = sel.filter(x => x !== r.id);
    else {
      const same = (o: Rec) => o.kind === r.kind && (r.kind === 'flight' || (r.kind === 'hotel' && o.city === r.city));
      const exclusive = r.kind === 'flight' || r.kind === 'hotel';
      sel = [...(exclusive ? sel.filter(id => !allRecs.some(o => o.id === id && same(o))) : sel), r.id];
    }
    setTrip({ ...trip, selected: sel });
  };
  const choose = (id: string) => {
    const it = ITINERARIES.find(x => x.id === id)!;
    const flightId = trip.selected.find(x => x.startsWith('f-')) ?? flights[0].id;
    setTrip({ ...trip, itineraryId: id, selected: defaultSelection(it, p, flightId) });
  };
  const hint = (r: Rec) =>
    r.unit === 'person' ? `${p.travelers}명` : r.unit === 'group' ? '일행 전체' : `${p.rooms}실 × ${nightsMap[r.city ?? ''] ?? 1}박`;
  const section = (kind: Rec['kind']) => inPlan.filter(r => r.kind === kind).sort(byScore);

  const doPay = () => {
    setState('busy');
    setTimeout(() => {
      setTrip({
        ...trip, selected: [], itineraryId: null,
        bookings: [...trip.bookings, { at: new Date().toLocaleString('ko-KR'), site: PARTNER_LABEL, total, lines: chosen.map(r => ({ name: r.name, amount: r.cost })) }],
      });
      setState('done');
    }, 1200);
  };
  // "예약 진행"으로 저장된 플랜을 불러오면 autoPay가 true가 되어 결제창이 바로 열린다 — 닫힐 때 함께 꺼서 다음 방문에 다시 열리지 않게 한다
  const closePay = () => { setPay(false); setState('ready'); setAgree(false); setPickSlot(false); if (autoPay) onAutoPayHandled(); };
  const activePlans = plans.filter(pl => !pl.archived);
  const saveToSlot = (overwriteId?: string) => { onSavePlan(total, overwriteId); setState('saved'); setPickSlot(false); };
  const onPressSave = () => { if (activePlans.length >= 3) setPickSlot(true); else saveToSlot(); };

  // 실제 예약엔 탑승자별 정보가 필요하다는 걸 보여주는 입력란 — 인원 수만큼, 비워도 결제는 진행된다
  const travelerInfos = Array.from({ length: p.travelers }, (_, i) => trip.travelerInfos[i] ?? emptyTravelerInfo());
  const setTravelerField = (i: number, patch: Partial<TravelerInfo>) => {
    const next = [...travelerInfos]; next[i] = { ...next[i], ...patch };
    setTrip({ ...trip, travelerInfos: next });
  };

  const lbl = (x: string[]) => (x.length ? x.join(', ') : '없음');

  const paymentModal = (
    <Modal visible={pay || autoPay} animationType="slide" transparent statusBarTranslucent onRequestClose={closePay}>
      <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.45)', justifyContent: 'flex-end' }}>
        <View style={{ backgroundColor: C.bg, borderTopWidth: 3, borderColor: C.accent, maxHeight: '88%', paddingBottom: Math.max(insets.bottom, 12) }}>
          {state === 'done' ? (
            <View style={{ padding: 20, gap: 10 }}>
              <Text style={s.h}>예약 요청이 접수됐어요 (데모)</Text>
              <Text style={s.body}>제휴 여행사들에 {chosen.length}개 항목 예약 요청을 준비했습니다. 공급처의 확정 통보 전까지는 “확정”이 아니에요. 준비물과 리마인드는 “홈” 탭에서 확인하세요.</Text>
              <Btn label="닫기" onPress={closePay} />
            </View>
          ) : state === 'saved' ? (
            <View style={{ padding: 20, gap: 10 }}>
              <Text style={s.h}>플랜을 저장했어요</Text>
              <Text style={s.body}>“홈” 화면의 “내 플랜”에서 저장한 일정을 다시 확인하거나 예약을 진행할 수 있어요.</Text>
              <Btn label="닫기" onPress={closePay} />
            </View>
          ) : pickSlot ? (
            <View style={{ padding: 20, gap: 10 }}>
              <Text style={s.h}>어느 플랜에 저장할까요?</Text>
              <Text style={s.body}>이미 3개를 저장했어요. 덮어쓸 플랜을 골라주세요.</Text>
              {activePlans.map(pl => (
                <Btn key={pl.id} kind="ghost" label={`${pl.label} 덮어쓰기 (${pl.trip.destination || '목적지 미정'})`} onPress={() => saveToSlot(pl.id)} />
              ))}
              <Btn kind="ghost" label="취소" onPress={() => setPickSlot(false)} />
            </View>
          ) : (
            <ScrollView contentContainerStyle={{ padding: 16 }}>
              <Text style={s.h}>통합 결제</Text>
              {chosen.map(r => (
                <View key={r.id} style={[s.row, { justifyContent: 'space-between', flexWrap: 'nowrap' }]}>
                  <Text style={[s.body, { flex: 1 }]}>{r.icon} {r.name}</Text>
                  <Text style={s.title}>{won(r.cost)}</Text>
                </View>
              ))}
              <Text style={[s.h, { color: C.accent }]}>총 금액 {won(total)} ({p.travelers}인 기준)</Text>

              <Text style={s.label}>예약자 정보</Text>
              <Text style={s.mute}>실제 예약 시 필요한 정보예요. 지금은 꼭 채우지 않아도 결제를 진행할 수 있어요 (가상의 값도 괜찮아요).</Text>
              {travelerInfos.map((t, i) => (
                <Card key={i}>
                  <Text style={s.title}>{i === 0 ? '예약자 (본인)' : `동반자 ${i}`}</Text>
                  <View style={[s.row, { flexWrap: 'nowrap' }]}>
                    <TextInput style={[s.input, { flex: 2, minWidth: 0 }]} placeholder="이름" value={t.name} onChangeText={v => setTravelerField(i, { name: v })} />
                    <TextInput style={[s.input, { flex: 1, minWidth: 0 }]} placeholder="성별" value={t.gender} onChangeText={v => setTravelerField(i, { gender: v })} />
                    <TextInput style={[s.input, { flex: 1, minWidth: 0 }]} placeholder="나이" value={t.age} keyboardType="number-pad" onChangeText={v => setTravelerField(i, { age: v })} />
                  </View>
                  <TextInput style={s.input} placeholder="주민등록번호" value={t.rrn} onChangeText={v => setTravelerField(i, { rrn: v })} />
                  <TextInput style={s.input} placeholder="여권 번호" value={t.passport} onChangeText={v => setTravelerField(i, { passport: v })} />
                  <TextInput style={s.input} placeholder="연락처" value={t.phone} keyboardType="phone-pad" onChangeText={v => setTravelerField(i, { phone: v })} />
                </Card>
              ))}

              <Text style={s.label}>결제 수단</Text>
              <View style={s.row}>{['카드', '간편결제', '계좌이체'].map(m => <Chip key={m} label={m} on={method === m} onPress={() => setMethod(m)} />)}</View>
              <Pressable style={[s.row, { marginTop: 12 }]} onPress={() => setAgree(!agree)}>
                <Text style={s.body}>{agree ? '☑' : '☐'} 예약 조건 및 취소·환불 규정에 동의합니다</Text>
              </Pressable>
              <Text style={s.mute}>※ 데모 결제입니다. 실제 카드 결제는 제휴 사이트·PG 연동 후 처리됩니다.</Text>
              <Btn label={state === 'busy' ? '결제 중…' : `${won(total)} 결제하기`} disabled={!agree || state === 'busy'} onPress={doPay} />
              <Btn kind="ghost" label={`저장${activePlans.length >= 3 ? ' (3개 저장됨)' : ` (플랜${activePlans.length + 1})`}`} disabled={!chosen.length} onPress={onPressSave} />
              <Btn kind="ghost" label="다시 검토" onPress={() => { closePay(); onReviewAgain(); }} />
            </ScrollView>
          )}
        </View>
      </View>
    </Modal>
  );

  if (trip.step === STEP.REVIEW) {
    return (
      <>
        <Card style={{ backgroundColor: C.accentSoft }}>
          <View style={[s.row, { justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'nowrap' }]}>
            <View>
              <Text style={s.eyebrow}>JOURNEY REVIEW</Text>
              <Text style={s.title}>최종 확인</Text>
            </View>
            {matchPct != null && (
              <View style={{ alignItems: 'flex-end' }}>
                <Text style={[s.h, { color: C.accent }]}>{matchPct}%</Text>
                <Text style={s.label}>JOURNEY MATCH</Text>
              </View>
            )}
          </View>
          <Text style={s.body}>{trip.destination} · {p.travelers}명({COMPANIONS.find(c => c.k === p.companion)?.l}) · 객실 {p.rooms}실</Text>
          <Text style={s.body}>{p.depDate} {p.depHalf === 'AM' ? '오전' : '오후'} 출발 → {p.retDate} {p.retHalf === 'AM' ? '오전' : '오후'} 귀가 ({totalNights(p)}박)</Text>
          <Text style={s.body}>{buildLegs(p).map(l => `${l.from}→${l.to}`).join(' / ')}</Text>
          <Text style={s.body}>🧬 여행 DNA: {lbl(p.styles)}</Text>
          <Text style={s.body}>🍽 음식: {lbl(p.diet)}</Text>
          <Text style={s.body}>🩺 배려: {lbl(p.mobility)}{p.notes ? ` · ${p.notes}` : ''}</Text>
        </Card>

        {itin && (
          <Card>
            <Text style={s.eyebrow}>DAY BY DAY · 총 {plan.reduce((a, c) => a + c.nights, 0) + 1}일</Text>
            {buildDayRows(p, plan, chosen).map(row => <DayRow key={row.day} row={row} today={fmtDate(new Date())} />)}
          </Card>
        )}

        {trip.bookings.length > 0 && (
          <Card>
            <Text style={s.title}>예약 요청 {trip.bookings.length}건 준비됨</Text>
            {trip.bookings.map((b, i) => <Text key={i} style={s.mute}>{b.at} · {b.site} · {won(b.total)} ({b.lines.length}개 항목)</Text>)}
          </Card>
        )}

        <Card style={s.sel}>
          <Text style={s.eyebrow}>ESTIMATED TOTAL</Text>
          <Text style={s.title}>선택 {chosen.length}개 · 예상 합계 {won(total)} / {p.travelers}인 기준</Text>
          <Text style={s.mute}>포함: 선택한 항공·호텔·투어·입장권 (객실 {p.rooms}실). 불포함: 식사, 여행자 보험, 개인 경비, 수수료·환율 변동분. 최종 금액은 공급 사이트 확인 후 확정됩니다.</Text>
          <Btn label="선택 항목 한 번에 예약 요청" disabled={!chosen.length} onPress={() => setPay(true)} />
        </Card>

        {paymentModal}
      </>
    );
  }

  return (
    <>
      <H>a. 왕복 교통편</H>
      {flights.map(r => <ItemRow key={r.id} r={r} on={trip.selected.includes(r.id)} hint={hint(r)} onPress={() => toggle(r)} />)}

      <H>b. 추천 일정</H>
      {ranked.map(({ itin: i, warns, goods }, idx) => {
        const on = i.id === trip.itineraryId;
        return (
          <Pressable key={i.id} onPress={() => choose(i.id)}>
            <Card style={on && s.sel}>
              <Text style={s.title}>{on ? '◉' : '○'} 추천 {idx + 1} · {i.title}</Text>
              <Text style={s.mute}>{i.summary}</Text>
              {goods.length > 0 && <Text style={s.good}>👍 {goods.join(' · ')} 에 적합</Text>}
              {warns.length > 0 && <Text style={s.warn}>⚠ {warns.join(' · ')} 에는 부담될 수 있어요</Text>}
              {nightsByCity(i, totalNights(p)).map((c, idx) => (
                <CityRow key={c.city} idx={idx} city={c.city} nights={c.nights} desc={c.plan.join(' · ')} />
              ))}
              {on && (
                <View style={{ borderTopWidth: 1, borderColor: C.line, paddingTop: 8, gap: 4 }}>
                  <Text style={s.eyebrow}>WHY THIS JOURNEY</Text>
                  <Text style={s.body}>
                    {p.styles.length ? `${p.styles.join('·')}에 관심이 있고` : '입력하신 취향을 바탕으로'} {p.travelers === 1 ? '혼자 떠나는' : '동행과 함께하는'} {totalNights(p)}박 여행이라 이 구성을 골랐어요.
                  </Text>
                  {(warns.length > 0 || p.mobility.length > 0) && (
                    <>
                      <Text style={s.eyebrow}>CONSIDER</Text>
                      <Text style={s.warn}>{warns.length ? `${warns.join('·')}에는 부담될 수 있어요. ` : ''}새벽 픽업 등 이른 일정은 상품 상세에서 시간을 꼭 확인하세요.</Text>
                    </>
                  )}
                </View>
              )}
            </Card>
          </Pressable>
        );
      })}

      {itin && (
        <>
          <H>c. 호텔</H>
          {plan.map(c => (
            <View key={c.city}>
              <Text style={s.sub}>{c.city} · {c.nights}박 · 객실 {p.rooms}실</Text>
              {inPlan.filter(r => r.kind === 'hotel' && r.city === c.city).sort(byScore).map(r =>
                <ItemRow key={r.id} r={r} on={trip.selected.includes(r.id)} hint={hint(r)} onPress={() => toggle(r)} />)}
            </View>
          ))}
          <H>현지 이동</H>
          {section('transit').map(r => <ItemRow key={r.id} r={r} on={trip.selected.includes(r.id)} hint={hint(r)} onPress={() => toggle(r)} />)}
          <H>현지 투어 · 액티비티</H>
          {section('tour').map(r => <ItemRow key={r.id} r={r} on={trip.selected.includes(r.id)} hint={hint(r)} onPress={() => toggle(r)} />)}
          <H>입장권</H>
          {section('ticket').map(r => <ItemRow key={r.id} r={r} on={trip.selected.includes(r.id)} hint={hint(r)} onPress={() => toggle(r)} />)}
        </>
      )}
      {!itin && <Text style={s.mute}>일정을 선택하면 호텔·현지 투어·입장권이 이어서 안내되고, 다음 화면에서 최종 확인·예약을 할 수 있어요.</Text>}

      <Text style={[s.mute, { marginTop: 12 }]}>{PARTNER_NOTICE}</Text>

      {paymentModal}
    </>
  );
}
