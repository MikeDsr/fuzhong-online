import { DAY, hash } from './clock';
import { PLACE, trackLength, trackNearest, trackPoint } from './places';
import { along, type Nav, type Path } from './nav';

/**
 * Who the NPCs are and what they are up to. Owner (2026-12-12): no strict timetable; whenever you come
 * there should be people doing all sorts of things (also at night), with at most a loose rhythm.
 *
 * - Most people (students in friend groups, teachers alone) run errands: their day is cut into slots of
 *   5-9 minutes; each slot they pick somewhere to be (chat in front of the teaching building, stroll in
 *   the garden, pop into the library or canteen, leave by a gate...), walk there and stay till the slot
 *   ends. A slot depends only on itself and the one before, so any moment is worked out directly.
 * - Some are always at the same thing: laps on the track (runners and walkers), the guards at the gates,
 *   two playing basketball and two playing badminton (npc/games.ts moves those). (No cleaners: owner.)
 *
 * Everything follows from (person, absolute time): every client sees the same campus (multiplayer later;
 * the server only syncs players). Nothing here depends on the player or the frame rate.
 */
export type Role = 'student' | 'teacher' | 'guard';
export type Fixed = 'none' | 'runner' | 'lapper' | 'guard' | 'ball' | 'shuttle' | 'pong';
export type Act = 'in' | 'chat' | 'wander' | 'stand' | 'lap';

export interface Person {
  id: number;
  role: Role;
  fixed: Fixed;
  slot: number;        // fixed people: which one (lane, side, gate)
  gender: 'm' | 'f';
  hair: string;
  hairColor: string;
  top: number;         // clothing colours (teachers, guards) as 0xRRGGBB
  legs: number;
  scale: number;
  speed: number;       // walking m/s
  group: number;       // friends share errands and walk together
  member: number;
  size: number;
}

export interface State {
  visible: boolean;
  x: number; y: number;
  dx: number; dy: number;      // facing
  moving: number;              // m/s along the ground (0 = standing)
  pose: 'stand' | 'chat' | 'walk' | 'run' | 'game' | 'phone';
  talk: boolean;               // gesturing in a chat
  fade: number;
}

// ------------------------------------------------------------------ people
const HAIR_M = ['short', 'short', 'buzz', 'side'];
const HAIR_F = ['pony', 'pony', 'bob', 'long'];
const TEACHER_TOPS = [0x2a3346, 0x5a5f66, 0x3d4a3a, 0x7a6a55, 0xd9d6cf, 0x1f1f22, 0x6b3a3a, 0x3b5068];
const TEACHER_LEGS = [0x23262c, 0x2f3238, 0x4a4036, 0x1d2230];

function student(out: Person[], group: number, member: number, size: number, gender: 'm' | 'f', fixed: Fixed, slot: number) {
  const id = out.length;
  const hairs = gender === 'm' ? HAIR_M : HAIR_F;
  out.push({
    id, role: 'student', fixed, slot, gender, hair: hairs[Math.floor(hash(8, id) * hairs.length)],
    hairColor: hash(9, id) < 0.85 ? 'black' : hash(10, id) < 0.5 ? 'darkbrown' : 'brown',
    top: 0xffffff, legs: 0xffffff, scale: 0.94 + hash(11, id) * 0.1, speed: 1.2 + hash(12, id) * 0.3,
    group, member, size,
  });
}

export function makePeople(): Person[] {
  const out: Person[] = [];
  let group = 0;
  // students running errands, in friend groups of 1-4 (mostly one gender)
  let left = 84;
  while (left > 0) {
    const r = hash(1, group);
    const size = Math.min(left, r < 0.25 ? 1 : r < 0.6 ? 2 : r < 0.88 ? 3 : 4);
    const gg = hash(2, group) < 0.5 ? 'm' : 'f';
    for (let m = 0; m < size; m++) student(out, group, m, size, hash(7, out.length) < 0.85 ? gg : (gg === 'm' ? 'f' : 'm'), 'none', 0);
    left -= size;
    group++;
  }
  // always on the track: 4 runners, 3 walking laps
  for (let k = 0; k < 4; k++) student(out, group++, 0, 1, hash(30, k) < 0.6 ? 'm' : 'f', 'runner', k);
  for (let k = 0; k < 3; k++) student(out, group++, 0, 1, hash(31, k) < 0.4 ? 'm' : 'f', 'lapper', k);
  // always playing: basketball (one court), badminton (one court)
  for (let k = 0; k < 2; k++) student(out, group++, 0, 1, 'm', 'ball', k);
  for (let k = 0; k < 2; k++) student(out, group++, 0, 1, k === 0 ? 'f' : (hash(32, 1) < 0.5 ? 'm' : 'f'), 'shuttle', k);
  // teachers, one by one
  for (let k = 0; k < 10; k++) {
    const id = out.length;
    const gender = hash(20, k) < 0.5 ? 'm' : 'f';
    out.push({
      id, role: 'teacher', fixed: 'none', slot: k, gender,
      hair: gender === 'm' ? (hash(21, k) < 0.5 ? 'short' : 'side') : (hash(21, k) < 0.5 ? 'bob' : 'pony'),
      hairColor: 'black', top: TEACHER_TOPS[Math.floor(hash(22, k) * TEACHER_TOPS.length)],
      legs: TEACHER_LEGS[Math.floor(hash(23, k) * TEACHER_LEGS.length)], scale: 0.98 + hash(24, k) * 0.08,
      speed: 1.15 + hash(25, k) * 0.25, group: group++, member: 0, size: 1,
    });
  }
  // guards at the two gates
  for (let k = 0; k < 2; k++) {
    const id = out.length;
    out.push({
      id, role: 'guard', fixed: 'guard', slot: k, gender: 'm', hair: 'buzz', hairColor: 'black', top: 0x1d2a44,
      legs: 0x1a2236, scale: 1.02, speed: 1.1, group: group++, member: 0, size: 1,
    });
  }
  // always playing table tennis at the middle table (added last, so everyone above keeps their id and looks)
  for (let k = 0; k < 2; k++) student(out, group++, 0, 1, k === 0 ? 'm' : (hash(33, 1) < 0.5 ? 'm' : 'f'), 'pong', k);
  return out;
}

// ------------------------------------------------------------------ errands
interface Choice { at: string; act: Act; w: number }
const STUDENT_CHOICES: Choice[] = [
  // owner: spread out, everyone busy with something, not standing about: mostly on the move
  { at: 'porch', act: 'chat', w: 4 }, { at: 'plaza', act: 'wander', w: 9 }, { at: 'plaza', act: 'chat', w: 3 },
  { at: 'rear', act: 'wander', w: 4 }, { at: 'rear', act: 'chat', w: 2 }, { at: 'lib_plaza', act: 'wander', w: 4 },
  { at: 'garden', act: 'wander', w: 8 }, { at: 'garden', act: 'chat', w: 2 }, { at: 'platform', act: 'chat', w: 2 },
  { at: 'field', act: 'wander', w: 5 }, { at: 'track', act: 'lap', w: 6 }, { at: 'courtside', act: 'stand', w: 2 },
  { at: 'badside', act: 'stand', w: 1.5 }, { at: 'gate_in', act: 'wander', w: 3 }, { at: 'canteen_front', act: 'wander', w: 3 },
  { at: 'dorm_road', act: 'wander', w: 4 }, { at: 'east_road', act: 'wander', w: 3 }, { at: 'lib_side', act: 'wander', w: 2 },
  { at: 'west_road', act: 'wander', w: 3 },
  { at: 'teach', act: 'in', w: 5 }, { at: 'teach_r', act: 'in', w: 3 }, { at: 'library', act: 'in', w: 3 },
  { at: 'canteen', act: 'in', w: 4 }, { at: 'dorm1', act: 'in', w: 2 }, { at: 'dorm2', act: 'in', w: 2 },
  { at: 'dorm_g', act: 'in', w: 2 }, { at: 'gate_n', act: 'in', w: 2.5 }, { at: 'gate_s', act: 'in', w: 1 },
];
const TEACHER_CHOICES: Choice[] = [
  { at: 'west_road', act: 'wander', w: 2 }, { at: 'gate_in', act: 'wander', w: 2 },
  { at: 'porch', act: 'wander', w: 8 }, { at: 'plaza', act: 'wander', w: 6 }, { at: 'rear', act: 'wander', w: 3 },
  { at: 'lib_plaza', act: 'wander', w: 3 }, { at: 'garden', act: 'wander', w: 3 }, { at: 'teach', act: 'in', w: 5 },
  { at: 'library', act: 'in', w: 2 }, { at: 'canteen', act: 'in', w: 2 }, { at: 'gate_n', act: 'in', w: 1.5 },
];

/** A loose rhythm: around meals the canteen draws more, in the evening the garden and the field. */
function weight(c: Choice, hour: number) {
  let w = c.w;
  const meal = (hour >= 11.5 && hour < 13) || (hour >= 17.3 && hour < 18.7) || (hour >= 6.5 && hour < 7.5);
  if (c.at === 'canteen' && meal) w *= 4;
  if ((c.at === 'garden' || c.at === 'field') && (hour >= 18 || hour < 6)) w *= 1.8;
  if ((c.at === 'gate_n' || c.at === 'gate_s') && (hour < 8 || hour >= 21)) w *= 1.8;
  return w;
}

interface Slot { k: number; t0: number; t1: number; at: string; act: Act; tag: number }

const P = { x: 0, y: 0, dx: 0, dy: 0 };

/**
 * Turns people into positions. Paths between places are found once and shared (A* is the slow part:
 * worked out a few per frame; a person whose walk needs a path not yet known stays hidden meanwhile).
 */
export class Brain {
  private paths = new Map<string, Path | null>();
  private queue: string[] = [];
  private queued = new Set<string>();
  private job: { key: string; it: Generator<void, Path | null> } | null = null;   // the path being worked out
  private anchors = new Map<string, [number, number]>();
  private trackS0: number[] = [];
  private wand = new Map<number, { key: number; k: number; tt: number; x: number; y: number; dx: number; dy: number }>();

  constructor(private nav: Nav) {
    for (const id of Object.keys(PLACE)) {
      const pl = PLACE[id];
      this.anchors.set(id, nav.snap(pl.at[0], pl.at[1], 6, 0) ?? pl.at);
    }
    const ta = this.anchors.get('track')!;
    for (let lane = 0; lane < 8; lane++) this.trackS0[lane] = trackNearest(ta[0], ta[1], lane);
  }

  /**
   * Work on queued paths for about `ms` milliseconds. A long path is worked out in slices over several
   * frames (it used to be done in one go: a single frame could take 20+ ms, felt as a hitch).
   */
  work(ms: number) {
    const t0 = performance.now();
    while (performance.now() - t0 < ms) {
      if (!this.job) {
        const key = this.queue.shift();
        if (key === undefined) return;
        const [a, b] = key.split('>');
        const A = this.anchors.get(a)!, B = this.anchors.get(b)!;
        this.job = { key, it: this.nav.pathSteps(A[0], A[1], B[0], B[1]) };
      }
      const r = this.job.it.next();
      if (r.done) { this.paths.set(this.job.key, r.value); this.job = null; }
    }
  }
  pending() { return this.queue.length + (this.job ? 1 : 0); }

  /** A shared path, or undefined while it waits its turn (needed now: front of the queue; ahead: back). */
  private path(a: string, b: string, ahead = false): Path | null | undefined {
    const key = `${a}>${b}`;
    if (this.paths.has(key)) return this.paths.get(key);
    if (!this.queued.has(key)) {
      this.queued.add(key);
      if (ahead) this.queue.push(key); else this.queue.unshift(key);
    } else if (!ahead && this.queue[0] !== key) {
      const i = this.queue.indexOf(key);
      if (i > 0) { this.queue.splice(i, 1); this.queue.unshift(key); }
    }
    return undefined;
  }

  /** Slot k of a person's group: when, where, doing what. */
  private slot(p: Person, k: number): Slot {
    const g = p.group;
    const L = 180 + hash(40, g) * 180, off = hash(41, g) * L;
    const t0 = k * L - off;
    const hour = (((t0 % DAY) + DAY) % DAY) / 3600;
    const list = p.role === 'teacher' ? TEACHER_CHOICES : STUDENT_CHOICES;
    let total = 0;
    for (const c of list) total += weight(c, hour);
    let r = hash(42, g, k) * total, pick = list[0];
    for (const c of list) { r -= weight(c, hour); if (r <= 0) { pick = c; break; } }
    return { k, t0, t1: t0 + L, at: pick.at, act: pick.act, tag: Math.floor(hash(43, g, k) * 1e6) };
  }

  private slotAt(p: Person, T: number) {
    const L = 180 + hash(40, p.group) * 180, off = hash(41, p.group) * L;
    return Math.floor((T + off) / L);
  }

  /** A person's own spot in a slot (door or gate: its anchor; area: a walkable point by hash). */
  private spot(p: Person, s: Slot, centre = false): [number, number] {
    const pl = PLACE[s.at];
    if (pl.kind === 'door' || pl.kind === 'gate') return this.anchors.get(s.at)!;
    if (pl.kind === 'track') {                    // a lap walk starts where the path meets the track
      const r = this.lap(p, s);
      trackPoint(r.s0, r.lane, P);
      return [P.x, P.y];
    }
    const chat = s.act === 'chat';
    const who = chat ? p.group : p.id;
    const [x0, y0, x1, y1] = pl.rect!;
    let sp = this.anchors.get(s.at)!;
    for (let k = 0; k < 24; k++) {
      const x = x0 + (x1 - x0) * hash(s.tag, who, k, 1), y = y0 + (y1 - y0) * hash(s.tag, who, k, 2);
      if (this.nav.walkable(x, y, 3)) { sp = [x, y]; break; }
    }
    if (!chat || centre || p.size === 1) return sp;
    const r = 0.55 + 0.12 * p.size, a = (p.member / p.size) * Math.PI * 2 + hash(s.tag, 3) * 6.28;
    return [sp[0] + Math.cos(a) * r, sp[1] + Math.sin(a) * r];
  }

  /** Where person p is at absolute time T (seconds since 1970, Beijing), or null while paths are pending. */
  state(p: Person, T: number, out: State): State | null {
    out.visible = false; out.fade = 1; out.talk = false; out.moving = 0; out.pose = 'stand';
    out.dx = 0; out.dy = 1;
    switch (p.fixed) {
      case 'runner': case 'lapper': return this.laps(p, T, out);
      case 'guard': return this.wanderIn(p, p.slot === 0 ? 'guard_n' : 'guard_s', 0, T, 0, out);
      case 'ball': case 'shuttle': case 'pong': out.visible = true; out.pose = 'game'; return out;   // games.ts places them
    }
    const k = this.slotAt(p, T);
    const cur = this.slot(p, k), prev = this.slot(p, k - 1);
    const from = this.spot(p, prev), to = this.spot(p, cur);
    const w = this.walk(prev, cur, from, to);
    const next = this.slot(p, k + 1);
    if (next.at !== cur.at) this.path(cur.at, next.at, true);          // the next walk, worked out ahead
    if (w === undefined) return null;
    // walking there takes `need` seconds; hurry if the slot is short for it
    const speed = Math.max(p.speed, (w ? w.len : 0) / Math.max(30, cur.t1 - cur.t0 - 40));
    const need = (w ? w.len : 0) / speed;
    const dt = T - cur.t0;
    if (w && dt < need) {
      const d = dt * speed;
      this.onWalk(p, d, w, out);
      out.moving = speed; out.pose = 'walk';
      let f = 1;
      if (w.doorA) f = Math.min(f, d / 1.5);
      if (w.doorB) f = Math.min(f, (w.len - d) / 1.5);
      out.fade = Math.max(0, Math.min(1, f));
      out.visible = out.fade > 0.02;
      return out;
    }
    return this.onStay(p, cur, to, dt - need, T, out);
  }

  private lap(p: Person, s: Slot) {
    const lane = 5 + ((p.group + s.k) % 3);
    return { lane, s0: this.trackS0[lane] + (hash(s.tag, p.member) - 0.5) * 6 - p.member * 0.8, v: p.speed };
  }

  private laps(p: Person, T: number, out: State) {
    const run = p.fixed === 'runner';
    const lane = run ? 1 + p.slot : 6 + (p.slot % 2);
    const v = run ? 2.8 + hash(50, p.id) * 1.2 : 1.25 + hash(50, p.id) * 0.2;
    const L = trackLength(lane);
    trackPoint((T * v + hash(51, p.id) * L) % L, lane, P);
    out.x = P.x; out.y = P.y; out.dx = P.dx; out.dy = P.dy;
    out.moving = v; out.pose = run ? 'run' : 'walk'; out.visible = true;
    return out;
  }

  /** The walk between two slots: shared path between the places, straight bits to own spots. */
  private walk(a: Slot, b: Slot, from: [number, number], to: [number, number]) {
    const pa = PLACE[a.at], pb = PLACE[b.at];
    const s0: [number, number] = pa.kind === 'gate' ? pa.out! : from;
    const s1: [number, number] = pb.kind === 'gate' ? pb.out! : to;
    const door = (k: string) => k === 'door' || k === 'gate';
    if (a.at === b.at) {
      if (pa.kind === 'door' || pa.kind === 'gate') return null;          // stays inside / away
      const len = Math.hypot(s1[0] - s0[0], s1[1] - s0[1]);
      return { path: null as Path | null, A: s0, B: s1, s0, s1, lead0: 0, lead1: 0, len, doorA: false, doorB: false };
    }
    const path = this.path(a.at, b.at);
    if (path === undefined) return undefined;
    if (path === null) return null;
    const A = this.anchors.get(a.at)!, B = this.anchors.get(b.at)!;
    const lead0 = Math.hypot(A[0] - s0[0], A[1] - s0[1]), lead1 = Math.hypot(s1[0] - B[0], s1[1] - B[1]);
    return { path, A, B, s0, s1, lead0, lead1, len: lead0 + path.len + lead1, doorA: door(pa.kind), doorB: door(pb.kind) };
  }

  private onWalk(p: Person, s: number, w: NonNullable<ReturnType<Brain['walk']>>, out: State) {
    const seg = (a: [number, number], b: [number, number], k: number) => {
      const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      out.x = a[0] + (b[0] - a[0]) * k; out.y = a[1] + (b[1] - a[1]) * k;
      out.dx = (b[0] - a[0]) / L; out.dy = (b[1] - a[1]) / L;
    };
    if (!w.path) { seg(w.s0, w.s1, Math.min(1, s / (w.len || 1))); return; }
    if (s < w.lead0) { seg(w.s0, w.A, s / (w.lead0 || 1)); return; }
    if (s < w.lead0 + w.path.len) {
      along(w.path, s - w.lead0, P);
      // friends side by side, everyone a little off the shared line, where there is room
      const side = (p.size > 1 ? (p.member - (p.size - 1) / 2) * 0.7 : 0) + (hash(p.id, 77) - 0.5) * 0.9;
      let ox = -P.dy * side, oy = P.dx * side;
      if (!this.nav.walkable(P.x + ox, P.y + oy, 1)) { ox *= 0.3; oy *= 0.3; }
      if (!this.nav.walkable(P.x + ox, P.y + oy, 0)) { ox = 0; oy = 0; }
      out.x = P.x + ox; out.y = P.y + oy; out.dx = P.dx; out.dy = P.dy;
      return;
    }
    seg(w.B, w.s1, Math.min(1, (s - w.lead0 - w.path.len) / (w.lead1 || 1)));
  }

  private onStay(p: Person, s: Slot, at: [number, number], dt: number, T: number, out: State) {
    out.x = at[0]; out.y = at[1];
    if (s.act === 'in') return out;
    out.visible = true;
    if (s.act === 'lap') {
      const r = this.lap(p, s);
      trackPoint(r.s0 + dt * r.v, r.lane, P);
      out.x = P.x; out.y = P.y; out.dx = P.dx; out.dy = P.dy; out.moving = r.v; out.pose = 'walk';
      return out;
    }
    const chatFor = 60 + hash(s.tag, 8) * 100;
    if (s.act === 'chat' && dt > chatFor) return this.wanderIn(p, s.at, 6, dt - chatFor, s.tag, out, at);
    if (s.act === 'chat') {
      const c = this.spot(p, s, true);
      const L = Math.hypot(c[0] - at[0], c[1] - at[1]);
      if (L > 0.05) { out.dx = (c[0] - at[0]) / L; out.dy = (c[1] - at[1]) / L; }
      else { const a = hash(s.tag, p.id) * 6.28; out.dx = Math.cos(a); out.dy = Math.sin(a); }
      out.pose = 'chat';
      out.talk = Math.floor(dt / 4 + hash(p.id, s.tag) * 7) % Math.max(2, p.size + 1) === 0;
      return out;
    }
    return this.wanderIn(p, s.at, s.act === 'stand' ? 0 : 5, dt, s.tag, out, at);
  }

  /** Stand a while, walk to another walkable point of the area (within r m), stand again... */
  private wanderIn(p: Person, place: string, r: number, dt: number, tag: number, out: State, start?: [number, number]) {
    const pl = PLACE[place];
    const [x0, y0, x1, y1] = pl.rect!;
    out.visible = true;
    // fixed posts never end: count from a 10-minute boundary so the loop below stays short
    let base = 0;
    if (!start) { base = Math.floor(dt / 600) * 600; tag = Math.floor(dt / 600); dt -= base; }
    const at = start ?? this.anchors.get(place)!;
    const key = Math.floor(hash(tag, p.id, 5) * 1e9);
    let w = this.wand.get(p.id);
    if (!w || w.key !== key || dt < w.tt) {
      const a = hash(key, 9) * 6.28;
      w = { key, k: 0, tt: 0, x: at[0], y: at[1], dx: Math.cos(a), dy: Math.sin(a) };
      this.wand.set(p.id, w);
    }
    for (let guard = 0; guard < 400; guard++) {
      const pause = r > 0 ? 2 + 7 * hash(key, w.k, 3) : 6 + 14 * hash(key, w.k, 3);
      if (dt < w.tt + pause) { if (r > 0 && hash(key, w.k, 7) < 0.35 && p.role === 'student') out.pose = 'phone'; break; }
      if (r <= 0) { w.tt += pause; w.k++; const a = hash(key, w.k, 6) * 6.28; w.dx = Math.cos(a); w.dy = Math.sin(a); continue; }
      let nx = w.x, ny = w.y;
      for (let a = 0; a < 6; a++) {
        const ang = hash(key, w.k, a, 4) * Math.PI * 2, rr = 2 + hash(key, w.k, a, 5) * r * 1.6;
        const cx = Math.min(x1, Math.max(x0, w.x + Math.cos(ang) * rr)), cy = Math.min(y1, Math.max(y0, w.y + Math.sin(ang) * rr));
        if (this.nav.walkable(cx, cy, 2) && this.nav.los(w.x, w.y, cx, cy, 1)) { nx = cx; ny = cy; break; }
      }
      const L = Math.hypot(nx - w.x, ny - w.y), v = p.speed * 0.8;
      if (dt < w.tt + pause + L / v) {
        const f = (dt - w.tt - pause) * v / (L || 1);
        out.x = w.x + (nx - w.x) * f; out.y = w.y + (ny - w.y) * f;
        out.dx = L > 0.01 ? (nx - w.x) / L : w.dx; out.dy = L > 0.01 ? (ny - w.y) / L : w.dy;
        out.moving = v; out.pose = 'walk';
        return out;
      }
      if (L > 0.01) { w.dx = (nx - w.x) / L; w.dy = (ny - w.y) / L; }
      w.tt += pause + L / v; w.x = nx; w.y = ny; w.k++;
    }
    out.x = w.x; out.y = w.y; out.dx = w.dx; out.dy = w.dy;
    return out;
  }
}
