import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';
import { MeshBVH, acceleratedRaycast } from 'three-mesh-bvh';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { splitter } from './annex';
import { chunkMeshes } from './chunk';
import { breather, pause, settle } from './pace';
import { PERF_OFF } from './perf';
import { portals } from './portal';
import { freeImage, onCard, sendTexture, type TexPacker } from './texpack';
import { flat, still, type Lods } from './lod';
import { Dorm, dormSeats, frameMatrix, type DormMeta } from './dorm';

THREE.Mesh.prototype.raycast = acceleratedRaycast;

/** Sun direction used for the Blender bake (Blender az -35°, el 48°), converted to three.js (Y up). */
export const SUN_DIR = new THREE.Vector3(-0.384, 0.743, 0.548).normalize();

export interface Collider {
  mesh: THREE.Mesh; // geometry.boundsTree is set; matrixWorld may change (doors)
  static?: boolean; // the merged ground/walls of a model: the camera and the shadow look at these
  furniture?: boolean; // classroom desks and chairs: not stepped onto, and passed closer (narrow aisles)
  solid?: boolean;  // furniture the camera stays out of too (the dormitory's loft beds stand at its height)
  ball?: number[];  // player.ts nearby(): where it is and how large
  off?: boolean;    // not there for now (dorm.ts: the storeys one is not on)
  leaf?: boolean;   // a door's leaf
  soft?: boolean;   // a door's leaf that swings through the player: lets the player through, instead of pushing them aside
}

/** A classroom chair one can sit on (bake.json chairs): seat centre on the floor (three), the way it faces. */
export interface Seat { p: THREE.Vector3; facing: number; room: THREE.Object3D; piano?: boolean;
  /** In a long closed row (科技馆): taken from the aisle by looking at it. The part's walls, so that nobody sits down through one. */
  walls?: THREE.Mesh }

export interface Door {
  obj: THREE.Object3D;
  base: THREE.Quaternion;
  swing: number; // radians
  t: number; // 0 closed .. 1 open
  target: number;
  center: THREE.Vector3;
  label: string;
  /** One of many in a narrow corridor: E takes the one looked at, alone. */
  close?: boolean;
  group: string; // leaves of one door share it (door_x_0, door_x_1 -> door_x)
  parts?: { batch: THREE.BatchedMesh; id: number; mesh: THREE.Object3D }[]; // drawn in a batch (batchDoors)
}

/** A mesh's triangles in world space, positions only (for a collider), in small steps. */
async function soup(g: THREE.BufferGeometry, mtx: THREE.Matrix4 | null, breathe: () => Promise<void>) {
  const p = g.attributes.position, ix = g.index, n = ix ? ix.count : p.count, out = new Float32Array(n * 3), v = new THREE.Vector3();
  const A = flat(p) ? p.array as Float32Array : null, I = ix?.array;
  for (let i = 0; i < n; i++) {
    if (i % 8000 === 0) await breathe();
    if (A) { const k = (I ? I[i] : i) * 3; v.set(A[k], A[k + 1], A[k + 2]); } else v.fromBufferAttribute(p, ix ? ix.getX(i) : i);
    if (mtx) v.applyMatrix4(mtx);
    out[i * 3] = v.x; out[i * 3 + 1] = v.y; out[i * 3 + 2] = v.z;
  }
  const r = new THREE.BufferGeometry();
  r.setAttribute('position', new THREE.BufferAttribute(out, 3));
  return r;
}

/** How many meshes stand on each geometry (one of its own can be moved in place, without a copy). */
function usersOf(root: THREE.Object3D) {
  const n = new Map<THREE.BufferGeometry, number>();
  root.traverse((o) => { const g = (o as THREE.Mesh).geometry; if (g) n.set(g, (n.get(g) ?? 0) + 1); });
  return n;
}

/** Colliders' triangles (soup) one after the other in one list, in small steps. */
async function join(list: THREE.BufferGeometry[], breathe: () => Promise<void>) {
  const out = new Float32Array(list.reduce((s, g) => s + g.attributes.position.array.length, 0));
  let at = 0;
  for (const g of list) {
    const a = g.attributes.position.array as Float32Array;
    for (let i = 0; i < a.length; i += 300000) { await breathe(); out.set(a.subarray(i, i + 300000), at + i); }
    at += a.length;
  }
  const r = new THREE.BufferGeometry();
  r.setAttribute('position', new THREE.BufferAttribute(out, 3));
  return r;
}

/** geometry.applyMatrix4 in small steps (positions and normals; there are no tangents). */
async function place(g: THREE.BufferGeometry, mtx: THREE.Matrix4, breathe: () => Promise<void>) {
  const v = new THREE.Vector3(), nm = new THREE.Matrix3().getNormalMatrix(mtx), { position: p, normal: n } = g.attributes;
  for (let i = 0; i < p.count; i++) {
    if (i % 8000 === 0) await breathe();
    v.fromBufferAttribute(p, i).applyMatrix4(mtx); p.setXYZ(i, v.x, v.y, v.z);
    if (n) { v.fromBufferAttribute(n, i).applyNormalMatrix(nm); n.setXYZ(i, v.x, v.y, v.z); }
  }
  g.boundingBox = g.boundingSphere = null;
}

/** A model's bounds in small steps, from the vertices its triangles use (three.js takes the whole buffer, also a shared one). */
async function bounds(g: THREE.BufferGeometry, breathe: () => Promise<void>) {
  if (g.boundingSphere) return;
  const p = g.attributes.position, ix = g.index, n = ix ? ix.count : p.count, v = new THREE.Vector3(), box = new THREE.Box3();
  if (flat(p) && ix) {                                     // (the same sums on plain numbers)
    const A = p.array as Float32Array, I = ix.array, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < n; i++) {
      if (i % 20000 === 0) await breathe();
      for (let k = I[i] * 3, a = 0; a < 3; a++, k++) { if (A[k] < lo[a]) lo[a] = A[k]; if (A[k] > hi[a]) hi[a] = A[k]; }
    }
    box.min.fromArray(lo); box.max.fromArray(hi);
    const c = box.getCenter(new THREE.Vector3());
    let d = 0;
    for (let i = 0; i < n; i++) {
      if (i % 20000 === 0) await breathe();
      const k = I[i] * 3, x = A[k] - c.x, y = A[k + 1] - c.y, z = A[k + 2] - c.z, q = x * x + y * y + z * z;
      if (q > d) d = q;
    }
    if (g.boundingSphere) return;
    g.boundingBox ??= box;
    g.boundingSphere = new THREE.Sphere(c, Math.sqrt(d));
    return;
  }
  for (let i = 0; i < n; i++) { if (i % 20000 === 0) await breathe(); box.expandByPoint(v.fromBufferAttribute(p, ix ? ix.getX(i) : i)); }
  const c = box.getCenter(new THREE.Vector3());
  let d = 0;
  for (let i = 0; i < n; i++) { if (i % 20000 === 0) await breathe(); d = Math.max(d, c.distanceToSquared(v.fromBufferAttribute(p, ix ? ix.getX(i) : i))); }
  if (g.boundingSphere) return;
  g.boundingBox ??= box;
  g.boundingSphere = new THREE.Sphere(c, Math.sqrt(d));
}

/** A picture as a texture, decoded off the page's thread (an <img> is decoded on it, at the upload: 0.1 s for a 4K light map). */
async function picture(b: Blob): Promise<THREE.Texture> {
  try {
    const t = new THREE.Texture(await createImageBitmap(b, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }));
    t.needsUpdate = true;
    return t;
  } catch {
    const src = URL.createObjectURL(b);
    try { return await new THREE.TextureLoader().loadAsync(src); } finally { URL.revokeObjectURL(src); }
  }
}

/** A collider's search tree, built by bvh.worker.ts (here, if there is no worker). g: triangles without an index. */
let treeWorker: Worker | null | undefined;
let treeId = 0;
function treeFor(g: THREE.BufferGeometry): Promise<MeshBVH> {
  if (treeWorker === undefined) {
    try { treeWorker = new Worker(new URL('./bvh.worker.ts', import.meta.url), { type: 'module' }); } catch { treeWorker = null; }
  }
  const w = treeWorker;
  if (!w || g.index) return Promise.resolve(new MeshBVH(g));
  return new Promise((ok) => {
    const id = ++treeId, pos = (g.attributes.position.array as Float32Array).slice();
    const end = (f: () => MeshBVH) => { w.removeEventListener('message', heard); w.removeEventListener('error', bad); ok(f()); };
    const heard = (e: MessageEvent) => { if (e.data.id === id) end(() => {
      const b = e.data.box as number[], c = e.data.ball as number[];
      g.boundingBox = new THREE.Box3(new THREE.Vector3(b[0], b[1], b[2]), new THREE.Vector3(b[3], b[4], b[5]));
      g.boundingSphere = new THREE.Sphere(new THREE.Vector3(c[0], c[1], c[2]), c[3]);     // (player.nearby asks for it)
      return MeshBVH.deserialize(e.data.s, g);
    }); };
    const bad = () => { treeWorker = null; end(() => new MeshBVH(g)); };
    w.addEventListener('message', heard);
    w.addEventListener('error', bad);
    w.postMessage({ id, pos }, [pos.buffer]);
  });
}

/**
 * Outdoors the deepest shade is never black: under the cedars and behind the notice boards the bake came out as (0, 0, 0), where outside
 * some light always comes in from the sky. A little is added there, fading out as the baked light grows (a root of squares; sunny places
 * stay as baked).
 */
function shade(m: THREE.MeshBasicMaterial) {
  m.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader
      .replace('reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;', `vec3 baked = lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;
		reflectedLight.indirectDiffuse += sqrt( baked * baked + vec3( 0.036, 0.05, 0.062 ) );`)
      .replace('#include <opaque_fragment>', `#ifndef USE_LIGHTMAP
	outgoingLight = sqrt( outgoingLight * outgoingLight + vec3( 0.00035, 0.0004, 0.00048 ) );
#endif
#include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'outdoor_shade';
}

/** The white globes of the 五彩广场 lamps: those under the trees came out of the bake nearly black. At least as light as white is in the shade. */
function globes(mesh: THREE.Mesh) {
  const p = mesh.geometry.attributes.position, c = mesh.geometry.attributes.color, v = new THREE.Vector3(), LEAST = 0.034;
  if (!c || !mesh.name.startsWith('vbaked_static')) return;
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
    if (v.y < 3.45 || v.y > 3.92 || v.z > -30 || v.z < -72 || Math.min(Math.abs(v.x - 41.25), Math.abs(v.x - 56.9)) > 0.35) continue;
    if (Math.min(...[31, 43, 55, 71].map((z) => Math.abs(v.z + z))) > 0.35) continue;
    const up = Math.max(c.getX(i), c.getY(i), c.getZ(i));
    if (up < LEAST) c.setXYZ(i, LEAST * 0.94, LEAST, LEAST * 1.05);
  }
}

export class World {
  scene = new THREE.Scene();
  colliders: Collider[] = [];
  doors: Door[] = [];
  seats: Seat[] = [];
  courts?: number[][];          // the basketball courts' centres (bake.json, Blender x, y)
  staticCollider!: THREE.Mesh;
  /** 中 / 低: compresses the big textures on the card (texpack.ts). */
  packer: TexPacker | null = null;
  /** Lighter models for what is far (lod.ts). */
  lods: Lods | null = null;
  /** What the windows of a hall do not show is left out (portal.ts; here for the tests). */
  readonly portals = portals;

  constructor(private renderer: THREE.WebGLRenderer) {
    this.setupSky();
    portals.install(this.scene);
  }

  private sky!: Sky;

  /**
   * 中 / 低 (src/tier.ts): draw the sky once into a cube texture and show that as the background, instead
   * of running the sky shader for every sky pixel every frame. The sun does not move, so it looks the same.
   */
  bakeSky(size: number) {
    const rt = new THREE.WebGLCubeRenderTarget(size, { type: THREE.HalfFloatType, generateMipmaps: false });
    const s = new THREE.Scene();
    s.add(this.sky);                               // (taken out of the campus scene)
    new THREE.CubeCamera(1, 3000, rt).update(this.renderer, s);
    this.scene.background = rt.texture;
  }

  private setupSky() {
    const sky = new Sky();
    this.sky = sky;
    sky.scale.setScalar(2500); // box corners must stay inside the camera far plane (3000)
    const u = sky.material.uniforms;
    u['turbidity'].value = 3;
    u['rayleigh'].value = 1.2;
    u['mieCoefficient'].value = 0.004;
    u['mieDirectionalG'].value = 0.8;
    u['sunPosition'].value.copy(SUN_DIR);
    this.scene.add(sky);
    this.scene.fog = new THREE.Fog(0xc4d3e0, 160, 900);

    // lights only affect live (non-baked) objects such as the player and glass
    const sun = new THREE.DirectionalLight(0xfff3e0, 1.6);
    sun.position.copy(SUN_DIR).multiplyScalar(50);
    this.scene.add(sun, sun.target);
    this.scene.add(new THREE.HemisphereLight(0xbcd3ec, 0x5d5c58, 0.5));
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const envScene = new THREE.Scene();
    envScene.add(sky.clone());
    this.scene.environment = pmrem.fromScene(envScene).texture;
    // three.js Sky radiance is far brighter than the baked scene; scale its reflections down
    this.scene.environmentIntensity = 0.12;
  }

  /**
   * dir: 'assets/campus' or 'assets/gate'; sceneFile: the tier's model in it. get(file) gives a file's bytes (src/loader.ts: all start-up
   * downloads run side by side and feed one loading bar). onDone: how much of the work after the download is done (0..1, by the time it takes).
   */
  async load(dir: string, get: (rel: string) => Promise<ArrayBuffer>, onDone: (f: number) => void = () => {},
    sceneFile = `${dir}/scene.glb`) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`)
      .then((b) => JSON.parse(new TextDecoder().decode(b))).catch(() => ({}));
    this.courts = meta.courts;
    const glb = await get(sceneFile);               // scene.glb, or scene_low.glb for the 低 tier (src/tier.ts)
    onDone(0);
    const gltf = await loader.parseAsync(glb, `./${dir}/`);
    onDone(0.18);
    const root = gltf.scene;
    this.scene.add(root);
    const { staticGeos, doorObjs } = await this.prepare(root, meta, dir, get);
    onDone(0.28);
    // the tables on the canteen's roof terrace (three.js box; the paving lies at 8.604): not stepped onto, like the
    // classrooms' desks. They are baked in one mesh with other things, so they are told apart by place.
    const terrace = dir.endsWith('/campus') ? this.takeBox(staticGeos, new THREE.Box3(
      new THREE.Vector3(-159.0, 8.606, -81), new THREE.Vector3(-142.6, 9.7, -70.5))) : null;
    // (its search tree is built in a thread of its own while the pictures go to the card)
    const merged = await join(staticGeos, breather()), tree = treeFor(merged).then((t) => { (merged as any).boundsTree = t; });
    this.staticCollider = new THREE.Mesh(merged);
    this.staticCollider.visible = false;
    this.colliders.push({ mesh: this.staticCollider, static: true });
    if (dir.endsWith('/campus')) this.plugSideDoor();
    if (terrace) this.colliders.push({ mesh: this.mergeCollider([terrace]), furniture: true });
    await this.addDoors(doorObjs);
    if (dir.endsWith('/campus')) this.canteenLetters(root);
    if (!PERF_OFF) this.batchDoors(root, this.doors);                     // (the gym's street doors alone were 80 draw calls)
    if (!PERF_OFF) await chunkMeshes(root, 40, 1e6, 20000);               // (performance: pieces out of view are skipped)
    onDone(0.38);
    await this.upload(root, (f) => onDone(0.38 + 0.6 * f));                // (models too: sent when first seen, they held up the walk)
    await tree;
    void this.lods?.add(root);
    still(root);
    if (!PERF_OFF) portals.add(root);
    return gltf;
  }

  /**
   * 智慧餐饮文化中心 on the 餐厅's front (canteen.py canteen_sign_*): raised white letters. In the shared atlas each is a
   * few pixels wide and came out black in places (photo refs/canteen_in/front_day.webp: bright white), so they are taken
   * out of the baked mesh by place (1-15 cm in front of the wall) and drawn on their own.
   */
  private canteenLetters(root: THREE.Object3D) {
    const box = new THREE.Box3(new THREE.Vector3(-152, 7.9, -82.5), new THREE.Vector3(-128, 9.4, -82.31));
    const out: number[] = [], v = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()], c = new THREE.Vector3();
    root.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || m.userData.baked !== 'tbaked_bldg' || !m.geometry.index) return;
      const p = m.geometry.attributes.position, ix = m.geometry.index, keep: number[] = [];
      for (let i = 0; i < ix.count; i += 3) {
        for (let k = 0; k < 3; k++) v[k].fromBufferAttribute(p, ix.getX(i + k)).applyMatrix4(m.matrixWorld);
        c.copy(v[0]).add(v[1]).add(v[2]).divideScalar(3);
        if (box.containsPoint(c)) for (const q of v) out.push(q.x, q.y, q.z);
        else keep.push(ix.getX(i), ix.getX(i + 1), ix.getX(i + 2));
      }
      if (keep.length < ix.count) m.geometry.setIndex(keep);
    });
    if (!out.length) return;
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(out, 3));
    g.computeVertexNormals();
    // white fronts, the sides in their own shade: they stand out from the pale tiles as in the photo
    const n = g.attributes.normal, col = new Float32Array(n.count * 3);
    for (let i = 0; i < n.count; i++) col.fill(n.getZ(i) < -0.5 ? 1 : 0.22, i * 3, i * 3 + 3);
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: new THREE.Color(1.9, 1.9, 1.95), vertexColors: true }));
    m.name = 'canteen_letters';
    this.scene.add(m);
    if (!PERF_OFF) portals.add(m);
  }

  /** Takes the triangles whose middle lies in the box out of the collider pieces; returns them (null: none). */
  private takeBox(geos: THREE.BufferGeometry[], box: THREE.Box3) {
    const out: number[] = [];
    const m = new THREE.Vector3();
    geos.forEach((g, gi) => {
      g.computeBoundingBox();
      if (!g.boundingBox!.intersectsBox(box)) return;
      const P = g.getAttribute('position').array;
      const keep: number[] = [];
      const n0 = out.length;
      for (let i = 0; i < P.length; i += 9) {
        m.set((P[i] + P[i + 3] + P[i + 6]) / 3, (P[i + 1] + P[i + 4] + P[i + 7]) / 3, (P[i + 2] + P[i + 5] + P[i + 8]) / 3);
        const to = box.containsPoint(m) ? out : keep;
        for (let k = 0; k < 9; k++) to.push(P[i + k]);
      }
      if (out.length === n0) return;
      const r = new THREE.BufferGeometry();
      r.setAttribute('position', new THREE.BufferAttribute(new Float32Array(keep), 3));
      r.userData = g.userData;
      geos[gi] = r;
    });
    if (!out.length) return null;
    const t = new THREE.BufferGeometry();
    t.setAttribute('position', new THREE.BufferAttribute(new Float32Array(out), 3));
    return t;
  }

  /**
   * A model loaded after the start: the 教学楼 interior (assets/teach_in, baked on its own by
   * bake_export.py --only teach_in; assets/canteen_in likewise). Added hidden; its own collider and doors join
   * the campus ones. furniture: its vertex-baked parts (tables, stools, fittings) are not stepped onto.
   */
  async loadPart(dir: string, get: (rel: string) => Promise<ArrayBuffer>, furniture = false) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`).then((b) => JSON.parse(new TextDecoder().decode(b)));
    const gltf = await loader.parseAsync(await get(`${dir}/scene.glb`), `./${dir}/`);
    const root = gltf.scene;
    root.visible = false;                         // (into the scene when all is done: three.js goes over thousands of parts every frame)
    const { staticGeos, doorObjs } = await this.prepare(root, meta, dir, get);
    const furn = furniture ? staticGeos.filter((g) => g.userData.vbaked) : [];
    // (all of it in small steps with pauses between them, the search trees in a worker: the opening's button and the
    // first steps at the gate stay smooth, owner 2026-12-22)
    const walls = await this.mergeColliderSoft(staticGeos.filter((g) => !furn.includes(g)));
    this.colliders.push({ mesh: walls, static: true });
    if (furn.length) this.colliders.push({ mesh: await this.mergeColliderSoft(furn), furniture: true });
    root.userData.frame = meta.frame;
    const first = this.doors.length;
    await this.addDoors(doorObjs);
    await pause();
    if (!PERF_OFF) this.batchDoors(root, this.doors.slice(first));
    await pause();
    const split = splitter(dir, meta.frame);
    if (split) await chunkMeshes(root, 24, 4, 1, split);                  // (by storey: only the one the player is on is drawn, annex.ts)
    else if (!PERF_OFF) await chunkMeshes(root, 24, 4, 20000);                 // (performance: by place and floor, pieces out of view skipped)
    // piano benches (bake.json pianos: Blender x, y, z of the floor, the way the pianist faces): sit and play
    for (const c of (meta.pianos ?? []) as number[][]) {
      const dir = new THREE.Vector3(Math.cos(c[3]), 0, -Math.sin(c[3]));
      this.seats.push({ p: new THREE.Vector3(c[0], c[2], -c[1]), facing: Math.atan2(-dir.x, -dir.z), room: root, piano: true });
    }
    for (const c of (meta.seats ?? []) as number[][]) {                 // canteen seats: x, y, floor z, facing (Blender)
      const d = new THREE.Vector3(Math.cos(c[3]), 0, -Math.sin(c[3]));
      this.seats.push({ p: new THREE.Vector3(c[0], c[2], -c[1]), facing: Math.atan2(-d.x, -d.z), room: root, walls: dir.endsWith('kjg_in') ? walls : undefined });
    }
    await this.upload(root);
    void this.lods?.add(root);
    still(root);
    this.scene.add(root);
    if (meta.frame?.holes) portals.hall(meta.frame);                             // (what its windows do not show is not drawn)
    return root;
  }

  /**
   * Classroom furniture (assets/teach_cls, bake_export.py --only teach_cls): the furniture of one south and
   * two north classrooms (2F up; 1F behind the arcade), baked in place, copied into every enterable room (bake.json rooms: v 's'/'n'/'n1' and
   * the offset dx, dy, dz in Blender metres). The baker joins the sets into the same meshes: each triangle goes
   * to the variant whose room centre (bake.json canon) is nearest. Shared geometry, one collider per room.
   * Returns the parent of all the copies (hidden until shown by the caller).
   */
  async loadRooms(dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`).then((b) => JSON.parse(new TextDecoder().decode(b)));
    const gltf = await loader.parseAsync(await get(`${dir}/scene.glb`), `./${dir}/`);
    const root = gltf.scene;
    await this.prepare(root, meta, dir, get);        // materials; its merged collider is not used
    root.updateMatrixWorld(true);
    // each variant's room centre (bake.json canon, Blender x, y, z): a triangle belongs to the nearest one
    const canon = Object.entries((meta.canon ?? { s: [35.75, 107.98, 4.05], n: [35.75, 96.43, 4.05] }) as
      Record<string, number[]>).map(([k, c]) => ({ k, c: new THREE.Vector3(c[0], c[2] + 1.2, -c[1]) }));
    // and its room's box (bake.json boxes, Blender x0, y0, z0, x1, y1, z1): a triangle inside one belongs to it
    const boxes = Object.entries((meta.boxes ?? {}) as Record<string, number[]>).map(([k, b]) =>
      ({ k, b: new THREE.Box3(new THREE.Vector3(b[0], b[2], -b[4]), new THREE.Vector3(b[3], b[5], -b[1])) }));
    const sets: Record<string, THREE.Mesh[]> = {};
    const cols: Record<string, THREE.BufferGeometry[]> = {};
    for (const { k } of canon) { sets[k] = []; cols[k] = []; }
    const tc = new THREE.Vector3();
    const meshes: THREE.Mesh[] = [], users = usersOf(root);
    root.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
    const breathe = breather();
    for (const m of meshes) {
      await breathe();
      const g0 = m.geometry.index ? m.geometry : BufferGeometryUtils.mergeVertices(m.geometry);
      const g = users.get(g0)! > 1 ? g0.clone() : g0;      // (the loaded model itself is not kept)
      await place(g, m.matrixWorld, breathe);
      const pos = g.attributes.position, idx = g.index!;
      // which set each triangle goes to, then the lists, at their own size
      const names = canon.map((e) => e.k), to = new Uint8Array(idx.count / 3), many = names.map(() => 0), into = (i: number, k: string) => { const q = names.indexOf(k); to[i / 3] = q; many[q]++; };
      for (let i = 0; i < idx.count; i += 3) {
        if (i % 6000 === 0) await breathe();
        const a = idx.getX(i), b = idx.getX(i + 1), c = idx.getX(i + 2);
        tc.set((pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3, (pos.getY(a) + pos.getY(b) + pos.getY(c)) / 3,
          (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3);
        const inBox = boxes.find((e) => e.b.containsPoint(tc));
        if (inBox && names.includes(inBox.k)) { into(i, inBox.k); continue; }
        let best = canon[0], bd = Infinity;
        for (const e of canon) { const d = e.c.distanceToSquared(tc); if (d < bd) { bd = d; best = e; } }
        into(i, best.k);
      }
      const out = Object.fromEntries(names.map((k, q) => [k, new Uint32Array(many[q] * 3)])), at = names.map(() => 0);
      for (let i = 0; i < idx.count; i += 3) {
        if (i % 30000 === 0) await breathe();
        const q = to[i / 3], o = out[names[q]];
        for (let j = 0; j < 3; j++) o[at[q]++] = idx.getX(i + j);
      }
      for (const { k } of canon) {
        if (!out[k].length) continue;
        const gk = new THREE.BufferGeometry();
        for (const [name, attr] of Object.entries(g.attributes)) gk.setAttribute(name, attr);
        gk.setIndex(new THREE.BufferAttribute(out[k], 1));
        sets[k].push(new THREE.Mesh(gk, m.material));
        cols[k].push(await soup(gk, null, breathe));
        await breathe();
      }
    }
    const colGeo: Record<string, THREE.BufferGeometry | null> = {};
    const mid: Record<string, THREE.Vector3> = {};
    for (const { k } of canon) {
      colGeo[k] = cols[k].length ? await join(cols[k], breathe) : null;
      if (colGeo[k]) {
        (colGeo[k] as any).boundsTree = await treeFor(colGeo[k]!);
        if (!colGeo[k]!.boundingBox) colGeo[k]!.computeBoundingBox();
        // the room's middle at floor level: medians, so a stray piece cannot move it
        const p = colGeo[k]!.attributes.position;
        const n = Math.ceil(p.count / 7), q = [0, 1, 2].map(() => new Float32Array(n));
        for (let i = 0; i < n; i++) for (let a = 0; a < 3; a++) q[a][i] = p.getComponent(i * 7, a);
        for (const a of q) { await breathe(); a.sort(); }
        mid[k] = new THREE.Vector3(q[0][n >> 1], q[1][Math.floor(n * 0.02)], q[2][n >> 1]);
      }
    }
    const all = new THREE.Group();
    all.name = 'teach_rooms';
    all.visible = false;
    for (const r of (meta.rooms ?? []) as { v: string; dx: number; dy: number; dz: number }[]) {
      const grp = new THREE.Group();
      for (const m of sets[r.v] ?? []) grp.add(new THREE.Mesh(m.geometry, m.material));
      grp.position.set(r.dx, r.dz, -r.dy);           // Blender (x, y, z) -> three (x, z, -y)
      if (mid[r.v]) grp.userData.center = mid[r.v].clone().add(grp.position);   // its floor, middle (main.ts)
      all.add(grp);
      for (const c of ((meta.chairs ?? {})[r.v] ?? []) as number[][]) {
        // Blender (x, y, z, facing about +Z from +x) -> three; the figure's front is its -z
        const dir = new THREE.Vector3(Math.cos(c[3]), 0, -Math.sin(c[3]));
        this.seats.push({ p: new THREE.Vector3(c[0] + r.dx, c[2] + r.dz, -(c[1] + r.dy)),
          facing: Math.atan2(-dir.x, -dir.z), room: grp });
      }
      if (colGeo[r.v]) {
        const cm = new THREE.Mesh(colGeo[r.v]!);
        cm.visible = false;
        cm.position.copy(grp.position);
        cm.updateMatrixWorld(true);
        this.colliders.push({ mesh: cm, furniture: true });
      }
    }
    await this.upload(all);
    void this.lods?.add(all);
    still(all);
    this.scene.add(all);
    return all;
  }

  /**
   * The dormitories' inside (assets/dorm_in): each module (a room, a corridor, a storey of a stair) was baked once, in place;
   * here its triangles are told apart by the modules' boxes (bake.json 'dorm') and copied to every place: shared geometry and
   * colliders, its doors one by one. dorm.ts decides what is drawn.
   */
  async loadDorm(dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const draco = new DRACOLoader().setDecoderPath('./draco/');
    const loader = new GLTFLoader().setDRACOLoader(draco);
    const meta = await get(`${dir}/bake.json`).then((b) => JSON.parse(new TextDecoder().decode(b)));
    const gltf = await loader.parseAsync(await get(`${dir}/scene.glb`), `./${dir}/`);
    const src = gltf.scene, dm = meta.dorm as DormMeta;
    const { doorObjs } = await this.prepare(src, meta, dir, get);
    src.updateMatrixWorld(true);
    const F: Record<string, THREE.Matrix4> = {}, Finv: Record<string, THREE.Matrix4> = {};
    for (const [k, f] of Object.entries(dm.frames)) { F[k] = frameMatrix(f); Finv[k] = F[k].clone().invert(); }
    const names = Object.keys(dm.mods);
    const boxes = names.flatMap((n) => dm.mods[n].b.map((b) => ({ n, f: dm.mods[n].f,
      b: new THREE.Box3(new THREE.Vector3(b[0], b[1], b[2]), new THREE.Vector3(b[3], b[4], b[5])) })));
    const v = new THREE.Vector3();
    const modOf = (x: number, y: number, z: number) => boxes.find((e) => e.b.containsPoint(v.set(x, y, z).applyMatrix4(Finv[e.f])))?.n;
    // the triangles, module by module
    const sets: Record<string, THREE.Mesh[]> = {}, walls: Record<string, THREE.BufferGeometry[]> = {}, furn: typeof walls = {};
    for (const n of names) { sets[n] = []; walls[n] = []; furn[n] = []; }
    const doorMeshes = new Set<THREE.Object3D>(doorObjs), meshes: THREE.Mesh[] = [], users = usersOf(src);
    src.traverse((o) => { if ((o as THREE.Mesh).isMesh && !doorMeshes.has(o)) meshes.push(o as THREE.Mesh); });
    const breathe = breather();
    for (const m of meshes) {
      const g0 = m.geometry.index ? m.geometry : BufferGeometryUtils.mergeVertices(m.geometry);
      const g = users.get(g0)! > 1 ? g0.clone() : g0;      // (the loaded model itself is not kept)
      await place(g, m.matrixWorld, breathe);
      const pos = g.attributes.position, idx = g.index!, out: Record<string, number[]> = {};
      for (let i = 0; i < idx.count; i += 3) {
        if (i % 3000 === 0) await breathe();
        const a = idx.getX(i), b = idx.getX(i + 1), c = idx.getX(i + 2);
        const n = modOf((pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3, (pos.getY(a) + pos.getY(b) + pos.getY(c)) / 3,
          (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3);
        if (n) (out[n] ??= []).push(a, b, c);
      }
      for (const [n, ix] of Object.entries(out)) {
        const gk = new THREE.BufferGeometry();
        for (const [name, attr] of Object.entries(g.attributes)) gk.setAttribute(name, attr);     // shared vertices
        gk.setIndex(ix);
        const mk = new THREE.Mesh(gk, m.material);
        mk.renderOrder = m.renderOrder;
        mk.userData.baked = m.userData.baked;
        sets[n].push(mk);
        (/^vbaked|dorm_fur/.test(String(m.userData.baked)) ? furn : walls)[n].push(await soup(gk, null, breathe));
      }
    }
    // the search trees
    const col: Record<string, { geo: THREE.BufferGeometry; furniture: boolean }[]> = {};
    for (const n of names) {
      col[n] = [];
      for (const [list, furniture] of [[walls[n], false], [furn[n], true]] as [THREE.BufferGeometry[], boolean][]) {
        if (!list.length) continue;
        const geo = await join(list, breathe);
        (geo as any).boundsTree = await treeFor(geo);
        col[n].push({ geo, furniture });
      }
    }
    // the door leaves of each module (one search tree each, shared by all copies)
    const leaves: Record<string, THREE.Object3D[]> = {};
    for (const node of new Set(doorObjs.map((m) => this.doorRoot(m)!))) {
      const c = new THREE.Box3().setFromObject(node).getCenter(new THREE.Vector3()), n = modOf(c.x, c.y, c.z);
      if (n) (leaves[n] ??= []).push(node);
    }
    const all = new THREE.Group();
    all.name = 'dorm';
    all.visible = false;
    const dorm = new Dorm(all, dm), first = this.doors.length, T = new THREE.Matrix4();
    for (const [i, [mod, f, ds, dt, dz, k]] of dm.place.entries()) {
      await breathe();
      const M = new THREE.Matrix4().multiplyMatrices(F[f], T.makeTranslation(ds, dt, dz)).multiply(Finv[dm.mods[mod].f]);
      const group = new THREE.Group();
      for (const m of sets[mod]) {
        const c = new THREE.Mesh(m.geometry, m.material);
        c.renderOrder = m.renderOrder;
        c.userData.baked = m.userData.baked;
        group.add(c);
      }
      M.decompose(group.position, group.quaternion, group.scale);
      all.add(group);
      const b = f[0], toB = new THREE.Matrix4().multiplyMatrices(Finv[b], M).multiply(F[dm.mods[mod].f]);
      const colliders: Collider[] = col[mod].map(({ geo, furniture }) => {
        const mesh = new THREE.Mesh(geo);
        mesh.visible = false;
        M.decompose(mesh.position, mesh.quaternion, mesh.scale);
        mesh.updateMatrixWorld(true);
        return { mesh, off: true, ...(furniture ? { furniture, solid: /^r/.test(mod) } : { static: true }) };
      });
      this.colliders.push(...colliders);
      const from = this.doors.length, copies: THREE.Mesh[] = [];
      for (const node of leaves[mod] ?? []) {
        const c = node.clone(true);
        c.name = `${node.name}_p${i}`;
        T.multiplyMatrices(M, node.matrixWorld).decompose(c.position, c.quaternion, c.scale);
        all.add(c);
        c.updateMatrixWorld(true);
        c.traverse((o) => { if ((o as THREE.Mesh).isMesh) copies.push(o as THREE.Mesh); });
      }
      await this.addDoors(copies);
      this.seats.push(...dormSeats(dm.seats[mod] ?? [], M, F[dm.mods[mod].f], group));
      dorm.places.push({ mod, b, k, group, colliders, doors: this.doors.slice(from),
        boxes: dm.mods[mod].b.map((q) => new THREE.Box3(new THREE.Vector3(q[0], q[1], q[2]), new THREE.Vector3(q[3], q[4], q[5])).applyMatrix4(toB)) });
    }
    await pause();
    this.batchDoors(all, this.doors.slice(first));
    await this.upload(all);
    void this.lods?.add(all);
    still(all);
    this.scene.add(all);
    for (const b of Object.keys(dm.floors)) dorm.ways[b] = this.doors.filter((d) => d.obj.name.startsWith(`door_dorm${b}_in`));
    dorm.ready();
    return dorm;
  }

  /** Baked materials to their web versions; static geometry (world space) for the collider; door meshes. */
  private async prepare(root: THREE.Object3D, meta: any, dir: string, get: (rel: string) => Promise<ArrayBuffer>) {
    const s = Number(meta.hdrScale ?? 8);
    const hdr = new THREE.Color(s, s, s);
    const outside = dir.endsWith('/campus') || dir === 'campus';
    // ground with a repeating detail texture: light map baked without albedo, on the 2nd UV set
    // (one per group of objects: bake.json lightMaps = { object name: file }; older bakes: lightMap)
    const lmFiles: Record<string, string> = meta.lightMaps ?? (meta.lightMap ? { lbaked_light: meta.lightMap } : {});
    const lightMaps = new Map<string, THREE.Texture>();
    await Promise.all(Object.entries(lmFiles).map(async ([obj, file]) => {
      const t = await picture(new Blob([await get(`${dir}/${file}`)], { type: 'image/webp' }));
      t.flipY = false;
      t.colorSpace = THREE.SRGBColorSpace;
      t.channel = 1;
      lightMaps.set(obj, t);
    }));
    const lmKeys = [...lightMaps.keys()].sort((a, b) => b.length - a.length);   // longest name first
    const lightMapFor = (o: THREE.Object3D): THREE.Texture | null => {
      for (let p: THREE.Object3D | null = o; p; p = p.parent) {
        const k = lmKeys.find((key) => p!.name.startsWith(key));
        if (k) return lightMaps.get(k)!;
      }
      return null;
    };
    root.updateMatrixWorld(true);

    const staticGeos: THREE.BufferGeometry[] = [];
    const doorObjs: THREE.Mesh[] = [];
    const meshes: THREE.Mesh[] = [];
    root.traverse((o) => { if ((o as THREE.Mesh).isMesh) meshes.push(o as THREE.Mesh); });
    const breathe = breather();
    for (const mesh of meshes) {
      await breathe();
      const src = mesh.material as THREE.MeshStandardMaterial;
      const name = src.name || '';
      mesh.userData.baked = name;                    // the material's bake name (main.ts: polished floors)
      if (name.startsWith('tbaked_')) {
        // baked radiance / hdrScale, sRGB-encoded -> scale back up, renderer applies AgX
        mesh.material = new THREE.MeshBasicMaterial({ map: src.map, color: hdr, fog: true });
        if (outside) shade(mesh.material as THREE.MeshBasicMaterial);
      } else if (name.startsWith('lbaked_') && lightMapFor(mesh)) {
        const lightMap = lightMapFor(mesh);
        // sharp tiled paving/grass/asphalt x baked light (stored / hdrScale; three divides by pi)
        const map = src.map;
        if (map) map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        mesh.material = new THREE.MeshBasicMaterial({
          map, lightMap, lightMapIntensity: s * Math.PI, fog: true,
        });
        // printed boards lie 4-5 mm before their panels: without the log depth buffer (中 / 低) the card could not tell them apart from
        // ~100 m on, and the row east of the track flickered (owner 2026-12-30). A few steps of depth nearer; that is all it takes
        if (outside && !this.renderer.capabilities.logarithmicDepthBuffer && /stand_board|stand_mural|court_boards/.test(name)) {
          Object.assign(mesh.material, { polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: -4 });
        }
        if (outside) shade(mesh.material as THREE.MeshBasicMaterial);
      } else if (name.startsWith('vbaked')) {
        mesh.material = new THREE.MeshBasicMaterial({ vertexColors: true, color: hdr, fog: true });
        if (outside) { shade(mesh.material as THREE.MeshBasicMaterial); globes(mesh); }
      } else if (name.startsWith('led_')) {
        // 教学楼 interior: the atrium's LED screen and the class signs, glowing (not lit by anything)
        const map = src.map ?? src.emissiveMap;
        if (map) map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        const k = name.startsWith('led_gym') ? 0.55 : 1.25;                 // (the gym's big ones keep their colours: photos)
        mesh.material = new THREE.MeshBasicMaterial({ map, color: new THREE.Color(k, k, k), fog: true });
      } else if (name.startsWith('door_label')) {
        // the fire doors' printed label: on the leaf, unlit; dimmed to sit with the baked surfaces around it
        mesh.material = new THREE.MeshBasicMaterial({ map: src.map, color: new THREE.Color(0.32, 0.32, 0.32), fog: true });
      } else if (name.startsWith('clear_glass')) {
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xcfe0dc, roughness: 0.05, metalness: 0.0, transparent: true, opacity: 0.22,
          envMapIntensity: 1.5, depthWrite: false,
        });
        mesh.renderOrder = 2;
      } else if (name.startsWith('chainlink')) {
        // woven wire fence by the basketball courts: one see-through sheet (alpha = how much wire covers a
        // pixel, so it fades to a thin veil in the distance instead of flickering)
        const map = src.map;
        if (map) map.anisotropy = this.renderer.capabilities.getMaxAnisotropy();
        mesh.material = new THREE.MeshBasicMaterial({
          map, color: new THREE.Color(1.5, 1.5, 1.5), transparent: true, depthWrite: false, side: THREE.DoubleSide, fog: true,
        });
        mesh.renderOrder = 1;
      } else if (name.startsWith('water_bottle')) {
        // the guard house's water bottle. Never the exported material: it refracts (transmission), and for that three.js
        // draws the whole campus a second time whenever this one bottle is in the view's cone (twice more in the mirror)
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0x7cb3e7, roughness: 0.1, metalness: 0, transparent: true, opacity: 0.55, envMapIntensity: 2, depthWrite: false,
        });
        mesh.renderOrder = 2;
      } else if (name.startsWith('dome_metal')) {
        // observatory dome: brushed silver panels reflecting the sky
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xc9ccd1, roughness: 0.32, metalness: 0.95, envMapIntensity: 6, flatShading: true,
        });
      } else if (name.startsWith('gold_leaf')) {
        // gilded lettering (勤慎诚勇)
        // (a pure metal shows only the reflected env, which is the dark ground for letters seen
        // level: the stone and the south gate came out black. Part diffuse + a faint glow keeps it gold.)
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0xe0ae48, roughness: 0.35, metalness: 0.45, envMapIntensity: 6,
          emissive: 0x7a5a1c, emissiveIntensity: 0.55,
        });
      } else if (name.startsWith('school_badge')) {
        // the school badge image, lit live
        mesh.material = new THREE.MeshStandardMaterial({ map: src.map, roughness: 0.55, metalness: 0 });
      } else if (name.startsWith('glass_navy')) {
        // the rear bay of the teaching building: near-black blue glass (owner photos), a darker, bluer
        // version of glass_dark
        mesh.material = new THREE.MeshStandardMaterial({
          color: 0x2c4466, roughness: 0.05, metalness: 0.94, envMapIntensity: 5,
        });
      } else if (name.startsWith('glass_dark')) {
        mesh.material = new THREE.MeshStandardMaterial({
          // tinted window glass: mostly a sky reflection (the scene env is scaled to 0.12, so boost it here)
          color: 0x5d7f8f, roughness: 0.06, metalness: 0.92, envMapIntensity: 7,
        });
      }
      const isDoor = this.doorRoot(mesh) !== null;
      if (isDoor) { doorObjs.push(mesh); continue; }
      if (/cable/i.test(name)) continue; // overhead wires: no collision
      const g = await soup(mesh.geometry, mesh.matrixWorld, breathe);
      g.userData.vbaked = name.startsWith('vbaked');
      staticGeos.push(g);
    }

    return { staticGeos, doorObjs };
  }

  private mergeCollider(geos: THREE.BufferGeometry[]) {
    // one merged BVH for everything static
    const merged = BufferGeometryUtils.mergeGeometries(geos);
    (merged as any).boundsTree = new MeshBVH(merged);
    const m = new THREE.Mesh(merged);
    m.visible = false;
    return m;
  }

  /** The same, off the page's thread (loadPart: the game is already there). */
  private async mergeColliderSoft(geos: THREE.BufferGeometry[]) {
    const merged = await join(geos, breather());
    (merged as any).boundsTree = await treeFor(merged);
    const m = new THREE.Mesh(merged);
    m.visible = false;
    return m;
  }

  /** Textures to the graphics card now, one at a time. */
  private async upload(root: THREE.Object3D, onDone: (f: number) => void = () => {}) {
    await this.packer?.packAll(root, (f) => onDone(0.8 * f));
    const all = new Set<THREE.Texture>();
    root.traverse((c) => {
      const m = (c as THREE.Mesh).material as THREE.MeshBasicMaterial | undefined;
      if (m?.map) all.add(m.map);
      if (m?.lightMap) all.add(m.lightMap);
    });
    const gl = this.renderer.getContext() as WebGL2RenderingContext;
    // (those just packed are there already: waiting for the card after each of them took 5 s in all)
    let n = 0;
    for (const t of all) {
      if (!onCard(this.renderer, t)) { await sendTexture(this.renderer, t); freeImage(t); await settle(gl); }
      onDone(this.packer ? 0.8 : 0.8 * ++n / all.size);
    }
    let sent = 0;                                          // (bytes of models since the card was last waited for)
    // the models too, one at a time (drawn once into a single pixel): all at once on the first step into the building was a hitch
    const rt = new THREE.WebGLRenderTarget(1, 1), s = new THREE.Scene(), cam = new THREE.PerspectiveCamera(), seen = new Set<THREE.BufferGeometry>();
    const mat = new THREE.MeshBasicMaterial(), m = new THREE.Mesh(new THREE.BufferGeometry(), mat);
    m.frustumCulled = false;
    s.add(m);
    const list: THREE.Mesh[] = [];
    root.traverse((o) => { if ((o as THREE.Mesh).isMesh) list.push(o as THREE.Mesh); });
    const breathe = breather();
    let k = 0;
    for (const o of list) {
      onDone(0.8 + 0.2 * k++ / list.length);
      const b = o as unknown as THREE.BatchedMesh;
      if (b.isBatchedMesh) { const ball = new THREE.Sphere(); for (let i = 0; i < b.instanceCount; i++) b.getBoundingSphereAt(b.getGeometryIdAt(i), ball); }
      if (seen.has(o.geometry) || !o.geometry.attributes.position) continue;
      seen.add(o.geometry);
      await bounds(o.geometry, breathe);
      m.geometry = o.geometry;
      const was = this.renderer.getRenderTarget();
      this.renderer.setRenderTarget(rt);
      this.renderer.render(s, cam);
      this.renderer.setRenderTarget(was);
      for (const a of Object.values(o.geometry.attributes)) sent += (a as THREE.BufferAttribute).array?.byteLength ?? 0;
      if (sent > 8e6) { sent = 0; await settle(gl); }
      await breathe();
    }
    rt.dispose(); mat.dispose();
  }

  private async addDoors(doorObjs: THREE.Mesh[]) {
    const breathe = breather();
    // interactive doors: each door node gets its own BVH in local space
    const seen = new Set<THREE.Object3D>();
    for (const m of doorObjs) {
      const node = this.doorRoot(m)!;
      await breathe();
      if (node.name.includes('curtain')) continue;   // door curtains (toilets): soft, one walks through them
      const g = m.geometry;
      (g as any).boundsTree ??= new MeshBVH(g);      // (the dormitory's doors share theirs)
      this.colliders.push({ mesh: m, leaf: true });
      if (seen.has(node)) continue;
      seen.add(node);
      const swingDeg = Number(node.userData.door_swing ?? 85);
      const box = new THREE.Box3().setFromObject(node);
      const n = node.name;
      const label = n.startsWith('door_teach') || n.startsWith('door_canteen') || /^door_dorm\d/.test(n) ? '玻璃门'
        : n.startsWith('door_dorm') ? '寝室门' : n.startsWith('door_lib_gate') ? '闸机'
        : n.startsWith('door_lib_roof') ? '楼顶门' : n.startsWith('door_lib') || /^door_kjg_[a-z]/.test(n) ? '玻璃门' : n.startsWith('door_kjg') ? '房门'
        : n.startsWith('door_tin_stair') || n.startsWith('door_tin_es') || /^door_tin_w[0-3]_/.test(n) ? '防火门'
        : n.startsWith('door_tin_wcs') ? '隔间门' : n.startsWith('door_tin_roof') ? '楼顶门' : n.startsWith('door_tin_east') ? '铁门'
        : n.startsWith('door_tin') ? '教室门' : n.startsWith('door_gym') ? '体育馆门' : '铁门';
      // the fire doors of the stairs and corridor ends stand open (owner 2026-12-21); E still shuts them
      const open = label === '防火门' ? 1 : 0;
      this.doors.push({
        obj: node, base: node.quaternion.clone(), swing: THREE.MathUtils.degToRad(swingDeg),
        t: 0, target: open, center: box.getCenter(new THREE.Vector3()), label, close: label === '寝室门' || label === '房门', group: n.replace(/_\d+$/, ''),
      });
    }
  }

  /**
   * Performance: the interior's ~200 doors are ~800 small meshes (4 material parts each), one draw call
   * each, every frame (and again for the floor mirror). Here the parts that share a material are drawn by one
   * BatchedMesh, every part an instance with its own matrix (update() moves it with its door), culled one by
   * one against the view as before. The original meshes stay where they were, hidden: the colliders and the
   * door logic keep using them. The picture is the same.
   */
  private batchDoors(root: THREE.Object3D, doors: Door[]) {
    root.updateMatrixWorld(true);
    const rootInv = new THREE.Matrix4().copy(root.matrixWorld).invert();
    // parts by material (same look) and vertex layout (one buffer)
    const groups = new Map<string, { mat: THREE.Material; parts: { door: Door; mesh: THREE.Mesh }[] }>();
    for (const d of doors) d.obj.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh || Array.isArray(m.material) || (m as any).isInstancedMesh) return;
      const mat = m.material as THREE.MeshBasicMaterial & THREE.MeshStandardMaterial;
      const g = m.geometry;
      const layout = Object.entries(g.attributes).map(([n, a]) => {
        const b = a as THREE.BufferAttribute;
        return `${n}:${b.itemSize}:${b.normalized}:${b.array.constructor.name}`;
      }).sort().join(',') + `|idx:${!!g.index}` + `|morph:${Object.keys(g.morphAttributes).length}`;
      const c = mat.color;
      const look = `${mat.type}|${mat.name}|${mat.map?.uuid ?? ''}|${mat.vertexColors}|${mat.transparent}|${mat.opacity}|` +
        `${c ? `${c.r},${c.g},${c.b}` : ''}|${mat.side}|${mat.depthWrite}|${m.renderOrder}`;
      const key = look + '#' + layout;
      if (!groups.has(key)) groups.set(key, { mat, parts: [] });
      groups.get(key)!.parts.push({ door: d, mesh: m });
    });
    const mtx = new THREE.Matrix4();
    for (const { mat, parts } of groups.values()) {
      if (parts.length < 2 || Object.keys(parts[0].mesh.geometry.morphAttributes).length) continue;
      let nv = 0, ni = 0;
      const ids = new Map<THREE.BufferGeometry, number>();             // (a leaf copied to many rooms is stored once)
      for (const mesh of new Map(parts.map((p) => [p.mesh.geometry, p.mesh])).values()) {
        nv += mesh.geometry.attributes.position.count;
        ni += mesh.geometry.index ? mesh.geometry.index.count : 0;
      }
      const batch = new THREE.BatchedMesh(parts.length, nv, Math.max(ni, 1), mat);
      batch.name = 'batched_doors';                 // (no door_ prefix: doorRoot() must not take it for a door)
      batch.renderOrder = parts[0].mesh.renderOrder;
      batch.frustumCulled = false;                   // (each part is culled on its own)
      for (const p of parts) {
        let geo = ids.get(p.mesh.geometry);
        if (geo === undefined) ids.set(p.mesh.geometry, geo = batch.addGeometry(p.mesh.geometry));
        const id = batch.addInstance(geo);
        batch.setMatrixAt(id, mtx.multiplyMatrices(rootInv, p.mesh.matrixWorld));
        (p.door.parts ??= []).push({ batch, id, mesh: p.mesh });
        p.mesh.visible = false;
      }
      root.add(batch);
    }
    this.batchRootInv.set(root, rootInv);
  }
  private batchRootInv = new Map<THREE.Object3D, THREE.Matrix4>();
  private bm = new THREE.Matrix4();

  private doorRoot(o: THREE.Object3D): THREE.Object3D | null {
    // outermost door_ node: a door's material parts are children of its first part (bake_export.py)
    let root: THREE.Object3D | null = null;
    for (let p: THREE.Object3D | null = o; p; p = p.parent) if (p.name.startsWith('door_')) root = p;
    return root;
  }

  private q = new THREE.Quaternion();
  private axis = new THREE.Vector3(0, 1, 0);

  update(dt: number) {
    for (const d of this.doors) {
      if (d.t === d.target) continue;
      this.swinging.add(d);
      const step = dt * 1.4;
      d.t = d.target > d.t ? Math.min(d.target, d.t + step) : Math.max(d.target, d.t - step);
      const e = d.t * d.t * (3 - 2 * d.t); // smoothstep
      this.q.setFromAxisAngle(this.axis, d.swing * e);
      d.obj.quaternion.copy(this.q).multiply(d.base);
      d.obj.updateMatrixWorld(true);
      for (const p of d.parts ?? []) {
        const inv = this.batchRootInv.get(p.batch.parent!);
        p.batch.setMatrixAt(p.id, inv ? this.bm.multiplyMatrices(inv, p.mesh.matrixWorld) : p.mesh.matrixWorld);
      }
      const box = new THREE.Box3().setFromObject(d.obj);
      box.getCenter(d.center);
    }
    const b = this.passLeaves ? this.body : null;
    if (b) for (const d of this.doors) if (d.t === 1 && Math.abs(d.center.x - b.x) < 1.8 && Math.abs(d.center.z - b.z) < 1.8 && Math.abs(d.center.y - b.y - 1) < 2) this.swinging.add(d);
    for (const d of this.swinging) if (!this.leafBy(d) && d.t === d.target) this.swinging.delete(d);
  }

  /** Who walks here (main.ts: the player's place): a leaf that comes to them swings through them, and is solid again once they are clear of it. */
  body: THREE.Vector3 | null = null;
  /** 抓老六: no leaf that stands open holds one up in a race or a chase (nobody else there is held up by them either). */
  passLeaves = false;
  private swinging = new Set<Door>();
  private leaves = new WeakMap<Door, Collider[]>();
  private inv = new THREE.Matrix4();
  private at = new THREE.Vector3();
  private leafBy(d: Door) {
    const p = this.body;
    if (!p) return false;
    let l = this.leaves.get(d), any = false;
    if (!l) this.leaves.set(d, l = this.colliders.filter((c) => { for (let o: THREE.Object3D | null = c.mesh; o; o = o.parent) if (o === d.obj) return true; return false; }));
    for (const c of l) {
      const g = c.mesh.geometry;
      if (!g.boundingBox) g.computeBoundingBox();
      // (a leaf only turns about the upright: in its own frame it is a box, and the player an upright post)
      const b = g.boundingBox!, q = this.at.copy(p).applyMatrix4(this.inv.copy(c.mesh.matrixWorld).invert());
      const away = Math.hypot(Math.max(b.min.x - q.x, 0, q.x - b.max.x), Math.max(b.min.z - q.z, 0, q.z - b.max.z));
      c.soft = q.y < b.max.y && q.y + 1.75 > b.min.y && away < (this.passLeaves && d.t > 0.9 ? 0.6 : d.t === d.target ? 0.3 : 0.42);
      any ||= c.soft;
    }
    return any;
  }

  private seatsBy: Seat[] = [];
  private seatsAt = new THREE.Vector3(Infinity, 0, 0);
  private seatsOf = -1;
  /** The nearest free chair within reach of p (classrooms whose furniture is shown); else, in a long row, the one looked at. */
  seatNear(p: THREE.Vector3, facing: number, reach = 0.95): Seat | null {
    let best: Seat | null = null, bd = reach;
    // (thousands of seats: the ones within 5.5 m, looked up anew every 2 m)
    if (this.seatsOf !== this.seats.length || !(this.seatsAt.distanceToSquared(p) < 4)) {
      this.seatsOf = this.seats.length; this.seatsAt.copy(p);
      this.seatsBy = this.seats.filter((s) => Math.abs(s.p.x - p.x) < 5.5 && Math.abs(s.p.z - p.z) < 5.5);
    }
    for (const s of this.seatsBy) {
      const dx = s.p.x - p.x;
      if (dx >= bd || -dx >= bd || Math.abs(s.p.y - p.y) > 0.6 || !s.room.visible || !s.room.parent?.visible) continue;
      const d = Math.hypot(dx, s.p.z - p.z);
      if (d < bd) { bd = d; best = s; }
    }
    if (best) return best;
    const fx = -Math.sin(facing), fz = -Math.cos(facing);
    let score = 0.5;                                    // (metres beside the line of sight; a farther one counts a little less)
    for (const s of this.seatsBy) {
      if (!s.walls || Math.abs(s.p.y - p.y) > 0.6 || !s.room.visible) continue;
      const dx = s.p.x - p.x, dz = s.p.z - p.z, along = dx * fx + dz * fz;
      if (along < 0.5 || along > 3.4) continue;
      const v = Math.abs(dx * fz - dz * fx) + along * 0.05;
      if (v < score && !this.wallBetween(s.walls, p, s.p)) { score = v; best = s; }
    }
    return best;
  }

  private sightRay = new THREE.Ray();
  /** Does a wall of the part stand between the two places (at the height of the eyes of one who sits)? */
  private wallBetween(walls: THREE.Mesh, a: THREE.Vector3, b: THREE.Vector3) {
    const r = this.sightRay, y = Math.max(a.y, b.y) + 1.3;
    r.origin.set(a.x, y, a.z);
    r.direction.set(b.x - a.x, 0, b.z - a.z);
    const far = r.direction.length();
    r.direction.divideScalar(far);
    return !!(walls.geometry as unknown as { boundsTree: MeshBVH }).boundsTree.raycastFirst(r, THREE.DoubleSide, 0, far);
  }

  /** Does a door whose name starts with prefix stand open? */
  doorOpen(prefix: string) { return this.doors.some((d) => d.t > 0 && d.obj.name.startsWith(prefix)); }

  /** Doors whose leaves share a gate: toggle all leaves near the player together, and every leaf of the
   * same door (names door_x_0, door_x_1: the two leaves of a double door). */
  toggleDoorsNear(p: THREE.Vector3, facing: number, radius = 2.4) {
    const one = this.doorNear(p, facing, radius);
    if (!one) return false;
    if (one.close) { one.target = one.target < 0.5 ? 1 : 0; return true; }
    const near = this.doors.filter((d) => this.opens(d) && d.center.distanceTo(p) < radius);
    const open = near[0].target < 0.5;
    const groups = new Set(near.map((d) => d.group));
    for (const d of this.doors) if (groups.has(d.group)) d.target = open ? 1 : 0;
    return true;
  }

  /** The buildings' street doors stay shut until their inside is there (behind them is an empty shell without floors: one fell under the 教学楼). */
  dormIn = false;
  gymIn = false;
  teachIn = false;
  canteenIn = false;
  libraryIn = false;
  kjgIn = false;
  /** Insides that could not be downloaded, also after trying again (main.ts interiors: 'teach_in' ...). */
  failed = new Set<string>();
  /** The part a street door waits for; null: it opens. */
  private waitsFor(d: Door) {
    const n = d.obj.name;
    return !this.teachIn && n.startsWith('door_teach') ? 'teach_in' : !this.canteenIn && n.startsWith('door_canteen') ? 'canteen_in'
      : !this.dormIn && n.startsWith('door_dorm') ? 'dorm_in' : !this.gymIn && n.startsWith('door_gym') ? 'gym_in'
      : !this.libraryIn && n.startsWith('door_lib') ? 'library_in' : !this.kjgIn && n.startsWith('door_kjg') ? 'kjg_in' : null;
  }
  private opens(d: Door) { return !d.close && d.label !== '闸机' && !this.waitsFor(d); }

  /**
   * The 教学楼's small side door (teach_old.EDOOR_Y): its leaf comes with the inside, until then the doorway was an open hole into
   * the shell. An unseen wall stands in it so long.
   */
  private sideDoor: Collider | null = null;
  private plugSideDoor() {
    const g = new THREE.BoxGeometry(0.3, 2.3, 1.4).toNonIndexed().translate(12.85, 2.6, -102.45);
    (g as any).boundsTree = new MeshBVH(g);
    const m = new THREE.Mesh(g);
    m.visible = false;
    this.colliders.push(this.sideDoor = { mesh: m });
  }
  /** The 教学楼's inside is there: its doors open, the side door has its own leaf. */
  teachReady() {
    this.teachIn = true;
    if (this.sideDoor) this.sideDoor.off = true;
  }

  /** A door by p that stays shut because its inside is not there yet: what to say (main.ts shows it; owner 2026-12-24: 有些门打不开). */
  waiting(p: THREE.Vector3, radius = 2.4) {
    if (this.dormIn && this.gymIn && this.teachIn && this.canteenIn && this.libraryIn && this.kjgIn) return null;
    const d = this.doors.find((d) => !d.close && d.label !== '闸机' && !this.opens(d) && d.center.distanceTo(p) < radius);
    const side = !d && !this.teachIn && Math.hypot(p.x - 12.7, p.y - 1.5, p.z + 102.45) < radius;
    if (!d && !side) return null;
    return `${d?.label ?? '小门'}：${this.failed.has(d ? this.waitsFor(d)! : 'teach_in') ? '里面没有下载成功，请刷新页面再进' : '里面还在布置，请稍等一下'}`;
  }

  /** facing: the dormitory's and the 科技馆's room doors stand close together on both sides of a narrow corridor: there the one looked at. */
  doorNear(p: THREE.Vector3, facing: number, radius = 2.4) {
    const first = this.doors.find((d) => this.opens(d) && d.center.distanceTo(p) < radius);
    if (first) return first;
    const x = p.x - Math.sin(facing) * 0.7, z = p.z - Math.cos(facing) * 0.7;
    let best: Door | null = null, bd = 1.7;
    for (const d of this.doors) {
      if (!d.close || Math.abs(d.center.y - p.y - 1.05) > 1) continue;
      const r = Math.hypot(d.center.x - x, d.center.z - z);
      if (r < bd) { bd = r; best = d; }
    }
    return best;
  }
}
