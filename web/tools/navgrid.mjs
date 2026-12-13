// Walkable-ground grid for the NPCs (src/npc/nav.ts): which 0.5 m cells a person can stand in, the ground
// height there, and which neighbours can be walked to. It is measured on the game's own colliders, the
// same way the player's capsule meets them (src/player.ts), so NPCs only go where a player can walk:
//   - a cell is walkable if a surface no steeper than 50 deg has head room for a 1.72 m capsule
//     (r 0.25) above it; where there are several floors (the gym bridge over 玄风桥路) the lowest wins;
//   - two neighbours connect if their heights differ by <= 0.45 m (the player's step) and nothing
//     stands between them at knee and chest height (thin fences, rails, posts);
//   - only cells joined to the north gate count (no rooftops or closed courtyards).
// Output: public/assets/campus/nav.png (RGBA: R,G = height in cm + 2000 (16 bit), B = flags 1 walkable,
// 2 joined to +x, 4 joined to +y, A 255) and nav.json (grid origin, cell size, size). Blender axes:
// x = cell i, y (into campus) = cell j; three.js gets (x, h, -y).
//
//   node tools/navgrid.mjs           (npm run nav; rebuild_and_bake.bat runs it after every bake)
import fs from 'node:fs';
import zlib from 'node:zlib';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import draco3d from 'draco3dgltf';
import * as THREE from 'three';
import { MeshBVH } from 'three-mesh-bvh';

const DIR = 'public/assets/campus';
const CS = 0.5;                                  // cell size, m
const X0 = -192, X1 = 144, Y0 = -24, Y1 = 284;   // Blender frame: the campus and the street before the gate
const RADIUS = 0.25, HEIGHT = 1.72, STEP = 0.45;
const WALKABLE = Math.cos(THREE.MathUtils.degToRad(50));
const START = [0.0, 8.0];                        // inside the north gate

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
});

// ---- the colliders, as world.ts and trees.ts build them (three.js frame)
const pos = [];
function addMeshes(doc, xform) {
  for (const scene of doc.getRoot().listScenes()) {
    scene.traverse((node) => {
      const mesh = node.getMesh();
      if (!mesh) return;
      if (/cable/i.test(node.getName()) || /cable/i.test(mesh.getName())) return;   // overhead wires: no collision
      const M = new THREE.Matrix4().fromArray(node.getWorldMatrix());
      for (const prim of mesh.listPrimitives()) {
        if (xform && !xform.keep(prim)) continue;
        const P = prim.getAttribute('POSITION').getArray();
        const I = prim.getIndices()?.getArray();
        const n = I ? I.length : P.length / 3;
        const v = new THREE.Vector3();
        for (let k = 0; k < n; k++) {
          const i = I ? I[k] : k;
          v.set(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]).applyMatrix4(M);
          if (xform) v.applyMatrix4(xform.M);
          pos.push(v.x, v.y, v.z);
        }
      }
    });
  }
}
addMeshes(await io.read(`${DIR}/scene.glb`));
const trees = JSON.parse(fs.readFileSync(`${DIR}/trees.json`, 'utf8'));
const hedgeDocs = new Map();
const q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
for (const [v, x, y, z, yaw, s] of trees.instances) {
  if (!v.startsWith('shrub') && !v.startsWith('hedge')) {            // trunk: a cylinder r 0.28 s, 3 m
    const c = new THREE.CylinderGeometry(0.28 * s, 0.28 * s, 3, 8).toNonIndexed();
    c.translate(x, y + 1.5, z);
    pos.push(...c.getAttribute('position').array);
  } else if (v.startsWith('hedge')) {                                // a hedge's opaque core
    if (!hedgeDocs.has(v)) hedgeDocs.set(v, await io.read(`public/assets/trees/${v}.glb`));
    q.setFromAxisAngle(up, yaw);
    const M = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), q, new THREE.Vector3(s, s, s));
    addMeshes(hedgeDocs.get(v), { M, keep: (prim) => !prim.getMaterial()?.getBaseColorTexture() });
  }
}
const geo = new THREE.BufferGeometry();
geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
const bvh = new MeshBVH(geo);
const P = geo.getAttribute('position');
const index = geo.index;                          // MeshBVH adds one (and reorders it)
console.log(`[nav] ${(pos.length / 9) | 0} triangles`);

const NX = Math.round((X1 - X0) / CS), NY = Math.round((Y1 - Y0) / CS);
const H = new Float32Array(NX * NY).fill(NaN);
const F = new Uint8Array(NX * NY);
const ray = new THREE.Ray();
const down = new THREE.Vector3(0, -1, 0);
const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
const seg = new THREE.Line3(), box = new THREE.Box3();
const tp = new THREE.Vector3(), cp = new THREE.Vector3();

function faceNormal(fi) {
  const i0 = index.getX(fi * 3), i1 = index.getX(fi * 3 + 1), i2 = index.getX(fi * 3 + 2);
  a.fromBufferAttribute(P, i0); b.fromBufferAttribute(P, i1); c.fromBufferAttribute(P, i2);
  return n.subVectors(c, b).cross(a.clone().sub(b)).normalize();
}

/** Is there anything a capsule standing at ground height h would bump into (walls, posts, not ground)? */
function blocked(x, h, z) {
  seg.start.set(x, h + HEIGHT - RADIUS, z);
  seg.end.set(x, h + RADIUS + 0.05, z);
  box.makeEmpty().expandByPoint(seg.start).expandByPoint(seg.end);
  box.min.addScalar(-RADIUS); box.max.addScalar(RADIUS);
  let hit = false;
  bvh.shapecast({
    intersectsBounds: (bb) => bb.intersectsBox(box),
    intersectsTriangle: (tri) => {
      const d = tri.closestPointToSegment(seg, tp, cp);
      if (d < RADIUS) {
        const dir = cp.clone().sub(tp).normalize();
        if (dir.y <= WALKABLE) { hit = true; return true; }
      }
      return false;
    },
  });
  return hit;
}

const t0 = Date.now();
for (let j = 0; j < NY; j++) {
  for (let i = 0; i < NX; i++) {
    const x = X0 + (i + 0.5) * CS, y = Y0 + (j + 0.5) * CS;
    ray.set(new THREE.Vector3(x, 60, -y), down);
    const hits = bvh.raycast(ray, THREE.DoubleSide).sort((p, q2) => q2.point.y - p.point.y);  // top first
    // floors: surfaces no steeper than 50 deg. The lowest one with head room wins (several floors: the
    // ground under a bridge, not its deck). Any surface less than a person's height above a floor makes
    // it no floor: ground_far lies 14 cm under every surface, a bench seat over the ground under it
    for (let k = hits.length - 1; k >= 0; k--) {
      if (Math.abs(faceNormal(hits[k].faceIndex).y) < WALKABLE) continue;
      const hk = hits[k].point.y;
      if (k > 0 && hits[k - 1].point.y - hk < HEIGHT) continue;
      if (!blocked(x, hk, -y)) { H[j * NX + i] = hk; F[j * NX + i] = 1; break; }
    }
  }
  if (j % 100 === 0) console.log(`[nav] row ${j}/${NY} ${((Date.now() - t0) / 1000).toFixed(0)} s`);
}

// edges to +x and +y: step height and nothing in between at knee and chest height
const hray = new THREE.Ray();
function clear(i, j, i2, j2) {
  const k = j * NX + i, k2 = j2 * NX + i2;
  if (!(F[k] & 1) || !(F[k2] & 1)) return false;
  if (Math.abs(H[k] - H[k2]) > STEP) return false;
  const x = X0 + (i + 0.5) * CS, y = Y0 + (j + 0.5) * CS;
  const x2 = X0 + (i2 + 0.5) * CS, y2 = Y0 + (j2 + 0.5) * CS;
  const top = Math.max(H[k], H[k2]);
  for (const dh of [0.55, 1.2]) {
    hray.origin.set(x, top + dh, -y);
    hray.direction.set(x2 - x, 0, -(y2 - y)).normalize();
    const h = bvh.raycastFirst(hray, THREE.DoubleSide);
    if (h && h.distance < CS) return false;
  }
  return true;
}
for (let j = 0; j < NY; j++) {
  for (let i = 0; i < NX; i++) {
    if (i + 1 < NX && clear(i, j, i + 1, j)) F[j * NX + i] |= 2;
    if (j + 1 < NY && clear(i, j, i, j + 1)) F[j * NX + i] |= 4;
  }
}

// NPCs stay inside the campus wall (the red line of the site plan, map.json 'boundary'): the street and
// the strips outside the fence are walkable for the player, but a short cut round the outside is not
// what a student takes
const boundary = JSON.parse(fs.readFileSync(`${DIR}/map.json`, 'utf8')).boundary;
function inside(x, y) {
  let r = false;
  for (let k = 0, m = boundary.length - 1; k < boundary.length; m = k++) {
    const [xa, ya] = boundary[k], [xb, yb] = boundary[m];
    if ((ya > y) !== (yb > y) && x < xa + (y - ya) * (xb - xa) / (yb - ya)) r = !r;
  }
  return r;
}
for (let j = 0; j < NY; j++) {
  for (let i = 0; i < NX; i++) {
    if (!inside(X0 + (i + 0.5) * CS, Y0 + (j + 0.5) * CS)) F[j * NX + i] = 0;
  }
}
for (let k = 0; k < NX * NY; k++) {                // edges into a removed cell go too
  if (F[k] & 2 && !(F[k + 1] & 1)) F[k] &= ~2;
  if (F[k] & 4 && !(F[k + NX] & 1)) F[k] &= ~4;
}

// keep what is joined to the gate
const seen = new Uint8Array(NX * NY);
const si = Math.floor((START[0] - X0) / CS), sj = Math.floor((START[1] - Y0) / CS);
const stack = [sj * NX + si];
seen[stack[0]] = 1;
while (stack.length) {
  const k = stack.pop();
  const i = k % NX, j = (k / NX) | 0;
  const nb = [];
  if (F[k] & 2) nb.push(k + 1);
  if (F[k] & 4) nb.push(k + NX);
  if (i > 0 && (F[k - 1] & 2)) nb.push(k - 1);
  if (j > 0 && (F[k - NX] & 4)) nb.push(k - NX);
  for (const m of nb) if (!seen[m]) { seen[m] = 1; stack.push(m); }
}
let walk = 0, joined = 0;   // (walk: inside the wall)
for (let k = 0; k < NX * NY; k++) {
  if (F[k] & 1) walk++;
  if (!seen[k]) F[k] = 0; else joined++;
}
console.log(`[nav] ${NX} x ${NY} cells, ${walk} walkable, ${joined} joined to the gate, ${((Date.now() - t0) / 1000).toFixed(0)} s`);

// ---- PNG (RGBA 8 bit, no filter)
const raw = Buffer.alloc((NX * 4 + 1) * NY);
for (let j = 0; j < NY; j++) {
  const row = j * (NX * 4 + 1);
  raw[row] = 0;
  for (let i = 0; i < NX; i++) {
    const k = j * NX + i, o = row + 1 + i * 4;
    const hq = F[k] ? Math.max(0, Math.min(65535, Math.round(H[k] * 100) + 2000)) : 0;
    raw[o] = hq >> 8; raw[o + 1] = hq & 255; raw[o + 2] = F[k]; raw[o + 3] = 255;
  }
}
const crcTable = new Uint32Array(256).map((_, k) => {
  let cc = k;
  for (let s = 0; s < 8; s++) cc = cc & 1 ? 0xedb88320 ^ (cc >>> 1) : cc >>> 1;
  return cc >>> 0;
});
const crc = (buf) => { let cc = 0xffffffff; for (const by of buf) cc = crcTable[(cc ^ by) & 255] ^ (cc >>> 8); return (cc ^ 0xffffffff) >>> 0; };
const chunk = (type, data) => {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length);
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data]);
  const cr = Buffer.alloc(4); cr.writeUInt32BE(crc(td));
  return Buffer.concat([len, td, cr]);
};
const ihdr = Buffer.alloc(13);
ihdr.writeUInt32BE(NX, 0); ihdr.writeUInt32BE(NY, 4); ihdr[8] = 8; ihdr[9] = 6; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
const png = Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', ihdr),
  chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
fs.writeFileSync(`${DIR}/nav.png`, png);
fs.writeFileSync(`${DIR}/nav.json`, JSON.stringify({ x0: X0, y0: Y0, cs: CS, nx: NX, ny: NY }) + '\n');
console.log(`[nav] wrote ${DIR}/nav.png (${(png.length / 1024).toFixed(0)} KB)`);
