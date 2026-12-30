import * as THREE from 'three';
import type { Game, Script } from './hunt';
import { pick, rnd, wrap, type Actor } from './people';
import { photo } from './snap';
import type { SkillId } from './save';

/** One after a 老六 on foot: he turns away from one, darts off when one is near, and tires; E: a dive. Used at the end of several levels. */
export interface ChaseOpt { speed?: number; rect?: readonly number[]; tire?: number; max?: number; lines?: string[]; indoors?: boolean; to?: () => { x: number; z: number } | null; lead?: number; goal?: string; each?: (dt: number) => void; block?: readonly { x: number; z: number }[] }
const TAUNT = ['来追我呀', '你跑得过我吗', '哎哎哎别过来', '我作业还没写完呢', '救命啊有人追我', '你认错人了！', '就差一点点'];
export function* chase(g: Game, boss: Actor, o: ChaseOpt = {}): Script<number> {
  const base = o.speed ?? 7.2, tire = o.tire ?? 26, max = o.max ?? 80, lines = o.lines ?? TAUNT;
  let t = 0, burst = 0, cd = 2, talk = 1.5, stun = 0, walk = 0, stumble = 0, dive = 0, lost = 0;
  const threats: { x: number; z: number }[] = [g.pos];
  boss.held = false; boss.pose = 'stand'; boss.ring = new THREE.Color(0xff5a36); boss.look2 = null; boss.wait = 0;
  { const dx = boss.x - g.pos.x, dz = boss.z - g.pos.z, d = Math.hypot(dx, dz) || 1; boss.dirX = dx / d; boss.dirZ = dz / d; }
  g.ui.goal(o.goal ?? '追上他！', g.ctx.touch ? '靠近以后点“扑”' : '靠近以后按 <kbd>E</kbd> 扑过去');
  g.sfx.music('chase', 0.5);
  const solid = g.solids; g.solids = false;
  g.skills.arm((id: SkillId) => {
    const near = g.near(boss) < 45; if (!near && id !== 'dash') return false;
    if (t < (id === 'dash' ? 3 : 5)) { g.me('让他先跑两步', 1.2); return false; }          // (else it is over before it began)
    if (id === 'whistle') { stun = 1; boss.held = true; } else if (id === 'hair') { walk = 5; g.say(boss, '咦，人呢？', 2.5); }
    else if (id === 'lunch') { stun = 2.4; g.say(boss, '哪儿？今天吃什么？', 2.4); } else if (id === 'door') { stun = 2; g.say(boss, '谁把门关了！', 2); } else if (id === 'see') { stun = 2.8; g.say(boss, '你怎么知道？！', 2.6); }
    else if (id === 'twin') { burst = 0; walk = 1.2; g.say(boss, '怎么有两个你！', 2); boss.dirX *= -1; boss.dirZ *= -1; }
    return true;
  });
  try {
    // (he was standing right in front of one: he is off before one has got over it)
    if (o.lead) { g.hold = true; for (let i = 0; i < o.lead; i += g.dt) { g.moves.flee(boss, g.dt, 7, threats, { rect: o.rect, fear: 16, indoors: o.indoors }); g.player.yaw += wrap(Math.atan2(g.pos.x - boss.x, g.pos.z - boss.z) - g.player.yaw) * Math.min(1, g.dt * 7); yield; } g.hold = false; }
    for (;;) {
      const dt = g.dt; t += dt; cd -= dt; talk -= dt; stumble -= dt; dive -= dt;
      const d = g.near(boss), left = Math.max(0, 1 - t / tire);
      threats.length = 1; if (g.skills.twin) threats.push(g.skills.twin); if (o.block) threats.push(...o.block);
      if (stun > 0) { stun -= dt; if (stun <= 0) boss.held = false; if (!boss.held) g.moves.stop(boss, dt); boss.ring!.set(0x67c7ff); }
      else {
        boss.ring!.set(0xff5a36);
        let v = base * (0.8 + 0.2 * left);
        if (walk > 0) { walk -= dt; v = 1.7; if (d < 2.5 && g.disguise > 0 && walk > 1) walk = 1; }
        if (burst > 0) { burst -= dt; v = base * 1.17; } else if (d < 3.2 && cd <= 0 && walk <= 0) { burst = 0.55 + 0.6 * left; cd = 4.5 + 4 * (1 - left); g.sfx.at('whoosh', boss.x, boss.y, boss.z, 0.6, 40); if (talk <= 0) { g.say(boss, pick(lines)); talk = 5; } }
        g.moves.flee(boss, dt, v, threats, { rect: o.rect, to: o.to?.() ?? null, fear: 16, indoors: o.indoors });
      }
      if (talk <= 0 && d < 16) { g.say(boss, pick(lines)); talk = rnd(5, 9); }
      g.ui.mark(0, { x: boss.x, y: boss.y + 2.2, z: boss.z }, '老六', 'r');
      g.ui.bar(left * 0.9 + 0.1, left > 0.4 ? '#ff8a4c' : '#7fe3ae');
      g.tense = Math.max(0, 1 - d / 20);
      if (stumble > 0) { g.f.moveX *= 0.25; g.f.moveY *= 0.25; }
      if (d < 3 && stumble <= 0) g.act = { text: '扑过去', short: '扑', fn: () => { dive = 0.32; g.sfx.play('whoosh', 0.7); g.quake(0.05); } };
      if (dive > 0) { const yaw = d < 3.6 ? Math.atan2(g.pos.x - boss.x, g.pos.z - boss.z) : g.player.yaw, s = 11 * dt; g.pos.x -= Math.sin(yaw) * s * (g.moves.free(g.cell, g.pos.x, g.pos.z, -Math.sin(yaw), -Math.cos(yaw), 1) > 0.4 ? 1 : 0); g.pos.z -= Math.cos(yaw) * s * (g.moves.free(g.cell, g.pos.x, g.pos.z, -Math.sin(yaw), -Math.cos(yaw), 1) > 0.4 ? 1 : 0); g.player.face(yaw); if (dive - dt <= 0 && d > 1.2) { stumble = 0.7; g.me('差一点！', 1); } }
      if (d < (dive > 0 ? 1.45 : 0.95)) break;
      lost = d > 55 ? lost + dt : 0;
      if (lost > 4 || t > max) { boss.ring = null; return -1; }
      o.each?.(dt);
      yield;
    }
  } finally { g.hold = false; g.solids = solid; g.ui.unmark(); g.ui.bar(null); g.tense = 0; boss.held = false; g.skills.clear(); g.canWhistle = false; g.ui.whistleBtn(false); }
  return t;
}

/** Caught: time slows, the camera goes round the two, a photo for the record. */
export function* caught(g: Game, boss: Actor, line: string): Script<HTMLCanvasElement> {
  boss.ring = null; boss.held = false; boss.pose = 'caught'; boss.speed = 0; boss.on = true;
  boss.turn = Math.atan2(boss.x - g.pos.x, boss.z - g.pos.z) ; g.player.face(Math.atan2(g.pos.x - boss.x, g.pos.z - boss.z));
  g.hold = true; g.sfx.music('none'); g.sfx.play('catch', 0.9); g.slowmo(0.22, 0.75); g.quake(0.12);
  g.ui.goal(''); g.ui.edge('gold', 0.8);
  g.ui.big('抓到了！', 'y', 1700);
  g.pose((j) => { j.shL = 1.45; j.shR = 1.45; j.elL = j.elR = 0.25; j.hipL = 0.35; j.hipR = -0.2; j.kneeL = j.kneeR = -0.15; return true; });
  const cx = (boss.x + g.pos.x) / 2, cz = (boss.z + g.pos.z) / 2, y = g.pos.y; let a = g.player.yaw + 0.9;
  // the side with room for the camera
  let best = 0, bd = -1;
  for (let i = 0; i < 12; i++) { const w = i / 12 * Math.PI * 2, d = g.cast.first(cx, y + 1.4, cz, Math.sin(w), 0.08, Math.cos(w), 4)?.d ?? 4, side = Math.abs(Math.sin(w - Math.atan2(boss.x - g.pos.x, boss.z - g.pos.z))); if (d + side * 1.2 > bd) { bd = d + side * 1.2; best = w; } }
  a = best; const R = Math.max(1.3, Math.min(3.4, bd - 1.2 - 0.3));
  let pic: HTMLCanvasElement | null = null;
  for (let t = 0; t < 2.6; t += g.raw) {
    const w = a + (t - 0.8) * 0.16;
    g.shot = { x: cx + Math.sin(w) * R, y: y + 1.55, z: cz + Math.cos(w) * R, tx: cx, ty: y + 1.05, tz: cz, fov: 52, ease: t < 0.1 ? 0 : 7 };
    if (t > 0.9 && !pic) { g.ui.edge('ice', 0.9); g.sfx.play('shutter', 0.7); pic = photo(560, 620); g.snap.take(pic, { x: cx + Math.sin(a) * R, y: y + 1.45, z: cz + Math.cos(a) * R, yaw: a, pitch: -0.12, fov: 56 }, g.playerPos); g.say(boss, line, 3); }
    else if (t > 1.1) g.ui.edge('');
    yield;
  }
  g.shot = null; g.pose(null); g.hold = false; g.ui.edge('');
  return pic ?? photo(8, 8);
}
