// Compare what two .glb files draw: per mesh primitive, the multiset of triangles with the vertex data the
// slimmed file keeps (positions, UVs, colours, normals where kept). Reports any triangle that differs.
//   node tools/glbdiff.mjs a.glb b.glb
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import draco3d from 'draco3dgltf';

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
});
const [fa, fb] = process.argv.slice(2);
const [A, B] = [await io.read(fa), await io.read(fb)];

function tris(prim, sems) {
  const idx = prim.getIndices();
  const acc = sems.map((s) => prim.getAttribute(s));
  const n = idx ? idx.getCount() : acc[0].getCount();
  const out = [];
  const pos = prim.getAttribute('POSITION');
  let degenerate = 0;
  for (let t = 0; t < n; t += 3) {
    const vs = [];
    const ii = [0, 1, 2].map((k) => (idx ? idx.getScalar(t + k) : t + k));
    // zero-area triangles draw nothing (welding removes the ones whose corners became one vertex)
    const p = ii.map((i) => pos.getElement(i, []));
    const ux = p[1][0] - p[0][0], uy = p[1][1] - p[0][1], uz = p[1][2] - p[0][2];
    const vx = p[2][0] - p[0][0], vy = p[2][1] - p[0][1], vz = p[2][2] - p[0][2];
    if ((uy * vz - uz * vy) ** 2 + (uz * vx - ux * vz) ** 2 + (ux * vy - uy * vx) ** 2 === 0) { degenerate++; continue; }
    for (const i of ii) {
      const parts = [];
      // positions to 1e-5 m (re-encoding can move a coordinate by a few micrometres), the rest exact
      for (const a of acc) parts.push(a.getElement(i, []).map((v) => (a === pos ? v.toFixed(5) : v.toPrecision(9))).join(','));
      vs.push(parts.join('|'));
    }
    // same triangle may start at another corner after re-encoding: rotate to the smallest
    let r = 0;
    for (let k = 1; k < 3; k++) if (vs[k] < vs[r]) r = k;
    out.push([vs[r], vs[(r + 1) % 3], vs[(r + 2) % 3]].join(' / '));
  }
  return out.sort();
}

const ma = A.getRoot().listMeshes(), mb = B.getRoot().listMeshes();
let bad = 0, total = 0;
const byName = new Map(mb.map((m) => [m.getName(), m]));
for (const m of ma) {
  const o = byName.get(m.getName());
  if (!o) { console.log('missing mesh', m.getName()); bad++; continue; }
  const pa = m.listPrimitives(), pb = o.listPrimitives();
  pa.forEach((p, i) => {
    const q = pb[i];
    if (p.getMaterial()?.getName() !== q.getMaterial()?.getName()) { console.log('material differs', m.getName()); bad++; return; }
    const sems = q.listSemantics();                       // what the slim file kept
    const x = tris(p, sems), y = tris(q, sems);
    total += x.length;
    if (x.length !== y.length) { console.log(m.getName(), i, 'triangle count', x.length, y.length); bad++; return; }
    let d = 0;
    for (let k = 0; k < x.length; k++) if (x[k] !== y[k]) d++;
    if (d) { console.log(m.getName(), i, q.getMaterial()?.getName(), d, 'of', x.length, 'triangles differ', '\n  ', x.find((v, k) => v !== y[k]), '\n  ', y.find((v, k) => v !== x[k])); bad++; }
  });
}
console.log(bad ? `DIFFERENT (${bad} primitives)` : `IDENTICAL: ${total} triangles`);
