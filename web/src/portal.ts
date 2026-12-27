import * as THREE from 'three';
import { PERF_OFF } from './perf';

/**
 * Inside a hall with windows (体育馆) three.js drew the whole campus behind the walls, and the floor mirror drew it once more. A line of
 * sight can leave the hall only through a hole in its walls, so before each render, with that render's own camera, what stands
 * outside is left out unless it meets the pyramid from the eye through one of the holes. The picture is the same.
 * The holes come with the bake (bake.json frame.holes, gym_plan.openings: the hall's frame, on the walls' inner faces).
 * Left out by the layer mask, not by `visible`: that one belongs to the game. Never left out: doors, people, the sky.
 */
export interface HallFrame { o: number[]; x: number[]; w: number; l: number; holes?: [string, number, number, number, number, number][] }

const SLACK = 0.06;                      // metres a hole is taken larger on every side
interface Hole { p: THREE.Vector3[]; n: THREE.Vector3; box: THREE.Box3; part?: number }
/** All holes of one wall face together: one large hole round them, asked first. */
interface Wall { all: Hole; holes: Hole[]; at: number; n: number }
/** A building with holes given as they are (图书馆, 科技馆, 小会议厅; bake.json frame.windows, blender/campus/holes.py): x0, y0, x1, y1, z0, z1, the way out
 * nx, ny, and the part of the building whose walls they are in. `inside`: whether an eye there can see out through them alone. */
export type Window8 = [number, number, number, number, number, number, number, number, number];
export interface Space { inside: (x: number, y: number, z: number) => boolean; open: (part: number) => boolean }
interface Place extends Space { walls: Wall[]; count: number }
interface Thing { o: THREE.Object3D; box: THREE.Box3; mask: number }

class Portals {
  private things: Thing[] = [];
  private holes: Hole[] = [];
  private walls: Wall[] = [];
  private seen: Wall[] = [];             // the walls with a hole in view
  private f: HallFrame | null = null;
  private places: Place[] = [];
  /** Per hole in view (and per wall, behind them) five planes, 20 numbers: the pyramid's sides and the wall itself, pointing inwards. */
  private pl = new Float64Array(0);
  private q = new THREE.Plane();
  private n = 0;
  private most = 0;                      // holes of the building with the most of them
  private hid = false;
  private eye = new THREE.Vector3();
  private fr = new THREE.Frustum();
  private pm = new THREE.Matrix4();
  private v = new THREE.Vector3();
  /** On for this render: ask sees(). */
  on = false;
  /** (for the tests) */
  enabled = !PERF_OFF;
  stats = { things: 0, out: 0, holes: 0 };

  private scene: THREE.Scene | null = null;
  private rim: THREE.Mesh | null = null;

  install(scene: THREE.Scene) {
    this.scene = scene;
    const prev = scene.onBeforeRender;
    scene.onBeforeRender = (...a: any[]) => { (prev as (...x: any[]) => void).apply(scene, a); this.look(a[2] as THREE.Camera); };
  }

  /** What stands still outside. */
  add(root: THREE.Object3D) {
    root.updateMatrixWorld(true);
    const v = new THREE.Vector3();
    root.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || (m as any).isInstancedMesh || (m as any).isBatchedMesh) return;
      for (let p: THREE.Object3D | null = m; p; p = p.parent) if (p.name.startsWith('door_')) return;
      const g = m.geometry, box = new THREE.Box3();
      if (g.boundingBox) box.copy(g.boundingBox);        // (chunk.ts: a piece's own)
      else if (g.index) for (let i = 0, p = g.attributes.position; i < g.index.count; i++) box.expandByPoint(v.fromBufferAttribute(p, g.index.getX(i)));
      else { g.computeBoundingBox(); box.copy(g.boundingBox!); }
      this.box(m, box.applyMatrix4(m.matrixWorld));
    });
  }
  box(o: THREE.Object3D, box: THREE.Box3) { this.things.push({ o, box, mask: o.layers.mask }); this.stats.things = this.things.length; }
  drop(o: THREE.Object3D) { this.things = this.things.filter((t) => t.o !== o); this.stats.things = this.things.length; }

  /** The hall (Blender coordinates, as in bake.json). */
  hall(f: HallFrame) {
    this.f = f;
    const [ox, oy, oz] = f.o, [ux, uy] = f.x;
    const at = (x: number, y: number, z: number) => new THREE.Vector3(ox + ux * x - uy * y, oz + z, -(oy + uy * x + ux * y));
    const hole = ([axis, c, a0, b0, z0, z1]: [string, number, number, number, number, number]): Hole => {
      const a = a0 - SLACK, b = b0 + SLACK, lo = z0 - SLACK, hi = z1 + SLACK;
      const p = axis === 'x' ? [at(a, c, lo), at(b, c, lo), at(b, c, hi), at(a, c, hi)] : [at(c, a, lo), at(c, b, lo), at(c, b, hi), at(c, a, hi)];
      const mid = p[0].clone().add(p[2]).multiplyScalar(0.5), n = p[1].clone().sub(p[0]).cross(p[3].clone().sub(p[0])).normalize();
      if (n.dot(at(f.w / 2, f.l / 2, z0).sub(mid).setY(0)) > 0) n.negate();                 // out of the hall
      return { p, n, box: new THREE.Box3().setFromPoints(p) };
    };
    const by = new Map<string, [string, number, number, number, number, number][]>();
    for (const h of f.holes ?? []) { const k = `${h[0]} ${h[1]}`; if (!by.has(k)) by.set(k, []); by.get(k)!.push(h); }
    this.walls = [...by.values()].map((l) => ({
      all: hole([l[0][0], l[0][1], Math.min(...l.map((h) => h[2])) - 0.02, Math.max(...l.map((h) => h[3])) + 0.02,
        Math.min(...l.map((h) => h[4])) - 0.02, Math.max(...l.map((h) => h[5])) + 0.02]),
      holes: l.map(hole), at: 0, n: 0,
    }));
    this.holes = this.walls.flatMap((w) => w.holes);
    // The mirror's picture right behind a wall's foot shows what lies outside under the wall; the floor's blur picks up a pixel of it
    // along the walls. For that camera a dark level sheet lies round the hall at the floor's height (no real reflection
    // can pass it: it leaves the floor inside, upwards).
    const P: number[] = [], sheet = (x0: number, y0: number, x1: number, y1: number) => {
      const q = [at(x0, y0, 0.004), at(x1, y0, 0.004), at(x1, y1, 0.004), at(x0, y1, 0.004)];
      for (const i of [0, 1, 2, 0, 2, 3]) P.push(q[i].x, q[i].y, q[i].z);
    };
    const { w, l } = f, far = 60, t = 0.35;
    sheet(-far, -far, w + far, 0); sheet(-far, l, w + far, l + far); sheet(-far, 0, 0, l); sheet(w, 0, w + far, l);
    for (const [axis, end, size] of [['x', false, w], ['x', true, w], ['y', false, l], ['y', true, l]] as ['x' | 'y', boolean, number][]) {
      const deep = axis === 'x' ? l : w, c0 = end ? deep - t : 0, c1 = end ? deep : t;
      let s = 0;                                         // the wall's own thickness, but for its doors
      const doors = (f.holes ?? []).filter((h) => h[0] === axis && h[4] < 0.1 && h[1] > deep / 2 === end).sort((a, b) => a[2] - b[2]);
      for (const d of [...doors, [axis, 0, size, size, 0, 0] as [string, number, number, number, number, number]]) {
        if (d[2] > s) { if (axis === 'x') sheet(s, c0, d[2], c1); else sheet(c0, s, c1, d[2]); }
        s = d[3];
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
    this.rim = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: new THREE.Color(0.075, 0.072, 0.066), side: THREE.DoubleSide }));
    this.rim.name = 'mirror_rim';
    this.rim.visible = false;
    this.scene?.add(this.rim);
    this.room(this.holes.length, this.walls.length);
  }
  private room(holes: number, walls: number) {
    this.most = Math.max(this.most, holes);
    const n = (this.most + Math.max(walls, this.pl.length / 20 - this.most)) * 20;
    if (n > this.pl.length) this.pl = new Float64Array(n);
  }

  /** Another building whose inside is looked out of. */
  place(windows: Window8[], s: Space) {
    const by = new Map<string, Window8[]>();
    for (const w of windows) {
      const k = `${w[8]} ${w[6].toFixed(2)} ${w[7].toFixed(2)} ${(w[0] * w[6] + w[1] * w[7]).toFixed(2)}`;
      if (!by.has(k)) by.set(k, []);
      by.get(k)!.push(w);
    }
    const hole = (w: Window8, m = SLACK): Hole => {
      const l = Math.hypot(w[2] - w[0], w[3] - w[1]), ex = (w[2] - w[0]) / l * m, ey = (w[3] - w[1]) / l * m;
      const at = (x: number, y: number, z: number) => new THREE.Vector3(x, z, -y);
      const p = [at(w[0] - ex, w[1] - ey, w[4] - m), at(w[2] + ex, w[3] + ey, w[4] - m), at(w[2] + ex, w[3] + ey, w[5] + m), at(w[0] - ex, w[1] - ey, w[5] + m)];
      return { p, n: new THREE.Vector3(w[6], 0, -w[7]).normalize(), box: new THREE.Box3().setFromPoints(p), part: w[8] };
    };
    const walls = [...by.values()].map((l) => {
      const a = [...l[0]] as Window8, ux = -a[7], uy = a[6], t = (x: number, y: number) => x * ux + y * uy, t0 = t(a[0], a[1]);
      let lo = Infinity, hi = -Infinity;                 // (all holes of one wall lie in one plane: one rectangle round them)
      for (const w of l) {
        for (const v of [t(w[0], w[1]) - t0, t(w[2], w[3]) - t0]) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
        a[4] = Math.min(a[4], w[4]); a[5] = Math.max(a[5], w[5]);
      }
      const x = a[0], y = a[1], q = ux * ux + uy * uy;
      a[0] = x + ux * lo / q; a[1] = y + uy * lo / q; a[2] = x + ux * hi / q; a[3] = y + uy * hi / q;
      return { all: hole(a, SLACK + 0.02), holes: l.map((w) => hole(w)), at: 0, n: 0 };
    });
    this.places.push({ ...s, walls, count: windows.length });
    this.room(windows.length, walls.length);
  }

  showAll() {
    if (this.hid) for (const t of this.things) t.o.layers.mask = t.mask;
    this.hid = false;
  }

  private place_: Place | null = null;
  private look(camera: THREE.Camera) {
    const f = this.f;
    let walls = this.walls;
    this.on = false;
    if (this.rim) this.rim.visible = false;
    if (f && this.holes.length && (camera as THREE.PerspectiveCamera).isPerspectiveCamera) {
      const e = this.eye.setFromMatrixPosition(camera.matrixWorld), dx = e.x - f.o[0], dy = -e.z - f.o[1];
      const x = dx * f.x[0] + dy * f.x[1], y = -dx * f.x[1] + dy * f.x[0], z = e.y - f.o[2], w = 0.45;
      // (the mirror's camera stands under the floor: its lines of sight go through the same holes)
      const inside = x > w && x < f.w - w && y > w && y < f.l - w && z > -22 && z < 13;
      this.on = inside && this.enabled;
      if (this.rim) this.rim.visible = inside && z < 0;
    }
    if (!this.on && this.enabled && this.places.length && (camera as THREE.PerspectiveCamera).isPerspectiveCamera) {
      const e = this.eye.setFromMatrixPosition(camera.matrixWorld);
      for (const s of this.places) if (s.inside(e.x, -e.z, e.y)) { walls = s.walls; this.on = true; this.place_ = s; break; }
    } else this.place_ = null;
    if (!this.on) { this.showAll(); return; }
    camera.updateMatrixWorld();
    this.fr.setFromProjectionMatrix(this.pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    this.n = 0;
    this.seen.length = 0;
    for (const w of walls) {
      w.at = this.n; w.n = 0;
      if (this.place_ && !this.place_.open(w.all.part!)) continue;
      for (const h of w.holes) if (this.fr.intersectsBox(h.box) && this.pyramid(h, this.n)) { this.n++; w.n++; }
      if (w.n) this.seen.push(w);
    }
    this.seen.forEach((w, i) => this.pyramid(w.all, this.most + i));
    this.hid = true;
    let out = 0;
    for (const t of this.things) {
      const see = this.fr.intersectsBox(t.box) && this.seesBox(t.box);
      t.o.layers.mask = see ? t.mask : 0;
      if (!see) out++;
    }
    this.stats.out = out; this.stats.holes = this.n;
  }

  /** The planes of the pyramid from the eye through a hole, as number k; false: the hole is seen from outside. */
  private pyramid(h: Hole, k: number) {
    const e = this.eye, q = this.q, o = k * 20;
    const m = this.mid.copy(h.p[0]).add(h.p[2]).multiplyScalar(0.5);
    if (h.n.dot(this.v.copy(m).sub(e)) <= 0) return false;
    for (let i = 0; i < 5; i++) {
      if (i < 4) { q.setFromCoplanarPoints(e, h.p[i], h.p[(i + 1) % 4]); if (q.distanceToPoint(m) < 0) q.negate(); }
      else { q.setFromNormalAndCoplanarPoint(h.n, m); q.constant += 0.3; }      // (what stands in the wall's thickness)
      this.pl[o + i * 4] = q.normal.x; this.pl[o + i * 4 + 1] = q.normal.y; this.pl[o + i * 4 + 2] = q.normal.z; this.pl[o + i * 4 + 3] = q.constant;
    }
    return true;
  }
  private mid = new THREE.Vector3();

  private boxIn(k: number, b: THREE.Box3) {
    const pl = this.pl;
    for (let i = k * 20, end = i + 20; i < end; i += 4) {
      const x = pl[i], y = pl[i + 1], z = pl[i + 2];
      if (x * (x > 0 ? b.max.x : b.min.x) + y * (y > 0 ? b.max.y : b.min.y) + z * (z > 0 ? b.max.z : b.min.z) + pl[i + 3] < 0) return false;
    }
    return true;
  }
  private ballIn(k: number, x: number, y: number, z: number, r: number) {
    const pl = this.pl;
    for (let i = k * 20, end = i + 20; i < end; i += 4) if (pl[i] * x + pl[i + 1] * y + pl[i + 2] * z + pl[i + 3] < -r) return false;
    return true;
  }

  private seesBox(b: THREE.Box3) {
    for (let i = 0; i < this.seen.length; i++) {
      if (!this.boxIn(this.most + i, b)) continue;
      const w = this.seen[i];
      for (let k = w.at; k < w.at + w.n; k++) if (this.boxIn(k, b)) return true;
    }
    return false;
  }

  /** Whether something round stands in one of the pyramids (trees.ts). Only while `on`. */
  sees(x: number, y: number, z: number, r: number) {
    for (let i = 0; i < this.seen.length; i++) {
      if (!this.ballIn(this.most + i, x, y, z, r)) continue;
      const w = this.seen[i];
      for (let k = w.at; k < w.at + w.n; k++) if (this.ballIn(k, x, y, z, r)) return true;
    }
    return false;
  }
}
export const portals = new Portals();
