import * as THREE from 'three';
import type { Collider, Door, Seat } from './world';

/**
 * The inside of the 2号 and 1号学生公寓 (assets/dorm_in, blender/campus/dorm_in.py). About 310 rooms on 13 storeys: every
 * part (a room, a corridor, one storey of a stair) was modelled and baked once and stands wherever bake.json's 'dorm'
 * puts it, sharing its triangles and its light (world.ts loadDorm). Only what can be seen is drawn: the player's own
 * storey, the next ones from the stairs, a room when its door is open or one is in it.
 */
export interface DormMeta {
  frames: Record<string, [number, number, number, number]>;        // origin x, y and the direction along the front (Blender)
  mods: Record<string, { f: string; b: number[][] }>;              // the frame it was baked in, its boxes there (s, t, z)
  place: [string, string, number, number, number, number][];       // module, frame, ds, dt, dz, storey
  seats: Record<string, number[][]>;                               // stools: s, t, z, the way one faces
  floors: Record<string, number[]>;                                // floor levels per building, the last one = the roof
  L: Record<string, number>;
  D: number;
}

/** One copy of a module. */
export interface DormPlace {
  mod: string; b: string; k: number;                               // module, building, storey
  group: THREE.Group;
  boxes: THREE.Box3[];                                             // where it stands, in its building's frame (s, t, z)
  colliders: Collider[];
  doors: Door[];
}

/** Local (s, t, z) of a frame to the world (three: x, z, -y). */
export function frameMatrix(f: [number, number, number, number]) {
  const [ox, oy, ex, ey] = f;
  // s -> (ex, ey), t -> (-ey, ex), z up; as columns in three's axes
  return new THREE.Matrix4().set(ex, -ey, 0, ox, 0, 0, 1, 0, -ey, -ex, 0, -oy, 0, 0, 0, 1);
}

export class Dorm {
  places: DormPlace[] = [];
  inside = false;
  /** The inside of the building the player is in: its frame, its outer walls (Player.camRoom). */
  readonly room = { inv: new THREE.Matrix4(), box: new THREE.Box3() };
  /** The way in from the street, per building: open, one sees in from further off. */
  ways: Record<string, Door[]> = {};
  private inv: Record<string, THREE.Matrix4> = {};
  private q = new THREE.Vector3();
  private key = '';
  /** Which copies stairs are, per building: their middles along the front. */
  private stairs: Record<string, THREE.Box3[]> = {};

  constructor(readonly root: THREE.Group, private meta: DormMeta) {
    for (const b of Object.keys(meta.floors)) this.inv[b] = frameMatrix(meta.frames[b]).invert();
  }

  ready() {
    for (const p of this.places) if (/^s\d/.test(p.mod)) (this.stairs[p.b] ??= []).push(...p.boxes);
    this.key = '';
  }

  /** Shows what can be seen from p (the player's feet); true: p is in one of the two buildings. */
  update(p: THREE.Vector3) {
    const { floors, L, D } = this.meta;
    let at = '', k = 0, stair = false, q = this.q, best = Infinity;
    this.inside = false;
    for (const b of Object.keys(floors)) {
      const z = floors[b], v = q.copy(p).applyMatrix4(this.inv[b]);
      const far = (this.ways[b] ?? []).some((d) => d.t > 0 || d.target > 0) ? 60 : 16;
      if (v.x < 4 - far || v.x > L[b] + far - 4 || v.y < -far || v.y > D + 3 || v.z < z[0] - 3 || v.z > z[z.length - 1] + 1) continue;
      const bay = this.meta.mods.rb?.b[0];
      const wing = b === '2' && !!bay && v.x > 33.8 && v.x < 45.05 && v.y > -1.35 && v.y <= 0.3;
      const inn = v.z > z[0] - 0.25 && ((v.x > 0 && v.x < L[b] && v.y > 0.12 && v.y < D) || wing);
      const off = inn ? -1 : Math.max(0, -v.x, v.x - L[b]) + (far > 16 ? 0 : 4);       // between the two: the nearer one, an open one first
      if (off >= best) continue;
      best = off;
      at = b;
      k = 0;
      while (k < z.length - 2 && v.z > z[k + 1] - 0.3) k++;
      stair = inn && (this.stairs[b] ?? []).some((s) => v.x > s.min.x - 2.5 && v.x < s.max.x + 2.5 && v.z > s.min.z - 0.1 && v.z < s.max.z);
      if (inn) {
        this.inside = true;
        this.room.inv.copy(this.inv[b]);
        this.room.box.min.set(0.36, wing || (b === '2' && !!bay && v.x > 33.8 && v.x < 45.05) ? -1.2 : 0.36, 0);
        this.room.box.max.set(L[b] - 0.36, D - 0.36, 0);
        break;
      }
    }
    this.root.visible = !!at;
    // a room is open while its door is (also while it swings shut), or while one is in it
    const local = at ? q.copy(p).applyMatrix4(this.inv[at]) : q;
    let key = `${at}|${k}|${stair}`;
    const open: boolean[] = [];
    this.places.forEach((o, i) => {
      if (o.b !== at || Math.abs(o.k - k) > (stair ? 1 : 0) || !/^r/.test(o.mod)) return;
      if (o.doors.some((d) => d.t > 0 || d.target > 0) || o.boxes.some((b) => b.containsPoint(local))) { open[i] = true; key += ',' + i; }
    });
    if (key === this.key) return this.inside;
    this.key = key;
    this.places.forEach((o, i) => {
      const dk = o.b === at ? Math.abs(o.k - k) : 99;
      const room = /^r/.test(o.mod), st = /^s\d/.test(o.mod);
      o.group.visible = room ? !!open[i] : dk <= (st ? (stair ? 2 : 1) : stair ? 1 : 0);
      for (const c of o.colliders) c.off = dk > 1;
      const show = dk <= (stair ? 1 : 0);
      for (const d of o.doors) for (const e of d.parts ?? []) e.batch.setVisibleAt(e.id, show);
    });
    return this.inside;
  }
}

/** The stools' places for one copy of a room. */
export function dormSeats(list: number[][], M: THREE.Matrix4, F: THREE.Matrix4, room: THREE.Object3D): Seat[] {
  // the seats are in the module's own frame: F takes them to where it was baked, M from there to this copy
  return list.map((c) => {
    const T = new THREE.Matrix4().multiplyMatrices(M, F);
    const p = new THREE.Vector3(c[0], c[1], c[2]).applyMatrix4(T);
    const d = new THREE.Vector3(Math.cos(c[3]), Math.sin(c[3]), 0).transformDirection(T);
    return { p, facing: Math.atan2(-d.x, -d.z), room };
  });
}
