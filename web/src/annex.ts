import * as THREE from 'three';
import type { Door, World } from './world';
import { portals, type Window8 } from './portal';

/**
 * 图书馆 and 科技馆 with its 小会议厅 (assets/library_in, assets/kjg_in; blender/campus/library_plan.py, kejiguan_plan.py): when their
 * inside is drawn, and how much of it. From outside every window is opaque, so nothing of it is drawn unless a street door stands open;
 * inside only the storey one is on, near a staircase the ones above and below too (world.ts cuts the model by storey, `split`).
 * The numbers come with the bake (bake.json `frame`, Blender metres).
 */
export interface LibraryFrame { x: number[]; y: number[]; c: number[]; floors: number[]; roof: number; house: number[]; top: number; windows?: Window8[] }
export interface KjgFrame { x: number[]; y: number[]; notch: number[]; floors: number[]; top: number; hall: number[]; windows?: Window8[] }

const HALL = 9;                                  // `part` of what stands in the 小会议厅
const EVERY = 30;                                // what runs through several storeys (the walls round a staircase): always on in the house
const WALL = 0.46;                               // outer walls: the rooms' faces lie this far in
export const storey = (floors: number[], z: number) => { let k = 0; while (k + 1 < floors.length && z >= floors[k + 1]) k++; return k; };

/** Which part of the model a triangle belongs to, by its middle and its lowest and highest point (three.js axes). */
export function splitter(dir: string, frame: any): ((v: THREE.Vector3, lo: number, hi: number) => number) | null {
  const by = (F: number[], lo: number, hi: number) => { const k = storey(F, lo + 0.25); return storey(F, hi - 0.25) > k ? EVERY : k; };
  if (dir.endsWith('library_in')) { const f = frame as LibraryFrame, F = [...f.floors, f.roof]; return (_, lo, hi) => by(F, lo, hi); }
  if (dir.endsWith('kjg_in')) { const f = frame as KjgFrame; return (v, lo, hi) => v.x > f.hall[0] + 0.1 ? HALL : by(f.floors, lo, hi); }
  return null;
}

const gap = (x: number, y: number, r: number[]) => Math.hypot(Math.max(r[0] - x, 0, x - r[2]), Math.max(r[1] - y, 0, y - r[3]));

export class Annex {
  /** The room round the player, for the third-person camera (player.camRoom: window panes are one-sided, it would go out through them). */
  room: { inv: THREE.Matrix4; box: THREE.Box3 } | null = null;
  private pieces: { o: THREE.Object3D; part: number }[] = [];
  private shown = -1;
  private stairs: number[][];
  private box = new THREE.Box3();
  private own = { inv: new THREE.Matrix4(), box: this.box };
  readonly gain: number;

  constructor(readonly root: THREE.Object3D, private world: World, private kind: 'library' | 'kjg') {
    root.traverse((o) => {
      const part = (o as THREE.Mesh).geometry?.userData.part;
      if (part !== undefined) this.pieces.push({ o, part });
    });
    this.stairs = kind === 'library' ? [(root.userData.frame as LibraryFrame).house] : [[96.9, 4.65, 102.35, 8.35], [50.45, -1.75, 54.2, 4.65]];
    this.gain = 2.0;
    // what of the campus its windows and doors do not show is not drawn (portal.ts); the 小会议厅 is a place of its own
    const f = root.userData.frame as LibraryFrame | KjgFrame, w = f.windows ?? [], open = (part: number) => part === EVERY || !!(this.shown & (1 << part));
    const parts: ((n: number) => boolean)[] = kind === 'kjg' ? [(n) => n !== HALL, (n) => n === HALL] : [() => true];
    parts.forEach((of, i) => {
      const L = w.filter((h) => of(h[8]));
      if (L.length) portals.place(L, { inside: (x, y, z) => root.visible && (kind === 'library' ? this.inLibrary(x, y, z) : i ? this.inHall(x, y, z) : this.inHouse(x, y, z)), open });
    });
  }

  /** Where p is: 0 outside, 1 in the house, 2 in the 小会议厅. */
  private where(p: THREE.Vector3, m = 0) {
    const x = p.x, y = -p.z, z = p.y;
    if (this.kind === 'kjg') {
      const f = this.root.userData.frame as KjgFrame, h = f.hall;
      if (x > h[0] + 0.05 - m && x < h[2] - 0.2 + m && y > h[1] + 0.2 - m && y < h[3] - 0.2 + m && z > -0.3 && z < h[4] + 0.6) return 2;
      if (z < f.floors[0] - 0.4 || z > f.top) return 0;
      if (x > f.notch[0] - 0.1 && y > f.notch[1] - 0.1) return 0;              // (the open platform in the corner)
      return x > f.x[0] - m && x < f.x[1] - 0.1 + m && y > f.y[0] + 0.1 - m && y < f.y[1] - 0.1 + m ? 1 : 0;
    }
    const f = this.root.userData.frame as LibraryFrame, H = f.house;
    if (z < f.floors[0] - 0.4) return 0;
    if (z > f.roof - 0.4) return z < f.roof + 4 && x > H[0] - 0.2 - m && x < H[2] + 0.2 + m && y > H[1] - 0.2 - m && y < H[3] + 0.2 + m ? 1 : 0;
    const mid = (f.y[0] + f.y[1]) / 2;
    if (x < f.x[1]) {                                                           // the front block (two storeys), but for the vaulted way in
      if (z > f.floors[2] - 0.4 || x < f.x[0] + 0.1 - m || y < f.y[0] + 0.1 - m || y > f.y[1] - 0.1 + m) return 0;
      return x < f.x[0] + 2.45 - m && Math.abs(y - mid) < 2.4 ? 0 : 1;
    }
    if (Math.hypot(x - f.c[0], y - f.c[1]) < f.c[2] + m) return 1;
    return x < f.x[2] - 0.1 + m && y > f.y[2] + 0.1 - m && y < f.y[3] - 0.1 + m ? 1 : 0;
  }

  // Is an eye there within the walls' inner faces (0.06 off them), so that only the holes let it look out? The floor mirror's eye stands under the floor.
  private inHall(x: number, y: number, z: number) {
    const h = (this.root.userData.frame as KjgFrame).hall;
    return !!(this.shown & (1 << HALL)) && z < h[4] && x > h[0] + 0.36 && x < h[2] - 0.31 && y > h[1] + 0.31 && y < h[3] - 0.31;
  }
  private inHouse(x: number, y: number, z: number) {
    const f = this.root.userData.frame as KjgFrame;
    if (!(this.shown & ~(1 << HALL)) || z > f.top - 0.3 || x < f.x[0] + 0.31 || x > f.x[1] - 0.31 || y < f.y[0] + 0.31 || y > f.y[1] - 0.31) return false;
    return x < f.notch[0] - 0.31 || y < f.notch[1] - 0.31;
  }
  private inLibrary(x: number, y: number, z: number) {
    const f = this.root.userData.frame as LibraryFrame, H = f.house, w = WALL + 0.07, up = !!(this.shown & 12);
    if (z > f.roof - 0.4) return false;
    if (Math.hypot(x - f.c[0], y - f.c[1]) < 6.1) return true;                    // the round room (its walls: 6.2 to 6.45)
    if (Math.hypot(x - f.c[0], y - f.c[1]) < 6.5 || (x < f.c[0] && y < f.c[1] + 0.25)) return false;
    if (up && gap(x, y, H) < 0.6) return false;                                   // (from the stairs one looks up through the roof's door)
    if (x > f.x[1] + w) return x < f.x[2] - w && y > f.y[2] + w && y < f.y[3] - w;
    const mid = (f.y[0] + f.y[1]) / 2;
    return !(this.shown & 4) && x > f.x[0] + w && y > f.y[0] + w && y < f.y[1] - w && !(x < f.x[0] + 2.6 && Math.abs(y - mid) < 2.55);
  }

  /** Every frame. Returns whether p is inside. */
  update(p: THREE.Vector3, eye: THREE.Vector3) {
    const at = this.where(p), seen = at || this.where(eye, 0.2);
    const lib = this.kind === 'library', f = this.root.userData.frame, x = p.x, y = -p.z;
    let mask = 0;
    if (seen) {
      if (seen === 2) mask = 1 << HALL;
      else {
        const F: number[] = lib ? [...f.floors, f.roof] : f.floors;
        const k = storey(F, p.y + 0.3), near = this.stairs.some((r) => gap(x, y, r) < (lib ? 3.5 : 14));
        for (let i = 0; i < F.length; i++) if (i === k || (near && Math.abs(i - k) < 2)) mask |= 1 << i;
      }
    } else if (gap(x, y, lib ? [f.x[0], f.c[1] - 7, f.x[2], f.y[3]] : [f.x[0], f.y[0], f.hall[2], f.hall[3]]) < 34) {
      // through an open street door
      const open = (n: string) => this.world.doorOpen(n);
      if (lib) { if (open('door_lib_main') || open('door_lib_side')) mask |= 1; if (open('door_lib_roof') && p.y > 5) mask |= 12; }
      else { if (open('door_kjg_main') || open('door_kjg_side')) mask |= 1; if (open('door_kjg_meet')) mask |= 1 << HALL; }
    }
    if (mask & ~(1 << HALL)) mask |= 1 << EVERY;
    this.root.visible = mask !== 0;
    if (mask && mask !== this.shown) { this.shown = mask; for (const q of this.pieces) q.o.visible = !!(mask & (1 << q.part)); }
    this.room = at ? this.own : null;
    if (at) this.around(at, x, y, p.y);
    return at > 0;
  }

  private around(at: number, x: number, y: number, z: number) {
    const b = this.box, set = (x0: number, y0: number, x1: number, y1: number) => { b.min.set(x0, -50, -y1); b.max.set(x1, 60, -y0); };
    if (this.kind === 'kjg') {
      const f = this.root.userData.frame as KjgFrame, h = f.hall;
      if (at === 2) set(h[0] + 0.4, h[1] + 0.4, h[2] - 0.4, h[3] - 0.4);
      else set(f.x[0] + 0.4, f.y[0] + 0.4, x > f.notch[0] - 0.3 || y < f.notch[1] - 0.4 ? f.x[1] - 0.4 : f.notch[0] - 0.4, x > f.notch[0] - 0.3 ? f.notch[1] - 0.4 : f.y[1] - 0.4);
      return;
    }
    const f = this.root.userData.frame as LibraryFrame, H = f.house, w = WALL + 0.12;
    if (z > f.roof - 0.4) set(H[0] + 0.1, H[1] + 0.1, H[2] - 0.1, H[3] - 0.1);
    else if (Math.hypot(x - f.c[0], y - f.c[1]) < 6.1) set(f.c[0] - 6.1, f.c[1] - 6.1, f.x[2] - w, f.y[3] - w);
    else if (x < f.x[1]) set(f.x[0] + w, f.y[0] + w, f.x[2] - w, f.y[1] - w);
    else set(z < f.floors[2] - 0.4 && y > f.y[0] + w && y < f.y[1] - w ? f.x[0] + w : f.x[1] + w, f.y[2] + w, f.x[2] - w, f.y[3] - w);
  }
}

/** 图书馆's 闸机: the glass wings of a lane swing away for whoever walks up to it (no key), and shut behind them. */
let lanes: Door[][] = [];
export function turnGates(world: World, p: THREE.Vector3) {
  if (!lanes.length) {
    const by = new Map<string, Door[]>();
    for (const d of world.doors) if (d.label === '闸机') by.set(d.group, [...(by.get(d.group) ?? []), d]);
    lanes = [...by.values()];
  }
  for (const l of lanes) {
    const o = l[0].obj.position, z = l.reduce((s, d) => s + d.obj.position.z, 0) / l.length;
    const near = Math.abs(p.y - o.y) < 1.2 && Math.abs(p.z - z) < 0.58 && Math.abs(p.x - o.x) < (l[0].target ? 1.7 : 1.45);
    for (const d of l) d.target = near ? 1 : 0;
  }
}
