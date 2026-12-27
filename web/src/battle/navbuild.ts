import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { World } from '../world';
import type { Nav } from '../npc/nav';

/**
 * Makes assets/battle/indoor.bin: where the bots of 和平附中 can walk INSIDE the buildings, storey by storey (nav.png has only the
 * outdoors and one floor per place). Not part of the game: it runs in the dev server's page, on the game's own colliders,
 * once after an interior has changed:
 *
 *   npm run dev, open http://localhost:5173/?intro=0 , enter, wait until all interiors are in, then in the browser console
 *   await __game.buildIndoorNav()          → downloads indoor.bin; put it into web/public/assets/battle/
 *
 * A cell (0.3 m) is walkable where a floor has head room for a person (radius 0.22 m; 0.17 m against furniture); two cells are joined
 * when the step between them is at most 0.45 m and nothing stands in between. Doors do not count: a bot opens them (sim.ts).
 * Only what can be reached from outside is kept.
 * File (gzip): Uint32 count, Float32 cell size, then arrays: Int16 i, Int16 j (cells from 0,0 of the campus frame), Int16 height cm,
 * Uint8 flags (1 joined to +x, 2 joined to +y, 4 a cell of the outdoor grid is here too, bits 4-7 building).
 */
export const CS = 0.3;
const HEIGHT = 1.72, STEP = 0.45, R = 0.22, R_F = 0.17;
const WALK = Math.cos(THREE.MathUtils.degToRad(50));
/** Building boxes (Blender x0, y0, x1, y1, top z), in the order of data.ts BUILDINGS. */
export const BOXES: [string, number, number, number, number, number][] = [
  ['teach', 8, 78, 125, 119, 24],
  ['canteen', -168, 50, -106, 104, 13],
  ['gym', -4, 214, 66, 275, 14],
  ['dorm', -165, -2, -40, 24, 26],
  ['library', 97, 24, 135, 71, 13],                                       // (with the terrace on its roof)
  ['kjg', 47, -5, 120, 23, 13],                                           // 科技馆 and 小会议厅
];

export async function buildIndoorNav(world: World, nav: Nav, log: (s: string) => void = console.log) {
  const list = world.colliders.filter((c) => { for (let o: THREE.Object3D | null = c.mesh; o; o = o.parent) if (o.name.startsWith('door_')) return false; return true; })
    .map((c) => {
      const g = c.mesh.geometry;
      c.mesh.updateMatrixWorld(true);
      if (!g.boundingBox) g.computeBoundingBox();
      return { bvh: (g as unknown as { boundsTree: MeshBVH }).boundsTree, m: c.mesh.matrixWorld.clone(), inv: c.mesh.matrixWorld.clone().invert(),
        box: g.boundingBox!.clone().applyMatrix4(c.mesh.matrixWorld), r: c.furniture ? R_F : R, g };
    });
  log(`[indoor] ${list.length} colliders`);
  const ray = new THREE.Ray(), dir = new THREE.Vector3(), n = new THREE.Vector3(), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const seg = new THREE.Line3(), box = new THREE.Box3(), tp = new THREE.Vector3(), cp = new THREE.Vector3(), v = new THREE.Vector3();
  const faceY = (it: typeof list[0], fi: number) => {
    const p = it.g.attributes.position, ix = it.g.index!;
    a.fromBufferAttribute(p, ix.getX(fi * 3)); b.fromBufferAttribute(p, ix.getX(fi * 3 + 1)); c.fromBufferAttribute(p, ix.getX(fi * 3 + 2));
    return Math.abs(n.subVectors(c, b).cross(a.sub(b)).normalize().transformDirection(it.m).y);
  };
  const near = (x: number, z: number, m: number) => list.filter((it) => x > it.box.min.x - m && x < it.box.max.x + m && z > it.box.min.z - m && z < it.box.max.z + m);
  const blocked = (items: typeof list, x: number, h: number, z: number) => items.some((it) => {
    if (h > it.box.max.y || h + HEIGHT < it.box.min.y) return false;
    seg.start.set(x, h + HEIGHT - it.r, z).applyMatrix4(it.inv);
    seg.end.set(x, h + it.r + (it.r === R ? 0.42 : 0.34), z).applyMatrix4(it.inv);      // (stairs and sills: one steps over them)
    box.makeEmpty().expandByPoint(seg.start).expandByPoint(seg.end);
    box.min.addScalar(-it.r); box.max.addScalar(it.r);
    let hit = false;
    it.bvh.shapecast({
      intersectsBounds: (bb) => bb.intersectsBox(box),
      intersectsTriangle: (tri) => {
        if (tri.closestPointToSegment(seg, tp, cp) < it.r && cp.sub(tp).normalize().y <= WALK) { hit = true; return true; }
        return false;
      },
    });
    return hit;
  });
  const cast = (items: typeof list, ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, far: number) => items.some((it) => {
    ray.origin.set(ox, oy, oz).applyMatrix4(it.inv);
    ray.direction.copy(dir.set(dx, dy, dz)).transformDirection(it.inv);
    const h = it.bvh.raycastFirst(ray, THREE.DoubleSide);
    return !!h && h.distance < far;
  });

  const I: number[] = [], J: number[] = [], H: number[] = [], F: number[] = [];
  for (let bi = 0; bi < BOXES.length; bi++) {
    const [name, x0, y0, x1, y1, top] = BOXES[bi];
    const i0 = Math.floor(x0 / CS), i1 = Math.ceil(x1 / CS), j0 = Math.floor(y0 / CS), j1 = Math.ceil(y1 / CS);
    const W = i1 - i0, D = j1 - j0;
    const cols: number[][] = Array.from({ length: W * D }, () => []);       // node ids per column
    const ii: number[] = [], jj: number[] = [], hh: number[] = [], ff: number[] = [];
    let t = performance.now();
    for (let j = 0; j < D; j++) {
      const y = (j0 + j + 0.5) * CS;
      for (let i = 0; i < W; i++) {
        const x = (i0 + i + 0.5) * CS, z = -y, items = near(x, z, 0.4);
        // the middle and four places around it: door sills have gaps a hand wide in the floor
        const floors: number[] = [];
        for (const [ox, oz] of [[0, 0], [0.13, 0], [-0.13, 0], [0, 0.13], [0, -0.13]]) {
          const hits: [number, boolean][] = [];
          for (const it of items) {
            ray.origin.set(x + ox, 60, z + oz).applyMatrix4(it.inv);
            ray.direction.copy(dir.set(0, -1, 0)).transformDirection(it.inv);
            for (const h of it.bvh.raycast(ray, THREE.DoubleSide)) {
              const wy = v.copy(h.point).applyMatrix4(it.m).y;
              hits.push([wy, it.r === R && faceY(it, h.faceIndex!) >= WALK]);
            }
          }
          hits.sort((p, q) => q[0] - p[0]);                                  // top first
          for (let k = 0; k < hits.length; k++) {
            const [h, floor] = hits[k];
            let a = k - 1;
            while (a >= 0 && hits[a][0] - h < 0.06) a--;                      // (a door mat does not take head room)
            if (!floor || h > top || (a >= 0 && hits[a][0] - h < HEIGHT)) continue;
            if (!floors.some((o) => Math.abs(o - h) < 0.3)) floors.push(h);
          }
        }
        for (const h of floors) {
          if (blocked(items, x, h, z)) continue;
          cols[j * W + i].push(hh.length);
          ii.push(i); jj.push(j); hh.push(h); ff.push(0);
        }
      }
      if (performance.now() - t > 3000) { t = performance.now(); log(`[indoor] ${name} row ${j}/${D}, ${hh.length} cells`); await new Promise((r) => setTimeout(r, 0)); }
    }
    // joined to the next cell in +x / +y
    const nb: number[][] = hh.map(() => []);
    for (let k = 0; k < hh.length; k++) {
      const x = (i0 + ii[k] + 0.5) * CS, y = (j0 + jj[k] + 0.5) * CS;
      for (const [di, dj, bit] of [[1, 0, 1], [0, 1, 2]]) {
        const i = ii[k] + di, j = jj[k] + dj;
        if (i >= W || j >= D) continue;
        const m = cols[j * W + i].find((o) => Math.abs(hh[o] - hh[k]) <= STEP);
        if (m === undefined) continue;
        const items = near(x, -y, 0.5), y0b = Math.max(hh[k], hh[m]);
        if ([0.5, 1.2].some((dh) => cast(items, x, y0b + dh, -y, di, 0, -dj, CS) || cast(items, x + di * CS, y0b + dh, -(y + dj * CS), -di, 0, dj, CS))) continue;
        ff[k] |= bit; nb[k].push(m); nb[m].push(k);
      }
    }
    // reached from outside: from every cell that lies on the outdoor grid
    const seen = new Uint8Array(hh.length), stack: number[] = [], out = new Uint8Array(hh.length);
    for (let k = 0; k < hh.length; k++) {
      const x = (i0 + ii[k] + 0.5) * CS, y = (j0 + jj[k] + 0.5) * CS;
      if (nav.walkable(x, y) && Math.abs(nav.height(x, y) - hh[k]) < 0.25) { out[k] = 1; seen[k] = 1; stack.push(k); }
    }
    while (stack.length) { const k = stack.pop()!; for (const m of nb[k]) if (!seen[m]) { seen[m] = 1; stack.push(m); } }
    // of the outdoor ones only the seam next to the inside (3 cells)
    const dist = new Uint8Array(hh.length).fill(99), q: number[] = [];
    for (let k = 0; k < hh.length; k++) if (seen[k] && !out[k]) { dist[k] = 0; q.push(k); }
    for (let h = 0; h < q.length; h++) for (const m of nb[q[h]]) if (dist[m] > dist[q[h]] + 1) { dist[m] = dist[q[h]] + 1; q.push(m); }
    let kept = 0;
    for (let k = 0; k < hh.length; k++) {
      if (!seen[k] || dist[k] > 3) continue;
      I.push(i0 + ii[k]); J.push(j0 + jj[k]); H.push(Math.round(hh[k] * 100)); F.push(ff[k] | (out[k] ? 4 : 0) | (bi << 4));
      kept++;
    }
    log(`[indoor] ${name}: ${hh.length} cells, ${kept} kept`);
  }
  const N = I.length, buf = new ArrayBuffer(8 + N * 7), dv = new DataView(buf);
  dv.setUint32(0, N, true); dv.setFloat32(4, CS, true);
  new Int16Array(buf, 8, N).set(I); new Int16Array(buf, 8 + N * 2, N).set(J); new Int16Array(buf, 8 + N * 4, N).set(H);
  new Uint8Array(buf, 8 + N * 6, N).set(F);
  const gz = await new Response(new Blob([buf]).stream().pipeThrough(new CompressionStream('gzip'))).blob();
  log(`[indoor] ${N} cells, ${(gz.size / 1024).toFixed(0)} KB`);
  return gz;
}

export async function saveIndoorNav(world: World, nav: Nav) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(await buildIndoorNav(world, nav));
  a.download = 'indoor.bin';
  a.click();
}
