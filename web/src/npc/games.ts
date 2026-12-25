import * as THREE from 'three';
import { hash } from './clock';

/**
 * The two pairs who are always playing (owner): one-on-one basketball at the north hoop of the court by
 * the canteen (the other court stays free), and a badminton rally on the court by the volleyball courts
 * (the other one free). Pure functions of the shared clock T, like the rest of the NPCs, so every client
 * sees the same shots. Also the props: the ball, the shuttlecock and the rackets (minigames reuse them).
 * Blender frame (x, y into campus); heights are three.js y.
 */
export const HOOP = {                       // basketball court A, north hoop (sports.py courts)
  court: [-110.5, 102.5] as [number, number],
  rim: [-110.5, 91.075] as [number, number], rimY: 3.06, rimR: 0.225,
  board: { y: 90.7, x0: -111.4, x1: -109.6, y0: 2.9, y1: 3.95 },   // glass plane at Blender y = 90.7
  ground: 0.04,
  free: [-125.5, 102.5] as [number, number],
};
/** Where the two basketball courts stand comes with the baked model (bake.json courts: [[ax, ay], [bx, by]]), so the pair
 *  playing, the minigame and the map label always match it (owner 2026-12-23: the courts moved 5.5 m east). */
export function placeCourts(c?: number[][]) {
  if (!c || c.length < 2) return;
  const dx = c[0][0] - HOOP.court[0];
  HOOP.court[0] += dx; HOOP.rim[0] += dx; HOOP.board.x0 += dx; HOOP.board.x1 += dx;
  HOOP.free[0] = c[1][0];
}
export const BAD = {                        // badminton court A (6.1 x 13.4, net across at y = 187)
  court: [-120.5, 187.0] as [number, number], w: 6.1, l: 13.4, netY: 187.0, netTop: 1.524, ground: -2.45,
};
export const BALL_R = 0.12;
/** Table tennis: the middle of the three blue tables behind the north fence (sports.py tables(); the
 *  heights were measured in the baked scene: paving 0.53, table top 1.26, net top 1.42). The table runs
 *  along x (2.74 x 1.525), the net across it at x = table[0]. */
export const PONG = {
  table: [-24.5, 33.0] as [number, number], halfL: 1.37, halfW: 0.7625, ground: 0.53, top: 1.26, netTop: 1.42, netHalf: 0.85,
};
export const PONG_R = 0.02;

export interface Play {
  x: number; y: number; dx: number; dy: number; moving: number;
  act: 'dribble' | 'shoot' | 'guard' | 'idle' | 'ready' | 'swing' | 'run' | 'pready' | 'drive';
  u: number;          // 0..1 through the act (shoot: lift, swing: stroke)
  jump: number;       // metres off the ground
}

const ease = (t: number) => t * t * (3 - 2 * t);
const lerp = (a: number, b: number, t: number) => a + (b - a) * t;

// ------------------------------------------------------------------ props
export function makeBall() {
  const c = document.createElement('canvas');
  c.width = 256; c.height = 128;
  const x = c.getContext('2d')!;
  x.fillStyle = '#c8642a'; x.fillRect(0, 0, 256, 128);
  x.strokeStyle = '#2a1a12'; x.lineWidth = 3;
  for (const u of [0, 64, 128, 192]) { x.beginPath(); x.moveTo(u, 0); x.lineTo(u, 128); x.stroke(); }
  x.beginPath(); x.moveTo(0, 64); x.lineTo(256, 64); x.stroke();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  const m = new THREE.Mesh(new THREE.SphereGeometry(BALL_R, 20, 14), new THREE.MeshStandardMaterial({ map: t, roughness: 0.75 }));
  m.castShadow = true;
  return m;
}

export function makeShuttle() {
  const g = new THREE.Group();
  const cork = new THREE.Mesh(new THREE.SphereGeometry(0.014, 10, 8), new THREE.MeshStandardMaterial({ color: 0xf2efe6, roughness: 0.6 }));
  const skirt = new THREE.Mesh(new THREE.ConeGeometry(0.033, 0.06, 12, 1, true).translate(0, -0.035, 0),
    new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.9, side: THREE.DoubleSide }));
  g.add(cork, skirt);        // cork leads along +y
  return g;
}

export function makeRacket(frameColor: number) {
  const g = new THREE.Group();
  const metal = new THREE.MeshStandardMaterial({ color: frameColor, roughness: 0.4, metalness: 0.3 });
  const grip = new THREE.Mesh(new THREE.CylinderGeometry(0.014, 0.014, 0.2, 8).translate(0, 0.1, 0),
    new THREE.MeshStandardMaterial({ color: 0x222222, roughness: 0.8 }));
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.004, 0.28, 6).translate(0, 0.34, 0), metal);
  const frame = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.006, 6, 24).scale(0.85, 1.12, 1).translate(0, 0.59, 0), metal);
  const strings = new THREE.Mesh(new THREE.CircleGeometry(0.1, 20).scale(0.85, 1.12, 1).translate(0, 0.59, 0),
    new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.35, side: THREE.DoubleSide, depthWrite: false }));
  g.add(grip, shaft, frame, strings);
  return g;                  // handle end at the origin, head along +y
}

/** A table-tennis bat: wooden handle, red rubber on one face, black on the other. */
export function makePaddle() {
  const g = new THREE.Group();
  const wood = new THREE.Mesh(new THREE.BoxGeometry(0.026, 0.1, 0.02).translate(0, 0.05, 0),
    new THREE.MeshStandardMaterial({ color: 0xb08a5a, roughness: 0.7 }));
  const red = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.006, 20).rotateX(Math.PI / 2).scale(1, 1.08, 1).translate(0, 0.17, 0.004),
    new THREE.MeshStandardMaterial({ color: 0xb8201e, roughness: 0.6 }));
  const black = new THREE.Mesh(new THREE.CylinderGeometry(0.075, 0.075, 0.006, 20).rotateX(Math.PI / 2).scale(1, 1.08, 1).translate(0, 0.17, -0.004),
    new THREE.MeshStandardMaterial({ color: 0x141414, roughness: 0.6 }));
  g.add(wood, red, black);
  return g;                  // handle end at the origin, blade along +y
}

export function makePongBall() {
  return new THREE.Mesh(new THREE.SphereGeometry(PONG_R, 12, 8), new THREE.MeshStandardMaterial({ color: 0xf6f3ea, roughness: 0.5 }));
}

// ------------------------------------------------------------------ basketball, one on one
const POSS = 9;              // seconds per possession

/** Shot arc from the hand to the rim (or just off it), and what happens after. */
function shotBall(n: number, from: THREE.Vector3, u: number, out: THREE.Vector3) {
  const make = hash(60, n) < 0.55;
  const R = HOOP.rim;
  const target = new THREE.Vector3(R[0], HOOP.rimY + 0.05, -R[1]);
  if (!make) target.x += (hash(61, n) - 0.5) * 0.36, target.z += 0.2;      // front of the rim
  const T = 1.0;
  if (u < T) {                                   // flight: a parabola from the hand to the target
    const k = u / T;
    out.lerpVectors(from, target, k);
    out.y = lerp(from.y, target.y, k) + 4 * 1.3 * k * (1 - k);
    return;
  }
  const v = u - T;
  if (make) {                                    // through the net, then a few bounces under the hoop
    out.set(R[0], 0, -R[1] - Math.min(v, 1.5) * 0.6);
    out.y = Math.max(HOOP.ground + BALL_R, target.y - 4.9 * v * v - 0.5 * v);
    if (out.y <= HOOP.ground + BALL_R + 0.001) {
      const tb = Math.sqrt((target.y - HOOP.ground - BALL_R) / 4.9) * 0.9;
      const b = Math.max(0, v - tb);
      out.y = HOOP.ground + BALL_R + Math.abs(Math.sin(b * 4.2)) * 1.1 * Math.exp(-b * 1.6);
    }
  } else {                                       // off the rim and away, bouncing
    const dir = hash(62, n) - 0.5;
    out.set(target.x + dir * 3 * v, 0, target.z + 2.2 * v);
    const h0 = target.y + 0.2;
    const fall = h0 + 2.5 * v - 4.9 * v * v;
    out.y = fall > HOOP.ground + BALL_R ? fall : HOOP.ground + BALL_R + Math.abs(Math.sin((v - 1.0) * 4.0)) * 0.8 * Math.exp(-(v - 1) * 1.4);
  }
}

export function basketball(T: number, who: number, out: Play, ball: THREE.Vector3) {
  const n = Math.floor(T / POSS), u = T - n * POSS;
  const off = n % 2;                              // who has the ball this possession
  const R = HOOP.rim;
  const top: [number, number] = [R[0] + (hash(63, n) - 0.5) * 3, R[1] + 6.8];
  const ang = (hash(64, n) - 0.5) * 2.2, dist = 2.6 + hash(65, n) * 3.2;
  const spot: [number, number] = [R[0] + Math.sin(ang) * dist, R[1] + Math.cos(ang) * dist];
  // the shooter: from the top of the key, dribbling to a spot, a jump shot at 5.5 s
  const k = ease(Math.min(1, Math.max(0, (u - 0.6) / 4.4)));
  const ox = lerp(top[0], spot[0], k), oy = lerp(top[1], spot[1], k);
  const toR = Math.atan2(R[0] - ox, R[1] - oy);
  const fx = Math.sin(toR), fy = Math.cos(toR);
  if (who === off) {
    out.x = ox; out.y = oy; out.dx = fx; out.dy = fy;
    out.moving = u > 0.6 && u < 5 ? Math.hypot(spot[0] - top[0], spot[1] - top[1]) / 4.4 * 1.5 * Math.sin(Math.PI * k) + 0.2 : 0;
    out.jump = 0; out.u = 0; out.act = u < 5.3 ? 'dribble' : u < 6.4 ? 'shoot' : 'idle';
    if (out.act === 'shoot') {
      const s = (u - 5.3) / 1.1;
      out.u = s; out.jump = Math.max(0, Math.sin(Math.min(1, s * 1.6) * Math.PI)) * 0.45;
    }
  } else {                                        // the defender: between the shooter and the hoop
    const gx = ox + fx * 1.3, gy = oy + fy * 1.3;
    out.x = gx; out.y = gy; out.dx = -fx; out.dy = -fy;
    out.moving = u > 0.6 && u < 5 ? 1.2 : 0; out.act = 'guard'; out.u = 0;
    const s = (u - 5.35) / 0.8;
    out.jump = s > 0 && s < 1 ? Math.sin(s * Math.PI) * 0.4 : 0;
  }
  if (u >= 6.4) {                                 // after the shot: the other one walks back to the top
    const nTop: [number, number] = [R[0] + (hash(63, n + 1) - 0.5) * 3, R[1] + 6.8];
    const r = ease(Math.min(1, (u - 6.6) / 2.2));
    if (who !== off) {
      out.x = lerp(out.x, nTop[0], r); out.y = lerp(out.y, nTop[1], r);
      out.act = r < 1 ? 'run' : 'idle'; out.moving = r > 0 && r < 1 ? 2.4 : 0; out.jump = 0;
      if (r > 0 && r < 1) { const a = Math.atan2(nTop[0] - out.x, nTop[1] - out.y); out.dx = Math.sin(a); out.dy = Math.cos(a); }
    }
  }
  // the ball
  if (u < 5.6) {                                  // dribbling at the shooter's right hand, then gathered
    const rx = ox + fy * 0.3 + fx * 0.25, ry = oy - fx * 0.3 + fy * 0.25;
    const b = Math.abs(Math.sin(u * Math.PI * 2.0));
    ball.set(rx, HOOP.ground + BALL_R + b * 0.78, -ry);
    if (u > 5.0) {
      const g = Math.min(1, (u - 5.0) / 0.6);
      ball.set(lerp(rx, ox + fx * 0.2, g), lerp(ball.y, 2.0 + 0.45, g), -lerp(ry, oy + fy * 0.2, g));
    }
  } else {
    const from = new THREE.Vector3(ox + fx * 0.25, 2.45, -(oy + fy * 0.25));
    shotBall(n, from, u - 5.6, ball);
    if (u > 8.3) {                                // the next shooter has picked it up
      const nTop: [number, number] = [R[0] + (hash(63, n + 1) - 0.5) * 3, R[1] + 6.8];
      const g = Math.min(1, (u - 8.3) / 0.7);
      ball.lerp(new THREE.Vector3(nTop[0], 1.0, -nTop[1]), g);
    }
  }
}

// ------------------------------------------------------------------ badminton rally
const HIT = 1.35;            // seconds between strokes
const RALLY = 18;            // a rally (and the pause after it) every 18 s

/** Where stroke k of rally r is struck (player side, position, height). */
function stroke(r: number, k: number) {
  const side = (r + k) % 2;                      // 0: north half (y < net), 1: south half
  const sgn = side === 0 ? -1 : 1;
  const x = BAD.court[0] + (hash(70, r, k) - 0.5) * 4.4;
  const y = BAD.netY + sgn * (1.6 + hash(71, r, k) * 4.4);
  const h = hash(72, r, k) < 0.7 ? 2.1 + hash(73, r, k) * 0.5 : 0.9;
  return { side, x, y, h };
}

export function badminton(T: number, who: number, out: Play, shuttle: THREE.Object3D) {
  const r = Math.floor(T / RALLY), u = T - r * RALLY;
  const n = 6 + Math.floor(hash(74, r) * 6);     // strokes this rally; the next one is missed
  const k = Math.min(n, Math.floor(u / HIT));
  const sgn = who === 0 ? -1 : 1;
  const base: [number, number] = [BAD.court[0], BAD.netY + sgn * 3.6];
  // where am I going: my next stroke of this rally (or back to base when there is none)
  let target = base, tHit = Infinity, prevT = -Infinity;
  for (let j = 0; j <= n; j++) {
    const s = stroke(r, j);
    if (s.side !== who) continue;
    const tj = j * HIT;
    if (tj >= u - 0.25 && j < n) { target = [s.x + 0.35 * -sgn * 0 + 0.3, s.y + sgn * 0.45]; tHit = tj; break; }
    prevT = tj;
  }
  // move: from the last stroke towards the next one, at a quick shuffle
  const span = Math.max(0.4, tHit - Math.max(prevT, tHit - 2 * HIT));
  const f = tHit === Infinity ? 1 : ease(Math.min(1, Math.max(0, 1 - (tHit - u) / span)));
  const from = prevT > -Infinity ? (() => { const j = Math.round(prevT / HIT); const s = stroke(r, j); return [s.x + 0.3, s.y + sgn * 0.45]; })() : base;
  out.x = lerp(from[0], target[0], f); out.y = lerp(from[1], target[1], f);
  out.dx = 0; out.dy = -sgn;                     // facing the net
  out.moving = f > 0.05 && f < 0.95 ? 2.0 : 0; out.jump = 0;
  const dt = u - tHit;
  out.act = tHit !== Infinity && dt > -0.35 && dt < 0.25 ? 'swing' : 'ready';
  out.u = Math.min(1, Math.max(0, (dt + 0.35) / 0.6));
  if (u > n * HIT + 1.6) { out.act = 'idle'; out.moving = 0; }
  // the shuttle: from stroke k to stroke k+1 (fast, then hanging and dropping), last one to the floor
  if (who !== 0) return;
  const a = stroke(r, Math.min(k, n)), b = stroke(r, Math.min(k, n) + 1);
  const s = Math.min(1, (u - Math.min(k, n) * HIT) / HIT);
  const missed = k >= n;
  const p0 = new THREE.Vector3(a.x, BAD.ground + a.h, -a.y);
  const p1 = new THREE.Vector3(b.x, BAD.ground + (missed ? 0.02 : b.h), -b.y);
  const fx = (1 - Math.exp(-2.4 * s)) / (1 - Math.exp(-2.4));
  const apex = 1.2 + hash(75, r, k) * 2.2;
  const pos = new THREE.Vector3().lerpVectors(p0, p1, fx);
  pos.y = lerp(p0.y, p1.y, s) + apex * 4 * fx * (1 - fx) * (1 - s * 0.3);
  if (missed && s >= 1) pos.set(p1.x, BAD.ground + 0.03, p1.z);
  // point the cork along the flight
  const s2 = Math.min(1, s + 0.02);
  const fx2 = (1 - Math.exp(-2.4 * s2)) / (1 - Math.exp(-2.4));
  const nxt = new THREE.Vector3().lerpVectors(p0, p1, fx2);
  nxt.y = lerp(p0.y, p1.y, s2) + apex * 4 * fx2 * (1 - fx2) * (1 - s2 * 0.3);
  shuttle.position.copy(pos);
  const dir = nxt.sub(pos);
  if (dir.lengthSq() > 1e-8 && !(missed && s >= 1)) shuttle.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.normalize());
  else shuttle.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);
  shuttle.visible = u < n * HIT + 4;
}

// ------------------------------------------------------------------ table tennis rally
const PHIT = 0.85;           // seconds between strokes
const PRALLY = 14;           // a rally (and the pause after it) every 14 s

/** Stroke k of rally r: which end hits it (0: -x end), where the bat meets the ball (Blender x, y, three y). */
function pstroke(r: number, k: number) {
  const side = (r + k) % 2, sgn = side === 0 ? -1 : 1;
  const [cx, cy] = PONG.table;
  return { side, sgn, x: cx + sgn * (PONG.halfL + 0.25 + hash(80, r, k) * 0.35), y: cy + (hash(81, r, k) - 0.5) * 1.1,
    h: PONG.top + 0.18 + hash(82, r, k) * 0.15 };
}
/** Where stroke k bounces on the other half. */
function pbounce(r: number, k: number, sgnHitter: number) {
  const [cx, cy] = PONG.table;
  return { x: cx - sgnHitter * (0.35 + hash(83, r, k) * 0.85), y: cy + (hash(84, r, k) - 0.5) * 1.2 };
}

export function pingpong(T: number, who: number, out: Play, ball: THREE.Object3D) {
  const r = Math.floor(T / PRALLY), u = T - r * PRALLY;
  const n = 5 + Math.floor(hash(85, r) * 8);     // strokes this rally; the next one is missed
  const k = Math.min(n, Math.floor(u / PHIT));
  const sgn = who === 0 ? -1 : 1;
  const [cx, cy] = PONG.table;
  // where to stand for a stroke: behind and to the left of where the bat meets the ball (facing the net)
  const stand = (s: { x: number; y: number }): [number, number] => [s.x + sgn * 0.45, s.y - sgn * 0.3];
  const base: [number, number] = [cx + sgn * (PONG.halfL + 0.7), cy];
  let target = base, tHit = Infinity, prevT = -Infinity;
  for (let j = 0; j <= n; j++) {
    const s = pstroke(r, j);
    if (s.side !== who) continue;
    const tj = j * PHIT;
    if (tj >= u - 0.2 && j < n) { target = stand(s); tHit = tj; break; }
    prevT = tj;
  }
  const span = Math.max(0.35, tHit - Math.max(prevT, tHit - 2 * PHIT));
  const f = tHit === Infinity ? 1 : ease(Math.min(1, Math.max(0, 1 - (tHit - u) / span)));
  const from = prevT > -Infinity ? stand(pstroke(r, Math.round(prevT / PHIT))) : base;
  out.x = lerp(from[0], target[0], f); out.y = lerp(from[1], target[1], f);
  out.dx = -sgn; out.dy = 0;                     // facing the net
  out.moving = f > 0.05 && f < 0.95 ? 1.6 : 0; out.jump = 0;
  const dt = u - tHit;
  out.act = tHit !== Infinity && dt > -0.3 && dt < 0.25 ? 'drive' : 'pready';
  out.u = Math.min(1, Math.max(0, (dt + 0.3) / 0.55));
  if (u > n * PHIT + 1.5) { out.act = 'idle'; out.moving = 0; }
  if (who !== 0) return;
  // the ball: bat → bounce on the other half → the other bat; the last one bounces past him to the floor
  const a = pstroke(r, k), b = pbounce(r, k, a.sgn), c = pstroke(r, k + 1);
  const tb = 0.45 * PHIT, top = PONG.top + PONG_R;
  const v = u - k * PHIT;
  const p = new THREE.Vector3();
  if (v < tb) {
    const t = v / tb;
    const tn = Math.abs(a.x - cx) / Math.abs(a.x - b.x);          // where it crosses the net
    const yn = lerp(a.h, top, tn);
    const arc = Math.max(0.16, (PONG.netTop + 0.05 - yn) / (4 * tn * (1 - tn)));
    p.set(lerp(a.x, b.x, t), lerp(a.h, top, t) + arc * 4 * t * (1 - t), -lerp(a.y, b.y, t));
  } else if (k < n) {
    const t = Math.min(1, (v - tb) / (PHIT - tb));
    p.set(lerp(b.x, c.x, t), lerp(top, c.h, t) + 0.14 * 4 * t * (1 - t), -lerp(b.y, c.y, t));
  } else {                                         // missed: on past the end and down to the paving
    const fall = top - PONG.ground - PONG_R;
    const wg = (1.6 + Math.sqrt(1.6 * 1.6 + 19.6 * fall)) / 9.8;  // time to the paving
    const w = Math.min(v - tb, wg);
    const dir = (b.y - a.y) / (b.x - a.x);
    const dx = -a.sgn * 3.6 * w;                  // fast enough to be off the end before it drops
    p.set(b.x + dx, top + 1.6 * w - 4.9 * w * w, -(b.y + dir * dx));
  }
  ball.position.copy(p);
  ball.visible = u < n * PHIT + 3;
}
