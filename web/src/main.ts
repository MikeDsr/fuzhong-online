import * as THREE from 'three';
import { Input, isTouch } from './input';
import type { Dorm } from './dorm';
import { World } from './world';
import { Player } from './player';
import { loadTrees } from './trees';
import { Minimap } from './minimap';
import { Grass } from './grass';
import { Downloads, registerServiceWorker } from './loader';
import { loadProfile, saveProfile } from './profile';
import { Adaptive, TIER_NAME, TierWatch, chooseTier, probeGpu, tierCfg } from './tier';
import { FloorReflection } from './reflect';
import { TexPacker, freeImage } from './texpack';
import { breather, frameDrawn, InFlight, pause as pauseWork, settle, startUp } from './pace';
import { LOD, Lods } from './lod';
import { LocalAccounts } from './account';
import { Annex, turnGates } from './annex';
import { Panel } from './panel';
import { Nav } from './npc/nav';
import { Crowd } from './npc/crowd';
import { HOOP, placeCourts } from './npc/games';
import { Hoops } from './mini/hoops';
import { Rally } from './mini/rally';
import { Pong } from './mini/pong';
import { Piano } from './piano';
import { Intro } from './intro';
import { PERF_OFF, Perf } from './perf';
import { CLUBS, type Club, type ClubGame } from './club';
import { callText, type StoryStart } from './hunt/save';
import type { Seat } from './world';
import type { MeetHooks } from './mini/common';
import { EVENTS, LocalBoard, addMeet, boardEntry, eventPoints, fmt, loadGrowth, type EventKey, type MeetRecord } from './growth';

const $ = (id: string) => document.getElementById(id)!;
if (isTouch) document.body.classList.add('touch');

// ---- phones: held sideways the game goes full screen (any tap may ask; browsers only allow it on a tap),
// and long presses / double taps / pinches open nothing (no copy or save menus, no zoom). The 成绩单 picture
// keeps its long-press save and the name box its text selection.
if (isTouch) {
  const root = document.documentElement as HTMLElement & { webkitRequestFullscreen?: () => void };
  const full = () => document.fullscreenElement ?? (document as any).webkitFullscreenElement;
  addEventListener('pointerdown', () => {
    if (innerWidth <= innerHeight || full()) return;
    if (root.requestFullscreen) root.requestFullscreen({ navigationUI: 'hide' }).catch(() => { /* not allowed here */ });
    else root.webkitRequestFullscreen?.();
  }, { capture: true });
  const keep = (t: EventTarget | null) => t instanceof HTMLInputElement || (t as HTMLElement | null)?.id === 'sheet-img';
  document.addEventListener('contextmenu', (e) => { if (!keep(e.target)) e.preventDefault(); });
  document.addEventListener('selectstart', (e) => { if (!keep(e.target)) e.preventDefault(); });
  document.addEventListener('dblclick', (e) => e.preventDefault(), { passive: false });
  for (const g of ['gesturestart', 'gesturechange']) document.addEventListener(g, (e) => e.preventDefault(), { passive: false });
  // iPhone (no full screen for pages): say how to play without the bars, unless already opened from the home screen
  const ios = /iphone|ipod/i.test(navigator.userAgent);
  if (ios && !(navigator as any).standalone && !matchMedia('(display-mode: standalone)').matches) $('ios-tip').classList.remove('hidden');
}

const intro = new Intro();               // the loading page and the way in (src/intro.ts)
const canvas = $('game') as HTMLCanvasElement;
// quality tier (src/tier.ts): 高 = v1.2 as it was; 中 / 低 lighter for integrated graphics and phones
const profile = loadProfile();
const gpu = probeGpu();
const quality = chooseTier(profile.quality, gpu, profile.autoCap);
let tier = tierCfg(quality.tier);
const renderer = new THREE.WebGLRenderer({
  canvas, antialias: true, powerPreference: 'high-performance',
  // thin layers (glass on walls, lines on the track) must not flicker at distance (低: off, see tier.ts)
  logarithmicDepthBuffer: tier.logDepth,
});
// the system took the graphics card away (a sleeping laptop, a phone short of memory): the pictures are only on the card, so
// the page starts again (from the menu, not the opening)
canvas.addEventListener('webglcontextlost', () => { setTimeout(() => location.reload(), 500); });
renderer.setPixelRatio(Math.min(devicePixelRatio, tier.maxRatio));     // 高: min(dpr, phone 1.5 / computer 2), as before
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping; // same curve as the Blender renders
renderer.toneMappingExposure = 0.76; // = Blender exposure -0.4

const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, tier.near, 3000);
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
});

const world = new World(renderer);
if (tier.pack && !PERF_OFF) { const p = new TexPacker(renderer); if (p.kind) world.packer = p; }
if (!PERF_OFF) { LOD.px = tier.lodPx; world.lods = new Lods(renderer, world.scene); }
const perf = new Perf(renderer);           // ?perf=1: frame costs (src/perf.ts)
const input = new Input(canvas);

// Spawn on the street in front of the main gate, facing it.
// (Blender (x, y, z) -> three (x, z, -y); the gate's street side is Blender -Y = three +Z.)
const minimap = new Minimap();
addEventListener('keydown', (e) => {
  if (e.code === 'KeyM' && input.enabled && !piano.active) minimap.toggle();     // (at the piano M is a note)
});
const player = new Player(world.scene, new THREE.Vector3(-1.2, 0.2, 11), 0, profile.look);
world.body = player.pos;

// ---- the grand piano in the rear lobby (piano.ts): sit on its bench and play; the mouse is let go so the
// keys on screen can be clicked, the keyboard plays, Space / Esc / 起身 gets up
const piano = new Piano($('piano'));
let skipPause = false;
let clubKeys: ((e: KeyboardEvent, down: boolean) => boolean) | null = null;      // (a club's keys come first)
input.capture = (e, down) => clubKeys?.(e, down) || piano.key(e, down);
piano.onLeave = () => leavePiano();
/** Nothing of the game gets in the way of playing (owner 2026-12-22): the maps, the stick and the round
 * buttons are put away (style.css body.at-piano). */
function atPiano(on: boolean) {
  document.body.classList.toggle('at-piano', on);
  input.setStick(!on);
  if (on) minimap.toggle(false);
}
function sitPiano(s: Seat) {
  player.sit(s);
  player.yaw = s.facing;
  player.pitch = -0.42;
  player.hands = piano.hands;
  input.clearKeys();
  atPiano(true);
  piano.open();
  if (!isTouch && document.pointerLockElement) { skipPause = true; document.exitPointerLock(); }
}
function leavePiano(relock = true) {
  piano.close();
  atPiano(false);
  player.stand();
  input.clearKeys();
  if (relock && input.enabled && !isTouch) input.lock();
}
player.sens = profile.sens;
const applySettings = () => { $('fps').classList.toggle('hidden', !profile.showFps); };
applySettings();

/**
 * The menu (its 角色 page, with the figure) and the HUD, really opened once behind the opaque loading page: the first time they
 * are shown the browser builds the drawing programs for them, and everything on the graphics card waits (0.4-1 s, just as the
 * menu came up at the gate). Showing the elements without opening the page did not do.
 */
function paintUnseen() {
  const hud = $('hud').classList.contains('hidden');
  for (const e of [$('panel'), $('hud')]) e.inert = true;
  $('hud').classList.remove('hidden');
  panel.open('role');
  panel.unseen(true);
  let open = true;
  return () => {
    if (!open) return;                                   // (once: by then the menu may be open in earnest)
    open = false;
    panel.close();
    panel.unseen(false);
    $('hud').classList.toggle('hidden', hud);
    for (const e of [$('panel'), $('hud')]) e.inert = false;
  };
}

async function boot() {
  const painted = paintUnseen();
  startUp(true);                                        // (pace.ts: nothing is played yet, so no waiting between the steps)
  // one bar for everything, by the time things take: the download's share is what it takes against what the unpacking took here the last time
  // (owner 2026-12-30: with 0-90 % for the download the bar ran to 93 % and stood there)
  let shown = 0;
  const progress = (f: number, text?: string) => {
    shown = Math.max(shown, Math.min(1, f));             // never backwards, never past 100 %
    $('loadbar').style.width = `${(shown * 100).toFixed(1)}%`;
    $('loadpct').textContent = `${Math.floor(shown * 100)}%`;
    if (text) $('loadtext').textContent = text;
  };
  const mb = (n: number) => (n / 1048576).toFixed(1);
  const UNPACK = 'fz-unpack-v1';
  let last = 0, from = performance.now(), share = 0.5;
  try { last = Number(localStorage.getItem(UNPACK)); } catch { /* no storage: the usual time */ }
  const unpack = last > 500 && last < 60000 ? last : 8000;
  const dl = await Downloads.open((loaded, total) => {
    const takes = (performance.now() - from) * total / Math.max(1, loaded);
    share = Math.min(0.9, Math.max(0.05, takes / (takes + unpack)));
    if (loaded < total) progress(share * loaded / total, `正在下载校园 ${mb(loaded)} / ${mb(total)} MB`);
  }, quality.tier);
  const get = file = (rel: string) => dl.get(rel);
  await intro.first;                                    // the book's first page before the big files (at most 6 s)
  from = performance.now();
  dl.startAll();
  void intro.all.then(() => dl.release());
  const campus = dl.manifest.scene === 'campus';
  let unpacks = 0;
  const after = (f: number, text?: string) => progress(share + (1 - share) * f, text);        // (f: how much of the unpacking is done)
  const scene = world.load(campus ? 'assets/campus' : 'assets/gate', get, (f) => {
    if (!f) unpacks = performance.now();
    after(0.8 * f, f < 0.18 ? '正在展开校园模型…' : f < 0.38 ? '正在铺设校园…' : '正在给校园上色…');
  }, dl.sceneFile);
  if (campus) {
    // trees, map and people alongside: the campus itself waits for the graphics card much of the time
    const map = minimap.load(dl.json('assets/campus/map.json')).catch(() => {});
    const trees = loadTrees(world.scene, world.colliders, get, world.lods);
    // NPCs: they need the walkable grid; without it (an old bake) the campus is simply empty
    const people = (async () => {
      if (/[?&]npc=0/.test(location.search)) return;     // (?npc=0: an empty campus, for screenshot checks)
      try {
        const n = await Nav.load(get);
        placeCourts((await dl.json('assets/campus/bake.json').catch(() => ({}))).courts);      // (before the NPCs: they stand on it)
        await pauseWork();
        crowd = new Crowd(world.scene, nav = n, world.lods);
      } catch (e) { console.warn('no NPCs:', e); }
    })();
    await Promise.all([scene, trees, map, people]);
    after(0.8, '正在种树…');
    if (!crowd) placeCourts(world.courts);
    huntCall();
    minimap.moveLabel('篮球场', (HOOP.court[0] + HOOP.free[0]) / 2);
    grass = new Grass(renderer, world.scene, tier.grass);
  } else {
    await scene;
  }
  after(0.86, '马上就到…');
  await new Promise((r) => setTimeout(r, 30));          // let the text show before the busy step
  if (tier.skyCube) world.bakeSky(tier.skyCube);
  // every texture to the graphics card now, not the first time it comes into view (that was a hitch
  // each time a new part of the campus turned up)
  const sent = new Set<THREE.Texture>();
  world.scene.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined;
    for (const mm of Array.isArray(m) ? m : m ? [m] : []) {
      for (const k of ['map', 'lightMap', 'alphaMap', 'emissiveMap', 'normalMap', 'roughnessMap'] as const) {
        const t = (mm as unknown as Record<string, THREE.Texture | null>)[k];
        if (t?.isTexture) { renderer.initTexture(t); sent.add(t); }
      }
    }
  });
  for (const t of sent) freeImage(t);                    // (their decoded pictures: up to 2 GB of memory)
  // the shaders, and a few frames drawn behind the opening: the first frame waits for every one of them (2-3 s), and that
  // wait used to come just as one stood at the gate (owner 2026-12-22)
  await Promise.race([shaders(world.scene), new Promise((r) => setTimeout(r, 8000))]);
  startUp(false);
  ready = true;
  await frames(4);
  painted();
  // and once more now that the campus is drawn: what the blur behind the menu needs is only made then
  const again = paintUnseen();
  setTimeout(again, 1200);
  progress(1, '欢迎回来');
  try { localStorage.setItem(UNPACK, String(Math.round(performance.now() - unpacks))); } catch { /* no storage */ }
  dl.pruneCache();
  if (campus) for (const rel of Object.keys(dl.manifest.later ?? {})) void dl.get(rel).catch(() => {});
  void frames(2).then(() => interiors(campus, dl)).catch((e) => console.warn('interiors:', e)).then(() => { unpacking = false; insidesIn(); });
  // the opening: bell, blackboard (3 s; skippable; once per device)
  await intro.finish();
  again();
  // then 角色: log in, register, or go in as a guest (the start card is no longer shown)
  pause('role');
}

/** After n frames of the game (or, in a page nobody looks at, some time). */
async function frames(n: number) {
  for (let i = 0; i < n; i++) await Promise.race([new Promise((r) => requestAnimationFrame(r)), new Promise((r) => setTimeout(r, 400))]);
}

/** The interiors, while the opening still plays (its thread does not mind; done later it stuttered at the gate, owner 2026-12-22). */
async function interiors(campus: boolean, dl: Downloads) {
  const get = (rel: string) => dl.get(rel);
  if (!campus) return;
  // one after the other in this order; but when the player walks up to one that is not in yet, that one is next
  const parts: { file: string; x: number; y: number; load: () => Promise<void> }[] = [
    // the 教学楼 interior: after the start, in the background (it is drawn only near the building)
    { file: 'teach_in', x: 52, y: 101, load: async () => {
      const r = await world.loadPart('assets/teach_in', get);
      // polished floors reflect (terrazzo and marble in the lobby, glazed corridor tiles; matt classroom tiles)
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        const k = /lbaked_tin_(floor_grey|floor_beige|marble|terrazzo)/.exec(String(m.userData?.baked ?? ''))?.[1];
        if (m.isMesh && k) refl.patch(m.material as THREE.MeshBasicMaterial, k === 'marble' ? 0.6 : k === 'floor_beige' ? 0.28 : 0.45);
      });
      // its shaders first, then it is shown (drawn before they were ready it held up the walk past the building for up to 0.3 s)
      await shaders(r);
      interior = r;
      world.teachReady();                                    // (its floors are there now: the street doors open)
      // the classrooms' furniture, copied into every room (small)
      if (dl.has('assets/teach_cls/scene.glb')) { const c = await world.loadRooms('assets/teach_cls', get); await shaders(c); rooms = c; }
    } },
    { file: 'canteen_in', x: -138, y: 75, load: async () => {
      const r = await world.loadPart('assets/canteen_in', get, true);
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        if (m.isMesh && /lbaked_cin_floor/.test(String(m.userData?.baked ?? ''))) refl.patch(m.material as THREE.MeshBasicMaterial, 0.75);
      });
      await shaders(r);
      canteen = r;
      world.canteenIn = true;
    } },
    { file: 'dorm_in', x: -75, y: 9, load: async () => {
      const r = await world.loadDorm('assets/dorm_in', get);
      const seen = new Set<unknown>();                       // (the copies share their materials)
      r.root.traverse((o) => {
        const m = o as THREE.Mesh;
        const k = /lbaked_dorm_(floor|rfloor)/.exec(String(m.userData?.baked ?? ''))?.[1];
        if (m.isMesh && k && !seen.has(m.material)) { seen.add(m.material); refl.patch(m.material as THREE.MeshBasicMaterial, k === 'floor' ? 0.5 : 0.3); }
      });
      await shaders(r.root);
      dorm = r;
      world.dormIn = true;
    } },
    { file: 'gym_in', x: 30, y: 243, load: async () => {
      const r = await world.loadPart('assets/gym_in', get, true);
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        const k = /lbaked_gym_(wood|green|tile)/.exec(String(m.userData?.baked ?? ''))?.[1];
        if (m.isMesh && k) refl.patch(m.material as THREE.MeshBasicMaterial, k === 'wood' ? 0.45 : k === 'tile' ? 0.6 : 0.18);
      });
      await shaders(r);
      gym = r;
      world.gymIn = true;                                    // (its floor is there now: the street doors open)
    } },
    { file: 'library_in', x: 117, y: 48, load: async () => {
      const r = await world.loadPart('assets/library_in', get, true);
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        const k = /lbaked_lib_(marble|tile|greystone|oakfloor|granite)/.exec(String(m.userData?.baked ?? ''))?.[1];
        if (m.isMesh && k) refl.patch(m.material as THREE.MeshBasicMaterial, k === 'marble' ? 0.55 : k === 'greystone' ? 0.45 : k === 'tile' ? 0.4 : 0.2, true);
      });
      await shaders(r);
      library = new Annex(r, world, 'library');
      world.libraryIn = true;
    } },
    { file: 'kjg_in', x: 84, y: 6, load: async () => {
      const r = await world.loadPart('assets/kjg_in', get, true);
      r.traverse((o) => {
        const m = o as THREE.Mesh;
        const k = /lbaked_kjg_(marble|floor|terrazzo)/.exec(String(m.userData?.baked ?? ''))?.[1];
        if (m.isMesh && k) refl.patch(m.material as THREE.MeshBasicMaterial, k === 'marble' ? 0.55 : k === 'floor' ? 0.35 : 0.22, true);
      });
      await shaders(r);
      kjg = new Annex(r, world, 'kjg');
      world.kjgIn = true;
    } },
  ].filter((p) => dl.has(`assets/${p.file}/scene.glb`));
  while (parts.length) {
    const far = (p: { x: number; y: number }) => Math.hypot(player.pos.x - p.x, -player.pos.z - p.y);
    const near = parts.reduce((a, b) => far(b) < far(a) ? b : a);
    const p = far(near) < 85 && player.pos.z < -30 ? near : parts[0];          // (at the gate: in the order above)
    parts.splice(parts.indexOf(p), 1);
    await p.load().catch((e) => { world.failed.add(p.file); console.warn(`${p.file} not loaded:`, e); });
  }
}
/**
 * The shaders of a part, in the background, and those the floor mirror needs for it (it draws into a texture: other programs).
 * Made when the floor first came into view they stopped the first step into a building for over a second. The campus and the
 * people, which the mirror shows too, are done in boot(), before the button; here only the part itself, else it stutters at the gate.
 */
async function shaders(part: THREE.Object3D) {
  const all: Promise<unknown>[] = [], seen = new Set<string>(), one: THREE.Object3D[] = [];
  if (part === world.scene) one.push(part);
  else part.traverse((o) => {                            // one mesh for each material, a few at a time: the game may be on already
    const m = o as THREE.Mesh, i = o as unknown as THREE.BatchedMesh & THREE.InstancedMesh;
    const k = (m.isMesh || (o as THREE.Points).isPoints) && !Array.isArray(m.material) ? `${m.material.uuid}${!!i.isBatchedMesh}${!!i.isInstancedMesh}${!!i.instanceColor}${layout(m.geometry)}` : '';
    if (k && !seen.has(k)) { seen.add(k); one.push(m); }
  });
  const breathe = breather();
  for (const o of one) {
    await breathe();
    all.push(renderer.compileAsync(o, camera, world.scene).catch(() => {}));
    if (tier.tier === 'low') continue;                   // (no mirror there)
    const was = renderer.getRenderTarget();
    renderer.setRenderTarget(refl.rt);
    all.push(renderer.compileAsync(o, camera, world.scene).catch(() => {}));
    renderer.setRenderTarget(was);
  }
  await Promise.all(all);
  // and asked once for what they take in: that waits for the graphics driver, up to 60 ms each, and three.js does it when a program
  // is first drawn with (the hitch at the 和平门路 passage or by the library)
  for (const p of (renderer.info.programs ?? []) as unknown as { isReady(): boolean; getUniforms(): unknown; getAttributes(): unknown }[]) {
    if (asked.has(p) || !p.isReady()) continue;
    asked.add(p);
    p.getUniforms(); p.getAttributes();
    await breathe();
  }
  if (part === world.scene) { one.length = 0; primeSky(); }
  for (const o of one) { prime(o); await settle(renderer.getContext() as WebGL2RenderingContext); }
}
const asked = new WeakSet<object>();
/** How a shape's numbers are stored: Windows' graphics driver makes a shader ready for each such way of its own. */
const layout = (g: THREE.BufferGeometry) => Object.entries(g.attributes).map(([n, a]) => `${n}${a.itemSize}${a.normalized ? 'n' : ''}${(a as THREE.BufferAttribute).array.constructor.name}`).join();
/**
 * One thing really drawn, into a single pixel nobody sees: on Windows the last part of a shader's compiling waits for its first drawing
 * (up to a second on slow computers: the hitch at the first shot of 和平附中 and at the first step into a building). Drawn as it will be:
 * same lights and fog, once as for the screen and once as for the floor mirror.
 */
const PRIME = 31, primeCam = new THREE.PerspectiveCamera();
primeCam.layers.set(PRIME);
const primeScreen = new THREE.WebGLRenderTarget(1, 1), primeMirror = new THREE.WebGLRenderTarget(1, 1);
primeScreen.texture.colorSpace = THREE.SRGBColorSpace;
(primeScreen as unknown as { isXRRenderTarget: boolean }).isXRRenderTarget = true;       // (three.js then takes the screen's programs, tone mapping and all)
function prime(o: THREE.Object3D) {
  const scene = world.scene, i = o as unknown as THREE.InstancedMesh & THREE.BatchedMesh, back: (() => void)[] = [];
  if (!i.geometry?.attributes.position) return;
  for (let p: THREE.Object3D | null = o; p; p = p.parent) if (!p.visible) { const q = p; q.visible = true; back.push(() => { q.visible = false; }); }
  let top: THREE.Object3D = o;
  while (top.parent) top = top.parent;
  if (top !== scene) { back.forEach((f) => f()); return; }                  // (already gone again)
  const layers = o.layers.mask, cull = o.frustumCulled, bg = scene.background, auto = scene.matrixWorldAutoUpdate, was = renderer.getRenderTarget();
  o.layers.enable(PRIME); o.frustumCulled = false; scene.background = null; scene.matrixWorldAutoUpdate = false;
  if (i.isInstancedMesh && !i.count) { i.count = 1; back.push(() => { i.count = 0; }); }
  if (i.isBatchedMesh && i.perObjectFrustumCulled) { i.perObjectFrustumCulled = false; back.push(() => { i.perObjectFrustumCulled = true; }); }
  scene.traverse((l) => { if ((l as THREE.Light).isLight) l.layers.enable(PRIME); });
  try {
    renderer.setRenderTarget(primeScreen); renderer.render(scene, primeCam);
    if (tier.tier !== 'low') { renderer.setRenderTarget(primeMirror); renderer.render(scene, primeCam); }
  } finally {
    renderer.setRenderTarget(was);
    o.layers.mask = layers; o.frustumCulled = cull; scene.background = bg; scene.matrixWorldAutoUpdate = auto;
    back.forEach((f) => f());
  }
}
/** 中's sky as the floor mirror shows it: made at its first drawing, on the 610M the first step into a building stopped 1.3 s for it. */
function primeSky() {
  if (tier.tier === 'low' || !(world.scene.background as THREE.Texture | null)?.isTexture) return;
  const was = renderer.getRenderTarget();
  world.scene.traverse((l) => { if ((l as THREE.Light).isLight) l.layers.enable(PRIME); });      // (another count of lights is another program)
  renderer.setRenderTarget(primeMirror);
  renderer.render(world.scene, primeCam);
  renderer.setRenderTarget(was);
}
let ready = false;
let grass: Grass | null = null;
let crowd: Crowd | null = null;
let file: (rel: string) => Promise<ArrayBuffer> = async () => { throw new Error('not loaded yet'); };
let insidesIn = () => {}, unpacking = true;
const insides = new Promise<void>((r) => { insidesIn = r; });      // every building's inside is there
let nav: Nav | null = null;                       // where one can walk outdoors (the NPCs, 和平附中's bots)
let mini: Hoops | Rally | Pong | null = null;    // a minigame in progress
let interior: THREE.Object3D | null = null;       // 教学楼 interior (assets/teach_in), loaded after the start
let rooms: THREE.Object3D | null = null;          // its classrooms' furniture (assets/teach_cls)
let canteen: THREE.Object3D | null = null;        // 餐厅 interior (assets/canteen_in)
let dorm: Dorm | null = null;                     // 1号 / 2号学生公寓 (assets/dorm_in)
let gym: THREE.Object3D | null = null;            // 体育馆 inside (assets/gym_in)
let library: Annex | null = null;                 // 图书馆 inside (assets/library_in)
let kjg: Annex | null = null;                     // 科技馆 and 小会议厅 inside (assets/kjg_in)
const refl = new FloorReflection(renderer, 0.5);  // mirror for the interior's polished floors (not on 低)
let groundY = 0;
let indoor = 0;                                   // 0 outside .. 1 inside the teaching building (eased)
const BASE_EXPOSURE = renderer.toneMappingExposure;

/**
 * The 教学楼 interior is drawn only near the building (outside, its windows are opaque glass); inside,
 * the view brightens like eyes getting used to a room (the interior bake is darker than the street).
 * p: where one plays (in a minigame its court, not where the player was left). A jump there or back (a minigame
 * started from the menu indoors) sets the light at once: outdoors it must look the same wherever one came from.
 */
const lightAt = new THREE.Vector3(Infinity, 0, 0);
function updateInterior(dt: number, p: THREE.Vector3) {
  if (!interior && !canteen && !dorm && !gym && !library && !kjg) return;
  const jumped = !(lightAt.distanceTo(p) < 8);
  lightAt.copy(p);
  const inCanteen = updateCanteen(p), inDorm = !!dorm?.update(p), inGym = updateGym(p);
  const annex = [library, kjg].filter((a) => a?.update(p, camera.position))[0];
  if (library) turnGates(world, p);
  player.camRoom = inDorm ? dorm!.room : annex ? annex.room : null;
  // (walking close along a wall its nearest piece was cut away at 中 / 低: there the near plane is 0.25 m, the wall 0.28; a club sees to it itself)
  const cut = annex ? Math.min(tier.near, 0.12) : tier.near;
  if (!club && camera.near !== cut) { camera.near = cut; camera.updateProjectionMatrix(); }
  const near = (v: THREE.Vector3) => v.x > 6 && v.x < 126 && -v.z > 80 && -v.z < 124 && v.y < 30;
  if (interior) interior.visible = near(p) || near(camera.position);
  if (rooms) {
    rooms.visible = !!interior?.visible;
    // each classroom's furniture only on the player's floor and within 30 m (seen through the doors and the
    // high corridor windows); a shared copy, so showing or hiding it costs nothing
    if (rooms.visible) for (const g of rooms.children) {
      const c = g.userData.center as THREE.Vector3 | undefined;
      g.visible = !c || (Math.abs(c.y - p.y) < 1.8 && Math.hypot(c.x - p.x, c.z - p.z) < 30);
    }
  }
  // in the 教学楼 (its towers, the stair tower and the 4F block through the 连廊 too; not the road under that block)
  const bx = p.x, by = -p.z;
  // (at the 6F level only the centre block and the towers are rooms: beside them one stands on the 5F wings' roofs)
  const onRoof = p.y > 19.2 && ((bx > 22.7 && bx < 40.1) || (bx > 58.14 && bx < 75.54) || (bx <= 22.7 && by > 104));
  const inside = !onRoof && p.y < 26 && ((bx > 12.7 && bx < 85.5 && by > 91.75 && by < 112.1) ||
    (bx > 15.05 && bx < 22.7 && by > 86.6 && by < 104) || (bx > 75.54 && bx < 83.19 && by > 86.6 && by < 111.9) ||
    (bx > 10.2 && bx < 12.7 && by > 96 && by < 100.85) ||
    (bx > 85.5 && bx < 121.7 && by > 95.1 && by < 114.7 && (p.y > 8.2 || bx < 88.5 || bx > 99)) ||
    (bx > 112.7 && bx < 121.7 && by > 86.6 && by < 114.7));
  if (inside || inCanteen || inDorm || inGym || annex) gain = annex ? annex.gain : inCanteen ? CANTEEN_GAIN : inDorm ? 2.8 : inGym ? 1.8 : 2.0;
  indoor += ((inside || inCanteen || inDorm || inGym || annex ? 1 : 0) - indoor) * (jumped ? 1 : Math.min(1, dt * 1.2));
  renderer.toneMappingExposure = BASE_EXPOSURE * (1 + gain * indoor);
}
let gain = 2.0;                                   // how much brighter the view gets inside (教学楼 2.0)
const CANTEEN_GAIN = 2.0;

/** The 餐厅 interior: drawn near the building (seen through the glass doors and the windows from inside only);
 * returns whether p is inside (three halls; the roof terrace is outside). Blender: x -164..-109, y 53..100. */
function updateCanteen(p: THREE.Vector3) {
  if (!canteen) return false;
  const near = (v: THREE.Vector3) => v.x > -168 && v.x < -105 && -v.z > 48 && -v.z < 112 && v.y > -4 && v.y < 24;
  canteen.visible = near(p) || near(camera.position);
  const x = p.x, y = -p.z;
  return (p.y > 0.3 && p.y < 8.3 && x > -161 && x < -125.4 && y > 59 && y < 82.1) ||
    (p.y >= 8.3 && p.y < 12.6 && ((x > -151 && x < -124 && y > 59 && y < 68.65) || (x > -141.7 && x < -124 && y > 59 && y < 82.1) || (x >= -125.2 && x < -112.7 && y > 56.5 && y < 81.9)));
}

/** The 体育馆: drawn close by (further off while one of its doors stands open: its windows are opaque from outside). Returns whether p is
 * inside. bake.json `frame`: the hall's corner of origin, the way of its long side (Blender), its size. */
function updateGym(p: THREE.Vector3) {
  const f = gym?.userData.frame as { o: number[]; x: number[]; w: number; l: number } | undefined;
  if (!gym || !f) return false;
  const within = (v: THREE.Vector3, m: number) => {
    const dx = v.x - f.o[0], dy = -v.z - f.o[1], a = dx * f.x[0] + dy * f.x[1], b = -dx * f.x[1] + dy * f.x[0];
    return a > -m && a < f.w + m && b > -m && b < f.l + m;
  };
  const m = world.doorOpen('door_gym') ? 34 : 9;
  gym.visible = within(p, m) || within(camera.position, m);
  return p.y < 20 && within(p, -0.2);
}

/** Under the floor of the 教学楼 (1.5 m up) or the 餐厅 (0.6 m)? Then back in front of its door. Nobody should get there any more
 * (world.ts waitsFor, plugSideDoor); this is for whoever still does. */
function outOfTheCellar(p: THREE.Vector3) {
  const x = p.x, y = -p.z;
  const door = p.y < 1.0 && x > 23.5 && x < 74.7 && y > 93 && y < 111 ? [49.1, 1.52, -90.6]
    : p.y < 0.25 && x > -151 && x < -126.4 && y > 60 && y < 81 ? [-139.4, 0.62, -83.6] : null;
  if (!door || !player.onGround) return;
  p.set(door[0], door[1], door[2]);
  player.vel.set(0, 0, 0);
  toast('刚才掉到了地板下面，已送回门口');
}

// ---- playing / menu. The menu opens on Tab, on Esc (the browser frees the mouse; we follow it), on ≡
// (phones) and from 选择角色 on the start card; 继续游戏, Tab, Esc or a click beside the card closes it.
let pausedAt = 0;
/** free: the mouse stays free (a club that begins with something to click on). */
function start(free = false) {
  intro.quiet();
  club?.pause(false);
  panel.close();
  $('start').classList.add('hidden');
  $('hud').classList.remove('hidden');
  input.enabled = true;
  if (!free && !club?.freeMouse) input.lock();
}
function pause(tab?: string) {
  if (piano.active) leavePiano(false);
  club?.pause(true);
  input.enabled = false;
  pausedAt = performance.now();
  $('hud').classList.add('hidden');
  $('start').classList.add('hidden');
  panel.open(tab ?? (club ? 'game' : undefined));      // (in a club: the page with the way out of it)
}
const growth = loadGrowth();
const board = new LocalBoard();          // → a server board once there is a server
const accounts = new LocalAccounts();    // → RemoteAccounts (same interface) once there is a server
const panel = new Panel(profile, {
  onEnter: () => start(),
  onResume: () => start(),
  onLook: (p) => player.setLook(p.look),
  onSettings: (p) => { player.sens = p.sens; applySettings(); },
  onView: (fp) => { player.firstPerson = fp; },
  isFirstPerson: () => player.firstPerson,
  onMeet: () => { start(); meetBegin(); },
  quality: () => ({ ...quality, gpu }),
  meetBlocked: () => !ready ? '场景还在加载' : !crowd ? '关闭 NPC 时（?npc=0）不能参加运动会' : club || clubStarting ? '正在参加社团活动：先离开再报名' : mini ? '正在比赛中：先结束或离开当前比赛' : '',
  onClub: (c) => void clubBegin(c),
  onClubLeave: () => { club?.leave(); clubEnd(); start(); },
  onLobby: () => { club?.toLobby?.(); start(); },
  onStory: (s) => void storyBegin(s),
  clubOn: () => !club ? '' : club.inMatch ? 'match' : 'lobby',
  storyOn: () => !!club && story,
  onBoard: submitBoard,
  clubBlocked: () => !ready ? '场景还在加载' : !crowd || !nav ? '关闭 NPC 时（?npc=0）不能参加' : clubStarting ? '正在准备，请稍等' : mini ? '正在比赛中：先结束或离开当前比赛' : '',
}, growth, board, accounts);

// ---- 社团 (src/club.ts): a game of its own on the campus; its code is only downloaded when it is started
let club: ClubGame | null = null;
let clubStarting = false;
let story = false;                       // the club that is on is 《附中抓老六》
async function clubBegin(c: Pick<Club, 'name' | 'start'>) {
  if (club || clubStarting || mini || !crowd || !nav) return;
  clubStarting = true;
  $('hunt-call').classList.add('hidden');
  start(true);
  if (player.seat) player.stand();
  $('prompt').classList.add('hidden'); $('btn-use').classList.add('hidden');
  try {
    const g = await c.start({
      scene: world.scene, camera, renderer, world, player, input, minimap, nav, crowd, profile, tier, touch: isTouch, file, insides, shaders, breathe: breather(), toast, menu: () => pause(), photo: () => panel.photo(profile.look), scored: submitBoard,
      see: (p) => updateInterior(1, p),
      keys: (f) => { clubKeys = f; input.clearKeys(); },
      mouse: (free) => {
        if (isTouch) return;
        if (free) input.letGo(); else if (input.enabled) input.lock();
      },
    });
    if (g.done) clubEnd(); else { club = g; if (!input.enabled) g.pause(true); }
  } catch (e) {
    console.error(e);
    clubEnd();
    toast(`${c.name} 没能打开，请检查网络后再试一次`);
  }
  clubStarting = false;
}
/** 文化分: 《附中抓老六》 (src/hunt), started like a club; its code comes when it is wanted. start: a level, 'daily', or '' (where one left off). */
async function storyBegin(start: StoryStart) {
  if (club || clubStarting) return;
  story = true;
  await clubBegin({ name: '附中抓老六', start: async (ctx) => (await import('./hunt/hunt')).startHunt(ctx, start) });
  if (!club) story = false;
}
$('hunt-call').addEventListener('click', () => { if (input.enabled && !club && !mini) void storyBegin(''); });
/** One's own line on the 佳贤榜, worked out anew (what counts of the last 14 days goes down by itself). */
function submitBoard() { return board.submit(boardEntry(growth, profile.name.trim() || '无名同学', profile.look)); }
function clubEnd() { club = null; story = false; clubKeys = null; input.clearKeys(); huntCall(); }
/** The 班级群 on the free campus: a new photo waits there (T). */
function huntCall() { const c = $('hunt-call'), l = callText(); c.classList.toggle('hidden', !l || !crowd || !nav); if (l) c.innerHTML = l; }

// ---- 运动会 (成长 page): the three games one after another; leaving any of them drops the whole meet
const meet = { on: false, step: 0, scores: {} as Partial<Record<EventKey, [number, number]>> };
let toastT = 0;
function toast(t: string) {
  $('toast').textContent = t;
  $('toast').classList.remove('hidden');
  toastT = performance.now() + 3000;
}
function meetBegin() {
  if (!crowd || mini || club || clubStarting) return;
  meet.on = true; meet.step = 0; meet.scores = {};
  panel.clearResult();
  meetLaunch();
}
function meetLaunch() {
  const i = meet.step, e = EVENTS[i], last = i === EVENTS.length - 1;
  const hooks: MeetHooks = {
    title: `运动会 · 第 ${i + 1} / ${EVENTS.length} 项：${e.name}`,
    next: last ? '查看总成绩' : `下一项：${EVENTS[i + 1].name}`,
    note: (sc) => `<div class="mg-pts">本项得分 <b>${fmt(eventPoints(e.key, sc))}</b> / 10</div>`,
    onDone: (sc) => meetNext(sc),
  };
  player.shadow.visible = false;
  mini = e.key === 'hoops' ? new Hoops(world.scene, camera, player, crowd!, hooks)
    : e.key === 'rally' ? new Rally(world.scene, camera, player, crowd!, hooks) : new Pong(world.scene, camera, player, crowd!, hooks);
}
function meetNext(sc: [number, number]) {
  meet.scores[EVENTS[meet.step].key] = sc;
  const g = mini;
  mini = null;
  g?.leave();                          // finished, not quit: the main loop never sees this one as left
  meet.step++;
  if (meet.step < EVENTS.length) { meetLaunch(); return; }
  meet.on = false;
  player.shadow.visible = true;
  const scores = meet.scores as Record<EventKey, [number, number]>;
  const pts = {} as Record<EventKey, number>;
  for (const e of EVENTS) pts[e.key] = eventPoints(e.key, scores[e.key]);
  const r: MeetRecord = { at: Date.now(), name: profile.name.trim() || '无名同学', scores, pts,
    total: EVENTS.reduce((sum, e) => sum + pts[e.key], 0) };
  const best = addMeet(growth, r);
  void submitBoard();
  panel.meetResult(r, best);
  // the results on the 成长 page (letting go of the mouse first opens the menu through onPause)
  if (document.pointerLockElement) document.exitPointerLock();
  else pause('growth');
}
function meetAbort() {
  meet.on = false;
  toast('已退出运动会，本次不计成绩');
}
$('startbtn').addEventListener('click', () => start());
$('leave-game').addEventListener('click', () => { mini?.leave(); start(); });
$('rolebtn').addEventListener('click', () => pause('role'));
$('btn-menu').addEventListener('pointerdown', (e) => { e.preventDefault(); if (input.enabled) pause(); });
input.onPause = () => {
  if (skipPause) { skipPause = false; return; }        // (the piano, a club let the mouse go on purpose)
  pause();
};

addEventListener('keydown', (e) => {
  if (!ready || intro.running) return;
  // the 成绩单 picture over the menu: Esc / Tab close just the picture
  if ((e.code === 'Escape' || e.code === 'Tab') && !$('sheet').classList.contains('hidden')) {
    e.preventDefault();
    $('sheet').classList.add('hidden');
    return;
  }
  if (e.code === 'KeyT' && input.enabled && !club && !clubStarting && !mini && !piano.active) { void storyBegin(''); return; }
  if (e.code === 'Tab') {
    if (panel.isOpen && e.target instanceof HTMLInputElement) return;   // Tab moves between 用户名 / 密码 fields
    e.preventDefault();
    if (panel.isOpen) { if (panel.entered) start(); }
    else if (input.enabled) {
      if (document.pointerLockElement) document.exitPointerLock();   // → pointerlockchange → pause()
      else pause();
    }
  } else if (e.code === 'Escape' && panel.isOpen && panel.entered && performance.now() - pausedAt > 400) {
    start();          // (the browser may refuse to take the mouse back on Esc: then a click resumes)
  }
});

// Time between frames from the browser's frame stamps (when the screen refreshes), not from when this code happens to run: that
// wandered by several ms either way, and one walked a little faster, a little slower, every frame (owner 2026-12-24: 一顿一顿).
let stamp = -1, playTime = 0, busyAt = 0;
// phones in the minigames: a landscape phone (about 2.2 : 1) at the usual 70° tall view sees ~115° across,
// so the court looks far away; there the view is narrowed to ~82° across (as on a normal screen)
const baseFov = camera.fov;
function gameFov() {
  const want = mini && isTouch
    ? THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(41)) / camera.aspect)), 40, baseFov)
    : baseFov;
  if (Math.abs(camera.fov - want) > 0.01) { camera.fov = want; camera.updateProjectionMatrix(); }
}
let adaptive = tier.adaptive ? new Adaptive(renderer, renderer.getPixelRatio(), Math.min(devicePixelRatio, tier.minRatio), `${tier.tier} ${gpu}`) : null;   // 中 / 低 only
// 自动 and still slow (src/tier.ts TierWatch): 高 steps down to 中 on the spot; 中 at its lowest resolution
// remembers 低 for the next start. Remembered per graphics chip (profile.autoCap); a manual 画质 is left alone.
const watch = quality.auto && quality.tier !== 'low' ? new TierWatch() : null;
function stepDown() {
  if (quality.tier === 'high') {
    tier = tierCfg('mid');
    quality.tier = quality.autoTier = 'mid';
    LOD.px = tier.lodPx;
    renderer.setPixelRatio(Math.min(devicePixelRatio, tier.maxRatio));
    renderer.setSize(innerWidth, innerHeight);
    adaptive = new Adaptive(renderer, renderer.getPixelRatio(), Math.min(devicePixelRatio, tier.minRatio), `${tier.tier} ${gpu}`);
    if (tier.skyCube) world.bakeSky(tier.skyCube);
    if (grass) { grass.dispose(); grass = new Grass(renderer, world.scene, tier.grass); }
    profile.autoCap = { gpu, tier: 'mid' };
    saveProfile(profile);
    toast('画面有些卡，已自动把画质调到“中”');
  } else if (quality.tier === 'mid') {
    quality.autoTier = 'low';
    profile.autoCap = { gpu, tier: 'low' };
    saveProfile(profile);
    toast('画面仍然较卡，下次打开会自动用“低”画质');
  }
}
let fpsAcc = 0, fpsN = 0;
function countFps(dt: number) {
  fpsAcc += dt; fpsN++;
  if (fpsAcc > 0.5) {
    const sc = adaptive && adaptive.scale < 0.99 ? ` ${Math.round(adaptive.scale * 100)}%` : '';
    $('fps').textContent = `${Math.round(fpsN / fpsAcc)} fps · ${TIER_NAME[quality.tier]}${sc}`;
    fpsAcc = 0; fpsN = 0;
  }
}
/** The polished floor under p, if there is one. */
function mirror(p: THREE.Vector3) {
  // (in the gym the mirror stays at the court, also for one up in the stands)
  const mirrorY = gym?.visible && updateGym(p) ? (gym.userData.frame.o as number[])[2] : groundY;
  refl.update(world.scene, camera, (interior?.visible || canteen?.visible || dorm?.root.visible || gym?.visible || library?.root.visible || kjg?.root.visible) && indoor > 0.3 && tier.tier !== 'low' ? mirrorY : null);
}
// (not on phones: their chips draw a picture in several stages and need more of them on the way; not tried there)
const flight = isTouch || /[?&]flight=0/.test(location.search) ? null : new InFlight(renderer.getContext() as WebGL2RenderingContext);
renderer.setAnimationLoop((now: number) => {
  if (flight && !flight.free) return;                    // (`stamp` stays: the next frame counts the time from the last one drawn)
  const drawn = renderer.info.render.frame;
  frame(now);
  if (flight && renderer.info.render.frame !== drawn) flight.drawn();
});
function frame(now: number) {
  // (the campus behind the open menu is blurred: 30 pictures a second are enough there, and a phone stays cool)
  // (standing about while the insides still come in: 30 pictures a second do, the graphics card needs the other half for packing them)
  const resting = unpacking && tier.tier !== 'high' && !clubStarting && !mini && (club ? club.idle === 'lobby' : input.enabled && now - busyAt > 1500 && !input.moved);
  if ((panel.isOpen || resting) && stamp >= 0 && now - stamp < 30) return;
  const raw = stamp < 0 ? 0 : Math.max(0, now - stamp) / 1000;
  stamp = now;
  playTime += raw;
  const dt = Math.min(raw, 0.1);
  if (!ready || intro.covers) return;                    // (behind the opening nobody sees it)
  perf.begin();
  adaptive?.update(raw, input.enabled && !resting);
  if (watch && quality.autoTier !== 'low' &&
      watch.update(raw, input.enabled && !resting, !adaptive || adaptive.atFloor)) stepDown();
  const f = input.frame();
  if (!input.enabled) Object.assign(f, { moveX: 0, moveY: 0, lookDX: 0, lookDY: 0, jump: false, use: false, toggleView: false });
  // (whoever stands still for a moment does not feel small hitches: then the insides unpack faster, on slow computers they took minutes)
  if (f.moveX || f.moveY || f.lookDX || f.lookDY || f.jump || mini || club) busyAt = now;
  frameDrawn(input.enabled && !clubStarting && !club?.idle && now - busyAt < 600);
  // a minigame (basketball one-on-one, badminton, table tennis) runs the player, the camera and its own HUD
  if (toastT && performance.now() > toastT) { $('toast').classList.add('hidden'); toastT = 0; }
  if (clubStarting) {                                    // (its waiting page covers everything: only as much as its preparations need)
    world.update(dt);
    renderer.render(world.scene, camera);
    perf.end();
    return;
  }
  if (club) {
    if (!story) { $('prompt').classList.add('hidden'); $('btn-use').classList.add('hidden'); }      // (抓老六 has words of its own there)
    if (!club.done) club.update(dt, f);
    if (club && !club.done) {
      if (club.idle === 'hidden') { world.update(dt); perf.end(); return; }
      const p = club.playerPos;
      world.update(dt);
      grass?.update(playTime, camera.position, p);
      minimap.update(p, player.yaw);
      updateInterior(dt, p);
      if (player.onGround) groundY = p.y;
      mirror(p);
      renderer.render(world.scene, camera);
      perf.end();
      countFps(dt);
      return;
    }
    clubEnd();
    f.use = false; f.jump = false;
  }
  if (mini) {
    $('prompt').classList.add('hidden');
    if (!mini.done) mini.update(dt, f);          // (the menu's 离开比赛 may have left it already)
    if (mini?.done) {
      mini = null; player.shadow.visible = true;
      if (meet.on) meetAbort();                 // left in the middle of a meet
    } else if (mini) {
      gameFov();
      world.update(dt);
      crowd?.update(dt, camera, mini.playerPos, false);
      grass?.update(playTime, camera.position, mini.playerPos);
      minimap.update(mini.playerPos, player.yaw);
      updateInterior(dt, mini.playerPos);
      renderer.render(world.scene, camera);
      perf.end();
      return;
    }
    // the key that just ended a game (E on the last card) must not also open a door or start a game here
    f.use = false; f.jump = false;
  }
  gameFov();
  const game = crowd && input.enabled ? crowd.nearGame(player.pos) : null;
  if (f.use && game && crowd) {
    player.shadow.visible = false;
    mini = game === 'ball' ? new Hoops(world.scene, camera, player, crowd)
      : game === 'pong' ? new Pong(world.scene, camera, player, crowd) : new Rally(world.scene, camera, player, crowd);
    return;
  }
  if (f.use) {
    // E: stand up; else open the door in front; else sit on the nearest classroom chair
    if (player.seat) { if (piano.active) leavePiano(); else player.stand(); }
    else if (!world.toggleDoorsNear(player.pos, player.yaw)) {
      const s = world.seatNear(player.pos, player.yaw);
      if (s?.piano) sitPiano(s);
      else if (s) player.sit(s);
    }
  }
  if (piano.active) {
    f.moveX = f.moveY = 0; f.jump = false;            // (the keys belong to the piano; the stick does nothing)
    piano.update(dt);
  }
  world.update(dt);
  player.update(dt, f, world.colliders, camera);
  if (!player.seat) outOfTheCellar(player.pos);
  updateInterior(dt, player.pos);
  if (crowd) {
    // NPCs are solid: push the player out of them (they step aside on their own)
    crowd.forEachVisible((x, y, z) => {
      let dx = player.pos.x - x, dz = player.pos.z - z, d = Math.hypot(dx, dz);
      const r = 0.56;
      if (d < r && Math.abs(player.pos.y - y) < 1.6) {
        if (d < 1e-4) { dx = 1; dz = 0; d = 1; }
        player.pos.x = x + dx / d * r; player.pos.z = z + dz / d * r;
      }
    });
    crowd.update(dt, camera, player.pos, input.enabled);
  }

  const door = input.enabled && !player.seat ? world.doorNear(player.pos, player.yaw) : null;
  const seat = input.enabled && !door && !game && !player.seat ? world.seatNear(player.pos, player.yaw) : null;
  const wait = input.enabled && !door && !seat && !game && !player.seat ? world.waiting(player.pos) : null;
  const prompt = $('prompt');
  const unlocked = input.enabled && !isTouch && !document.pointerLockElement;
  if (game) {
    const what = game === 'ball' ? '和他单挑篮球' : game === 'pong' ? '和他打乒乓球' : '加入羽毛球';
    prompt.textContent = isTouch ? `点“加入”按钮${what}` : `按 E ${what}`;
    $('btn-use').textContent = '加入';
  } else if (unlocked && !piano.active) {
    prompt.textContent = '点击画面继续';                 // (first: until then the view does not follow the mouse)
  } else if (door) {
    const verb = door.target > 0.5 ? '关' : '开';
    prompt.textContent = isTouch ? `点“${verb}门”按钮` : `按 E ${verb}${door.label}`;
    $('btn-use').textContent = `${verb}门`;
  } else if (player.seat && input.enabled) {
    prompt.textContent = isTouch ? '点“站起”按钮，或走动' : '按 E 或走动 站起来';
    $('btn-use').textContent = '站起';
  } else if (seat) {
    prompt.textContent = isTouch ? (seat.piano ? '点“弹琴”按钮坐下弹钢琴' : '点“坐下”按钮') : (seat.piano ? '按 E 坐下弹钢琴' : '按 E 坐下');
    $('btn-use').textContent = seat.piano ? '弹琴' : '坐下';
  } else if (wait) {
    prompt.textContent = wait;
  }
  const sitting = !!player.seat && input.enabled && !piano.active;     // (the piano has its own 起身)
  prompt.classList.toggle('hidden', !door && !(unlocked && !piano.active) && !game && !seat && !sitting && !wait);
  $('btn-use').classList.toggle('hidden', !door && !game && !seat && !sitting);

  grass?.update(playTime, camera.position, player.pos);
  minimap.update(player.pos, player.yaw);
  if (player.onGround) groundY = player.pos.y;
  mirror(player.pos);
  renderer.render(world.scene, camera);
  perf.end();
  countFps(dt);
}

registerServiceWorker();
boot().catch((e) => {
  console.error(e);
  $('loadtext').textContent = '加载失败：' + e.message;
});

// debug handle for automated checks in dev builds
if (import.meta.env.DEV) (window as any).__game = { story: storyBegin, player, world, camera, input, minimap, panel, renderer, grass: () => grass, crowd: () => crowd, mini: () => mini, club: () => club, clubs: CLUBS, piano, sitPiano, dorm: () => dorm, annex: () => ({ library, kjg }), turnGates,
  // and the maker of the bots' indoor grid (src/battle/navbuild.ts says how)
  buildIndoorNav: async () => { if (nav) await (await import('./battle/navbuild')).saveIndoorNav(world, nav); } };
