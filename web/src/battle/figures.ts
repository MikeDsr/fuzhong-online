import * as THREE from 'three';
import { FIG_SCALE, type Avatar } from '../avatar';
import { gait, newJoints, strideRate } from '../gait';
import { npcMaterial, parts, type PartSet } from '../npc/body';
import { HAIR_COLORS } from '../profile';
import { HEALS, WEAPONS } from './data';
import { HOLD, gunGeo, toyMaterial, umbrellaGeo, wornGeo } from './models';
import type { Fighter, Sim } from './sim';
import { wrap } from './sim';

/**
 * How everybody of 和平附中 stands, runs, aims, loads and falls: one skeleton for the player's own figure and for the others. The
 * feet follow the way walked, the trunk turns sideways behind the gun, both hands are really on it (two-bone reach from shoulder
 * to hand). The others are drawn as instances (npc/body.ts parts): all of them together are about thirty draw calls.
 */
const HIP = 0.86, SHY = 1.41, ELB = 0.3, HAND = 0.33, HEAD = 1.49;

/** What eases from frame to frame, per fighter. */
export class Anim {
  phase = Math.random() * 6; idle = Math.random() * 10;
  up = 0; run = 0; legYaw = 0; kick = 0; sit = 0; down = 0; land = 0; dive = 0; glide = 0; lastShot = -99; yaw = 0; j = newJoints();
  /** Set by solve(): places in the world. */
  M = { body: new THREE.Matrix4(), head: new THREE.Matrix4(), upL: new THREE.Matrix4(), foL: new THREE.Matrix4(), upR: new THREE.Matrix4(), foR: new THREE.Matrix4(),
    thL: new THREE.Matrix4(), thR: new THREE.Matrix4(), shL: new THREE.Matrix4(), shR: new THREE.Matrix4(), gun: new THREE.Matrix4(), umb: new THREE.Matrix4(), slung: [new THREE.Matrix4(), new THREE.Matrix4()], nozzle: new THREE.Vector3() };
  /** Carried on the back: which of the two, on which of the places. */
  slung = [-1, -1]; gunOn = true; umbOn = false;
}

const V = () => new THREE.Vector3(), root = new THREE.Matrix4(), U = new THREE.Matrix4(), m1 = new THREE.Matrix4(), m2 = new THREE.Matrix4();
const e = new THREE.Euler(), q = new THREE.Quaternion(), p = V(), S = V(), T = V(), D = V(), E = V(), hint = V(), bx = V(), by = V(), bz = V(), palmL = V(), palmR = V();
const lerp = (a: number, b: number, k: number) => a + (b - a) * k;
const smooth = (t: number) => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };

/** Bends an arm so that the palm reaches T from shoulder S (both in root space); hint: where the elbow points. */
function reach(Sh: THREE.Vector3, To: THREE.Vector3, hi: THREE.Vector3, up: THREE.Matrix4, fo: THREE.Matrix4) {
  D.subVectors(To, Sh);
  const d = Math.min(D.length(), ELB + HAND - 0.005);
  D.normalize();
  const a = (ELB * ELB - HAND * HAND + d * d) / (2 * d), h = Math.sqrt(Math.max(0, ELB * ELB - a * a));
  hint.copy(hi).addScaledVector(D, -hi.dot(D)).normalize();
  E.copy(Sh).addScaledVector(D, a).addScaledVector(hint, h);
  bone(Sh, E, hint, up);
  T.copy(Sh).addScaledVector(D, d);
  bone(E, T, hint, fo);
}
/** A limb piece that hangs down -y from its pivot: from A towards B, its back (+z) away from the bend. */
export function bone(A: THREE.Vector3, B: THREE.Vector3, back: THREE.Vector3, out: THREE.Matrix4) {
  by.subVectors(A, B).normalize();
  bz.copy(back).addScaledVector(by, -back.dot(by)).normalize();
  bx.crossVectors(by, bz);
  out.makeBasis(bx, by, bz).setPosition(A);
}

/** The whole figure from what the fighter does. */
export function solve(f: Fighter, a: Anim, dt: number, time: number, set: { leg: number; arm: number; knee: number }, scale: number) {
  const M = a.M, g = f.guns[f.cur], w = g ? WEAPONS[g.id] : null, hold = g ? HOLD[g.id] : null;
  const k = (r: number) => Math.min(1, dt * r);
  const air = f.state === 'dive' || f.state === 'glide', out = f.state === 'out';
  const running = f.speed > 5.2 && !f.aiming && time - f.shotT > 0.45 && f.state === 'ground';
  const want = !air && !out && f.state !== 'down' && !running && !f.heal && f.help < 0 && (f.aiming || time - f.shotT < 1.1) ? 1 : 0;
  a.up += (want - a.up) * k(want ? 16 : 7);
  a.run += ((running ? 1 : 0) - a.run) * k(10);
  a.dive += ((f.state === 'dive' ? 1 : 0) - a.dive) * k(5);
  a.glide += ((f.state === 'glide' ? 1 : 0) - a.glide) * k(6);
  a.sit += ((out ? 1 : 0) - a.sit) * k(5);
  a.down += ((f.state === 'down' ? 1 : 0) - a.down) * k(6);
  if (f.shotT !== a.lastShot) { a.lastShot = f.shotT; if (time - f.shotT < 0.2) a.kick = 1; }
  a.kick *= Math.exp(-dt * 16);
  a.land *= Math.exp(-dt * 7);
  a.idle += dt;
  // the body looks where the eyes do; running freely it turns where it runs
  a.yaw = f.yaw + wrap(f.body - f.yaw) * a.run;
  const moving = (f.state === 'ground' || f.state === 'down') && f.speed > 0.2;
  let rel = moving ? wrap(Math.atan2(-f.mx, -f.mz) - a.yaw) : 0, back = 1;
  if (Math.abs(rel) > 1.85) { rel = wrap(rel + Math.PI); back = -1; }
  a.legYaw += (Math.max(-1.1, Math.min(1.1, rel)) - a.legYaw) * k(10);
  a.phase += dt * strideRate(f.speed) * back * (moving ? 1 : 0);
  const J = gait(a.phase, moving ? f.speed : 0, a.idle, a.j);

  // ---- hips and legs
  const c = f.crouch * (1 - a.sit), drop = c * 0.37 + a.land * 0.16 + a.sit * 0.6;
  const bend = Math.acos(Math.max(0.2, (HIP - Math.min(0.5, c * 0.37 + a.land * 0.16)) / HIP));
  root.compose(p.set(f.x, f.y - drop * scale + J.bob * (1 - a.up * 0.6) * scale, f.z), q.setFromEuler(e.set(0, a.yaw, 0)), S.set(scale, scale, scale));
  if (a.dive > 0.01 || a.glide > 0.01) {                                    // lying in the air / hanging under the umbrella
    const tilt = -1.25 * a.dive - 0.12 * a.glide;
    m1.makeTranslation(0, 1, 0).multiply(m2.makeRotationX(tilt)); m2.makeTranslation(0, -1, 0);
    root.multiply(m1).multiply(m2);
  }
  const calm = 1 - Math.max(a.dive, a.glide, a.sit);
  for (const s of [-1, 1]) {
    const hip = s < 0 ? J.hipL : J.hipR, kn = s < 0 ? J.kneeL : J.kneeR, th = s < 0 ? M.thL : M.thR, sh = s < 0 ? M.shL : M.shR;
    const sw = Math.sin(a.idle * 2.1 + s) * 0.12;
    const hx = (hip * (1 - 0.35 * c) + bend * (1 + (s < 0 ? 0.25 : -0.15) * c)) * calm + a.sit * (1.45 + s * 0.06) + a.glide * (0.25 + sw + s * 0.12) + a.dive * (-0.25 + s * 0.1);
    const kx = (kn - bend * 2 * (1 + (s < 0 ? 0 : 0.1) * c)) * calm - a.sit * (0.55 + s * 0.12) - a.glide * (0.45 + sw * 0.8) - a.dive * (0.5 + sw);
    m1.makeRotationFromEuler(e.set(hx, a.legYaw * calm + s * -0.08 * c, 0, 'YXZ')).setPosition(s * set.leg, HIP, 0);
    th.multiplyMatrices(root, m1);
    m1.makeRotationX(kx).setPosition(0, set.knee, 0);
    sh.multiplyMatrices(th, m1);
  }
  e.order = 'XYZ';

  // ---- the trunk: sideways behind the gun, leaning with the look up and down
  const twist = (hold && !hold.one ? -0.62 : -0.25) * a.up - 0.22 * a.run - 0.2 * (1 - a.up) * (1 - a.run) * calm;
  const lean = f.pitch * 0.45 * a.up - (0.06 + J.lean) * calm - 0.1 * a.up - 0.18 * c + a.sit * 0.12 - a.down * 0.82;
  U.makeTranslation(0, HIP, 0).multiply(m1.makeRotationFromEuler(e.set(lean, twist, 0, 'YXZ'))).multiply(m2.makeTranslation(0, -HIP, 0));
  M.body.multiplyMatrices(root, U);
  // the head looks where one looks
  p.set(0, HEAD, 0).applyMatrix4(U);
  const hy = wrap(f.yaw - a.yaw) * (1 - a.up), hd = -0.5 * a.sit + (f.heal && f.heal.id === 'tea' ? 0.25 : 0);
  m1.makeRotationFromEuler(e.set(f.pitch * 0.75 * calm + hd + a.down * 0.55 - 0.05 * a.up + a.dive * 1.0, Math.max(-1.1, Math.min(1.1, hy)), a.up * -0.1, 'YXZ')).setPosition(p);
  M.head.multiplyMatrices(root, m1);

  // ---- the gun: at the shoulder, held low, or across the chest while running
  const r = a.run * (1 - a.up), low = (1 - a.up) * (1 - r), ub = a.up;
  const kick = a.kick * (w ? 0.3 + w.kick * 9 : 0);
  const one = hold?.one ? 1 : 0;
  // (grip in root space for the three ways of holding it)
  const gx = ub * lerp(0.1, 0.03, one) + low * 0.15 + r * 0.17, gy = ub * lerp(1.31, 1.4, one) + low * 1.08 + r * 1.12, gz = ub * lerp(-0.23, -0.5, one) + low * -0.24 + r * -0.23;
  const pit = ub * f.pitch + low * -0.42 + r * 0.42 + kick * 0.09, yw = low * 0.42 + r * 0.95, rol = r * -0.3;
  // about the shoulder with the look
  const sp = Math.sin(ub * f.pitch), cp = Math.cos(ub * f.pitch), oy = gy - 1.38, oz = gz + 0.02 + kick * 0.05 * ub;
  palmR.set(gx, 1.38 + oy * cp - oz * sp + (moving ? Math.sin(a.phase * 2) * 0.012 : Math.sin(a.idle * 1.6) * 0.004), oy * sp + oz * cp - 0.02 - Math.abs(lean) * 0.35);
  let gunPitch = pit, gunYaw = yw;
  const rl = f.reload > 0 && w ? 1 - f.reload / w.reload : -1;
  const dip = rl >= 0 ? smooth(rl * 6) * smooth((1 - rl) * 6) : 0;
  gunPitch += dip * 0.35; rolSet.v = rol - dip * 0.45;
  const care = f.help >= 0;
  const throwK = f.throwing > 0 ? 1 - f.throwing / 0.55 : -1;
  m1.makeRotationFromEuler(e.set(gunPitch, gunYaw, rolSet.v, 'YXZ')).setPosition(palmR);
  if (throwK >= 0 || f.heal || care || a.sit > 0.3) m1.makeRotationFromEuler(e.set(-0.9, 0.5, 0, 'YXZ')).setPosition(palmR.set(0.1, 1.0, -0.22));
  // both hands needed for something else: the gun hangs on the back, as the other one does all the time
  const busy = !!f.heal || care || f.state === 'down' || throwK >= 0, away = air || busy;
  a.gunOn = !!g && !away && a.sit < 0.5;
  for (let i = 0; i < 2; i++) {
    a.slung[i] = f.guns[i] && (i !== f.cur || away) ? i : -1;
    if (a.slung[i] < 0) continue;
    const s = i ? 1 : -1;
    slingM.makeRotationFromEuler(e.set(0, 0, s * -0.52)).multiply(sling90).setPosition(s * 0.09, 1.02, (f.bag ? f.bag === 2 ? 0.37 : 0.31 : f.coat ? 0.2 : 0.17) + i * 0.035);
    M.slung[i].multiplyMatrices(M.body, slingM);
  }
  a.umbOn = f.state === 'glide';
  M.gun.multiplyMatrices(root, m1);
  if (hold) { palmL.set(...hold.left); if (one) palmL.x -= 0.02; palmL.applyMatrix4(m1); } else palmL.copy(palmR);
  palmR.y -= 0.035;                                                        // (the palm's middle, a little under the grip's top)
  if (hold && dip > 0 && hold.tank) {                                         // off to the pouch and back with a full tank
    const u = Math.sin(Math.min(1, rl * 1.05) * Math.PI);
    T.set(...hold.tank.p).applyMatrix4(m1).lerp(D.set(-0.2, 0.95, -0.08), u);
    palmL.lerp(T, dip);
  }
  if (one && low + r > 0.3) palmL.lerp(T.set(-0.36, 0.86 + Math.sin(a.phase) * 0.06, -0.08 - Math.sin(a.phase) * 0.16 * (moving ? 1 : 0)), low + r);
  if (f.heal) {                                                             // towel over the hair, tea to the mouth
    const t = a.idle * 9, tea = f.heal.id === 'tea', on = smooth((HEALS[f.heal.id].time - f.heal.t) * 3);
    palmL.lerp(T.set(tea ? -0.06 : -0.12 + Math.sin(t) * 0.09, tea ? 1.56 : 1.86, tea ? -0.24 : -0.05 + Math.cos(t) * 0.06), on);
  }
  if (care) { const t = a.idle * 8; palmL.set(-0.12 + Math.sin(t) * 0.12, 0.98, -0.5 + Math.cos(t) * 0.05); palmR.set(0.14 + Math.sin(t + 1.4) * 0.12, 0.98, -0.52 + Math.cos(t + 1.4) * 0.05); }
  if (a.down > 0.01) {                                                       // on hands and knees: the hands on the ground, one after the other
    const t = Math.sin(a.phase * 1.4) * (moving ? 0.16 : 0.02), low2 = drop + 0.05;
    palmL.lerp(T.set(-0.2, low2, -0.62 - t), a.down); palmR.lerp(T.set(0.2, low2, -0.62 + t), a.down);
  }
  if (throwK >= 0) {
    const u = smooth(throwK * 1.6);
    palmR.set(0.34 - u * 0.25, 1.75 - Math.max(0, u - 0.4) * 0.7, 0.2 - u * 0.75);
  }
  if (a.sit > 0.05) { palmL.lerp(T.set(-0.16, 1.02, -0.36), a.sit); palmR.lerp(T.set(0.16, 1.02, -0.36), a.sit); }
  if (a.dive > 0.01) { palmL.lerp(T.set(-0.75, 1.35 + Math.sin(a.idle * 7) * 0.02, -0.05), a.dive); palmR.lerp(T.set(0.75, 1.35 + Math.cos(a.idle * 7) * 0.02, -0.05), a.dive); }
  if (a.glide > 0.01) { palmL.lerp(T.set(-0.02, 1.98, -0.16), a.glide); palmR.lerp(T.set(0.03, 1.86, -0.16), a.glide); }
  // ---- arms
  S.set(-set.arm, SHY, 0).applyMatrix4(U); hintL.set(-0.55, -1, 0.25);
  reach(S, palmL, hintL, m1, m2); M.upL.multiplyMatrices(root, m1); M.foL.multiplyMatrices(root, m2);
  S.set(set.arm, SHY, 0).applyMatrix4(U); hintR.set(0.75, throwK >= 0 ? 0.2 : -0.8, 0.45);
  reach(S, palmR, hintR, m1, m2); M.upR.multiplyMatrices(root, m1); M.foR.multiplyMatrices(root, m2);
  if (a.umbOn) M.umb.multiplyMatrices(root, m1.makeRotationX(0.12).setPosition(0, 1.8, -0.16));
  if (hold) M.nozzle.set(...hold.nozzle).applyMatrix4(M.gun);
}
const slingM = new THREE.Matrix4(), sling90 = new THREE.Matrix4().makeRotationX(Math.PI / 2).multiply(new THREE.Matrix4().makeRotationZ(Math.PI / 2));
const rolSet = { v: 0 }, hintL = V(), hintR = V();

/** The uniform, darker the wetter it is (the colour of the instance dims all of it). */
function wetCloth() {
  const m = npcMaterial(), was = m.onBeforeCompile;
  m.onBeforeCompile = (sh, r) => { was.call(m, sh, r); sh.vertexShader = sh.vertexShader.replace('mix( vec3( 1.0 ), instanceColor.rgb, tint )', 'instanceColor.rgb'); };
  m.customProgramCacheKey = () => 'battle-cloth';
  return m;
}

class Slot {
  mesh: THREE.InstancedMesh;
  n = 0;
  constructor(geo: THREE.BufferGeometry, mat: THREE.Material, cap: number, scene: THREE.Object3D, colours: boolean) {
    this.mesh = new THREE.InstancedMesh(geo, mat, cap);
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    if (colours) this.mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(cap * 3).fill(1), 3);
    this.mesh.frustumCulled = false; this.mesh.count = 0; this.mesh.visible = false;
    scene.add(this.mesh);
  }
  put(m: THREE.Matrix4, c?: THREE.Color) {
    if (this.n >= this.mesh.instanceMatrix.count) return;
    this.mesh.setMatrixAt(this.n, m);
    if (c) this.mesh.setColorAt(this.n, c);
    this.n++;
  }
  flush() {
    this.mesh.count = this.n; this.mesh.visible = this.n > 0;
    if (this.n) { this.mesh.instanceMatrix.needsUpdate = true; if (this.mesh.instanceColor) this.mesh.instanceColor.needsUpdate = true; }
    this.n = 0;
  }
}

export class Figures {
  readonly group = new THREE.Group();
  readonly anims: Anim[] = [];
  private sets: PartSet[] = [];
  private hair: THREE.Color[] = [];
  private slots = new Map<THREE.BufferGeometry, Slot>();
  private body = npcMaterial();
  private cloth = wetCloth();
  private toy = toyMaterial();
  private shade: Slot;
  private wet = new THREE.Color(1, 1, 1);
  private frustum = new THREE.Frustum(); private pv = new THREE.Matrix4(); private sph = new THREE.Sphere();
  private shadeTex: THREE.CanvasTexture;

  constructor(scene: THREE.Scene, private sim: Pick<Sim, 'fighters' | 'time'>) {
    scene.add(this.group);
    for (const f of sim.fighters) {
      const s = parts(f.look.gender, f.look.hair, 'uniform');
      this.sets.push(s); this.anims.push(new Anim());
      this.hair.push(new THREE.Color((HAIR_COLORS[f.look.hairColor] ?? HAIR_COLORS.black)[0]));
      if (f.bot) for (const g of [s.body, s.head, s.upper, s.fore, s.thighL, s.thighR, s.shinL, s.shinR]) this.slot(g, g === s.head ? this.body : this.cloth, 40, true);
    }
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const x = c.getContext('2d')!, g = x.createRadialGradient(32, 32, 4, 32, 32, 32);
    g.addColorStop(0, 'rgba(0,0,0,0.42)'); g.addColorStop(1, 'rgba(0,0,0,0)');
    x.fillStyle = g; x.fillRect(0, 0, 64, 64);
    this.shadeTex = new THREE.CanvasTexture(c);
    this.shade = this.slot(new THREE.PlaneGeometry(0.95, 0.95).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: this.shadeTex, transparent: true, depthWrite: false, toneMapped: false }), 20, false);
    this.shade.mesh.renderOrder = 1;
  }
  private slot(g: THREE.BufferGeometry, m: THREE.Material, cap: number, colours: boolean) {
    let s = this.slots.get(g);
    if (!s) this.slots.set(g, s = new Slot(g, m, cap, this.group, colours));
    return s;
  }
  /** Everything that may be needed later, once, so that nothing is built in the middle of a fight. */
  async warm(breathe: () => Promise<void>) {
    for (const id of Object.keys(WEAPONS) as (keyof typeof WEAPONS)[]) for (const s of WEAPONS[id].scopes) { await breathe(); this.slot(gunGeo(id, s, true), this.toy, 40, false); }
    for (const k of ['hat1', 'hat2', 'hat3', 'bag1', 'bag2', 'coat1', 'coat2', 'coat3'] as const) { await breathe(); this.slot(wornGeo(k), this.toy, 20, false); }
    this.slot(umbrellaGeo(), this.toy, 20, false);
  }

  /** me: the player's own fighter and figure (hidden: posed, for the nozzle, but not seen). far: how far others are drawn. */
  update(dt: number, camera: THREE.PerspectiveCamera, me: { id: number; avatar: Avatar; hidden: boolean }, far = 260) {
    const sim = this.sim, t = sim.time, cam = camera.position;
    this.frustum.setFromProjectionMatrix(this.pv.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const f of sim.fighters) {
      if (f.state === 'plane' || (f.state === 'out' && t - f.outT > 3.2)) continue;
      const own = f.id === me.id, a = this.anims[f.id], s = this.sets[f.id], d = Math.hypot(f.x - cam.x, f.y - cam.y, f.z - cam.z);
      if (!own) {
        if (d > far) continue;
        this.sph.center.set(f.x, f.y + 1.2, f.z); this.sph.radius = f.state === 'glide' ? 3 : 1.6;
        if (!this.frustum.intersectsSphere(this.sph)) { a.phase += dt * strideRate(f.speed); a.lastShot = f.shotT; continue; }
      }
      solve(f, a, dt, t, s.pivots, FIG_SCALE);
      const M = a.M;
      if (own) { this.wear(me.avatar, M); if (me.hidden) continue; } else {
        const h = this.hair[f.id], k = (1 - f.hp / 100) * 0.55, w = this.wet.setRGB(1 - k, 1 - k * 0.94, 1 - k * 0.82), S = this.slots;
        S.get(s.body)!.put(M.body, w); S.get(s.head)!.put(M.head, h); S.get(s.upper)!.put(M.upL, w); S.get(s.upper)!.put(M.upR, w);
        S.get(s.fore)!.put(M.foL, w); S.get(s.fore)!.put(M.foR, w); S.get(s.thighL)!.put(M.thL, w); S.get(s.thighR)!.put(M.thR, w);
        S.get(s.shinL)!.put(M.shL, w); S.get(s.shinR)!.put(M.shR, w);
      }
      const g = f.guns[f.cur];
      if (a.gunOn && g) this.slot(gunGeo(g.id, g.scope, true), this.toy, 40, false).put(M.gun);
      for (let i = 0; i < 2; i++) if (a.slung[i] >= 0) { const o = f.guns[i]!; this.slot(gunGeo(o.id, o.scope, true), this.toy, 40, false).put(M.slung[i]); }
      if (a.umbOn) this.slot(umbrellaGeo(), this.toy, 20, false).put(M.umb);
      if (f.hat) this.slot(wornGeo(`hat${f.hat}` as 'hat1'), this.toy, 20, false).put(M.head);
      if (f.coat) this.slot(wornGeo(`coat${f.coat}` as 'coat1'), this.toy, 20, false).put(M.body);
      if (f.bag) this.slot(wornGeo(`bag${f.bag}` as 'bag1'), this.toy, 20, false).put(M.body);
      if ((f.state === 'ground' || f.state === 'down') && d < 90) this.shade.put(m1.makeTranslation(f.x, f.y + 0.02, f.z));
    }
    for (const s of this.slots.values()) s.flush();
  }
  /** The skeleton on the player's own avatar (its joints are groups: their matrices are written, and let go again by release()). */
  private inv = new THREE.Matrix4();
  private wear(a: Avatar, M: Anim['M']) {
    const G = a.group;
    G.matrixAutoUpdate = false; G.matrix.copy(M.body);
    this.inv.copy(M.body).invert();
    const child = (o: THREE.Object3D, w: THREE.Matrix4) => { o.matrixAutoUpdate = false; o.matrix.multiplyMatrices(this.inv, w); };
    const limb = (o: THREE.Object3D, w: THREE.Matrix4, l: THREE.Object3D, lw: THREE.Matrix4) => { child(o, w); l.matrixAutoUpdate = false; l.matrix.copy(w).invert().multiply(lw); };
    child(a.head, M.head);
    limb(a.legL, M.thL, a.kneeL, M.shL); limb(a.legR, M.thR, a.kneeR, M.shR); limb(a.armL, M.upL, a.elbowL, M.foL); limb(a.armR, M.upR, a.elbowR, M.foR);
    G.matrixWorldNeedsUpdate = true;
  }
  static release(a: Avatar) {
    for (const o of [a.group, a.head, a.legL, a.legR, a.kneeL, a.kneeR, a.armL, a.armR, a.elbowL, a.elbowR]) o.matrixAutoUpdate = true;
  }
  dispose() {
    this.group.removeFromParent();
    for (const s of this.slots.values()) s.mesh.dispose();
    this.shade.mesh.geometry.dispose(); (this.shade.mesh.material as THREE.Material).dispose(); this.shadeTex.dispose(); this.body.dispose(); this.cloth.dispose();
  }
}
