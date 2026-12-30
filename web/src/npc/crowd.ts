import * as THREE from 'three';
import { HAIR_COLORS } from '../profile';
import { gait, newJoints, strideRate, type Joints } from '../gait';
import { Brain, makePeople, type Person, type State } from './brain';
import { parts, npcMaterial, type PartSet } from './body';
import { FIG_SCALE } from '../avatar';
import { hash, nowT } from './clock';
import { BALL_R, HOOP, PONG, basketball, badminton, makeBall, makePaddle, makePongBall, makeRacket, makeShuttle, pingpong, type Play } from './games';
import { BLOCKED_LINE, GUARD_LINES, STUDENT_LINES, TEACHER_LINES } from './lines';
import type { Nav } from './nav';
import { mergeVertices } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { still, type Lods } from '../lod';

/**
 * Draws the NPCs and lets them notice you. The brain (and games.ts for the two pairs who are always
 * playing) says where everyone is; here each figure gets its pose (gait.ts for walking and running,
 * chatting with a hand up, dribbling, shooting, swinging a racket), turns its head to a player close by,
 * steps round a player in its way ("嘿，你挡住我了，同学"), and teachers say a line when you come up.
 * These touches are only visual: they never change where the brain puts anyone.
 */
const FAR = 150;
const HEAD_Y = 1.49, ARM_Y = 1.41, LEG_Y = 0.86;

interface Figure {
  p: Person;
  set: PartSet;
  hair: THREE.Color; top: THREE.Color; legs: THREE.Color;
  yaw: number; phase: number; idle: number; headYaw: number; nod: number;
  j: Joints;                  // eased joint angles
  ox: number; oz: number;     // step-aside offset (three.js x, z)
  seen: boolean; said: number; near: number; blockedSaid: number;
  x: number; y: number; z: number; visible: boolean;
  play: Play | null;
  rest: number;               // frames not to look at it: far off or indoors
  hand: THREE.Matrix4;        // right forearm (for a racket, the ball)
  handL: THREE.Matrix4;
}

/** How far (metres) the lighter figures may be off. */
const FAR_ERR = [0.008, 0.03];

class Slot {
  mesh: THREE.InstancedMesh;
  n = 0;
  constructor(geo: THREE.BufferGeometry, mat: THREE.Material, cap: number, scene: THREE.Scene) {
    this.mesh = new THREE.InstancedMesh(geo, mat, cap);
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(cap * 3).fill(1), 3);
    this.mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.mesh.frustumCulled = false;
    this.mesh.count = 0;
    scene.add(this.mesh);
    still(this.mesh);
  }
  put(m: THREE.Matrix4, c: THREE.Color) {
    this.mesh.setMatrixAt(this.n, m);
    this.mesh.setColorAt(this.n, c);
    this.n++;
  }
  flush() {
    this.mesh.count = this.n;
    this.mesh.visible = this.n > 0;      // (an empty part is skipped altogether, not set up for 0 instances)
    if (this.n) for (const [a, w] of [[this.mesh.instanceMatrix, 16], [this.mesh.instanceColor!, 3]] as [THREE.InstancedBufferAttribute, number][]) {
      a.clearUpdateRanges(); a.addUpdateRange(0, this.n * w);       // (only the people there are, not room for all)
      a.needsUpdate = true;
    }
    this.n = 0;
  }
}

function shadowTex() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d')!;
  const g = x.createRadialGradient(32, 32, 4, 32, 32, 32);
  g.addColorStop(0, 'rgba(0,0,0,0.4)');
  g.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

export class Crowd {
  readonly brain: Brain;
  readonly figs: Figure[] = [];
  private slots = new Map<THREE.BufferGeometry, Slot>();
  private far = new Map<THREE.BufferGeometry, Slot[]>();     // the same parts with fewer triangles (lighter), per level
  private level = 0;
  private shadows: Slot;
  private st: State = { visible: false, x: 0, y: 0, dx: 0, dy: 1, moving: 0, pose: 'stand', talk: false, fade: 1 };
  private target = newJoints();
  private frustum = new THREE.Frustum();
  private pv = new THREE.Matrix4();
  private bubbles: HTMLElement;
  private bubble: { fig: Figure; el: HTMLElement; until: number } | null = null;
  private lastSaid = 0;
  readonly ball = makeBall();
  readonly shuttle = makeShuttle();
  private rackets = [makeRacket(0xc23b3b), makeRacket(0x2f5fa8)];
  readonly pongBall = makePongBall();
  private paddles = [makePaddle(), makePaddle()];
  private ballPos = new THREE.Vector3();
  private dribbleU = 0;
  private ballHolder = 0;
  /** A minigame takes these figures over (hidden here; the game draws its own players). */
  paused = { ball: false, shuttle: false, pong: false };
  // scratch
  private root = new THREE.Matrix4(); private m = new THREE.Matrix4(); private t = new THREE.Matrix4();
  private t2 = new THREE.Matrix4(); private q = new THREE.Quaternion(); private e = new THREE.Euler();
  private v = new THREE.Vector3(); private s = new THREE.Vector3(); private white = new THREE.Color(1, 1, 1);
  private sph = new THREE.Sphere();

  /**
   * Parts with fewer triangles for people far off (a figure has 5000, a hundred people half a million): made in lod.ts'
   * worker, taken where they are less than LOD.px drawn pixels off.
   */
  private async lighter(lods: Lods, mat: THREE.Material, scene: THREE.Scene) {
    await Promise.all([...this.slots.keys()].map(async (g) => {
      const [a, b] = await lods.lighter(mergeVertices(g, 1e-4), FAR_ERR, 1, { normal: 0.7, uv: 60, color: 12, tint: 30 });
      const cap = this.slots.get(g)!.mesh.instanceMatrix.count;
      const s = new Slot(a, mat, cap, scene);
      this.far.set(g, [s, b === a ? s : new Slot(b, mat, cap, scene)]);
    }));
    this.lightReady = true;
  }
  private lightReady = false;
  /** The lighter versions of a part, once they are there (src/hunt/people.ts draws its own people with them). */
  light(g: THREE.BufferGeometry): [THREE.BufferGeometry, THREE.BufferGeometry] | null { const l = this.lightReady && this.far.get(g); return l ? [l[0].mesh.geometry, l[1].mesh.geometry] : null; }

  constructor(scene: THREE.Scene, private nav: Nav, readonly lods: Lods | null = null) {
    this.brain = new Brain(nav);
    const people = makePeople();
    const mat = npcMaterial();
    const uses = new Map<THREE.BufferGeometry, number>();
    const use = (g: THREE.BufferGeometry, k = 1) => uses.set(g, (uses.get(g) ?? 0) + k);
    for (const p of people) {
      const set = parts(p.gender, p.hair, p.role === 'student' ? 'uniform' : 'plain');
      use(set.body); use(set.head); use(set.upper, 2); use(set.fore, 2);
      use(set.thighL); use(set.thighR); use(set.shinL); use(set.shinR);
      this.figs.push({
        p, set, hair: new THREE.Color((HAIR_COLORS[p.hairColor] ?? HAIR_COLORS.black)[0]),
        top: new THREE.Color(p.top), legs: new THREE.Color(p.legs),
        yaw: 0, phase: hash(p.id, 3) * 6.28, idle: hash(p.id, 4) * 10, headYaw: 0, nod: 0, j: newJoints(),
        ox: 0, oz: 0, seen: false, said: -1e9, near: 0, blockedSaid: -1e9, x: 0, y: 0, z: 0, visible: false,
        play: p.fixed === 'ball' || p.fixed === 'shuttle' || p.fixed === 'pong' ? { x: 0, y: 0, dx: 0, dy: 1, moving: 0, act: 'idle', u: 0, jump: 0 } : null,
        hand: new THREE.Matrix4(), handL: new THREE.Matrix4(), rest: this.figs.length % 6,
      });
    }
    for (const [g, n] of uses) this.slots.set(g, new Slot(g, mat, n, scene));
    if (lods) void this.lighter(lods, mat, scene);
    const sh = new THREE.PlaneGeometry(0.9, 0.9).rotateX(-Math.PI / 2);
    const shm = new THREE.MeshBasicMaterial({ map: shadowTex(), transparent: true, depthWrite: false, toneMapped: false });
    this.shadows = new Slot(sh, shm, people.length, scene);
    this.shadows.mesh.renderOrder = 1;
    scene.add(this.ball, this.shuttle, ...this.rackets, this.pongBall, ...this.paddles);
    for (const r of [...this.rackets, ...this.paddles]) r.matrixAutoUpdate = false;
    this.bubbles = document.getElementById('bubbles')!;
  }

  /** Nobody on the campus (a club that needs it for itself; update() is not called meanwhile), and everybody back. */
  hide(on: boolean) {
    const all: THREE.Object3D[] = [...this.slots.values(), ...[...this.far.values()].flat(), this.shadows].map((s) => s.mesh);
    all.push(this.ball, this.shuttle, this.pongBall, ...this.rackets, ...this.paddles);
    if (on && !this.hidden) { this.hidden = new Map(all.map((o) => [o, o.visible])); for (const o of all) o.visible = false; }
    if (!on && this.hidden) { for (const [o, v] of this.hidden) o.visible = v; this.hidden = null; }
    this.bubble?.el.remove(); this.bubble = null;
  }
  private hidden: Map<THREE.Object3D, boolean> | null = null;

  /** Is the player by one of the games (to join with E)? three.js position in. */
  nearGame(pos: THREE.Vector3): 'ball' | 'shuttle' | 'pong' | null {
    const x = pos.x, y = -pos.z;
    if (!this.paused.ball && Math.abs(x - HOOP.court[0]) < 8 && y > 88.5 && y < 116.5 && Math.abs(pos.y - 0.04) < 1) return 'ball';
    if (!this.paused.shuttle && x > -125 && x < -116 && y > 178.5 && y < 195.5 && Math.abs(pos.y + 2.45) < 1) return 'shuttle';
    const [tx, ty] = PONG.table;
    if (!this.paused.pong && Math.abs(x - tx) < 3.4 && Math.abs(y - ty) < 2.2 && Math.abs(pos.y - PONG.ground) < 0.6) return 'pong';
    return null;
  }

  /** Where the visible NPCs stand (three.js), for the player's collision. */
  forEachVisible(fn: (x: number, y: number, z: number) => void) {
    for (const f of this.figs) if (f.visible) fn(f.x, f.y, f.z);
  }

  update(dt: number, camera: THREE.PerspectiveCamera, player: THREE.Vector3, active: boolean) {
    this.brain.work(this.brain.pending() > 20 ? 4 : 2);   // ms of path finding a frame (sliced: no spikes)
    const T = nowT();
    this.pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(this.pv);
    const cam = camera.position, per = this.lods?.inView(camera) ?? 0;
    const now = performance.now();
    for (const r of [...this.rackets, ...this.paddles]) r.visible = false;
    for (const f of this.figs) {
      f.visible = false;
      if (f.rest > 0) { f.rest--; continue; }      // (nobody sees them: where they are is asked again a few frames later)
      let st = this.brain.state(f.p, T, this.st);
      if (st && f.play) st = this.game(f, T, st);
      if (!st || !st.visible || st.fade < 0.5) { f.seen = false; if (!f.play) f.rest = 5; continue; }
      let x = st.x, z = -st.y;
      const d2 = (x - cam.x) ** 2 + (z - cam.z) ** 2;
      if (d2 > FAR * FAR) { f.seen = false; if (!f.play && d2 > (FAR + 15) ** 2) f.rest = 9; continue; }
      // a player in the way: step aside (eased); someone walking says so
      const px = player.x - x, pz = player.z - z, pd = Math.hypot(px, pz);
      let wantX = 0, wantZ = 0;
      const sameLevel = Math.abs(player.y - this.nav.height(st.x, st.y)) < 1.5;
      if (!f.play && pd < 0.95 && sameLevel) {
        const k = (0.95 - pd) / (pd || 1);
        wantX = -px * k; wantZ = -pz * k;
        const ahead = (px * st.dx - pz * st.dy) / (pd || 1);      // player in front of a walker
        if (active && st.moving > 0 && ahead > 0.4) this.say(f, now, BLOCKED_LINE, true);
      }
      const ease = Math.min(1, dt * 6);
      f.ox += (wantX - f.ox) * ease; f.oz += (wantZ - f.oz) * ease;
      x += f.ox; z += f.oz;
      const y = f.p.fixed === 'pong' ? PONG.ground : this.nav.height(x, -z);
      f.x = x; f.y = y; f.z = z; f.visible = true;
      this.sph.center.set(x, y + 1, z); this.sph.radius = 1.4;
      const inView = this.frustum.intersectsSphere(this.sph);
      const want = Math.atan2(-st.dx, st.dy);
      if (!f.seen) f.yaw = want;
      let dy = want - f.yaw;
      dy = Math.atan2(Math.sin(dy), Math.cos(dy));
      f.yaw += dy * Math.min(1, dt * (f.play ? 10 : 7));
      f.seen = true;
      // noticing the player: head turns to a player within 5 m; teachers (and some others) speak
      const close = active && pd < 5 && sameLevel && st.pose !== 'run' && !f.play;
      let hw = 0;
      if (close) {
        const ang = Math.atan2(-px, -pz) - f.yaw;
        hw = Math.atan2(Math.sin(ang), Math.cos(ang));
        hw = Math.abs(hw) > 1.9 ? 0 : Math.max(-1.1, Math.min(1.1, hw));
      }
      f.headYaw += (hw - f.headYaw) * Math.min(1, dt * 5);
      const near = close && pd < (f.p.role === 'teacher' ? 4.5 : 2.6);
      if (near && now - f.near > 8000) this.maybeSay(f, now);
      if (near) f.near = now;
      if (!inView && !f.play) continue;
      const allow = this.lightReady ? per * Math.sqrt(d2) : 0;
      this.level = allow >= FAR_ERR[1] ? 2 : allow >= FAR_ERR[0] ? 1 : 0;
      this.pose(f, st, dt, x, y, z);
    }
    for (const s of this.slots.values()) s.flush();
    if (this.lightReady) for (const [a, b] of this.far.values()) { a.flush(); if (b !== a) b.flush(); }
    this.shadows.flush();
    this.updateBubble(camera, now);
  }

  /** The two who are always playing: their place comes from games.ts. */
  private game(f: Figure, T: number, st: State): State | null {
    const pl = f.play!;
    const ball = f.p.fixed === 'ball', pong = f.p.fixed === 'pong';
    if (ball ? this.paused.ball : pong ? this.paused.pong : this.paused.shuttle) { st.visible = false; if (pong && f.p.slot === 0) this.pongBall.visible = false; return st; }
    if (pong) {
      pingpong(T, f.p.slot, pl, this.pongBall);
    } else if (ball) {
      this.dribbleU = (T * 1.8) % 1;
      this.ballHolder = Math.floor(T / 9) % 2;
      basketball(T, f.p.slot, pl, this.ballPos);
      if (f.p.slot === 0) this.ball.position.copy(this.ballPos);
    } else {
      badminton(T, f.p.slot, pl, this.shuttle);
    }
    st.visible = true; st.fade = 1;
    st.x = pl.x; st.y = pl.y; st.dx = pl.dx; st.dy = pl.dy; st.moving = pl.moving;
    st.pose = pl.act === 'run' ? 'run' : 'game';
    return st;
  }

  private pose(f: Figure, st: State, dt: number, x: number, y: number, z: number) {
    const p = f.p, set = f.set, J = this.target, pl = f.play;
    f.phase += dt * strideRate(st.moving);
    f.idle += dt;
    gait(f.phase, st.moving, f.idle, J);
    let jump = 0, armsUp = 0, nod = 0;
    if (st.pose === 'phone') {                     // looking at a phone held in the right hand
      J.shR = 0.75; J.elR = 1.75; J.shL = 0.25; J.elL = 0.9; nod = 0.4;
    } else if (st.pose === 'chat') {
      if (st.talk) { J.shR = 0.95 + Math.sin(f.idle * 2.4) * 0.15; J.elR = 0.9; }
    } else if (pl) {
      jump = pl.jump;
      switch (pl.act) {
        case 'dribble': {                          // right hand pumping the ball at the hip, knees bent
          const b = Math.cos(this.dribbleU * Math.PI * 2);
          J.shR = 0.3 + 0.12 * b; J.elR = 0.75 - 0.3 * b;
          J.kneeL -= 0.25; J.kneeR -= 0.25; J.hipL += 0.2; J.hipR += 0.2; J.lean += 0.15;
          break;
        }
        case 'shoot': armsUp = Math.min(1, pl.u * 2.2); J.kneeL -= 0.3 * (1 - armsUp); J.kneeR -= 0.3 * (1 - armsUp); break;
        case 'guard': J.shL = J.shR = 0.5; J.elL = J.elR = 0.3; J.kneeL -= 0.35; J.kneeR -= 0.35; J.hipL += 0.3; J.hipR += 0.3;
          if (pl.jump > 0.05) armsUp = 1; break;
        case 'ready': J.shR = 0.9; J.elR = 1.2; J.shL = 0.5; J.elL = 0.6; J.kneeL -= 0.25; J.kneeR -= 0.25; J.hipL += 0.2; J.hipR += 0.2; break;
        case 'pready': J.shR = 0.55; J.elR = 1.35; J.shL = 0.45; J.elL = 0.9; J.kneeL -= 0.3; J.kneeR -= 0.3; J.hipL += 0.25; J.hipR += 0.25; J.lean += 0.12; break;
        case 'drive': {                            // table tennis: bat back low, then up and through in front
          const u = pl.u;
          J.shR = u < 0.35 ? 0.55 - u / 0.35 * 0.8 : -0.25 + (u - 0.35) / 0.65 * 1.75;
          J.elR = u < 0.35 ? 1.35 - u / 0.35 * 0.45 : 0.9 + (u - 0.35) / 0.65 * 0.8;
          J.shL = 0.45; J.elL = 0.9; J.kneeL -= 0.3; J.kneeR -= 0.3; J.hipL += 0.25; J.hipR += 0.25; J.lean += 0.12;
          break;
        }
        case 'swing': {                            // back, over the head, through
          const u = pl.u;
          J.shR = u < 0.45 ? 0.9 + u / 0.45 * 2.0 : 2.9 - (u - 0.45) / 0.55 * 3.2;
          J.elR = u < 0.45 ? 1.2 + u : 1.65 - (u - 0.45) * 2.6;
          J.shL = 1.2; J.elL = 0.6;
          break;
        }
      }
    }
    if (armsUp > 0) { J.shL = J.shR = 0.6 + 2.3 * armsUp; J.elL = J.elR = 0.3 + 0.4 * (1 - armsUp); }
    const k = Math.min(1, dt * 14);
    const j = f.j;
    for (const key of ['hipL', 'hipR', 'kneeL', 'kneeR', 'shL', 'shR', 'elL', 'elR', 'bob', 'lean'] as const) j[key] += (J[key] - j[key]) * k;
    const sc = p.scale * FIG_SCALE;
    this.q.setFromEuler(this.e.set(-j.lean, f.yaw, 0, 'YXZ'));
    this.root.compose(this.v.set(x, y + j.bob + jump, z), this.q, this.s.set(sc, sc, sc));
    const put = (g: THREE.BufferGeometry, m: THREE.Matrix4, c: THREE.Color) => (this.level ? this.far.get(g)![this.level - 1] : this.slots.get(g)!).put(m, c);
    put(set.body, this.root, f.top);
    f.nod += (nod - f.nod) * k;
    this.m.makeRotationFromEuler(this.e.set(f.nod, f.headYaw, 0, 'YXZ')).setPosition(0, HEAD_Y, 0);
    put(set.head, this.t.multiplyMatrices(this.root, this.m), f.hair);
    const { arm: ax, leg: lx, knee, elbow } = set.pivots;
    const limb = (upper: THREE.BufferGeometry, lower: THREE.BufferGeometry, px: number, py: number, a: number,
      jy: number, b: number, c: THREE.Color, keep?: THREE.Matrix4) => {
      this.m.makeRotationX(a).setPosition(px, py, 0);
      this.t.multiplyMatrices(this.root, this.m);
      put(upper, this.t, c);
      this.m.makeRotationX(b).setPosition(0, jy, 0);
      this.t2.multiplyMatrices(this.t, this.m);
      put(lower, this.t2, c);
      if (keep) keep.copy(this.t2);
    };
    limb(set.upper, set.fore, -ax, ARM_Y, j.shL, elbow, j.elL, f.top, f.handL);
    limb(set.upper, set.fore, ax, ARM_Y, j.shR, elbow, j.elR, f.top, f.hand);
    limb(set.thighL, set.shinL, -lx, LEG_Y, j.hipL, knee, j.kneeL, f.legs);
    limb(set.thighR, set.shinR, lx, LEG_Y, j.hipR, knee, j.kneeR, f.legs);
    if (p.fixed === 'ball' && pl && this.ballHolder === p.slot && (pl.act === 'dribble' || pl.act === 'shoot')) {
      // the ball stays at the hands: bounced from the right palm to the floor, or held in both above the head
      const hR = this.v.set(0, -0.39, 0).applyMatrix4(f.hand).clone();
      if (pl.act === 'dribble') {
        const top = hR.y - BALL_R, floor = HOOP.ground + BALL_R;
        const k = Math.abs(Math.cos(this.dribbleU * Math.PI));
        this.ball.position.set(hR.x, floor + (top - floor) * k, hR.z);
      } else {
        const hL = this.s.set(0, -0.39, 0).applyMatrix4(f.handL);
        this.ball.position.copy(hR).add(hL).multiplyScalar(0.5);
        this.ball.position.y += 0.08;
      }
    }
    if (p.fixed === 'shuttle') {                  // the racket in the right hand, head along the forearm
      const r = this.rackets[p.slot];
      this.m.makeRotationX(Math.PI).setPosition(0, -0.31, -0.02);
      r.matrix.multiplyMatrices(f.hand, this.m);
      r.matrixWorldNeedsUpdate = true;
      r.visible = true;
    }
    if (p.fixed === 'pong') {                     // the bat in the right hand
      const r = this.paddles[p.slot];
      this.m.makeRotationX(Math.PI).setPosition(0, -0.31, -0.02);
      r.matrix.multiplyMatrices(f.hand, this.m);
      r.matrixWorldNeedsUpdate = true;
      r.visible = true;
    }
    this.m.makeTranslation(x, y + 0.02, z);
    this.shadows.put(this.m, this.white);
  }

  private say(f: Figure, now: number, text: string, force = false) {
    if (!force && (now - f.said < 30000 || now - this.lastSaid < 4000)) return;
    if (force && now - f.blockedSaid < 6000) return;
    if (force) f.blockedSaid = now;
    f.said = now; this.lastSaid = now;
    this.bubble?.el.remove();
    const el = document.createElement('div');
    el.className = 'bubble' + (f.p.role === 'teacher' ? ' teacher' : '');
    el.textContent = text;
    this.bubbles.appendChild(el);
    this.bubble = { fig: f, el, until: now + 3200 };
  }

  private maybeSay(f: Figure, now: number) {
    const role = f.p.role;
    if (role !== 'teacher' && hash(f.p.id, Math.floor(now / 60000)) > 0.35) return;   // others: sometimes
    const lines = role === 'teacher' ? TEACHER_LINES : role === 'guard' ? GUARD_LINES : STUDENT_LINES;
    this.say(f, now, lines[Math.floor(Math.random() * lines.length)]);
  }

  private updateBubble(camera: THREE.PerspectiveCamera, now: number) {
    const b = this.bubble;
    if (!b) return;
    if (now > b.until || !b.fig.visible) { b.el.remove(); this.bubble = null; return; }
    this.v.set(b.fig.x, b.fig.y + 2.05 * b.fig.p.scale * FIG_SCALE, b.fig.z).project(camera);
    b.el.style.display = this.v.z > 1 ? 'none' : '';
    b.el.style.transform = `translate(-50%, -100%) translate(${(this.v.x * 0.5 + 0.5) * innerWidth}px, ${(-this.v.y * 0.5 + 0.5) * innerHeight}px)`;
    b.el.style.opacity = String(Math.min(1, (b.until - now) / 400));
  }
}
