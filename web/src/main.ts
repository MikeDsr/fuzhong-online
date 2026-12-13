import * as THREE from 'three';
import { Input, isTouch } from './input';
import { World } from './world';
import { Player } from './player';
import { loadTrees } from './trees';
import { Minimap } from './minimap';
import { Grass } from './grass';
import { Downloads, registerServiceWorker } from './loader';
import { loadProfile } from './profile';
import { Panel } from './panel';
import { Nav } from './npc/nav';
import { Crowd } from './npc/crowd';
import { Hoops } from './mini/hoops';
import { Rally } from './mini/rally';

const $ = (id: string) => document.getElementById(id)!;
if (isTouch) document.body.classList.add('touch');

const canvas = $('game') as HTMLCanvasElement;
const renderer = new THREE.WebGLRenderer({
  canvas, antialias: true, powerPreference: 'high-performance',
  logarithmicDepthBuffer: true, // thin layers (glass on walls, lines on the track) must not flicker at distance
});
renderer.setPixelRatio(Math.min(devicePixelRatio, isTouch ? 1.5 : 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.AgXToneMapping; // same curve as the Blender renders
renderer.toneMappingExposure = 0.76; // = Blender exposure -0.4

const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.1, 3000);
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
const profile = loadProfile();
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
  });
  const get = (rel: string) => dl.get(rel);
  dl.startAll();
  const campus = dl.manifest.scene === 'campus';
  const scene = world.load(campus ? 'assets/campus' : 'assets/gate', get, (s) => {
    if (s === 'decode') progress(0.9, '正在展开校园模型…');
    else progress(0.93, '正在铺设校园…');
  });
  if (campus) {
    // trees and map download alongside; they are placed once the scene is in
    const map = minimap.load(dl.json('assets/campus/map.json')).catch(() => {});
    await scene;
    progress(0.95, '正在种树…');
    await Promise.all([loadTrees(world.scene, world.colliders, get), map]);
    grass = new Grass(renderer, world.scene, isTouch);
    // NPCs: they need the walkable grid; without it (an old bake) the campus is simply empty
    if (!/[?&]npc=0/.test(location.search)) {          // (?npc=0: an empty campus, for screenshot checks)
      try { crowd = new Crowd(world.scene, await Nav.load(get)); } catch (e) { console.warn('no NPCs:', e); }
    }
  } else {
    await scene;
  }
  progress(0.98, '马上就到…');
  await new Promise((r) => setTimeout(r, 30));          // let the text show before the busy step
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
let mini: Hoops | Rally | null = null;           // a minigame in progress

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
const panel = new Panel(profile, {
  onResume: start,
  onLook: (p) => player.setLook(p.look),
  onSettings: (p) => { player.sens = p.sens; applySettings(); },
  onView: (fp) => { player.firstPerson = fp; },
  isFirstPerson: () => player.firstPerson,
});
$('startbtn').addEventListener('click', start);
$('leave-game').addEventListener('click', () => { mini?.leave(); start(); });
$('rolebtn').addEventListener('click', () => pause('role'));
$('btn-menu').addEventListener('pointerdown', (e) => { e.preventDefault(); if (input.enabled) pause(); });
input.onPause = () => pause();
addEventListener('keydown', (e) => {
  if (!ready) return;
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
let fpsAcc = 0, fpsN = 0;
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  if (!ready) return;
  const f = input.frame();
  if (!input.enabled) Object.assign(f, { moveX: 0, moveY: 0, lookDX: 0, lookDY: 0, jump: false, use: false, toggleView: false });
  // a minigame (basketball one-on-one, badminton) runs the player, the camera and its own HUD
  if (mini) {
    $('prompt').classList.add('hidden');
    mini.update(dt, f);
    if (mini.done) { mini = null; player.shadow.visible = true; }
    else {
      world.update(dt);
      crowd?.update(dt, camera, mini.playerPos, false);
      grass?.update(clock.elapsedTime, camera.position, mini.playerPos);
      minimap.update(mini.playerPos, player.yaw);
      renderer.render(world.scene, camera);
      return;
    }
  }
  const game = crowd && input.enabled ? crowd.nearGame(player.pos) : null;
  if (f.use && game && crowd) {
    player.shadow.visible = false;
    mini = game === 'ball' ? new Hoops(world.scene, camera, player, crowd) : new Rally(world.scene, camera, player, crowd);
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
    const what = game === 'ball' ? '和他单挑篮球' : '加入羽毛球';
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
  if (fpsAcc > 0.5) { $('fps').textContent = `${Math.round(fpsN / fpsAcc)} fps`; fpsAcc = 0; fpsN = 0; }
});

registerServiceWorker();
boot().catch((e) => {
  console.error(e);
  $('loadtext').textContent = '加载失败：' + e.message;
});

// debug handle for automated checks in dev builds
if (import.meta.env.DEV) (window as any).__game = { player, world, camera, input, minimap, panel, grass: () => grass, crowd: () => crowd, mini: () => mini };
