import * as THREE from 'three';
import { breather } from './pace';
import { PERF_OFF } from './perf';
import type { LodDone, LodJob } from './lod.worker';

/**
 * Far things with fewer triangles. A campus view had 2-2.5 million: rails, tiles, chairs and raised letters modelled to
 * the centimetre, most of them smaller than a pixel where they stand. Each piece (chunk.ts) gets lighter versions, made in
 * a worker (lod.worker.ts, meshoptimizer; bars and rails keep their width) so that no surface moves by more than ERR metres; before every render the
 * lightest one is taken whose error stays under LOD.px pixels at the piece's nearest point. So what is near is always the
 * full model, and what is far looks the same.
 * 中 / 低: in the view; every tier: in the floor mirror (half size and blurred). 高's own view is never touched.
 */
const ERR = [0.006, 0.02, 0.06, 0.16];
const MIN_TRIS = 400;

/**
 * Something that never moves as a whole: three.js worked out the places of all its parts (thousands) anew in every render, the
 * mirror's too. A door in it still updates itself (world.ts update calls the leaf's own updateMatrixWorld).
 */
export function still(root: THREE.Object3D) {
  if (PERF_OFF) return;
  root.updateMatrixWorld(true);
  root.updateMatrixWorld = () => {};
}

/** The allowed error in drawn pixels: in the view (0: always the full model) and in the floor mirror. */
export const LOD = { px: 0, mirrorPx: 1 };
const size = new THREE.Vector2();
/** Metres of error allowed per metre of distance, for this render (0: none). */
export function allowance(renderer: THREE.WebGLRenderer, camera: THREE.Camera, rt = renderer.getRenderTarget()) {
  if (!(camera as THREE.PerspectiveCamera).isPerspectiveCamera) return 0;
  const H = rt ? rt.height : renderer.getDrawingBufferSize(size).y;
  return (rt ? LOD.mirrorPx : LOD.px) * 2 / camera.projectionMatrix.elements[5] / H;
}

/** Plain numbers one after the other (then they can be copied in one go). */
export const flat = (a: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) => !(a as any).isInterleavedBufferAttribute && a.array instanceof Float32Array && a.itemSize === 3;

interface Item { mesh: THREE.Mesh; geo: (THREE.BufferGeometry | null)[]; box: THREE.Box3 | null }

export class Lods {
  private items: Item[] = [];
  private w: Worker | null = null;
  private id = 0;
  private waits = new Map<number, (d: LodDone | null) => void>();
  private cam = new THREE.Vector3();
  /** Triangles of the full and of each lighter model (for the tests). */
  readonly stats = { pieces: 0, full: 0, levels: ERR.map(() => 0) };
  /** The settings above (for the tests, which switch them). */
  readonly set = LOD;
  /** Jobs still running. */
  get busy() { return this.waits.size; }

  constructor(private renderer: THREE.WebGLRenderer, scene: THREE.Scene) {
    try {
      this.w = new Worker(new URL('./lod.worker.ts', import.meta.url), { type: 'module' });
      this.w.onmessage = (e: MessageEvent<LodDone>) => { const f = this.waits.get(e.data.id); this.waits.delete(e.data.id); f?.(e.data); };
      this.w.onerror = (e) => { console.warn('lod:', e.message); this.w = null; const l = [...this.waits.values()]; this.waits.clear(); for (const f of l) f(null); };
    } catch { return; }
    const prev = scene.onBeforeRender;
    scene.onBeforeRender = (...a: any[]) => { (prev as (...x: any[]) => void).apply(scene, a); this.choose(a[2] as THREE.PerspectiveCamera); };
  }

  /** Metres of error allowed per metre of distance, on the screen. */
  inView(camera: THREE.Camera) { return allowance(this.renderer, camera, null); }

  /** The opaque meshes under root that stand still. Returns when their lighter versions are in. */
  async add(root: THREE.Object3D) {
    if (!this.w) return;
    root.updateMatrixWorld(true);
    const groups = new Map<THREE.BufferAttribute, THREE.Mesh[]>();
    root.traverse((o) => {
      const m = o as THREE.Mesh, g = m.geometry as THREE.BufferGeometry;
      if (!m.isMesh || (m as any).isInstancedMesh || (m as any).isBatchedMesh || Array.isArray(m.material) || m.material.transparent) return;
      if (!g.index || g.index.count < MIN_TRIS * 3 || !m.visible) return;
      if (/dome/.test(m.name) || /dome/.test(m.material.name)) return;      // (shiny and round: fewer faces show in the light)
      for (let p: THREE.Object3D | null = m; p; p = p.parent) if (p.name.startsWith('door_')) return;
      const pos = g.attributes.position as THREE.BufferAttribute;
      if (!groups.has(pos)) groups.set(pos, []);
      groups.get(pos)!.push(m);
    });
    const all: Promise<void>[] = [], breathe = breather();
    for (const [pos, meshes] of groups) {
      const geos = [...new Set(meshes.map((m) => m.geometry))], m0 = meshes[0];
      const P = new Float32Array(pos.count * 3);
      if (flat(pos)) P.set(pos.array.subarray(0, P.length));
      else for (let i = 0; i < pos.count; i++) { if (i % 20000 === 0) await breathe(); P[i * 3] = pos.getX(i); P[i * 3 + 1] = pos.getY(i); P[i * 3 + 2] = pos.getZ(i); }
      const c = (m0.material as THREE.MeshBasicMaterial).vertexColors ? m0.geometry.attributes.color as THREE.BufferAttribute : null;
      const C = c ? new Float32Array(pos.count * 3) : null;
      if (c && C) for (let i = 0; i < c.count; i++) { if (i % 20000 === 0) await breathe(); C[i * 3] = Math.sqrt(c.getX(i)); C[i * 3 + 1] = Math.sqrt(c.getY(i)); C[i * 3 + 2] = Math.sqrt(c.getZ(i)); }
      const pieces = geos.map((g) => new Uint32Array(g.index!.array as ArrayLike<number>));
      const job: LodJob = { id: ++this.id, pos: P, attr: C, per: [30, 30, 30], thin: true, open: !!C || !(m0.material as THREE.MeshBasicMaterial).map, scale: m0.matrixWorld.getMaxScaleOnAxis(), pieces, errors: ERR };
      all.push(this.run(job).then((d) => { if (d) this.take(geos, meshes, d); }));
      if (all.length > 2) await all[all.length - 3];       // (not everything's copies at once: rubbish to collect while one walks)
      await breathe();
    }
    await Promise.all(all);
  }

  private run(job: LodJob) {
    return new Promise<LodDone | null>((ok) => {
      if (!this.w) { ok(null); return; }
      this.waits.set(job.id, ok);
      this.w.postMessage(job, [job.pos.buffer, ...(job.attr ? [job.attr.buffer] : []), ...job.pieces.map((p) => p.buffer)] as Transferable[]);
    });
  }

  /**
   * Lighter versions of one model, for the errors given (metres; scale: metres per unit). Same vertices, fewer triangles;
   * a level that brings little is the one before. keep: attributes that count, and how much of the error 1 of each is worth.
   */
  async lighter(g: THREE.BufferGeometry, errors: number[], scale = 1, keep: Record<string, number> = {}): Promise<THREE.BufferGeometry[]> {
    const pos = g.attributes.position, n = pos.count, P = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { P[i * 3] = pos.getX(i); P[i * 3 + 1] = pos.getY(i); P[i * 3 + 2] = pos.getZ(i); }
    const names = Object.keys(keep).filter((k) => g.attributes[k]), per: number[] = [];
    for (const k of names) for (let a = 0; a < g.attributes[k].itemSize; a++) per.push(keep[k]);
    const A = per.length ? new Float32Array(n * per.length) : null;
    if (A) { let o = 0; for (const k of names) { const b = g.attributes[k]; for (let a = 0; a < b.itemSize; a++, o++) for (let i = 0; i < n; i++) A[i * per.length + o] = b.getComponent(i, a); } }
    const ix = g.index ? Uint32Array.from(g.index.array as ArrayLike<number>) : Uint32Array.from({ length: n }, (_, i) => i);
    const d = await this.run({ id: ++this.id, pos: P, attr: A, per, open: true, thin: false, scale, pieces: [ix], errors });
    let last = g;
    return errors.map((_, i) => {
      const l = d?.lods[0][i];
      if (!l) return last;
      const m = new THREE.BufferGeometry();
      for (const [name, a] of Object.entries(g.attributes)) m.setAttribute(name, a);
      m.setIndex(new THREE.BufferAttribute(n > 65535 ? l : new Uint16Array(l), 1));
      m.boundingSphere = g.boundingSphere; m.boundingBox = g.boundingBox;
      return last = m;
    });
  }

  private take(geos: THREE.BufferGeometry[], meshes: THREE.Mesh[], d: LodDone) {
    const made = new Map<THREE.BufferGeometry, (THREE.BufferGeometry | null)[]>();
    geos.forEach((g, i) => {
      if (!d.lods[i].some((l) => l)) return;
      if (!g.boundingSphere) g.computeBoundingSphere();
      const list: (THREE.BufferGeometry | null)[] = [g];
      this.stats.pieces++; this.stats.full += g.index!.count / 3;
      const big = g.attributes.position.count > 65535;
      let last = g.index!.count / 3;
      d.lods[i].forEach((ix, k) => {
        if (!ix) { list.push(null); this.stats.levels[k] += last; return; }
        const n = new THREE.BufferGeometry();
        for (const [name, a] of Object.entries(g.attributes)) n.setAttribute(name, a);      // shared vertices
        n.setIndex(new THREE.BufferAttribute(big ? ix : new Uint16Array(ix), 1));
        n.boundingSphere = g.boundingSphere; n.boundingBox = g.boundingBox;
        list.push(n);
        this.stats.levels[k] += last = ix.length / 3;
      });
      made.set(g, list);
    });
    for (const mesh of meshes) {
      const geo = made.get(mesh.geometry);
      if (geo) this.items.push({ mesh, geo, box: null });
    }
  }

  private box(it: Item) {
    const g = it.geo[0]!, b = new THREE.Box3();
    // (a piece shares its vertices with the others: its own box, from its own triangles)
    if (g.boundingBox) b.copy(g.boundingBox);
    else { const p = g.attributes.position, v = new THREE.Vector3(), ix = g.index!; for (let i = 0; i < ix.count; i++) b.expandByPoint(v.fromBufferAttribute(p, ix.getX(i))); g.boundingBox = b.clone(); }
    it.mesh.updateWorldMatrix(true, false);
    return it.box = b.applyMatrix4(it.mesh.matrixWorld);
  }

  private choose(camera: THREE.PerspectiveCamera) {
    if (!this.items.length) return;
    const c = this.cam.setFromMatrixPosition(camera.matrixWorld), k = allowance(this.renderer, camera);
    for (const it of this.items) {
      if (!it.mesh.layers.mask) continue;                    // (portal.ts left it out)
      const allow = k * (it.box ?? this.box(it)).distanceToPoint(c);
      let l = 0;
      while (l < ERR.length && ERR[l] <= allow) l++;
      while (!it.geo[l]) l--;                                // (a level that was not worth it: the one before)
      it.mesh.geometry = it.geo[l]!;
    }
  }
}
