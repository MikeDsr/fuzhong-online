import * as THREE from 'three';
import { Input, isTouch } from './input';
import { World } from './world';
import { Player } from './player';
import { loadTrees } from './trees';
import { Minimap } from './minimap';
import { Grass } from './grass';
import { Downloads, registerServiceWorker } from './loader';
import { loadProfile, saveProfile } from './profile';
import { Adaptive, TIER_NAME, TierWatch, chooseTier, probeGpu, tierCfg } from './tier';
import { Panel } from './panel';
import { Nav } from './npc/nav';
import { Crowd } from './npc/crowd';
import { Hoops } from './mini/hoops';
import { Rally } from './mini/rally';
import { Pong } from './mini/pong';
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
const input = new Input(canvas);

// Spawn on the street in front of the main gate, facing it.
// (Blender (x, y, z) -> three (x, z, -y); the gate's street side is Blender -Y = three +Z.)
const minimap = new Minimap();
addEventListener('keydown', (e) => {
  if (e.code === 'KeyM' && input.enabled) minimap.toggle();
});
const player = new Player(world.scene, new THREE.Vector3(-1.2, 0.2, 11), 0, profile.look);
player.sens = profile.sens;
const applySettings = () => { $('fps').classList.toggle('hidden', !profile.showFps); };
applySettings();

async function boot() {
  // one bar for everything: 0-90 % = bytes downloaded over all files (manifest.json has their real
  // sizes), the rest = unpacking the models and preparing the scene
  let shown = 0;
  const progress = (f: number, text?: string) => {
    shown = Math.max(shown, Math.min(1, f));             // never backwards, never past 100 %
    $('loadbar').style.width = `${(shown * 100).toFixed(1)}%`;
    $('loadpct').textContent = `${Math.floor(shown * 100)}%`;
    if (text) $('loadtext').textContent = text;
  };
  const mb = (n: number) => (n / 1048576).toFixed(1);
  const dl = await Downloads.open((loaded, total) => {
    if (loaded < total) progress(0.9 * loaded / total, `正在下载校园 ${mb(loaded)} / ${mb(total)} MB`);
  }, quality.tier);
  const get = (rel: string) => dl.get(rel);
  dl.startAll();
  const campus = dl.manifest.scene === 'campus';
  const scene = world.load(campus ? 'assets/campus' : 'assets/gate', get, (s) => {
    if (s === 'decode') progress(0.9, '正在展开校园模型…');
    else progress(0.93, '正在铺设校园…');
  }, dl.sceneFile);
  if (campus) {
    // trees and map download alongside; they are placed once the scene is in
    const map = minimap.load(dl.json('assets/campus/map.json')).catch(() => {});
    await scene;
    progress(0.95, '正在种树…');
    await Promise.all([loadTrees(world.scene, world.colliders, get), map]);
    grass = new Grass(renderer, world.scene, tier.grass);
    // NPCs: they need the walkable grid; without it (an old bake) the campus is simply empty
    if (!/[?&]npc=0/.test(location.search)) {          // (?npc=0: an empty campus, for screenshot checks)
      try { crowd = new Crowd(world.scene, await Nav.load(get)); } catch (e) { console.warn('no NPCs:', e); }
    }
  } else {
    await scene;
  }
  progress(0.98, '马上就到…');
  await new Promise((r) => setTimeout(r, 30));          // let the text show before the busy step
  if (tier.skyCube) world.bakeSky(tier.skyCube);
  // every texture to the graphics card now, not the first time it comes into view (that was a hitch
  // each time a new part of the campus turned up)
  world.scene.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined;
    for (const mm of Array.isArray(m) ? m : m ? [m] : []) {
      for (const k of ['map', 'lightMap', 'alphaMap', 'emissiveMap', 'normalMap', 'roughnessMap'] as const) {
        const t = (mm as unknown as Record<string, THREE.Texture | null>)[k];
        if (t?.isTexture) renderer.initTexture(t);
      }
    }
  });
  renderer.compile(world.scene, camera);
  progress(1, '欢迎回来');
  dl.pruneCache();
  $('loading').classList.add('hidden');
  $('start').classList.remove('hidden');
  ready = true;
}
let ready = false;
let grass: Grass | null = null;
let crowd: Crowd | null = null;
let mini: Hoops | Rally | Pong | null = null;    // a minigame in progress

// ---- playing / menu. The menu opens on Tab, on Esc (the browser frees the mouse; we follow it), on ≡
// (phones) and from 选择角色 on the start card; 继续游戏, Tab, Esc or a click beside the card closes it.
let pausedAt = 0;
function start() {
  panel.close();
  $('start').classList.add('hidden');
  $('hud').classList.remove('hidden');
  input.enabled = true;
  input.lock();
}
function pause(tab?: string) {
  input.enabled = false;
  pausedAt = performance.now();
  $('hud').classList.add('hidden');
  $('start').classList.add('hidden');
  panel.open(tab);
}
const growth = loadGrowth();
const board = new LocalBoard();          // → a server board once there is a server
const panel = new Panel(profile, {
  onResume: start,
  onLook: (p) => player.setLook(p.look),
  onSettings: (p) => { player.sens = p.sens; applySettings(); },
  onView: (fp) => { player.firstPerson = fp; },
  isFirstPerson: () => player.firstPerson,
  onMeet: () => { start(); meetBegin(); },
  quality: () => ({ ...quality, gpu }),
  meetBlocked: () => !ready ? '场景还在加载' : !crowd ? '关闭 NPC 时（?npc=0）不能参加运动会' : mini ? '正在比赛中：先结束或离开当前比赛' : '',
}, growth, board);

// ---- 运动会 (成长 page): the three games one after another; leaving any of them drops the whole meet
const meet = { on: false, step: 0, scores: {} as Partial<Record<EventKey, [number, number]>> };
let toastT = 0;
function toast(t: string) {
  $('toast').textContent = t;
  $('toast').classList.remove('hidden');
  toastT = performance.now() + 3000;
}
function meetBegin() {
  if (!crowd || mini) return;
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
  void board.submit(boardEntry(growth, r.name));
  panel.meetResult(r, best);
  // the results on the 成长 page (letting go of the mouse first opens the menu through onPause)
  if (document.pointerLockElement) document.exitPointerLock();
  else pause('growth');
}
function meetAbort() {
  meet.on = false;
  toast('已退出运动会，本次不计成绩');
}
$('startbtn').addEventListener('click', start);
$('leave-game').addEventListener('click', () => { mini?.leave(); start(); });
$('rolebtn').addEventListener('click', () => pause('role'));
$('btn-menu').addEventListener('pointerdown', (e) => { e.preventDefault(); if (input.enabled) pause(); });
input.onPause = () => pause();
addEventListener('keydown', (e) => {
  if (!ready) return;
  // the 成绩单 picture over the menu: Esc / Tab close just the picture
  if ((e.code === 'Escape' || e.code === 'Tab') && !$('sheet').classList.contains('hidden')) {
    e.preventDefault();
    $('sheet').classList.add('hidden');
    return;
  }
  if (e.code === 'Tab') {
    e.preventDefault();
    if (panel.isOpen) start();
    else if (input.enabled) {
      if (document.pointerLockElement) document.exitPointerLock();   // → pointerlockchange → pause()
      else pause();
    }
  } else if (e.code === 'Escape' && panel.isOpen && performance.now() - pausedAt > 400) {
    start();          // (the browser may refuse to take the mouse back on Esc: then a click resumes)
  }
});

const clock = new THREE.Clock();
// phones in the minigames: a landscape phone (about 2.2 : 1) at the usual 70° tall view sees ~115° across,
// so the court looks far away; there the view is narrowed to ~82° across (as on a normal screen)
const baseFov = camera.fov;
function gameFov() {
  const want = mini && isTouch
    ? THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(41)) / camera.aspect)), 40, baseFov)
    : baseFov;
  if (Math.abs(camera.fov - want) > 0.01) { camera.fov = want; camera.updateProjectionMatrix(); }
}
let adaptive = tier.adaptive ? new Adaptive(renderer, renderer.getPixelRatio(), Math.min(devicePixelRatio, tier.minRatio)) : null;   // 中 / 低 only
// 自动 and still slow (src/tier.ts TierWatch): 高 steps down to 中 on the spot; 中 at its lowest resolution
// remembers 低 for the next start. Remembered per graphics chip (profile.autoCap); a manual 画质 is left alone.
const watch = quality.auto && quality.tier !== 'low' ? new TierWatch() : null;
function stepDown() {
  if (quality.tier === 'high') {
    tier = tierCfg('mid');
    quality.tier = quality.autoTier = 'mid';
    renderer.setPixelRatio(Math.min(devicePixelRatio, tier.maxRatio));
    renderer.setSize(innerWidth, innerHeight);
    adaptive = new Adaptive(renderer, renderer.getPixelRatio(), Math.min(devicePixelRatio, tier.minRatio));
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
renderer.setAnimationLoop(() => {
  const raw = clock.getDelta();
  const dt = Math.min(raw, 0.1);
  if (!ready) return;
  adaptive?.update(raw, input.enabled);
  if (watch && quality.autoTier !== 'low' &&
      watch.update(raw, input.enabled, !adaptive || adaptive.atFloor)) stepDown();
  const f = input.frame();
  if (!input.enabled) Object.assign(f, { moveX: 0, moveY: 0, lookDX: 0, lookDY: 0, jump: false, use: false, toggleView: false });
  // a minigame (basketball one-on-one, badminton, table tennis) runs the player, the camera and its own HUD
  if (toastT && performance.now() > toastT) { $('toast').classList.add('hidden'); toastT = 0; }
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
      grass?.update(clock.elapsedTime, camera.position, mini.playerPos);
      minimap.update(mini.playerPos, player.yaw);
      renderer.render(world.scene, camera);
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
  if (f.use) world.toggleDoorsNear(player.pos);
  world.update(dt);
  player.update(dt, f, world.colliders, camera);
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

  const door = input.enabled ? world.doorNear(player.pos) : null;
  const prompt = $('prompt');
  const unlocked = input.enabled && !isTouch && !document.pointerLockElement;
  if (game) {
    const what = game === 'ball' ? '和他单挑篮球' : game === 'pong' ? '和他打乒乓球' : '加入羽毛球';
    prompt.textContent = isTouch ? `点“加入”按钮${what}` : `按 E ${what}`;
    $('btn-use').textContent = '加入';
  } else if (door) {
    const verb = door.target > 0.5 ? '关' : '开';
    prompt.textContent = isTouch ? `点“${verb}门”按钮` : `按 E ${verb}${door.label}`;
    $('btn-use').textContent = `${verb}门`;
  } else if (unlocked) {
    prompt.textContent = '点击画面继续';
  }
  prompt.classList.toggle('hidden', !door && !unlocked && !game);
  $('btn-use').classList.toggle('hidden', !door && !game);

  grass?.update(clock.elapsedTime, camera.position, player.pos);
  minimap.update(player.pos, player.yaw);
  renderer.render(world.scene, camera);
  fpsAcc += dt; fpsN++;
  if (fpsAcc > 0.5) {
    const sc = adaptive && adaptive.scale < 0.99 ? ` ${Math.round(adaptive.scale * 100)}%` : '';
    $('fps').textContent = `${Math.round(fpsN / fpsAcc)} fps · ${TIER_NAME[quality.tier]}${sc}`;
    fpsAcc = 0; fpsN = 0;
  }
});

registerServiceWorker();
boot().catch((e) => {
  console.error(e);
  $('loadtext').textContent = '加载失败：' + e.message;
});

// debug handle for automated checks in dev builds
if (import.meta.env.DEV) (window as any).__game = { player, world, camera, input, minimap, panel, renderer, grass: () => grass, crowd: () => crowd, mini: () => mini };
