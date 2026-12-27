// Lossless slimming of the exported campus .glb: drop vertex data the web never uses and re-encode with the
// same Draco settings as Blender's export. Triangles, positions, UVs and colours stay the same (check with
// tools/glbdiff.mjs; tools/views.py compares screenshots). Draco orders the triangles anew, so where two
// surfaces lie exactly on top of each other a pixel may pick the other one (as it does when moving).
//
//   node tools/slim.mjs public/assets/campus/scene.glb      (rewritten in place; npm run slim)
// rebuild_and_bake.bat runs it after every bake. The tree .glb files have nothing to drop (lit live).
//
// Which data is unused follows src/world.ts, where baked materials become unlit MeshBasicMaterial:
//   tbaked_*  atlas colour  -> needs POSITION + TEXCOORD_0               (no normals, colours, 2nd UV)
//   lbaked_*  tiled texture x light map (only when the node is in a bake.json lightMaps group)
//             -> needs POSITION + TEXCOORD_0 + TEXCOORD_1                (no normals, colours)
//   vbaked*   vertex colour -> needs POSITION + COLOR_0                   (no normals, UVs)
// Every other material (glass, metal, badge, tree leaves...) is lit live and keeps all its data.
// Running it twice is harmless: the second run finds nothing to drop and leaves the file alone.
import fs from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions';
import { prune } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';

const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.decoder': await draco3d.createDecoderModule(),
  'draco3d.encoder': await draco3d.createEncoderModule(),
});

// the light-map groups: object names in bake.json "lightMaps" (lbaked_light, lbaked_light_b, ...)
function lightMapKeys(file) {
  try {
    const meta = JSON.parse(fs.readFileSync(path.join(path.dirname(file), 'bake.json'), 'utf8'));
    return Object.keys(meta.lightMaps ?? (meta.lightMap ? { lbaked_light: 1 } : {}));
  } catch { return []; }
}

function keepFor(matName, inLightGroup) {
  if (matName.startsWith('tbaked_')) return new Set(['POSITION', 'TEXCOORD_0']);
  if (matName.startsWith('lbaked_') && inLightGroup) return new Set(['POSITION', 'TEXCOORD_0', 'TEXCOORD_1']);
  if (matName.startsWith('vbaked')) return new Set(['POSITION', 'COLOR_0']);
  return null;                                   // lit live: keep everything
}

for (const file of process.argv.slice(2)) {
  const before = fs.statSync(file).size;
  const doc = await io.read(file);
  const root = doc.getRoot();
  const keys = lightMapKeys(file);

  // which meshes hang under a light-map group node (world.ts walks the parents by name)
  const parentOf = new Map();
  for (const n of root.listNodes()) for (const c of n.listChildren()) parentOf.set(c, n);
  const inGroup = (node) => {
    for (let p = node; p; p = parentOf.get(p)) if (keys.some((k) => p.getName().startsWith(k))) return true;
    return false;
  };
  const meshGroup = new Map();                    // mesh -> every node using it is in a group
  for (const n of root.listNodes()) {
    const m = n.getMesh();
    if (m) meshGroup.set(m, (meshGroup.get(m) ?? true) && inGroup(n));
  }

  let dropped = 0, vertsBefore = 0;
  for (const mesh of root.listMeshes()) {
    for (const prim of mesh.listPrimitives()) {
      vertsBefore += prim.getAttribute('POSITION').getCount();
      const keep = keepFor(prim.getMaterial()?.getName() ?? '', meshGroup.get(mesh) ?? false);
      if (!keep) continue;
      for (const sem of prim.listSemantics()) {
        if (!keep.has(sem)) { prim.setAttribute(sem, null); dropped++; }
      }
      for (const t of prim.listTargets()) prim.removeTarget(t);
    }
  }
  if (!dropped) { console.log(`${file}: already slim, left as it is`); continue; }   // no second re-encode
  await doc.transform(prune({ keepLeaves: true, keepAttributes: true }));   // the dropped data itself

  // same Draco settings as blender/tools/bake_export.py and blender/lib/trees.py (level 6; 20-bit positions
  // and 16-bit UVs for the campus, the gym hall, the library and the 科技馆, Blender's defaults elsewhere): positions decoded from the old grid land
  // on the same grid again
  const bigScene = /campus|gate|gym_in|library_in|kjg_in/.test(path.basename(path.dirname(file)));
  doc.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({
    method: KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER,
    encodeSpeed: 4, decodeSpeed: 4,
    quantizationBits: {
      POSITION: bigScene ? 20 : 14, NORMAL: 10, COLOR: 10,
      TEX_COORD: bigScene ? 16 : 12, GENERIC: 12,
    },
  });
  await io.write(file, doc);
  const after = fs.statSync(file).size;
  console.log(`${file}: ${(before / 1e6).toFixed(2)} -> ${(after / 1e6).toFixed(2)} MB, `
    + `${vertsBefore} vertices, ${dropped} unused attributes dropped`);
}
