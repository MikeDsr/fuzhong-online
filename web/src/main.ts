import * as THREE from 'three';
import { Input, isTouch } from './input';
import { World } from './world';
import { Player } from './player';
import { loadTrees } from './trees';
import { Minimap } from './minimap';
import { Grass } from './grass';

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
  const progress = (f: number) => {
    $('loadbar').style.width = `${Math.round(f * 100)}%`;
    $('loadtext').textContent = `${Math.round(f * 100)}%`;
  };
  // whole campus if it has been baked, otherwise the gate-only scene
  const campus = await fetch('./assets/campus/scene.glb', { method: 'HEAD' })
    // (the dev server answers missing files with index.html, so check the type too)
    .then((r) => r.ok && !(r.headers.get('content-type') ?? '').includes('text/html')).catch(() => false);
  await world.load(campus ? './assets/campus/scene.glb' : './assets/gate/scene.glb', progress);
  if (campus) await Promise.all([loadTrees(world.scene, world.colliders), minimap.load().catch(() => {})]);
  if (campus) grass = new Grass(renderer, world.scene, isTouch);
  $('loading').classList.add('hidden');
  $('start').classList.remove('hidden');
  renderer.compile(world.scene, camera);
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

boot().catch((e) => {
  console.error(e);
  $('loadtext').textContent = '加载失败：' + e.message;
});

// debug handle for automated checks in dev builds
if (import.meta.env.DEV) (window as any).__game = { player, world, camera, input, minimap, grass: () => grass };
