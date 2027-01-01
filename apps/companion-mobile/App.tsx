import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Alert, Linking, Modal, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View,
} from 'react-native';
import { SafeAreaProvider, useSafeAreaInsets } from 'react-native-safe-area-context';
import { StatusBar } from 'expo-status-bar';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Location from 'expo-location';
import * as Speech from 'expo-speech';
import { CHECKLIST, EMBASSY, PHRASES, SITES, SPOTS, Spot, won } from './src/data';
import { COMPANIONS, SavedPlan, Trip, emptyTrip, totalNights } from './src/plan';
import { Btn, C, Card, H, s } from './src/ui';
import { PlanScreen, STEP, koDate, resolveTripDetails } from './src/PlanScreen';
import { LANGUAGES, Lang, t } from './src/i18n';

const KEY = 'mytripdocent.trip.v1';
const LANG_KEY = 'mytripdocent.lang.v1';
const PLANS_KEY = 'mytripdocent.plans.v1';

const dist = (a: { latitude: number; longitude: number }, b: { lat: number; lng: number }) => {
  const R = 6371000, r = (d: number) => (d * Math.PI) / 180;
  const dLat = r(b.lat - a.latitude), dLng = r(b.lng - a.longitude);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(r(a.latitude)) * Math.cos(r(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
};
const fmtDist = (m: number) => (m < 1000 ? `${Math.round(m)}m` : `${(m / 1000).toFixed(1)}km`);
const openRoute = (s: Spot) =>
  Linking.openURL(
    Platform.OS === 'ios'
      ? `http://maps.apple.com/?daddr=${s.lat},${s.lng}&dirflg=w`
      : `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lng}&travelmode=walking`,
  );
const speak = (t: string, lang = 'ko-KR') => { Speech.stop(); Speech.speak(t, { language: lang, rate: 0.95 }); };

// ---------- 4. 준비물 · 리마인드 ----------
function Prep({ trip, setTrip }: { trip: Trip; setTrip: (t: Trip) => void }) {
  const d = Math.ceil((new Date(`${trip.profile.depDate}T00:00:00`).getTime() - Date.now()) / 86400000);
  const msg = isNaN(d) ? '일정 탭에서 출발일을 입력하면 D-day 리마인드가 표시돼요.'
    : d > 0 ? `출발까지 D-${d}` : d === 0 ? '오늘 출발! 여권과 보험 증권을 확인하세요.' : '여행 중입니다. 즐거운 여행 되세요!';
  const reminders = [];
  if (!isNaN(d)) {
    if (d <= 30) reminders.push('여권 유효기간·비자 확인');
    if (d <= 7) reminders.push('환전·로밍·eSIM 준비, 짐 싸기 시작');
    if (d <= 1) reminders.push('온라인 체크인, 공항 이동 시간 확인');
  }
  const [nm, setNm] = useState(''); const [ph, setPh] = useState('');
  return (
    <>
      <H>4. 일정 저장 · 준비물 리마인드</H>
      <Card style={{ backgroundColor: C.accentSoft }}><Text style={s.title}>{msg}</Text>
        {reminders.map(r => <Text key={r} style={s.mute}>🔔 {r}</Text>)}</Card>
      {CHECKLIST.map((t, i) => (
        <Pressable key={t} onPress={() => setTrip({ ...trip, checked: trip.checked.includes(i) ? trip.checked.filter(x => x !== i) : [...trip.checked, i] })}>
          <Card><Text style={[s.title, trip.checked.includes(i) && { textDecorationLine: 'line-through', color: C.faint }]}>
            {trip.checked.includes(i) ? '☑' : '☐'} {t}</Text></Card>
        </Pressable>
      ))}
      <H>긴급 연락망</H>
      {trip.contacts.map((c, i) => (
        <Card key={i}><Text style={s.title}>{c.name}</Text><Text style={s.mute}>{c.phone}</Text>
          <Pressable onPress={() => setTrip({ ...trip, contacts: trip.contacts.filter((_, j) => j !== i) })}><Text style={{ color: C.warm }}>삭제</Text></Pressable></Card>
      ))}
      <Card>
        <TextInput style={s.input} placeholder="이름 (가족, 여행사, 보험사…)" value={nm} onChangeText={setNm} />
        <TextInput style={s.input} placeholder="전화번호" keyboardType="phone-pad" value={ph} onChangeText={setPh} />
        <Btn label="연락처 추가" kind="ghost" disabled={!nm.trim() || !ph.trim()} onPress={() => { setTrip({ ...trip, contacts: [...trip.contacts, { name: nm.trim(), phone: ph.trim() }] }); setNm(''); setPh(''); }} />
      </Card>
    </>
  );
}

// ---------- 5-6. 현지: 위치 · 이동 안내 · 도슨트 ----------
function Local() {
  const [pos, setPos] = useState<Location.LocationObjectCoords | null>(null);
  const [tracking, setTracking] = useState(false);
  const [trail, setTrail] = useState(0);
  const [docent, setDocent] = useState(true);
  const [open, setOpen] = useState<string | null>(null);
  const sub = useRef<Location.LocationSubscription | null>(null);
  const last = useRef<Location.LocationObjectCoords | null>(null);
  const announced = useRef<Set<string>>(new Set());
  const docentRef = useRef(docent); docentRef.current = docent;

  const stop = () => { sub.current?.remove(); sub.current = null; setTracking(false); };
  useEffect(() => stop, []);

  const start = async () => {
    const r = await Location.requestForegroundPermissionsAsync();
    if (r.status !== 'granted') { Alert.alert('위치 권한 필요', '설정에서 위치 권한을 허용해 주세요.'); return; }
    announced.current.clear(); setTrail(0); last.current = null;
    sub.current = await Location.watchPositionAsync({ accuracy: Location.Accuracy.High, distanceInterval: 10 }, loc => {
      const c = loc.coords; setPos(c);
      if (last.current) setTrail(t => t + dist(c, { lat: last.current!.latitude, lng: last.current!.longitude }));
      last.current = c;
      for (const sp of SPOTS) {
        if (dist(c, sp) < 150 && !announced.current.has(sp.id)) {
          announced.current.add(sp.id);
          setOpen(sp.id);
          if (docentRef.current) speak(`${sp.name}에 가까워졌어요. ${sp.teaser} ${sp.history}`);
        }
      }
    });
    setTracking(true);
  };

  const sorted = useMemo(() => (pos ? [...SPOTS].sort((a, b) => dist(pos, a) - dist(pos, b)) : SPOTS), [pos]);
  return (
    <>
      <H>5. 내 위치 · 이동 안내</H>
      <Card>
        <Text style={s.mute}>{pos ? `현재 위치 ${pos.latitude.toFixed(5)}, ${pos.longitude.toFixed(5)}` : '위치 추적을 시작하세요.'}</Text>
        <Text style={s.title}>이동 거리 {fmtDist(trail)}</Text>
        <Btn label={tracking ? '추적 중지' : '내 위치 추적 시작'} kind={tracking ? 'ghost' : 'primary'} onPress={tracking ? stop : start} />
        <Pressable style={s.row} onPress={() => setDocent(!docent)}>
          <Text style={s.title}>{docent ? '🎧 도슨트 모드 ON' : '🔇 도슨트 모드 OFF'}</Text>
        </Pressable>
        <Text style={s.mute}>도슨트 모드가 켜져 있으면 150m 이내로 스팟에 다가갈 때 자동으로 음성 안내해요.</Text>
      </Card>
      <H>6. 주변 스팟 · 도슨트</H>
      {sorted.map(sp => (
        <Card key={sp.id} style={open === sp.id && s.sel}>
          <Pressable onPress={() => setOpen(open === sp.id ? null : sp.id)}>
            <Text style={s.title}>{sp.icon} {sp.name} <Text style={s.mute}>· {sp.kind}{pos ? ` · ${fmtDist(dist(pos, sp))}` : ''}</Text></Text>
            <Text style={s.mute}>{sp.teaser}</Text>
          </Pressable>
          {open === sp.id && (
            <View style={{ marginTop: 8, gap: 6 }}>
              <Text style={s.body}>📜 역사: {sp.history}</Text>
              <Text style={s.body}>⭐ 꼭 해볼 것: {sp.mustDo}</Text>
              {sp.bestDish && <Text style={s.body}>🍴 추천 음식: {sp.bestDish}</Text>}
              <Text style={s.body}>✨ 100% 즐기기: {sp.fullyEnjoy}</Text>
              <Text style={s.body}>📷 포토 스팟/구도: {sp.photoSpot}</Text>
              <View style={s.row}>
                <Btn label="🔊 해설 듣기" kind="ghost" onPress={() => speak(`${sp.name}. ${sp.history} 꼭 해볼 것. ${sp.mustDo} ${sp.bestDish ?? ''} ${sp.fullyEnjoy} 사진 팁. ${sp.photoSpot}`)} />
                <Btn label="🧭 길찾기" onPress={() => openRoute(sp)} />
              </View>
            </View>
          )}
        </Card>
      ))}
    </>
  );
}

// ---------- 7. 번역 ----------
function Translate() {
  const [text, setText] = useState('');
  const [out, setOut] = useState('');
  const [busy, setBusy] = useState(false);
  const [lang, setLang] = useState<'tr' | 'en' | 'ja'>('tr');
  const locale = { tr: 'tr-TR', en: 'en-US', ja: 'ja-JP' }[lang];
  const go = async () => {
    setBusy(true);
    try {
      const r = await fetch(`https://api.mymemory.translated.net/get?q=${encodeURIComponent(text)}&langpair=ko|${lang}`);
      const j = await r.json();
      const t = j?.responseData?.translatedText;
      // mymemory's free tier returns HTTP 200-shaped JSON even when the daily quota is used up,
      // with the warning text standing in for translatedText — treat that as a failure, not a translation.
      if (j?.responseStatus !== 200 || !t || /MYMEMORY WARNING/i.test(t)) {
        setOut('번역 서비스 일일 한도 초과 또는 오류입니다. 아래 오프라인 표현집을 이용하세요.');
      } else {
        setOut(t);
      }
    } catch { setOut('네트워크 오류: 아래 오프라인 표현집을 이용하세요.'); }
    setBusy(false);
  };
  return (
    <>
      <H>7. 번역 · 통역</H>
      <Card>
        <View style={s.row}>{(['tr', 'en', 'ja'] as const).map(l => (
          <Pressable key={l} onPress={() => setLang(l)} style={[s.chip, lang === l && { backgroundColor: C.accent }]}>
            <Text style={{ color: lang === l ? '#fff' : C.ink }}>{{ tr: '터키어', en: '영어', ja: '일본어' }[l]}</Text></Pressable>))}</View>
        <TextInput style={[s.input, { minHeight: 70 }]} multiline placeholder="한국어로 입력 (키보드 음성입력 🎤 사용 가능)" value={text} onChangeText={setText} />
        <Btn label={busy ? '번역 중…' : '번역'} disabled={!text.trim() || busy} onPress={go} />
        {!!out && (<><Text style={[s.title, { fontSize: 22 }]}>{out}</Text>
          <Btn label="🔊 현지인에게 들려주기" kind="ghost" onPress={() => speak(out, locale)} /></>)}
      </Card>
      <H>오프라인 필수 표현 (터키어)</H>
      {PHRASES.map(p => (
        <Pressable key={p.ko} onPress={() => speak(p.local, 'tr-TR')}>
          <Card><Text style={s.mute}>{p.ko}</Text><Text style={s.title}>{p.local}  🔊</Text></Card>
        </Pressable>
      ))}
    </>
  );
}

// ---------- 8. SOS ----------
function Sos({ trip }: { trip: Trip }) {
  const [pos, setPos] = useState<string>('');
  const call = (n: string) => Linking.openURL(`tel:${n.replace(/[^+\d]/g, '')}`);
  const locate = async () => {
    const r = await Location.requestForegroundPermissionsAsync();
    if (r.status !== 'granted') return;
    const p = await Location.getCurrentPositionAsync({});
    setPos(`https://maps.google.com/?q=${p.coords.latitude},${p.coords.longitude}`);
  };
  useEffect(() => { locate(); }, []);
  const helpKo = '도와주세요. 저는 한국에서 온 여행자입니다. 지금 위험한 상황입니다.';
  const helpTr = 'Yardım edin lütfen. Kore\'den gelen bir turistim. Acil durumdayım.';
  return (
    <>
      <H>8. SOS</H>
      <Card style={{ backgroundColor: C.warmSoft }}>
        <Text style={s.title}>{EMBASSY.name}</Text><Text style={s.mute}>{EMBASSY.note}</Text>
        <Btn kind="warm" label={`📞 ${EMBASSY.consularLabel}`} onPress={() => call(EMBASSY.consularCall)} />
        <Btn kind="ghost" label="🚓 경찰 155 (튀르키예)" onPress={() => call('155')} />
        <Btn kind="ghost" label="🚑 구급·응급의료 112" onPress={() => call('112')} />
        <Text style={s.mute}>※ 여행사·보험사 등 24시간 지원 번호는 아래 긴급연락망에 등록하세요.</Text>
      </Card>
      <Card>
        <Text style={s.title}>현지인에게 도움 요청</Text>
        <Text style={s.mute}>{helpKo}</Text>
        <Text style={[s.title, { fontSize: 20 }]}>{helpTr}</Text>
        <Btn label="🔊 현지어로 크게 말하기" onPress={() => speak(helpTr, 'tr-TR')} />
      </Card>
      <H>내 긴급연락망 · 여행사 · 보험사</H>
      {trip.contacts.length === 0 && <Text style={s.mute}>홈 탭의 준비 화면에서 연락처를 등록하세요.</Text>}
      {trip.contacts.map((c, i) => (
        <Card key={i}><Text style={s.title}>{c.name} · {c.phone}</Text>
          <View style={s.row}>
            <Btn label="전화" onPress={() => call(c.phone)} />
            <Btn label="위치 문자" kind="ghost" onPress={() => Linking.openURL(`sms:${c.phone}${Platform.OS === 'ios' ? '&' : '?'}body=${encodeURIComponent(`긴급 상황입니다. 내 위치: ${pos || '확인 중'}`)}`)} />
          </View></Card>
      ))}
    </>
  );
}

// 하단 탭은 4개만 — SOS는 상단 헤더의 상시 버튼으로, 준비물/의견은 홈에서 바로가기로 연결한다
type TabKey = 'home' | 'plan' | 'local' | 'ai' | 'prep' | 'sos' | 'fb';
const tabsFor = (lang: Lang): { k: TabKey; l: string; e: string }[] => [
  { k: 'home', l: t(lang, 'home'), e: 'HOME' }, { k: 'plan', l: t(lang, 'journey'), e: 'JOURNEY' },
  { k: 'local', l: t(lang, 'today'), e: 'TODAY' }, { k: 'ai', l: 'AI', e: 'AI' },
];
const TAB_ORDER: TabKey[] = ['home', 'plan', 'local', 'ai'];
const SUB_SCREENS: TabKey[] = ['prep', 'sos', 'fb'];

// 일정 탭은 자체 단계별 이전/다음이 있으니 제외하고, 나머지 모든 화면 맨 아래에
// "← 이전 / 다음 →"을 둬 실제 작동하는 것처럼 어디서든 넘나들 수 있게 한다
function ScreenNav({ tab, go }: { tab: TabKey; go: (k: TabKey) => void }) {
  if (tab === 'plan') return null;
  const i = TAB_ORDER.indexOf(tab);
  const back = SUB_SCREENS.includes(tab) ? 'home' : i > 0 ? TAB_ORDER[i - 1] : null;
  const fwd = SUB_SCREENS.includes(tab) ? null : TAB_ORDER[(i + 1) % TAB_ORDER.length];
  if (!back && !fwd) return null;
  return (
    <View style={[s.row, { flexWrap: 'nowrap', marginTop: 16 }]}>
      {back && <Btn kind="ghost" label="이전" onPress={() => go(back as TabKey)} />}
      {fwd && <Btn label="다음" onPress={() => go(fwd)} />}
    </View>
  );
}

// ---------- 홈 — 내 여행 요약 + 준비물 · 의견으로 가는 길 ----------
function Home({ trip, go }: { trip: Trip; go: (k: TabKey) => void }) {
  const p = trip.profile;
  const started = trip.itineraryId != null || trip.bookings.length > 0 || trip.step > 0;
  return (
    <>
      <H>홈</H>
      {started && (
        <Card style={{ backgroundColor: C.accentSoft }}>
          <Text style={s.eyebrow}>MY JOURNEY</Text>
          <Text style={s.title}>{trip.destination} · {p.travelers}명({COMPANIONS.find(c => c.k === p.companion)?.l}) · {totalNights(p)}박</Text>
          <Text style={s.body}>{p.depDate} 출발 → {p.retDate} 귀가</Text>
          <Btn label="일정 이어서 보기" onPress={() => go('plan')} />
        </Card>
      )}
      {!started && (
        <Card>
          <Text style={s.title}>아직 만든 여행이 없어요</Text>
          <Text style={s.mute}>“일정” 탭에서 내 여행을 만들어보세요.</Text>
          <Btn label="일정 만들러 가기" onPress={() => go('plan')} />
        </Card>
      )}
      <Card>
        <Text style={s.title}>🧳 준비물 · 리마인드</Text>
        <Text style={s.mute}>출발 전 체크리스트와 긴급연락망을 관리하세요.</Text>
        <Btn kind="ghost" label="준비 화면 열기" onPress={() => go('prep')} />
      </Card>
      <Card>
        <Text style={s.title}>📧 의견 보내기</Text>
        <Text style={s.mute}>앱을 써 보신 소감을 남겨 주세요.</Text>
        <Btn kind="ghost" label="의견 작성하기" onPress={() => go('fb')} />
      </Card>
    </>
  );
}

// ---------- 테스터 의견 보내기 ----------
const FB_AXES = [
  ['journey', '여행 일정 추천이 마음에 들었나요?'],
  ['booking', '예약·결제 흐름이 사용하기 편했나요?'],
  ['local', '현지 위치·도슨트 안내가 유용했나요?'],
  ['translate', '번역·통역 기능이 도움이 됐나요?'],
  ['sos', 'SOS 기능이 안심이 됐나요?'],
] as const;
const FEEDBACK_EMAIL = 'joachimjang@gmail.com';

function Feedback() {
  const [scores, setScores] = useState<Record<string, number>>({});
  const [name, setName] = useState('');
  const [comment, setComment] = useState('');
  const send = () => {
    const lines = FB_AXES.map(([k, q]) => `${q} ${scores[k] ?? '-'}/5`).join('\n');
    const body = `테스터: ${name || '익명'}\n\n${lines}\n\n자유 의견 · 안 되는 기능:\n${comment}`;
    Linking.openURL(`mailto:${FEEDBACK_EMAIL}?subject=${encodeURIComponent('My Trip Docent 테스트 의견')}&body=${encodeURIComponent(body)}`);
  };
  return (
    <>
      <H>의견 보내기</H>
      <Card>
        <Text style={s.mute}>앱을 써 보신 소감을 남겨 주세요. &apos;이메일로 보내기&apos;를 누르면 메일 작성 화면이 열립니다.</Text>
        <Text style={s.label}>이름 (선택)</Text>
        <TextInput style={s.input} placeholder="예: 테스터1" value={name} onChangeText={setName} />
      </Card>
      {FB_AXES.map(([k, q]) => (
        <Card key={k}>
          <Text style={s.title}>{q}</Text>
          <View style={s.row}>
            {[1, 2, 3, 4, 5].map(n => (
              <Pressable key={n} onPress={() => setScores({ ...scores, [k]: n })}
                style={[s.chip, scores[k] === n && { backgroundColor: C.dark, borderColor: C.dark }]}>
                <Text style={{ color: scores[k] === n ? '#fff' : C.ink, fontWeight: '700' }}>{n}</Text>
              </Pressable>
            ))}
          </View>
        </Card>
      ))}
      <Card>
        <Text style={s.title}>자유 의견 · 아쉬운 점 · 안 되는 기능</Text>
        <TextInput style={[s.input, { minHeight: 100, textAlignVertical: 'top' }]} multiline
          placeholder="자유롭게 적어 주세요" value={comment} onChangeText={setComment} />
      </Card>
      <Btn label="📧 의견 이메일로 보내기" onPress={send} />
    </>
  );
}

function Landing({ onStart, onBrowse, onSos, onMyBookings, onMyPlans, bookingCount, planCount, lang, onChooseLang }: {
  onStart: () => void; onBrowse: () => void; onSos: () => void;
  onMyBookings: () => void; onMyPlans: () => void; bookingCount: number; planCount: number;
  lang: Lang; onChooseLang: (l: Lang) => void;
}) {
  const [showLang, setShowLang] = useState(false);
  const current = LANGUAGES.find(l => l.code === lang) ?? LANGUAGES[0];
  return (
    <View style={{ flex: 1, backgroundColor: C.dark }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={[s.brandWrap]}>
          <View style={s.brandDot} />
          <View><Text style={[s.brand, { color: '#fff' }]}>MY TRIP DOCENT</Text><Text style={[s.brandSub, { color: '#C9C5C1' }]}>C-CUBE COMPANION</Text></View>
        </View>
        <Pressable onPress={() => setShowLang(true)} style={{ borderWidth: 1, borderColor: '#8A8581', paddingHorizontal: 10, paddingVertical: 6, marginRight: 8 }}>
          <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>🌐 {current.label}</Text>
        </Pressable>
        <Pressable style={s.sosBtn} onPress={onSos}><Text style={s.sosT}>SOS</Text></Pressable>
      </View>
      <View style={{ flex: 1, justifyContent: 'flex-end', padding: 20, gap: 8 }}>
        <Text style={[s.brandSub, { color: '#FF9C86' }]}>YOUR PERSONAL JOURNEY</Text>
        <Text style={[s.hero, { color: '#fff', fontSize: 38, lineHeight: 46 }]}>{t(lang, 'heroQuestion')}</Text>
        <Text style={{ color: '#C9C5C1', lineHeight: 21 }}>{t(lang, 'heroSub')}</Text>
        {/* Btn의 flexGrow:1은 가로 버튼열에서 쓰려는 것 — flex:1 세로 컨테이너에 혼자 두면 화면을 다 채워버려서 View로 감싼다 */}
        <View><Btn label={t(lang, 'startCta')} onPress={onStart} /></View>
        <Pressable onPress={onBrowse} style={{ borderWidth: 2, borderColor: '#fff', paddingVertical: 14, paddingHorizontal: 16, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '800', fontSize: 15 }}>{t(lang, 'browseCta')}</Text>
          <Text style={{ color: '#8A8581', fontSize: 11, fontWeight: '800', letterSpacing: 1 }}>TRAVELSHOP</Text>
        </Pressable>
        {(bookingCount > 0 || planCount > 0) && (
          <View style={[s.row, { flexWrap: 'nowrap' }]}>
            {bookingCount > 0 && (
              <Pressable onPress={onMyBookings} style={{ flex: 1, borderWidth: 1, borderColor: '#8A8581', paddingVertical: 10, alignItems: 'center' }}>
                <Text style={{ color: '#fff', fontWeight: '700', fontSize: 13 }}>{t(lang, 'myBookings')} ({bookingCount})</Text>
              </Pressable>
            )}
            {planCount > 0 && (
              <Pressable onPress={onMyPlans} style={{ flex: 1, borderWidth: 1, borderColor: '#8A8581', paddingVertical: 10, alignItems: 'center' }}>
                <Text style={{ color: '#fff', fontWeight: '700', fontSize: 13 }}>{t(lang, 'myPlans')} ({planCount})</Text>
              </Pressable>
            )}
          </View>
        )}
        <View style={[s.row, { justifyContent: 'space-between', marginTop: 10 }]}>
          {[['10,000+', 'TOURS'], ['2,500+', 'OPERATORS'], ['160+', 'COUNTRIES']].map(([n, l]) => (
            <View key={l} style={{ alignItems: 'center', flex: 1 }}>
              <Text style={{ color: '#fff', fontWeight: '900', fontSize: 16 }}>{n}</Text>
              <Text style={{ color: '#8A8581', fontSize: 10, letterSpacing: 1 }}>{l}</Text>
            </View>
          ))}
        </View>
        <Text style={{ color: '#8A8581', fontSize: 10, textAlign: 'center', letterSpacing: 1 }}>SAMPLE DEMO</Text>
      </View>
      <Modal visible={showLang} animationType="slide" transparent statusBarTranslucent onRequestClose={() => setShowLang(false)}>
        <View style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.45)', justifyContent: 'flex-end' }}>
          <View style={{ backgroundColor: C.dark, borderTopWidth: 3, borderColor: C.accent, maxHeight: '75%' }}>
            <ScrollView contentContainerStyle={{ padding: 20, gap: 4 }}>
              <Text style={{ color: '#fff', fontWeight: '900', fontSize: 18, marginBottom: 8 }}>{t(lang, 'langPickerTitle')}</Text>
              {LANGUAGES.map(l => (
                <Pressable
                  key={l.code}
                  disabled={!l.supported}
                  onPress={() => { onChooseLang(l.code as Lang); setShowLang(false); }}
                  style={[s.row, { justifyContent: 'space-between', paddingVertical: 12, borderBottomWidth: 1, borderColor: '#333', flexWrap: 'nowrap', opacity: l.supported ? 1 : 0.4 }]}
                >
                  <Text style={{ color: l.code === lang ? '#FF9C86' : '#fff', fontWeight: l.code === lang ? '800' : '600', fontSize: 15 }}>{l.label}</Text>
                  {!l.supported && <Text style={{ color: '#8A8581', fontSize: 11 }}>{t(lang, 'comingSoon')}</Text>}
                  {l.supported && l.code === lang && <Text style={{ color: '#FF9C86', fontSize: 15 }}>✓</Text>}
                </Pressable>
              ))}
              <View style={{ marginTop: 10 }}><Btn kind="ghost" label={t(lang, 'done')} onPress={() => setShowLang(false)} /></View>
            </ScrollView>
          </View>
        </View>
      </Modal>
    </View>
  );
}

// 참고 디자인 01a — "둘러보기"는 내부 추천 화면이 아니라 공급사 사이트 미리보기(지금은 외부 브라우저,
// Phase 2에선 앱 안에서 이어짐)를 먼저 보여준다. 실제 상품은 CATALOG이 아니라 SITES의 진짜 URL로 연결한다.
function TravelShopPreview({ onContinue, onBack }: { onContinue: () => void; onBack: () => void }) {
  return (
    <View style={{ flex: 1, backgroundColor: C.dark }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={s.brandWrap}>
          <View style={s.brandDot} />
          <View><Text style={[s.brand, { color: '#fff' }]}>MY TRIP DOCENT</Text><Text style={[s.brandSub, { color: '#C9C5C1' }]}>C-CUBE COMPANION</Text></View>
        </View>
      </View>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 10, flexGrow: 1, justifyContent: 'flex-start' }}>
        <Text style={[s.brandSub, { color: '#FF9C86' }]}>SUPPLIER SITE · IN-APP</Text>
        <Text style={[s.hero, { color: '#fff', fontSize: 26, lineHeight: 32 }]}>TRAVELSHOP 둘러보기</Text>
        <Text style={{ color: '#C9C5C1', lineHeight: 20 }}>
          지금은(Phase 1) 아래 공급사 사이트를 외부 브라우저로 열어요. Phase 2에서는 이 탐색이 C-Cube 안에서 그대로 이어집니다.
        </Text>
        <View style={{ marginTop: 6, gap: 10 }}>
          {SITES.map(site => (
            <Pressable key={site.id} onPress={() => Linking.openURL(site.url)}
              style={{ borderWidth: 2, borderColor: '#fff', padding: 14, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
              <View style={{ flex: 1, paddingRight: 8 }}>
                <Text style={{ color: '#fff', fontWeight: '800', fontSize: 15 }}>{site.name}</Text>
                <Text style={{ color: '#8A8581', fontSize: 12, marginTop: 2 }}>{site.desc}</Text>
              </View>
              <Text style={{ color: '#FF9C86', fontWeight: '900', fontSize: 12, letterSpacing: 1 }}>OPEN</Text>
            </Pressable>
          ))}
        </View>
        <View style={{ marginTop: 14 }}><Btn label="내 취향으로 추천받기 →" onPress={onContinue} /></View>
        <Pressable onPress={onBack} style={{ paddingVertical: 10, alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '700' }}>← 처음으로 돌아가기</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

// ---------- 내 예약 ----------
function MyBookingsScreen({ bookings, onBack }: { bookings: Trip['bookings']; onBack: () => void }) {
  return (
    <View style={{ flex: 1, backgroundColor: C.dark }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={s.brandWrap}><View style={s.brandDot} /><Text style={[s.brand, { color: '#fff' }]}>내 예약</Text></View>
      </View>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 10 }}>
        {bookings.length === 0 && <Text style={{ color: '#C9C5C1' }}>예약 요청 내역이 없어요.</Text>}
        {bookings.map((b, i) => (
          <View key={i} style={{ borderWidth: 1, borderColor: '#8A8581', padding: 14, gap: 4 }}>
            <Text style={{ color: '#fff', fontWeight: '800' }}>{b.site} · {won(b.total)}</Text>
            <Text style={{ color: '#8A8581', fontSize: 12 }}>{b.at} · {b.lines.length}개 항목</Text>
            {b.lines.map((l, j) => <Text key={j} style={{ color: '#C9C5C1', fontSize: 12 }}>· {l.name} ({won(l.amount)})</Text>)}
          </View>
        ))}
        <Pressable onPress={onBack} style={{ paddingVertical: 10, alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '700' }}>← 처음으로 돌아가기</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

// ---------- 내 플랜 — 결제 화면에서 "저장"한 일정을 최대 3개까지 모아 본다 ----------
const planSummaryLine = (pl: SavedPlan) => {
  const p = pl.trip.profile;
  return `${pl.trip.destination || '목적지 미정'} · ${p.depDate} → ${p.retDate} (${totalNights(p)}박) · ${p.travelers}명`;
};

function MyPlansScreen({ plans, onBack, onResume, onDelete, onArchive, onUnarchive, onCompare }: {
  plans: SavedPlan[]; onBack: () => void; onResume: (pl: SavedPlan) => void;
  onDelete: (id: string) => void; onArchive: (id: string) => void; onUnarchive: (id: string) => void; onCompare: () => void;
}) {
  const active = plans.filter(pl => !pl.archived);
  const archived = plans.filter(pl => pl.archived);
  // RN Web은 Alert.alert의 취소/확인 버튼을 지원하지 않으므로, 한 번 더 눌러 확인하는 인라인 방식을 쓴다
  const [deleteArmed, setDeleteArmed] = useState<string | null>(null);
  return (
    <View style={{ flex: 1, backgroundColor: C.dark }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={s.brandWrap}><View style={s.brandDot} /><Text style={[s.brand, { color: '#fff' }]}>내 플랜</Text></View>
      </View>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 10 }}>
        {active.length === 0 && <Text style={{ color: '#C9C5C1' }}>저장된 플랜이 없어요.</Text>}
        {active.length >= 2 && (
          <Pressable onPress={onCompare} style={{ borderWidth: 2, borderColor: '#fff', paddingVertical: 12, alignItems: 'center' }}>
            <Text style={{ color: '#fff', fontWeight: '800' }}>플랜 비교하기</Text>
          </Pressable>
        )}
        {active.map(pl => (
          <View key={pl.id} style={{ borderWidth: 1, borderColor: '#8A8581', padding: 14, gap: 6 }}>
            <Text style={{ color: '#fff', fontWeight: '800' }}>{pl.label} · {won(pl.total)}</Text>
            <Text style={{ color: '#C9C5C1', fontSize: 12 }}>{planSummaryLine(pl)}</Text>
            <Text style={{ color: '#8A8581', fontSize: 11 }}>저장: {pl.savedAt}</Text>
            <View style={[s.row, { flexWrap: 'nowrap', marginTop: 4 }]}>
              <Pressable onPress={() => onResume(pl)} style={{ flex: 1, backgroundColor: C.accent, paddingVertical: 8, alignItems: 'center' }}>
                <Text style={{ color: '#fff', fontWeight: '800', fontSize: 12 }}>예약 진행</Text>
              </Pressable>
              <Pressable onPress={() => onArchive(pl.id)} style={{ flex: 1, borderWidth: 1, borderColor: '#8A8581', paddingVertical: 8, alignItems: 'center' }}>
                <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>플랜 보관</Text>
              </Pressable>
              <Pressable
                onPress={() => (deleteArmed === pl.id ? onDelete(pl.id) : setDeleteArmed(pl.id))}
                style={{ flex: 1, borderWidth: 1, borderColor: deleteArmed === pl.id ? '#E2483C' : '#8A8581', paddingVertical: 8, alignItems: 'center' }}
              >
                <Text style={{ color: deleteArmed === pl.id ? '#E2483C' : '#fff', fontWeight: '700', fontSize: 12 }}>
                  {deleteArmed === pl.id ? '한 번 더 눌러 삭제' : '플랜 삭제'}
                </Text>
              </Pressable>
            </View>
          </View>
        ))}
        {archived.length > 0 && (
          <>
            <Text style={{ color: '#8A8581', fontSize: 11, letterSpacing: 1, marginTop: 10 }}>보관함</Text>
            {archived.map(pl => (
              <View key={pl.id} style={{ borderWidth: 1, borderColor: '#4A4540', padding: 14, gap: 6 }}>
                <Text style={{ color: '#C9C5C1', fontWeight: '800' }}>{pl.label} · {won(pl.total)}</Text>
                <Text style={{ color: '#8A8581', fontSize: 12 }}>{planSummaryLine(pl)}</Text>
                <Pressable onPress={() => onUnarchive(pl.id)} style={{ borderWidth: 1, borderColor: '#8A8581', paddingVertical: 8, alignItems: 'center' }}>
                  <Text style={{ color: '#fff', fontWeight: '700', fontSize: 12 }}>복원</Text>
                </Pressable>
              </View>
            ))}
          </>
        )}
        <Pressable onPress={onBack} style={{ paddingVertical: 10, alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '700' }}>← 처음으로 돌아가기</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

const KIND_LABEL: Record<string, string> = { flight: '항공', transit: '현지 이동', hotel: '호텔', tour: '투어·액티비티', ticket: '입장권' };
const KIND_ORDER = ['flight', 'transit', 'hotel', 'tour', 'ticket'];

type DetailEntry = { pl: SavedPlan } & ReturnType<typeof resolveTripDetails>;

const tableCell = { borderWidth: 0.5, borderColor: '#999', padding: 8 };
const TableRow = ({ label, details, render }: {
  label: string; details: DetailEntry[]; render: (d: DetailEntry) => React.ReactNode;
}) => (
  <View style={{ flexDirection: 'row' }}>
    <View style={[tableCell, { width: 96, backgroundColor: '#EEE' }]}>
      <Text style={{ fontWeight: '800', fontSize: 11, color: '#111' }}>{label}</Text>
    </View>
    {details.map((d, i) => <View key={i} style={[tableCell, { flex: 1 }]}>{render(d)}</View>)}
  </View>
);

// PDF(인쇄)로 낼 때만 쓰는 A4 가로형 표 — 플랜마다 한 열, 비교 항목마다 한 행.
// 화면용 진한 배경 테마 대신 실제로 인쇄해 보기 좋은 흰 배경·검정 텍스트로 만든다.
function CompareTable({ details }: { details: DetailEntry[] }) {
  return (
    <View style={{ backgroundColor: '#fff', padding: 16 }}>
      <Text style={{ fontSize: 18, fontWeight: '900', color: '#111', marginBottom: 10 }}>플랜 비교 리포트</Text>
      <TableRow label="" details={details} render={({ pl, itin }) => (
        <>
          <Text style={{ fontSize: 14, fontWeight: '900', color: '#111' }}>{pl.label}</Text>
          {itin && <Text style={{ fontSize: 11, color: '#555' }}>{itin.title}</Text>}
        </>
      )} />
      <TableRow label="목적지" details={details} render={({ pl }) => <Text style={{ fontSize: 11, color: '#222' }}>{pl.trip.destination || '-'}</Text>} />
      <TableRow label="일정" details={details} render={({ pl }) => (
        <Text style={{ fontSize: 11, color: '#222' }}>{pl.trip.profile.depDate} → {pl.trip.profile.retDate} ({totalNights(pl.trip.profile)}박)</Text>
      )} />
      <TableRow label="인원" details={details} render={({ pl }) => <Text style={{ fontSize: 11, color: '#222' }}>{pl.trip.profile.travelers}명</Text>} />
      <TableRow label="여행 스타일" details={details} render={({ pl }) => <Text style={{ fontSize: 11, color: '#222' }}>{pl.trip.profile.styles.join(', ') || '-'}</Text>} />
      <TableRow label="예상 총액" details={details} render={({ pl }) => <Text style={{ fontSize: 12, fontWeight: '800', color: '#C0392B' }}>{won(pl.total)}</Text>} />
      <TableRow label="DAY BY DAY" details={details} render={({ dayRows }) => (
        <View style={{ gap: 2 }}>
          {dayRows.map(row => (
            <Text key={row.day} style={{ fontSize: 10, color: '#333' }}>DAY {row.day} · {koDate(row.date)} · {row.title}</Text>
          ))}
        </View>
      )} />
      <TableRow label="선택 항목" details={details} render={({ chosen }) => (
        <View style={{ gap: 2 }}>
          {KIND_ORDER.filter(k => chosen.some(r => r.kind === k)).map(k => (
            <View key={k} style={{ marginTop: 2 }}>
              <Text style={{ fontSize: 10, fontWeight: '800', color: '#A84B2A' }}>{KIND_LABEL[k]}</Text>
              {chosen.filter(r => r.kind === k).map(r => (
                <Text key={r.id} style={{ fontSize: 10, color: '#333' }}>{r.icon} {r.name}{r.city ? ` (${r.city})` : ''} — {won(r.cost)}</Text>
              ))}
            </View>
          ))}
        </View>
      )} />
    </View>
  );
}

// ---------- 플랜 비교하기 — 저장한 플랜 2~3개를 한 페이지에서 비교하고 PDF로 저장한다 ----------
// 금액·일정·스타일만으로는 실제 비교가 안 되므로, 일자별(DAY BY DAY) 일정과 선택한 항목 전체를
// Recommend·Review 화면과 같은 로직(resolveTripDetails)으로 다시 계산해 그대로 담는다.
function ComparePlansScreen({ plans, onBack }: { plans: SavedPlan[]; onBack: () => void }) {
  const rows: [string, (pl: SavedPlan) => string][] = [
    ['목적지', pl => pl.trip.destination || '-'],
    ['일정', pl => `${pl.trip.profile.depDate} → ${pl.trip.profile.retDate} (${totalNights(pl.trip.profile)}박)`],
    ['인원', pl => `${pl.trip.profile.travelers}명`],
    ['여행 스타일', pl => pl.trip.profile.styles.join(', ') || '-'],
    ['예상 총액', pl => won(pl.total)],
  ];
  // PDF는 화면의 세로 카드 나열이 아니라 A4 가로형 표(플랜마다 한 열)로 인쇄한다 —
  // 인쇄 직전 표 전용 화면으로 바꿔 window.print()를 호출하고, 끝나면 되돌린다.
  const [printMode, setPrintMode] = useState(false);
  useEffect(() => {
    if (Platform.OS !== 'web') return;
    const style = document.createElement('style');
    style.textContent = '@page { size: A4 landscape; margin: 12mm; }';
    document.head.appendChild(style);
    return () => { document.head.removeChild(style); };
  }, []);
  const savePdf = () => {
    if (Platform.OS !== 'web') { Alert.alert('PDF로 저장', 'PDF 저장은 웹 버전에서 지원돼요. 휴대폰 브라우저로 이 화면을 열어 저장해주세요.'); return; }
    setPrintMode(true);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      (globalThis as { print?: () => void }).print?.();
      setPrintMode(false);
    }));
  };
  if (printMode) return <CompareTable details={plans.map(pl => ({ pl, ...resolveTripDetails(pl.trip) }))} />;
  return (
    <View style={{ flex: 1, backgroundColor: C.dark }}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <View style={s.brandWrap}><View style={s.brandDot} /><Text style={[s.brand, { color: '#fff' }]}>플랜 비교하기</Text></View>
      </View>
      <ScrollView contentContainerStyle={{ padding: 20, gap: 10 }}>
        {plans.map(pl => {
          const { itin, chosen, dayRows } = resolveTripDetails(pl.trip);
          return (
            <View key={pl.id} style={{ borderWidth: 2, borderColor: '#fff', padding: 14, gap: 6 }}>
              <Text style={{ color: '#fff', fontWeight: '900', fontSize: 16 }}>{pl.label}{itin ? ` · ${itin.title}` : ''}</Text>
              {rows.map(([k, f]) => (
                <View key={k} style={[s.row, { justifyContent: 'space-between', flexWrap: 'nowrap' }]}>
                  <Text style={{ color: '#8A8581', fontSize: 12 }}>{k}</Text>
                  <Text style={{ color: '#fff', fontSize: 12, fontWeight: '700' }}>{f(pl)}</Text>
                </View>
              ))}

              {dayRows.length > 0 && (
                <View style={{ marginTop: 8, gap: 2 }}>
                  <Text style={{ color: '#8A8581', fontSize: 11, letterSpacing: 1 }}>DAY BY DAY</Text>
                  {dayRows.map(row => (
                    <Text key={row.day} style={{ color: '#C9C5C1', fontSize: 12 }}>
                      DAY {row.day} · {koDate(row.date)} · {row.title}
                    </Text>
                  ))}
                </View>
              )}

              {chosen.length > 0 && (
                <View style={{ marginTop: 8, gap: 2 }}>
                  <Text style={{ color: '#8A8581', fontSize: 11, letterSpacing: 1 }}>선택 항목 ({chosen.length}개)</Text>
                  {KIND_ORDER.filter(k => chosen.some(r => r.kind === k)).map(k => (
                    <View key={k} style={{ marginTop: 2 }}>
                      <Text style={{ color: '#FF9C86', fontSize: 11, fontWeight: '800' }}>{KIND_LABEL[k]}</Text>
                      {chosen.filter(r => r.kind === k).map(r => (
                        <View key={r.id} style={[s.row, { justifyContent: 'space-between', flexWrap: 'nowrap' }]}>
                          <Text style={{ color: '#C9C5C1', fontSize: 12, flexShrink: 1 }}>{r.icon} {r.name}{r.city ? ` (${r.city})` : ''}</Text>
                          <Text style={{ color: '#fff', fontSize: 12 }}>{won(r.cost)}</Text>
                        </View>
                      ))}
                    </View>
                  ))}
                </View>
              )}
            </View>
          );
        })}
        <Pressable onPress={savePdf} style={{ borderWidth: 2, borderColor: '#fff', paddingVertical: 12, alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '800' }}>PDF로 저장</Text>
        </Pressable>
        <Pressable onPress={onBack} style={{ paddingVertical: 10, alignItems: 'center' }}>
          <Text style={{ color: '#fff', fontWeight: '700' }}>← 돌아가기</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

export default function App() {
  return (
    <SafeAreaProvider>
      <Main />
    </SafeAreaProvider>
  );
}

function Main() {
  const insets = useSafeAreaInsets();
  const [tab, setTab] = useState<TabKey>('home');
  const [trip, setTripState] = useState<Trip>(emptyTrip());
  const [plans, setPlans] = useState<SavedPlan[]>([]);
  const [lang, setLang] = useState<Lang>('ko');
  const [ready, setReady] = useState(false);
  useEffect(() => {
    Promise.all([AsyncStorage.getItem(KEY), AsyncStorage.getItem(PLANS_KEY), AsyncStorage.getItem(LANG_KEY)]).then(([v, pv, lv]) => {
      if (v) { const b = emptyTrip(); const o = JSON.parse(v); setTripState({ ...b, ...o, profile: { ...b.profile, ...(o.profile ?? {}) } }); }
      if (pv) setPlans(JSON.parse(pv));
      if (lv) setLang(lv as Lang);
      setReady(true);
    });
  }, []);
  const setTrip = (t: Trip) => { setTripState(t); AsyncStorage.setItem(KEY, JSON.stringify(t)); };
  useEffect(() => { if (ready) AsyncStorage.setItem(PLANS_KEY, JSON.stringify(plans)); }, [plans, ready]);
  const chooseLang = (l: Lang) => { setLang(l); AsyncStorage.setItem(LANG_KEY, l); };
  const [landing, setLanding] = useState<'hero' | 'browse' | 'mybookings' | 'myplans' | 'compare' | false>('hero');
  const [autoPay, setAutoPay] = useState(false);
  // 고정 하단 탭바 높이만큼 스크롤 여백을 둬서, 끝까지 내렸을 때 마지막 버튼이 탭바에 가리지 않게 한다
  const [tabBarH, setTabBarH] = useState(80);
  if (!ready) return null;

  // 결제 화면의 "저장"에서 호출 — 플랜1/2/3 중 빈 자리에 새로 저장하거나, 가득 찼으면 고른 자리를 덮어쓴다
  const savePlan = (total: number, overwriteId?: string) => {
    if (overwriteId) {
      setPlans(plans.map(pl => (pl.id === overwriteId ? { ...pl, trip, total, savedAt: new Date().toLocaleString('ko-KR') } : pl)));
      return;
    }
    const used = new Set(plans.filter(pl => !pl.archived).map(pl => pl.label));
    const label = ['플랜1', '플랜2', '플랜3'].find(l => !used.has(l)) ?? '플랜1';
    setPlans([...plans, { id: String(Date.now()), label, trip, total, savedAt: new Date().toLocaleString('ko-KR') }]);
  };
  const deletePlan = (id: string) => setPlans(plans.filter(pl => pl.id !== id));
  const archivePlan = (id: string) => setPlans(plans.map(pl => (pl.id === id ? { ...pl, archived: true } : pl)));
  const unarchivePlan = (id: string) => setPlans(plans.map(pl => (pl.id === id ? { ...pl, archived: false } : pl)));
  // "예약 진행" — 저장한 플랜을 현재 여행으로 불러와 곧바로 통합 결제 화면을 연다
  const resumeBooking = (pl: SavedPlan) => { setTrip({ ...pl.trip, step: STEP.REVIEW }); setAutoPay(true); setTab('plan'); setLanding(false); };

  // "내 여행 만들기"는 참고 화면 구성처럼 홈이 아니라 바로 여행 인터뷰로 들어간다
  // "둘러보기"는 먼저 공급사 사이트 미리보기(01a)를 보여주고, 거기서 "내 취향으로 추천받기"를 눌러야
  // 인터뷰를 건너뛰고 기본 프로필(emptyTrip)로 바로 추천·예약 화면에 들어간다
  const startBrowse = () => { setTrip({ ...trip, step: STEP.RECOMMEND }); setTab('plan'); setLanding(false); };
  if (landing === 'hero') {
    return (
      <View style={[s.safe, { paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 16) }]}>
        <StatusBar style="dark" />
        <Landing
          onStart={() => { setTrip(emptyTrip()); setTab('plan'); setLanding(false); }}
          onBrowse={() => setLanding('browse')}
          onSos={() => { setTab('sos'); setLanding(false); }}
          onMyBookings={() => setLanding('mybookings')}
          onMyPlans={() => setLanding('myplans')}
          bookingCount={trip.bookings.length}
          planCount={plans.filter(pl => !pl.archived).length}
          lang={lang}
          onChooseLang={chooseLang}
        />
      </View>
    );
  }
  if (landing === 'browse') {
    return <View style={[s.safe, { paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 16) }]}><StatusBar style="dark" /><TravelShopPreview onContinue={startBrowse} onBack={() => setLanding('hero')} /></View>;
  }
  if (landing === 'mybookings') {
    return <View style={[s.safe, { paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 16) }]}><StatusBar style="dark" /><MyBookingsScreen bookings={trip.bookings} onBack={() => setLanding('hero')} /></View>;
  }
  if (landing === 'myplans') {
    return (
      <View style={[s.safe, { paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 16) }]}>
        <StatusBar style="dark" />
        <MyPlansScreen
          plans={plans} onBack={() => setLanding('hero')} onResume={resumeBooking}
          onDelete={deletePlan} onArchive={archivePlan} onUnarchive={unarchivePlan}
          onCompare={() => setLanding('compare')}
        />
      </View>
    );
  }
  if (landing === 'compare') {
    return (
      <View style={[s.safe, { paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 16) }]}>
        <StatusBar style="dark" />
        <ComparePlansScreen plans={plans.filter(pl => !pl.archived)} onBack={() => setLanding('myplans')} />
      </View>
    );
  }
  return (
    <View style={[s.safe, { paddingTop: insets.top }]}>
      <StatusBar style="dark" />
      <View style={s.top}>
        <Pressable style={{ paddingHorizontal: 10, justifyContent: 'center' }} onPress={() => setLanding('hero')} accessibilityRole="button" accessibilityLabel={t(lang, 'home')}>
          <Text style={{ fontWeight: '800', fontSize: 13, color: C.ink }}>🏠 {t(lang, 'home')}</Text>
        </Pressable>
        <Pressable style={s.brandWrap} onPress={() => setLanding('hero')}>
          <View style={s.brandDot} />
          <View><Text style={s.brand}>MY TRIP DOCENT</Text><Text style={s.brandSub}>C-CUBE COMPANION</Text></View>
        </Pressable>
        <Pressable style={s.sosBtn} onPress={() => setTab('sos')} accessibilityRole="button" accessibilityLabel="SOS"><Text style={s.sosT}>SOS</Text></Pressable>
      </View>
      <ScrollView contentContainerStyle={{ padding: 16, paddingBottom: tabBarH + 24 }} keyboardShouldPersistTaps="handled">
        {tab === 'home' && <Home trip={trip} go={setTab} />}
        {tab === 'plan' && (
          <PlanScreen
            trip={trip} setTrip={setTrip} plans={plans} onSavePlan={savePlan}
            autoPay={autoPay} onAutoPayHandled={() => setAutoPay(false)}
            onReviewAgain={() => setLanding('hero')}
          />
        )}
        {tab === 'local' && <Local />}
        {tab === 'ai' && <Translate />}
        {tab === 'prep' && <Prep trip={trip} setTrip={setTrip} />}
        {tab === 'sos' && <Sos trip={trip} />}
        {tab === 'fb' && <Feedback />}
        <ScreenNav tab={tab} go={setTab} />
      </ScrollView>
      <View onLayout={e => setTabBarH(e.nativeEvent.layout.height)} style={[s.tabs, { paddingBottom: Math.max(insets.bottom, 8) }]}>
        {tabsFor(lang).map(tb => (
          <Pressable key={tb.k} style={s.tab} onPress={() => setTab(tb.k)}>
            <Text style={[s.tabT, tab === tb.k && { color: C.accent }]}>{tb.e}</Text>
            <Text style={[s.tabL, tab === tb.k && { color: C.ink, fontWeight: '800' }]}>{tb.l}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}

