import type { Cast } from './cast';
import type { BattleNav } from './nav';
import { AIRDROP, AMMO, BAG, COAT, HAT, HEALS, LOOT, RULES, SPOTS, THROWS, WEAPONS, ZONE, paceAt, type AmmoKind, type HealId, type ItemKey, type Level, type ThrowId, type Weapon, type WeaponId } from './data';
import type { Look } from '../profile';

/**
 * 和平附中, the match itself: who is where, the water in the air, what lies about, the circle. It draws nothing and knows no
 * screen, no keys and no sound: what happens is told through `emit`, so the same code could run on a server later. three.js
 * axes (y up, z = -campus y); the nav uses (x, -z).
 */
export interface Gun { id: WeaponId; mag: number; scope: number; }
export interface Fighter {
  id: number; name: string; bot: boolean; look: Look;
  x: number; y: number; z: number;               // the feet
  yaw: number; pitch: number;                     // where it looks
  body: number;                                   // where the body faces while it runs (yaw)
  speed: number; mx: number; mz: number;          // ground speed and its direction
  crouch: number; crouched: boolean;              // 0 standing .. 1 crouched (eased), what is wanted
  hp: number; energy: number;
  coat: number; coatHp: number; hat: number; hatHp: number; bag: number;
  guns: (Gun | null)[];                           // main, main, side
  cur: number;
  ammo: Record<AmmoKind, number>; heals: Record<HealId, number>; throws: Record<ThrowId, number>;
  scopes: Set<number>;
  state: 'plane' | 'dive' | 'glide' | 'ground' | 'down' | 'out';      // down: soaked, but the other of the team can still help
  team: number;
  help: number; helpT: number;                    // whom it is drying off (-1: nobody), seconds left
  downs: number; downBy: number; downHow: string; downHead: boolean; helps: number;
  vy: number;
  cool: number; draw: number;                     // until the next shot; until the gun is up after changing
  reload: number;                                 // seconds left (0: not reloading)
  heal: { id: HealId; t: number } | null;
  throwing: number;                               // animation, seconds left
  bloom: number; ads: number; aiming: boolean;
  shotT: number; hitT: number; outT: number;      // match time of the last own shot / of being hit / of leaving
  hurtBy: number; kills: number; dealt: number; shots: number; hits: number; best: number;
  rank: number; stepAcc: number;
}
export interface Shot { on: boolean; by: number; w: Weapon; x: number; y: number; z: number; vx: number; vy: number; vz: number; d: number; px: number; py: number; pz: number }
export interface Thrown { on: boolean; by: number; id: ThrowId; x: number; y: number; z: number; vx: number; vy: number; vz: number; t: number }
export interface Item { id: number; key: ItemKey; n: number; x: number; y: number; z: number; mag?: number; spin: number; cell: number }
export interface Cloud { x: number; y: number; z: number; r: number; t: number }
export interface Crate { x: number; y: number; z: number; ground: number; down: boolean; items: Item[] }
export interface Circle { x: number; z: number; r: number }

export type Ev =
  | { t: 'shot'; f: Fighter; w: Weapon; x: number; y: number; z: number }
  | { t: 'dry'; f: Fighter }
  | { t: 'splash'; x: number; y: number; z: number; nx: number; ny: number; nz: number; big: number; on: 'world' | 'door' | 'body' }
  | { t: 'hit'; f: Fighter; by: Fighter | null; dmg: number; part: 'head' | 'body' | 'limb'; x: number; y: number; z: number; shield: boolean }
  | { t: 'out'; f: Fighter; by: Fighter | null; how: string; head: boolean }
  | { t: 'down'; f: Fighter; by: Fighter | null; how: string; head: boolean }
  | { t: 'helping'; f: Fighter; who: Fighter } | { t: 'helped'; f: Fighter; who: Fighter }
  | { t: 'team'; team: number; rank: number }
  | { t: 'spot'; f: Fighter; foe: Fighter }
  | { t: 'throw'; f: Fighter; id: ThrowId }
  | { t: 'burst'; id: ThrowId; x: number; y: number; z: number }
  | { t: 'reload'; f: Fighter; time: number } | { t: 'reloaded'; f: Fighter }
  | { t: 'pick'; f: Fighter; key: ItemKey; n: number }
  | { t: 'step'; f: Fighter; run: boolean }
  | { t: 'land'; f: Fighter } | { t: 'open'; f: Fighter }
  | { t: 'healed'; f: Fighter; id: HealId } | { t: 'healing'; f: Fighter; id: HealId }
  | { t: 'zone'; step: number; phase: 'call' | 'move' | 'end'; text: string }
  | { t: 'drop'; crate: Crate } | { t: 'dropped'; crate: Crate }
  | { t: 'end'; team: number };

export const EYE = 1.52, CROUCH = 0.52;
const HEAD_R = 0.175;
export const rnd = (a: number, b: number) => a + Math.random() * (b - a);
export const pick = <T>(l: readonly T[]) => l[Math.floor(Math.random() * l.length)];
export const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
function draw<T>(table: readonly (readonly [T, number])[]): T {
  let s = 0;
  for (const [, w] of table) s += w;
  let r = Math.random() * s;
  for (const [k, w] of table) if ((r -= w) <= 0) return k;
  return table[0][0];
}

/** Somebody new, with the small one from home. */
export function fighter(id: number, name: string, bot: boolean, look: Look): Fighter {
  return { id, name, bot, look, x: 0, y: 0, z: 0, yaw: 0, pitch: 0, body: 0, speed: 0, mx: 0, mz: 0, crouch: 0, crouched: false,
    hp: 100, energy: 0, coat: 0, coatHp: 0, hat: 0, hatHp: 0, bag: 0, guns: [null, null, { id: 'pistol', mag: WEAPONS.pistol.mag, scope: 1 }], cur: 2,
    ammo: { light: 30, mid: 0, heavy: 0 }, heals: { towel: 0, dryer: 0, clinic: 0, tea: 0 }, throws: { balloon: 0, chalk: 0 }, scopes: new Set(),
    state: 'plane', vy: 0, cool: 0, draw: 0, reload: 0, heal: null, throwing: 0, bloom: 0, ads: 0, aiming: false, shotT: -99, hitT: -99, outT: -99, hurtBy: -1,
    kills: 0, dealt: 0, shots: 0, hits: 0, best: 0, rank: 0, stepAcc: 0,
    team: id, help: -1, helpT: 0, downs: 0, downBy: -1, downHow: '', downHead: false, helps: 0 };
}

export class Sim {
  time = 0;
  fighters: Fighter[] = [];
  shots: Shot[] = [];
  thrown: Thrown[] = [];
  items: Item[] = [];
  clouds: Cloud[] = [];
  crates: Crate[] = [];
  /** Counts up whenever something was put down or taken (the drawing looks at it). */
  itemsRev = 0;
  zone: Circle = { x: 0, z: 0, r: ZONE.first };
  next: Circle = { x: 0, z: 0, r: ZONE.first };
  private zone0: Circle = { x: 0, z: 0, r: ZONE.first };
  private circles: Circle[] = [];
  step = -1;                                      // of ZONE.steps
  moving = false;
  plane = { x0: 0, z0: 0, dx: 1, dz: 0, len: 400, s: 0, on: true, yaw: 0, y: RULES.flight.height };
  over = false;
  private lastItem = 1;
  private drops: number[] = [...ZONE.drops];
  emit: (e: Ev) => void = () => {};
  /** Opens a door by this place (the game's doors; world.ts). */
  door: (x: number, y: number, z: number) => void = () => {};
  /** How much the others' water does to the player. */
  hurt = 1;

  /** size: how many make a team; they are added one team after the other. */
  constructor(readonly nav: BattleNav, readonly cast: Cast, readonly level: Level, readonly size = 1) {
    this.makeCircles();
    this.makePlane();
    this.scatter();
    for (let i = 0; i < 220; i++) this.shots.push({ on: false, by: 0, w: WEAPONS.ar, x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, d: 0, px: 0, py: 0, pz: 0 });
  }

  // ---------------------------------------------------------------- before it starts
  private makeCircles() {
    const S = ZONE.steps, f = pick(ZONE.finals), n = S.length;
    const a = rnd(0, 6.28), d = Math.sqrt(Math.random()) * f[2];
    let c = { x: f[0] + Math.cos(a) * d, z: -(f[1] + Math.sin(a) * d) };
    const g = this.nav.ground(c.x, -c.z, 10);
    if (g >= 0) c = { x: this.nav.x(g), z: -this.nav.y(g) };
    const out: Circle[] = [];
    for (let i = n - 1; i >= 0; i--) {
      out[i] = { ...c, r: S[i].r };
      const room = ((i ? S[i - 1].r : 0) - S[i].r) * 0.78, b = rnd(0, 6.28), e = Math.sqrt(Math.random()) * Math.max(0, room);
      if (i) c = { x: Math.max(-140, Math.min(100, c.x + Math.cos(b) * e)), z: Math.max(-245, Math.min(-20, c.z + Math.sin(b) * e)) };
    }
    this.circles = out;
    this.zone = { x: -20, z: -135, r: ZONE.first };
    this.zone0 = { ...this.zone };
    this.next = { ...this.zone };
  }
  private makePlane() {
    const a = rnd(0, Math.PI * 2), p = this.plane, cx = rnd(-55, 25), cz = -rnd(90, 160);
    p.dx = Math.cos(a); p.dz = Math.sin(a); p.len = 430;
    p.x0 = cx - p.dx * p.len / 2; p.z0 = cz - p.dz * p.len / 2;
    p.yaw = Math.atan2(-p.dx, -p.dz);
  }
  planeAt(s: number) { const p = this.plane; return { x: p.x0 + p.dx * s, z: p.z0 + p.dz * s }; }

  private scatter() {
    const nav = this.nav, used = new Map<string, number>();
    const free = (x: number, y: number, h: number) => {
      const k = `${Math.round(x / 1.8)},${Math.round(y / 1.8)},${Math.round(h / 2)}`;
      if (used.has(k)) return false;
      used.set(k, 1);
      return true;
    };
    for (const s of SPOTS) {
      const table = LOOT[s.loot], rooms = s.indoor === undefined ? null : nav.rooms[s.indoor];
      for (let i = 0, tries = 0; i < s.n && tries < s.n * 20; tries++) {
        let cell: number;
        if (rooms) { if (!rooms.length) break; cell = pick(rooms); } else {
          cell = nav.nav.cellOf(rnd(s.box[0], s.box[2]), rnd(s.box[1], s.box[3]));
          if (cell < 0 || !(nav.nav.f[cell] & 1) || nav.nav.clear[cell] < 2) continue;
        }
        const x = nav.x(cell), y = nav.y(cell), h = nav.h(cell);
        if (!free(x, y, h)) continue;
        i++;
        this.lay(draw(table), x, h, -y, cell);
        if (Math.random() < 0.3) this.lay(draw(table), x + 0.5, h, -y, cell);
      }
    }
  }
  /** Puts something down; a weapon comes with water for it. */
  lay(key: ItemKey, x: number, y: number, z: number, cell: number, n = 0, mag?: number) {
    const [a, b] = key.split(':');
    const put = (k: ItemKey, c: number, dx: number, dz: number, m?: number) => {
      this.items.push({ id: this.lastItem++, key: k, n: c, x: x + dx, y, z: z + dz, mag: m, spin: Math.random() * 6.28, cell });
    };
    if (a === 'a') put(key, n || AMMO[b as AmmoKind].box, 0, 0);
    else if (a === 'w') {
      const w = WEAPONS[b as WeaponId];
      put(key, 1, 0, 0, mag ?? w.mag);
      if (mag === undefined) { put(`a:${w.ammo}`, AMMO[w.ammo].box, 0.42, 0.1); put(`a:${w.ammo}`, AMMO[w.ammo].box, 0.3, -0.32); }
    } else put(key, n || (key === 'h:towel' ? 3 : 1), 0, 0);
    this.itemsRev++;
  }

  add(name: string, bot: boolean, look: Look): Fighter {
    const f = fighter(this.fighters.length, name, bot, look);
    f.yaw = this.plane.yaw; f.team = Math.floor(f.id / this.size);
    this.fighters.push(f);
    return f;
  }
  get alive() { let n = 0; for (const f of this.fighters) if (f.state !== 'out') n++; return n; }

  /** The teams that are still in. */
  get teams() { const s = new Set<number>(); for (const f of this.fighters) if (f.state !== 'out') s.add(f.team); return s.size; }
  /** The other one of a team of two, while still in; else null. */
  mate(f: Fighter): Fighter | null { for (const o of this.fighters) if (o !== f && o.team === f.team && o.state !== 'out') return o; return null; }

  // ---------------------------------------------------------------- one step
  update(dt: number) {
    this.time += dt;
    const p = this.plane;
    if (p.on) { p.s += RULES.flight.speed * dt; if (p.s > p.len) p.on = false; }
    for (const f of this.fighters) this.tick(f, dt);
    this.fly(dt);
    this.toss(dt);
    for (const c of this.clouds) c.t += dt;
    while (this.clouds.length && this.clouds[0].t > THROWS.chalk.last) this.clouds.shift();
    this.circle(dt);
    this.airdrop(dt);
  }

  private tick(f: Fighter, dt: number) {
    if (f.state === 'plane') { const q = this.planeAt(this.plane.s); f.x = q.x; f.z = q.z; f.y = this.plane.y; return; }
    if (f.state === 'out') return;
    if (f.state === 'down') {
      f.crouch += (1 - f.crouch) * Math.min(1, dt * 8); f.ads = 0;
      if (!this.fighters.some((o) => o.help === f.id)) this.damage(f, null, dt * 100 / (RULES.bleed / f.downs), 'down', false);
      if ((f.state as string) !== 'down') return;
    }
    if (f.help >= 0) this.helping(f, dt);
    f.cool = Math.max(-0.05, f.cool - dt); f.draw = Math.max(0, f.draw - dt); f.throwing = Math.max(0, f.throwing - dt);
    f.crouch += ((f.crouched ? 1 : 0) - f.crouch) * Math.min(1, dt * 11);
    const g = this.gun(f), w = g ? WEAPONS[g.id] : null;
    f.bloom = Math.max(0, f.bloom - dt * (w ? 0.11 : 1));
    const want = f.aiming && f.reload <= 0 && !f.heal && f.throwing <= 0 && f.draw <= 0 ? 1 : 0;
    f.ads = want ? Math.min(1, f.ads + dt / (w?.adsTime ?? 0.2)) : Math.max(0, f.ads - dt / 0.16);
    if (f.reload > 0 && g && w) {
      f.reload -= dt;
      if (f.reload <= 0) {
        f.reload = 0;
        const need = w.perRound ? 1 : w.mag - g.mag, n = Math.min(need, f.ammo[w.ammo]);
        g.mag += n; f.ammo[w.ammo] -= n;
        if (w.perRound && g.mag < w.mag && f.ammo[w.ammo] > 0) { f.reload = w.reload; this.emit({ t: 'reload', f, time: w.reload }); } else this.emit({ t: 'reloaded', f });
      }
    }
    if (f.heal) {
      const h = HEALS[f.heal.id];
      f.heal.t -= dt;
      if (f.heal.t <= 0) {
        f.heals[f.heal.id]--;
        if (h.add) f.hp = Math.max(f.hp, Math.min(h.to, f.hp + h.add));
        f.energy = Math.min(100, f.energy + h.boost);
        const id = f.heal.id;
        f.heal = null;
        this.emit({ t: 'healed', f, id });
      }
    }
    if (f.energy > 0 && f.state !== 'down') { f.energy = Math.max(0, f.energy - RULES.energyUse * dt); if (f.hp < 100) f.hp = Math.min(100, f.hp + RULES.energyRegen * dt); }
    // outside the circle
    if (this.step >= 0 || this.moving) {
      const d = Math.hypot(f.x - this.zone.x, f.z - this.zone.z) - this.zone.r;
      if (d > 0 && (f.state === 'ground' || f.state === 'down')) {
        const s = ZONE.steps[Math.max(0, this.step)];
        this.damage(f, null, s.dps * dt * (1 + Math.min(1, d / 60)), 'zone', false);
      }
    }
    if (f.state === 'ground' && f.speed > 0.8) {
      f.stepAcc += f.speed * dt;
      if (f.stepAcc > (f.speed > 5.4 ? 1.5 : 1.05)) { f.stepAcc = 0; this.emit({ t: 'step', f, run: f.speed > 5.4 }); }
    }
  }

  /** Down from the plane under one's own steering: fx, fz the wanted direction (length 0..1), dive 0..1 how steeply. */
  fall(f: Fighter, dt: number, fx: number, fz: number, dive: number) {
    if (f.state !== 'dive' && f.state !== 'glide') return;
    const glide = f.state === 'glide';
    const want = glide ? -(RULES.glide + dive * 5) : -(16 + dive * (RULES.dive - 16));
    f.vy += (want - f.vy) * Math.min(1, dt * (glide ? 3.2 : 1.1));
    const fast = glide ? RULES.forward : RULES.forward * (1.25 - dive * 0.5), k = Math.min(1, dt * 1.8);
    f.mx += (fx * fast - f.mx) * k; f.mz += (fz * fast - f.mz) * k;
    let dx = f.mx * dt, dz = f.mz * dt;
    const l = Math.hypot(dx, dz);
    if (l > 1e-5) {                                                          // along a wall, not into it
      const h = this.cast.first(f.x, f.y + 0.9, f.z, dx / l, 0, dz / l, l + 0.45);
      if (h) { const into = dx * h.nx + dz * h.nz; dx -= h.nx * into; dz -= h.nz * into; f.mx *= 0.6; f.mz *= 0.6; if (h.d < 0.4) { dx += h.nx * (0.4 - h.d); dz += h.nz * (0.4 - h.d); } }
    }
    f.x = Math.max(-205, Math.min(160, f.x + dx)); f.z = Math.max(-292, Math.min(22, f.z + dz));
    const dy = f.vy * dt, down = this.cast.first(f.x, f.y + 1, f.z, 0, -1, 0, 60);
    const ground = down ? down.y : -99;
    if (!glide && f.y - ground < RULES.glideOpen) { f.state = 'glide'; this.emit({ t: 'open', f }); }
    f.y += dy;
    if (f.y <= ground + 0.02) { f.y = ground; f.vy = 0; f.mx = f.mz = 0; f.state = 'ground'; this.emit({ t: 'land', f }); }
    if (f.y < -15) { f.y = 30; }
  }
  jump(f: Fighter) { if (f.state === 'plane') { f.state = 'dive'; f.vy = -4; f.mx = this.plane.dx * 14; f.mz = this.plane.dz * 14; f.y -= 2; } }

  // ---------------------------------------------------------------- weapons
  gun(f: Fighter) { return f.guns[f.cur]; }
  spread(f: Fighter) {
    const g = this.gun(f);
    if (!g) return 0.03;
    const w = WEAPONS[g.id], base = w.hip + (w.ads - w.hip) * f.ads;
    return base * (1 + Math.min(1, f.speed / 6) * (f.ads > 0.5 ? 1.6 : 0.75)) * (1 - 0.22 * f.crouch) + f.bloom * (1 - 0.55 * f.ads);
  }
  /** Pulls the trigger: from the nozzle along the (unit) direction. true: a shot left. */
  fire(f: Fighter, x: number, y: number, z: number, dx: number, dy: number, dz: number): boolean {
    const g = this.gun(f);
    if (!g || f.cool > 0 || f.draw > 0 || f.throwing > 0 || f.state !== 'ground') return false;
    const w = WEAPONS[g.id];
    if (f.reload > 0) { if (!w.perRound || g.mag < 1) return false; f.reload = 0; }
    if (g.mag <= 0) { f.cool = 0.25; this.emit({ t: 'dry', f }); return false; }
    f.heal = null; f.help = -1;
    g.mag--; f.cool = (f.cool > -0.05 ? f.cool : 0) + 60 / w.rpm;         // (what the frame came too late is made good)
    f.shotT = this.time; f.shots++;
    const s = this.spread(f);
    f.bloom = Math.min(w.bloomMax, f.bloom + w.bloom);
    for (let i = 0; i < w.pellets; i++) {
      const q = this.shots.find((o) => !o.on);
      if (!q) break;
      // evenly over a disc, denser towards the middle
      const a = Math.random() * 6.2832, r = Math.sqrt(Math.random()) * Math.sqrt(Math.random()) * s * 1.35;
      const h = Math.hypot(dx, dz) || 1, ux = dz / h, uz = -dx / h;                       // sideways
      const vx = -uz * dy, vz = ux * dy, vyy = uz * dx - ux * dz;                          // up, across both
      const ca = Math.cos(a) * r, sa = Math.sin(a) * r;
      let nx = dx + ux * ca + vx * sa, ny = dy + vyy * sa, nz = dz + uz * ca + vz * sa;
      const l = Math.hypot(nx, ny, nz); nx /= l; ny /= l; nz /= l;
      Object.assign(q, { on: true, by: f.id, w, x, y, z, px: x, py: y, pz: z, vx: nx * w.speed, vy: ny * w.speed, vz: nz * w.speed, d: 0 });
    }
    this.emit({ t: 'shot', f, w, x, y, z });
    return true;
  }
  reload(f: Fighter) {
    const g = this.gun(f);
    if (!g || f.reload > 0 || f.draw > 0 || f.heal || f.state !== 'ground') return false;
    const w = WEAPONS[g.id];
    if (g.mag >= w.mag || f.ammo[w.ammo] <= 0) return false;
    f.reload = w.reload;
    this.emit({ t: 'reload', f, time: w.reload });
    return true;
  }
  swap(f: Fighter, i: number) {
    if (i === f.cur || !f.guns[i]) return false;
    f.cur = i; f.reload = 0; f.draw = 0.42; f.ads = 0; f.bloom = 0; f.heal = null;
    return true;
  }
  /** Which medicine would do most good now, or null. */
  bestHeal(f: Fighter): HealId | null {
    const h = f.heals;
    if (f.hp < 75) {
      if (f.hp < 40 && h.clinic) return 'clinic';
      if (f.hp < 55 && h.dryer) return 'dryer';
      if (h.towel) return 'towel';
      if (h.dryer) return 'dryer';
      if (h.clinic) return 'clinic';
    }
    if (h.tea && f.energy < 60) return 'tea';
    return f.hp < 90 && h.clinic ? 'clinic' : null;
  }
  use(f: Fighter, id: HealId) {
    if (f.heal || !f.heals[id] || f.state !== 'ground' || f.throwing > 0) return false;
    const h = HEALS[id];
    if (h.add && f.hp >= h.to) return false;
    if (id === 'tea' && f.energy >= 90) return false;
    f.reload = 0; f.help = -1;
    f.heal = { id, t: h.time };
    this.emit({ t: 'healing', f, id });
    return true;
  }

  /** Drying off the other one of the team: stand by and do nothing else for a while. */
  canHelp(f: Fighter, o: Fighter | null): o is Fighter { return !!o && f.state === 'ground' && o.state === 'down' && o.team === f.team && Math.hypot(o.x - f.x, o.z - f.z) < RULES.helpReach && Math.abs(o.y - f.y) < 1.4; }
  help(f: Fighter, o: Fighter) {
    if (f.help >= 0 || !this.canHelp(f, o)) return false;
    f.help = o.id; f.helpT = RULES.help; f.heal = null; f.reload = 0; f.aiming = false;
    this.emit({ t: 'helping', f, who: o });
    return true;
  }
  private helping(f: Fighter, dt: number) {
    const o = this.fighters[f.help];
    if (!this.canHelp(f, o) || f.speed > 0.6 || f.throwing > 0 || f.heal) { f.help = -1; return; }
    if ((f.helpT -= dt) > 0) return;
    f.help = -1; f.helps++;
    o.state = 'ground'; o.hp = RULES.helpHp; o.crouched = true; o.energy = 0;
    this.emit({ t: 'helped', f, who: o });
  }

  // ---------------------------------------------------------------- water in the air
  private fly(dt: number) {
    for (const s of this.shots) {
      if (!s.on) continue;
      s.px = s.x; s.py = s.y; s.pz = s.z;
      s.vy -= s.w.drop * dt;
      const v = Math.hypot(s.vx, s.vy, s.vz), l = v * dt, dx = s.vx / v, dy = s.vy / v, dz = s.vz / v;
      const hit = this.body(s.x, s.y, s.z, dx, dy, dz, l, s.by);
      const wall = this.cast.first(s.x, s.y, s.z, dx, dy, dz, hit ? hit.d : l);
      if (wall) {
        s.on = false; s.x = wall.x; s.y = wall.y; s.z = wall.z;
        this.emit({ t: 'splash', x: wall.x, y: wall.y, z: wall.z, nx: wall.nx, ny: wall.ny, nz: wall.nz, big: s.w.pellets > 1 ? 0.6 : 0.7 + s.w.dmg / 90, on: wall.door ? 'door' : 'world' });
        continue;
      }
      if (hit) {
        s.on = false;
        const x = s.x + dx * hit.d, y = s.y + dy * hit.d, z = s.z + dz * hit.d, by = this.fighters[s.by];
        s.x = x; s.y = y; s.z = z;
        const far = s.d + hit.d, w = s.w;
        const k = Math.max(0, Math.min(1, (far - w.near) / (w.far - w.near)));
        let dmg = (w.dmg + (w.farDmg - w.dmg) * k) * (hit.part === 'head' ? w.head : hit.part === 'limb' ? w.limb : 1);
        // (they are slow with each other: the player shall meet some; and with the player for the first minute, to find something)
        if (by.bot) dmg *= hit.f.bot ? this.mild(by, hit.f) : this.hurt * (this.time < 120 ? 0.6 : 1);
        this.emit({ t: 'splash', x, y, z, nx: -dx, ny: 0.3, nz: -dz, big: 0.8, on: 'body' });
        by.hits++;
        this.wet(hit.f, by, dmg, hit.part, x, y, z);
        continue;
      }
      s.x += dx * l; s.y += dy * l; s.z += dz * l; s.d += l;
      if (s.d > s.w.far * 1.3 || s.y < -12) s.on = false;
    }
  }

  /** How much the others do to each other: little at first (else half of them are gone before one has found a gun), more towards the end. */
  private mild(a: Fighter, b: Fighter) {
    const d = paceAt(this.time).dmg;
    // (the one who goes with the player is worth something at their side, and is in danger there)
    return this.friends(a) ? Math.max(d, 0.4) : this.friends(b) ? Math.max(d, 0.25) : d;
  }
  /** On the side of a person. */
  private friends(f: Fighter) { return this.size > 1 && this.fighters.some((o) => !o.bot && o.team === f.team); }

  /** The nearest fighter a segment meets: spheres and upright cylinders. */
  body(x: number, y: number, z: number, dx: number, dy: number, dz: number, l: number, not: number): { f: Fighter; d: number; part: 'head' | 'body' | 'limb' } | null {
    let best: { f: Fighter; d: number; part: 'head' | 'body' | 'limb' } | null = null;
    const side = this.fighters[not]?.team ?? -1;                              // (the own team's water does nothing: it goes past)
    for (const f of this.fighters) {
      if (f.id === not || f.team === side || f.state === 'out' || f.state === 'plane') continue;
      const cx = f.x - x, cy = f.y + 0.9 - y, cz = f.z - z, t = cx * dx + cy * dy + cz * dz;
      if (t < -1.2 || t > l + 1.2) continue;
      if (cx * cx + cy * cy + cz * cz - t * t > 1.3) continue;
      const low = f.crouch * CROUCH + (f.state === 'down' ? 0.3 : 0), top = f.y + 1.6 - low;
      // head
      const hx = f.x - x, hy = top - y, hz = f.z - z, b = hx * dx + hy * dy + hz * dz, c = hx * hx + hy * hy + hz * hz - HEAD_R * HEAD_R, q = b * b - c;
      if (q > 0) { const d = Math.max(0, b - Math.sqrt(q)); if (b > 0 && d <= l && (!best || d < best.d)) best = { f, d, part: 'head' }; }
      // trunk and legs: a cylinder, r 0.25 above the hips, 0.19 below
      const a = dx * dx + dz * dz;
      if (a < 1e-6) continue;
      for (const [r, y0, y1, part] of [[0.26, f.y + 0.84 - low, top - 0.14, 'body'], [0.2, f.y, f.y + 0.84 - low, 'limb']] as const) {
        const bb = -(cx * dx + cz * dz), cc = cx * cx + cz * cz - r * r, D = bb * bb - a * cc;
        if (D <= 0) continue;
        const d = Math.max(0, (-bb - Math.sqrt(D)) / a);
        if (d > l || (-bb + Math.sqrt(D)) / a < 0) continue;
        const yy = y + dy * d;
        if (yy < y0 || yy > y1) continue;
        if (!best || d < best.d) best = { f, d, part };
      }
    }
    return best;
  }

  private wet(f: Fighter, by: Fighter | null, dmg: number, part: 'head' | 'body' | 'limb', x: number, y: number, z: number) {
    let shield = false;
    if (part === 'head' && f.hat) { const c = HAT[f.hat].cut; f.hatHp -= dmg; dmg *= 1 - c; shield = true; if (f.hatHp <= 0) f.hat = 0; }
    else if (part === 'body' && f.coat) { const c = COAT[f.coat].cut; f.coatHp -= dmg; dmg *= 1 - c; shield = true; if (f.coatHp <= 0) f.coat = 0; }
    this.emit({ t: 'hit', f, by, dmg, part, x, y, z, shield });
    this.damage(f, by, dmg, by ? WEAPONS[by.guns[by.cur]?.id ?? 'pistol'].name : '', part === 'head');
  }
  private damage(f: Fighter, by: Fighter | null, dmg: number, how: string, head: boolean) {
    if (f.state === 'out' || this.over) return;
    dmg = Math.min(dmg, f.hp);
    f.hp -= dmg;
    if (by && by !== f) { by.dealt += dmg; f.hurtBy = by.id; }
    if (how !== 'zone' && how !== 'down') { f.hitT = this.time; f.help = -1; }
    if (f.hp > 0.01) return;
    if (!by && this.time - f.hitT < 12 && f.hurtBy >= 0 && f.hurtBy !== f.id) by = this.fighters[f.hurtBy];
    f.speed = 0; f.aiming = false; f.reload = 0; f.heal = null; f.help = -1;
    if (f.state !== 'down') {
      f.downBy = by ? by.id : -1; f.downHow = how; f.downHead = head;
      const m = this.mate(f);
      if (m && m.state !== 'down') {                                            // the other one can still help
        f.state = 'down'; f.hp = 100; f.energy = 0; f.downs++; f.crouched = true; f.hurtBy = -1;
        this.emit({ t: 'down', f, by, how, head });
        return;
      }
    } else { by = this.fighters[f.downBy] ?? by; how = f.downHow; head = f.downHead; }      // (it counts for the one who did it first)
    this.leave(f, by, how, head);
    // nobody left on their feet: the others of the team are out as well
    for (const o of this.fighters) if (o.team === f.team && o.state === 'down' && (this.mate(o)?.state ?? 'down') === 'down') this.leave(o, this.fighters[o.downBy] ?? null, o.downHow, o.downHead);
    if (!this.fighters.some((o) => o.team === f.team && o.state !== 'out')) {
      const rank = this.teams + 1;
      for (const o of this.fighters) if (o.team === f.team) o.rank = rank;
      this.emit({ t: 'team', team: f.team, rank });
    }
    if (this.teams === 1) {
      const w = this.fighters.find((o) => o.state !== 'out')!.team;
      for (const o of this.fighters) if (o.team === w) o.rank = 1;
      this.over = true;
      this.emit({ t: 'end', team: w });
    }
  }
  private leave(f: Fighter, by: Fighter | null, how: string, head: boolean) {
    f.hp = 0; f.state = 'out'; f.outT = this.time; f.speed = 0; f.help = -1;
    if (by && by !== f) by.kills++; else by = null;
    this.spill(f);
    this.emit({ t: 'out', f, by, how, head });
  }
  /** Everything somebody carried, around where they stood. */
  private spill(f: Fighter) {
    const l: [ItemKey, number, number?][] = [];
    f.guns.forEach((g, i) => { if (g && i < 2) l.push([`w:${g.id}`, 1, g.mag]); });
    for (const k of ['light', 'mid', 'heavy'] as const) if (f.ammo[k] > 0) l.push([`a:${k}`, f.ammo[k]]);
    for (const k of Object.keys(f.heals) as HealId[]) if (f.heals[k]) l.push([`h:${k}`, f.heals[k]]);
    for (const k of Object.keys(f.throws) as ThrowId[]) if (f.throws[k]) l.push([`t:${k}`, f.throws[k]]);
    if (f.coat) l.push([`coat${f.coat}` as ItemKey, 1]);
    if (f.hat) l.push([`hat${f.hat}` as ItemKey, 1]);
    if (f.bag) l.push([`bag${f.bag}` as ItemKey, 1]);
    for (const s of f.scopes) if (s > 1) l.push([`s:${s}` as ItemKey, 1]);
    const cell = this.nav.at(f.x, -f.z, f.y, 3);
    l.forEach(([k, n, mag], i) => {
      const a = i / l.length * 6.283, r = 0.55 + (i % 2) * 0.35;
      let x = f.x + Math.cos(a) * r, z = f.z + Math.sin(a) * r;
      if (cell < 0 || this.nav.line(cell, this.nav.x(cell), this.nav.y(cell), x, -z) < 0) { x = f.x + Math.cos(a) * 0.15; z = f.z + Math.sin(a) * 0.15; }
      this.lay(k, x, f.y, z, cell, n, mag ?? (k.startsWith('w:') ? 0 : undefined));
    });
  }

  // ---------------------------------------------------------------- thrown
  throw(f: Fighter, id: ThrowId, x: number, y: number, z: number, vx: number, vy: number, vz: number) {
    if (!f.throws[id] || f.throwing > 0 || f.state !== 'ground' || f.draw > 0) return false;
    f.throws[id]--; f.throwing = 0.55; f.reload = 0; f.heal = null;
    this.thrown.push({ on: true, by: f.id, id, x, y, z, vx, vy, vz, t: 0 });
    this.emit({ t: 'throw', f, id });
    return true;
  }
  private toss(dt: number) {
    for (const o of this.thrown) {
      const T = THROWS[o.id];
      o.t += dt;
      o.vy -= 14 * dt;
      const v = Math.hypot(o.vx, o.vy, o.vz), l = v * dt;
      let burst = o.t > T.fuse;
      if (l > 1e-5) {
        const dx = o.vx / v, dy = o.vy / v, dz = o.vz / v;
        const b = o.id === 'balloon' && o.t > 0.12 ? this.body(o.x, o.y, o.z, dx, dy, dz, l, o.by) : null;
        const h = this.cast.first(o.x, o.y, o.z, dx, dy, dz, l + 0.08);
        if (b && (!h || b.d < h.d)) burst = true;
        else if (h) {
          o.x = h.x + h.nx * 0.09; o.y = h.y + h.ny * 0.09; o.z = h.z + h.nz * 0.09;
          if (o.id === 'balloon' && v > 5) burst = true;                       // water in a skin: bursts where it hits
          const k = o.vx * h.nx + o.vy * h.ny + o.vz * h.nz;
          o.vx = (o.vx - 1.45 * k * h.nx) * 0.62; o.vy = (o.vy - 1.45 * k * h.ny) * 0.62; o.vz = (o.vz - 1.45 * k * h.nz) * 0.62;
        } else { o.x += o.vx * dt; o.y += o.vy * dt; o.z += o.vz * dt; }
      }
      if (!burst) continue;
      o.on = false;
      this.emit({ t: 'burst', id: o.id, x: o.x, y: o.y, z: o.z });
      if (o.id === 'chalk') { this.clouds.push({ x: o.x, y: o.y + 1.1, z: o.z, r: T.r, t: 0 }); continue; }
      const by = this.fighters[o.by];
      for (const f of this.fighters) {
        if (f.state !== 'ground' && f.state !== 'glide' && f.state !== 'down') continue;
        if (f !== by && f.team === by.team) continue;
        const d = Math.hypot(f.x - o.x, f.y + 0.9 - o.y, f.z - o.z);
        if (d > T.r || !this.cast.clear(o.x, o.y + 0.15, o.z, f.x, f.y + 1.0, f.z)) continue;
        const k = 1 - Math.max(0, d - 1.4) / (T.r - 1.4), dmg = T.dmg * Math.min(1, k) * (f.bot || !by.bot ? 1 : this.hurt) * (f.coat ? 0.75 : 1) * (by === f ? 0.6 : 1);
        this.emit({ t: 'hit', f, by, dmg, part: 'body', x: f.x, y: f.y + 1.1, z: f.z, shield: false });
        this.damage(f, by === f ? null : by, dmg, T.name, false);
      }
    }
    if (this.thrown.some((o) => !o.on)) this.thrown = this.thrown.filter((o) => o.on);
  }
  /** Does chalk dust hide one place from the other? */
  hidden(ax: number, ay: number, az: number, bx: number, by: number, bz: number) {
    for (const c of this.clouds) {
      if (c.t < 0.7) continue;
      const dx = bx - ax, dy = by - ay, dz = bz - az, l2 = dx * dx + dy * dy + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((c.x - ax) * dx + (c.y - ay) * dy + (c.z - az) * dz) / l2));
      if (Math.hypot(ax + dx * t - c.x, ay + dy * t - c.y, az + dz * t - c.z) < c.r * 0.8) return true;
    }
    return false;
  }

  // ---------------------------------------------------------------- the circle, the 加餐箱
  /** Seconds until the next change, and what it is. */
  timer(): { t: number; what: '' | 'wait' | 'move' } {
    const S = ZONE.steps, n = S[this.step + (this.moving ? 0 : this.time < (S[this.step]?.move ?? -1) ? 0 : 1)];
    if (!n) return { t: 0, what: '' };
    if (this.time < n.move) return { t: n.move - this.time, what: 'wait' };
    return { t: Math.max(0, n.end - this.time), what: 'move' };
  }
  private said = -1;
  private circle(_dt: number) {
    const S = ZONE.steps;
    if (this.said + 1 < S.length && this.time >= S[this.said + 1].at) {
      this.said++;
      this.next = { ...this.circles[this.said] };
      this.emit({ t: 'zone', step: this.said, phase: 'call', text: S[this.said].call });
    }
    if (this.said < 0) return;
    const s = S[this.said];
    if (!this.moving && this.step < this.said && this.time >= s.move) {
      this.step = this.said; this.moving = true; this.zone0 = { ...this.zone };
      this.emit({ t: 'zone', step: this.step, phase: 'move', text: '巡查范围开始缩小，快进圈' });
    }
    if (this.moving) {
      const k = Math.min(1, (this.time - s.move) / (s.end - s.move)), a = this.zone0, b = this.next;
      this.zone.x = a.x + (b.x - a.x) * k; this.zone.z = a.z + (b.z - a.z) * k; this.zone.r = a.r + (b.r - a.r) * k;
      if (k >= 1) { this.moving = false; this.emit({ t: 'zone', step: this.step, phase: 'end', text: '' }); }
    }
  }
  private airdrop(dt: number) {
    if (this.drops.length && this.time > this.drops[0]) {
      this.drops.shift();
      // open ground in the coming circle
      for (let i = 0; i < 60; i++) {
        const a = rnd(0, 6.28), d = Math.sqrt(Math.random()) * this.next.r * 0.8, x = this.next.x + Math.cos(a) * d, z = this.next.z + Math.sin(a) * d;
        const k = this.nav.nav.cellOf(x, -z);
        if (k < 0 || !(this.nav.nav.f[k] & 1) || this.nav.nav.clear[k] < 5) continue;
        const h = this.nav.h(k), top = this.cast.first(x, 90, z, 0, -1, 0, 120);
        if (!top || top.y > h + 0.4) continue;
        const c: Crate = { x, y: 95, z, ground: h, down: false, items: [] };
        this.crates.push(c);
        this.emit({ t: 'drop', crate: c });
        break;
      }
    }
    for (const c of this.crates) {
      if (c.down) continue;
      c.y = Math.max(c.ground, c.y - 6.5 * dt);
      if (c.y > c.ground) continue;
      c.down = true;
      const cell = this.nav.ground(c.x, -c.z);
      AIRDROP.forEach(([k, n], i) => { const a = i / AIRDROP.length * 6.283; this.lay(k, c.x + Math.cos(a) * 1.15, c.ground, c.z + Math.sin(a) * 1.15, cell, n); });
      this.emit({ t: 'dropped', crate: c });
    }
  }

  // ---------------------------------------------------------------- picking up
  private room(f: Fighter, k: ItemKey): number {
    const [a, b] = k.split(':'), g = BAG[f.bag].k;
    if (a === 'a') return Math.floor(AMMO[b as AmmoKind].max * g * 0.6) - f.ammo[b as AmmoKind];
    if (a === 'h') return Math.ceil(HEALS[b as HealId].max * g * 0.6) - f.heals[b as HealId];
    if (a === 't') return Math.ceil(THROWS[b as ThrowId].max * g * 0.6) - f.throws[b as ThrowId];
    return 1;
  }
  /** Worth having for f (0: no). What is worth it is taken in passing; a weapon only into an empty hand. */
  worth(f: Fighter, i: Item): number {
    const k = i.key, [a, b] = k.split(':');
    if (a === 'w') {
      const w = WEAPONS[b as WeaponId];
      if (w.slot === 'side') return 0;
      return !f.guns[0] || !f.guns[1] ? f.guns[0]?.id === b || f.guns[1]?.id === b ? 0 : (f.guns[0] || f.guns[1] ? 3 : 10) : 0;
    }
    if (a === 'a') {
      if (this.room(f, k) <= 0) return 0;
      const uses = f.guns.some((g, q) => g && q < 2 && WEAPONS[g.id].ammo === b);
      return uses ? (f.ammo[b as AmmoKind] < 60 ? 4 : 1.5) : !f.guns[0] ? 0.8 : f.bag && f.ammo[b as AmmoKind] < 40 ? 0.3 : 0;
    }
    if (a === 'h') return this.room(f, k) > 0 ? 2.5 : 0;
    if (a === 't') return this.room(f, k) > 0 ? 1.5 : 0;
    if (a === 's') return f.scopes.has(Number(b)) ? 0 : 1.6;
    const l = Number(k.slice(-1));
    if (k.startsWith('coat')) return l > f.coat || (l === f.coat && f.coatHp < COAT[l].hp * 0.5) ? 3 + l : 0;
    if (k.startsWith('hat')) return l > f.hat || (l === f.hat && f.hatHp < HAT[l].hp * 0.5) ? 3 + l : 0;
    return l > f.bag ? 2 + l : 0;
  }
  /** Takes it (a weapon into the free hand, else in exchange for the one held). */
  take(f: Fighter, i: Item): boolean {
    const at = this.items.indexOf(i);
    if (at < 0 || f.state !== 'ground') return false;
    const k = i.key, [a, b] = k.split(':');
    let left = 0, got = 1;
    const swapOut = (key: ItemKey) => this.lay(key, i.x, i.y, i.z, i.cell, 1);
    if (a === 'w') {
      const id = b as WeaponId;
      let s = f.guns[0] ? f.guns[1] ? (f.cur < 2 ? f.cur : 0) : 1 : 0;
      const old = f.guns[s];
      if (old) this.lay(`w:${old.id}`, i.x, i.y, i.z, i.cell, 1, old.mag);
      const w = WEAPONS[id];
      f.guns[s] = { id, mag: i.mag ?? w.mag, scope: w.scopes[0] };
      this.fit(f, f.guns[s]!);
      if (f.cur === 2 || f.cur === s) { f.cur = s; f.draw = 0.42; f.reload = 0; f.ads = 0; }
    } else if (a === 'a' || a === 'h' || a === 't') {
      const r = this.room(f, k);
      if (r <= 0) return false;
      got = Math.min(r, i.n); left = i.n - got;
      if (a === 'a') f.ammo[b as AmmoKind] += got; else if (a === 'h') f.heals[b as HealId] += got; else f.throws[b as ThrowId] += got;
    } else if (a === 's') {
      if (f.scopes.has(Number(b))) return false;
      f.scopes.add(Number(b));
      for (const g of f.guns) if (g) this.fit(f, g);
    } else {
      const l = Number(k.slice(-1));
      if (k.startsWith('coat')) { if (f.coat) swapOut(`coat${f.coat}` as ItemKey); f.coat = l; f.coatHp = COAT[l].hp; }
      else if (k.startsWith('hat')) { if (f.hat) swapOut(`hat${f.hat}` as ItemKey); f.hat = l; f.hatHp = HAT[l].hp; }
      else { if (f.bag) swapOut(`bag${f.bag}` as ItemKey); f.bag = l; }
    }
    if (left > 0) i.n = left; else this.items.splice(this.items.indexOf(i), 1);
    this.itemsRev++;
    this.emit({ t: 'pick', f, key: k, n: got });
    return true;
  }
  /** Puts something down in front of the feet: all of it (a gun with what is in it). Its new number, or -1. */
  drop(f: Fighter, k: ItemKey): number {
    const [a, b] = k.split(':'), l = Number(k.slice(-1));
    let n = 1, mag: number | undefined;
    if (a === 'w') {
      const i = f.guns.findIndex((g, q) => q < 2 && g?.id === b);
      if (i < 0) return -1;
      mag = f.guns[i]!.mag; f.guns[i] = null;
      if (f.cur === i) { f.cur = f.guns[0] ? 0 : f.guns[1] ? 1 : 2; f.draw = 0.42; f.reload = 0; f.ads = 0; }
    } else if (a === 'a') { n = f.ammo[b as AmmoKind]; f.ammo[b as AmmoKind] = 0; }
    else if (a === 'h') { if (f.heal?.id === b) f.heal = null; n = f.heals[b as HealId]; f.heals[b as HealId] = 0; }
    else if (a === 't') { n = f.throws[b as ThrowId]; f.throws[b as ThrowId] = 0; }
    else if (k.startsWith('coat')) { if (f.coat !== l) return -1; f.coat = 0; }
    else if (k.startsWith('hat')) { if (f.hat !== l) return -1; f.hat = 0; }
    else if (k.startsWith('bag')) { if (f.bag !== l) return -1; f.bag = 0; }
    else return -1;
    if (n <= 0) return -1;
    const x = f.x - Math.sin(f.yaw) * 0.6, z = f.z - Math.cos(f.yaw) * 0.6, free = this.cast.clear(f.x, f.y + 0.6, f.z, x, f.y + 0.6, z);
    this.lay(k, free ? x : f.x, f.y, free ? z : f.z, this.nav.at(f.x, -f.z, f.y, 3), n, mag);
    return this.lastItem - 1;
  }
  /** The sights a weapon can have now. */
  sights(f: Fighter, g: Gun) { const w = WEAPONS[g.id]; return w.scopes.filter((s, i) => i === 0 || s === 1 || f.scopes.has(s)); }
  private fit(f: Fighter, g: Gun) {
    const l = this.sights(f, g), w = WEAPONS[g.id];
    g.scope = g.id === 'ar' && l.includes(3) ? 3 : g.id === 'sniper' ? 6 : w.scopes[0];
  }
}
