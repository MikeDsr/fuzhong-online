import { AMMO, COAT, HAT, LEVELS, RULES, SPOTS, THROWS, WEAPONS, ZONE, leftAt, type Skill, type ThrowId, type WeaponId } from './data';
import type { Way } from './nav';
import { CROUCH, EYE, pick, rnd, wrap, type Fighter, type Item, type Sim } from './sim';

/**
 * The others: where they jump, what they search, when they notice somebody, how they shoot. They see only what could be seen (rays,
 * chalk dust, a field of view) and hear steps and shots; they need a moment to react and their aim settles while they hold on
 * a target (data.ts LEVELS). Three kinds: 冲 goes for whoever it notices, 稳 waits and holds, 逛 searches and wanders.
 * In teams of two one goes with the other (the player's own always with the player): lands beside them, searches and fights near by, comes
 * to dry them off when they are down.
 * Everything that takes long (ways, rays) has a budget per frame, so twenty of them cost the same every frame.
 */
type Kind = 'rush' | 'hold' | 'roam';
interface Mind {
  f: Fighter; kind: Kind; L: Skill;
  jumpAt: number; tx: number; tz: number;          // where it leaves the plane, where to
  way: Way | null; leg: number; goal: number; asked: number; waitWay: boolean; from: number;
  cell: number;
  foe: number; seen: number; seenFor: number; lost: number;   // whom, last seen when, for how long now, looking for them since
  fx: number; fy: number; fz: number;               // where last seen
  react: number;
  ey: number; ep: number; gy: number; gp: number;   // aim error now, and where it drifts to
  drift: number;
  burst: number; pause: number; crouchT: number;
  think: number; look: number; lookYaw: number;
  want: Item | null; wantT: number; bans: Set<number>;
  spot: number; stay: number;                      // which place it searches, how long still
  strafe: number; strafeT: number; hide: number;    // side it steps to; until when it keeps out of sight
  stuck: number; px: number; pz: number;
  doorT: number; heard: number;
  duel: number; enough: number; truce: number;      // how long it fights another bot, when it has enough of it; until when it lets them be
  spotT: number;                                    // told the player last about somebody
  go: boolean;                                      // on its way into the circle, whoever is about
}
const FAVOUR: Record<WeaponId, number> = { pistol: 0, smg: 3, ar: 5, shotgun: 2.5, dmr: 4, sniper: 3.6 };

export class Bots {
  minds: Mind[] = [];
  private queue: Mind[] = [];
  private job: { m: Mind; it: Generator<void, Way | null>; b: number } | null = null;
  private rays = 0;
  private turn = 0;
  /** How far they notice each other just now (factor), after how many are left (data.ts LEFT) and how many are at it already. */
  private heat = 1;

  constructor(private sim: Sim) {
    for (const f of sim.fighters) if (f.bot) this.minds.push(this.mind(f));
    this.plan();
  }
  private mind(f: Fighter): Mind {
    const r = Math.random();
    return { f, L: this.skill(f), kind: r < 0.35 ? 'rush' : r < 0.6 ? 'hold' : 'roam', jumpAt: 0, tx: 0, tz: 0, way: null, leg: 0, goal: -1, asked: -9, waitWay: false, from: -1, cell: -1,
      foe: -1, seen: -99, seenFor: 0, lost: 0, fx: 0, fy: 0, fz: 0, react: 0, ey: 0, ep: 0, gy: 0, gp: 0, drift: 0, burst: 0, pause: 0, crouchT: 0,
      think: Math.random() * 0.3, look: 0, lookYaw: 0, want: null, wantT: 0, bans: new Set(), spot: -1, stay: 0, strafe: 0, strafeT: 0, hide: 0,
      stuck: 0, px: 0, pz: 0, doorT: 0, heard: -99, duel: 0, enough: rnd(12, 20), truce: rnd(60, 130), spotT: -99, go: false };
  }

  /** Nobody is quite like the next one: some are better than the level says, some worse. The one who goes with the player knows how it is done. */
  private skill(f: Fighter): Skill {
    const b = this.boss(f);
    if (b && !b.bot) return { ...LEVELS.normal, see: 75, crowd: 9 };
    const L = LEVELS[this.sim.level], k = Math.exp(rnd(-0.35, 0.35));
    return { ...L, react: [L.react[0] * k, L.react[1] * k], err0: L.err0 * k, err1: L.err1 * k, settle: L.settle / k };
  }

  /** Everyone picks a place to land. */
  private plan() {
    const p = this.sim.plane, total = SPOTS.reduce((a, s) => a + s.pull, 0);
    for (const m of this.minds) {
      const b0 = this.boss(m.f);
      if (b0) {                                                                // beside the one it goes with
        const o = this.minds.find((q) => q.f === b0);
        m.spot = o?.spot ?? 0; m.stay = 1e9; m.jumpAt = o ? o.jumpAt : Infinity;
        if (o) { const c = this.sim.nav.ground(o.tx + rnd(-4, 4), -o.tz + rnd(-4, 4), 8); m.tx = c < 0 ? o.tx + 1 : this.sim.nav.x(c); m.tz = c < 0 ? o.tz + 1 : -this.sim.nav.y(c); }
        continue;
      }
      let r = Math.random() * total, i = 0;
      while (i < SPOTS.length - 1 && (r -= SPOTS[i].pull) > 0) i++;
      m.spot = i;
      const b = SPOTS[i].box;
      let k = -1;
      for (let n = 0, gap = 20; n < 60; n++, gap *= 0.96) {                   // not on each other's heads
        const c = this.sim.nav.ground(rnd(b[0] - 5, b[2] + 5), rnd(b[1] - 5, b[3] + 5), 4);
        if (c < 0) continue;
        const x = this.sim.nav.x(c), z = -this.sim.nav.y(c);
        if (this.minds.every((o) => o === m || !o.tx || Math.hypot(o.tx - x, o.tz - z) > gap)) { k = c; break; }
      }
      if (k < 0) k = this.sim.nav.ground(-20, 60, 20);
      m.tx = this.sim.nav.x(k) + rnd(-0.2, 0.2); m.tz = -this.sim.nav.y(k) + rnd(-0.2, 0.2);
      const s = (m.tx - p.x0) * p.dx + (m.tz - p.z0) * p.dz;
      m.jumpAt = Math.max(rnd(38, 62), Math.min(p.len - 25, s - rnd(15, 60)));
      m.stay = rnd(30, 70);
    }
  }

  /** Whom it goes with: the player, or the first of the two; null: its own master. */
  private boss(f: Fighter): Fighter | null {
    const o = this.sim.size > 1 ? this.sim.mate(f) : null;
    return o && (!o.bot || o.id < f.id) ? o : null;
  }

  update(dt: number, ms: number) {
    this.rays = 9;
    this.ways(ms);
    this.warm();
    const n = this.minds.length;
    this.turn = (this.turn + 1) % n;
    for (let i = 0; i < n; i++) {                    // (a different one first each frame: they share the rays)
      const m = this.minds[(i + this.turn) % n];
      if (m.f.state === 'out') continue;
      if (m.f.state === 'down') { this.down(m, dt); continue; }
      if (m.f.state !== 'ground') { this.air(m, dt); continue; }
      this.mindful(m, dt);
    }
  }

  private warm() {
    const s = this.sim;
    let busy = 0;
    for (const m of this.minds) if (m.foe >= 0 && m.f.state === 'ground' && s.fighters[m.foe].bot) busy++;
    this.heat = Math.max(0.02, Math.min(1.3, 0.3 * Math.exp((s.alive - busy * 0.5 - leftAt(s.time)) * 0.9)));
  }

  // ---------------------------------------------------------------- down from the plane
  private air(m: Mind, dt: number) {
    const f = m.f, s = this.sim;
    const b = this.boss(f);
    if (b && !b.bot) {                                                         // with the player, wherever that is
      if (f.state === 'plane') { if (b.state !== 'plane' || !s.plane.on) { m.jumpAt = Math.min(m.jumpAt, s.time + 0.5); if (s.time >= m.jumpAt) { s.jump(f); f.x += 3; } } return; }
      const a = b.id * 2.4 + 1; m.tx = b.x + Math.cos(a) * 3; m.tz = b.z + Math.sin(a) * 3;
      const ex = m.tx - f.x, ez = m.tz - f.z, l = Math.hypot(ex, ez), q = Math.min(1, l / 5), high = f.y - b.y;
      f.yaw += wrap(b.yaw - f.yaw) * Math.min(1, dt * 3);
      s.fall(f, dt, l > 0.3 ? ex / l * q : 0, l > 0.3 ? ez / l * q : 0, high > 3 ? 1 : high > 0 ? 0.4 : 0);
      this.touchdown(m);
      return;
    }
    if (f.state === 'plane') { if (s.plane.s >= m.jumpAt || !s.plane.on) s.jump(f); return; }
    const dx = m.tx - f.x, dz = m.tz - f.z, d = Math.hypot(dx, dz), h = f.y;
    const k = Math.min(1, d / 6);
    if (d > 0.01) f.yaw += wrap(Math.atan2(-dx, -dz) - f.yaw) * Math.min(1, dt * 3);
    s.fall(f, dt, d > 0.2 ? dx / d * k : 0, d > 0.2 ? dz / d * k : 0, d < h * 0.45 ? 0.9 : 0);
    this.touchdown(m);
  }
  private touchdown(m: Mind) {
    const f = m.f, s = this.sim;
    if (f.state === 'ground') {
      m.cell = s.nav.at(f.x, -f.z, f.y, 5);
      if (m.cell < 0) {                              // on a roof or in a tree: at the nearest ground instead
        m.cell = s.nav.ground(f.x, -f.z, 25);
        if (m.cell < 0) m.cell = s.nav.ground(-20, 60, 20);
        f.x = s.nav.x(m.cell); f.z = -s.nav.y(m.cell); f.y = s.nav.h(m.cell);
      }
    }
  }

  // ---------------------------------------------------------------- ways: one search at a time, a few ms a frame
  private ask(m: Mind, cell: number) {
    if (cell < 0 || m.cell < 0) return;
    m.goal = cell; m.asked = this.sim.time;
    if (!m.waitWay) { m.waitWay = true; this.queue.push(m); }
  }
  private ways(ms: number) {
    const t = performance.now();
    do {
      if (!this.job) {
        const m = this.queue.shift();
        if (!m) return;
        if (m.f.state !== 'ground' || m.goal < 0) { m.waitWay = false; continue; }
        m.from = m.cell;
        this.job = { m, it: this.sim.nav.find(m.cell, m.goal), b: m.goal };
      }
      const r = this.job.it.next();
      if (!r.done) continue;
      const { m, b } = this.job;
      this.job = null;
      m.waitWay = false;
      if (b !== m.goal) { m.waitWay = true; this.queue.push(m); continue; }     // changed its mind meanwhile
      m.way = r.value; m.leg = 1;
      if (!r.value && m.want) { m.bans.add(m.want.id); m.want = null; }
    } while (performance.now() - t < ms);
  }
  private halt(m: Mind) { m.way = null; m.goal = -1; }

  /** Along the way at this speed; false: arrived (or none). */
  private walk(m: Mind, dt: number, v: number): boolean {
    const f = m.f, w = m.way;
    if (!w || m.leg >= w.n) { f.speed = 0; if (w) { m.way = null; } return false; }
    let left = v * dt, x = f.x, y = -f.z;
    while (left > 1e-4 && m.leg < w.n) {
      const dx = w.x[m.leg] - x, dy = w.y[m.leg] - y, d = Math.hypot(dx, dy);
      if (d <= left) { x = w.x[m.leg]; y = w.y[m.leg]; left -= d; m.leg++; continue; }
      f.mx = dx / d; f.mz = -dy / d;
      x += dx / d * left; y += dy / d * left; left = 0;
    }
    this.place(m, x, y, dt, w.h[Math.min(m.leg, w.n - 1)]);
    f.speed = v;
    // a shut door ahead
    if ((m.doorT -= dt) < 0) { m.doorT = 0.2; this.sim.door(f.x + f.mx * 0.7, f.y, f.z + f.mz * 0.7); }
    return true;
  }
  private place(m: Mind, x: number, y: number, dt: number, hint: number) {
    const s = this.sim, f = m.f;
    let k = s.nav.line(m.cell, f.x, -f.z, x, y);
    if (k < 0) k = s.nav.at(x, y, Math.abs(hint - f.y) < 2 ? hint : f.y, 1.2);
    if (k >= 0) m.cell = k;
    f.x = x; f.z = -y;
    const h = s.nav.indoor(m.cell) ? s.nav.h(m.cell) : s.nav.nav.height(x, y);
    f.y += Math.abs(h - f.y) > 2.5 ? h - f.y : (h - f.y) * Math.min(1, dt * 14);
  }
  /** A step to the side (or away) if there is room. */
  private shift(m: Mind, dt: number, dx: number, dz: number, v: number) {
    const f = m.f, x = f.x + dx * v * dt, y = -(f.z + dz * v * dt);
    const probe = this.sim.nav.line(m.cell, f.x, -f.z, f.x + dx * 0.5, -(f.z + dz * 0.5));
    if (probe < 0) { f.speed = 0; return false; }
    f.mx = dx; f.mz = dz; f.speed = v;
    this.place(m, x, y, dt, f.y);
    return true;
  }

  // ---------------------------------------------------------------- senses
  private canSee(m: Mind, o: Fighter): boolean {
    const f = m.f, s = this.sim;
    this.rays--;
    const y0 = f.y + EYE - f.crouch * CROUCH, y1 = o.y + 1.35 - o.crouch * CROUCH;
    return !s.hidden(f.x, y0, f.z, o.x, y1, o.z) && s.cast.clear(f.x, y0, f.z, o.x, y1, o.z);
  }
  private sense(m: Mind) {
    const f = m.f, s = this.sim, L = m.L;
    // first the one it has
    const cur = m.foe >= 0 ? s.fighters[m.foe] : null;
    if (cur) {
      if (cur.state === 'out' || (cur.state === 'down' && s.fighters.some((o) => o.team === cur.team && o !== cur && o.state === 'ground' && Math.hypot(o.x - f.x, o.z - f.z) < 35) && Math.random() < 0.3)) { m.foe = -1; m.seenFor = 0; } else if (this.rays > 0) {
        const d = Math.hypot(cur.x - f.x, cur.z - f.z);
        if (d < L.see * 1.3 && this.canSee(m, cur)) { this.spot(m, cur); if (d < 30) return; }
      }
    }
    let best: Fighter | null = null, bd = Infinity;
    for (const o of s.fighters) {
      if (o === f || o === cur || o.team === f.team || o.state === 'out' || o.state === 'plane' || o.state === 'dive') continue;
      const shotMe = f.hurtBy === o.id && s.time - f.hitT < 2.5;
      const dx = o.x - f.x, dz = o.z - f.z, d = Math.hypot(dx, dz);
      const loud = s.time - o.shotT < 0.6;
      let reach = L.see * (o.crouch > 0.5 && !loud ? 0.55 : 1) * (loud ? 1.35 : 1);
      // (each other as far as the match can bear; the player later while everybody still searches for something to hold)
      if (o.bot) { if (f.bot) reach = Math.max(1.5 + 10 * Math.min(1, this.heat * 1.5), reach * this.heat); } else reach *= s.time < 90 ? 0.35 : s.time < 190 ? 0.55 : s.time < 375 ? 0.8 : 1;
      if (d > reach || Math.abs(o.y - f.y) > 25) continue;
      const off = Math.abs(wrap(Math.atan2(-dx, -dz) - f.yaw));
      if (!shotMe && s.time < m.truce && (o.bot || d > 3)) continue;
      if (f.bot && !o.bot && !shotMe && d > 14 && this.minds.filter((q) => q !== m && q.foe === o.id && q.f.state === 'ground').length >= L.crowd) continue;      // (not all of them at the same person)
      if (off > 1.0 && !shotMe && !(d < 9 && o.speed > 5) && !(loud && d < 35) && d > 3) continue;
      const v = d * (shotMe ? 0.4 : 1) * (1 + off * 0.3) * (o.state === 'down' ? 3 : 1);
      if (v < bd) { bd = v; best = o; }
    }
    if (best && this.rays > 0 && (m.foe < 0 || s.time - m.seen > 0.8 || bd < Math.hypot(m.fx - f.x, m.fz - f.z) * 0.6) && this.canSee(m, best)) {
      if (m.foe !== best.id) { m.foe = best.id; m.seenFor = 0; m.react = rnd(L.react[0], L.react[1]) * (bd < 8 ? 0.7 : 1); m.ey = rnd(-1, 1) * L.err0 * 1.6; m.ep = rnd(-0.6, 0.6) * L.err0; m.burst = 0; }
      this.spot(m, best);
    }
  }
  /** The one who goes with the player says so when it sees somebody. */
  private tell(m: Mind, o: Fighter) {
    const s = this.sim, b = s.size > 1 ? s.mate(m.f) : null;
    if (b && !b.bot && s.time - m.spotT > 9) { m.spotT = s.time; s.emit({ t: 'spot', f: m.f, foe: o }); }
  }
  private spot(m: Mind, o: Fighter) { if (m.foe !== o.id || this.sim.time - m.seen > 6) this.tell(m, o); m.foe = o.id; m.seen = this.sim.time; m.fx = o.x; m.fy = o.y; m.fz = o.z; m.lost = 0; }
  /** A shot or running steps close by: worth a look (called by battle.ts through the events). */
  hear(x: number, y: number, z: number, by: number, reach: number) {
    for (const m of this.minds) {
      const f = m.f;
      if (f.id === by || f.state !== 'ground' || m.foe >= 0 || this.sim.fighters[by]?.team === f.team) continue;
      const d = Math.hypot(x - f.x, z - f.z);
      if (d > reach || Math.abs(y - f.y) > 9 || this.sim.time - m.heard < 3) continue;
      m.heard = this.sim.time;
      m.look = 1.4; m.lookYaw = Math.atan2(-(x - f.x), -(z - f.z)) + rnd(-0.2, 0.2);
      if (m.kind === 'rush' && d < 60 && this.heat > 0.25 && !this.boss(f) && this.geared(f) && Math.random() < 0.5) { m.want = null; this.ask(m, this.sim.nav.at(x + rnd(-4, 4), -z + rnd(-4, 4), y, 5)); m.stay = Math.max(m.stay, 12); }
    }
  }
  private geared(f: Fighter) { const g = f.guns[0] ?? f.guns[1]; return !!g && g.mag + f.ammo[WEAPONS[g.id].ammo] > 25; }

  // ---------------------------------------------------------------- what to do
  private mindful(m: Mind, dt: number) {
    const f = m.f, s = this.sim;
    m.think -= dt; m.look -= dt; m.pause -= dt; m.strafeT -= dt; m.stay -= dt;
    if (m.think <= 0) {
      m.think = 0.16 + Math.random() * 0.12;
      this.sense(m);
      // the circle comes first: no duel is worth standing in the rain for, but for somebody right in the way (and at the very end)
      m.go = s.next.r > 12 && this.late(m) && !(m.foe >= 0 && Math.hypot(m.fx - f.x, m.fz - f.z) < 9);
      if (m.go) m.foe = -1;
      if (m.foe < 0 || s.time - m.seen > 3) this.decide(m);
      this.arm(m);
    }
    const inSight = m.foe >= 0 && s.time - m.seen < 0.45;
    if (inSight) {
      m.seenFor += dt;
      // two of them that get nowhere let go of each other after a while and move on (never of the player, and not among the last)
      if (s.fighters[m.foe].bot && s.alive > 4 && (m.duel += dt) > m.enough && s.time - Math.max(f.hitT, s.fighters[m.foe].hitT) > 4) { m.duel = 0; m.enough = rnd(12, 20); m.truce = s.time + rnd(8, 16); m.foe = -1; m.seenFor = 0; m.stay = 0; f.aiming = f.crouched = false; this.wander(m); return; }
      this.fight(m, dt); return;
    }
    m.duel = Math.max(0, m.duel - dt * 0.3);
    m.seenFor = Math.max(0, m.seenFor - dt * 0.7);
    f.aiming = false;
    if (m.foe >= 0 && s.time - m.seen < (m.kind === 'rush' ? 9 : 5)) { this.hunt(m, dt); return; }
    if (m.foe >= 0) { m.foe = -1; m.seenFor = 0; f.crouched = false; }
    this.calm(m, dt);
  }

  /** The right weapon in the hand for the distance; loads when it is quiet. */
  private arm(m: Mind) {
    const f = m.f, s = this.sim;
    if (f.reload > 0 || f.throwing > 0) return;
    const d = m.foe >= 0 ? Math.hypot(m.fx - f.x, m.fz - f.z) : 25;
    let best = f.cur, bv = -1;
    f.guns.forEach((g, i) => {
      if (!g) return;
      const w = WEAPONS[g.id], water = g.mag + f.ammo[w.ammo];
      let v = FAVOUR[g.id] + 1;
      if (w.id === 'shotgun') v = d < 12 ? 8 : 0.6; else if (w.id === 'sniper') v = d > 35 ? 7 : 1.2; else if (w.id === 'dmr') v = d > 30 ? 6.5 : 2.4; else if (w.id === 'smg') v = d < 22 ? 6 : 2.6;
      if (water <= 0) v = 0; else if (g.mag <= 0 && m.foe >= 0) v *= 0.55;
      if (i === f.cur) v *= 1.3;
      if (v > bv) { bv = v; best = i; }
    });
    if (best !== f.cur) s.swap(f, best);
    const g = s.gun(f);
    if (!g) return;
    const w = WEAPONS[g.id], quiet = m.foe < 0 || s.time - m.seen > 1.2;
    if (g.mag === 0 || (quiet && g.mag < w.mag * 0.6)) s.reload(f);
  }

  /** Time to go into the circle: it is about to close, or one is outside already. */
  private late(m: Mind) {
    const f = m.f, s = this.sim, z = s.next, S = ZONE.steps[Math.min(ZONE.steps.length - 1, Math.max(0, s.step + (s.moving ? 0 : 1)))];
    const b = this.boss(f);
    if (b && !b.bot && b.state !== 'out' && f.hp > 30) return false;           // (where the player goes, it goes)
    const out = Math.hypot(f.x - z.x, f.z - z.z) - z.r * 0.82, toMove = S.move - s.time;
    const gone = Math.hypot(f.x - s.zone.x, f.z - s.zone.z) > s.zone.r - 3;
    return out > 0 && (toMove < out / RULES.run + 14 || gone) && z.r < ZONE.first;
  }
  private decide(m: Mind) {
    const f = m.f, s = this.sim, nav = s.nav, z = s.next;
    if (f.help >= 0) return;
    if (this.rescue(m)) return;
    // into the circle, in good time
    if (this.late(m)) {
      const g = m.goal >= 0 && (m.way || m.waitWay) ? Math.hypot(nav.x(m.goal) - z.x, -nav.y(m.goal) - z.z) : Infinity;
      if (g > z.r * 0.9) {
        const c = this.inside(z.x, z.z, z.r * 0.75, f);
        if (c >= 0) { m.want = null; this.ask(m, c); m.stay = rnd(10, 25); }
      }
      m.hide = 0;
      return;
    }
    // dry off
    if (!f.heal && s.time - f.hitT > 2.5) {
      const h = s.bestHeal(f);
      if (h && (h !== 'tea' || f.energy < 25)) { s.use(f, h); if (f.heal) { this.halt(m); m.want = null; return; } }
    }
    if (f.heal) return;
    if (m.want && !s.items.includes(m.want)) m.want = null;
    if (this.follow(m)) return;
    if (m.want && s.time - m.wantT > 14) { m.bans.add(m.want.id); m.want = null; this.halt(m); }
    if (m.want || (m.way && !m.want && m.stay > 0 && this.geared(f))) return;
    // something worth having near by
    if (!this.near(m) && !m.waitWay && !m.way) this.wander(m);
  }
  /** The other one lies there: go and dry them off, unless somebody is in the way. */
  private rescue(m: Mind) {
    const f = m.f, s = this.sim, o = s.size > 1 ? s.mate(f) : null;
    if (!o || o.state !== 'down') return false;
    const d = Math.hypot(o.x - f.x, o.z - f.z);
    if (d > (o.bot ? 45 : 140)) return false;
    m.want = null; m.hide = 0;
    if (d < RULES.helpReach * 0.8 && Math.abs(o.y - f.y) < 1.3) { this.halt(m); f.speed = 0; f.crouched = true; f.heal = null; s.help(f, o); return true; }
    const g = m.goal >= 0 && (m.way || m.waitWay) ? Math.hypot(s.nav.x(m.goal) - o.x, -s.nav.y(m.goal) - o.z) : Infinity;
    if (g > 1.5) this.ask(m, s.nav.at(o.x, -o.z, o.y, 3));
    return true;
  }
  /** Not too far from the one it goes with. */
  private follow(m: Mind) {
    const f = m.f, s = this.sim, o = this.boss(f);
    if (!o || o.state === 'plane' || o.state === 'dive' || o.state === 'glide') return false;
    const d = Math.hypot(o.x - f.x, o.z - f.z) + Math.abs(o.y - f.y) * 2;
    if (d < (o.bot ? 16 : m.want ? 17 : 11)) return false;
    m.want = null;
    const g = m.goal >= 0 && (m.way || m.waitWay) ? Math.hypot(s.nav.x(m.goal) - o.x, -s.nav.y(m.goal) - o.z) : Infinity;
    if (g > 8) { const c = s.nav.at(o.x + rnd(-3, 3), -o.z + rnd(-3, 3), o.y, 4); this.ask(m, c >= 0 ? c : s.nav.ground(o.x, -o.z, 14)); }
    return true;
  }
  /** Soaked, and the other one still about: on hands and knees out of the way. */
  private down(m: Mind, dt: number) {
    const f = m.f;
    this.halt(m); m.foe = -1; m.want = null;
    if (m.strafeT <= 0) { m.strafeT = rnd(1.5, 4); m.strafe = Math.random() < 0.6 ? rnd(-3.14, 3.14) : 9; }
    m.strafeT -= dt;
    if (this.sim.fighters.some((o) => o.help === f.id) || m.strafe === 9) { f.speed = 0; return; }
    f.yaw += wrap(m.strafe - f.yaw) * Math.min(1, dt * 2); f.body = f.yaw;
    if (!this.shift(m, dt, -Math.sin(f.yaw), -Math.cos(f.yaw), RULES.crawl)) m.strafeT = 0;
  }
  private near(m: Mind) {
    const f = m.f, s = this.sim, far = this.geared(f) ? 16 : 42, b = this.boss(f);
    let best: Item | null = null, bv = 0.02;
    for (const i of s.items) {
      const dx = i.x - f.x, dz = i.z - f.z;
      if (Math.abs(dx) > far || Math.abs(dz) > far) continue;
      const up = Math.abs(i.y - f.y);
      if (up > 9 || m.bans.has(i.id) || i.cell < 0) continue;
      if (b && Math.hypot(i.x - b.x, i.z - b.z) > (b.bot ? 22 : 15)) continue;                       // not away from the other one
      if (s.next.r < ZONE.first && Math.hypot(i.x - s.next.x, i.z - s.next.z) > s.next.r && s.time > 150) continue;
      let w = s.worth(f, i);
      if (w <= 0) { if (!i.key.startsWith('w:')) continue; w = this.better(f, i) ? 3 : 0; if (!w) continue; }
      const v = w / (4 + Math.hypot(dx, dz) + up * 5);
      if (v > bv && !(this.heat < 0.4 && this.alone(i.cell, f) < 9)) { bv = v; best = i; }
    }
    if (!best) return false;
    m.want = best; m.wantT = s.time;
    this.ask(m, best.cell);
    return true;
  }
  private better(f: Fighter, i: Item) {
    const id = i.key.slice(2) as WeaponId;
    if (f.guns[0]?.id === id || f.guns[1]?.id === id) return false;
    return FAVOUR[id] > Math.min(FAVOUR[f.guns[0]?.id ?? 'pistol'], FAVOUR[f.guns[1]?.id ?? 'pistol']) + 0.9;
  }
  /** How far the next one of another team is from a cell. */
  private alone(c: number, f: Fighter) {
    const s = this.sim, x = s.nav.x(c), z = -s.nav.y(c), y = s.nav.h(c);
    let d = 99;
    for (const o of s.fighters) if (o.team !== f.team && (o.state === 'ground' || o.state === 'glide')) d = Math.min(d, Math.hypot(o.x - x, o.z - z) + Math.abs(o.y - y) * 3);
    return d;
  }
  /** One of several places to go to: away from the others while enough of them are out already, else any. */
  private apart(f: Fighter, one: () => number) {
    let best = one();
    if (this.heat < 0.4) for (let n = 0, d = best < 0 ? -1 : this.alone(best, f); n < 5 && d < 40; n++) { const c = one(), q = c < 0 ? -1 : this.alone(c, f); if (q > d) { d = q; best = c; } }
    return best;
  }
  private wander(m: Mind) {
    const s = this.sim, nav = s.nav, f = m.f, z = s.next, o = this.boss(f);
    if (o) {                                                                    // about the other one, not in their way
      m.stay = 5;
      if (Math.random() < 0.45) { m.look = rnd(1.5, 3.5); m.lookYaw = Math.random() < 0.5 ? o.yaw + rnd(-0.6, 0.6) : rnd(-3.14, 3.14); m.think = rnd(0.8, 1.6); return; }
      const c = nav.at(o.x + rnd(-6, 6), -o.z + rnd(-6, 6), o.y, 2);
      if (c >= 0 && Math.hypot(nav.x(c) - o.x, -nav.y(c) - o.z) > 1.6) this.ask(m, c);
      return;
    }
    if (m.stay <= 0) {                                                     // on to another place
      m.stay = rnd(25, 60);
      this.ask(m, this.apart(f, () => {
        const c = z.r < ZONE.first ? this.inside(z.x, z.z, z.r * 0.8, f) : -1;
        if (c >= 0) return c;
        const sp = pick(SPOTS), b = sp.box;
        return sp.indoor !== undefined && Math.random() < 0.7 && nav.rooms[sp.indoor].length ? pick(nav.rooms[sp.indoor]) : nav.ground(rnd(b[0], b[2]), rnd(b[1], b[3]), 4);
      }));
      return;
    }
    if (m.kind === 'hold' && this.geared(f) && Math.random() < 0.7) { m.look = rnd(1.5, 4); m.lookYaw = rnd(-3.14, 3.14); f.crouched = Math.random() < 0.6; m.think = 1.2; return; }
    // about here: another room, another corner
    const b = nav.building(m.cell);
    for (let n = 0; n < 6; n++) {
      const a = rnd(0, 6.28), d = rnd(6, 26);
      const c = b >= 0 ? pick(nav.rooms[b]) : nav.ground(f.x + Math.cos(a) * d, -f.z + Math.sin(a) * d, 3);
      if (c < 0 || (b >= 0 && Math.hypot(nav.x(c) - f.x, -nav.y(c) - f.z) + Math.abs(nav.h(c) - f.y) * 4 > 34)) continue;
      if (z.r < ZONE.first && Math.hypot(nav.x(c) - z.x, -nav.y(c) - z.z) > z.r * 0.95) continue;
      if (this.heat < 0.4 && n < 4 && this.alone(c, f) < 14) continue;
      this.ask(m, c);
      return;
    }
  }
  /** A cell in a circle, rather one near by. */
  private inside(x: number, z: number, r: number, f: Fighter) {
    let best = -1, bd = Infinity;
    for (let n = 0; n < 8; n++) {
      const a = rnd(0, 6.28), d = Math.sqrt(Math.random()) * r, c = this.sim.nav.ground(x + Math.cos(a) * d, -(z + Math.sin(a) * d), 5);
      if (c < 0) continue;
      const q = Math.hypot(this.sim.nav.x(c) - f.x, -this.sim.nav.y(c) - f.z) * rnd(0.7, 1.3);
      if (q < bd) { bd = q; best = c; }
    }
    return best;
  }

  private calm(m: Mind, dt: number) {
    const f = m.f, s = this.sim;
    if (f.heal) { f.speed = 0; f.crouched = true; this.gaze(m, dt); return; }
    if (f.help >= 0) { const o = s.fighters[f.help]; f.speed = 0; f.crouched = true; f.yaw += wrap(Math.atan2(-(o.x - f.x), -(o.z - f.z)) - f.yaw) * Math.min(1, dt * 6); f.pitch = -0.5; return; }
    const b = this.boss(f), hurry = (b && (b.speed > 5 || Math.hypot(b.x - f.x, b.z - f.z) > 14)) || s.mate(f)?.state === 'down' || Math.hypot(f.x - s.zone.x, f.z - s.zone.z) > s.zone.r - 5;
    if (m.way) f.crouched = false;
    const v = (hurry || s.time < 170 || m.kind === 'rush' || !this.geared(f) ? RULES.run : RULES.walk + 0.6) * (f.energy > 30 ? 1.06 : 1);
    if (this.walk(m, dt, v)) {
      const y = Math.atan2(-f.mx, -f.mz);
      f.body = y;
      if (m.look > 0 && m.look < 1.4) this.gaze(m, dt); else { f.yaw += wrap(y - f.yaw) * Math.min(1, dt * 7); f.pitch *= 1 - Math.min(1, dt * 4); }
      return;
    }
    if (m.want) {
      const i = m.want;
      if (Math.hypot(i.x - f.x, i.z - f.z) < 1.6 && Math.abs(i.y - f.y) < 1.5) {
        s.take(f, i);
        for (const o of s.items.filter((q) => Math.hypot(q.x - f.x, q.z - f.z) < 1.8 && Math.abs(q.y - f.y) < 1.2)) if (s.worth(f, o) > 0) s.take(f, o);
        m.think = rnd(0.25, 0.6);
      } else if (!m.waitWay && s.time - m.asked > 1) m.bans.add(i.id);
      if (!m.waitWay) m.want = null;
    }
    this.gaze(m, dt);
  }
  private gaze(m: Mind, dt: number) {
    const f = m.f;
    if (m.look <= 0) { m.look = rnd(1.2, 3); m.lookYaw = f.yaw + rnd(-1.6, 1.6); }
    f.yaw += wrap(m.lookYaw - f.yaw) * Math.min(1, dt * 5);
    f.pitch *= 1 - Math.min(1, dt * 3);
  }

  /** Out of sight: throw something there, go and look, or wait for them with the gun up. */
  private hunt(m: Mind, dt: number) {
    const f = m.f, s = this.sim, d = Math.hypot(m.fx - f.x, m.fz - f.z), t = s.time - m.seen;
    f.heal = f.heal && t < 1 ? null : f.heal;
    const yaw = Math.atan2(-(m.fx - f.x), -(m.fz - f.z));
    if (f.hp < 45 && t > 1.6 && s.bestHeal(f) && !f.heal) { s.use(f, s.bestHeal(f)!); }
    if (f.heal) { f.speed = 0; f.crouched = true; f.yaw += wrap(yaw - f.yaw) * Math.min(1, dt * 5); return; }
    if (t > 0.7 && t < 2.5 && m.lost === 0) {
      m.lost = 1;
      if (f.throws.balloon && d > 7 && d < 24 && Math.random() < 0.55) { this.lob(m, 'balloon', d, yaw); return; }
      if (f.throws.chalk && f.hp < 40 && Math.random() < 0.7) { this.lob(m, 'chalk', Math.min(d, 5), yaw); return; }
      if (m.kind !== 'hold' && f.hp > 35) this.ask(m, s.nav.at(m.fx, -m.fz, m.fy, 4)); else this.halt(m);
    }
    f.crouched = m.kind === 'hold' && !m.way;
    if (!this.walk(m, dt, RULES.walk)) f.speed = 0;
    f.body = f.speed ? Math.atan2(-f.mx, -f.mz) : yaw;
    f.aiming = !m.way && d > 6;
    f.yaw += wrap(yaw - f.yaw) * Math.min(1, dt * 6);
    f.pitch += (Math.atan2(m.fy + 1.2 - f.y - EYE, d) - f.pitch) * Math.min(1, dt * 5);
  }
  private lob(m: Mind, id: ThrowId, d: number, yaw: number) {
    // at 45 degrees or lower: v^2 = g d / sin 2a
    const f = m.f, a = 0.62, v = Math.min(17, Math.sqrt(14 * Math.max(2, d) / Math.sin(2 * a))) * rnd(0.94, 1.05), y = yaw + rnd(-0.06, 0.06);
    f.yaw = yaw;
    this.sim.throw(f, id, f.x - Math.sin(yaw) * 0.4, f.y + 1.55, f.z - Math.cos(yaw) * 0.4, -Math.sin(y) * Math.cos(a) * v, Math.sin(a) * v, -Math.cos(y) * Math.cos(a) * v);
  }

  private fight(m: Mind, dt: number) {
    const f = m.f, s = this.sim, L = m.L, o = s.fighters[m.foe], g = s.gun(f);
    if (f.heal) f.heal = null;
    if (m.want) m.want = null;
    const dx = o.x - f.x, dz = o.z - f.z, d = Math.hypot(dx, dz) || 0.01, w = g ? WEAPONS[g.id] : WEAPONS.pistol;
    // the hand: the error drifts and shrinks while the target is held
    const steady = Math.exp(-m.seenFor * L.settle), move = 1 + Math.min(1.2, o.speed / 6) * 0.7 + f.speed / 6 * 0.4;
    const err = (L.err1 + (L.err0 - L.err1) * steady) * move * (d < 6 ? 1.8 : 1);
    if ((m.drift -= dt) < 0) { m.drift = rnd(0.12, 0.35); m.gy = rnd(-1, 1) * err * 1.5; m.gp = rnd(-1, 1) * err; }
    m.ey += (m.gy - m.ey) * Math.min(1, dt * 6); m.ep += (m.gp - m.ep) * Math.min(1, dt * 6);
    // where the water has to go: ahead of somebody running, a little up for the fall
    const lead = d / w.speed, tx = o.x + o.mx * (o.state === 'ground' ? o.speed : 1) * lead * 0.85, tz = o.z + o.mz * (o.state === 'ground' ? o.speed : 1) * lead * 0.85;
    const high = o.y + (d < 18 ? 1.25 : 1.15) - o.crouch * CROUCH + 0.5 * w.drop * lead * lead;
    const ey = f.y + EYE - 0.12 - f.crouch * CROUCH;
    const yaw = Math.atan2(-(tx - f.x), -(tz - f.z)) + m.ey, pitch = Math.atan2(high - ey, Math.hypot(tx - f.x, tz - f.z)) + m.ep;
    const turn = Math.min(1, dt * (d < 8 ? 9 : 13));
    f.yaw += wrap(yaw - f.yaw) * turn; f.pitch += (pitch - f.pitch) * turn;
    f.aiming = d > 9 && f.reload <= 0;

    // the feet: steps from side to side; closer with a short weapon, back or into cover when it goes badly
    if (m.strafeT < 0) { m.strafeT = rnd(0.5, 1.5); m.strafe = Math.random() < (m.kind === 'hold' ? 0.5 : 0.18) || d > 55 ? 0 : Math.random() < 0.5 ? -1 : 1; f.crouched = d > 12 && Math.random() < (m.kind === 'hold' ? 0.55 : 0.25); }
    const ux = dx / d, uz = dz / d, reach = w.id === 'shotgun' ? 7 : w.id === 'smg' || w.id === 'pistol' ? 14 : 1e9;
    const outside = Math.hypot(f.x - s.zone.x, f.z - s.zone.z) > s.zone.r;
    let mx = -uz * m.strafe, mz = ux * m.strafe;
    if (outside) { const zx = s.zone.x - f.x, zz = s.zone.z - f.z, l = Math.hypot(zx, zz) || 1; mx = zx / l; mz = zz / l; }
    else if (d > reach && (m.kind === 'rush' || w.id === 'shotgun')) { mx += ux; mz += uz; }
    else if ((f.hp < 35 || f.reload > 0) && d > 5) { mx -= ux * 0.8; mz -= uz * 0.8; }
    else if (d < 3) { mx -= ux; mz -= uz; }
    const l = Math.hypot(mx, mz);
    f.body = f.yaw;
    if (l > 0.1) { f.crouched = false; if (!this.shift(m, dt, mx / l, mz / l, RULES.walk * (f.aiming ? 0.62 : 0.95) * (outside ? 1.5 : 1))) m.strafeT = 0; } else f.speed = 0;
    if (m.way) this.halt(m);

    // the trigger
    if (!g || m.seenFor < m.react) return;
    if (g.mag === 0) { if (f.reload <= 0) { const other = f.guns.findIndex((q, i) => q && i !== f.cur && q.mag > 0); if (d < 14 && other >= 0) s.swap(f, other); else s.reload(f); } return; }
    const off = Math.abs(wrap(yaw - f.yaw)) + Math.abs(pitch - f.pitch);
    if (m.pause > 0 || off > 0.05 + 0.5 / d || d > w.far || (d > 12 && !w.auto && f.aiming && f.ads < 0.8)) return;
    if (d < THROWS.balloon.r && d > 3 && f.throws.balloon === 0 && w.id === 'sniper' && Math.random() < 0.02) s.swap(f, 2);
    const sy = Math.sin(f.yaw), cy = Math.cos(f.yaw), cp = Math.cos(f.pitch), sp = Math.sin(f.pitch);
    const fx = -sy * cp, fz = -cy * cp;
    const mzl = 0.35 + w.len * 0.55;
    // (not from inside the wall it leans on)
    if (s.fire(f, f.x + fx * mzl + cy * 0.12, ey + sp * mzl, f.z + fz * mzl - sy * 0.12, fx, sp, fz)) {
      m.ep += w.kick * 0.35;
      if (++m.burst >= (w.auto ? Math.round((d < 12 ? rnd(8, 16) : rnd(3, 7)) * L.burst + 1) : 1)) {
        m.burst = 0;
        m.pause = w.auto ? rnd(0.25, 0.75) * (d < 12 ? 0.5 : 1) / L.burst : w.id === 'sniper' || w.id === 'shotgun' ? rnd(0, 0.35) : rnd(0.05, 0.3) / L.burst;
      }
    }
  }
  /** Gear for a quick look at a match (tests). */
  static kit(f: Fighter) { return `${f.guns.map((g) => g?.id ?? '-').join('/')} ${COAT[f.coat].name}${HAT[f.hat].name} ${Object.keys(AMMO).map((a) => f.ammo[a as 'light']).join('/')}`; }
}
