import * as THREE from 'three';
import { BALL_R, HOOP } from '../npc/games';

/**
 * Basketball flight (three.js frame): gravity, the rim (a ring of 0.225 m, 9 mm tube), the glass board,
 * the post behind it, the court floor. Small fixed steps, so a fast ball cannot pass through the rim.
 * A basket counts when the ball's centre goes down through the ring well inside it.
 */
const G = 9.81;
export const RIM = new THREE.Vector3(HOOP.rim[0], HOOP.rimY, -HOOP.rim[1]);
const TUBE = 0.009;
const BOARD = { x0: HOOP.board.x0, x1: HOOP.board.x1, y0: HOOP.board.y0, y1: HOOP.board.y1, z: -HOOP.board.y, t: 0.012 };
const FLOOR = HOOP.ground + BALL_R;
/** The court's place is known once the model is loaded (games.ts placeCourts). */
function syncCourt() {
  RIM.x = HOOP.rim[0]; BOARD.x0 = HOOP.board.x0; BOARD.x1 = HOOP.board.x1;
}

export type BallEvent = 'rim' | 'board' | 'floor' | 'score' | null;

export class BallSim {
  pos = new THREE.Vector3();
  vel = new THREE.Vector3();
  spin = new THREE.Vector3();
  scored = false;
  touchedRim = false;
  bounces = 0;
  private prevY = 0;
  private q = new THREE.Vector3(); private c = new THREE.Vector3();

  constructor() { syncCourt(); }

  launch(from: THREE.Vector3, v: THREE.Vector3) {
    this.pos.copy(from); this.vel.copy(v);
    this.scored = false; this.touchedRim = false; this.bounces = 0;
    this.spin.set(-v.z, 0, v.x).normalize().multiplyScalar(-6);
  }

  step(dt: number): BallEvent {
    let ev: BallEvent = null;
    const n = Math.max(1, Math.ceil(dt / 0.002));
    const h = dt / n;
    for (let i = 0; i < n; i++) {
      this.prevY = this.pos.y;
      this.vel.y -= G * h;
      this.pos.addScaledVector(this.vel, h);
      // rim: nearest point of the ring
      this.q.set(this.pos.x - RIM.x, 0, this.pos.z - RIM.z);
      const r = this.q.length();
      if (r > 1e-6) {
        this.c.copy(this.q).multiplyScalar(HOOP.rimR / r).add(RIM);
        const d = this.pos.distanceTo(this.c);
        if (d < BALL_R + TUBE) {
          const nrm = this.pos.clone().sub(this.c).divideScalar(d || 1);
          this.pos.copy(this.c).addScaledVector(nrm, BALL_R + TUBE);
          const vn = this.vel.dot(nrm);
          if (vn < 0) {
            this.vel.addScaledVector(nrm, -(1 + 0.5) * vn);
            this.vel.multiplyScalar(0.85);
          }
          this.touchedRim = true;
          ev = ev ?? 'rim';
        }
      }
      // the glass board (a thin box) and its edge
      const cx = THREE.MathUtils.clamp(this.pos.x, BOARD.x0, BOARD.x1);
      const cy = THREE.MathUtils.clamp(this.pos.y, BOARD.y0, BOARD.y1);
      const cz = THREE.MathUtils.clamp(this.pos.z, BOARD.z - BOARD.t, BOARD.z + BOARD.t);
      const bd = Math.hypot(this.pos.x - cx, this.pos.y - cy, this.pos.z - cz);
      if (bd < BALL_R) {
        const nrm = new THREE.Vector3(this.pos.x - cx, this.pos.y - cy, this.pos.z - cz).divideScalar(bd || 1);
        if (bd < 1e-6) nrm.set(0, 0, -1);
        this.pos.set(cx, cy, cz).addScaledVector(nrm, BALL_R);
        const vn = this.vel.dot(nrm);
        if (vn < 0) { this.vel.addScaledVector(nrm, -(1 + 0.62) * vn); this.vel.multiplyScalar(0.9); }
        ev = ev ?? 'board';
      }
      // the post and arm behind the board
      if (this.pos.z > BOARD.z + 0.1 && this.pos.y < 3.9) {
        const px = this.pos.x - RIM.x, pz = this.pos.z - (-HOOP.rim[1] + 2.6);
        const pd = Math.hypot(px, pz);
        if (pd < 0.1 + BALL_R) {
          const nx = px / (pd || 1), nz = pz / (pd || 1);
          this.pos.x = RIM.x + nx * (0.1 + BALL_R); this.pos.z = -HOOP.rim[1] + 2.6 + nz * (0.1 + BALL_R);
          const vn = this.vel.x * nx + this.vel.z * nz;
          if (vn < 0) { this.vel.x -= 1.6 * vn * nx; this.vel.z -= 1.6 * vn * nz; }
        }
      }
      // through the ring, downward, well inside: a basket (the net slows it)
      if (!this.scored && this.prevY >= RIM.y && this.pos.y < RIM.y && this.vel.y < 0) {
        const rr = Math.hypot(this.pos.x - RIM.x, this.pos.z - RIM.z);
        if (rr < HOOP.rimR - BALL_R * 0.35) { this.scored = true; this.vel.x *= 0.3; this.vel.z *= 0.3; ev = 'score'; }
      }
      // floor
      if (this.pos.y < FLOOR) {
        this.pos.y = FLOOR;
        if (this.vel.y < 0) {
          this.vel.y = -this.vel.y * 0.72;
          if (this.vel.y < 0.4) this.vel.y = 0;
          this.vel.x *= 0.86; this.vel.z *= 0.86;
          this.bounces++;
          ev = ev ?? 'floor';
        }
      }
      if (this.pos.y <= FLOOR + 1e-4 && this.vel.y === 0) { this.vel.x *= 1 - 1.5 * h; this.vel.z *= 1 - 1.5 * h; }
    }
    return ev;
  }
}

/** Launch speed for a shot from p at elevation a (rad) to land in the ring centre; NaN if out of reach. */
export function idealSpeed(p: THREE.Vector3, a: number) {
  const d = Math.hypot(RIM.x - p.x, RIM.z - p.z), dh = RIM.y + 0.02 - p.y;
  const c = Math.cos(a), den = 2 * c * c * (d * Math.tan(a) - dh);
  return den > 0 ? Math.sqrt(G * d * d / den) : NaN;
}
