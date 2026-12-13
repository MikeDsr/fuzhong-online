import * as THREE from 'three';
import type { Avatar } from '../avatar';
import type { Joints } from '../gait';

/** Shared bits of the minigames: posing an Avatar from joint angles, the HUD, the close-up camera. */

const $ = (id: string) => document.getElementById(id)!;

/** Ease an avatar's joints toward J (k: 0..1 per frame); lean and bob go on the root. */
export function applyPose(a: Avatar, J: Joints, k: number, yaw: number, base: THREE.Vector3, jump = 0) {
  const e = (o: THREE.Object3D, v: number) => { o.rotation.x += (v - o.rotation.x) * k; };
  e(a.legL, J.hipL); e(a.legR, J.hipR); e(a.kneeL, J.kneeL); e(a.kneeR, J.kneeR);
  e(a.armL, J.shL); e(a.armR, J.shR); e(a.elbowL, J.elL); e(a.elbowR, J.elR);
  const lean = a.group.userData.lean ?? 0;
  a.group.userData.lean = lean + (J.lean - lean) * k;
  a.group.rotation.set(-a.group.userData.lean, yaw, 0, 'YXZ');
  a.group.position.set(base.x, base.y + J.bob + jump, base.z);
}

export class Hud {
  private flashT = 0;
  onAgain: () => void = () => {};
  onLeave: () => void = () => {};
  constructor() {
    $('mg-again').addEventListener('click', () => this.onAgain());
    $('mg-leave').addEventListener('click', () => this.onLeave());
  }
  show(on: boolean) {
    $('mg').classList.toggle('hidden', !on);
    $('btn-fire').classList.toggle('hidden', !on);
    $('btn-use').classList.add('hidden');
    $('leave-game').classList.toggle('hidden', !on);
    if (!on) { this.end(null); this.meter(false); this.aim(false); }
  }
  score(t: string) { $('mg-score').textContent = t; }
  status(t: string) { $('mg-status').textContent = t; }
  hint(t: string) { $('mg-hint').textContent = t; }
  fireLabel(t: string) { $('btn-fire').textContent = t; }
  flash(t: string, ms = 1300) {
    const el = $('mg-flash');
    el.textContent = t;
    el.classList.add('on');
    this.flashT = performance.now() + ms;
  }
  tick() { if (this.flashT && performance.now() > this.flashT) { $('mg-flash').classList.remove('on'); this.flashT = 0; } }
  meter(on: boolean, fill = 0, z0 = 0, z1 = 0) {
    $('mg-meter').classList.toggle('hidden', !on);
    if (!on) return;
    ($('mg-fill') as HTMLElement).style.height = `${Math.round(fill * 100)}%`;
    const z = $('mg-zone') as HTMLElement;
    z.style.bottom = `${Math.max(0, z0) * 100}%`;
    z.style.height = `${Math.max(0, Math.min(1, z1) - Math.max(0, z0)) * 100}%`;
  }
  aim(on: boolean) { $('mg-aim').classList.toggle('hidden', !on); }
  end(text: string | null) {
    $('mg-end').classList.toggle('hidden', text === null);
    if (text !== null) $('mg-result').innerHTML = text + '<div class="mg-keys">按 E 再来一局 · 按 Q 离开</div>';
  }
}

/** Third-person close-up: behind and a little above the player, looking along yaw / pitch. */
export function followCamera(cam: THREE.PerspectiveCamera, at: THREE.Vector3, yaw: number, pitch: number, dist: number, dt: number) {
  const cp = Math.cos(pitch);
  const dir = new THREE.Vector3(-Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp);
  const target = at.clone().add(new THREE.Vector3(0, 1.65, 0));
  const want = target.clone().addScaledVector(dir, -dist).add(new THREE.Vector3(0, 0.35, 0));
  // a little to the right of the shoulder, so the aim point (screen centre) is not hidden by the player
  want.add(new THREE.Vector3(Math.cos(yaw), 0, -Math.sin(yaw)).multiplyScalar(0.55));
  cam.position.lerp(want, Math.min(1, dt * 12));
  if (cam.position.distanceTo(want) > 3) cam.position.copy(want);
  cam.lookAt(cam.position.clone().add(dir));
}

/** Push two discs apart (players do not overlap). */
export function separate(a: THREE.Vector3, b: THREE.Vector3, r: number) {
  const dx = a.x - b.x, dz = a.z - b.z, d = Math.hypot(dx, dz);
  if (d >= r || d < 1e-5) return;
  const k = (r - d) / d / 2;
  a.x += dx * k; a.z += dz * k; b.x -= dx * k; b.z -= dz * k;
}

export const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
