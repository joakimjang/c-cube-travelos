export type Site = { id: string; name: string; desc: string; url: string };

export type Spot = {
  id: string;
  icon: string;
  name: string;
  kind: string;
  lat: number;
  lng: number;
  teaser: string;
  history: string;
  mustDo: string;
  bestDish?: string;
  fullyEnjoy: string;
  photoSpot: string;
};

export const SITES: Site[] = [
  { id: 'tsb', name: 'TravelShopBooking.com', desc: '항공·숙소·투어·결제 통합 예약', url: 'https://travelshopbooking.com' },
  { id: 'mrt', name: '마이리얼트립', desc: '항공·숙소·투어·티켓 통합', url: 'https://www.myrealtrip.com' },
  { id: 'klook', name: 'Klook', desc: '액티비티·입장권·교통패스', url: 'https://www.klook.com' },
  { id: 'trip', name: 'Trip.com', desc: '항공·호텔·기차 패키지', url: 'https://www.trip.com' },
  { id: 'agoda', name: 'Agoda', desc: '호텔 최저가 비교', url: 'https://www.agoda.com' },
  { id: 'gyg', name: 'GetYourGuide', desc: '현지 투어·가이드', url: 'https://www.getyourguide.com' },
];

// 시연용 상품 (실제 서비스에서는 선택한 사이트의 API/제휴 연동으로 대체)
export const SPOTS: Spot[] = [
  {
    id: 's1', icon: '🕌', name: '아야소피아', kind: '명소', lat: 41.0086, lng: 28.9802,
    teaser: '1,500년 가까이 이어진 비잔틴 건축의 걸작이에요.',
    history: '537년 유스티니아누스 황제가 성당으로 완공했고, 1453년 오스만 제국이 모스크로 바꾸었어요. 거대한 중앙 돔은 건축사의 이정표로 꼽힙니다.',
    mustDo: '2층 갤러리에 올라 돔 아래 모자이크를 가까이서 보세요.',
    fullyEnjoy: '개장 직후 또는 해 질 무렵이 가장 한산해요. 복장 규정(어깨·무릎 가리기)을 챙기세요.',
    photoSpot: '술탄아흐메트 광장 분수대 쪽에서 돔과 미나레트가 한 프레임에 담겨요.',
  },
  {
    id: 's2', icon: '🍽', name: '술탄아흐메트 코이 케밥', kind: '맛집', lat: 41.0067, lng: 28.9776,
    teaser: '구시가에서 오래된 로컬 식당이에요.',
    history: '구시가 상인들이 점심을 해결하던 식당 문화에서 출발한 곳으로, 숯불 케밥 전통을 이어가요.',
    mustDo: '주방 앞 자리에 앉아 굽는 과정을 구경해 보세요.',
    bestDish: '이스켄데르 케밥 — 얇게 썬 고기에 토마토 소스와 버터, 요거트를 곁들입니다.',
    fullyEnjoy: '빵과 샐러드가 먼저 나와요. 메인을 위해 배를 남겨 두세요. 식후 차이(홍차)로 마무리!',
    photoSpot: '창가 자리에서 자연광으로 음식 사진을 찍으면 색감이 좋아요.',
  },
  {
    id: 's3', icon: '🏰', name: '톱카프 궁전', kind: '명소', lat: 41.0115, lng: 28.9834,
    teaser: '오스만 술탄들이 400년간 머문 궁전이에요.',
    history: '1460년대 메흐메트 2세가 건립. 하렘, 보물관, 보스포러스 전망 테라스로 유명해요.',
    mustDo: '보물관의 86캐럿 스푼메이커 다이아몬드를 꼭 확인하세요.',
    fullyEnjoy: '하렘은 별도 입장권이 필요해요. 오전에 방문하면 대기가 짧습니다.',
    photoSpot: '4번째 정원 테라스에서 보스포러스와 골든혼이 내려다보여요.',
  },
  {
    id: 's4', icon: '🛍', name: '그랜드 바자르', kind: '쇼핑', lat: 41.0107, lng: 28.968,
    teaser: '4,000여 개 상점이 모인 세계 최대급 실내 시장이에요.',
    history: '1461년 메흐메트 2세 시기에 시작된 시장으로, 수백 년간 동서 무역의 중심이었어요.',
    mustDo: '흥정은 처음 제시가의 50~60%에서 시작해 보세요.',
    bestDish: '시장 안 작은 카페의 터키쉬 딜라이트와 진한 터키 커피.',
    fullyEnjoy: '일요일은 휴무예요. 소지품 관리에 주의하세요.',
    photoSpot: '천장 모자이크와 등불 가게 앞이 가장 인기 있어요.',
  },
];

export const CHECKLIST = [
  '여권 유효기간 6개월 이상 확인',
  '220V 멀티 어댑터 (C/F 타입)',
  '편한 운동화',
  '일교차 대비 가벼운 겉옷',
  '상비약 / 처방약',
  '여행자보험 증권 사본 저장',
  '유심/eSIM 또는 로밍 확인',
  '해외 결제 가능 카드 · 소액 현금',
];

export const PHRASES = [
  { ko: '안녕하세요', local: 'Merhaba' },
  { ko: '감사합니다', local: 'Teşekkür ederim' },
  { ko: '맵지 않게 해주실 수 있나요?', local: 'Acısız yapabilir misiniz?' },
  { ko: '얼마예요?', local: 'Ne kadar?' },
  { ko: '화장실이 어디예요?', local: 'Tuvalet nerede?' },
  { ko: '도와주세요!', local: 'Yardım edin!' },
  { ko: '가까운 병원으로 가고 싶어요', local: 'En yakın hastaneye gitmek istiyorum' },
];

export const EMBASSY = {
  name: '주튀르키예 대한민국 대사관',
  note: '해외 어디서나 24시간 영사콜센터로 연결됩니다.',
  consularCall: '+82232100404',
  consularLabel: '영사콜센터 +82-2-3210-0404',
};

export const won = (n: number) => '₩' + n.toLocaleString('ko-KR');
