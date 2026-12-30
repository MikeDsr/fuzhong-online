import { Color } from 'three';
import type { Game, Outcome, Script } from '../hunt';
import { caught } from '../chase';
import { pick, rnd, type Actor } from '../people';
import { TEXT } from '../words';

/** 越抓越多: whoever is touched joins in and helps. Three waves, then the rabbit, faster than anybody: he has to be shut in from all sides. */
export const RECT = [-80, -164, -15, -86] as const;                       // (the inside of the track, three.js x0, z0, x1, z1)
const GREEN = new Color(0x3ddc84), RED = new Color(0xff5a36);
const HELPLINE = ['算我一个！', '我来帮你', '追追追！', '换我抓人了', '这下好玩了', '往这边赶！'];
export interface TagState { free: Actor[]; help: Actor[] }
/** One frame of it; gives back who was caught now. */
export function tagFrame(g: Game, S: TagState, dt: number, v: number): Actor[] {
  const M = g.moves, got: Actor[] = [], T: { x: number; z: number }[] = [];
  for (const a of S.free) {
    if (a.held) continue;
    T.length = 0; T.push(g.pos); for (const h of S.help) if ((h.x - a.x) ** 2 + (h.z - a.z) ** 2 < 100) T.push(h);
    let near = Infinity; for (const t of T) near = Math.min(near, Math.hypot(t.x - a.x, t.z - a.z));
    const panic = near < 11;
    if (panic) M.flee(a, dt, v * a.pace, T, { rect: RECT, fear: 12 }); else { a.t -= dt; if (a.t <= 0) { a.t = rnd(1, 3); a.pose = near > 22 ? pick(['stand', 'wave', 'cheer']) : 'stand'; } M.stop(a, dt); a.turn = Math.atan2(a.x - g.pos.x, a.z - g.pos.z); }
    if (panic) a.pose = 'stand';
    if (near < 1.12) got.push(a);
  }
  for (const h of S.help) {
    let best: Actor | null = null, bd = Infinity;
    h.wait -= 0;
    for (const a of S.free) { const d = Math.hypot(a.x - h.x, a.z - h.z) + (a.mate && a.mate !== h ? 9 : 0); if (d < bd) { bd = d; best = a; } }
    if (best) { best.mate = h; const lead = Math.min(0.7, bd * 0.06); M.step(h, dt, best.x + best.dirX * lead * 5 - h.x, best.z + best.dirZ * lead * 5 - h.z, v * 1.0); }
    else { const d = g.dist(h); M.step(h, dt, g.pos.x - h.x, g.pos.z - h.z, d > 3.5 ? Math.min(7, d) : 0); }
  }
  M.apart([...S.free, ...S.help], dt, 0.55);
  for (const a of got) { S.free.splice(S.free.indexOf(a), 1); S.help.push(a); a.ring = GREEN; a.pose = 'stand'; a.mate = null; a.scale = Math.max(a.scale, 1); }
  return got;
}
/** A wave: n runners in `sec` seconds; how many were left. */
export function* wave(g: Game, S: TagState, n: number, v: number, sec: number, label: string): Script<{ left: number; time: number }> {
  for (let i = 0; i < n; i++) {
    const a = g.people.add(0, 0, 0);
    for (let q = 0; q < 10; q++) { g.moves.put(a, rnd(RECT[0] + 8, RECT[2] - 8), 0, rnd(RECT[1] + 8, RECT[3] - 8)); if (g.dist(a) > 13) break; }
    a.pace = rnd(0.9, 1.06); a.ring = RED; a.dirX = rnd(-1, 1); a.dirZ = rnd(-1, 1); S.free.push(a);
    if (i % 5 === 4) yield;
  }
  let t = sec, combo = 0, ct = 0;
  g.sfx.play('whistle', 0.7);
  while (S.free.length && t > 0) {
    const dt = g.dt; t -= dt; ct -= dt;
    for (const a of tagFrame(g, S, dt, v)) {
      const mine = g.dist(a) < 1.5;
      g.sfx.at('pop', a.x, a.y, a.z, 1, 60, 1 + combo * 0.08);
      if (Math.random() < 0.6 || mine) g.say(a, pick(HELPLINE), 1.6);
      if (mine) { combo = ct > 0 ? combo + 1 : 1; ct = 3.2; t += 1; g.quake(0.04); if (combo > 1) g.ui.big(`${combo} 连抓！`, 'y s', 700, '+1 秒'); }
    }
    let nb: Actor | null = null, nd = 999; for (const a of S.free) { const d = g.dist(a); if (d < nd) { nd = d; nb = a; } }
    if (nb && nd > 14) g.ui.mark(0, { x: nb.x, y: nb.y + 2.1, z: nb.z }, '最近的', 'r'); else g.ui.mark(0, null);
    g.ui.num2(`<em>${Math.ceil(t)}</em><small>秒</small>　${label} <em>${n - S.free.length}</em><small>/ ${n}</small>　<small>帮手 ${S.help.length}</small>`);
    if (t < 10 && Math.ceil(t) !== Math.ceil(t + dt)) g.sfx.play('tick', 0.7);
    g.tense = t < 12 ? 1 : 0.3;
    yield;
  }
  g.ui.mark(0, null); g.ui.num2(null);
  return { left: S.free.length, time: t };
}

export function* rabbit(g: Game): Script<Outcome> {
  const S: TagState = { free: [], help: [] }; let spare = 0, all = 0;
  g.crowd(false); g.solids = false;
  yield* g.black(() => g.put(-47, -94, 0, 0));
  g.sfx.music('tag', 0.42);
  const W: [number, number, number, string][] = [[6, 5.7, 50, '碰到谁，谁就来帮你'], [12, 6.2, 50, '人多了，让帮手去追远的'], [20, 6.5, 55, '二十个人，一起上！']];
  for (let i = g.from; i < 3; i++) {
    if (i === g.from && i > 0) for (let q = 0; q < i * 6; q++) { const a = g.people.add(0, 0, 0); g.moves.put(a, g.pos.x + rnd(-6, 6), 0, g.pos.z - rnd(1, 6)); a.ring = GREEN; S.help.push(a); }
    g.ui.goal(W[i][3], '碰一下就算抓到，连着抓能加时间'); g.ui.big(`第 ${i + 1} 波`, 's', 1100, `${W[i][0]} 个人`);
    const t0 = g.t, r = yield* wave(g, S, W[i][0], W[i][1], W[i][2], '抓到');
    all += g.t - t0; spare += r.time;
    if (r.left) { g.from = i; g.sfx.play('wrong', 0.7); g.ui.big('时间到', 'r', 1400); yield* g.wait(1.5); return { win: false, stars: 0, lines: [['还剩', `${r.left} 个人`]], note: '他们跑散了' }; }
    g.sfx.play('cheer', 0.6); g.ui.big('一个不剩！', 'g', 1200); for (const a of S.help) a.pose = 'cheer';
    for (let t = 0; t < 1.6; t += g.dt) { for (const a of S.help) g.moves.stop(a, g.dt); yield; }
    for (const a of S.help) a.pose = 'stand';
    // (no more than 24 helpers: the others go to the side and cheer)
    while (S.help.length > 22) { const a = S.help.shift()!; a.ring = null; a.pose = 'cheer'; const w = rnd(0, 6.28); g.moves.put(a, -47 + Math.sin(w) * 33, 0, -125 + Math.cos(w) * 46); a.turn = a.yaw = Math.atan2(a.x + 47, a.z + 125); a.tag = 'fan'; }
  }
  g.from = 3;
  // ---- the rabbit
  const six = g.people.add(0, 0, 0, { gender: 'm', hair: 'side', hairColor: 'brown' });
  g.moves.put(six, -47, 0, -140); six.scale = 0.97; six.ring = RED; six.tag = 'six';
  g.ui.goal('兔子来了：围住他！', '他跑得比谁都快。你往哪边逼，他就往另一边跑，帮手会在那边等着');
  g.say(six, '就你们？一起来吧', 2.6); g.ui.big('兔子登场', 'r', 1500);
  while (S.help.length < 12) { const a = g.people.add(0, 0, 0); g.moves.put(a, g.pos.x + rnd(-8, 8), 0, g.pos.z + rnd(-8, 8)); a.ring = GREEN; S.help.push(a); }
  let t = 0, near3 = 0, talk = 3, spin = rnd(0, 6), R = 15, cap = 0; const T: { x: number; z: number }[] = [];
  const fans = g.people.list.filter((a) => a.tag === 'fan');
  g.skills.arm((id) => { if (id === 'whistle') { frozen = 1.6; six.held = true; } else if (id === 'dash') return true; else if (id === 'lunch' || id === 'see') { frozen = 2; g.say(six, id === 'see' ? '你怎么知道？！' : '哪儿有饭？', 2); } else if (id === 'twin') return true; else return false; return true; }, ['whistle', 'dash', 'lunch', 'see', 'twin']);
  let frozen = 0;
  while (t < 90) {
    const dt = g.dt; t += dt; talk -= dt;
    // his ring of pursuers draws in; the gap is where the player is
    let grip = 0;
    R = Math.max(2.2, 15 - t * 0.34); spin += dt * 0.12;
    const me = Math.atan2(g.pos.x - six.x, g.pos.z - six.z), n = S.help.length;
    T.length = 0; T.push(g.pos);
    S.help.forEach((h, i) => {
      const w = me + 0.55 + (i + 0.5) / n * (Math.PI * 2 - 1.1), tx = six.x + Math.sin(w) * R, tz = six.z + Math.cos(w) * R, d = Math.hypot(h.x - six.x, h.z - six.z);
      if (d < 3 && g.dist(six) < 9) g.moves.step(h, dt, six.x - h.x, six.z - h.z, 6.6); else g.moves.step(h, dt, tx - h.x, tz - h.z, Math.min(7.1, Math.hypot(tx - h.x, tz - h.z) * 2.4));
      h.turn = Math.atan2(h.x - six.x, h.z - six.z);
      if (d < 1.7) grip++;
      if (d < 9) T.push(h);
    });
    for (const a of fans) g.moves.stop(a, dt);
    g.moves.apart(S.help, dt, 0.6);
    if (frozen > 0) { frozen -= dt; if (frozen <= 0) six.held = false; g.moves.stop(six, dt); }
    else g.moves.flee(six, dt, (grip >= 3 ? 2.2 : grip ? 5.2 : 8.7 - Math.min(1.2, t * 0.02)), T, { rect: RECT, fear: 10 });
    near3 = grip >= 3 ? near3 + dt : 0;
    if (talk <= 0) { talk = rnd(5, 8); g.say(six, pick(['哎，别都过来啊', '你们不讲武德', '就这？', '好多人……']), 1.8); }
    const d = g.dist(six);
    g.ui.mark(0, { x: six.x, y: six.y + 2.2, z: six.z }, '兔子', 'r'); g.ui.bar(1 - (R - 2.2) / 12.8, '#3ddc84'); g.ui.num2(`<small>包围圈</small> <em>${R.toFixed(0)}</em><small>米　${Math.ceil(90 - t)} 秒</small>`);
    if (d < 3) { g.act = { text: '扑过去', short: '扑', fn: () => {} }; if (g.f.use) { cap = 0.3; g.sfx.play('whoosh', 0.7); } }
    if (cap > 0) { cap -= dt; const k = Math.min(1, 9 * dt / Math.max(0.1, d)); g.pos.x += (six.x - g.pos.x) * k; g.pos.z += (six.z - g.pos.z) * k; }
    if (d < 1.15 || near3 > 0.9) break;
    yield;
  }
  g.ui.unmark(); g.ui.bar(null); g.ui.num2(null); g.skills.clear(); g.canWhistle = false; g.ui.whistleBtn(false);
  if (t >= 90) return { win: false, stars: 0, lines: [], note: '兔子还是溜了' };
  all += t; six.held = false;
  if (g.dist(six) > 2.2) { const w = Math.atan2(six.x - g.pos.x, six.z - g.pos.z); g.pos.x = six.x - Math.sin(w) * 1.1; g.pos.z = six.z - Math.cos(w) * 1.1; }
  for (const a of S.help) { a.pose = 'cheer'; a.look2 = six; }
  g.sfx.play('cheer', 0.8);
  const pic = yield* caught(g, six, TEXT.rabbit.caught);
  g.from = 0;
  return { win: true, stars: t < 32 && spare > 45 ? 3 : t < 55 ? 2 : 1, lines: [['抓到', '39 个人'], ['围住兔子', `${Math.round(t)} 秒`]], note: '', best: all, photo: pic };
}
