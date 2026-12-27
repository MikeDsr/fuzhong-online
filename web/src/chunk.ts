import * as THREE from 'three';
import { breather } from './pace';

/**
 * Performance: the baked models come as one mesh per material for the whole campus (or the whole 教学楼
 * interior), so three.js — which skips a mesh only when all of it is out of view — drew nearly every triangle
 * every frame, also what is behind the camera. Here each big opaque mesh is cut into pieces by where its
 * triangles are (a grid of `cell` metres across, and `band` metres in height: the floors of a building), so
 * the pieces out of view are skipped (the floor mirror's view too). The pieces share the original vertex data
 * (only the triangle list is split): same triangles, same materials, the same picture.
 * split: instead of the height bands, a number for each triangle's place (annex.ts: the storey; from its middle, lowest and highest point); kept as geometry.userData.part.
 * Run before the first render; colliders are built from the original meshes before this.
 */
export async function chunkMeshes(root: THREE.Object3D, cell: number, band = 1e6, minTris = 3000, split: ((v: THREE.Vector3, lo: number, hi: number) => number) | null = null) {
  root.updateMatrixWorld(true);
  const meshes: THREE.Mesh[] = [];
  root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || (m as any).isInstancedMesh || (m as any).isBatchedMesh || Array.isArray(m.material)) return;
    if (m.material.transparent || m.children.length) return;       // (glass: keep its draw order as it was)
    for (let p: THREE.Object3D | null = m; p; p = p.parent) if (p.name.startsWith('door_')) return;   // doors move
    const g = m.geometry;
    const tris = (g.index ? g.index.count : g.attributes.position.count) / 3;
    if (tris >= minTris && !Object.keys(g.morphAttributes).length) meshes.push(m);
  });
  const v = new THREE.Vector3();
  let made = 0;
  const breathe = breather();
  for (const m of meshes) {
    const g = m.geometry, pos = g.attributes.position, idx = g.index;
    const n = (idx ? idx.count : pos.count) / 3;
    const buckets = new Map<string, number[]>();
    const mw = m.matrixWorld;
    for (let t = 0; t < n; t++) {
      if (t % 4000 === 0) await breathe();
      const a = idx ? idx.getX(t * 3) : t * 3, b = idx ? idx.getX(t * 3 + 1) : t * 3 + 1, c = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
      v.set((pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3, (pos.getY(a) + pos.getY(b) + pos.getY(c)) / 3,
        (pos.getZ(a) + pos.getZ(b) + pos.getZ(c)) / 3).applyMatrix4(mw);
      const k = `${Math.floor(v.x / cell)},${split ? split(v, Math.min(pos.getY(a), pos.getY(b), pos.getY(c)) + mw.elements[13], Math.max(pos.getY(a), pos.getY(b), pos.getY(c)) + mw.elements[13]) : Math.floor(v.y / band)},${Math.floor(v.z / cell)}`;
      let list = buckets.get(k);
      if (!list) buckets.set(k, list = []);
      list.push(a, b, c);
    }
    if (buckets.size < 2 && !split) continue;
    const parent = m.parent!;
    const big = pos.count > 65535;
    for (const [key, list] of buckets) {
      await breathe();
      const cg = new THREE.BufferGeometry();
      for (const [name, attr] of Object.entries(g.attributes)) cg.setAttribute(name, attr);   // shared buffers
      cg.setIndex(new THREE.BufferAttribute(big ? new Uint32Array(list) : new Uint16Array(list), 1));
      // bounds of this piece only (computeBoundingSphere would take every vertex of the shared buffer)
      const box = new THREE.Box3();
      for (const i of list) box.expandByPoint(v.fromBufferAttribute(pos, i));
      if (split) cg.userData.part = Number(key.split(',')[1]);
      cg.boundingBox = box;
      cg.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
      const piece = new THREE.Mesh(cg, m.material);
      piece.name = m.name;
      piece.userData = m.userData;
      piece.renderOrder = m.renderOrder;
      piece.position.copy(m.position);
      piece.quaternion.copy(m.quaternion);
      piece.scale.copy(m.scale);
      parent.add(piece);
      made++;
    }
    parent.remove(m);
  }
  return { meshes: meshes.length, pieces: made };
}
