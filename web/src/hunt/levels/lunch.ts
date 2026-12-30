import * as THREE from 'three';
import type { Seat } from '../../world';
import type { Game, Outcome, Script } from '../hunt';
import { caught } from '../chase';
import { pick, rnd, type Actor } from '../people';
import { TEXT } from '../words';

/** 抢饭: the bell rings, everybody runs to the 餐厅; the seats that glow are free, fewer every time, the last time there is one. */
interface Race { from: [number, number, number, number, number]; yaw: number; seats: number; n: number; name: string; line: string; dean?: boolean }
// from: x0, y0, x1, y1 (Blender), floor
const RACES: Race[] = [
  { from: [34, 101.4, 62, 103.6, 15.9], yaw: Math.PI / 2, seats: 13, n: 17, name: '五楼教室', line: '先下楼，再一路往西', dean: false },
  { from: [-62, 100, -34, 116, 0], yaw: 0, seats: 7, n: 15, name: '操场', line: '体育课下课，主任在路上，别在他眼前跑', dean: true },
  { from: [99, 45, 104, 52, 1.5], yaw: Math.PI / 2, seats: 1, n: 9, name: '图书馆', line: '最远的一趟，只剩最后一个座位' },
];
interface Racer { a: Actor; seat: number; v: number; in: boolean; sat: boolean; boss: boolean; idle: number }

export function* lunch(g: Game): Script<Outcome> {
  const W = g.ctx.world, M = g.moves, F = M.flow(900);
  g.crowd(false); g.solids = false;
  const all: Seat[] = W.seats.filter((s) => !s.piano && s.p.x > -152 && s.p.x < -112 && -s.p.z > 56.5 && -s.p.z < 82 && Math.abs(s.p.y - 0.6) < 0.35);
  if (all.length < 40) throw new Error('lunch: no seats');
  // a pillar of light over every free seat
  const geo = new THREE.CylinderGeometry(0.24, 0.24, 2.6, 14, 1, true).translate(0, 1.3, 0), mat = new THREE.MeshBasicMaterial({ color: 0xffd23f, transparent: true, opacity: 0.34, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, blending: THREE.AdditiveBlending });
  const beams = new THREE.InstancedMesh(geo, mat, 16), m4 = new THREE.Matrix4(); beams.frustumCulled = false; beams.count = 0; g.ctx.scene.add(beams);
  const ease = 1 - 0.02 * Math.min(4, g.fails);
  let total = 0, stars = 3, pic: HTMLCanvasElement | null = null;
  try {
    const mid = g.nav.at(-131, 68, 0.6, 6);
    yield* g.over(F.all(mid, g.ctx.breathe));
    const ok = (s: Seat) => { const k = M.cell(s.p.x, 0.6, s.p.z, 1.2); return k >= 0 && g.nav.indoor(k) && F.at(k) < 60 && Math.hypot(g.nav.x(k) - s.p.x, g.nav.y(k) + s.p.z) < 0.75; };
    for (let q = g.from; q < 3; q++) {
      const R = RACES[q]; let my = -1;
      const seats: { s: Seat; by: Racer | null; me: boolean }[] = [];
      const pool = [...all];
      while (seats.length < R.seats && pool.length) { const s = pool.splice(Math.floor(Math.random() * pool.length), 1)[0]; if (seats.every((o) => Math.hypot(o.s.p.x - s.p.x, o.s.p.z - s.p.z) > 0.9) && ok(s)) seats.push({ s, by: null, me: false }); }
      const show = () => { let n = 0; for (const o of seats) if (!o.by && !o.me) beams.setMatrixAt(n++, m4.makeTranslation(o.s.p.x, o.s.p.y, o.s.p.z)); beams.count = n; beams.instanceMatrix.needsUpdate = true; };
      const run: Racer[] = []; let six!: Racer; let dean = null as Actor | null;
      yield* g.black(() => {
        g.people.clear(); show();
        const [x0, y0, x1, y1, h] = R.from; g.put((x0 + x1) / 2, -(y0 + y1) / 2, h, R.yaw);
        for (let i = 0; i < R.n; i++) {
          const boss = i === 0, a = g.people.add(0, 0, 0, boss ? { gender: 'm', hair: 'buzz', hairColor: 'black' } : undefined);
          for (let k = 0; k < 10; k++) { M.put(a, rnd(x0, x1), h, -rnd(y0, y1)); if (g.dist(a) > 1.2) break; }
          a.turn = a.yaw = R.yaw + rnd(-0.5, 0.5); a.lane = rnd(-1.4, 1.4); a.pose = pick(['stand', 'phone', 'chat']);
          const r: Racer = { a, seat: -1, v: boss ? 7.05 : rnd(5.9, 6.95), in: false, sat: false, boss, idle: rnd(0.05, 0.7) }; run.push(r); if (boss) { six = r; a.ring = new THREE.Color(0xff5a36); }
        }
        if (R.dean) {
          let k = M.cell(g.pos.x, g.pos.y, g.pos.z, 4), n = 0; const D0 = F.at(k); while (F.at(k) > D0 * 0.52 && n++ < 3000) k = F.down(k);
          dean = g.people.add(0, 0, 0, { gender: 'm', hair: 'side', hairColor: 'black' }, { top: 0x2b3444, legs: 0x23262c }); M.put(dean, g.nav.x(k) + 1.6, g.nav.h(k), -g.nav.y(k)); dean.scale = 1.07; dean.pose = 'guard';
        }
      });
      g.ui.goal(`从${R.name}冲到餐厅`, `${R.line}。空位 <b>${R.seats}</b> 个`);
      g.sfx.music('none');
      g.ui.sub('老师：这道题我再讲两分钟……', '');
      for (let t = 0; t < 2.6; t += g.dt) { g.f.moveX = g.f.moveY = 0; for (const r of run) M.stop(r.a, g.dt); yield; }
      g.ui.sub(''); g.sfx.play('bell', 0.9); g.ui.big('下课！', 'y', 1200); g.sfx.music('race', 0.45);
      g.skills.arm((id) => { if (id === 'whistle') { hush = 1.6; for (const r of run) if (!r.sat) r.a.held = true; } else if (id === 'dash') return true; else if (id === 'door') { for (const r of run) if (!r.sat && g.near(r.a) < 25 && F.at(r.a.k) > F.at(g.cell)) r.idle = 3; } else return false; return true; }, ['whistle', 'dash', 'door']);
      let hush = 0, t = 0, pen = 0, clk = 0, warned = 0; const D0 = F.at(g.cell);
      for (const r of run) { r.a.pose = 'stand'; r.a.wait = 0; }
      for (;;) {
        const dt = g.dt; t += dt; warned -= dt;
        if (hush > 0) { hush -= dt; if (hush <= 0) for (const r of run) r.a.held = false; }
        const mine = F.at(g.cell), ahead = run.filter((r) => !r.in && F.at(r.a.k) < mine).length + run.filter((r) => r.in).length;
        for (const r of run) {
          const a = r.a;
          if (r.sat || a.held) continue;
          if (r.idle > 0) { r.idle -= dt; M.stop(a, dt); continue; }
          if (!r.in) {
            const d = F.at(a.k), lead = mine - d;                     // (> 0: he is ahead)
            let v = r.v * (lead > 26 ? 0.8 : lead > 9 ? 0.92 : lead < -30 ? 1.13 : lead < -10 ? 1.05 : 1);
            if (r.boss && q === 2) v = lead > 5 ? 6.55 : lead < -4 ? 7.7 : 7.2;
            v *= ease;
            if (dean && Math.hypot(a.x - dean.x, a.z - dean.z) < 10) v = Math.min(v, 3.9);
            M.descend(a, dt, F, v, a.lane);
            if (d < 26 && a.y < 1.4) r.in = true;
          } else {
            if (r.seat >= 0 && (seats[r.seat].by || seats[r.seat].me)) { r.seat = -1; M.forget(a); }
            if (r.seat < 0) {
              let best = -1, bd = Infinity;
              seats.forEach((o, i) => { if (o.by || o.me) return; const c = run.filter((w) => w.seat === i).length, d = Math.hypot(o.s.p.x - a.x, o.s.p.z - a.z) + c * 7 + rnd(0, 2); if (d < bd) { bd = d; best = i; } });
              if (best < 0) { M.stop(a, dt); if (a.pose !== 'caught') { a.pose = 'caught'; if (Math.random() < 0.5) g.say(a, pick(['没位置了……', '又没抢到', '我站着吃！', '就差一步']), 2); } continue; }
              r.seat = best; M.go(a, seats[best].s.p.x, 0.6, seats[best].s.p.z);
            }
            const o = seats[r.seat], d = Math.hypot(o.s.p.x - a.x, o.s.p.z - a.z);
            if (!a.way && !a.asked && d > 1.1) M.go(a, o.s.p.x, 0.6, o.s.p.z);
            if (d > 0.95) { if (a.way) M.follow(a, dt, r.boss && q === 2 ? 4.7 : 4.9); else M.step(a, dt, o.s.p.x - a.x, o.s.p.z - a.z, 3); if (a.speed < 0.6 && !a.asked && (a.t += dt) > 1.6) { a.t = 0; M.forget(a); r.seat = -1; } }
            else { o.by = r; r.sat = true; a.x = o.s.p.x; a.z = o.s.p.z; a.y = o.s.p.y - 0.03; a.turn = a.yaw = o.s.facing; a.speed = 0; a.pose = 'sit'; show(); g.sfx.at('sit', a.x, a.y, a.z, 1, 40); if (Math.random() < 0.35) g.say(a, pick(['有座！', '坐下了坐下了', '呼……', '今天有鸡腿']), 1.6); }
          }
        }
        M.apart(run.map((r) => r.a), dt, 0.5);
        if (dean) {
          M.stop(dean, dt); const d = g.near(dean); dean.look2 = d < 22 ? g.pos : null; dean.turn = Math.atan2(dean.x - g.pos.x, dean.z - g.pos.z);
          g.ui.mark(1, d < 60 ? { x: dean.x, y: dean.y + 2.3, z: dean.z } : null, d < 16 ? '主任：走过去' : '主任', 'r', false);
          if (d < 11 && g.f.run && Math.hypot(g.f.moveX, g.f.moveY) > 0.2 && pen <= 0 && warned <= 0 && g.sees(dean)) { pen = 3; warned = 7; g.sfx.play('whistle', 0.7); g.say(dean, '那个同学！不许跑！', 3); g.ui.big('罚站 3 秒', 'r s', 1500); g.quake(0.06); }
        }
        if (pen > 0) { pen -= dt; g.f.moveX = g.f.moveY = 0; g.dash = 0; g.player.vel.set(0, g.player.vel.y, 0); }
        // ---- one's own seat
        const free = seats.filter((o) => !o.by && !o.me).length;
        if (my < 0) {
          let best = -1, bd = 1.35; seats.forEach((o, i) => { if (o.by) return; const d = Math.hypot(o.s.p.x - g.pos.x, o.s.p.z - g.pos.z); if (d < bd && Math.abs(g.pos.y - 0.6) < 0.6) { bd = d; best = i; } });
          if (best >= 0) { g.act = { text: '坐下！', short: '坐下', fn: () => {} }; if (g.f.use) { g.f.use = false; g.act = null; my = best; seats[best].me = true; g.player.sit(seats[best].s); show(); g.sfx.play('sit', 1); g.sfx.play('coin', 0.7); } }
        }
        const rank = Math.min(R.n + 1, ahead + 1);
        clk += dt; if (mine < 45 && free <= 3 && clk > 0.45) { clk = 0; g.sfx.play('heart', 0.6); }
        g.tense = free <= 3 ? 1 : 0.5;
        g.ui.num2(my >= 0 ? null : `<small>第</small> <em>${rank}</em><small>名　空位</small> <em${free <= 3 ? ' class="bad"' : ''}>${free}</em>`);
        g.ui.bar(1 - mine / D0);
        if (!six.sat) g.ui.mark(0, { x: six.a.x, y: six.a.y + 2.2, z: six.a.z }, '干饭王', 'r', false); else g.ui.mark(0, null);
        if (mine > 30) { const e = seats.find((o) => !o.by); if (e) g.ui.mark(2, { x: -140, y: 4, z: -84 }, '餐厅'); } else { g.ui.mark(2, null); if (R.seats === 1 && !seats[0].by) g.ui.mark(2, { x: seats[0].s.p.x, y: 2.6, z: seats[0].s.p.z }, '最后一座'); }
        if (my >= 0 || free === 0) break;
        yield;
      }
      g.skills.clear(); g.canWhistle = false; g.ui.whistleBtn(false); g.ui.unmark(); g.ui.num2(null); g.ui.bar(null); g.tense = 0;
      for (const r of run) r.a.held = false;
      total += t;
      if (my < 0) { g.from = q; g.sfx.play('wrong', 0.8); g.ui.big('座位没了', 'r', 1500); for (let i = 0; i < 1.6; i += g.dt) { for (const r of run) M.stop(r.a, g.dt); yield; } return { win: false, stars: 0, lines: [['倒在了', `第 ${q + 1} 场`]], note: '今天只能站着吃了' }; }
      const place = seats.filter((o) => o.by).length + 1;
      if (place > R.seats * 0.7 && R.seats > 1) stars = Math.max(1, stars - 1);
      g.ui.big(q === 2 ? '最后一座！' : '抢到了！', 'g', 1500, q === 2 ? '' : `第 ${place} 个坐下`); g.sfx.play('cheer', 0.5);
      for (let i = 0; i < 2.2; i += g.dt) { g.f.moveX = g.f.moveY = 0; for (const r of run) if (!r.sat) { M.stop(r.a, g.dt); r.a.look2 = g.pos; } yield; }
      if (q === 2) {
        const p = g.pos, k = M.cell(p.x - Math.sin(seats[my].s.facing) * 1.3, 0.6, p.z - Math.cos(seats[my].s.facing) * 1.3, 2);
        yield* g.black(() => { g.player.stand(); g.put(p.x, p.z, 0.6, seats[my].s.facing); if (k >= 0) M.put(six.a, g.nav.x(k) + 0.6, 0.6, -g.nav.y(k)); else M.put(six.a, p.x + 1, 0.6, p.z + 1); six.a.pose = 'stand'; six.a.look2 = null; });
        g.sfx.music('none');
        yield* g.talk([['干饭王', '最后一份糖醋里脊……'], ['干饭王', '六年了，第一次有人比我先坐下。']]);
        pic = yield* caught(g, six.a, TEXT.lunch.caught);
      } else if (g.player.seat) yield* g.black(() => g.player.stand());
    }
  } finally { beams.removeFromParent(); beams.dispose(); geo.dispose(); mat.dispose(); }
  g.from = 0;
  return { win: true, stars, lines: [['三场共', `${Math.round(total)} 秒`]], note: '', best: total, photo: pic };
}
