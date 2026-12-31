import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

export const BRAND = 'MY TRIP DOCENT';

// C-Cube Companion 디자인 언어: 검정 · 흰색 · 레드 포인트, 각진 모서리
export const C = {
  ink: '#1F1D1B', soft: '#5E5A56', faint: '#8A8581', bg: '#F3F3F3', card: '#F7F6F4', line: '#D6D4D0',
  accent: '#EE3015', accentSoft: '#FFE0D9', warm: '#EE3015', warmSoft: '#FFE0D9', dark: '#1F1D1B',
};

export const Btn = ({ label, onPress, kind = 'primary', disabled }: { label: string; onPress: () => void; kind?: 'primary' | 'ghost' | 'warm' | 'dark'; disabled?: boolean }) => (
  <Pressable accessibilityRole="button" disabled={disabled} onPress={onPress}
    style={[s.btn, kind === 'ghost' && s.btnGhost, kind === 'warm' && { backgroundColor: C.warm }, kind === 'dark' && { backgroundColor: C.dark }, disabled && { opacity: 0.35 }]}>
    <Text style={[s.btnText, kind === 'ghost' && { color: C.ink }]}>{label}</Text>
    {kind !== 'ghost' && <Text style={s.btnText}>→</Text>}
  </Pressable>
);
export const Card = ({ children, style }: { children: React.ReactNode; style?: object | false }) => <View style={[s.card, style]}>{children}</View>;
export const H = ({ children }: { children: React.ReactNode }) => <Text style={s.h}>{children}</Text>;
export const Eyebrow = ({ children }: { children: React.ReactNode }) => <Text style={s.eyebrow}>{children}</Text>;
export const Chip = ({ label, on, onPress, tag }: { label: string; on: boolean; onPress: () => void; tag?: string }) => (
  <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: on }}
    style={[s.chip, on && { backgroundColor: C.dark, borderColor: C.dark }]}>
    <Text style={{ color: on ? '#fff' : C.ink, fontWeight: '700', fontSize: 14 }}>{label}</Text>
    {tag ? <Text style={{ color: on ? '#FF9C86' : C.faint, fontSize: 10, letterSpacing: 1 }}>{tag}</Text> : null}
  </Pressable>
);
export const Stepper = ({ value, onChange, min, max, unit }: { value: number; onChange: (n: number) => void; min: number; max: number; unit: string }) => (
  <View style={s.row}>
    <Pressable style={s.round} onPress={() => onChange(Math.max(min, value - 1))} accessibilityLabel="줄이기"><Text style={s.roundT}>−</Text></Pressable>
    <Text style={s.title}>{value}{unit}</Text>
    <Pressable style={s.round} onPress={() => onChange(Math.min(max, value + 1))} accessibilityLabel="늘리기"><Text style={s.roundT}>＋</Text></Pressable>
  </View>
);
// 참고 디자인의 "검은 선택 행" 리스트 패턴 — Chip 묶음 대신 세로 목록으로 고를 때 쓴다
export const ListRow = ({ label, caption, on, onPress }: { label: string; caption?: string; on: boolean; onPress: () => void }) => (
  <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: on }} style={[s.listRow, on && s.listRowOn]}>
    <Text style={[s.listRowText, on && s.listRowTextOn]}>{label}</Text>
    {caption ? <Text style={[s.listRowBadge, on && s.listRowBadgeOn]}>{caption}</Text> : null}
  </Pressable>
);
export const Bar = ({ label, v }: { label: string; v: number }) => (
  <View style={s.barRow}>
    <Text style={[s.barL, v < 40 && { color: C.faint }]}>{label}</Text>
    <View style={s.barTrack}><View style={[s.barFill, { width: `${v}%`, backgroundColor: v < 40 ? '#BDB8B4' : C.accent }]} /></View>
    <Text style={[s.barV, v < 40 && { color: C.faint }]}>{v}</Text>
  </View>
);

export const s = StyleSheet.create({
  safe: { flex: 1, backgroundColor: C.bg },
  top: { flexDirection: 'row', alignItems: 'center', backgroundColor: C.card, borderBottomWidth: 2, borderColor: C.ink },
  brandWrap: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 8, padding: 14 },
  brandDot: { width: 12, height: 12, backgroundColor: C.accent },
  brand: { fontSize: 15, fontWeight: '900', color: C.ink, letterSpacing: 0.5 },
  brandSub: { fontSize: 10, color: C.faint, letterSpacing: 1.5 },
  sosBtn: { backgroundColor: C.accent, alignSelf: 'stretch', paddingHorizontal: 20, justifyContent: 'center' },
  sosT: { color: '#fff', fontWeight: '900', fontSize: 12, letterSpacing: 1 },
  eyebrow: { fontSize: 11, fontWeight: '800', color: '#B3210C', letterSpacing: 1.5, marginTop: 6 },
  hero: { fontSize: 32, fontWeight: '900', color: C.ink, lineHeight: 40, marginVertical: 8 },
  h: { fontSize: 24, fontWeight: '900', color: C.ink, marginTop: 14, marginBottom: 8, lineHeight: 31 },
  sub: { color: C.accent, fontWeight: '800', marginVertical: 6, fontSize: 12, letterSpacing: 1 },
  card: { backgroundColor: C.card, borderWidth: 1, borderColor: C.line, borderLeftWidth: 3, borderLeftColor: C.line, padding: 14, marginBottom: 8, gap: 6 },
  sel: { borderLeftColor: C.accent, borderColor: C.ink, backgroundColor: '#FFFFFF' },
  title: { fontSize: 16, fontWeight: '800', color: C.ink },
  body: { fontSize: 14, lineHeight: 21, color: C.ink },
  mute: { fontSize: 13, color: C.soft, lineHeight: 19 },
  warn: { fontSize: 12.5, color: '#B3210C', lineHeight: 18, fontWeight: '700' },
  good: { fontSize: 12.5, color: C.ink, lineHeight: 18, fontWeight: '700' },
  label: { fontSize: 11, color: C.faint, fontWeight: '800', marginTop: 8, letterSpacing: 1.5 },
  input: { borderWidth: 1, borderColor: C.ink, padding: 12, fontSize: 15, color: C.ink, backgroundColor: '#fff' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 4, flexWrap: 'wrap' },
  btn: { backgroundColor: C.accent, paddingVertical: 15, paddingHorizontal: 16, flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 6, flexGrow: 1 },
  btnGhost: { backgroundColor: 'transparent', borderWidth: 2, borderColor: C.ink, justifyContent: 'center' },
  btnText: { color: '#fff', fontWeight: '800', fontSize: 15 },
  round: { width: 40, height: 40, borderWidth: 1.5, borderColor: C.ink, alignItems: 'center', justifyContent: 'center', backgroundColor: '#fff' },
  roundT: { fontSize: 18, color: C.ink },
  chip: { paddingHorizontal: 14, paddingVertical: 9, borderWidth: 1, borderColor: C.ink, backgroundColor: '#fff', flexDirection: 'row', gap: 8, alignItems: 'center' },
  tabs: { flexDirection: 'row', backgroundColor: C.card, borderTopWidth: 2, borderColor: C.ink },
  tab: { flex: 1, paddingVertical: 10, paddingHorizontal: 10, borderRightWidth: 1, borderColor: C.line },
  tabT: { fontSize: 11, fontWeight: '900', color: C.ink, letterSpacing: 1 },
  tabL: { fontSize: 11, color: C.faint, marginTop: 2 },
  progress: { flexDirection: 'row', gap: 6, marginTop: 6 },
  seg: { flex: 1, height: 4, backgroundColor: C.line },
  barRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 5 },
  barL: { width: 92, fontSize: 11, fontWeight: '800', letterSpacing: 1, color: C.ink },
  barTrack: { flex: 1, height: 12, backgroundColor: '#E9E5E3' },
  barFill: { height: 12 },
  barV: { width: 30, textAlign: 'right', fontWeight: '900', color: C.ink },
  listWrap: { borderTopWidth: 1, borderColor: C.ink, marginTop: 4, marginBottom: 4 },
  listRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderWidth: 1, borderColor: C.ink, borderTopWidth: 0, paddingVertical: 14, paddingHorizontal: 14, backgroundColor: '#fff' },
  listRowOn: { backgroundColor: C.dark },
  listRowText: { fontSize: 15, fontWeight: '800', color: C.ink },
  listRowTextOn: { color: '#fff' },
  listRowBadge: { fontSize: 10, fontWeight: '800', color: C.faint, letterSpacing: 1 },
  listRowBadgeOn: { color: '#FF9C86' },
  cityRow: { flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: 8 },
  cityNo: { fontSize: 11, fontWeight: '800', color: C.faint, letterSpacing: 1 },
  cityBadge: { fontSize: 12, fontWeight: '900', color: C.accent },
});
