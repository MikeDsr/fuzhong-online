import { clubScore } from './club';
import { culture } from './hunt/save';
import type { Look } from './profile';

/**
 * 成长线 (owner 2026-12-26): 综合分 750 = 文化分 150 + 体育分 300 + 社团分 300. In 体育 and 社团 70 % is one's best record ever and 30 % what one
 * did in the last 14 days (owner: "最高记录" and "最近一段时间的累计", to bring players back; the 70/30, the 14 days and the points below are my choice).
 * 文化分: 《附中抓老六》 (src/hunt/save.ts culture()): its levels 60, the best 每日课间十分钟 45, those of the last 14 days 45.
 * 体育分: the best 运动会 so far (three events in one go: 篮球单挑, 羽毛球, 乒乓球, 10 each, 30 in all) makes up to 210; every point of the meets of
 * the last 14 days one more, up to 90. 社团分: club.ts, clubScore().
 * Kept in this browser (localStorage) until there is a server; the leaderboard (佳贤榜, top ten by 综合分) goes through the Board interface so a
 * server version can replace LocalBoard without touching the rest.
 */

export type EventKey = 'hoops' | 'rally' | 'pong';
export const EVENTS: { key: EventKey; name: string }[] = [
  { key: 'hoops', name: '篮球单挑' },
  { key: 'rally', name: '羽毛球' },
  { key: 'pong', name: '乒乓球' },
];
export const MEET_MAX = EVENTS.length * 10;
export const CULTURE_MAX = 150, SPORTS_MAX = 300, CLUB_MAX = 300, TOTAL_MAX = 750;
export const BEST_MAX = 210, RECENT_MAX = 90, DAYS = 14;

/**
 * Points (0-10, in halves) for one event from its final score [you, NPC].
 *  篮球单挑 (5 attacks + 5 defences, baskets worth 2 or 3): 5 + (yours - his) / 2, kept within 0-10.
 *  羽毛球 / 乒乓球 (first to 7): won: 10 - his points x 0.5 (7:0 → 10, 7:6 → 7); lost: yours x 0.5 (6:7 → 3).
 */
export function eventPoints(key: EventKey, [a, b]: [number, number]): number {
  const v = key === 'hoops' ? 5 + (a - b) / 2 : a > b ? 10 - b * 0.5 : a * 0.5;
  return Math.round(Math.min(10, Math.max(0, v)) * 2) / 2;
}

export interface MeetRecord {
  at: number;                                    // when it finished (ms since 1970)
  name: string;
  scores: Record<EventKey, [number, number]>;    // final score of each event, you : NPC
  pts: Record<EventKey, number>;
  total: number;                                 // points of this meet (of 30)
}

export interface Growth {
  pid: string;              // this player (a random id; the server will use it)
  culture: number;          // (not used any more: 文化分 is counted in hunt/save.ts)
  best: MeetRecord | null;  // the best meet
  meets: MeetRecord[];      // the latest first, at most 20
}

const KEY = 'fz-growth-v1';

export function loadGrowth(): Growth {
  let g: Partial<Growth> = {};
  try { g = JSON.parse(localStorage.getItem(KEY) ?? '{}') ?? {}; } catch { /* a fresh start */ }
  const out: Growth = {
    pid: typeof g.pid === 'string' && g.pid ? g.pid : Math.random().toString(36).slice(2) + Date.now().toString(36),
    culture: typeof g.culture === 'number' ? g.culture : 0,
    best: g.best ?? null,
    meets: Array.isArray(g.meets) ? g.meets.slice(0, 20) : [],
  };
  saveGrowth(out);
  return out;
}

export function saveGrowth(g: Growth) {
  try { localStorage.setItem(KEY, JSON.stringify(g)); } catch { /* private mode: kept for this visit only */ }
}

export interface Parts { best: number; recent: number }
export function sportsParts(g: Growth, now = Date.now()): Parts {
  const sum = g.meets.reduce((v, r) => v + (now - r.at < DAYS * 864e5 ? r.total : 0), 0);
  return { best: (g.best?.total ?? 0) / MEET_MAX * BEST_MAX, recent: Math.min(RECENT_MAX, sum) };
}
const tenth = (v: number) => Math.round(v * 10) / 10;
export const cultureScore = (_g?: Growth) => Math.min(CULTURE_MAX, tenth(culture().total));
export const sportsScore = (g: Growth) => { const p = sportsParts(g); return tenth(p.best + p.recent); };
export const clubsScore = () => { const p = clubScore(); return tenth(p.best + p.recent); };
export const totalScore = (g: Growth) => tenth(cultureScore(g) + sportsScore(g) + clubsScore());

/** Add a finished meet; returns true when it is a new best. */
export function addMeet(g: Growth, r: MeetRecord): boolean {
  g.meets.unshift(r);
  g.meets.length = Math.min(g.meets.length, 20);
  const better = !g.best || r.total > g.best.total;
  if (better) g.best = r;
  saveGrowth(g);
  return better;
}

// ------------------------------------------------------------------ 佳贤榜
/** look: for the photo on the board (absent: an empty frame). */
export interface BoardEntry { pid: string; name: string; culture: number; sports: number; club: number; total: number; at: number; look?: Look }

export interface Board {
  readonly online: boolean;
  submit(e: BoardEntry): Promise<void>;
  top(n: number): Promise<BoardEntry[]>;
}

/** Until the server is up: the board only knows this browser's player. */
export class LocalBoard implements Board {
  readonly online = false;
  private key = 'fz-board-v2';                    // (v1 counted to 60: written anew from the same results)
  private all(): BoardEntry[] {
    try { const v = JSON.parse(localStorage.getItem(this.key) ?? '[]'); return Array.isArray(v) ? v : []; } catch { return []; }
  }
  async submit(e: BoardEntry) {
    const list = this.all().filter((x) => x.pid !== e.pid);
    list.push(e);
    try { localStorage.setItem(this.key, JSON.stringify(list)); } catch { /* ignore */ }
  }
  async top(n: number) {
    return this.all().filter((e) => e.total > 0).sort((a, b) => b.total - a.total || a.at - b.at).slice(0, n);
  }
}

export const boardEntry = (g: Growth, name: string, look?: Look): BoardEntry =>
  ({ pid: g.pid, name, culture: cultureScore(g), sports: sportsScore(g), club: clubsScore(), total: totalScore(g), at: Date.now(), look });

export const fmt = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(1));
