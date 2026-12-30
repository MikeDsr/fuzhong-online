import * as THREE from 'three';
import { isTouch } from '../input';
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
  if (jump > 0.01) return;
  // feet on the floor (owner: they looked as if floating): a bent stance (guarding, dribbling, a ready
  // crouch) shortens the legs, so lower the body until the lowest heel or toe touches the ground
  a.group.updateMatrixWorld(true);
  let low = Infinity;
  for (const knee of [a.kneeL, a.kneeR]) {
    for (const z of [-0.2, 0.11]) {
      FOOT.set(0, -0.46, z).applyMatrix4(knee.matrixWorld);
      low = Math.min(low, FOOT.y);
    }
  }
  const off = THREE.MathUtils.clamp(low - base.y, -0.05, 0.25);
  a.group.position.y -= off;
}
const FOOT = new THREE.Vector3();

/** A soft round shadow on the ground under a player or the ball (contact with the floor). */
export function blob(size: number, opacity = 0.45) {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d')!;
  const g = x.createRadialGradient(32, 32, 4, 32, 32, 32);
  g.addColorStop(0, `rgba(0,0,0,${opacity})`);
  g.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 64, 64);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, toneMapped: false }));
  m.renderOrder = 1;
  return m;
}

/**
 * In a 运动会 the games run one after another: the end card leads on to the next event instead of
 * another game, and Q has to be pressed twice (leaving drops the whole meet).
 */
export interface MeetHooks {
  title: string;                                 // flashed at the start, e.g. 运动会 · 第 1 / 3 项：篮球单挑
  next: string;                                  // the end-card button, e.g. 下一项：羽毛球
  note: (score: [number, number]) => string;     // added to the end card (this event's points)
  onDone: (score: [number, number]) => void;
  leave?: [string, string];                      // the words for leaving it and what that costs; else 退出运动会, 本次不计成绩
}

// one set of button handlers for whichever game is on (a new Hud per game used to add another set
// every time, and the old games kept answering the buttons)
let active: Hud | null = null;
let bound = false;

/** On phones the hints name the on-screen buttons instead of keys (Q: the menu ≡ has 离开比赛). */
function touchWords(t: string) {
  if (!isTouch) return t;
  return t.replace('按住左键（投篮）', '按住「投篮」').replace(/按?左键 \/ 空格（挥拍）/, '点「挥拍」').replace('按左键（挥拍）', '点「挥拍」')
    .replace('按空格（跳）', '点「跳」').replace(/ · Q 离开$/, '');
}

export class Hud {
  private flashT = 0;
  private quitArmed = 0;
  private out: [string, string] = ['退出运动会', '本次不计成绩'];
  private keys = '按 E 再来一局 · 按 Q 离开';
  onAgain: () => void = () => {};
  onLeave: () => void = () => {};
  constructor() {
    active = this;
    if (bound) return;
    bound = true;
    $('mg-again').addEventListener('click', () => active?.onAgain());
    $('mg-leave').addEventListener('click', () => active?.onLeave());
  }
  show(on: boolean) {
    $('mg').classList.toggle('hidden', !on);
    $('btn-fire').classList.toggle('hidden', !on);
    $('btn-use').classList.add('hidden');
    $('leave-game').classList.toggle('hidden', !on);
    if (!on) { this.end(null); this.meter(false); this.aim(false); if (active === this) active = null; }
    else this.meet(null);
  }
  /** End-card buttons and keys for a meet (or back to the usual ones). */
  meet(m: MeetHooks | null) {
    this.out = m?.leave ?? ['退出运动会', '本次不计成绩'];
    $('mg-again').textContent = m ? m.next : '再来一局';
    $('mg-leave').textContent = m ? this.out[0] : '离开';
    $('leave-game').textContent = m ? this.out.join('（') + '）' : '离开比赛';
    this.keys = m ? `按 E ${m.next} · 按两次 Q ${this.out[0]}` : '按 E 再来一局 · 按 Q 离开';
    if (m) this.flash(m.title, 2600);
  }
  /** In a meet, Q leaves only when pressed again within 2.5 s (the first press warns). */
  confirmQuit(): boolean {
    const now = performance.now();
    if (now < this.quitArmed) return true;
    this.quitArmed = now + 2500;
    this.flash(`再按一次 Q ${this.out[0]}（${this.out[1]}）`, 2500);
    return false;
  }
  score(t: string) { $('mg-score').textContent = t; }
  status(t: string) { $('mg-status').textContent = touchWords(t); }
  hint(t: string) { $('mg-hint').textContent = touchWords(t); }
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
    if (text !== null) $('mg-result').innerHTML = text + `<div class="mg-keys">${this.keys}</div>`;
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
