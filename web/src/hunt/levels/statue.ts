import type { Game, Outcome, Script } from '../hunt';
import { caught, chase } from '../chase';
import { pick, randomLook, rnd, type Actor } from '../people';
import { TEXT, WRONG } from '../words';

/** 木头人: a crowd on the square; at a whistle everybody stands still in the middle of a step, the 老六 a moment late. Three rounds, in the last he bolts. */
interface Round { n: number; late: number; time: number; same?: boolean; bell?: boolean; decoy?: number }
export const ROUNDS: Round[] = [{ n: 22, late: 0.8, time: 75 }, { n: 32, late: 0.55, time: 80, same: true, decoy: 0 }, { n: 42, late: 0.42, time: 90, bell: true, decoy: 1 }];
const X0 = 40, Y0 = 42, X1 = 58, Y1 = 76;             // (the paved part and a little of the lawns: nobody lost among the trees)

export function walkAbout(g: Game, a: Actor, dt: number) {
  if (a.t > 0) { a.t -= dt; g.moves.stop(a, dt); if (a.t <= 0) { a.gx = rnd(X0, X1); a.gz = -rnd(Y0, Y1); a.pose = 'stand'; } return; }
  const dx = a.gx - a.x, dz = a.gz - a.z, d = Math.hypot(dx, dz);
  if (d < 0.7) { if (Math.random() < 0.28) { a.t = rnd(1.5, 4); a.pose = pick(['stand', 'phone', 'phone', 'stand']); } else { a.gx = rnd(X0, X1); a.gz = -rnd(Y0, Y1); } return; }
  // (turns like somebody who walks, not at once)
  const l = d || 1; a.dirX += (dx / l - a.dirX) * Math.min(1, dt * 3); a.dirZ += (dz / l - a.dirZ) * Math.min(1, dt * 3);
  if (g.moves.step(a, dt, a.dirX, a.dirZ, a.pace) < 0.3) { a.wait += dt; if (a.wait > 0.4) { a.wait = 0; a.gx = rnd(X0, X1); a.gz = -rnd(Y0, Y1); } } else a.wait = 0;
}
/** One round; the 老六 when he was named, null: time up or three wrong. */
export function* statueRound(g: Game, o: Round, wrongs: { n: number }): Script<Actor | null> {
  const P = g.people, crowd: Actor[] = [], look = randomLook();
  for (let i = 0; i < o.n; i++) {
    const a = P.add(0, 0, 0, o.same ? { ...look } : undefined);
    for (let q = 0; q < 8; q++) { const x = rnd(X0, X1), y = rnd(Y0, Y1); if (g.moves.put(a, x, 0, -y) && crowd.every((b) => Math.hypot(a.x - b.x, a.z - b.z) > 1.2) && g.dist(a) > 2) break; }
    a.gx = rnd(X0, X1); a.gz = -rnd(Y0, Y1); a.dirX = 0; a.dirZ = 1; if (i % 5 === 4) { a.t = rnd(1, 4); a.pose = 'phone'; }
    crowd.push(a);
  }
  const six = crowd[Math.floor(rnd(0, o.n - 0.01))]; six.tag = 'six'; six.t = 0; six.pose = 'stand';
  const slow = crowd.filter((a) => a !== six).slice(0, o.decoy ?? 0);
  let time = o.time, still = 0, cd = 0, whistles = 0, late = 0, belled = false, told = false;
  g.canWhistle = true; g.ui.whistleBtn(true);
  g.onWhistle = () => {
    if (still > 0 || cd > 0) return;
    whistles++; still = 2.3; late = o.late; cd = 4.2;
    g.sfx.play('whistle', 0.85); g.sfx.hush(2.3); g.ui.edge('ice', 0.7); g.ui.big('定！', 's', 700);
    for (const a of crowd) if (a !== six) a.held = true;
    for (const a of slow) a.held = false;
  };
  try {
    for (;;) {
      const dt = g.dt;
      time -= dt; cd -= dt;
      if (still > 0) {
        still -= dt; late -= dt;
        for (const a of slow) if (!a.held) { if (late < o.late - 0.16) a.held = true; else walkAbout(g, a, dt); }
        if (!six.held) { if (late <= 0) six.held = true; else { six.t = 0; if (six.pose !== 'stand') six.pose = 'stand'; walkAbout(g, six, dt); } }
        if (still <= 0) { for (const a of crowd) a.held = false; g.ui.edge(''); }
      } else {
        for (const a of crowd) walkAbout(g, a, dt);
        g.moves.apart(crowd, dt);
        if (six.t > 0 && six.t < 90) six.t = Math.min(six.t, 1.2);              // (he is mostly on the move: else there is nothing to see)
      }
      if (o.bell && !belled && time < o.time - 22) { belled = true; g.sfx.play('bell', 0.35); g.ui.big('下课铃！', 's y', 1300, '所有人都换了方向'); for (const a of crowd) { a.gx = rnd(X0, X1); a.gz = -rnd(Y0, Y1); a.t = 0; a.pose = 'stand'; } }
      if (whistles === 0 && !told && time < o.time - 5) { told = true; g.ui.sub(g.ctx.touch ? '点“哨子”吹一声，盯住最后停下来的那个' : '按 F 或点鼠标吹哨，盯住最后停下来的那个', '同桌'); }
      if (whistles > 0 && told) { told = false; g.ui.sub(''); }
      const a = g.aim(crowd, 2.3);
      for (const b of crowd) b.ring = b === a ? RING : null;
      if (a) g.act = { text: '就是你！', short: '就是你', fn: () => { if (a === six) { hit = true; return; } wrongs.n++; a.held = false; g.sfx.play('wrong', 0.7); g.ui.edge('red', 0.7); g.quake(0.05); g.say(a, pick(WRONG), 2.4); a.turn = Math.atan2(a.x - g.pos.x, a.z - g.pos.z); a.t = 2; a.pose = 'stand'; redT = 0.5; } };
      if (redT > 0 && (redT -= dt) <= 0) g.ui.edge('');
      let hit = false as boolean;
      if (g.act && g.f.use) { g.act.fn(); g.act = null; g.f.use = false; }
      g.ui.num2(`<em>${Math.ceil(time)}</em><small>秒</small>　${'●'.repeat(Math.max(0, 3 - wrongs.n))}<span class="bad">${'✕'.repeat(Math.min(3, wrongs.n))}</span>`);
      if (time < 10 && Math.ceil(time) !== Math.ceil(time + dt)) g.sfx.play('tick', 0.6);
      if (hit) { for (const b of crowd) { b.ring = null; b.held = false; } return six; }
      if (time <= 0 || wrongs.n >= 3) { six.ring = RED; return null; }
      yield;
    }
  } finally { g.ui.edge(''); g.ui.num2(null); g.ui.sub(''); g.canWhistle = false; g.ui.whistleBtn(false); g.onWhistle = null; for (const b of crowd) b.held = false; }
}
import { Color } from 'three';
const RING = new Color(0xffd23f), RED = new Color(0xff4a2e);
let redT = 0;

export function* statue(g: Game): Script<Outcome> {
  const wrongs = { n: 0 }; let all = 0, used = 0;
  g.crowd(false);
  for (let i = 0; i < 3; i++) {
    yield* g.black(() => { g.people.clear(); g.put(49.12, -74, 0, Math.PI); });
    g.sfx.music('sneak', 0.4);
    g.ui.goal(['他在人群里', '这一波人的发型全都一样', '人更多了，他也更快了'][i], g.ctx.touch ? '点“哨子”，看谁最后一个停下来' : '按 <kbd>F</kbd> 吹哨，看谁最后一个停下来，走近按 <kbd>E</kbd>');
    g.ui.big(`第 ${i + 1} 轮`, 's', 1200);
    const t0 = g.t, six: Actor | null = yield* statueRound(g, ROUNDS[i], wrongs);
    all += g.t - t0; used += wrongs.n;
    if (!six) {
      const who = g.people.list.find((a) => a.tag === 'six')!;
      yield* reveal(g, who);
      return { win: false, stars: 0, lines: [['走到了', `第 ${i + 1} 轮`]], note: wrongs.n >= 3 ? '认错了三个人，他趁乱溜了' : '时间到，他混在人群里走了' };
    }
    if (i < 2) {
      g.sfx.play('catch', 0.7); g.slowmo(0.3, 0.5); six.pose = 'caught'; g.say(six, ['算你眼尖，再来！', '这发型还是撞上了，再来！'][i], 2.4); g.ui.big('就是他！', 'g', 1300); g.ui.goal('');
      const list = g.people.list; for (let t = 0; t < 2.2; t += g.dt) { for (const a of list) if (a !== six) { a.look2 = six; walkAbout(g, a, g.dt); } else g.moves.stop(a, g.dt); yield; }
      wrongs.n = Math.max(0, wrongs.n - 1);
      continue;
    }
    // the last: he runs for it, through the crowd
    const rest = g.people.list.filter((a) => a !== six);
    g.say(six, '哎，不玩了！', 2); g.ui.big('他跑了！', 'r', 1200);
    const t = yield* chase(g, six, { speed: 6.9, tire: 20, rect: [8, -78, 92, -8], each: (dt) => { for (const a of rest) { a.look2 = six; const d = Math.hypot(a.x - six.x, a.z - six.z); if (d < 5) { g.moves.stop(a, dt); a.turn = Math.atan2(a.x - six.x, a.z - six.z); if (d < 1.2 && a.n === 0) { a.n = 1; g.say(a, '哎哟！', 1); } } else walkAbout(g, a, dt); } } });
    if (t < 0) return { win: false, stars: 0, lines: [], note: '他一溜烟跑没影了' };
    all += t;
    const pic = yield* caught(g, six, TEXT.statue.caught);
    return { win: true, stars: used === 0 && all < 110 ? 3 : used <= 2 ? 2 : 1, lines: [['用时', `${Math.round(all)} 秒`], ['认错', `${used} 人`]], note: '', best: all, photo: pic };
  }
  throw new Error('never');
}
/** Shows who it was. */
export function* reveal(g: Game, a: Actor): Script {
  g.hold = true; g.sfx.play('wrong', 0.6); g.ui.big('他在这儿', 'r s', 1800);
  const w = Math.atan2(g.pos.x - a.x, g.pos.z - a.z);
  for (let t = 0; t < 2.4; t += g.dt) { g.shot = { x: a.x + Math.sin(w) * 3.4, y: a.y + 1.9, z: a.z + Math.cos(w) * 3.4, tx: a.x, ty: a.y + 1.2, tz: a.z, fov: 50, ease: 5 }; g.moves.stop(a, g.dt); a.turn = w + Math.PI; a.pose = 'wave'; yield; }
  g.shot = null; g.hold = false;
}
