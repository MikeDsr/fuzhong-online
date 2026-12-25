import * as THREE from 'three';
import { buildAvatar, disposeAvatar, fuse, type Avatar } from '../avatar';
import { gait, newJoints, strideRate, type Joints } from '../gait';
import type { Frame } from '../input';
import type { Player } from '../player';
import { PONG, PONG_R, makePaddle, makePongBall } from '../npc/games';
import type { Crowd } from '../npc/crowd';
import { applyPose, blob, Hud, type MeetHooks, wrap } from './common';

/**
 * Table tennis against an NPC (owner: like badminton, simple and fun). Walk up to the pair at the middle
 * table behind the north fence and press E. The ball flies a true arc and bounces off the table; the
 * whole flight runs at TS of real speed so it can be followed. Let it bounce on your half, then swing
 * (left mouse / space / 挥拍) as it comes past the sweet spot in front of you, a little to the right: the
 * nearer, the better the return (lower over the net, deeper, wider of him). Where the camera looks picks
 * the side. Into the net, off the table, or two bounces on your half: a point. First to 7.
 * Three.js frame here: the table runs along x, net across at x = CX; you at the +x end, he at the -x end.
 */
const G = 9.81;
const TS = 0.62;                       // the ball (and his timing) at 62 % of real speed
const GROUND = PONG.ground, TOP = PONG.top, NET_TOP = PONG.netTop;
const CX = PONG.table[0], CZ = -PONG.table[1], HALF_L = PONG.halfL, HALF_W = PONG.halfW;
const R = PONG_R;
const REACH = 0.6;                     // how far from the sweet spot a swing still meets the ball
const SWEET_F = 0.42, SWEET_R = 0.32, SWEET_H = 1.0;
const TO_WIN = 7;
const TRAIL = 12;
const LOOK = 3;                        // the ball is drawn 3 times its size (it is only 4 cm)

type Phase = 'serve' | 'rally' | 'point' | 'end';

function dot() {
  const c = document.createElement('canvas');
  c.width = c.height = 32;
  const x = c.getContext('2d')!;
  const g = x.createRadialGradient(16, 16, 2, 16, 16, 16);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 32, 32);
  return new THREE.CanvasTexture(c);
}

interface Body { a: Avatar; pos: THREE.Vector3; yaw: number; phase: number; idle: number; speed: number; J: Joints; swing: number; bat: THREE.Group }

export class Pong {
  done = false;
  private hud = new Hud();
  private me: Body; private him: Body;
  private ball: THREE.Mesh;
  private bp = new THREE.Vector3(); private bv = new THREE.Vector3();
  private phase: Phase = 'serve';
  private t = 0;                       // real seconds in this phase
  private st = 0;                      // ball seconds since the last stroke
  private score = [0, 0];
  private lastHit: 0 | 1 = 1;
  private bounces = [0, 0];            // bounces on each half since the last stroke (0: yours)
  private cool = 0;
  private quality = 0.5;
  private npcTarget = new THREE.Vector3();
  private npcWillMiss = false;
  private npcHitAt = -1;
  private marker: THREE.Mesh;
  private shadow: THREE.Mesh;
  private trail: THREE.Points;
  private trailPts: THREE.Vector3[] = [];
  private halo: THREE.Sprite;
  private feet = [blob(0.95), blob(0.95)];
  private camPitch = -0.45;
  private back: THREE.Vector3;
  private wasFire = false;

  constructor(private scene: THREE.Scene, private camera: THREE.PerspectiveCamera, private player: Player, private crowd: Crowd,
    private meetHooks?: MeetHooks) {
    this.back = player.pos.clone();
    crowd.paused.pong = true;
    const npc = crowd.figs.find((f) => f.p.fixed === 'pong' && f.p.slot === 0)!.p;
    const a = fuse(buildAvatar({ gender: npc.gender, hair: npc.hair, hairColor: npc.hairColor }, true));
    scene.add(a.group);
    const mk = (av: Avatar): Body => {
      const bat = makePaddle();
      bat.position.set(0, -0.32, -0.02);           // in the hand (as the badminton racket)
      bat.rotation.x = Math.PI;
      av.elbowR.add(bat);
      return { a: av, pos: new THREE.Vector3(), yaw: 0, phase: 0, idle: 0, speed: 0, J: newJoints(), swing: -1, bat };
    };
    this.me = mk(player.avatar);
    this.him = mk(a);
    player.avatar.group.visible = true;
    this.ball = makePongBall();
    this.ball.scale.setScalar(LOOK);
    this.marker = new THREE.Mesh(new THREE.RingGeometry(0.24, 0.31, 28).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.7, depthWrite: false }));
    this.shadow = new THREE.Mesh(new THREE.CircleGeometry(0.035, 14).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.45, depthWrite: false }));
    this.shadow.renderOrder = 2;
    this.trail = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(TRAIL * 3), 3))
      .setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(TRAIL * 3).map((_, i) => 1 - Math.floor(i / 3) / TRAIL), 3)),
      new THREE.PointsMaterial({ size: 0.06, map: dot(), vertexColors: true, transparent: true, opacity: 0.9, depthWrite: false, alphaTest: 0.05 }));
    this.trail.frustumCulled = false;
    this.halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot(), color: 0xffc83a, transparent: true, opacity: 0.8, depthWrite: false }));
    this.halo.scale.setScalar(0.24);
    scene.add(this.ball, this.marker, this.shadow, this.trail, this.halo, ...this.feet);
    this.hud.onAgain = () => this.again();
    this.hud.onLeave = () => this.leave();
    this.hud.show(true);
    this.hud.fireLabel('挥拍');
    if (this.meetHooks) this.hud.meet(this.meetHooks);
    this.hud.aim(false);
    this.restart();
  }

  /** E / the button on the end card: in a meet the next event, otherwise another game. */
  private again() {
    if (this.meetHooks) this.meetHooks.onDone([this.score[0], this.score[1]]);
    else this.restart();
  }

  private restart() {
    this.score = [0, 0];
    this.hud.end(null);
    this.player.yaw = Math.PI / 2; this.camPitch = -0.45;  // facing the table once, at the start; then yours
    this.serve();
  }

  /** Two serves each, he starts. */
  private get server(): 0 | 1 { return Math.floor((this.score[0] + this.score[1]) / 2) % 2 === 0 ? 1 : 0; }

  private serve() {
    this.phase = 'serve'; this.t = 0; this.st = 0; this.cool = 0;
    this.bounces = [0, 0];
    this.me.pos.set(CX + HALF_L + 0.75, GROUND, CZ + 0.1);
    this.him.pos.set(CX - HALF_L - 0.75, GROUND, CZ - 0.1);
    this.me.yaw = Math.PI / 2;             // facing -x: the net (forward is (-sin yaw, -cos yaw))
    this.him.yaw = -Math.PI / 2;
    this.hud.score(`你 ${this.score[0]} : ${this.score[1]} NPC`);
    this.hud.status(this.server === 0 ? '你发球：按左键（挥拍）' : '他发球');
    this.hud.hint('站到黄圈上 · 球在你这边台面弹起后、来到身前时按左键 / 空格（挥拍）· 越接近最佳击球点回球越好 · 镜头朝向决定回球方向 · Q 离开');
    this.ball.visible = true;
  }

  update(dt: number, f: Frame) {
    this.hud.tick();
    this.t += dt;
    if (f.quit && (!this.meetHooks || this.hud.confirmQuit())) { this.leave(); return; }
    if (this.phase === 'end' && f.use) { this.again(); return; }
    const sens = 0.0023 * this.player.sens;
    this.player.yaw -= f.lookDX * sens;
    // the camera is yours alone (owner): no automatic turning or tilting
    this.camPitch = THREE.MathUtils.clamp(this.camPitch - f.lookDY * sens, -0.6, 0.7);
    const me = this.me;
    if (this.phase !== 'end') {
      let mx = f.moveX, mz = f.moveY;
      const len = Math.hypot(mx, mz);
      if (len > 1) { mx /= len; mz /= len; }
      const v = f.run ? 3.6 : 2.8;
      const sy = Math.sin(this.player.yaw), cy = Math.cos(this.player.yaw);
      me.pos.x += (mx * cy - mz * sy) * v * dt;
      me.pos.z += (-mx * sy - mz * cy) * v * dt;
      me.speed = v * Math.min(1, len);
      // your end of the table, on the platform (not into the table, not onto the next one)
      me.pos.x = THREE.MathUtils.clamp(me.pos.x, CX + HALF_L + 0.25, CX + HALF_L + 2.3);
      me.pos.z = THREE.MathUtils.clamp(me.pos.z, CZ - 1.3, CZ + 1.65);
      me.yaw = this.player.yaw;
    }
    const swingNow = (f.fire && !this.wasFire) || f.jump;
    this.wasFire = f.fire;
    this.cool -= dt;
    if (swingNow && this.cool <= 0 && this.phase !== 'end' && this.phase !== 'point') { me.swing = 0.35; this.cool = 0.35; this.trySwing(); }
    if (this.phase === 'serve') {
      const s = this.server === 0 ? me : this.him;
      this.sweet(s, this.bp);
      this.bp.y = TOP + 0.32;
      this.bv.set(0, 0, 0);
      if (this.server === 1 && this.t > 1.3) { this.him.swing = 0.35; this.hit(1, 0.6); }
    } else if (this.phase === 'rally') {
      this.fly(dt, true);
      this.npcPlay(dt);
    } else if (this.phase === 'point') {
      this.fly(dt, false);                 // the dead ball drops and rolls off
      if (this.t > 1.6) this.afterPoint();
    }
    this.pose(dt);
    this.place();
    this.player.pitch = this.camPitch;
    this.follow(dt);
    this.arrow();
  }

  /**
   * The close-up camera: higher than in the other games and further to the right, so you stand at the
   * left of the picture and the table with the ball is in the middle, not behind your back.
   */
  private follow(dt: number) {
    const yaw = this.player.yaw, pitch = this.camPitch, cp = Math.cos(pitch);
    const dir = new THREE.Vector3(-Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp);
    const want = this.me.pos.clone().add(new THREE.Vector3(0, 1.5, 0)).addScaledVector(dir, -2.4)
      .add(new THREE.Vector3(Math.cos(yaw) * 0.8, 0.35, -Math.sin(yaw) * 0.8));
    const cam = this.camera;
    cam.position.lerp(want, Math.min(1, dt * 12));
    if (cam.position.distanceTo(want) > 3) cam.position.copy(want);
    cam.lookAt(cam.position.clone().add(dir));
  }

  /** An arrow at the edge of the screen towards the ball when it is out of sight. */
  private arrow() {
    const el = document.getElementById('mg-arrow')!;
    const v = this.bp.clone().project(this.camera);
    const behind = v.z > 1;
    const off = behind || Math.abs(v.x) > 0.92 || Math.abs(v.y) > 0.88;
    el.classList.toggle('hidden', !off || this.phase === 'end');
    if (!off) return;
    let x = v.x, y = v.y;
    if (behind) { x = -x; y = -y; }
    const a = Math.atan2(y, x), k = 0.85 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a)));
    const px = (Math.cos(a) * k * 0.5 + 0.5) * innerWidth, py = (-Math.sin(a) * k * 0.5 + 0.5) * innerHeight;
    el.style.transform = `translate(${px}px, ${py}px) rotate(${-a}rad)`;
  }

  // ------------------------------------------------------------------ strokes
  /** Where the bat meets the ball best: in front, a little to the right, above the table. */
  private sweet(b: Body, out = new THREE.Vector3()) {
    const fx = -Math.sin(b.yaw), fz = -Math.cos(b.yaw), rx = Math.cos(b.yaw), rz = -Math.sin(b.yaw);
    return out.set(b.pos.x + fx * SWEET_F + rx * SWEET_R, GROUND + SWEET_H, b.pos.z + fz * SWEET_F + rz * SWEET_R);
  }

  private trySwing() {
    if (this.phase === 'serve') { if (this.server === 0) this.hit(0, 0.7); return; }
    if (this.phase !== 'rally' || this.lastHit === 0) return;
    if (this.bounces[0] === 0) { this.hud.flash('等球在你这边弹起再打', 800); return; }
    const s = this.sweet(this.me);
    const d = Math.hypot(s.x - this.bp.x, s.z - this.bp.z, (s.y - this.bp.y) * 0.6);
    if (d > REACH) { this.hud.flash('挥空', 700); return; }
    const q = 1 - d / REACH;
    this.hud.flash(q > 0.75 ? '完美！' : q > 0.45 ? '不错' : '勉强', 700);
    this.hit(0, q);
  }

  /**
   * Strike: pick a spot on the other half (deeper and wider the better the stroke) and the lowest arc
   * that still clears the net by `clear`; a negative clearance puts it into the net.
   */
  private hit(who: 0 | 1, q: number) {
    this.quality = q;
    this.lastHit = who;
    this.phase = 'rally'; this.st = 0;
    this.bounces = [0, 0];
    const dir = who === 0 ? -1 : 1;                       // -x: towards his end
    let depth: number, tz: number, clear: number;
    if (who === 0) {
      depth = 0.3 + q * 0.85 + Math.random() * 0.1;
      const aim = wrap(this.player.yaw - Math.PI / 2);   // 0 = straight down the table
      tz = CZ + THREE.MathUtils.clamp(Math.tan(aim) * 1.6, -HALF_W + 0.12, HALF_W - 0.12);
      tz = THREE.MathUtils.lerp(this.him.pos.z, tz, 0.4 + 0.6 * q);
      clear = 0.03 + (1 - q) * 0.25;
      // a poor stroke sometimes goes into the net or off the end
      if (q < 0.3 && Math.random() < 0.45) { if (Math.random() < 0.5) clear = -0.1; else depth = HALF_L + 0.35; }
    } else {
      depth = 0.35 + Math.random() * 0.85;
      tz = CZ + (Math.random() - 0.5) * (HALF_W * 2 - 0.3);
      clear = 0.05 + Math.random() * 0.2;
      if (Math.random() < 0.05) clear = -0.1;             // he is not perfect either
    }
    tz = THREE.MathUtils.clamp(tz, CZ - HALF_W + 0.08, CZ + HALF_W - 0.08);
    const from = this.bp.clone();
    const to = new THREE.Vector3(CX + dir * depth, TOP + R, tz);
    this.bv.copy(this.solve(from, to, clear));
    if (who === 1) this.hud.status('');
    else this.planNpc();
  }

  /** Launch velocity from `from` to `to` on the lowest arc that passes the net `clear` above the tape. */
  private solve(from: THREE.Vector3, to: THREE.Vector3, clear: number) {
    const s = THREE.MathUtils.clamp((CX - from.x) / (to.x - from.x), 0.05, 0.95);
    const want = NET_TOP + R + clear;
    let T = 0.25;
    for (; T < 1.6; T += 0.005) {
      const vy = (to.y - from.y) / T + G * T / 2, tn = s * T;
      if (from.y + vy * tn - G * tn * tn / 2 >= want) break;
    }
    return new THREE.Vector3((to.x - from.x) / T, (to.y - from.y) / T + G * T / 2, (to.z - from.z) / T);
  }

  /** Where will my stroke reach his bat (after one bounce on his half), and will he get there? */
  private planNpc() {
    const p = this.bp.clone(), v = this.bv.clone();
    const h = 1 / 240;
    let bounced = false, tHit = -1;
    for (let i = 0; i < 900; i++) {
      const px = p.x;
      v.y -= G * h;
      p.addScaledVector(v, h);
      if ((px - CX) * (p.x - CX) < 0 && Math.abs(p.z - CZ) < PONG.netHalf && p.y < NET_TOP + R) break;   // net
      if (v.y < 0 && p.y - R <= TOP && Math.abs(p.x - CX) <= HALF_L && Math.abs(p.z - CZ) <= HALF_W) {
        if (p.x > CX || bounced) break;
        bounced = true; p.y = TOP + R; v.y = -v.y * 0.86; v.x *= 0.98; v.z *= 0.98;
        continue;
      }
      if (p.y - R <= GROUND) break;
      if (bounced && ((v.y < 0 && p.y < TOP + 0.3) || p.x < CX - HALF_L - 0.35)) { tHit = (i + 1) * h; break; }
    }
    this.npcHitAt = tHit;
    // stand so that the ball meets his sweet spot (he faces +x: forward +x, right +z)
    this.npcTarget.set(p.x - SWEET_F, GROUND, p.z - SWEET_R);
    this.npcTarget.x = THREE.MathUtils.clamp(this.npcTarget.x, CX - HALF_L - 2.3, CX - HALF_L - 0.25);
    this.npcTarget.z = THREE.MathUtils.clamp(this.npcTarget.z, CZ - 1.3, CZ + 1.65);
    const run = this.him.pos.distanceTo(this.npcTarget);
    const late = tHit < 0 || run / 3.6 > tHit / TS;
    // the better your stroke, the likelier he misses (a long run makes it harder)
    this.npcWillMiss = late || Math.random() < 0.03 + 0.38 * this.quality * this.quality + Math.min(0.15, run * 0.04);
  }

  private npcPlay(dt: number) {
    const him = this.him;
    if (this.lastHit === 0) {
      const to = this.npcWillMiss ? him.pos.clone().lerp(this.npcTarget, 0.7) : this.npcTarget;
      const d = to.clone().sub(him.pos).setY(0);
      const L = d.length(), step = Math.min(L, 3.6 * dt);
      if (L > 1e-3) him.pos.addScaledVector(d, step / L);
      him.speed = L > 0.08 ? 3.0 : 0;
      if (!this.npcWillMiss && this.npcHitAt >= 0) {
        // the swing starts a moment before the bat meets the ball
        if (him.swing < 0 && this.st >= this.npcHitAt - 0.16 * TS) him.swing = 0.2;
        if (this.st >= this.npcHitAt && this.bounces[1] === 1) this.hit(1, 0.5 + Math.random() * 0.4);
      }
    } else {
      const home = new THREE.Vector3(CX - HALF_L - 0.75, GROUND, CZ);
      const d = home.sub(him.pos).setY(0), L = d.length();
      if (L > 0.05) him.pos.addScaledVector(d, Math.min(L, 2.0 * dt) / L);
      him.speed = L > 0.15 ? 1.8 : 0;
    }
  }

  // ------------------------------------------------------------------ the ball
  /** Flight and bounces; with `rules`, also who wins the point. */
  private fly(dt: number, rules: boolean) {
    const n = 6, h = dt * TS / n;
    for (let i = 0; i < n; i++) {
      if (rules) this.st += h;
      const px = this.bp.x;
      this.bv.y -= G * h;
      this.bp.addScaledVector(this.bv, h);
      // the net
      if ((px - CX) * (this.bp.x - CX) < 0 && Math.abs(this.bp.z - CZ) < PONG.netHalf && this.bp.y < NET_TOP + R && this.bp.y > TOP) {
        this.bp.x = CX + Math.sign(px - CX) * (R + 0.01);
        this.bv.set(-this.bv.x * 0.15, 0, this.bv.z * 0.3);
        if (rules) return this.point(this.lastHit === 0 ? 1 : 0, '下网');
      }
      // the table top
      if (this.bv.y < 0 && this.bp.y - R <= TOP && this.bp.y - R > TOP - 0.06 && Math.abs(this.bp.x - CX) <= HALF_L && Math.abs(this.bp.z - CZ) <= HALF_W) {
        this.bp.y = TOP + R; this.bv.y = -this.bv.y * 0.86; this.bv.x *= 0.98; this.bv.z *= 0.98;
        if (!rules) continue;
        const side = this.bp.x > CX ? 0 : 1;
        if (side === this.lastHit) return this.point(side === 0 ? 1 : 0, '没过网');
        if (++this.bounces[side] === 2) return this.point(this.lastHit, side === 0 ? '没接到' : '他没接到！');
        continue;
      }
      // the paving
      if (this.bp.y - R <= GROUND) {
        this.bp.y = GROUND + R;
        this.bv.y = Math.abs(this.bv.y) * 0.5; this.bv.x *= 0.7; this.bv.z *= 0.7;
        if (!rules) continue;
        const recv = this.lastHit === 0 ? 1 : 0;
        if (this.bounces[recv] === 0) return this.point(recv, '出界');
        return this.point(this.lastHit, recv === 0 ? '没接到' : '他没接到！');
      }
    }
  }

  private point(winner: 0 | 1, why: string) {
    this.score[winner]++;
    this.phase = 'point'; this.t = 0;
    this.hud.flash(winner === 0 ? `得分！${why}` : `失分 · ${why}`);
    this.hud.score(`你 ${this.score[0]} : ${this.score[1]} NPC`);
  }

  private afterPoint() {
    if (this.score[0] >= TO_WIN || this.score[1] >= TO_WIN) {
      this.phase = 'end';
      const [a, b] = this.score;
      this.hud.end(`${a > b ? '你赢了！' : '他赢了，再来！'}<br><span style="font-size:30px">${a} : ${b}</span>${this.meetHooks ? this.meetHooks.note([a, b]) : ''}`);
      return;
    }
    this.serve();
  }

  // ------------------------------------------------------------------ looks
  private pose(dt: number) {
    const k = Math.min(1, dt * 16);
    for (const b of [this.me, this.him]) {
      b.phase += dt * strideRate(b.speed);
      b.idle += dt;
      const J = gait(b.phase, b.speed, b.idle, b.J);
      // ready: bat in front at waist height, knees bent, leaning in; stroke: back low, then up and through
      J.shR = 0.55; J.elR = 1.35; J.shL = 0.45; J.elL = 0.9;
      if (b.swing >= 0) {
        b.swing += dt / 0.5;
        const u = b.swing;
        J.shR = u < 0.35 ? 0.55 - u / 0.35 * 0.8 : -0.25 + (u - 0.35) / 0.65 * 1.75;
        J.elR = u < 0.35 ? 1.35 - u / 0.35 * 0.45 : 0.9 + (u - 0.35) / 0.65 * 0.8;
        if (u >= 1) b.swing = -1;
      }
      J.kneeL -= 0.3; J.kneeR -= 0.3; J.hipL += 0.25; J.hipR += 0.25; J.lean += 0.12;
      applyPose(b.a, J, k, b.yaw, b.pos, 0);
      this.feet[b === this.me ? 0 : 1].position.set(b.pos.x, GROUND + 0.012, b.pos.z);
    }
  }

  private place() {
    this.ball.position.copy(this.bp);
    this.halo.position.copy(this.bp);
    // its shadow: on the table top when above the table, else on the paving
    const over = Math.abs(this.bp.x - CX) <= HALF_L && Math.abs(this.bp.z - CZ) <= HALF_W && this.bp.y > TOP;
    this.shadow.position.set(this.bp.x, (over ? TOP : GROUND) + 0.006, this.bp.z);
    if (this.phase === 'rally') this.trailPts.unshift(this.bp.clone()); else this.trailPts.length = 0;
    if (this.trailPts.length > TRAIL) this.trailPts.length = TRAIL;
    const tp = this.trail.geometry.getAttribute('position') as THREE.BufferAttribute;
    for (let i = 0; i < TRAIL; i++) {
      const q = this.trailPts[Math.min(i, this.trailPts.length - 1)] ?? this.bp;
      tp.setXYZ(i, q.x, q.y, q.z);
    }
    tp.needsUpdate = true;
    this.trail.visible = this.trailPts.length > 1;
    // where to stand for his ball: after its bounce on your half, where it comes down to bat height
    let show = false;
    if (this.phase === 'rally' && this.lastHit === 1) {
      const p = this.bp.clone(), v = this.bv.clone();
      const h = 1 / 120;
      let bounced = this.bounces[0] > 0;
      for (let i = 0; i < 400; i++) {
        v.y -= G * h;
        p.addScaledVector(v, h);
        if (v.y < 0 && p.y - R <= TOP && Math.abs(p.x - CX) <= HALF_L && Math.abs(p.z - CZ) <= HALF_W) {
          if (bounced || p.x < CX) break;
          bounced = true; p.y = TOP + R; v.y = -v.y * 0.86; v.x *= 0.98; v.z *= 0.98;
          continue;
        }
        if (p.y - R <= GROUND) break;
        if (bounced && ((v.y < 0 && p.y < GROUND + SWEET_H + 0.05) || p.x > CX + HALF_L + 0.6)) { show = true; break; }
      }
      if (show) {
        const y = this.me.yaw;
        const fx = -Math.sin(y), fz = -Math.cos(y), rx = Math.cos(y), rz = -Math.sin(y);
        this.marker.position.set(p.x - fx * SWEET_F - rx * SWEET_R, GROUND + 0.015, p.z - fz * SWEET_F - rz * SWEET_R);
      }
    }
    this.marker.visible = show;
  }

  get playerPos() { return this.me.pos; }

  leave() {
    if (this.done) return;
    this.done = true;
    this.hud.show(false);
    this.crowd.paused.pong = false;
    this.me.a.elbowR.remove(this.me.bat);
    this.scene.remove(this.him.a.group, this.ball, this.marker, this.shadow, this.trail, this.halo, ...this.feet);
    document.getElementById('mg-arrow')!.classList.add('hidden');
    disposeAvatar(this.him.a);
    this.player.pos.copy(this.back);
    this.player.vel.set(0, 0, 0);
  }
}
