import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { MeshBVH } from 'three-mesh-bvh';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { Collider } from './world';
import { PERF_OFF } from './perf';
import { allowance, still, type Lods } from './lod';
import { portals } from './portal';

/**
 * Campus trees: one small .glb per variant (blender/lib/trees.py) drawn as InstancedMesh at the
 * placements in assets/campus/trees.json ([variant, x, y, z, yaw, scale], three.js coordinates).
 * Their shadows are already in the baked ground; the trees themselves are lit live.
 */
/**
 * The baked scene carries Cycles' sun while the live lights are tuned for the avatar;
 * these gains match live-lit foliage to the exposure of the baked surroundings (checked by eye).
 */
const TREE_GAIN = 0.9;
const BARK_GAIN = 0.7;

/**
 * Performance: each variant is one InstancedMesh whose trees stand all over the campus, so three.js (which
 * culls an InstancedMesh as a whole) drew every tree of it whenever any one was in view — trees behind the
 * camera too; they were half the GPU time outside. Before each render (the main view, the floor mirror, each
 * with its own camera) the trees in that camera's view are packed to the front of the instance buffer and only
 * those are drawn. The trees in view are drawn as before.
 * Far trees are lighter (中 / 低, and in the mirror; lod.ts): half, a quarter, an eighth of the leaf cards, evenly picked and
 * as much larger as it takes to cover the same; the wood through lod.ts' worker.
 */
const CARD = 0.09;                       // the leaf cards are halved where the allowed error is this much of a card's size
const WOOD = [0.02, 0.06, 0.16];

/** Half, a quarter, an eighth of a crown's cards (two triangles each), larger by what is missing. */
function thinner(g: THREE.BufferGeometry, grow: number): { levels: THREE.BufferGeometry[]; card: number } | null {
  const ix = g.index, p = g.attributes.position, n = p.count;
  if (!ix || n % 4 || ix.count !== n * 1.5) return null;
  // the cards: vertices joined by triangles
  const par = Int32Array.from({ length: n }, (_, i) => i);
  const root = (i: number) => { while (par[i] !== i) i = par[i] = par[par[i]]; return i; };
  for (let i = 0; i < ix.count; i += 3) { const a = root(ix.getX(i)); par[root(ix.getX(i + 1))] = a; par[root(ix.getX(i + 2))] = a; }
  const cards = new Map<number, { v: number[]; t: number[]; c: THREE.Vector3; key: number }>();
  for (let i = 0; i < n; i++) { const r = root(i); let c = cards.get(r); if (!c) cards.set(r, c = { v: [], t: [], c: new THREE.Vector3(), key: 0 }); c.v.push(i); }
  for (let i = 0; i < ix.count; i++) cards.get(root(ix.getX(i)))!.t.push(ix.getX(i));
  const v = new THREE.Vector3(), box = new THREE.Box3(), list = [...cards.values()], sizes: number[] = [];
  for (const c of list) {
    if (c.v.length !== 4 || c.t.length !== 6) return null;
    for (const i of c.v) c.c.add(v.fromBufferAttribute(p, i));
    c.c.multiplyScalar(0.25);
    box.expandByPoint(c.c);
    sizes.push(v.fromBufferAttribute(p, c.v[0]).distanceTo(c.c) * Math.SQRT2);
  }
  // neighbours in space next to each other in the list (Morton order), so every second one is an even choice
  const s = box.getSize(new THREE.Vector3()), m = Math.max(s.x, s.y, s.z) / 1023 || 1;
  const spread = (x: number) => { let r = 0; for (let b = 0; b < 10; b++) r += ((x >> b) & 1) * 8 ** b; return r; };
  for (const c of list) c.key = spread((c.c.x - box.min.x) / m | 0) + 2 * spread((c.c.y - box.min.y) / m | 0) + 4 * spread((c.c.z - box.min.z) / m | 0);
  list.sort((a, b) => a.key - b.key);
  const levels = [2, 4, 8].map((step) => {
    const some = list.filter((_, i) => i % step === 0), k = (list.length / some.length) ** grow, o = new THREE.BufferGeometry();
    const at = new Map<number, number>(), index: number[] = [];
    for (const c of some) { for (const i of c.v) at.set(i, at.size); for (const i of c.t) index.push(at.get(i)!); }
    for (const [name, a] of Object.entries(g.attributes) as [string, THREE.BufferAttribute][]) {
      const arr = new (a.array.constructor as Float32ArrayConstructor)(at.size * a.itemSize), b = new THREE.BufferAttribute(arr, a.itemSize, a.normalized);
      for (const [from, to] of at) for (let j = 0; j < a.itemSize; j++) b.setComponent(to, j, a.getComponent(from, j));
      o.setAttribute(name, b);
    }
    const q = o.attributes.position;
    for (const c of some) for (const i of c.v) { v.fromBufferAttribute(p, i).sub(c.c).multiplyScalar(k).add(c.c); q.setXYZ(at.get(i)!, v.x, v.y, v.z); }
    o.setIndex(index);
    o.boundingSphere = g.boundingSphere;
    return o;
  });
  sizes.sort((a, b) => a - b);
  return { levels, card: sizes[sizes.length >> 1] };
}

interface TreeSet {
  lv: { inst: THREE.InstancedMesh; k: number; shown: number; same: boolean }[];   // the full tree, then the lighter ones
  from: number[];                        // the error allowed from which each level is good enough
  all: Float32Array; c: Float32Array; r: Float32Array;
  box: THREE.Box3 | null;                // one thing only (a hedge: long): its box
}
class TreeCull {
  private sets: TreeSet[] = [];
  private cam = new THREE.Vector3();
  private fr = new THREE.Frustum();
  private pm = new THREE.Matrix4();
  private s = new THREE.Sphere();
  private pl = new Float64Array(24);      // the frustum's planes, flat (this runs over every tree, twice a frame with a floor mirror)

  add(inst: THREE.InstancedMesh, scene: THREE.Scene, lods: Lods | null) {
    const n = inst.count, all = new Float32Array(inst.instanceMatrix.array as Float32Array);
    const g = inst.geometry;
    if (!g.boundingSphere) g.computeBoundingSphere();
    const c = new Float32Array(n * 3), r = new Float32Array(n);
    const m = new THREE.Matrix4();
    for (let i = 0; i < n; i++) {
      m.fromArray(all, i * 16);
      this.s.copy(g.boundingSphere!).applyMatrix4(m);
      c[i * 3] = this.s.center.x; c[i * 3 + 1] = this.s.center.y; c[i * 3 + 2] = this.s.center.z;
      r[i] = this.s.radius;
    }
    inst.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    let box: THREE.Box3 | null = null;
    if (n === 1) { if (!g.boundingBox) g.computeBoundingBox(); box = g.boundingBox!.clone().applyMatrix4(m); }
    const set: TreeSet = { lv: [{ inst, k: 0, shown: -1, same: false }], from: [0], all, c, r, box };
    this.sets.push(set);
    if (!lods) return;
    const level = (geo: THREE.BufferGeometry, from: number) => {
      const o = new THREE.InstancedMesh(geo, inst.material, n);
      o.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      o.name = inst.name;
      o.count = 0; o.visible = false;
      o.boundingSphere = inst.boundingSphere;
      scene.add(o);
      still(o);
      set.lv.push({ inst: o, k: 0, shown: -1, same: false });
      set.from.push(from);
    };
    const size = m.getMaxScaleOnAxis();
    if ((inst.material as THREE.MeshLambertMaterial).map) {
      const t = thinner(g, /cedar/.test(inst.name) ? 0.38 : 0.5);      // (a cedar's gaps close when the needles are drawn small)
      t?.levels.forEach((l, i) => level(l, t.card * size * CARD * 2 ** i));
    } else if (g.index && g.index.count > 600) {
      void lods.lighter(g, WOOD, size).then((l) => l.forEach((x, i) => { if (x !== g && x !== l[i - 1]) level(x, WOOD[i]); }));
    }
  }

  install(scene: THREE.Scene) {
    const prev = scene.onBeforeRender;
    // (a Scene's onBeforeRender gets (renderer, scene, camera, renderTarget): at the start of each render)
    scene.onBeforeRender = (...a: any[]) => {
      (prev as (...x: any[]) => void).apply(scene, a);
      this.update(a[0] as THREE.WebGLRenderer, a[2] as THREE.Camera);
    };
  }

  private update(renderer: THREE.WebGLRenderer, camera: THREE.Camera) {
    camera.updateMatrixWorld();
    this.fr.setFromProjectionMatrix(this.pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const c = this.cam.setFromMatrixPosition(camera.matrixWorld), per = allowance(renderer, camera);
    const pl = this.pl, ex = c.x, ey = c.y, ez = c.z, far = portals.on;
    this.fr.planes.forEach((p, i) => { pl[i * 4] = p.normal.x; pl[i * 4 + 1] = p.normal.y; pl[i * 4 + 2] = p.normal.z; pl[i * 4 + 3] = p.constant; });
    for (const t of this.sets) {
      const n = t.r.length, C = t.c;
      for (const l of t.lv) { l.k = 0; l.same = l.shown >= 0; }
      trees: for (let i = 0; i < n; i++) {
        const x = C[i * 3], y = C[i * 3 + 1], z = C[i * 3 + 2], r = t.r[i];
        for (let q = 0; q < 24; q += 4) if (pl[q] * x + pl[q + 1] * y + pl[q + 2] * z + pl[q + 3] < -r) continue trees;   // (Frustum.intersectsSphere)
        if (far && !portals.sees(x, y, z, r)) continue;
        const dx = x - ex, dy = y - ey, dz = z - ez;
        const allow = per * (t.box ? t.box.distanceToPoint(c) : Math.max(0, Math.sqrt(dx * dx + dy * dy + dz * dz) - r));
        let w = t.lv.length - 1;
        while (w > 0 && t.from[w] > allow) w--;
        const l = t.lv[w], k = l.k++, dst = l.inst.instanceMatrix.array as Float32Array;
        if (l.same && (k >= l.shown || dst[k * 16 + 12] !== t.all[i * 16 + 12] || dst[k * 16 + 14] !== t.all[i * 16 + 14])) l.same = false;
        if (!l.same) for (let j = 0; j < 16; j++) dst[k * 16 + j] = t.all[i * 16 + j];
      }
      for (const l of t.lv) {
        if (l.same && l.k === l.shown) continue;    // the same trees as the last render: nothing to upload
        l.inst.count = l.shown = l.k;
        l.inst.visible = l.k > 0;
        if (!l.k) continue;
        l.inst.instanceMatrix.clearUpdateRanges();
        l.inst.instanceMatrix.addUpdateRange(0, l.k * 16);
        l.inst.instanceMatrix.needsUpdate = true;
      }
    }
  }
}
const cull = new TreeCull();

export async function loadTrees(scene: THREE.Scene, colliders: Collider[], get: (rel: string) => Promise<ArrayBuffer>, lods: Lods | null = null) {
  const data = await get('assets/campus/trees.json')
    .then((b) => JSON.parse(new TextDecoder().decode(b))).catch(() => null);
  if (!data) return;
  const loader = new GLTFLoader().setDRACOLoader(new DRACOLoader().setDecoderPath('./draco/'));
  const byVariant = new Map<string, THREE.Matrix4[]>();
  const trunks: THREE.BufferGeometry[] = [];
  const q = new THREE.Quaternion();
  const up = new THREE.Vector3(0, 1, 0);
  for (const [v, x, y, z, yaw, s] of data.instances as [string, number, number, number, number, number][]) {
    q.setFromAxisAngle(up, yaw);
    const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), q, new THREE.Vector3(s, s, s));
    if (!byVariant.has(v)) byVariant.set(v, []);
    byVariant.get(v)!.push(m);
    if (!v.startsWith('shrub') && !v.startsWith('hedge')) {
      const c = new THREE.CylinderGeometry(0.28 * s, 0.28 * s, 3, 8);
      c.translate(x, y + 1.5, z);
      trunks.push(c);
    }
  }
  await Promise.all([...byVariant.entries()].map(async ([v, mats]) => {
    const gltf = await loader.parseAsync(await get(`assets/trees/${v}.glb`), './assets/trees/');
    gltf.scene.updateMatrixWorld(true);
    gltf.scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const src = mesh.material as THREE.MeshStandardMaterial;
      const leaf = !!src.map;
      const mat = leaf
        ? new THREE.MeshLambertMaterial({
          map: src.map, vertexColors: true, alphaTest: 0.45, side: THREE.DoubleSide,
          color: new THREE.Color(TREE_GAIN, TREE_GAIN, TREE_GAIN),
        })
        : new THREE.MeshLambertMaterial({ color: src.color.clone().multiplyScalar(BARK_GAIN) });
      if (leaf) {
        // cards carry bent "crown" normals: keep them on both faces (no back-face flip)
        mat.onBeforeCompile = (sh) => {
          sh.fragmentShader = sh.fragmentShader.replace(
            '#include <normal_fragment_begin>',
            '#include <normal_fragment_begin>\n  normal = normalize( vNormal );',
          );
        };
      }
      if (v.startsWith('hedge') && !leaf) {     // a hedge's opaque core is also its collider
        for (const m of mats) trunks.push(mesh.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(m, mesh.matrixWorld)));
      }
      const inst = new THREE.InstancedMesh(mesh.geometry, mat, mats.length);
      const local = mesh.matrixWorld;
      mats.forEach((m, i) => inst.setMatrixAt(i, new THREE.Matrix4().multiplyMatrices(m, local)));
      inst.instanceMatrix.needsUpdate = true;
      inst.computeBoundingSphere();
      inst.name = `trees_${v}`;
      scene.add(inst);
      still(inst);
      if (!PERF_OFF) cull.add(inst, scene, lods);
    });
  }));
  if (!PERF_OFF) cull.install(scene);
  if (trunks.length) {
    const g = BufferGeometryUtils.mergeGeometries(trunks.map((t) => {   // positions only: the parts differ
      const p = new THREE.BufferGeometry();
      p.setAttribute('position', t.toNonIndexed().getAttribute('position'));
      return p;
    }));
    (g as any).boundsTree = new MeshBVH(g);
    const m = new THREE.Mesh(g);
    m.visible = false;
    colliders.push({ mesh: m });
  }
}
