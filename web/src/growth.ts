/**
 * 成长线 (owner): 综合分 = 文化分 + 体育分. 文化分 will come from tasks (not built yet: 0 for now).
 * 体育分 = the best 运动会 so far: three events in one go (篮球单挑, 羽毛球, 乒乓球), 10 each, 30 in all;
 * running (10 more) comes later. Kept in this browser (localStorage) until there is a server; the
 * leaderboard (佳贤榜, top ten by 综合分) goes through the Board interface so a server version can
 * replace LocalBoard without touching the rest.
 */

export type EventKey = 'hoops' | 'rally' | 'pong';
export const EVENTS: { key: EventKey; name: string }[] = [
  { key: 'hoops', name: '篮球单挑' },
  { key: 'rally', name: '羽毛球' },
  { key: 'pong', name: '乒乓球' },
];
export const SPORTS_MAX = EVENTS.length * 10;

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
  total: number;                                 // 体育分 of this meet
}

export interface Growth {
  pid: string;              // this player (a random id; the server will use it)
  culture: number;          // 文化分 (tasks: later)
  best: MeetRecord | null;  // the best meet: its total is the 体育分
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

export const sportsScore = (g: Growth) => g.best?.total ?? 0;
export const totalScore = (g: Growth) => g.culture + sportsScore(g);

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
export interface BoardEntry { pid: string; name: string; culture: number; sports: number; total: number; at: number }

export interface Board {
  readonly online: boolean;
  submit(e: BoardEntry): Promise<void>;
  top(n: number): Promise<BoardEntry[]>;
}

/** Until the server is up: the board only knows this browser's player. */
export class LocalBoard implements Board {
  readonly online = false;
  private key = 'fz-board-v1';
  private all(): BoardEntry[] {
    try { const v = JSON.parse(localStorage.getItem(this.key) ?? '[]'); return Array.isArray(v) ? v : []; } catch { return []; }
  }
  async submit(e: BoardEntry) {
    const list = this.all().filter((x) => x.pid !== e.pid);
    list.push(e);
    try { localStorage.setItem(this.key, JSON.stringify(list)); } catch { /* ignore */ }
  }
  async top(n: number) {
    return this.all().sort((a, b) => b.total - a.total || a.at - b.at).slice(0, n);
  }
}

export const boardEntry = (g: Growth, name: string): BoardEntry =>
  ({ pid: g.pid, name, culture: g.culture, sports: sportsScore(g), total: totalScore(g), at: g.best?.at ?? Date.now() });

export const fmt = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(1));
