import type { Level } from './data';

/**
 * What 和平附中 remembers of one's matches, and the points they give (owner 2026-12-26: 获胜, K/D and the like; one part the best ever, one part
 * what was gathered lately, so that it pays to come back). Kept in this browser until there is a server: then the server works the
 * same functions out from the matches it has seen itself. Small on purpose: the menu needs it without the game.
 *
 * One match gives 0-100 points: the place (up to 50, last place 0), winning (10), 5 for everyone soaked (up to 40); times 0.6 / 0.85 / 1 for
 * 轻松 / 普通 / 高手.
 * 社团分 of the club (300) = 最高记录 210: best single match x 1.2 (120) + K/D (50, full at 5; needs 5 matches to count fully) + wins (40, full at
 * 10) + 近 14 天 90: a tenth of the points of all matches of the last 14 days.
 */
export type Mode = 'solo' | 'duo';
export const MODE_NAME: Record<Mode, string> = { solo: '单排', duo: '双排' };
export const LEVEL_K: Record<Level, number> = { easy: 0.6, normal: 0.85, hard: 1 };
export const DAYS = 14;

/** n places in all (20 players or 10 teams). */
export interface MatchRecord {
  at: number; mode: Mode; level: Level; rank: number; of: number; win: boolean; out: boolean;
  kills: number; dealt: number; shots: number; hits: number; heads: number; time: number; helps: number; pts: number;
}
interface Sum { games: number; wins: number; top: number; outs: number; kills: number; kw: number; ww: number; dealt: number; shots: number; hits: number; heads: number; time: number; helps: number; most: number; best: number }
export interface BattleStore { v: 2; best: number; sum: Record<Mode, Sum>; matches: MatchRecord[] }

const KEY = 'fz-battle-v2', KEEP = 200;
const none = (): Sum => ({ games: 0, wins: 0, top: 0, outs: 0, kills: 0, kw: 0, ww: 0, dealt: 0, shots: 0, hits: 0, heads: 0, time: 0, helps: 0, most: 0, best: 0 });

export function loadBattle(): BattleStore {
  const s: BattleStore = { v: 2, best: 0, sum: { solo: none(), duo: none() }, matches: [] };
  try {
    const o = JSON.parse(localStorage.getItem(KEY) ?? 'null');
    if (o?.v === 2) {
      s.best = Number(o.best) || 0;
      for (const m of ['solo', 'duo'] as const) for (const k of Object.keys(s.sum[m]) as (keyof Sum)[]) s.sum[m][k] = Number(o.sum?.[m]?.[k]) || 0;
      if (Array.isArray(o.matches)) s.matches = o.matches.filter((m: MatchRecord) => Number.isFinite(m?.at) && Number.isFinite(m?.pts)).slice(0, KEEP);
      return s;
    }
    // (the first version kept only four numbers, all of 单排)
    const a = JSON.parse(localStorage.getItem('fz-battle') ?? 'null');
    if (a?.games > 0) Object.assign(s.sum.solo, { games: a.games, wins: a.wins, outs: a.games - a.wins, kills: a.outs, kw: a.outs * 0.85, ww: a.wins * 0.85, best: a.best });
  } catch { /* a fresh start */ }
  return s;
}

export function matchPoints(m: Pick<MatchRecord, 'rank' | 'of' | 'win' | 'kills' | 'level'>) {
  const place = m.of > 1 ? 50 * (m.of - m.rank) / (m.of - 1) : 0;
  return Math.round((place + (m.win ? 10 : 0) + Math.min(40, m.kills * 5)) * LEVEL_K[m.level]);
}

export function addMatch(m: MatchRecord): BattleStore {
  const s = loadBattle(), t = s.sum[m.mode], k = LEVEL_K[m.level];
  t.games++; t.kills += m.kills; t.kw += m.kills * k; t.dealt += m.dealt; t.shots += m.shots; t.hits += m.hits; t.heads += m.heads; t.time += m.time; t.helps += m.helps;
  if (m.win) { t.wins++; t.ww += k; }
  if (m.out) t.outs++;
  if (m.rank <= m.of / 4) t.top++;
  t.most = Math.max(t.most, m.kills); t.best = t.best ? Math.min(t.best, m.rank) : m.rank;
  s.best = Math.max(s.best, m.pts);
  s.matches.unshift(m); s.matches.length = Math.min(s.matches.length, KEEP);
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* full or not allowed: it holds for this visit only */ }
  return s;
}

export const kd = (kills: number, outs: number) => kills / Math.max(1, outs);

export interface ClubScore { best: number; recent: number; parts: [name: string, points: number, max: number, how: string][] }
export function battleScore(s = loadBattle(), now = Date.now()): ClubScore {
  const a = s.sum.solo, b = s.sum.duo, games = a.games + b.games, r = kd(a.kw + b.kw, a.outs + b.outs), wins = a.ww + b.ww;
  const single = Math.min(120, s.best * 1.2), ratio = Math.min(1, r / 5) * Math.min(1, games / 5) * 50, won = Math.min(1, wins / 10) * 40;
  let sum = 0, n = 0;
  for (const m of s.matches) if (now - m.at < DAYS * 864e5) { sum += m.pts; n++; }
  const recent = Math.min(90, sum / 10);
  return { best: single + ratio + won, recent, parts: [
    ['单局最高', single, 120, s.best ? `最好的一局 ${s.best} 分` : '还没有打过'], ['K/D', ratio, 50, `按难度折算 ${r.toFixed(2)}，5 封顶${games < 5 ? `，满 5 局才全算（现在 ${games} 局）` : ''}`],
    ['获胜', won, 40, `按难度折算 ${fix(wins)} 场，10 场封顶`], [`近 ${DAYS} 天`, recent, 90, `${n} 局共 ${sum} 分，每 10 分记 1 分`]] };
}
const fix = (v: number) => String(Math.round(v * 10) / 10);

/** A name for how far one has come (of 300). */
export const TITLES: [number, string][] = [[0, '新社员'], [40, '正式社员'], [90, '骨干社员'], [150, '王牌社员'], [220, '传奇社员']];
export const titleOf = (v: number) => TITLES.filter(([n]) => v >= n).pop()![1];
