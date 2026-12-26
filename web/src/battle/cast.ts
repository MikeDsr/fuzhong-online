import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { Collider, World } from '../world';

/**
 * What a drop of water, a look or an umbrella meets first: rays against the game's own colliders. The big static models (campus,
 * interiors) are always asked; doors, desks and trees (thousands) only where the ray passes, from a grid of 6 m squares.
 */
export interface Hit { d: number; x: number; y: number; z: number; nx: number; ny: number; nz: number; door: boolean }

const G = 6;
export class Cast {
  private statics: Collider[] = [];
  private grid = new Map<number, Collider[]>();
  private known = -1;
  private inv = new Map<Collider, { m: THREE.Matrix4; e: number[] }>();
  private ray = new THREE.Ray();
  private o = new THREE.Vector3(); private v = new THREE.Vector3(); private n = new THREE.Vector3();
  private hit: Hit = { d: 0, x: 0, y: 0, z: 0, nx: 0, ny: 1, nz: 0, door: false };
  private mark = new Map<Collider, number>();
  private pass = 0;

  constructor(private world: World) { this.refresh(); }

  /** Sorted anew when an interior has been added since. */
  refresh() {
    const all = this.world.colliders;
    if (all.length === this.known) return;
    this.known = all.length;
    this.statics = []; this.grid.clear();
    const s = new THREE.Sphere();
    for (const c of all) {
      const g = c.mesh.geometry;
      if (!g.boundingSphere) g.computeBoundingSphere();
      s.copy(g.boundingSphere!).applyMatrix4(c.mesh.matrixWorld);
      if (s.radius > 60 || (c.static && !c.off && s.radius > 25)) { this.statics.push(c); continue; }
      const r = s.radius + (this.isDoor(c) ? 1.2 : 0.05);                    // (a door swings about its hinge)
      for (let i = Math.floor((s.center.x - r) / G); i <= Math.floor((s.center.x + r) / G); i++) {
        for (let j = Math.floor((s.center.z - r) / G); j <= Math.floor((s.center.z + r) / G); j++) {
          const k = i * 4096 + j, l = this.grid.get(k);
          if (l) l.push(c); else this.grid.set(k, [c]);
        }
      }
    }
  }
  private isDoor(c: Collider) { return !c.static && !c.furniture; }
  private inverse(c: Collider) {
    const e = c.mesh.matrixWorld.elements;
    let i = this.inv.get(c);
    if (!i) this.inv.set(c, i = { m: new THREE.Matrix4(), e: [] });
    if (i.e[0] !== e[0] || i.e[2] !== e[2] || i.e[12] !== e[12] || i.e[14] !== e[14]) {
      i.m.copy(c.mesh.matrixWorld).invert();
      i.e = [...e];
    }
    return i.m;
  }

  private one(c: Collider, ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, far: number): number {
    if (c.off) return far;
    const m = this.inverse(c), bvh = (c.mesh.geometry as unknown as { boundsTree: MeshBVH }).boundsTree;
    if (!bvh) return far;
    this.ray.origin.copy(this.o.set(ox, oy, oz)).applyMatrix4(m);
    this.ray.direction.copy(this.v.set(dx, dy, dz)).transformDirection(m);
    const h = bvh.raycastFirst(this.ray, THREE.DoubleSide, 0, far);
    if (!h || h.distance >= far) return far;
    const n = this.n.copy(h.face!.normal).transformDirection(c.mesh.matrixWorld), s = n.x * dx + n.y * dy + n.z * dz > 0 ? -1 : 1, r = this.hit;
    r.d = h.distance; r.nx = n.x * s; r.ny = n.y * s; r.nz = n.z * s; r.door = this.isDoor(c);
    return h.distance;
  }

  /** The first thing within far metres along the (unit) direction, or null. The result is reused by the next call. */
  first(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, far: number): Hit | null {
    const start = far;
    for (const c of this.statics) far = this.one(c, ox, oy, oz, dx, dy, dz, far);
    // through the squares, nearest first
    const pass = ++this.pass, mark = this.mark;
    let i = Math.floor(ox / G), j = Math.floor(oz / G);
    const si = dx > 0 ? 1 : -1, sj = dz > 0 ? 1 : -1;
    const tx = Math.abs(dx) > 1e-6 ? G / Math.abs(dx) : Infinity, tz = Math.abs(dz) > 1e-6 ? G / Math.abs(dz) : Infinity;
    let ax = tx === Infinity ? Infinity : ((dx > 0 ? (i + 1) * G - ox : ox - i * G) / Math.abs(dx));
    let az = tz === Infinity ? Infinity : ((dz > 0 ? (j + 1) * G - oz : oz - j * G) / Math.abs(dz));
    for (let guard = 0; guard < 120; guard++) {
      for (const c of this.grid.get(i * 4096 + j) ?? []) {
        if (mark.get(c) === pass) continue;
        mark.set(c, pass);
        far = this.one(c, ox, oy, oz, dx, dy, dz, far);
      }
      const t = Math.min(ax, az);
      if (t > far) break;
      if (ax < az) { i += si; ax += tx; } else { j += sj; az += tz; }
    }
    if (far >= start) return null;
    const h = this.hit;
    h.x = ox + dx * far; h.y = oy + dy * far; h.z = oz + dz * far;
    return h;
  }

  /** Nothing between two places? */
  clear(ax: number, ay: number, az: number, bx: number, by: number, bz: number) {
    const dx = bx - ax, dy = by - ay, dz = bz - az, d = Math.hypot(dx, dy, dz);
    return d < 0.01 || !this.first(ax, ay, az, dx / d, dy / d, dz / d, d - 0.05);
  }
}
