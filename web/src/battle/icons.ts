import * as THREE from 'three';
import { WEAPON_IDS, WEAPONS, type ItemKey } from './data';
import { gunGeo, thingGeo, toyMaterial } from './models';

/** Small pictures of the weapons and things for the screen, taken once from the models themselves (one drawing, one reading back). */
const W = 176, H = 104, NX = 6;
export const ICON_KEYS: ItemKey[] = [...WEAPON_IDS.map((w) => `w:${w}` as ItemKey), 'a:light', 'a:mid', 'a:heavy', 'h:towel', 'h:dryer', 'h:clinic', 'h:tea', 't:balloon', 't:chalk',
  'coat1', 'coat2', 'coat3', 'hat1', 'hat2', 'hat3', 'bag1', 'bag2', 's:1', 's:3', 's:6'];
export interface Icons { url: string; nx: number; ny: number }

export async function takeIcons(r: THREE.WebGLRenderer, breathe: () => Promise<void>): Promise<Icons> {
  const NY = Math.ceil(ICON_KEYS.length / NX), w = W * NX, h = H * NY;
  const rt = new THREE.WebGLRenderTarget(w, h, { samples: 4 }), scene = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 20);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a94a0, 2.4));
  const sun = new THREE.DirectionalLight(0xffffff, 2.6);
  sun.position.set(-1, 2, 1.4); scene.add(sun);
  const mesh = new THREE.Mesh(new THREE.BufferGeometry(), toyMaterial()), empty = mesh.geometry;
  scene.add(mesh);
  const box = new THREE.Box3(), c = new THREE.Vector3(), clear = r.getClearColor(new THREE.Color()), alpha = r.getClearAlpha(), auto = r.autoClear;
  for (let i = 0; i < ICON_KEYS.length; i++) {
    await breathe();
    const k = ICON_KEYS[i], [a, b] = k.split(':'), gun = a === 'w', id = b as keyof typeof WEAPONS;
    mesh.geometry = gun ? gunGeo(id, WEAPONS[id].scopes[0], true) : thingGeo(k);
    mesh.rotation.set(0, 0, 0); mesh.updateMatrixWorld();
    box.setFromObject(mesh).getCenter(c);
    const size = box.getSize(new THREE.Vector3());
    // guns from the side, muzzle to the left; the rest from a little above
    if (gun) cam.position.set(c.x - 5, c.y + 0.5, c.z - 0.6); else cam.position.set(c.x + 2.2, c.y + 2.2, c.z + 4);
    cam.lookAt(c);
    const half = gun ? Math.max(size.z * 0.53, size.y * 0.6 * W / H) : Math.max(size.x, size.y, size.z) * 0.72 * W / H;
    cam.left = -half; cam.right = half; cam.top = half * H / W; cam.bottom = -cam.top;
    cam.updateProjectionMatrix();
    r.setRenderTarget(rt);
    r.setClearColor(0x000000, 0); r.autoClear = false;
    if (!i) r.clear();
    rt.viewport.set((i % NX) * W, h - H - Math.floor(i / NX) * H, W, H);
    r.setRenderTarget(rt);
    r.render(scene, cam);
    r.setRenderTarget(null); r.setClearColor(clear, alpha); r.autoClear = auto;
  }
  await breathe();
  const px = new Uint8Array(w * h * 4);
  await r.readRenderTargetPixelsAsync(rt, 0, 0, w, h, px);
  rt.dispose(); empty.dispose();
  // linear light -> the screen's, bottom row first -> top row first
  const lut = new Uint8ClampedArray(256).map((_, v) => { const l = v / 255; return 255 * (l < 0.0031308 ? 12.92 * l : 1.055 * Math.pow(l, 1 / 2.4) - 0.055); });
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  const x = cv.getContext('2d')!, im = x.createImageData(w, h);
  for (let y = 0; y < h; y++) {
    let s = (h - 1 - y) * w * 4, d = y * w * 4;
    for (let i = 0; i < w; i++, s += 4, d += 4) { const a = px[s + 3], k = a ? 255 / a : 0; im.data[d] = lut[Math.min(255, px[s] * k | 0)]; im.data[d + 1] = lut[Math.min(255, px[s + 1] * k | 0)]; im.data[d + 2] = lut[Math.min(255, px[s + 2] * k | 0)]; im.data[d + 3] = a; }
  }
  x.putImageData(im, 0, 0);
  const blob = await new Promise<Blob | null>((ok) => cv.toBlob(ok));
  return { url: blob ? URL.createObjectURL(blob) : cv.toDataURL(), nx: NX, ny: NY };
}
