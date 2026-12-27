import { defineConfig, type Plugin } from 'vite';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

/**
 * manifest.json: every file the game downloads at start, with its size in bytes and a content hash.
 * - the loading bar adds up real bytes over all files (the browser counts unpacked bytes, so the sizes
 *   must be the files' own sizes, not the transfer size of a compressed response: that gave 136 %)
 * - the hash goes into the URL (?v=...), so the service worker (public/sw.js) can keep the files and
 *   only download again what a new bake changed
 * - tiers: which files each quality tier downloads (src/tier.ts). 高 and 中 use scene.glb; 低 uses
 *   scene_low.glb (tools/tiers.mjs) only while tiers.json says it was made from this scene.glb.
 * Served on the fly by the dev server, written into dist/ by the build.
 */
function assetManifest(): Plugin {
  const pub = path.resolve(__dirname, 'public');
  const make = () => {
    const files: Record<string, { size: number; hash: string }> = {};
    const add = (rel: string) => {
      const p = path.join(pub, rel);
      if (!fs.existsSync(p)) return false;
      const buf = fs.readFileSync(p);
      files[rel] = { size: buf.length, hash: createHash('sha1').update(buf).digest('hex').slice(0, 10) };
      return true;
    };
    const json = (rel: string) => {
      try { return JSON.parse(fs.readFileSync(path.join(pub, rel), 'utf8')); } catch { return null; }
    };
    // whole campus if it has been baked, otherwise the gate-only scene
    const scene = fs.existsSync(path.join(pub, 'assets/campus/scene.glb')) ? 'campus' : 'gate';
    const dir = `assets/${scene}`;
    add(`${dir}/scene.glb`);
    add(`${dir}/bake.json`);
    // 低: the phone model, if it belongs to this bake
    const tiers = json(`${dir}/tiers.json`) ?? {};
    const lowScene = tiers.low?.scene && files[`${dir}/scene.glb`]?.hash === tiers.low.from && add(`${dir}/${tiers.low.scene}`)
      ? `${dir}/${tiers.low.scene}` : null;
    const meta = json(`${dir}/bake.json`) ?? {};
    const lightMaps: Record<string, string> = meta.lightMaps ?? (meta.lightMap ? { lbaked_light: meta.lightMap } : {});
    for (const f of new Set(Object.values(lightMaps))) add(`${dir}/${f}`);
    if (scene === 'campus') {
      add('assets/campus/map.json');
      add('assets/campus/nav.json');                // walkable grid for the NPCs (tools/navgrid.mjs)
      add('assets/campus/nav.png');
      if (add('assets/campus/trees.json')) {
        const variants = new Set<string>((json('assets/campus/trees.json')?.instances ?? []).map((i: unknown[]) => String(i[0])));
        for (const v of variants) add(`assets/trees/${v}.glb`);
      }
    }
    // every tier gets all files but the other scene model
    const all = Object.keys(files);
    const sceneOf = { high: `${dir}/scene.glb`, mid: `${dir}/scene.glb`, low: lowScene ?? `${dir}/scene.glb` };
    const tierFiles = Object.fromEntries(Object.entries(sceneOf).map(([t, sc]) =>
      [t, all.filter((f) => f === sc || (f !== `${dir}/scene.glb` && f !== lowScene))]));
    // later: parts loaded after the start (the 教学楼 interior: src/main.ts), with hashes
    // so the service worker keeps them, but not in any tier's start-up list
    const later: Record<string, { size: number; hash: string }> = {};
    const addLater = (rel: string) => {
      const p = path.join(pub, rel);
      if (!fs.existsSync(p)) return;
      const buf = fs.readFileSync(p);
      later[rel] = { size: buf.length, hash: createHash('sha1').update(buf).digest('hex').slice(0, 10) };
    };
    // the 教学楼 interior, its classrooms' furniture (assets/teach_cls) the 餐厅 interior, the dormitories', the gym's, the library's and the 科技馆's
    for (const part of ['teach_in', 'teach_cls', 'canteen_in', 'dorm_in', 'gym_in', 'library_in', 'kjg_in']) {
      if (scene !== 'campus' || !fs.existsSync(path.join(pub, `assets/${part}/scene.glb`))) continue;
      addLater(`assets/${part}/scene.glb`);
      addLater(`assets/${part}/bake.json`);
      const m = json(`assets/${part}/bake.json`) ?? {};
      for (const f of new Set(Object.values((m.lightMaps ?? {}) as Record<string, string>))) addLater(`assets/${part}/${f}`);
    }
    addLater('assets/battle/indoor.bin');            // where one can walk inside the buildings (src/battle/navbuild.ts)
    return JSON.stringify({ scene, files, scenes: sceneOf, tiers: tierFiles, later }, null, 1);
  };
  return {
    name: 'asset-manifest',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        if (req.url?.split('?')[0] !== '/manifest.json') return next();
        res.setHeader('Content-Type', 'application/json');
        res.setHeader('Cache-Control', 'no-store');
        res.end(make());
      });
    },
    generateBundle() {
      this.emitFile({ type: 'asset', fileName: 'manifest.json', source: make() });
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [assetManifest()],
  server: { host: true, port: 5173 },
  build: { target: 'es2022', chunkSizeWarningLimit: 2000 },
});
