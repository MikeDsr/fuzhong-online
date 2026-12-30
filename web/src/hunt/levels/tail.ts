import type { Game, Outcome, Script } from '../hunt';
import { caught } from '../chase';
import { pick, randomLook, rnd, wrap, type Actor } from '../people';
import { TEXT } from '../words';

/** 跟踪: he walks from the 园子 to the gate and looks round now and then. Not too near, not too far; behind cover, among others or on a chair he does not see one. */
interface Line { x: Float32Array; z: Float32Array; y: Float32Array; s: Float32Array; n: number; len: number }
function line(w: { x: Float32Array; y: Float32Array; h: Float32Array; n: number }): Line {
  const x: number[] = [], z: number[] = [], y: number[] = [], s: number[] = []; let l = 0;
  for (let i = 0; i < w.n; i++) {
    if (!i) { x.push(w.x[0]); z.push(-w.y[0]); y.push(w.h[0]); s.push(0); continue; }
    const dx = w.x[i] - w.x[i - 1], dy = w.y[i] - w.y[i - 1], d = Math.hypot(dx, dy), k = Math.max(1, Math.ceil(d));
    for (let q = 1; q <= k; q++) { x.push(w.x[i - 1] + dx * q / k); z.push(-(w.y[i - 1] + dy * q / k)); y.push(w.h[i - 1] + (w.h[i] - w.h[i - 1]) * q / k); s.push(l + d * q / k); }
    l += d;
  }
  return { x: Float32Array.from(x), z: Float32Array.from(z), y: Float32Array.from(y), s: Float32Array.from(s), n: x.length, len: l };
}
const at = (l: Line, s: number) => { let i = 1; while (i < l.n - 1 && l.s[i] < s) i++; const k = Math.max(0, Math.min(1, (s - l.s[i - 1]) / Math.max(1e-3, l.s[i] - l.s[i - 1]))); return { x: l.x[i - 1] + (l.x[i] - l.x[i - 1]) * k, z: l.z[i - 1] + (l.z[i] - l.z[i - 1]) * k, y: l.y[i], dx: l.x[i] - l.x[i - 1], dz: l.z[i] - l.z[i - 1] }; };

const LOOK = ['嗯？', '谁在后面？', '怎么老觉得有人……', '（回头）', '咳咳'];
export function* tail(g: Game): Script<Outcome> {
  const P = g.people, M = g.moves; let busted = 0, all = 0;
  g.crowd(false);
  let L!: Line, six!: Actor;
  const groups: Actor[][] = [], walkers: Actor[] = [];
  yield* g.black(() => { g.put(44, -166, 0, 0); });
  six = P.add(0, 0, 0, { gender: 'm', hair: 'short', hairColor: 'black' }); six.scale = 1; M.put(six, 44, 0, -166);
  M.go(six, 1, 0, -9);
  yield* g.until(() => !six.asked, 12);
  if (!six.way) throw new Error('tail: no way');
  L = line(six.way); six.way = null;
  // people along the way: groups to stand among, every 16-20 m, on alternating sides
  const side = (s: number, off: number) => { const p = at(L, s), l = Math.hypot(p.dx, p.dz) || 1; return { x: p.x - p.dz / l * off, z: p.z + p.dx / l * off, y: p.y }; };
  const cluster = (s: number, off: number, n: number) => {
    let c = side(s, off); if (M.cell(c.x, c.y, c.z, 0.6) < 0) c = side(s, -off); if (M.cell(c.x, c.y, c.z, 0.6) < 0) return;
    const l: Actor[] = [], a0 = rnd(0, 6);
    for (let i = 0; i < n; i++) { const w = a0 + i / n * 6.283, a = P.add(0, 0, 0); if (!M.put(a, c.x + Math.sin(w) * 0.85, c.y, c.z + Math.cos(w) * 0.85)) { P.remove(a); continue; } a.turn = a.yaw = Math.atan2(a.x - c.x, a.z - c.z); a.pose = pick(['chat', 'chat', 'phone']); l.push(a); }
    if (l.length) groups.push(l);
  };
  let sgn = 1;
  for (let s = 6; s < L.len - 6; s += rnd(13, 17)) { cluster(s, sgn * rnd(2.4, 3.8), pick([2, 3, 3, 4])); sgn = -sgn; if (P.list.length % 5 === 0) yield; }
  for (let i = 0; i < 12; i++) { const a = P.add(0, 0, 0); const s = L.len * rnd(0.52, 0.66), c = side(s, rnd(-6, 6)); if (!M.put(a, c.x, c.y, c.z)) { P.remove(a); continue; } a.gx = c.x; a.gz = c.z; a.lane = rnd(1.2, 1.6); a.n = s; a.tag = 'w'; if (i < 2) P.relook(a, { ...six.look }); walkers.push(a); }
  g.sfx.music('sneak', 0.38);

  // (hidden: beside somebody, or with two or more around one)
  const crowded = () => { let n = 0; for (const a of P.list) if (a !== six) { const d = g.near(a); if (d < 1.5) return true; if (d < 2.5 && ++n > 1) return true; } return false; };
  let s0 = Math.max(15, g.from), first = true, did = s0 > L.len * 0.3, called = s0 > L.len * 0.6;
  for (;;) {                                               // from the last place one got to
    let s = s0, sus = busted ? 0.2 : 0, lost = 0, mode: 'walk' | 'warn' | 'look' | 'back' | 'call' = 'walk', t = first ? 8 : 6, t0 = 0, backTo = 0, seen = false, say = 4;
    const st = at(L, s0), b = at(L, Math.max(0, s0 - 13));
    M.put(six, st.x, st.y, st.z); six.pose = 'stand'; six.turn = six.yaw = Math.atan2(-st.dx, -st.dz);
    if (first) g.put(b.x, b.z, b.y, Math.atan2(b.x - st.x, b.z - st.z)); else yield* g.black(() => g.put(b.x, b.z, b.y, Math.atan2(b.x - st.x, b.z - st.z)));
    first = false;
    g.ui.goal('跟着他，看他要去哪儿', g.ctx.touch ? '他停下就是要回头：躲起来，或者站进人堆不动' : '他停下就是要回头：躲起来，或者站进人堆不动　<kbd>C</kbd> 慢走');
    let end: 'there' | 'seen' | 'lost' = 'there';
    for (;;) {
      const dt = g.dt; t -= dt; say -= dt; all += dt;
      const d = g.dist(six), going = mode === 'walk';
      // ---- he
      if (mode === 'walk') {
        const h0 = at(L, s); if (Math.hypot(h0.x - six.x, h0.z - six.z) < 1.1) s += dt * (d > 24 ? 1.35 : 1.95); const q = at(L, s + 0.8);
        M.step(six, dt, q.x - six.x, q.z - six.z, Math.min(2.6, Math.hypot(q.x - six.x, q.z - six.z) * 2.1)); six.pose = 'stand';
        six.look2 = null;
        if (!did && s > L.len * 0.34) { did = true; mode = 'back'; t = 2.1; backTo = s - 15; six.pose = 'phone'; g.say(six, '糟了，东西忘拿了！', 2.2); g.ui.sub('他往回走了，快躲开！', '后桌'); g.sfx.play('gasp', 0.5); }
        else if (!called && s > L.len * 0.62) { called = true; mode = 'call'; t = 6.5; six.pose = 'phone'; g.say(six, '喂？到了是吧？马上马上', 3); g.ui.sub('他在打电话，附近有人跟他发型一样，别看花眼', '课代表'); }
        else if (t <= 0 && s < L.len - 9) { mode = 'warn'; t = 0.95; g.say(six, pick(LOOK), 1.2); g.sfx.at('tick', six.x, six.y, six.z, 1, 60); }
      } else if (mode === 'warn') { M.stop(six, dt); six.look2 = g.pos; if (t <= 0) { mode = 'look'; t = rnd(1.5, 2.3); six.look2 = null; const q = at(L, Math.max(0, s - 6)); six.turn = Math.atan2(six.x - q.x, six.z - q.z); t0 = six.turn; } }
      else if (mode === 'look') { M.stop(six, dt); six.turn = t0 + Math.sin(g.t * 2.2) * 0.35; if (t <= 0) { mode = 'walk'; t = rnd(4.2, 8) * (1 - 0.25 * s / L.len); if (Math.random() < 0.4) g.say(six, pick(['没人啊', '想多了', '走了走了']), 1.3); } }
      else if (mode === 'back' && t > 0) M.stop(six, dt);                    // (feels his pockets: time to get out of the way)
      else if (mode === 'back') { six.pose = 'stand'; const h0 = at(L, s); if (Math.hypot(h0.x - six.x, h0.z - six.z) < 1.1) s -= dt * 1.9; const q = at(L, Math.max(0, s - 0.9)); M.step(six, dt, q.x - six.x, q.z - six.z, 2.1); if (s <= backTo) { mode = 'warn'; t = 0.6; g.ui.sub(''); g.say(six, '哦，在兜里呢', 1.6); } }
      else { M.stop(six, dt); six.turn += Math.sin(g.t * 0.9) * dt * 1.4; if (t <= 0) { mode = 'walk'; t = 5; six.pose = 'stand'; g.ui.sub(''); } }
      // ---- the others
      for (const l of groups) for (const a of l) { a.t -= dt; if (a.t <= 0) { a.t = rnd(2, 5); a.talk = Math.random() < 0.4; } M.stop(a, dt); }
      for (const a of walkers) { const w = a.gx - a.x, v = a.gz - a.z; if (Math.hypot(w, v) < 0.5) { const c = side(a.n + rnd(-7, 7), rnd(-6, 6)); a.gx = c.x; a.gz = c.z; } if (M.step(a, dt, w, v, a.lane) < 0.3) { const c = side(a.n, rnd(-5, 5)); a.gx = c.x; a.gz = c.z; } }
      M.apart(P.list, dt); { const h0 = at(L, s); if (Math.hypot(h0.x - six.x, h0.z - six.z) > 2.2) { six.k = M.cell(h0.x, h0.y, h0.z); const w = Math.min(1, dt * 3); six.x += (h0.x - six.x) * w; six.z += (h0.z - six.z) * w; } }
      // ---- does he see one?
      const still = Math.hypot(g.f.moveX, g.f.moveY) < 0.1, among = still && crowded(), hid = among || !!g.player.seat;
      const off = Math.abs(wrap(Math.atan2(six.x - g.pos.x, six.z - g.pos.z) - six.yaw)), looks = mode === 'look' || (mode === 'back' && t <= 0) || mode === 'call';
      seen = looks && !hid && d < 34 && off < (mode === 'look' ? 1.15 : 0.8) && g.sees(six);
      if (seen) sus += dt * (mode === 'look' ? 1 : 0.5) * (0.1 + (1 - Math.min(1, d / 34)) * 0.34 + (still ? 0 : 0.15) + (g.f.run ? 0.5 : 0));
      else if (going && d < 13 && g.f.run && !still) sus += dt * 0.3;
      else if (going && d < 5.5 && s < L.len - 8) sus += dt * 0.32;
      else sus -= dt * 0.085;
      sus = Math.max(0, Math.min(1, sus));
      g.ui.look(sus, seen); g.ui.edge(sus > 0.45 ? 'red' : hid && looks ? 'dark' : '', sus > 0.45 ? sus * 0.8 : 0.35);
      if (sus > 0.4) { heart -= dt; if (heart <= 0) { heart = 1.1 - sus * 0.55; g.sfx.play('heart', 0.35 + sus * 0.5); } }
      g.tense = sus;
      if (hid && looks) g.ui.num2('<small>混在人群里，他没认出来</small>'); else g.ui.num2(d > 27 ? `<span class="bad">${Math.round(d)}</span><small>米，快跟丢了</small>` : `<em>${Math.round(d)}</em><small>米</small>`);
      if (d < 9 && !seen && sus < 0.5 && s < L.len - 8) g.ui.mark(0, null); else g.ui.mark(0, { x: six.x, y: six.y + 2.15, z: six.z }, '？', 'q', d > 16);
      lost = d > 36 ? lost + dt : Math.max(0, lost - dt);
      if (s > s0 + 32 && mode === 'walk' && s < L.len * 0.86) s0 = s;                                   // a place to go on from
      if (sus >= 1) { end = 'seen'; break; }
      if (lost > 4) { end = 'lost'; break; }
      if (s >= L.len - 1.2) break;
      yield;
    }
    g.ui.mark(0, null); g.ui.sub(''); g.ui.edge(''); g.ui.num2(null); g.tense = 0;
    if (end === 'there') break;
    busted++;
    six.look2 = null; six.turn = Math.atan2(six.x - g.pos.x, six.z - g.pos.z);
    if (end === 'seen') { g.sfx.play('wrong', 0.8); g.quake(0.08); g.say(six, pick(['你跟着我干嘛！', '同学，你跟了我一路了吧？', '我就说有人！']), 2.2); g.ui.big('被发现了！', 'r', 1500); six.pose = 'wave'; } else { g.sfx.play('wrong', 0.6); g.ui.big('跟丢了', 'r', 1500); }
    g.hold = true; for (let i = 0; i < 1.8; i += g.dt) { M.stop(six, g.dt); yield; } g.hold = false;
    if (busted >= 5) { g.from = s0; return { win: false, stars: 0, lines: [], note: '他已经记住你的脸了' }; }
    g.ui.big('再跟一次', 's', 1000);
  }
  // ---- at the gate: what it was all about
  g.ui.look(null); g.ui.goal('他停下来了，悄悄过去看看', g.ctx.touch ? '走到他背后，点“拍肩膀”' : '走到他背后，按 <kbd>E</kbd> 拍他的肩膀');
  const rider = P.add(0, 0, 0, { gender: 'm', hair: 'buzz', hairColor: 'black' }, { top: 0xf2b400, legs: 0x23282c });
  M.put(rider, six.x - 0.2, six.y, six.z + 1.5); rider.turn = rider.yaw = Math.atan2(rider.x - six.x, rider.z - six.z); six.turn = Math.atan2(six.x - rider.x, six.z - rider.z); rider.pose = 'guard'; six.pose = 'chat'; six.talk = true;
  const talk: [Actor, string][] = [[rider, '您的外卖，两份炒饭'], [six, '小声点小声点！'], [rider, '怎么每次都点两份？'], [six, '有一份是给抓到我的人的'], [rider, '……有人抓到过你吗'], [six, '还没有。都凉了好几份了']];
  let i = 0, tt = 1.2, hit = false;
  while (!hit) {
    M.stop(six, g.dt); M.stop(rider, g.dt); tt -= g.dt; all += g.dt;
    if (tt <= 0) { const [a, x] = talk[i++ % talk.length]; g.say(a, x, 2.3); tt = 2.6; }
    if (g.near(six) < 2.1) { g.act = { text: '拍他的肩膀', short: '拍肩膀', fn: () => { hit = true; } }; if (g.f.use) { hit = true; g.f.use = false; } }
    g.ui.mark(0, { x: six.x, y: six.y + 2.2, z: six.z }, '老六', 'r');
    yield;
  }
  g.ui.unmark(); g.say(rider, '这不就有人来了吗', 3);
  const pic = yield* caught(g, six, TEXT.tail.caught); g.from = 0;
  return { win: true, stars: busted === 0 ? 3 : busted === 1 ? 2 : 1, lines: [['跟了', `${Math.round(L.len)} 米`], ['被发现', `${busted} 次`]], note: '', best: all, photo: pic };
}
let heart = 0;
export { randomLook };
