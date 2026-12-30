/**
 * What one has done in 抓老六, kept in this browser. 文化分 (150) = 主线 60 (each level its share, once) + the best 每日课间十分钟 ever (45) + those of the
 * last 14 days (1 to 5 each, 45 at most). growth.ts reads it from here, so this file must stay small (it is not loaded lazily).
 */
export type LevelId = 'statue' | 'tail' | 'rabbit' | 'lunch' | 'warden' | 'class9' | 'ball' | 'mole' | 'finale';
export const SHARE: Record<LevelId, number> = { statue: 5, tail: 7, rabbit: 7, lunch: 7, warden: 7, class9: 7, ball: 7, mole: 5, finale: 8 };
export const SIX: LevelId[] = ['tail', 'rabbit', 'lunch', 'warden', 'class9', 'ball'];
export type StoryStart = LevelId | 'daily' | '';
export type SkillId = 'whistle' | 'hair' | 'dash' | 'lunch' | 'door' | 'see' | 'twin';
export interface HuntSave {
  v: 1; done: Partial<Record<LevelId, number>>;           // stars 1-3
  best: Partial<Record<LevelId, number>>;                  // seconds, or another figure of the level
  mole: 0 | 1 | 2; caught: number;                         // who lies this time (同桌 / 后桌 / 课代表); how many 老六 so far
  moleWrong: boolean; asked: string[];                     // the hints one was given: "who|level|said"
  daily: { best: number; list: { day: string; pts: number }[] };
  seen: string[]; runs: number; photo: string;
}
const KEY = 'fz-hunt-v1', DAYS = 14;
const fresh = (): HuntSave => ({ v: 1, done: {}, best: {}, mole: Math.floor(Math.random() * 3) as 0 | 1 | 2, caught: 0, moleWrong: false, asked: [], daily: { best: 0, list: [] }, seen: [], runs: 0, photo: '' });
export function loadHunt(): HuntSave {
  try { const s = JSON.parse(localStorage.getItem(KEY) ?? 'null'); if (s && s.v === 1) return { ...fresh(), ...s, daily: { best: +s.daily?.best || 0, list: (s.daily?.list ?? []).filter((d: { pts: number }) => +d.pts > 0) } }; } catch { /* a fresh start */ }
  return fresh();
}
export function saveHunt(s: HuntSave) { try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* private mode: for this visit only */ } }

/** The day in Beijing (the school's). */
export const today = (t = Date.now()) => new Date(t + 8 * 36e5).toISOString().slice(0, 10);
export function culture(s = loadHunt(), now = Date.now()) {
  const main = (Object.keys(SHARE) as LevelId[]).reduce((v, k) => v + (s.done[k] ? SHARE[k] : 0), 0);
  const from = today(now - (DAYS - 1) * 864e5), recent = Math.min(45, s.daily.list.reduce((v, d) => v + (d.day >= from ? +d.pts || 0 : 0), 0));
  const best = Math.round(s.daily.best / 100 * 45 * 10) / 10;
  return { main, best, recent, total: Math.min(150, Math.round((main + best + recent) * 10) / 10) };
}
export const open = (s: HuntSave, id: LevelId) => id === 'statue' ? true : id === 'mole' ? SIX.every((k) => s.done[k]) : id === 'finale' ? !!s.done.mole : !!s.done.statue;
/** The line under the small map on the free campus: what waits in the 班级群. */
export function callText(): string {
  const s = loadHunt(), n = SIX.filter((k) => s.done[k]).length, key = document.body.classList.contains('touch') ? '' : '<kbd>T</kbd>';
  const t = !s.done.statue ? '老六发了一张照片' : !s.done.finale ? (n < 6 ? `还有 ${6 - n} 个老六没抓到` : !s.done.mole ? '有人在给老六报信' : '群里在传一张背影') : s.daily.list.some((d) => d.day === today()) ? '' : '今天的课间还没玩';
  return t && `${key}<b>班级群</b><span>${t}</span>`;
}
export const mainDone = (s: HuntSave) => !!s.done.finale;
