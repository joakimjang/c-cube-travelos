// 첫 화면의 언어 선택 버튼 — 데모에서는 아래 6개 언어만 실제로 문구가 바뀌고,
// 나머지는 출시 전에 추가할 로드맵으로 목록에만 보여준다 (준비 중)
export type Lang = 'ko' | 'en' | 'ja' | 'zh' | 'es' | 'fr';

export const LANGUAGES: { code: Lang | string; label: string; supported: boolean }[] = [
  { code: 'ko', label: '한국어', supported: true },
  { code: 'en', label: 'English', supported: true },
  { code: 'ja', label: '日本語', supported: true },
  { code: 'zh', label: '中文', supported: true },
  { code: 'es', label: 'Español', supported: true },
  { code: 'fr', label: 'Français', supported: true },
  { code: 'th', label: 'ภาษาไทย', supported: false },
  { code: 'id', label: 'Bahasa Indonesia', supported: false },
  { code: 'ms', label: 'Bahasa Melayu', supported: false },
  { code: 'vi', label: 'Tiếng Việt', supported: false },
  { code: 'ru', label: 'Русский', supported: false },
  { code: 'it', label: 'Italiano', supported: false },
  { code: 'ar', label: 'العربية', supported: false },
  { code: 'tr', label: 'Türkçe', supported: false },
  { code: 'mn', label: 'Монгол', supported: false },
  { code: 'lo', label: 'ລາວ', supported: false },
  { code: 'hi', label: 'हिन्दी', supported: false },
];

type Key =
  | 'heroQuestion' | 'heroSub' | 'startCta' | 'browseCta' | 'myBookings' | 'myPlans'
  | 'home' | 'journey' | 'today' | 'langPickerTitle' | 'comingSoon' | 'done';

const STR: Record<Lang, Record<Key, string>> = {
  ko: {
    heroQuestion: '어떤 여행을\n꿈꾸고 계세요?',
    heroSub: '나를 이해하는 여행 설계 · 예약 · 현지 도슨트까지 한 곳에서.',
    startCta: '내 여행 만들기', browseCta: '예약 가능한 여행지 둘러보기',
    myBookings: '내 예약', myPlans: '내 플랜',
    home: '홈', journey: '일정', today: '현지',
    langPickerTitle: '언어 선택', comingSoon: '준비 중', done: '닫기',
  },
  en: {
    heroQuestion: 'What trip are you\ndreaming of?',
    heroSub: 'From understanding you, to planning, booking, and a local docent — all in one place.',
    startCta: 'Start My Trip', browseCta: 'Browse Available Destinations',
    myBookings: 'My Bookings', myPlans: 'My Plans',
    home: 'Home', journey: 'Journey', today: 'Today',
    langPickerTitle: 'Select Language', comingSoon: 'Coming soon', done: 'Close',
  },
  ja: {
    heroQuestion: 'どんな旅を\n夢見ていますか?',
    heroSub: 'あなたを理解することから、旅程設計・予約・現地ドーセントまで、すべてひとつの場所で。',
    startCta: '旅をつくる', browseCta: '予約可能な旅行先を見る',
    myBookings: '予約一覧', myPlans: 'マイプラン',
    home: 'ホーム', journey: '旅程', today: '現地',
    langPickerTitle: '言語を選択', comingSoon: '近日対応予定', done: '閉じる',
  },
  zh: {
    heroQuestion: '您梦想中的\n旅行是什么?',
    heroSub: '从了解您的喜好,到行程规划、预订,再到当地向导 — 一站式服务。',
    startCta: '创建我的旅行', browseCta: '浏览可预订的目的地',
    myBookings: '我的预订', myPlans: '我的计划',
    home: '首页', journey: '行程', today: '当地',
    langPickerTitle: '选择语言', comingSoon: '即将推出', done: '关闭',
  },
  es: {
    heroQuestion: '¿Qué viaje\nestás soñando?',
    heroSub: 'Desde entenderte a ti, hasta planificar, reservar y un guía local — todo en un solo lugar.',
    startCta: 'Crear mi viaje', browseCta: 'Explorar destinos disponibles',
    myBookings: 'Mis reservas', myPlans: 'Mis planes',
    home: 'Inicio', journey: 'Viaje', today: 'Hoy',
    langPickerTitle: 'Seleccionar idioma', comingSoon: 'Próximamente', done: 'Cerrar',
  },
  fr: {
    heroQuestion: 'Quel voyage\nimaginez-vous ?',
    heroSub: "De la compréhension de vos envies à la planification, la réservation et un guide local — tout en un seul endroit.",
    startCta: 'Créer mon voyage', browseCta: 'Explorer les destinations disponibles',
    myBookings: 'Mes réservations', myPlans: 'Mes plans',
    home: 'Accueil', journey: 'Voyage', today: "Aujourd'hui",
    langPickerTitle: 'Choisir la langue', comingSoon: 'Bientôt disponible', done: 'Fermer',
  },
};

export const t = (lang: Lang, key: Key): string => STR[lang]?.[key] ?? STR.ko[key];
