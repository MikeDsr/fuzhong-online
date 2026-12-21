import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { MeshBVH } from 'three-mesh-bvh';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { Collider } from './world';
import { PERF_OFF } from './perf';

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
 */
class TreeCull {
  private sets: { inst: THREE.InstancedMesh; all: Float32Array; c: Float32Array; r: Float32Array; shown: number }[] = [];
  private fr = new THREE.Frustum();
  private pm = new THREE.Matrix4();
  private s = new THREE.Sphere();

  add(inst: THREE.InstancedMesh) {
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
    this.sets.push({ inst, all, c, r, shown: -1 });
  }

  install(scene: THREE.Scene) {
    const prev = scene.onBeforeRender;
    // (a Scene's onBeforeRender gets (renderer, scene, camera, renderTarget): at the start of each render)
    scene.onBeforeRender = (...a: any[]) => {
      (prev as (...x: any[]) => void).apply(scene, a);
      this.update(a[2] as THREE.Camera);
    };
  }

  private update(camera: THREE.Camera) {
    camera.updateMatrixWorld();
    this.fr.setFromProjectionMatrix(this.pm.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const s = this.s;
    for (const t of this.sets) {
      const dst = t.inst.instanceMatrix.array as Float32Array;
      let k = 0;
      const n = t.r.length;
      let same = t.shown >= 0;
      for (let i = 0; i < n; i++) {
        s.center.set(t.c[i * 3], t.c[i * 3 + 1], t.c[i * 3 + 2]);
        s.radius = t.r[i];
        if (!this.fr.intersectsSphere(s)) continue;
        if (same && (k >= t.shown || dst[k * 16 + 12] !== t.all[i * 16 + 12] || dst[k * 16 + 14] !== t.all[i * 16 + 14])) same = false;
        if (!same) for (let j = 0; j < 16; j++) dst[k * 16 + j] = t.all[i * 16 + j];
        k++;
      }
      if (same && k === t.shown) continue;          // the same trees as the last render: nothing to upload
      t.inst.count = k;
      t.shown = k;
      t.inst.instanceMatrix.clearUpdateRanges();
      t.inst.instanceMatrix.addUpdateRange(0, k * 16);
      t.inst.instanceMatrix.needsUpdate = true;
    }
  }
}
const cull = new TreeCull();

export async function loadTrees(scene: THREE.Scene, colliders: Collider[], get: (rel: string) => Promise<ArrayBuffer>) {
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
      if (!PERF_OFF) cull.add(inst);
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
