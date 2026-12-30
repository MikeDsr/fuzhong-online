import * as THREE from 'three';
import type { Game, Outcome, Script } from './hunt';
import { pick, rnd } from './people';
import { mainDone, open, saveHunt, SHARE, SIX, today, type LevelId } from './save';
import { SPOTS, view, type Spot } from './spots';
import { AFTER, HELP, HELP_NAME, OPENING, TEXT } from './words';
import { SKILLS } from './skills';
import { LEVELS } from './levels';
import { daily } from './daily';
import { prank } from './prank';

/** The whole of it: the campus between the levels (a photo, hints, running there), the levels, what they give. */
const ALL: LevelId[] = ['statue', ...SIX, 'mole', 'finale'];
const SKILL: Partial<Record<LevelId, (typeof SKILLS)[number]['id']>> = { statue: 'whistle', tail: 'hair', rabbit: 'dash', lunch: 'lunch', warden: 'door', class9: 'see', ball: 'twin' };
const pics = new Map<string, HTMLCanvasElement>();
export const spotsOf = (id: LevelId) => SPOTS.filter((s) => s.lv === id);

/** The photo of a level: narrow at first, wider later. */
export function shoot(g: Game, s: Spot, wide = 1, mirrored = false) {
  const k = s.id + wide + mirrored; let c = pics.get(k);
  if (!c) { c = g.picture(view(s, wide), 640, 420, { mirrored }); pics.set(k, c); }
  return c;
}

export function* story(g: Game, start: LevelId | 'daily' | ''): Script {
  pics.clear();
  const s = g.save, ui = g.ui;
  ui.cards = () => ALL.filter((id) => id !== 'finale' || open(s, id)).filter((id) => id !== 'mole' || open(s, id)).map((id) => {
    const t = TEXT[id], st = s.done[id] ? 'done' : open(s, id) ? 'open' : 'locked';
    return { id, name: st === 'locked' ? '？？？' : t.no.split(' · ')[1] ?? t.name, tag: st === 'locked' ? '先抓到第一个' : t.name, text: st === 'done' ? `在${t.place}落网` : st === 'open' ? t.tease : '还没露面', state: st, stars: s.done[id] ?? 0, photo: st === 'locked' ? null : pics.get(spotsOf(id)[0]?.id + '1false') ?? null, on: g.target === id };
  });
  ui.extra = () => {
    const did = s.daily.list.find((d) => d.day === today());
    const sk = SKILLS.filter((k) => g.skills.has(k.id));
    return `<div class="h-do"><h4>每日课间十分钟</h4><p>五张照片点地图，加两场随机的小游戏，满分 100。每天的题全校都一样。</p><p>最高 ${s.daily.best} 分${did ? `，今天已经得了 ${did.pts} 点积累` : ''}</p><button data-do="daily"${s.done.statue ? '' : ' disabled'}>${s.done.statue ? '现在开始' : '抓到第一个老六后开放'}</button></div>`
      + (s.photo ? `<div class="h-do"><h4>全校合影</h4><img src="${s.photo}" alt="全校合影"><button data-do="save">保存照片</button></div>` : '')
      + `<div class="h-do"><h4>学到的招</h4>${sk.length ? `<ul>${sk.map((k) => `<li><b>${k.name}</b>　${k.what}</li>`).join('')}</ul>` : '<p>每抓到一个老六，就学会他的一招。</p>'}</div>`;
  };
  let next: string = start;
  ui.onPick = (id) => { if (id !== g.target) next = id; }; ui.onExtra = (id) => { if (id === 'daily') { ui.openPhone(false); next = 'daily'; } else if (id === 'save') download(s.photo); };
  g.ctx.minimap.overlay = (x, at, m, dpr, full) => {
    if (g.inLevel || !g.markAt) return;
    const [a, b] = at(g.markAt[0], -g.markAt[1]), r = (full ? 11 : 8) * dpr;
    x.fillStyle = '#ffd23f'; x.strokeStyle = '#16202a'; x.lineWidth = 2 * dpr; x.beginPath(); x.arc(a, b, r, 0, 7); x.fill(); x.stroke();
    x.fillStyle = '#16202a'; x.font = `700 ${r * 1.3}px system-ui`; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('六', a, b + dpr);
  };
  s.runs++;
  if (!s.done.statue) { for (const [w, t] of OPENING) { ui.msg(w, t); yield* g.wait(1.5); } }
  for (;;) {
    if (next === 'daily') { next = ''; yield* run(g, () => daily(g), null); continue; }
    const id: LevelId | null = next && ALL.includes(next as LevelId) && open(s, next as LevelId) ? next as LevelId : ALL.find((k) => !s.done[k] && open(s, k)) ?? null;
    next = '';
    const go: string = yield* seek(g, id, () => next);
    if (go === 'daily') { next = 'daily'; continue; }
    if (go !== id && go) { next = go; continue; }
    if (!id) continue;
    // ---- the level: again as long as one wants
    g.from = g.fails = 0;
    for (;;) {
      const part = g.from, r: 'again' | 'back' | 'won' = yield* play(g, id);
      g.fails = g.from === part ? g.fails + 1 : 0;
      if (r !== 'again') break;
    }
    g.from = g.fails = 0;
  }
}

/** The photos of those already caught, for the list on the phone: one now and then while it is read. */
let lag = 0;
function album(g: Game) {
  if (!g.ui.reading || ++lag % 8) return;
  const id = ALL.find((k) => g.save.done[k] && k !== 'finale' && spotsOf(k)[0] && !pics.has(spotsOf(k)[0].id + '1false'));
  if (id) { shoot(g, spotsOf(id)[0]); g.ui.refresh(); }
}

/** On the free campus: the photo, the hints, until one is there. Gives back the level, or what was chosen on the phone instead. */
function* seek(g: Game, id: LevelId | null, picked: () => string): Script<string> {
  const ui = g.ui, s = g.save;
  g.target = id; g.markAt = null; g.inLevel = false;
  g.sfx.music('campus', 0.3);
  if (!id) {
    ui.goal('全部抓到了！', g.ctx.touch ? '点“手机”：再抓一次，或者玩每日课间十分钟' : '按 <kbd>T</kbd> 打开手机：再抓一次，或者玩每日课间十分钟');
    while (!picked()) { album(g); yield* prank(g, () => !!picked()); yield; }
    return picked();
  }
  const T = TEXT[id], l = spotsOf(id), spot = l.length ? (g.save.done.statue ? pick(l) : l[0]) : null, asked = SIX.indexOf(id), mirrored = id !== 'statue' && id !== 'finale' && Math.random() < 0.18;
  if (id === 'finale') s.moleWrong = s.moleWrong ?? false;
  yield* g.wait(0.4);
  let c = spot ? shoot(g, spot, 1, mirrored) : null;
  if (id === 'finale' && spot) c = backPhoto(g, spot);
  ui.msg('six', T.tease, c ?? undefined); g.sfx.play('shutter', 0.4);
  if (c) ui.photo(c, '这是哪儿？');
  const T0 = g.ctx.touch;
  ui.goal('照片是在哪儿拍的？跑过去', T0 ? '照片下面的条越红，离得越近' : '照片下面的条越红，离得越近　<kbd>T</kbd> 手机　<kbd>M</kbd> 地图');
  // whoever helps: three hints, one after the other (the 课代表 knows best, and speaks last); the 内鬼 lies in about every other one
  const order = Math.random() < 0.5 ? [0, 1, 2] : [1, 0, 2], liar = asked >= 0 && (asked + s.mole) % 2 === 0 ? s.mole : -1;
  if (liar >= 0 && order[0] !== liar && Math.random() < 0.6) { order.splice(order.indexOf(liar), 1); order.unshift(liar); }
  let t = 0, k = 0, wide = false, mark = false;
  const at = T.at, far0 = Math.max(60, Math.hypot(g.pos.x - at[0], g.pos.z + at[1]));
  for (;;) {
    if (picked()) { ui.photo(null); return picked(); }
    album(g);
    t += g.dt;
    const d = Math.hypot(g.pos.x - at[0], g.pos.z + at[1]);
    ui.heat(1 - Math.min(1, Math.max(0, d - T.r) / far0));
    if (d < T.r && Math.abs(g.pos.y - at[2]) < 2.2) break;
    if (k < 3 && t > [9, 21, 34][k]) {
      const w = order[k++], lie = w === liar, words = (lie ? T.lie : T.hint)[w];
      ui.msg(HELP[w], words);
      if (asked >= 0) { const key = `${w}|${id}|`; s.asked = s.asked.filter((q) => !q.startsWith(key)); s.asked.push(key + words); saveHunt(s); }
      if (k === 1 && mirrored) { yield* g.wait(1.2); ui.msg('rep', '等等，这照片是左右反过来的'); }
    }
    if (!wide && spot && t > 27) { wide = true; const w = id === 'finale' ? c : shoot(g, spot, 1.7, false); if (w) ui.photo(w, '看清楚一点了'); }
    if (!mark && t > 48) { mark = true; g.markAt = [at[0], at[1]]; ui.photo(c, T.place); ui.msg('all', `定位出来了：${T.place}，地图上标好了`); ui.goal(`去${T.place}`, T0 ? '小地图上的“六”就是' : '小地图上的“六”就是　<kbd>M</kbd> 看大地图'); }
    if (mark && d > T.r + 6) ui.mark(0, { x: at[0], y: at[2] + 2.6, z: -at[1] }, T.place); else ui.mark(0, null);
    if (t > 14 && t < 200 && k > 0) yield* prank(g, () => !!picked() || Math.hypot(g.pos.x - at[0], g.pos.z + at[1]) < T.r);
    yield;
  }
  ui.mark(0, null); g.markAt = null;
  g.sfx.play('coin', 0.7); ui.big('找到了！', 'y s', 1200, T.found);
  ui.goal('');
  yield* g.wait(1.7);
  ui.photo(null); ui.hushMsgs();
  return picked() || id;
}
/** One's own back, taken from behind (终章). */
function backPhoto(g: Game, spot: Spot) {
  const p = g.pos, y = g.player.yaw;
  const c = g.picture({ x: p.x + Math.sin(y) * 4.2, y: p.y + 1.7, z: p.z + Math.cos(y) * 4.2, yaw: y, pitch: -0.08, fov: 42 }, 640, 420, { me: true });
  pics.set(spot.id + '1false', c);
  return c;
}

/** Runs something that takes the campus over; it can be broken off (Q, the menu). */
export function* run<T>(g: Game, f: () => Script<T>, none: T): Script<T> {
  g.inLevel = true; g.abort = false; g.reset();
  const it = f(); let r: T = none;
  try { for (;;) { if (g.abort) { it.return(none); break; } const n = it.next(); if (n.done) { r = n.value; break; } yield; } }
  finally { it.return(none);        /* (also when all of it is left: what the level put up goes) */ g.inLevel = false; g.abort = false; g.reset(); g.sfx.music('campus', 0.3); }
  return r;
}
/** Until every building has its inside. */
export function* insides(g: Game): Script { g.loading = true; g.ui.sub('里面还在布置，请稍等一下'); try { yield* g.over(g.ctx.insides); } finally { g.loading = false; g.ui.sub(''); } }
function* play(g: Game, id: LevelId): Script<'again' | 'back' | 'won'> {
  const T = TEXT[id], s = g.save, ui = g.ui, l = spotsOf(id), first = !s.done[id];
  const face = l[0] ? (id === 'finale' ? pics.get(l[0].id + '1false') : shoot(g, l[0], 1.35)) ?? null : null;
  const o: Outcome | null = yield* run(g, function* () {
    yield* g.title({ no: T.no, name: T.name, sub: T.sub, how: (g.ctx.touch && T.howTouch) || T.how, photo: face, go: g.ctx.touch ? '开始' : '开始（E）' });
    if (!['statue', 'tail', 'rabbit', 'ball'].includes(id)) { yield* insides(g); if (g.ctx.world.failed.size) return { win: false, stars: 0, lines: [], note: '有的楼没有下载成功，刷新页面以后再来' }; }
    return yield* LEVELS[id](g);
  }, null as Outcome | null);
  if (!o) { ui.msg('mate', pick(['先歇会儿？他还在那儿呢', '没事，换一个抓也行', '他还在原地等你'])); yield* g.wait(0.5); return 'back'; }
  if (!o.win) {
    const c = yield* g.choose(`<div class="h-q"><h2>${o.note}</h2>${o.lines.map(([a, b]) => `<p>${a}　<b>${b}</b></p>`).join('')}<div class="h-row"><button data-a="again">再来一次${g.ctx.touch ? '' : '（1）'}</button><button data-a="back">先回校园${g.ctx.touch ? '' : '（2）'}</button></div></div>`);
    return c as 'again' | 'back';
  }
  if (id !== 'finale') s.caught++;
  s.done[id] = Math.max(s.done[id] ?? 0, o.stars);
  let best = false; if (o.best !== undefined && (s.best[id] === undefined || o.best < s.best[id]!)) { best = s.best[id] !== undefined; s.best[id] = Math.round(o.best * 10) / 10; }
  const k = SKILL[id]; if (k) g.skills.learn(k);
  g.store();
  g.sfx.music('win', 0.35); ui.confetti();
  ui.result({ name: T.no.split(' · ')[1] ?? T.name, stars: o.stars, lines: best ? [...o.lines, ['新纪录', `${s.best[id]} 秒`]] : o.lines, note: o.note || T.note, gain: first ? [T.gain, `文化分 +${SHARE[id]}`].filter(Boolean).join('<br>') : '', go: g.ctx.touch ? '继续' : '继续（E）', photo: o.photo ?? face });
  if (id === 'finale') ui.cardEl.querySelector('.h-stamp')!.textContent = '合影留念';
  yield* g.press(); ui.title(null);
  if (first) for (const [w, t] of AFTER[id] ?? []) { ui.msg(w, t); yield* g.wait(1.3); }
  if (first && id !== 'finale' && SIX.every((q) => s.done[q]) && !s.done.mole) { yield* g.wait(1); ui.msg('six', TEXT.mole.tease); }
  if (first && mainDone(s) && id === 'finale') { yield* g.wait(1.5); ui.msg('all', '每日课间十分钟开始了，每天的照片都不一样'); }
  return 'won';
}

export function download(url: string) { if (!url) return; const a = document.createElement('a'); a.href = url; a.download = '附中全校合影.jpg'; a.click(); }
export { HELP_NAME, rnd, THREE };
