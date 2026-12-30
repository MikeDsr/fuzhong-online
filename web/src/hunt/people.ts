import * as THREE from 'three';
import { FIG_SCALE } from '../avatar';
import { gait, newJoints, strideRate, type Joints } from '../gait';
import { npcMaterial, parts, type PartSet } from '../npc/body';
import type { Crowd } from '../npc/crowd';
import { still, type Lods } from '../lod';
import { HAIRS, HAIR_COLORS, type Look } from '../profile';

/**
 * Everybody who takes part in 抓老六: up to about a hundred figures made of the same parts as the campus' own people (npc/body.ts), drawn as
 * instances with the same lighter versions further off. What they do is decided elsewhere (moves.ts, levels/); here they get their pose.
 */
export type Pose = 'stand' | 'chat' | 'phone' | 'sit' | 'cheer' | 'guard' | 'caught' | 'wave' | 'crouch' | 'stare';
export interface Actor {
  id: number; look: Look; set: PartSet; hair: THREE.Color; top: THREE.Color | null; legs: THREE.Color | null;
  x: number; y: number; z: number; yaw: number;                 // three.js axes; yaw as the player's: 0 looks to -z
  turn: number;                                                 // the way it wants to face
  speed: number; pose: Pose; talk: boolean; scale: number;
  look2: { x: number; z: number } | null;                       // what the head turns to
  held: boolean;                                                // 木头人: nothing of it moves
  soft?: boolean;                                               // one walks through (those who follow one through narrow rooms)
  on: boolean; ring: THREE.Color | null; roll: number;          // roll: upside down etc. (晚自习)
  // own to the drawing
  j: Joints; phase: number; idle: number; head: number; nod: number; drop: number; seen: boolean;
  // own to the moving (moves.ts)
  k: number; way: Way2 | null; leg: number; asked: boolean; lane: number; pace: number; tag: string; t: number; n: number; gx: number; gz: number; dirX: number; dirZ: number; mate: Actor | null; wait: number;
}
export interface Way2 { x: Float32Array; y: Float32Array; h: Float32Array; n: number }

export const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
export const rnd = (a: number, b: number) => a + Math.random() * (b - a);
export const pick = <T>(l: readonly T[]) => l[Math.floor(Math.random() * l.length)];
export function randomLook(gender?: 'm' | 'f'): Look {
  const g = gender ?? (Math.random() < 0.5 ? 'm' : 'f');
  return { gender: g, hair: pick(HAIRS[g])[0], hairColor: Math.random() < 0.62 ? 'black' : pick(['darkbrown', 'brown']) };
}

class Slot {
  mesh: THREE.InstancedMesh; n = 0;
  constructor(geo: THREE.BufferGeometry, mat: THREE.Material, cap: number, scene: THREE.Object3D) {
    this.mesh = new THREE.InstancedMesh(geo, mat, cap);
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(cap * 3).fill(1), 3);
    this.mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.mesh.frustumCulled = false; this.mesh.count = 0; this.mesh.visible = false;
    scene.add(this.mesh); still(this.mesh);
  }
  put(m: THREE.Matrix4, c: THREE.Color) {
    if (this.n >= this.mesh.instanceMatrix.count) return;
    this.mesh.setMatrixAt(this.n, m); this.mesh.setColorAt(this.n, c); this.n++;
  }
  flush() {
    this.mesh.count = this.n; this.mesh.visible = this.n > 0;
    if (this.n) for (const [a, w] of [[this.mesh.instanceMatrix, 16], [this.mesh.instanceColor!, 3]] as [THREE.InstancedBufferAttribute, number][]) {
      a.clearUpdateRanges(); a.addUpdateRange(0, this.n * w); a.needsUpdate = true;
    }
    this.n = 0;
  }
}

const CAP = 100, FAR = 170, ERR = [0.008, 0.03];
const HEAD_Y = 1.49, ARM_Y = 1.41, LEG_Y = 0.86;
const WHITE = new THREE.Color(1, 1, 1);

export class People {
  readonly group = new THREE.Group();
  readonly list: Actor[] = [];
  private mat = npcMaterial();
  private slots = new Map<THREE.BufferGeometry, Slot>();
  private shade: Slot; private rings: Slot;
  private tex: THREE.CanvasTexture;
  private J = newJoints();
  private frustum = new THREE.Frustum(); private pv = new THREE.Matrix4(); private sph = new THREE.Sphere();
  private root = new THREE.Matrix4(); private m = new THREE.Matrix4(); private a1 = new THREE.Matrix4(); private a2 = new THREE.Matrix4();
  private q = new THREE.Quaternion(); private e = new THREE.Euler(); private v = new THREE.Vector3(); private s = new THREE.Vector3();
  private next = 1;

  constructor(scene: THREE.Scene, private crowd: Crowd, private lods: Lods | null) {
    scene.add(this.group);
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d')!, g = x.createRadialGradient(32, 32, 4, 32, 32, 32);
    g.addColorStop(0, 'rgba(0,0,0,0.4)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = g; x.fillRect(0, 0, 64, 64);
    this.tex = new THREE.CanvasTexture(c);
    const flat = (o: THREE.MeshBasicMaterialParameters) => new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, toneMapped: false, ...o });
    this.shade = new Slot(new THREE.PlaneGeometry(0.9, 0.9).rotateX(-Math.PI / 2), flat({ map: this.tex }), CAP, this.group);
    this.rings = new Slot(new THREE.RingGeometry(0.42, 0.56, 28).rotateX(-Math.PI / 2), flat({ opacity: 0.85 }), CAP, this.group);
    this.shade.mesh.renderOrder = 1; this.rings.mesh.renderOrder = 2;
  }

  /** Every hair and outfit once, so that nothing is built or sent to the graphics card in the middle of a game. */
  warm() {
    for (const g of ['m', 'f'] as const) for (const [h] of HAIRS[g]) this.need(parts(g, h, 'uniform'));
    this.need(parts('m', 'side', 'plain')); this.need(parts('f', 'bob', 'plain'));
  }
  /** Shown for the shaders' sake (ctx.shaders draws only what is there). */
  prime(on: boolean) { for (const s of [...this.slots.values(), this.shade, this.rings]) { s.mesh.count = on ? 1 : 0; s.mesh.visible = on; if (on) s.mesh.setMatrixAt(0, new THREE.Matrix4().makeScale(0, 0, 0)); } }
  private need(s: PartSet) { for (const g of [s.body, s.head, s.upper, s.fore, s.thighL, s.thighR, s.shinL, s.shinR]) this.slot(g); }
  private slot(g: THREE.BufferGeometry) {
    let s = this.slots.get(g);
    if (!s) this.slots.set(g, s = new Slot(g, this.mat, CAP * 2, this.group));
    return s;
  }

  add(x: number, y: number, z: number, look = randomLook(), staff?: { top: number; legs: number }): Actor {
    const set = parts(look.gender, look.hair, staff ? 'plain' : 'uniform');
    this.need(set);
    const a: Actor = {
      id: this.next++, look, set, hair: new THREE.Color((HAIR_COLORS[look.hairColor] ?? HAIR_COLORS.black)[0]),
      top: staff ? new THREE.Color(staff.top) : null, legs: staff ? new THREE.Color(staff.legs) : null,
      x, y, z, yaw: rnd(-3, 3), turn: 0, speed: 0, pose: 'stand', talk: false, scale: rnd(0.95, 1.04), look2: null, held: false, on: true, ring: null, roll: 0,
      j: newJoints(), phase: rnd(0, 6), idle: rnd(0, 20), head: 0, nod: 0, drop: 0, seen: false,
      k: -1, way: null, leg: 0, asked: false, lane: rnd(-0.7, 0.7), pace: rnd(1.18, 1.5), tag: '', t: 0, n: 0, gx: x, gz: z, dirX: 0, dirZ: 0, mate: null, wait: 0,
    };
    a.turn = a.yaw;
    this.list.push(a);
    return a;
  }
  relook(a: Actor, look: Look) { a.look = look; a.set = parts(look.gender, look.hair, a.top ? 'plain' : 'uniform'); this.need(a.set); a.hair.set((HAIR_COLORS[look.hairColor] ?? HAIR_COLORS.black)[0]); }
  remove(a: Actor) { const i = this.list.indexOf(a); if (i >= 0) this.list.splice(i, 1); }
  clear() { this.list.length = 0; }

  update(dt: number, camera: THREE.PerspectiveCamera) {
    this.pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(this.pv);
    const cam = camera.position, per = this.lods?.inView(camera) ?? 0;
    for (const a of this.list) {
      if (!a.on) { a.seen = false; continue; }
      if (!a.held) a.yaw += wrap(a.turn - a.yaw) * (a.seen ? Math.min(1, dt * (a.speed > 3 ? 11 : 7)) : 1);
      const d2 = (a.x - cam.x) ** 2 + (a.y - cam.y) ** 2 + (a.z - cam.z) ** 2;
      this.sph.center.set(a.x, a.y + 1, a.z); this.sph.radius = 1.4 * Math.max(1, a.scale);
      if (d2 > FAR * FAR || !this.frustum.intersectsSphere(this.sph)) { if (!a.held) a.phase += dt * strideRate(a.speed); a.seen = true; continue; }
      const allow = this.crowd.light(a.set.body) ? per * Math.sqrt(d2) : 0;
      this.pose(a, dt, allow >= ERR[1] ? 2 : allow >= ERR[0] ? 1 : 0);
      a.seen = true;
    }
    for (const s of this.slots.values()) s.flush();
    this.shade.flush(); this.rings.flush();
  }

  private pose(a: Actor, dt: number, level: number) {
    const J = this.J, j = a.j, set = a.set;
    if (!a.held) {
      a.phase += dt * strideRate(a.speed); a.idle += dt;
      gait(a.phase, a.speed, a.idle, J);
      let nod = 0, drop = 0;
      switch (a.pose) {
        case 'phone': J.shR = 0.75; J.elR = 1.75; J.shL = 0.25; J.elL = 0.9; nod = 0.4; break;
        case 'chat': if (a.talk) { J.shR = 0.95 + Math.sin(a.idle * 2.4) * 0.15; J.elR = 0.9; } break;
        case 'sit': J.hipL = J.hipR = 1.5; J.kneeL = J.kneeR = -1.5; J.shL = J.shR = 0.55; J.elL = J.elR = 1; J.bob = 0; drop = 0.39; break;
        case 'cheer': { const w = Math.sin(a.idle * 9 + a.id) * 0.18; J.shL = 2.75 + w; J.shR = 2.75 - w; J.elL = J.elR = 0.25; J.bob = Math.abs(Math.sin(a.idle * 7 + a.id)) * 0.09; break; }
        case 'caught': J.shL = J.shR = 2.6; J.elL = J.elR = 0.5; nod = 0.35; break;
        case 'wave': J.shR = 2.6 + Math.sin(a.idle * 8) * 0.25; J.elR = 0.4; break;
        case 'guard': J.shL = J.shR = -0.3; J.elL = J.elR = 0.06; break;      // (hands behind the back)
        case 'crouch': J.hipL = J.hipR = 1.25; J.kneeL = J.kneeR = -2.1; J.shL = J.shR = 1; J.elL = J.elR = 1.2; J.lean = 0.25; J.bob = 0; drop = 0.42; break;
        case 'stare': J.shL = J.shR = 0.02; J.elL = J.elR = 0.05; J.hipL = J.hipR = 0; break;
      }
      const k = a.seen ? Math.min(1, dt * 14) : 1;
      for (const key of ['hipL', 'hipR', 'kneeL', 'kneeR', 'shL', 'shR', 'elL', 'elR', 'bob', 'lean'] as const) j[key] += (J[key] - j[key]) * k;
      a.nod += (nod - a.nod) * k; a.drop += (drop - a.drop) * k;
      let want = 0;
      if (a.look2) { const h = wrap(Math.atan2(a.x - a.look2.x, a.z - a.look2.z) - a.yaw); want = Math.abs(h) > 2.2 ? 0 : Math.max(-1.2, Math.min(1.2, h)); }
      a.head += (want - a.head) * Math.min(1, dt * 7);
    }
    const sc = a.scale * FIG_SCALE;
    this.q.setFromEuler(this.e.set(-j.lean, a.yaw, a.roll, 'YXZ'));
    this.root.compose(this.v.set(a.x, a.y + j.bob - a.drop * sc, a.z), this.q, this.s.set(sc, sc, sc));
    if (a.roll) this.root.setPosition(a.x, a.y, a.z);
    const lights = level ? this.crowd.light(set.body) : null;
    const put = (g: THREE.BufferGeometry, m: THREE.Matrix4, c: THREE.Color) => { const l = lights ? this.crowd.light(g) : null; this.slot(l ? l[level - 1] : g).put(m, c); };
    put(set.body, this.root, a.top ?? WHITE);
    this.m.makeRotationFromEuler(this.e.set(a.nod, a.head, 0, 'YXZ')).setPosition(0, HEAD_Y, 0);
    put(set.head, this.a1.multiplyMatrices(this.root, this.m), a.hair);
    const { arm, leg, knee, elbow } = set.pivots;
    const limb = (up: THREE.BufferGeometry, lo: THREE.BufferGeometry, px: number, py: number, r: number, jy: number, b: number, c: THREE.Color) => {
      this.m.makeRotationX(r).setPosition(px, py, 0); this.a1.multiplyMatrices(this.root, this.m); put(up, this.a1, c);
      this.m.makeRotationX(b).setPosition(0, jy, 0); this.a2.multiplyMatrices(this.a1, this.m); put(lo, this.a2, c);
    };
    const t = a.top ?? WHITE, l = a.legs ?? WHITE;
    limb(set.upper, set.fore, -arm, ARM_Y, j.shL, elbow, j.elL, t); limb(set.upper, set.fore, arm, ARM_Y, j.shR, elbow, j.elR, t);
    limb(set.thighL, set.shinL, -leg, LEG_Y, j.hipL, knee, j.kneeL, l); limb(set.thighR, set.shinR, leg, LEG_Y, j.hipR, knee, j.kneeR, l);
    if (a.roll) return;
    this.shade.put(this.m.makeTranslation(a.x, a.y + 0.02, a.z), WHITE);
    if (a.ring) this.rings.put(this.m.makeTranslation(a.x, a.y + 0.035, a.z), a.ring);
  }

  dispose() {
    this.group.removeFromParent();
    for (const s of this.slots.values()) s.mesh.dispose();
    for (const s of [this.shade, this.rings]) { s.mesh.dispose(); s.mesh.geometry.dispose(); (s.mesh.material as THREE.Material).dispose(); }
    this.tex.dispose(); this.mat.dispose();
  }
}
