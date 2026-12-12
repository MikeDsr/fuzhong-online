import * as THREE from 'three';
import { Input, isTouch } from './input';
import { World } from './world';
import { Player } from './player';
import { loadTrees } from './trees';
import { Minimap } from './minimap';
import { Grass } from './grass';
import { Downloads, registerServiceWorker } from './loader';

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
const player = new Player(world.scene, new THREE.Vector3(-1.2, 0.2, 11), 0);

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

function start() {
  $('start').classList.add('hidden');
  $('hud').classList.remove('hidden');
  input.enabled = true;
  input.lock();
}
$('startbtn').addEventListener('click', start);
input.onPause = () => {
  input.enabled = false;
  $('start').classList.remove('hidden');
  $('hud').classList.add('hidden');
  ($('startbtn') as HTMLButtonElement).textContent = '继续';
};

const clock = new THREE.Clock();
let fpsAcc = 0, fpsN = 0;
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  if (!ready) return;
  const f = input.frame();
  if (!input.enabled) Object.assign(f, { moveX: 0, moveY: 0, lookDX: 0, lookDY: 0, jump: false, use: false, toggleView: false });
  if (f.use) world.toggleDoorsNear(player.pos);
  world.update(dt);
  player.update(dt, f, world.colliders, camera);

  const door = input.enabled ? world.doorNear(player.pos) : null;
  const prompt = $('prompt');
  if (door) {
    const verb = door.target > 0.5 ? '关' : '开';
    prompt.textContent = isTouch ? `点“${verb}门”按钮` : `按 E ${verb}${door.label}`;
    $('btn-use').textContent = `${verb}门`;
  }
  prompt.classList.toggle('hidden', !door);
  $('btn-use').classList.toggle('hidden', !door);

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
if (import.meta.env.DEV) (window as any).__game = { player, world, camera, input, minimap, grass: () => grass };
