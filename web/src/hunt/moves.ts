import type { World } from '../world';
import type { BattleNav } from '../battle/nav';
import { wrap, type Actor, type Way2 } from './people';

/**
 * How the people of 抓老六 get about: on the network of cells of 和平附中's bots (outdoors and through all buildings), no physics of their own.
 * Three ways: along a way looked for (go/follow), down a field of distances (Flow: one field serves any number of runners), or steered
 * straight (step). Everything long is cut into slices; `work` is called every frame with what it may spend.
 */
const NB = new Int32Array(12), NW = new Float32Array(12);
const now = () => performance.now();

/** Distances to one place over the whole network (or as far as `max` metres): built in slices, the last finished one is used meanwhile. */
export class Flow {
  private a: Float32Array; private b: Float32Array;
  private job: Generator<void, void> | null = null;
  private buckets: number[][] = [];
  ready = false; target = -1; private age = 1e9;
  constructor(private nav: BattleNav, readonly max = 500) { this.a = new Float32Array(nav.size).fill(Infinity); this.b = new Float32Array(nav.size).fill(Infinity); }
  at(k: number) { return k < 0 ? Infinity : this.a[k]; }
  private *build(to: number): Generator<void, void> {
    const d = this.b, B = this.buckets, W = 0.2, nav = this.nav;
    d.fill(Infinity); for (const l of B) l.length = 0;
    yield;
    const put = (k: number, v: number) => { const i = Math.floor(v / W); while (B.length <= i) B.push([]); B[i].push(k); };
    d[to] = 0; put(to, 0);
    let n = 0;
    for (let i = 0; i < B.length; i++) for (let q = 0; q < B[i].length; q++) {
      const k = B[i][q], v = d[k];
      if (Math.floor(v / W) !== i) continue;
      const m = nav.near(k, NB, NW), h = nav.h(k);
      for (let e = 0; e < m; e++) { const o = NB[e], c = v + NW[e] + Math.abs(nav.h(o) - h) * 1.2; if (c < d[o] - 1e-4 && c < this.max) { d[o] = c; put(o, c); } }
      if (++n % 400 === 0) yield;
    }
    this.b = this.a; this.a = d; this.target = to; this.ready = true;
  }
  /** Wants the field for cell `to`, anew every `every` seconds. */
  want(to: number, dt: number, every = 0.5) {
    this.age += dt;
    if (to < 0 || this.job || (this.ready && (to === this.target || this.age < every))) return;
    this.age = 0; this.job = this.build(to);
  }
  /** Goes on with it until the time is up. */
  work(until: number) { while (this.job && now() < until) if (this.job.next().done) this.job = null; }
  get busy() { return !!this.job; }
  /** All at once (behind a title card). */
  async all(to: number, breathe: () => Promise<void>) { this.job = this.build(to); while (this.job) { this.work(now() + 4); await breathe(); } }
  down(k: number) {
    const m = this.nav.near(k, NB, NW); let best = k, bd = this.a[k];
    for (let e = 0; e < m; e++) if (this.a[NB[e]] < bd) { bd = this.a[NB[e]]; best = NB[e]; }
    return best;
  }
}

interface Ask { a: Actor; to: number; job: Generator<void, Way2 | null> | null }

export class Moves {
  private asks: Ask[] = [];
  readonly flows: Flow[] = [];
  constructor(readonly nav: BattleNav, private world: World) {}
  flow(max?: number) { const f = new Flow(this.nav, max); this.flows.push(f); return f; }
  clear() { this.asks.length = 0; this.flows.length = 0; }

  /** What there is to work out, for at most `ms`. */
  work(ms: number) {
    const until = now() + ms;
    for (const f of this.flows) f.work(until);
    while (this.asks.length && now() < until) {
      const q = this.asks[0];
      q.job ??= this.nav.find(q.a.k, q.to);
      const r = q.job.next();
      if (!r.done) continue;
      this.asks.shift(); q.a.asked = false;
      q.a.way = r.value; q.a.leg = 1; q.a.n = r.value ? 0 : q.a.n + 1;
    }
  }

  /** The cell nearest to a place. (nav.at() takes the ground outside the wall when there is some within r, even if the floor inside is nearer:
   * who wanted a seat by the window ran round the building and stood in front of the wall.) */
  cell(x: number, y: number, z: number, r = 3) {
    const n = this.nav, k = n.at(x, -z, y, r);
    if (k < 0 || n.indoor(k) || r <= 1) return k;
    const q = n.at(x, -z, y, 1), far = (c: number) => Math.hypot(n.x(c) - x, n.y(c) + z);
    return q >= 0 && n.indoor(q) && Math.abs(n.h(q) - y) < 0.6 && far(q) < far(k) ? q : k;
  }
  put(a: Actor, x: number, y: number, z: number) {
    a.k = this.cell(x, y, z);
    if (a.k >= 0) { x = this.nav.x(a.k); z = -this.nav.y(a.k); y = this.nav.h(a.k); }
    a.x = a.gx = x; a.y = y; a.z = a.gz = z; a.way = null; a.asked = false; a.speed = 0;
    return a.k >= 0;
  }
  /** Asks for a way to a place (three's axes). */
  go(a: Actor, x: number, y: number, z: number) {
    if (a.asked) return;
    if (a.k < 0) a.k = this.cell(a.x, a.y, a.z);
    const to = this.cell(x, y, z, 6);
    if (to < 0 || a.k < 0) return;
    a.asked = true; a.way = null; a.gx = x; a.gz = z;
    this.asks.push({ a, to, job: null });
  }
  forget(a: Actor) { a.way = null; a.asked = false; const i = this.asks.findIndex((q) => q.a === a); if (i >= 0) this.asks.splice(i, 1); }

  /** One frame straight on, sliding along what is in the way; how much of it was possible (0..1). */
  step(a: Actor, dt: number, dx: number, dz: number, speed: number, face = true): number {
    const l = Math.hypot(dx, dz), s = speed * dt;
    if (l < 1e-5 || s < 1e-6) { a.speed += (0 - a.speed) * Math.min(1, dt * 10); if (a.speed < 0.05) a.speed = 0; this.ground(a, dt); return 0; }
    dx /= l; dz /= l;
    if (a.k < 0) a.k = this.cell(a.x, a.y, a.z);
    let x = a.x + dx * s, z = a.z + dz * s, k = this.nav.step(a.k, x, -z), got = 1;
    if (k < 0) k = this.nav.step(a.k, x, -z, true);
    if (k < 0) {
      const ax = Math.abs(dx) > Math.abs(dz);
      for (const alongX of [ax, !ax]) {
        const nx = alongX ? a.x + Math.sign(dx) * s * Math.max(0.35, Math.abs(dx)) : a.x, nz = alongX ? a.z : a.z + Math.sign(dz) * s * Math.max(0.35, Math.abs(dz));
        k = this.nav.step(a.k, nx, -nz, true);
        if (k >= 0) { x = nx; z = nz; got = alongX ? Math.abs(dx) : Math.abs(dz); break; }
      }
    }
    if (k < 0) { got = 0; x = a.x; z = a.z; } else a.k = k;
    const v = Math.hypot(x - a.x, z - a.z) / Math.max(dt, 1e-4);
    a.x = x; a.z = z;
    a.speed += (Math.min(v, speed) - a.speed) * Math.min(1, dt * 9);
    if (face) a.turn = Math.atan2(-dx, -dz);
    this.ground(a, dt);
    return got;
  }
  private ground(a: Actor, dt: number) {
    if (a.k < 0) return;
    const h = this.nav.h(a.k);
    a.y += (h - a.y) * Math.min(1, dt * (a.speed > 4 ? 18 : 12));
  }
  stop(a: Actor, dt: number) { this.step(a, dt, 0, 0, 0); }

  /** Along its way; true: there (or no way). */
  follow(a: Actor, dt: number, speed: number): boolean {
    const w = a.way;
    if (!w) { this.stop(a, dt); return !a.asked; }
    if (a.leg >= w.n) { this.stop(a, dt); return true; }
    let tx = w.x[a.leg], ty = w.y[a.leg];
    const px = w.x[a.leg - 1], py = w.y[a.leg - 1], sx = tx - px, sy = ty - py, sl = Math.hypot(sx, sy) || 1;
    if (a.leg < w.n - 1 && sl > 2.5 && a.lane) {
      const ox = tx - sy / sl * a.lane, oy = ty + sx / sl * a.lane;
      if (this.nav.line(a.k, a.x, -a.z, ox, oy) >= 0) { tx = ox; ty = oy; }
    }
    const dx = tx - a.x, dz = -ty - a.z, d = Math.hypot(dx, dz);
    if (d < (a.leg < w.n - 1 ? Math.max(0.35, speed * dt * 1.5) : 0.2)) { a.leg++; return a.leg >= w.n; }
    const got = this.step(a, dt, dx, dz, Math.min(speed, d / Math.max(dt, 1e-3)));
    a.wait = got < 0.2 ? a.wait + dt : 0;
    if (a.wait > 0.7) { a.wait = 0; const x = w.x[w.n - 1], y = w.y[w.n - 1], h = w.h[w.n - 1]; a.k = this.cell(a.x, a.y, a.z); this.go(a, x, h, -y); }
    return false;
  }

  /** Down a field: aims at a cell some way on that can be walked to straight. */
  descend(a: Actor, dt: number, f: Flow, speed: number, side = 0): number {
    if (a.k < 0) a.k = this.cell(a.x, a.y, a.z);
    if (!f.ready || a.k < 0) { this.stop(a, dt); return Infinity; }
    const nav = this.nav, d = f.at(a.k);
    a.wait -= dt;
    if (a.wait <= 0 || Math.hypot(a.gx - a.x, a.gz - a.z) < 0.4) {
      a.wait = 0.12 + Math.random() * 0.12;
      let k = a.k, far = k;
      for (let i = 1; i <= 26; i++) {
        const n = f.down(k);
        if (n === k) { far = k; break; }
        k = n;
        if (i === 3 || i === 7 || i === 13 || i === 26) { if (nav.line(a.k, a.x, -a.z, nav.x(k), nav.y(k)) >= 0) far = k; else break; }
      }
      if (far === a.k) far = f.down(f.down(a.k));
      a.gx = nav.x(far); a.gz = -nav.y(far);
      if (side) {
        const ex = a.gx - a.x, ez = a.gz - a.z, l = Math.hypot(ex, ez) || 1;
        if (l > 2) { const ox = a.gx - ez / l * side, oz = a.gz + ex / l * side; if (nav.line(a.k, a.x, -a.z, ox, -oz) >= 0) { a.gx = ox; a.gz = oz; } }
      }
    }
    if (this.step(a, dt, a.gx - a.x, a.gz - a.z, speed) < 0.15) {        // caught on a corner: the next cell itself
      const n = f.down(a.k);
      a.gx = nav.x(n); a.gz = -nav.y(n); a.wait = 0.25;
      this.step(a, dt, a.gx - a.x, a.gz - a.z, speed);
    }
    return d;
  }

  /** How far one gets from cell k in a direction (m, at most `max`). */
  free(k: number, x: number, z: number, dx: number, dz: number, max: number) {
    const tight = !this.nav.indoor(k) && k >= 0 && this.nav.nav.clear[k] <= 1;
    for (let d = 0.45; d <= max; d += 0.45) { k = this.nav.step(k, x + dx * d, -(z + dz * d), tight && d < 2); if (k < 0) return d - 0.45; }
    return max;
  }
  /** Away from those who are after it; `rect` (three's axes x0, z0, x1, z1): stays within. */
  flee(a: Actor, dt: number, speed: number, from: readonly { x: number; z: number }[], o: { rect?: readonly number[]; to?: { x: number; z: number } | null; fear?: number; indoors?: boolean } = {}) {
    a.wait -= dt;
    if (a.k < 0) a.k = this.cell(a.x, a.y, a.z);
    if (a.k < 0) return;
    if (a.wait <= 0) {
      a.wait = 0.16 + Math.random() * 0.08;
      const fear = o.fear ?? 13;
      let best = -Infinity, bx = a.dirX, bz = a.dirZ;
      const off = Math.random() * 0.4;
      for (let i = 0; i < 16; i++) {
        const w = i / 16 * Math.PI * 2 + off, dx = Math.cos(w), dz = Math.sin(w);
        const far = this.free(a.k, a.x, a.z, dx, dz, 9);
        if (far < 0.9) continue;
        let s = Math.min(1, far / 7) * 1.5 + (dx * a.dirX + dz * a.dirZ) * 0.42;
        const reach = Math.min(far, 4), nx = a.x + dx * reach, nz = a.z + dz * reach;
        for (const t of from) {
          const ex = t.x - a.x, ez = t.z - a.z, d = Math.hypot(ex, ez);
          if (d > fear) continue;
          const v = 1 - d / fear, nd = Math.hypot(t.x - nx, t.z - nz);
          s -= (dx * ex + dz * ez) / (d || 1) * (0.5 + 3 * v * v) + (nd < 2 ? 2.4 : 0);
        }
        if (o.rect) { const [x0, z0, x1, z1] = o.rect; const out = Math.max(x0 - nx, nx - x1, z0 - nz, nz - z1); if (out > -1.5) s -= 1.2 + (out + 1.5) * 1.6; }
        if (o.to) { const ex = o.to.x - a.x, ez = o.to.z - a.z, d = Math.hypot(ex, ez) || 1; s += (dx * ex + dz * ez) / d * 0.75; }
        if (!o.indoors && this.nav.indoor(a.k) === false) { const q = this.nav.step(a.k, a.x + dx * 0.4, -(a.z + dz * 0.4)); if (q >= 0 && this.nav.indoor(q)) s -= 1; }
        if (s > best) { best = s; bx = dx; bz = dz; }
      }
      a.gx = bx; a.gz = bz;
    }
    const k = Math.min(1, dt * 9);
    a.dirX += (a.gx - a.dirX) * k; a.dirZ += (a.gz - a.dirZ) * k;
    if (this.step(a, dt, a.dirX, a.dirZ, speed) < 0.3) a.wait = Math.min(a.wait, 0.04);
  }

  /** Nobody stands in another (all on, near each other in height). */
  apart(list: readonly Actor[], dt: number, r = 0.52) {
    const n = list.length;
    for (let i = 0; i < n; i++) {
      const a = list[i];
      if (!a.on || a.held || a.pose === 'sit') continue;
      for (let j = i + 1; j < n; j++) {
        const b = list[j], dx = a.x - b.x;
        if (dx > r || dx < -r || !b.on) continue;
        const dz = a.z - b.z, d = Math.hypot(dx, dz);
        if (d >= r || Math.abs(a.y - b.y) > 1.2) continue;
        const s = (r - d) * Math.min(1, dt * 8) * 0.5, ux = d < 1e-3 ? 1 : dx / d, uz = d < 1e-3 ? 0 : dz / d;
        this.nudge(a, ux * s, uz * s); if (!b.held && b.pose !== 'sit') this.nudge(b, -ux * s, -uz * s);
      }
    }
  }
  private nudge(a: Actor, x: number, z: number) {
    if (a.k < 0) return;
    const k = this.nav.step(a.k, a.x + x, -(a.z + z), true);
    if (k >= 0) { a.k = k; a.x += x; a.z += z; }
  }

  private lanes: World['doors'][] | null = null;
  private mine = new Set<World['doors'][number]>();
  /** Doors open by themselves in front of whoever comes along (rooms of the dormitory excepted). */
  doors(who: readonly { x: number; y: number; z: number }[]) {
    if (!this.lanes || this.lanes.length === 0) {
      const by = new Map<string, World['doors']>();
      for (const d of this.world.doors) if (d.label === '闸机') by.set(d.group, [...(by.get(d.group) ?? []), d]);
      this.lanes = [...by.values()];
    }
    for (const w of who) {
      for (const l of this.lanes) {
        const c = l[0].center;
        if (Math.abs(c.x - w.x) < 1.9 && Math.abs(w.y - l[0].obj.position.y) < 1.4) for (const d of l) if (Math.abs(w.z - d.center.z) < 0.75) d.target = 1;
      }
      for (const d of this.world.doors) if (d.target < 0.5 && !d.close && d.label !== '闸机' && Math.abs(d.center.x - w.x) < 1.7 && Math.abs(d.center.z - w.z) < 1.7 && Math.abs(d.center.y - w.y - 1) < 1.6) { d.target = 1; this.mine.add(d); }
    }
  }
  shut() { for (const d of this.mine) d.target = 0; this.mine.clear(); }
}
export { wrap };
