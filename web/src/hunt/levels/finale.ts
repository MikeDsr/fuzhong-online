import { Color } from 'three';
import type { Game, Outcome, Script } from '../hunt';
import { photo } from '../snap';
import { pick, randomLook, rnd, wrap, type Actor } from '../people';
import type { Flow } from '../moves';
import { HELP_NAME } from '../words';

/** 终章: first one hides among all the others, then one's own back is in the 班级群 and everybody is after one, and at the end it turns out what for. */
const RED = new Color(0xff5a36), GREEN = new Color(0x3ddc84);
const SHOUT = ['老六在那儿！', '就是照片里那个！', '别让他跑了！', '站住！', '我看见他了！', '快快快，这边！', '原来是你！'];
export function* finale(g: Game): Script<Outcome> {
  g.crowd(false);
  let clean = true; const t0 = g.t;
  if (!g.from) { clean = yield* hide(g); g.from = 1; }
  const grabs = yield* flight(g, clean);
  if (grabs < 0) return { win: false, stars: 0, lines: [['逃到了', `第 ${g.from} 段`]], note: '被全校同学按住了' };
  const pic = yield* everybody(g);
  g.from = 0;
  return { win: true, stars: grabs <= 1 ? 3 : grabs <= 3 ? 2 : 1, lines: [['逃了', `${Math.round(g.t - t0)} 秒`], ['被抓住又挣脱', `${grabs} 次`], ['到场', '全校']], note: '追了你一路，其实是合影就差你一个。', photo: pic };
}

// ------------------------------------------------------------------ among the others
const AX0 = 42.5, AX1 = 56, AY0 = 30, AY1 = 78;       // the paved part of the 五彩广场; the notice boards stand along its west side at y 44-49
function* hide(g: Game): Script<boolean> {
  const P = g.people, M = g.moves, walk: Actor[] = [], group: Actor[] = [];
  let dean!: Actor, lead!: Actor;
  yield* g.black(() => {
    g.put(49, -68, 0, Math.PI);
    for (let i = 0; i < 34; i++) { const a = P.add(0, 0, 0); for (let q = 0; q < 6; q++) if (M.put(a, rnd(AX0, AX1), 0, -rnd(AY0, AY1)) && g.dist(a) > 2.5) break; a.gx = rnd(AX0, AX1); a.gz = -rnd(AY0, AY1); if (i % 6 === 5) { a.t = rnd(2, 5); a.pose = 'phone'; } walk.push(a); }
    for (let i = 0; i < 3; i++) { const w = i / 3 * 6.283 + 0.5, a = P.add(0, 0, 0); M.put(a, 54 + Math.sin(w) * 0.95, 0, -37 + Math.cos(w) * 0.95); a.turn = a.yaw = Math.atan2(a.x - 54, a.z + 37); a.pose = 'chat'; group.push(a); }
    lead = walk[0]; dean = P.add(0, 0, 0, { gender: 'm', hair: 'side', hairColor: 'black' }, { top: 0x2b3444, legs: 0x23262c }); dean.scale = 1.07; M.put(dean, 49, 0, -58); dean.gx = 49; dean.gz = -40; dean.pose = 'guard';
  });
  if (!g.slowWalk) g.toggleSlow();
  g.sfx.music('sneak', 0.36);
  g.ui.goal('装成一个普通同学', '慢慢走，别跑。主任一喊“别动”，全校都得定住');
  g.ui.msg('mate', '群里都在说真正的老六就在广场上，主任已经来了。你先装得正常一点');
  type Task = { say: string; how: string; at: () => { x: number; y: number; z: number } | null; ok: (dt: number, still: boolean) => boolean; need: number; mark: string };
  const board = { x: 42.6, y: 0, z: -46.5 };
  const T: Task[] = [
    { say: '去宣传栏前面站一会儿', how: '走到跟前，停下来假装在看', at: () => board, ok: (_d, s) => s && Math.hypot(g.pos.x - board.x, g.pos.z - board.z) < 3.4, need: 3, mark: '宣传栏' },
    { say: '混进聊天的三个人里', how: '站到他们中间，点头就行', at: () => ({ x: 54, y: 0, z: -37 }), ok: (_d, s) => s && Math.hypot(g.pos.x - 54, g.pos.z + 37) < 1.9, need: 3.5, mark: '聊天的人' },
    { say: '跟着这位同学走一段', how: '保持三米以内，像是一起的', at: () => lead, ok: (_d, s) => !s && g.dist(lead) < 3.2, need: 6, mark: '跟着他' },
    { say: '从背后路过主任', how: '离他三米以内，别让他正脸看见你', at: () => dean, ok: () => g.dist(dean) < 3.4 && Math.abs(wrap(Math.atan2(dean.x - g.pos.x, dean.z - g.pos.z) - dean.yaw)) > 1.5, need: 0.6, mark: '主任背后' },
  ];
  let sus = 0, i = 0, got = 0, stop = 0, warn = 0, next = 9, idle = 0, heart = 0, deanT = 0;
  while (i < T.length) {
    const dt = g.dt, still = Math.hypot(g.f.moveX, g.f.moveY) < 0.1, q = T[i], frozen = stop > 0;
    for (const a of walk) {
      if (frozen) { a.held = true; continue; } a.held = false;
      const v = a === lead ? 1.3 : a.pace;
      if (a.t > 0 && a !== lead) { a.t -= dt; M.stop(a, dt); if (a.t <= 0) a.pose = 'stand'; continue; }
      const dx = a.gx - a.x, dz = a.gz - a.z, d = Math.hypot(dx, dz) || 1;
      if (d < 0.8) { a.gx = rnd(AX0, AX1); a.gz = -rnd(AY0, AY1); if (Math.random() < 0.3 && a !== lead) { a.t = rnd(2, 5); a.pose = 'phone'; } }
      a.dirX += (dx / d - a.dirX) * Math.min(1, dt * 3); a.dirZ += (dz / d - a.dirZ) * Math.min(1, dt * 3);
      if (M.step(a, dt, a.dirX, a.dirZ, v) < 0.3) { a.wait += dt; if (a.wait > 0.5) { a.wait = 0; a.gx = rnd(AX0, AX1); a.gz = -rnd(AY0, AY1); } }
    }
    for (const a of group) { a.held = frozen; if (!frozen) { a.t -= dt; if (a.t < 0) { a.t = rnd(1.5, 4); a.talk = Math.random() < 0.5; } } M.stop(a, dt); }
    M.apart(P.list, dt);
    // the 年级主任 walks his rounds, and now and then everybody has to stand still
    if (stop > 0) { stop -= dt; M.stop(dean, dt); dean.turn += dt * 0.9; if (stop <= 0) { g.ui.edge(''); g.say(dean, '好，散了散了', 1.6); next = rnd(9, 15); } }
    else if (warn > 0) { warn -= dt; M.stop(dean, dt); dean.pose = 'wave'; if (warn <= 0) { stop = 2.6; dean.pose = 'guard'; g.sfx.play('whistle', 0.8); g.sfx.hush(2.6); g.ui.big('别动！', 's r', 900); g.ui.edge('ice', 0.6); } }
    else { next -= dt; deanT -= dt; const dx = dean.gx - dean.x, dz = dean.gz - dean.z, d = Math.hypot(dx, dz); if (d < 1 || deanT <= 0) { deanT = 14; dean.gx = rnd(44, 55); dean.gz = -rnd(36, 68); } M.step(dean, dt, dx, dz, 1.25); dean.look2 = g.dist(dean) < 9 ? g.pos : null; if (next <= 0) { warn = 1.1; g.say(dean, '都给我停一下——', 1.2); } }
    // how odd one looks
    const d = g.dist(dean); idle = still ? idle + dt : 0;
    let up = -0.05;
    if (frozen) up = still ? -0.02 : stop < 2.35 ? 1.1 : 0; else if (g.f.run && !still) up = 0.5; else if (!still && !g.slowWalk) up = d < 14 ? 0.16 : 0.05; else if (idle > 5 && !q.ok(dt, still)) up = 0.07;
    if (d < 1.4 && Math.abs(wrap(Math.atan2(dean.x - g.pos.x, dean.z - g.pos.z) - dean.yaw)) < 1) up = Math.max(up, 0.3);
    sus = Math.max(0, Math.min(1, sus + up * dt));
    g.ui.look(sus, up > 0.1); if (stop <= 0) g.ui.edge(sus > 0.5 ? 'red' : '', sus * 0.7); heart -= dt; if (sus > 0.45 && heart <= 0) { heart = 1.1 - sus * 0.6; g.sfx.play('heart', 0.6); }
    if (sus >= 1) { g.ui.big('露馅了！', 'r', 1400); g.say(dean, '那位同学，你过来一下', 2.4); yield* g.wait(1.3); break; }
    // the small things to do
    if (!frozen && q.ok(dt, still)) got += dt; else got = Math.max(0, got - dt * 0.5);
    const at = q.at(); g.ui.goal(`${q.say}（${i + 1} / ${T.length}）`, q.how); g.ui.bar(got / q.need, '#7fe3ae'); g.ui.mark(0, at && { x: at.x, y: at.y + 2.3, z: at.z }, q.mark, 'g');
    if (got >= q.need) { i++; got = 0; g.sfx.play('coin', 0.6); g.ui.big('像那么回事', 's g', 800); }
    yield;
  }
  const ok = i >= T.length;
  g.ui.unmark(); g.ui.bar(null); g.ui.look(null); g.ui.edge('');
  yield* turn(g, dean);
  return ok;
}
/** Every phone rings at once; everybody reads, then looks up. */
function* turn(g: Game, dean: Actor): Script {
  const P = g.people.list, M = g.moves, p = g.pos;
  g.sfx.music('none'); g.ui.goal(''); g.hold = true; if (g.slowWalk) g.toggleSlow();
  const back = photo(640, 420), y = g.player.yaw;
  g.snap.take(back, { x: p.x + Math.sin(y) * 4, y: p.y + 1.7, z: p.z + Math.cos(y) * 4, yaw: y, pitch: -0.08, fov: 42 }, g.playerPos);
  for (const a of P) { a.held = false; a.t = rnd(0, 0.8); a.look2 = null; }
  g.ui.msg('six', '真正的老六，在这儿', back); g.ui.photo(back, '真正的老六，在这儿');
  let n = 0;
  for (let t = 0; t < 2.4; t += g.dt) { for (const a of P) { M.stop(a, g.dt); a.t -= g.dt; if (a.t <= 0 && a.pose !== 'phone') { a.pose = 'phone'; if (n++ % 4 === 0) g.sfx.at('ding', a.x, a.y, a.z, 0.8, 50, rnd(0.9, 1.1)); } } yield; }
  g.ui.photo(null);
  // a slow turn of all heads, seen from above
  const w0 = y + 0.6;
  for (let t = 0; t < 3.4; t += g.dt) {
    const w = w0 + t * 0.12, r = 7.5 - t * 0.7;
    g.shot = { x: p.x + Math.sin(w) * r, y: p.y + 4.4 - t * 0.5, z: p.z + Math.cos(w) * r, tx: p.x, ty: p.y + 1.1, tz: p.z, fov: 58, ease: t < 0.05 ? 0 : 5 };
    for (const a of P) { M.stop(a, g.dt); if (t > 0.9 + (a.id % 7) * 0.07) { a.pose = 'stare'; a.turn = Math.atan2(a.x - p.x, a.z - p.z); a.look2 = p; } }
    if (t > 0.9 && t - g.dt <= 0.9) { g.sfx.play('low', 1); g.ui.edge('dark', 0.8); }
    if (t > 2.4 && t - g.dt <= 2.4) { g.say(dean, '……抓住他！！', 2); g.sfx.play('whistle', 0.9); }
    yield;
  }
  g.shot = null; g.hold = false; g.ui.edge('');
}

// ------------------------------------------------------------------ everybody after one
interface Hunter { a: Actor; stun: number; off: number; v: number; twin: boolean; gone: number }
const STAGES: { to: [number, number, number]; name: string; line: string; n: number; v: number }[] = [
  { to: [49, 121, 0], name: '教学楼后面', line: '穿过教学楼，从后门出去', n: 6, v: 6.5 },
  { to: [25, 178, 0], name: '园子', line: '往园子里跑，绕着水池甩开他们', n: 8, v: 6.7 },
  { to: [-46, 118, 0], name: '操场', line: '横穿操场，他们从四面八方来了', n: 10, v: 6.85 },
  { to: [49, 52, 0], name: '五彩广场', line: '最后一段，回广场！', n: 11, v: 6.95 },
];
function* flight(g: Game, clean: boolean): Script<number> {
  const P = g.people, M = g.moves, nav = g.nav, H: Hunter[] = [], low = g.ctx.tier.tier === 'low';
  let grabs = 0; const pals = !g.save.moleWrong, ease = Math.min(4, g.fails);
  const start = g.from - 1;
  if (start > 0 || !P.list.length) { const s = start > 0 ? STAGES[start - 1].to : [49, 60, 0]; yield* g.black(() => { P.clear(); g.put(s[0], -s[1], s[2], 0); }); }
  const wasSeen = [...g.save.seen]; for (const k of ['whistle', 'hair', 'dash', 'lunch', 'door', 'see', 'twin'] as const) g.skills.learn(k);
  g.solids = false; g.sfx.music('finale', 0.5);
  g.ui.big('跑！', 'r', 1300);
  const join = (a: Actor, v: number) => { a.held = false; a.pose = 'stand'; a.look2 = null; a.ring = RED; a.k = M.cell(a.x, a.y, a.z); a.wait = 0; a.tag = 'hunter'; H.push({ a, stun: rnd(0, 0.7), off: rnd(-1.6, 1.6), v: v * rnd(0.92, 1.03) * (1 - 0.025 * ease), twin: false, gone: 0 }); };
  for (const a of P.list) a.ring = null;
  let confuse = 0;
  g.skills.arm((id) => {
    const near = (r: number) => H.filter((h) => Math.hypot(h.a.x - g.pos.x, h.a.z - g.pos.z) < r);
    if (id === 'whistle') { for (const h of H) { h.stun = 2.6; h.a.held = true; } } else if (id === 'hair') { confuse = 6; for (const h of H.slice(0, 3)) g.say(h.a, pick(['人呢？', '刚才还在这儿', '你看见老六了吗']), 2.5); }
    else if (id === 'lunch') { for (const h of near(40)) h.gone = 7; if (H[0]) g.say(H[0].a, '等等我！', 2); } else if (id === 'door') { for (const h of near(16)) h.stun = 4; }
    else if (id === 'see') { for (const h of near(18)) { h.stun = 3.6; h.a.pose = 'chat'; } const h = near(18)[0]; if (h) g.say(h.a, '啊？真的假的？', 3); } else if (id === 'twin') { H.forEach((h, i) => { if (i % 3) h.twin = true; }); }
    return true;
  });
  let out = 0, spawnT = 0, talk = 1;
  const Fgoal: Flow = M.flow(700);
  try {
    for (let q = start; q < STAGES.length; q++) {
      const S = STAGES[q]; g.from = q + 1;
      let hold = 0, mash = 0, lives = 2 + (clean ? 1 : 0) + Math.min(2, ease), t = 0; const max = low ? Math.min(8, S.n) : S.n;
      const gk = nav.at(S.to[0], S.to[1], S.to[2], 5); Fgoal.want(gk, 99, 0);
      g.ui.goal(`逃到${S.name}`, S.line); if (q > start) { g.ui.big(S.name, 's', 1000, S.line); g.sfx.play('coin', 0.6); }
      if (pals && (q === 1 || q === 2)) { const w = [0, 1, 2].filter((i) => i !== g.save.mole)[q - 1]; g.ui.msg(['mate', 'back', 'rep'][w], '我把他们引开了，快走！'); g.ui.big(`${HELP_NAME[w]}来帮忙了`, 's g', 1200); for (const h of H.splice(0, 4)) { h.a.ring = GREEN; h.gone = 6; H.push(h); } }
      for (;;) {
        const dt = g.dt; t += dt; spawnT -= dt; talk -= dt; confuse -= dt;
        const F = g.near2(130), px = g.pos.x, pz = g.pos.z;
        const live = H.filter((h) => h.gone <= 0).length;
        // ---- more of them, a few at a time, out of sight or ahead
        if (spawnT <= 0 && live < max && F.ready) {
          spawnT = live < 3 ? 0.35 : 1.3;
          for (const a of P.list) if (a.tag !== 'hunter' && a.on && g.dist(a) > 4 && g.dist(a) < 38 && g.near(a) < 40) { join(a, S.v); break; }      // those who stand about first
          if (H.filter((h) => h.gone <= 0).length === live) for (let i = 0; i < 14; i++) {
            const w = g.player.yaw + (Math.random() < 0.45 ? rnd(1.6, 4.7) : rnd(-0.9, 0.9)), r = rnd(20, 34), x = px - Math.sin(w) * r, z = pz - Math.cos(w) * r, k = nav.at(x, -z, g.pos.y, 1.5);
            if (k < 0 || F.at(k) > 62 || F.at(k) < 15) continue;
            const front = Math.abs(wrap(w - g.player.yaw)) < 1; if (front && r < 27 && g.cast.clear(px, g.pos.y + 1.5, pz, x, nav.h(k) + 1.4, z)) continue;
            const a = P.list.length < 64 ? P.add(x, nav.h(k), z) : null; if (!a) break;
            a.x = nav.x(k); a.z = -nav.y(k); a.turn = a.yaw = Math.atan2(a.x - px, a.z - pz); join(a, S.v); break;
          }
        }
        // ---- they run
        let close = 99, grab: Hunter | null = null;
        for (let i = H.length - 1; i >= 0; i--) {
          const h = H[i], a = h.a, d = Math.hypot(a.x - px, a.z - pz), up = Math.abs(a.y - g.pos.y);
          if (h.gone > 0) { h.gone -= dt; a.ring = null; M.flee(a, dt, 6.2, [g.pos], { fear: 200 }); if (h.gone <= 0 || d > 45) { P.remove(a); H.splice(i, 1); } continue; }
          if (h.stun > 0) { h.stun -= dt; if (h.stun <= 0) { a.held = false; a.pose = 'stand'; } if (!a.held) M.stop(a, dt); continue; }
          if (h.twin && !g.skills.twin) h.twin = false;
          if (h.twin && g.skills.twin) { const w = g.skills.twin; M.step(a, dt, w.x - a.x, w.z - a.z, 6.4); continue; }
          if (confuse > 0) { M.stop(a, dt); a.turn += Math.sin(g.t * 2 + a.id) * dt * 3; continue; }
          const far = F.at(a.k), v = h.v * (d > 26 ? 1.2 : d < 6 ? 1.02 : 1.08);
          if (d < 7 && up < 1 && nav.line(a.k, a.x, -a.z, px, -pz) >= 0) {
            // (whoever comes at one cannot turn on the spot: a step aside at the right moment, and he is past)
            const w = Math.atan2(pz - a.z, px - a.x), o = wrap(w - Math.atan2(a.dirZ, a.dirX)), m = (Math.abs(o) > 1.3 ? 4.2 : 2.5) * dt, n = w - o + Math.max(-m, Math.min(m, o));
            a.dirX = Math.cos(n); a.dirZ = Math.sin(n);
            if (M.step(a, dt, a.dirX, a.dirZ, Math.abs(o) > 1.3 ? v * 0.55 : v) < 0.3) { a.dirX = Math.cos(w); a.dirZ = Math.sin(w); }
            a.wait = 0;
          } else { const ox = a.x, oz = a.z; M.descend(a, dt, F, v, h.off); const l = Math.hypot(a.x - ox, a.z - oz); if (l > 1e-4) { a.dirX = (a.x - ox) / l; a.dirZ = (a.z - oz) / l; } }
          if (far > 95 || d > 75) { P.remove(a); H.splice(i, 1); continue; }
          if (up < 1.3) close = Math.min(close, d);
          if (d < 0.95 && up < 1.1 && !grab) grab = h;
        }
        for (const a of P.list) if (a.tag !== 'hunter' && a.tag !== 'twin') { M.stop(a, dt); a.turn = Math.atan2(a.x - px, a.z - pz); if (g.dist(a) > 80) a.on = false; }
        M.apart(P.list, dt, 0.6);
        if (talk <= 0 && H.length) { talk = rnd(1.4, 3.2); const h = pick(H); if (h.gone <= 0 && g.near(h.a) < 30) g.say(h.a, pick(SHOUT), 1.6); }
        // ---- caught hold of: shake them off
        if (hold > 0) {
          hold -= dt; g.f.moveX = g.f.moveY = 0; g.dash = 0; mash = Math.max(0, mash - dt * 0.12);
          if (g.f.use || g.f.jump) { mash += 0.17; g.quake(0.04); g.sfx.play('tick', 0.8); g.f.use = false; g.f.jump = false; }
          g.act = { text: '快按！挣脱', short: '挣脱', fn: () => {} };
          g.ui.bar(mash, '#ff6a47'); g.ui.edge('red', 0.9); g.ui.num2(`<em>${g.ctx.touch ? '连点“挣脱”' : '连按 E'}</em>　<small>剩 ${lives} 次机会</small>`);
          for (const h of H) if (Math.hypot(h.a.x - px, h.a.z - pz) < 2.2) h.stun = Math.max(h.stun, 0.1);
          if (mash >= 1) { hold = 0; mash = 0; g.pose(null); g.sfx.play('whoosh', 0.9); g.ui.big('挣脱了！', 'g s', 900); g.dash = 1.3; for (const h of H) if (Math.hypot(h.a.x - px, h.a.z - pz) < 7) { h.stun = 2.3; h.a.pose = 'caught'; } g.ui.edge(''); g.ui.bar(null); }
          else if (hold <= 0) { g.pose(null); out = 1; }
        } else if (grab && g.dash <= 0) {
          grabs++; lives--; g.sfx.play('gasp', 0.7); g.quake(0.1);
          if (lives < 0) out = 1; else { hold = 4.2; mash = 0.1; g.say(grab.a, '抓到了！', 1.4); g.pose((j) => { const w = Math.sin(g.t * 28) * 0.35; j.shL = 2 + w; j.shR = 2 - w; j.elL = j.elR = 0.6; j.hipL = w; j.hipR = -w; return true; }); }
        }
        if (out) { g.ui.bar(null); g.ui.num2(null); g.ui.edge(''); g.ui.unmark(); g.sfx.play('wrong', 0.8); g.ui.big('被按住了', 'r', 1500); g.hold = true; for (let i = 0; i < 1.6; i += g.dt) { for (const h of H) { h.a.held = false; M.step(h.a, g.dt, g.pos.x - h.a.x, g.pos.z - h.a.z, g.dist(h.a) > 1.5 ? 5 : 0); } yield; } g.hold = false; return -1; }
        // ---- how far still
        const left = Fgoal.ready && Fgoal.target === gk ? Fgoal.at(g.cell) : 999;
        if (hold <= 0) { g.ui.num2(left < 900 ? `<small>还有</small> <em>${Math.round(left)}</em><small>米　身后</small> <em${close < 6 ? ' class="bad"' : ''}>${H.filter((h) => h.gone <= 0).length}</em><small>人</small>` : null); g.ui.edge(close < 5 ? 'red' : '', close < 5 ? (1 - close / 5) * 0.75 : 0); }
        g.tense = Math.max(0, 1 - close / 14);
        // (the mark leads along the way, not through the walls)
        if (left < 900) { let k = g.cell; for (let i = 0; i < 46; i++) { const n = Fgoal.down(k); if (n === k) break; k = n; } g.ui.mark(0, left < 26 ? { x: S.to[0], y: S.to[2] + 2.6, z: -S.to[1] } : { x: nav.x(k), y: nav.h(k) + 2.1, z: -nav.y(k) }, left < 26 ? S.name : '往这边', 'g'); }
        if (Math.hypot(px - S.to[0], pz + S.to[1]) < 9 && Math.abs(g.pos.y - S.to[2]) < 2) break;
        yield;
      }
    }
  } finally { g.save.seen = wasSeen; g.pose(null); g.skills.clear(); g.canWhistle = false; g.ui.whistleBtn(false); g.ui.unmark(); g.ui.num2(null); g.ui.bar(null); g.ui.edge(''); g.tense = 0; for (const h of H) { h.a.held = false; h.a.ring = null; } }
  return grabs;
}

// ------------------------------------------------------------------ what it was all for
function* everybody(g: Game): Script<HTMLCanvasElement> {
  const P = g.people, M = g.moves, p = g.pos;
  g.ui.goal(''); g.hold = true; g.solids = false;
  // from all sides
  const ring: Actor[] = [];
  for (let i = P.list.length - 1; i >= 0; i--) if (!P.list[i].on || g.dist(P.list[i]) > 40) P.remove(P.list[i]);
  while (P.list.length < 64) { const w = rnd(0, 6.283), r = rnd(15, 26), a = P.add(0, 0, 0); if (!M.put(a, p.x + Math.sin(w) * r, 0, p.z + Math.cos(w) * r)) P.remove(a); if (P.list.length % 12 === 0) yield; }
  P.list.forEach((a, i) => { a.pose = 'stand'; a.held = false; a.ring = null; a.look2 = p; a.n = i; ring.push(a); });
  g.sfx.music('none'); g.sfx.play('low', 0.9); g.ui.big('没路了', 'r', 1500);
  for (let t = 0; t < 4.6; t += g.dt) {
    const w = g.player.yaw + 0.5 + t * 0.14; g.shot = { x: p.x + Math.sin(w) * (9 - t), y: p.y + 5.5 - t * 0.55, z: p.z + Math.cos(w) * (9 - t), tx: p.x, ty: p.y + 1, tz: p.z, fov: 60, ease: t < 0.05 ? 0 : 4 };
    ring.forEach((a, i) => { const k = i / ring.length * 6.283, r = 3.3 + (i % 3) * 0.95, dx = p.x + Math.sin(k) * r - a.x, dz = p.z + Math.cos(k) * r - a.z, d = Math.hypot(dx, dz); M.step(a, g.dt, dx, dz, Math.min(5.4, d * 1.8)); if (d < 0.4 || t > 3.4) a.turn = Math.atan2(a.x - p.x, a.z - p.z); });
    if (t > 1.6 && Math.floor(t * 2.2) !== Math.floor((t - g.dt) * 2.2)) g.sfx.play('heart', 0.9);
    yield;
  }
  const dean = P.add(0, 0, 0, { gender: 'm', hair: 'side', hairColor: 'black' }, { top: 0x2b3444, legs: 0x23262c }); dean.scale = 1.07; const y = g.player.yaw;
  M.put(dean, p.x - Math.sin(y) * 2, 0, p.z - Math.cos(y) * 2); dean.turn = dean.yaw = Math.atan2(dean.x - p.x, dean.z - p.z);
  g.shot = { x: p.x + Math.sin(y + 0.7) * 1.75, y: p.y + 2.05, z: p.z + Math.cos(y + 0.7) * 1.75, tx: p.x - Math.sin(y) * 1.7, ty: p.y + 1.35, tz: p.z - Math.cos(y) * 1.7, fov: 58, ease: 5 };      // (within the ring: nobody's head in the way)
  yield* g.talk([['年级主任', '跑啊，怎么不跑了？'], ['年级主任', '全校合影，就差你一个。', 2.6]]);
  g.sfx.play('cheer', 0.9); g.ui.big('原来是拍照啊', 'y', 1800); for (const a of ring) if (a.n % 2) a.pose = 'cheer';
  yield* g.wait(1.9);
  // ---- on the steps of the 教学楼
  const el = g.ctx.player.avatar.group; let cam!: { x: number; y: number; z: number };
  yield* g.black(() => {
    g.shot = null; const l = [...P.list]; const back = (x: number, by: number) => { const k = g.nav.at(x, by, 0.8, 1.2); return k >= 0 ? g.nav.h(k) : g.ctx.nav.height(x, by); };
    let i = 0; const six = SIXES();
    const rows = ROWS;
    rows.forEach(([by, n, w], r) => { for (let q = 0; q < n && i < l.length; q++) { if (r === 0 && q === Math.floor(n / 2)) continue; const a = l[i++], x = 49.12 + (q - (n - 1) / 2) * w + (r % 2 ? w / 2 : 0); if (a === dean) { i--; l.splice(l.indexOf(dean), 1); q--; continue; } if (r === 0 && Math.abs(q - Math.floor(n / 2)) <= 4 && six.length) P.relook(a, six.shift()!); a.x = x; a.z = -by; a.y = back(x, by); a.k = -1; a.speed = 0; a.turn = a.yaw = Math.PI; a.look2 = null; a.held = false; a.pose = r === 0 ? 'crouch' : pick(['stand', 'stand', 'wave', 'guard', 'stand']); a.scale = rnd(0.96, 1.04); } });
    while (i < l.length) l[i++].on = false;
    dean.x = 49.12 - ROWS[1][1] * ROWS[1][2] / 2 - 0.9; dean.z = -ROWS[1][0]; dean.y = back(dean.x, ROWS[1][0]); dean.turn = dean.yaw = Math.PI; dean.pose = 'guard'; dean.look2 = null;
    g.player.place(49.12, back(49.12, ROWS[0][0]) + 0.02, -ROWS[0][0], Math.PI); g.player.face(Math.PI);
    cam = { x: 49.12, y: 2.5, z: -(ROWS[0][0] - 10.5) };
  }, 500);
  g.ui.unsay();
  g.pose((j) => { el.position.y -= 0.4; j.hipL = j.hipR = 1.25; j.kneeL = j.kneeR = -2.1; j.shL = 1; j.shR = 2.7 + Math.sin(g.t * 5) * 0.1; j.elL = 1.2; j.elR = 0.3; return true; });
  g.sfx.music('win', 0.34); g.ui.goal('');
  const fly = (t: number) => { g.shot = { x: cam.x + Math.sin(t * 0.3) * 2.2 * Math.max(0, 1 - t / 5), y: cam.y + 0.5 * Math.max(0, 1 - t / 5), z: cam.z, tx: 49.12, ty: 1.9, tz: -86, fov: 46, ease: t < 0.05 ? 0 : 4 }; };
  let t = 0; const say = ['往中间靠一靠', '后排的，笑一个', '老六们蹲前面'];
  for (; t < 5; t += g.dt) { fly(t); if (Math.floor(t / 1.6) !== Math.floor((t - g.dt) / 1.6) && t < 4.6) g.ui.sub(say[Math.floor(t / 1.6)] ?? '', '年级主任'); yield; }
  g.ui.sub('');
  for (const n of ['3', '2', '1']) { g.ui.big(n, 'y', 650); g.sfx.play('tick', 0.8); for (let i = 0; i < 0.8; i += g.dt) { fly(9); yield; } }
  for (const a of P.list) if (a.pose === 'stand' && Math.random() < 0.4) a.pose = 'cheer';
  for (let i = 0; i < 0.35; i += g.dt) { fly(9); yield; }
  const pic = photo(1280, 800); g.snap.take(pic, { ...cam, yaw: 0, pitch: -0.02, fov: 41 }, g.playerPos);
  g.sfx.play('shutter', 1); g.ui.edge('ice', 1); yield* g.wait(0.12); g.ui.edge('');
  frame(pic, g.ctx.profile.name.trim());
  g.save.photo = pic.toDataURL('image/jpeg', 0.82);
  g.sfx.play('cheer', 0.8); g.ui.confetti();
  const c = yield* g.choose(`<div class="h-q" style="width:min(900px,95vw)"><img src="${g.save.photo}" alt="全校合影"><p>老六不是哪一个人。照片里的每一个，都当过老六。</p><div class="h-row"><button data-a="ok">收好这张照片${g.ctx.touch ? '' : '（1）'}</button><button data-a="save">保存到电脑或手机${g.ctx.touch ? '' : '（2）'}</button></div></div>`);
  if (c === 'save') { const a = document.createElement('a'); a.href = g.save.photo; a.download = '附中全校合影.jpg'; a.click(); }
  g.shot = null; g.pose(null); g.hold = false;
  yield* g.black(() => { P.clear(); g.put(49.12, -76, 0, Math.PI); });
  return pic;
}
const ROWS: [number, number, number][] = [[80.6, 15, 0.92], [82, 16, 0.86], [84.6, 17, 0.84], [87.2, 18, 0.82]];       // y (Blender), how many, how far apart
const SIXES = () => [{ gender: 'm', hair: 'short', hairColor: 'black' }, { gender: 'm', hair: 'side', hairColor: 'brown' }, { gender: 'm', hair: 'buzz', hairColor: 'black' }, { gender: 'm', hair: 'short', hairColor: 'brown' }, { gender: 'm', hair: 'side', hairColor: 'black' }, { gender: 'm', hair: 'buzz', hairColor: 'darkbrown' }, randomLook()] as ReturnType<typeof randomLook>[];
/** The white edge and the line under it, as on a printed class photo. */
function frame(c: HTMLCanvasElement, name: string) {
  const x = c.getContext('2d')!, W = c.width, H = c.height, d = new Date();
  x.fillStyle = '#fbf7ec'; x.fillRect(0, 0, W, 16); x.fillRect(0, 0, 16, H); x.fillRect(W - 16, 0, 16, H); x.fillRect(0, H - 92, W, 92);
  x.fillStyle = '#22282c'; x.font = '40px "FZ Hunt", "PingFang SC", sans-serif'; x.textAlign = 'left'; x.textBaseline = 'middle'; x.fillText('附中全校合影', 44, H - 47);
  x.textAlign = 'right'; x.font = '24px "PingFang SC", "Microsoft YaHei", sans-serif'; x.fillStyle = '#6a7278'; x.fillText(`${name ? name + '　' : ''}${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日　附中Online`, W - 44, H - 46);
}
