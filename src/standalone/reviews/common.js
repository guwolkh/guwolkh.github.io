// 치료후기(회원 전용) 페이지와 관리 화면이 같이 쓰는 코드
// Firebase 설정값은 build.py가 site.config.json의 "reviewsFirebase"로 firebase-config.js를 만들어 넣습니다.
import { firebaseConfig } from './firebase-config.js';
import { initializeApp, getAuth, getFirestore } from './fb.js';

// 질환 분류 (순서대로 탭에 나옵니다)
export const CATEGORIES = [
  { key: 'tinnitus', label: '이명·귀' },
  { key: 'dizziness', label: '어지럼증' },
  { key: 'rls', label: '하지불안증후군' },
  { key: 'neuropathy', label: '말초신경병증' },
  { key: 'headache', label: '두통' },
  { key: 'etc', label: '기타' },
];
export const catLabel = (k) => (CATEGORIES.find((c) => c.key === k) || { label: '기타' }).label;

// 이름을 Firebase 로그인용 주소로 바꿉니다 (메일은 보내지 않습니다)
export const MEMBER_DOMAIN = 'member.guwolkh.com';
export function nameToEmail(name) {
  const bytes = new TextEncoder().encode(name.trim());
  return 'm' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('') + '@' + MEMBER_DOMAIN;
}

export function setup() {
  if (!firebaseConfig) return null;
  const app = initializeApp(firebaseConfig);
  return { auth: getAuth(app), db: getFirestore(app) };
}

export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// 문단 나눔만 살려서 보여 줍니다
export function paras(s) {
  return String(s ?? '').split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean)
    .map((p) => '<p>' + esc(p).replace(/\n/g, '<br>') + '</p>').join('');
}
