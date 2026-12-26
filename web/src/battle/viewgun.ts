import * as THREE from 'three';
import { npcMaterial, type PartSet } from '../npc/body';
import { WEAPONS } from './data';
import { bone } from './figures';
import { HOLD, gunGeo, hasDot, sightLine, tankGeo, toyMaterial } from './models';
import type { Fighter } from './sim';

/**
 * The gun before one's own eyes: aiming (on the sights) and in first person. It hangs on the camera, three times as big and three
 * times as far away as it would be (looks the same, and nothing is cut off by the camera's near plane), drawn last over a cleared
 * depth, so it never sticks into a wall. The hand has weight: the gun trails a quick turn, sways with the breath, nods with the steps.
 */
const K = 3, HAND = 0.33;
const m = new THREE.Matrix4(), g = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), p = new THREE.Vector3(), s = new THREE.Vector3(1, 1, 1);
const palm = new THREE.Vector3(), elbow = new THREE.Vector3(), back = new THREE.Vector3(), one = new THREE.Matrix4();
const smooth = (t: number) => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };
const mix = (a: number, b: number, k: number) => a + (b - a) * k;

export class ViewGun {
  readonly root = new THREE.Group();
  private gun: THREE.Mesh; private glass: THREE.Mesh; private water: THREE.Mesh; private dot: THREE.Mesh; private arms: THREE.InstancedMesh;
  private toy = toyMaterial(true); private skin = npcMaterial();
  private tanks = new Map<string, THREE.BufferGeometry>();
  private sx = 0; private sy = 0; private vx = 0; private vy = 0;                     // how far it trails the look
  private back = 0; private bv = 0; private roll = 0; private rv = 0;                 // kick: a spring
  private phase = 0; private idle = 0; private bob = 0; private fall = 0;
  /** Where the water leaves it, in the world. */
  readonly nozzle = new THREE.Vector3();

  constructor(scene: THREE.Scene, set: PartSet) {
    const over = (o: THREE.Object3D, n: number) => { o.renderOrder = 1000 + n; o.frustumCulled = false; o.layers.set(1); o.matrixAutoUpdate = false; this.root.add(o); };
    this.toy.transparent = this.skin.transparent = true;                      // (= drawn after all the rest)
    this.gun = new THREE.Mesh(gunGeo('ar', 1, false), this.toy);
    this.gun.onBeforeRender = (r) => r.clearDepth();
    this.arms = new THREE.InstancedMesh(set.fore, this.skin, 2);
    this.arms.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.water = new THREE.Mesh(this.tank('ar'), new THREE.MeshStandardMaterial({ color: 0x2f9fe6, roughness: 0.1, transparent: true, opacity: 0.9, envMapIntensity: 1.4 }));
    this.glass = new THREE.Mesh(this.tank('ar'), new THREE.MeshStandardMaterial({ color: 0xdff4ff, roughness: 0.06, transparent: true, opacity: 0.26, depthWrite: false, envMapIntensity: 2.4 }));
    this.dot = new THREE.Mesh(new THREE.CircleGeometry(0.0011, 16), new THREE.MeshBasicMaterial({ color: 0xff2a1c, transparent: true, depthTest: false, depthWrite: false, toneMapped: false, fog: false }));
    over(this.gun, 0); over(this.arms, 1); over(this.water, 2); over(this.glass, 3); over(this.dot, 4);
    this.root.visible = false;
    scene.add(this.root);
  }
  private tank(id: keyof typeof HOLD) {
    let t = this.tanks.get(id);
    if (!t) { const h = HOLD[id].tank!; this.tanks.set(id, t = tankGeo(h.r, h.l, h.axis)); }
    return t;
  }
  kick(up: number) { this.bv += 0.55 + up * 26; this.rv += (Math.random() - 0.5) * up * 60; }
  land() { this.fall = 1; }

  /** show: it is seen; dx, dy: how far the look turned this frame (radians). */
  update(dt: number, show: boolean, camera: THREE.PerspectiveCamera, f: Fighter, dx: number, dy: number, run: number) {
    // springs in small steps, whatever the frame rate
    for (let t = Math.min(dt, 0.1); t > 0; t -= 0.008) {
      const h = Math.min(t, 0.008);
      this.bv += (-this.back * 420 - this.bv * 27) * h; this.back += this.bv * h;
      this.rv += (-this.roll * 260 - this.rv * 18) * h; this.roll += this.rv * h;
    }
    const rate = Math.min(1, dt * 11), v = 1 / Math.max(dt, 1e-3);
    this.vx += (Math.max(-6, Math.min(6, dx * v)) - this.vx) * rate; this.vy += (Math.max(-6, Math.min(6, dy * v)) - this.vy) * rate;
    this.sx += (this.vx * 0.012 - this.sx) * rate; this.sy += (this.vy * 0.01 - this.sy) * rate;
    this.idle += dt; this.phase += dt * f.speed * 1.55; this.fall *= Math.exp(-dt * 7);
    this.bob += (Math.min(1, f.speed / 5) - this.bob) * Math.min(1, dt * 8);
    const G = f.guns[f.cur];
    this.root.visible = show && !!G;
    if (!show || !G) return;
    const w = WEAPONS[G.id], H = HOLD[G.id], a = smooth(f.ads), away = 1 - a;
    this.gun.geometry = gunGeo(G.id, G.scope, false);
    // held low right / before the eye; running: across the body
    const r = run * away, still = mix(1, 0.32, a) * (1 - f.crouch * 0.35), breath = Math.sin(this.idle * 1.5), b = this.bob * mix(1, 0.22, a);
    const line = sightLine(G.id, G.scope);
    p.set(mix(H.one ? 0.15 : 0.155, 0, a) + r * -0.03, mix(H.one ? -0.15 : -0.19, -line, a) + r * -0.03, mix(H.one ? -0.46 : -0.4, -H.eye - 0.16, a) + r * 0.05);
    p.x += -this.sx * mix(1, 0.35, a) + Math.sin(this.phase) * 0.011 * b; p.y += this.sy * mix(1, 0.3, a) - Math.abs(Math.cos(this.phase)) * 0.012 * b + breath * 0.0016 * still - this.fall * 0.035;
    p.z += this.back * mix(0.055, 0.034, a);
    e.set(this.back * mix(0.085, 0.012, a) - this.sy * 1.3 * away - r * 0.3 - this.fall * 0.05 + breath * 0.0018 * still, this.sx * 1.5 * away + r * 0.75, this.roll * mix(0.05, 0.02, a) - this.sx * 1.2 * away + r * 0.35 + Math.sin(this.phase) * 0.012 * b, 'YXZ');
    if (f.draw > 0) { const k = smooth(f.draw / 0.42); p.y -= k * 0.24; e.x -= k * 0.75; }
    // filling up: the gun tips over, the hand takes the tank off and brings a full one
    const rl = f.reload > 0 ? 1 - f.reload / w.reload : -1, dip = rl >= 0 ? smooth(rl * 6) * smooth((1 - rl) * 5) : 0;
    e.x += dip * 0.26; e.z -= dip * 0.42; p.x -= dip * 0.03; p.y -= dip * 0.015;
    if (f.heal || f.throwing > 0) { p.y -= 0.3; e.x -= 0.6; }
    camera.updateMatrixWorld();
    m.copy(camera.matrixWorld).multiply(g.makeScale(K, K, K));
    g.compose(p, q.setFromEuler(e), s);
    this.set(this.gun, m, g);
    this.nozzle.set(...H.nozzle).applyMatrix4(g).applyMatrix4(camera.matrixWorld);
    // the tank and what is still in it
    const T = H.tank, off = rl >= 0 ? Math.sin(Math.min(1, rl * 1.05) * Math.PI) * dip : 0;
    const tx = T ? T.p[0] - off * 0.13 : 0, ty = T ? T.p[1] - off * 0.32 : 0, tz = T ? T.p[2] + off * 0.12 : 0;
    this.glass.visible = this.water.visible = !!T;
    if (T) {
      this.glass.geometry = this.water.geometry = this.tank(G.id);
      const full = w.perRound ? G.mag / w.mag : rl > 0.5 ? 1 : G.mag / w.mag, k = Math.max(0.02, full);
      this.set(this.glass, m, one.multiplyMatrices(g, one.makeTranslation(tx, ty, tz)));
      // it sinks: smaller along the tank, lying on its bottom
      const ax = T.axis === 'y';
      one.makeTranslation(tx, ty - (ax ? (1 - k) * T.l * 0.42 : (1 - k) * T.r * 0.7), tz).multiply(new THREE.Matrix4().makeScale(0.86, ax ? 0.92 * k : 0.86 * Math.max(0.12, k), 0.86));
      this.set(this.water, m, one.multiplyMatrices(g, one));
      this.water.visible = full > 0;
    }
    // hands: the forearm comes from below, from its own side
    palm.set(0, -0.035, 0.012).applyMatrix4(g); this.arm(0, palm, 0.13, -0.19, 0.24);
    if (H.one && a < 0.05 && dip < 0.05) palm.set(-0.4, -0.7, 0.1);
    else { palm.set(H.left[0], H.left[1] - 0.012, H.left[2]); if (T && dip > 0) palm.lerp(elbow.set(tx - 0.01, ty - 0.01, tz), dip); palm.applyMatrix4(g); }
    this.arm(1, palm, -0.17, -0.2, 0.2);
    this.arms.matrix.copy(m); this.arms.matrixWorldNeedsUpdate = true; this.arms.instanceMatrix.needsUpdate = true;
    const lit = hasDot(G.id) && G.scope === 1 && f.ads > 0.55;
    this.dot.visible = lit;
    // (always in the middle of the view: that is where the water goes)
    if (lit) { one.makeTranslation(0, 0, -H.eye - 0.16 + H.scopeAt); const z = (H.eye + 0.16 - H.scopeAt) / 0.32; one.scale(back.set(z, z, z)); this.set(this.dot, m, one); }
  }
  private arm(i: number, to: THREE.Vector3, x: number, y: number, z: number) {
    elbow.set(x, y, z).normalize().multiplyScalar(HAND).add(to);
    bone(elbow, to, back.set(i ? -0.4 : 0.4, -0.2, 1), one);
    this.arms.setMatrixAt(i, one);
  }
  private set(o: THREE.Object3D, a: THREE.Matrix4, b: THREE.Matrix4) { o.matrix.multiplyMatrices(a, b); o.matrixWorldNeedsUpdate = true; }
  dispose() {
    this.root.removeFromParent();
    this.arms.dispose(); this.toy.dispose(); this.skin.dispose();
    for (const o of [this.water, this.glass, this.dot]) (o.material as THREE.Material).dispose();
    this.dot.geometry.dispose();
    for (const t of this.tanks.values()) t.dispose();
  }
}
