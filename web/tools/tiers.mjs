// The 低 (phone) quality tier's model: scene_low.glb = scene.glb with the baked colour atlases (tbaked_*)
// at 2048 instead of 4096. A phone shows the campus at well under 2048 texels across a building, and the
// four times smaller atlases are what lets it hold the scene (GPU memory 1.1 GB -> under 0.5 GB). Everything
// else is copied byte for byte: geometry, materials, the small tiled textures; the light maps (separate
// files, with sharp shadows) stay 4K on every tier. 高 and 中 use scene.glb itself.
//
//   node tools/tiers.mjs public/assets/campus           (npm run tiers; rebuild_and_bake.bat runs it)
// Writes scene_low.glb and tiers.json ({ low: { scene, from } } where `from` is the hash of the scene.glb it
// was made from: vite.config.ts serves it only while that still matches, so a new bake without this step
// falls back to scene.glb instead of an old model).
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';

const dir = process.argv[2] ?? 'public/assets/campus';
const src = path.join(dir, 'scene.glb');
const SIZE = 2048;

let sharp;
try { sharp = (await import('sharp')).default; } catch {
  console.error('tiers: the image library (sharp) is missing: run npm install in web/. scene_low.glb not made; phones use scene.glb.');
  process.exit(0);
}

const glb = fs.readFileSync(src);
const hash = (b) => createHash('sha1').update(b).digest('hex').slice(0, 10);
// GLB: 12-byte header, then chunks (length, type, data): JSON, then BIN
const jsonLen = glb.readUInt32LE(12);
const json = JSON.parse(glb.subarray(20, 20 + jsonLen).toString('utf8'));
const binHead = 20 + jsonLen;
const bin = glb.subarray(binHead + 8, binHead + 8 + glb.readUInt32LE(binHead));

// the images behind the tbaked_* materials (base colour, through EXT_texture_webp or plain source)
const atlas = new Set();
for (const m of json.materials ?? []) {
  if (!m.name?.startsWith('tbaked_')) continue;
  const ti = m.pbrMetallicRoughness?.baseColorTexture?.index;
  if (ti === undefined) continue;
  const t = json.textures[ti];
  atlas.add(t.extensions?.EXT_texture_webp?.source ?? t.source);
}

// rebuild the BIN chunk: every buffer view copied as it is, the atlas images replaced by smaller ones
const views = json.bufferViews;
const newData = new Map();             // bufferView index -> new bytes
let before = 0, after = 0;
for (const ii of atlas) {
  const im = json.images[ii];
  const v = views[im.bufferView];
  const bytes = bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength);
  const meta = await sharp(bytes).metadata();
  if (meta.width <= SIZE) continue;
  const small = await sharp(bytes).resize(SIZE, SIZE, { kernel: 'lanczos3' }).webp({ quality: 92, effort: 6 }).toBuffer();
  newData.set(im.bufferView, small);
  before += bytes.length; after += small.length;
  console.log(`  ${im.name}: ${meta.width} -> ${SIZE} (${(bytes.length / 1024).toFixed(0)} -> ${(small.length / 1024).toFixed(0)} KB)`);
}
const parts = [];
let off = 0;
views.forEach((v, i) => {
  const data = newData.get(i) ?? bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength);
  const pad = (4 - (off % 4)) % 4;                      // keep every view 4-byte aligned
  if (pad) { parts.push(Buffer.alloc(pad)); off += pad; }
  v.byteOffset = off;
  v.byteLength = data.length;
  parts.push(data); off += data.length;
});
const tail = (4 - (off % 4)) % 4;
if (tail) parts.push(Buffer.alloc(tail));
const newBin = Buffer.concat(parts);
json.buffers[0].byteLength = newBin.length;
let js = Buffer.from(JSON.stringify(json), 'utf8');
if (js.length % 4) js = Buffer.concat([js, Buffer.alloc(4 - (js.length % 4), 0x20)]);
const head = Buffer.alloc(12);
head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4);
head.writeUInt32LE(12 + 8 + js.length + 8 + newBin.length, 8);
const chunk = (b, type) => { const h = Buffer.alloc(8); h.writeUInt32LE(b.length, 0); h.writeUInt32LE(type, 4); return [h, b]; };
const out = Buffer.concat([head, ...chunk(js, 0x4e4f534a), ...chunk(newBin, 0x004e4942)]);
fs.writeFileSync(path.join(dir, 'scene_low.glb'), out);
fs.writeFileSync(path.join(dir, 'tiers.json'), JSON.stringify({ low: { scene: 'scene_low.glb', from: hash(glb) } }, null, 1) + '\n');
console.log(`tiers: scene_low.glb ${(out.length / 1048576).toFixed(1)} MB (atlases ${(before / 1048576).toFixed(1)} -> ${(after / 1048576).toFixed(1)} MB), scene.glb ${(glb.length / 1048576).toFixed(1)} MB`);
