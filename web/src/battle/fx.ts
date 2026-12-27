import * as THREE from 'three';
import { itemRank, type ItemKey } from './data';
import { crateGeo, planeGeo, thingGeo, toyMaterial, umbrellaGeo } from './models';
import type { Sim } from './sim';

/**
 * What flies, splashes and lies about in 和平附中. Everything comes from fixed pools made before the match starts: nothing is
 * created while one plays, and each kind is one draw call. `light` (phones): fewer drops, puffs and wet marks.
 */
const m = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), s = new THREE.Vector3(), d = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1), c = new THREE.Color();
export const RANK = [0xdfe8ee, 0x5fc2ff, 0xb47bff, 0xffb02e];

function canvas(w: number, h: number, draw: (x: CanvasRenderingContext2D) => void) {
  const k = document.createElement('canvas');
  k.width = w; k.height = h;
  draw(k.getContext('2d')!);
  const t = new THREE.CanvasTexture(k);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
const soft = (a: number) => canvas(64, 64, (x) => { const g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, `rgba(255,255,255,${a})`); g.addColorStop(0.55, `rgba(255,255,255,${a * 0.45})`); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); });
const bead = () => canvas(32, 32, (x) => { const g = x.createRadialGradient(13, 12, 1, 16, 16, 15); g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.35, 'rgba(190,232,255,0.95)'); g.addColorStop(0.8, 'rgba(110,190,240,0.75)'); g.addColorStop(1, 'rgba(110,190,240,0)'); x.fillStyle = g; x.fillRect(0, 0, 32, 32); });
/** A wet mark: white = nothing; it darkens what it lies on. */
const wetMark = () => canvas(128, 128, (x) => {
  x.fillStyle = '#fff'; x.fillRect(0, 0, 128, 128);
  const blot = (a: number, b: number, r: number, k: number) => { const g = x.createRadialGradient(a, b, 0, a, b, r); g.addColorStop(0, `rgba(96,112,124,${k})`); g.addColorStop(0.72, `rgba(104,120,132,${k * 0.9})`); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.beginPath(); x.arc(a, b, r, 0, 6.3); x.fill(); };
  blot(64, 64, 34, 0.85);
  for (let i = 0; i < 26; i++) { const a = i * 2.4, r = 26 + (i * 37 % 30); blot(64 + Math.cos(a) * r, 64 + Math.sin(a) * r, 3 + (i * 13 % 9), 0.8); }
});

/** Round drops or puffs: points with their own way, life and colour. */
class Spray {
  readonly pts: THREE.Points;
  private p: Float32Array; private col: Float32Array; private vel: Float32Array; private life: Float32Array; private full: Float32Array; private a: Float32Array;
  private i = 0; private live = 0;
  constructor(private n: number, size: number, tex: THREE.Texture, private g: number, private drag: number) {
    this.p = new Float32Array(n * 3).fill(-999); this.col = new Float32Array(n * 4); this.vel = new Float32Array(n * 3); this.life = new Float32Array(n); this.full = new Float32Array(n).fill(1); this.a = new Float32Array(n);
    const b = new THREE.BufferGeometry();
    b.setAttribute('position', new THREE.BufferAttribute(this.p, 3).setUsage(THREE.DynamicDrawUsage));
    b.setAttribute('color', new THREE.BufferAttribute(this.col, 4).setUsage(THREE.DynamicDrawUsage));
    this.pts = new THREE.Points(b, new THREE.PointsMaterial({ size, map: tex, transparent: true, depthWrite: false, vertexColors: true, toneMapped: false, fog: false }));
    this.pts.frustumCulled = false; this.pts.renderOrder = 6;
  }
  add(x: number, y: number, z: number, vx: number, vy: number, vz: number, life: number, r = 1, g = 1, b = 1, a = 1) {
    const i = this.i = (this.i + 1) % this.n;
    this.p[i * 3] = x; this.p[i * 3 + 1] = y; this.p[i * 3 + 2] = z; this.vel[i * 3] = vx; this.vel[i * 3 + 1] = vy; this.vel[i * 3 + 2] = vz;
    this.life[i] = this.full[i] = life; this.a[i] = a;
    this.col[i * 4] = r; this.col[i * 4 + 1] = g; this.col[i * 4 + 2] = b; this.col[i * 4 + 3] = a;
    this.live = Math.max(this.live, life);
  }
  update(dt: number) {
    this.pts.visible = this.live > 0;
    if (this.live <= 0) return;
    this.live -= dt;
    const k = Math.exp(-this.drag * dt);
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) continue;
      this.life[i] -= dt;
      const j = i * 3;
      if (this.life[i] <= 0) { this.col[i * 4 + 3] = 0; this.p[j + 1] = -999; continue; }
      this.vel[j + 1] -= this.g * dt; this.vel[j] *= k; this.vel[j + 1] *= k; this.vel[j + 2] *= k;
      this.p[j] += this.vel[j] * dt; this.p[j + 1] += this.vel[j + 1] * dt; this.p[j + 2] += this.vel[j + 2] * dt;
      this.col[i * 4 + 3] = this.a[i] * Math.min(1, this.life[i] / this.full[i] * 1.6);
    }
    const g = this.pts.geometry.attributes;
    (g.position as THREE.BufferAttribute).needsUpdate = true; (g.color as THREE.BufferAttribute).needsUpdate = true;
  }
  dispose() { this.pts.geometry.dispose(); (this.pts.material as THREE.PointsMaterial).map?.dispose(); (this.pts.material as THREE.Material).dispose(); }
}

function inst(g: THREE.BufferGeometry, mat: THREE.Material, n: number, colours = false) {
  const o = new THREE.InstancedMesh(g, mat, n);
  o.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
  if (colours) o.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(n * 3).fill(1), 3);
  o.count = 0; o.visible = false; o.frustumCulled = false;
  return o;
}

export class Fx {
  readonly group = new THREE.Group();
  private drops: Spray; private mist: Spray;
  private jets: THREE.InstancedMesh;
  private marks: THREE.InstancedMesh; private markT: Float32Array; private markI = 0; private marksDirty = false; private MARKS: number;
  private puffs: THREE.InstancedMesh; private PUFF: number;
  private wall: THREE.Mesh; private wallTex: THREE.CanvasTexture;
  private plane: THREE.Mesh;
  private crates: THREE.InstancedMesh; private chutes: THREE.InstancedMesh;
  private balls: Record<'balloon' | 'chalk', THREE.InstancedMesh>;
  private arc: THREE.InstancedMesh; private arcRing: THREE.Mesh;
  private things = new Map<ItemKey, THREE.InstancedMesh>(); private rings: THREE.InstancedMesh;
  private rev = -1; private seenAt = new THREE.Vector3(1e9, 0, 0);
  private smokeT = 0;
  private mats: THREE.Material[] = []; private geos: THREE.BufferGeometry[] = [];

  constructor(scene: THREE.Scene, private sim: Sim, private light: boolean) {
    const G = this.group;
    scene.add(G);
    const M = <T extends THREE.Material>(x: T) => { this.mats.push(x); return x; }, B = <T extends THREE.BufferGeometry>(x: T) => { this.geos.push(x); return x; };
    this.drops = new Spray(light ? 260 : 620, 0.062, bead(), 11, 0.6);
    this.mist = new Spray(light ? 70 : 180, 0.62, soft(0.55), -0.15, 3.2);
    // the water in the air: a stretched drop
    this.jets = inst(B(new THREE.CapsuleGeometry(0.5, 1, 3, 7).rotateX(Math.PI / 2)), M(new THREE.MeshBasicMaterial({ color: 0xbfe9ff, transparent: true, opacity: 0.8, depthWrite: false, toneMapped: false, fog: false })), sim.shots.length);
    this.jets.renderOrder = 5;
    this.MARKS = light ? 70 : 200;
    this.markT = new Float32Array(this.MARKS);
    const wm = M(new THREE.MeshBasicMaterial({ map: wetMark(), blending: THREE.MultiplyBlending, premultipliedAlpha: true, transparent: true, depthWrite: false, toneMapped: false, fog: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 }));
    wm.onBeforeCompile = (sh) => { sh.fragmentShader = sh.fragmentShader.replace('#include <color_fragment>', 'diffuseColor.rgb = mix( vec3( 1.0 ), diffuseColor.rgb, vColor.r );'); };
    this.marks = inst(B(new THREE.PlaneGeometry(1, 1)), wm, this.MARKS, true);
    this.marks.renderOrder = 2;
    this.PUFF = light ? 12 : 22;
    this.puffs = inst(B(new THREE.PlaneGeometry(1, 1)), M(new THREE.MeshBasicMaterial({ map: soft(0.95), color: 0xf0efe9, transparent: true, depthWrite: false, toneMapped: false, fog: false, opacity: 0.85 })), this.PUFF * 6);
    this.puffs.renderOrder = 7;
    // the edge of the 巡查范围
    this.wallTex = canvas(256, 256, (x) => {
      const g = x.createLinearGradient(0, 0, 0, 256);
      g.addColorStop(0, 'rgba(120,200,255,0)'); g.addColorStop(0.55, 'rgba(90,175,255,0.16)'); g.addColorStop(1, 'rgba(70,150,255,0.5)');
      x.fillStyle = g; x.fillRect(0, 0, 256, 256);
      for (let i = 0; i < 26; i++) { const a = i * 97 % 256, h = 60 + i * 53 % 190, k = x.createLinearGradient(0, 256 - h, 0, 256); k.addColorStop(0, 'rgba(190,230,255,0)'); k.addColorStop(1, 'rgba(190,230,255,0.34)'); x.fillStyle = k; x.fillRect(a, 256 - h, 1 + i % 3, h); }
    });
    this.wallTex.wrapS = THREE.RepeatWrapping;
    this.wall = new THREE.Mesh(B(new THREE.CylinderGeometry(1, 1, 1, light ? 48 : 96, 1, true)), M(new THREE.MeshBasicMaterial({ map: this.wallTex, transparent: true, depthWrite: false, side: THREE.DoubleSide, toneMapped: false, fog: false })));
    this.wall.renderOrder = 4; this.wall.frustumCulled = false; this.wall.visible = false;
    this.plane = new THREE.Mesh(planeGeo(), toyMaterial());
    this.crates = inst(crateGeo(), toyMaterial(), 4); this.chutes = inst(umbrellaGeo(), toyMaterial(), 4);
    this.balls = { balloon: inst(B(new THREE.SphereGeometry(0.09, 14, 10)), M(new THREE.MeshStandardMaterial({ color: 0x2f8fe0, roughness: 0.2, envMapIntensity: 2 })), 24),
      chalk: inst(B(new THREE.BoxGeometry(0.15, 0.08, 0.1)), M(new THREE.MeshStandardMaterial({ color: 0xe8dcc4, roughness: 0.9 })), 24) };
    this.arc = inst(B(new THREE.SphereGeometry(0.035, 8, 6)), M(new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8, toneMapped: false, fog: false, depthWrite: false })), 40);
    this.arcRing = new THREE.Mesh(B(new THREE.RingGeometry(0.5, 0.6, 32).rotateX(-Math.PI / 2)), M(new THREE.MeshBasicMaterial({ color: 0x8fdcff, transparent: true, opacity: 0.9, toneMapped: false, fog: false, depthWrite: false, side: THREE.DoubleSide })));
    this.arcRing.visible = false;
    this.rings = inst(B(new THREE.CircleGeometry(0.34, 24).rotateX(-Math.PI / 2)), M(new THREE.MeshBasicMaterial({ map: canvas(64, 64, (x) => { const g = x.createRadialGradient(32, 32, 14, 32, 32, 31); g.addColorStop(0, 'rgba(255,255,255,0.16)'); g.addColorStop(0.75, 'rgba(255,255,255,0.4)'); g.addColorStop(0.88, 'rgba(255,255,255,0.95)'); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); }), transparent: true, depthWrite: false, toneMapped: false, opacity: 0.85 })), 260, true);
    this.rings.renderOrder = 3;
    G.add(this.drops.pts, this.mist.pts, this.jets, this.marks, this.puffs, this.wall, this.plane, this.crates, this.chutes, this.balls.balloon, this.balls.chalk, this.arc, this.arcRing, this.rings);
  }
  /** Every kind of thing once, before it starts. */
  async warm(keys: ItemKey[], breathe: () => Promise<void>) { for (const k of keys) { await breathe(); this.thing(k); } }
  private thing(k: ItemKey) {
    let o = this.things.get(k);
    if (!o) { this.things.set(k, o = inst(thingGeo(k), toyMaterial(), 70)); this.group.add(o); }
    return o;
  }

  // ---------------------------------------------------------------- moments
  splash(x: number, y: number, z: number, nx: number, ny: number, nz: number, big: number, mark: boolean, far: number) {
    const n = Math.round((this.light ? 5 : 11) * big * (far > 45 ? 0.4 : 1));
    for (let i = 0; i < n; i++) {
      const a = Math.random() * 6.28, r = Math.random() * 2.6 * big, u = 1.2 + Math.random() * 2.6 * big;
      this.drops.add(x + nx * 0.03, y + ny * 0.03, z + nz * 0.03, nx * u + Math.cos(a) * r, ny * u + 0.9 + Math.random() * 1.4, nz * u + Math.sin(a) * r, 0.3 + Math.random() * 0.35);
    }
    if (far < 60) this.mist.add(x + nx * 0.1, y + ny * 0.1, z + nz * 0.1, nx * 0.8, ny * 0.8 + 0.2, nz * 0.8, 0.32, 0.86, 0.95, 1, 0.5 * Math.min(1, big));
    if (mark && far < 60) this.mark(x, y, z, nx, ny, nz, 0.26 + 0.34 * big * (0.7 + Math.random() * 0.5));
  }
  mark(x: number, y: number, z: number, nx: number, ny: number, nz: number, size: number) {
    const i = this.markI = (this.markI + 1) % this.MARKS;
    q.setFromUnitVectors(Z, d.set(nx, ny, nz)).multiply(new THREE.Quaternion().setFromAxisAngle(Z, Math.random() * 6.28));
    this.marks.setMatrixAt(i, m.compose(v.set(x + nx * 0.012, y + ny * 0.012, z + nz * 0.012), q, s.set(size, size, size)));
    this.markT[i] = 16;
    this.marks.count = Math.max(this.marks.count, i + 1); this.marks.visible = true;
    this.marks.instanceMatrix.needsUpdate = true; this.marksDirty = true;
  }
  muzzle(x: number, y: number, z: number, dx: number, dy: number, dz: number, big: number) {
    const n = this.light ? 3 : 6;
    for (let i = 0; i < n; i++) { const u = 3 + Math.random() * 7, r = 1.4; this.drops.add(x, y, z, dx * u + (Math.random() - 0.5) * r, dy * u + (Math.random() - 0.3) * r, dz * u + (Math.random() - 0.5) * r, 0.18 + Math.random() * 0.2); }
    this.mist.add(x + dx * 0.12, y + dy * 0.12, z + dz * 0.12, dx * 2.4, dy * 2.4, dz * 2.4, 0.16, 0.88, 0.96, 1, 0.42 * big);
  }
  burst(x: number, y: number, z: number, balloon: boolean) {
    if (!balloon) { for (let i = 0; i < 14; i++) this.mist.add(x, y + 0.2, z, (Math.random() - 0.5) * 5, Math.random() * 3, (Math.random() - 0.5) * 5, 0.9, 0.95, 0.94, 0.9, 0.7); return; }
    for (let i = 0; i < (this.light ? 50 : 130); i++) { const a = Math.random() * 6.28, r = 2 + Math.random() * 6; this.drops.add(x, y + 0.1, z, Math.cos(a) * r, 1.5 + Math.random() * 5.5, Math.sin(a) * r, 0.45 + Math.random() * 0.6); }
    for (let i = 0; i < 12; i++) { const a = i / 12 * 6.28; this.mist.add(x, y + 0.2, z, Math.cos(a) * 5, 1 + Math.random() * 2, Math.sin(a) * 5, 0.5, 0.85, 0.95, 1, 0.75); }
    const h = this.sim.cast.first(x, y + 0.3, z, 0, -1, 0, 2.5);
    if (h) this.mark(h.x, h.y, h.z, h.nx, h.ny, h.nz, 3.4);
  }
  /** Somebody is soaked and out. */
  soak(x: number, y: number, z: number) {
    for (let i = 0; i < (this.light ? 24 : 60); i++) { const a = Math.random() * 6.28, r = Math.random() * 1.8; this.drops.add(x + Math.cos(a) * 0.2, y + 0.6 + Math.random(), z + Math.sin(a) * 0.2, Math.cos(a) * r, 1 + Math.random() * 2.5, Math.sin(a) * r, 0.5 + Math.random() * 0.4); }
    const h = this.sim.cast.first(x, y + 0.5, z, 0, -1, 0, 2);
    if (h) this.mark(h.x, h.y, h.z, h.nx, h.ny, h.nz, 1.9);
  }
  /** The way a throw would take (null: hide). */
  aim(o: { x: number; y: number; z: number; vx: number; vy: number; vz: number } | null) {
    this.arc.visible = !!o; this.arcRing.visible = false;
    if (!o) return;
    let { x, y, z, vy } = o, n = 0;
    q.identity();
    const st = 0.05, C = this.sim.cast;
    for (let i = 0; i < 80 && n < 40; i++) {
      const l = Math.hypot(o.vx, vy, o.vz) * st, L = Math.hypot(o.vx, vy, o.vz);
      const h = C.first(x, y, z, o.vx / L, vy / L, o.vz / L, l);
      if (h) { this.arcRing.position.set(h.x + h.nx * 0.03, h.y + h.ny * 0.03, h.z + h.nz * 0.03); this.arcRing.quaternion.setFromUnitVectors(d.set(0, 1, 0), v.set(h.nx, h.ny, h.nz)); this.arcRing.visible = true; break; }
      x += o.vx * st; y += vy * st; z += o.vz * st; vy -= 14 * st;
      if (i % 2) this.arc.setMatrixAt(n++, m.compose(v.set(x, y, z), q, s.setScalar(1)));
    }
    this.arc.count = n; this.arc.instanceMatrix.needsUpdate = true;
  }

  // ---------------------------------------------------------------- every frame
  update(dt: number, camera: THREE.PerspectiveCamera) {
    const sim = this.sim, cam = camera.position;
    this.drops.update(dt); this.mist.update(dt);
    // jets
    let n = 0;
    for (const o of sim.shots) {
      if (!o.on || o.d < 0.6) continue;
      const sp = Math.hypot(o.vx, o.vy, o.vz), l = Math.min(o.d - 0.3, o.w.pellets > 1 ? 0.9 : Math.max(1.7, sp * 0.011)), far = Math.hypot(o.x - cam.x, o.y - cam.y, o.z - cam.z);
      d.set(o.vx / sp, o.vy / sp, o.vz / sp);
      const t = (o.w.pellets > 1 ? 0.026 : 0.034) * (1 + far * 0.022);                    // (still to be seen far off)
      this.jets.setMatrixAt(n++, m.compose(v.set(o.x - d.x * l / 2, o.y - d.y * l / 2, o.z - d.z * l / 2), q.setFromUnitVectors(Z, d), s.set(t, t, l / 2)));
      if (!this.light && Math.random() < dt * 22 && far < 40) this.drops.add(o.x, o.y, o.z, o.vx * 0.12, o.vy * 0.12, o.vz * 0.12, 0.35);
    }
    this.jets.count = n; this.jets.visible = n > 0; if (n) this.jets.instanceMatrix.needsUpdate = true;
    // wet marks dry
    if (this.marks.visible) {
      const a = this.marks.instanceColor!.array as Float32Array;
      let any = false;
      for (let i = 0; i < this.marks.count; i++) { if (this.markT[i] > 0) { this.markT[i] -= dt; any = true; } a[i * 3] = Math.max(0, Math.min(1, this.markT[i] / 6)); }
      if (any || this.marksDirty) this.marks.instanceColor!.needsUpdate = true; else { this.marks.count = 0; this.marks.visible = false; }
      this.marksDirty = false;
    }
    // chalk dust
    n = 0;
    for (const k of sim.clouds) {
      const grow = Math.min(1, k.t / 0.9), gone = Math.min(1, (14 - k.t) / 2.5);
      for (let i = 0; i < this.PUFF && n < this.puffs.instanceMatrix.count; i++) {
        const a = i * 2.399 + k.t * 0.05, h = (i + 0.5) / this.PUFF, r = Math.sqrt(1 - (h * 2 - 1) ** 2) * k.r * 0.62 * grow;
        const w = (3.1 + (i * 7 % 5) * 0.35) * (0.35 + 0.65 * grow) * Math.max(0.01, gone);
        this.puffs.setMatrixAt(n++, m.compose(v.set(k.x + Math.cos(a) * r, k.y - 0.9 + h * k.r * 0.85 * grow, k.z + Math.sin(a) * r), camera.quaternion, s.set(w, w, w)));
      }
    }
    this.puffs.count = n; this.puffs.visible = n > 0; if (n) this.puffs.instanceMatrix.needsUpdate = true;
    // the edge
    const z = sim.zone;
    this.wall.visible = sim.step >= 0;
    if (this.wall.visible) {
      this.wall.position.set(z.x, 22, z.z); this.wall.scale.set(z.r, 66, z.r);
      this.wallTex.repeat.set(Math.max(1, Math.round(z.r * 0.6)), 1); this.wallTex.offset.x += dt * 0.02;
    }
    // the paper plane
    const p = sim.plane;
    this.plane.visible = p.on;
    if (p.on) { const w = sim.planeAt(p.s); this.plane.position.set(w.x, p.y + Math.sin(sim.time * 1.3) * 0.5, w.z); this.plane.rotation.set(Math.sin(sim.time * 0.9) * 0.02, p.yaw, Math.sin(sim.time * 0.7) * 0.06, 'YXZ'); }
    // 加餐箱
    n = 0; let u = 0;
    for (const k of sim.crates) {
      const sway = k.down ? 0 : Math.sin(sim.time * 1.4) * 0.08;
      q.setFromEuler(new THREE.Euler(sway, k.x, sway * 0.6));
      if (n < 4) this.crates.setMatrixAt(n++, m.compose(v.set(k.x, k.y, k.z), q, s.setScalar(1)));
      if (!k.down) this.chutes.setMatrixAt(u++, m.compose(v.set(k.x, k.y + 0.9, k.z), q, s.setScalar(1.7)));
    }
    this.crates.count = n; this.crates.visible = n > 0; this.crates.instanceMatrix.needsUpdate = true;
    this.chutes.count = u; this.chutes.visible = u > 0; this.chutes.instanceMatrix.needsUpdate = true;
    if ((this.smokeT -= dt) < 0) {                                            // orange smoke, to find it from afar
      this.smokeT = 0.16;
      for (const k of sim.crates) if (Math.hypot(k.x - cam.x, k.z - cam.z) < 160) this.mist.add(k.x + (Math.random() - 0.5) * 0.3, k.y + 1.1, k.z + (Math.random() - 0.5) * 0.3, 0.7, 2.6, 0.2, 2.6, 1, 0.5, 0.2, 0.85);
    }
    // thrown
    for (const id of ['balloon', 'chalk'] as const) {
      const b = this.balls[id];
      n = 0;
      for (const o of sim.thrown) if (o.id === id && n < 24) b.setMatrixAt(n++, m.compose(v.set(o.x, o.y, o.z), q.setFromEuler(new THREE.Euler(o.t * 9, o.t * 5, 0)), s.setScalar(1)));
      b.count = n; b.visible = n > 0; b.instanceMatrix.needsUpdate = true;
    }
    // whoever is wet drips
    if (Math.random() < dt * (this.light ? 8 : 20)) {
      const f = sim.fighters[Math.floor(Math.random() * sim.fighters.length)];
      if (f.state === 'ground' && f.hp < 85 && Math.random() < 1.15 - f.hp / 100 && Math.hypot(f.x - cam.x, f.z - cam.z) < 28) for (let i = 0; i < 3; i++) this.drops.add(f.x + (Math.random() - 0.5) * 0.5, f.y + 0.5 + Math.random() * 0.8, f.z + (Math.random() - 0.5) * 0.4, f.mx * f.speed * 0.6, -0.4, f.mz * f.speed * 0.6, 0.4);
    }
    this.lay(cam);
  }

  /** What lies near by (made up anew when one has walked on or something was taken). */
  private lay(cam: THREE.Vector3) {
    const sim = this.sim;
    if (this.rev === sim.itemsRev && this.seenAt.distanceToSquared(cam) < 9) return;
    this.rev = sim.itemsRev; this.seenAt.copy(cam);
    for (const o of this.things.values()) o.count = 0;
    let r = 0;
    const far = this.light ? 40 : 62;
    for (const i of sim.items) {
      const dx = i.x - cam.x, dy = i.y - cam.y, dz = i.z - cam.z;
      if (dx * dx + dz * dz > far * far || Math.abs(dy) > 26) continue;
      const o = this.thing(i.key);
      if (o.count >= o.instanceMatrix.count) continue;
      o.setMatrixAt(o.count++, m.compose(v.set(i.x, i.y + 0.01, i.z), q.setFromAxisAngle(d.set(0, 1, 0), i.spin), s.setScalar(i.key.startsWith('w:') ? 1.15 : 1.25)));
      if (r < 260 && dx * dx + dz * dz < 900) { this.rings.setMatrixAt(r, m.makeTranslation(i.x, i.y + 0.018, i.z)); this.rings.setColorAt(r++, c.set(RANK[itemRank(i.key)])); }
    }
    for (const o of this.things.values()) { o.visible = o.count > 0; if (o.count) o.instanceMatrix.needsUpdate = true; }
    this.rings.count = r; this.rings.visible = r > 0; this.rings.instanceMatrix.needsUpdate = true; this.rings.instanceColor!.needsUpdate = true;
  }
  /** All of it visible once (to have the programs ready), and back. */
  show(all: boolean, group: THREE.Object3D = this.group) {
    group.traverse((o) => { const i = o as THREE.InstancedMesh; if (all) { o.userData.was = [o.visible, i.count]; o.visible = true; if (i.isInstancedMesh && !i.count) { i.setMatrixAt(0, m.makeTranslation(0, -500, 0)); i.count = 1; } } else if (o.userData.was) { o.visible = o.userData.was[0]; if (i.isInstancedMesh) i.count = o.userData.was[1]; } });
  }
  dispose() {
    this.group.removeFromParent();
    this.group.traverse((o) => (o as THREE.InstancedMesh).isInstancedMesh && (o as THREE.InstancedMesh).dispose());
    this.drops.dispose(); this.mist.dispose();
    for (const x of this.mats) { (x as THREE.MeshBasicMaterial).map?.dispose(); x.dispose(); }
    for (const g of this.geos) g.dispose();
  }
}
