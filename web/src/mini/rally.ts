import * as THREE from 'three';
import { buildAvatar, disposeAvatar, fuse, type Avatar } from '../avatar';
import { gait, newJoints, strideRate, type Joints } from '../gait';
import type { Frame } from '../input';
import type { Player } from '../player';
import { BAD, makeRacket } from '../npc/games';
import type { Crowd } from '../npc/crowd';
import { applyPose, blob, followCamera, Hud, type MeetHooks, separate, wrap } from './common';

/**
 * Badminton against an NPC (owner): walk up to the pair on the court by the volleyball courts and press
 * E. The shuttle flies with real drag (fast off the racket, then it hangs and drops). Get under it and
 * swing (left mouse / space / 挥拍) as it comes into reach: the nearer it is to the sweet spot above your
 * racket shoulder when you swing, the better the return (deeper, flatter, wider of him). He chases each
 * shot and returns it; the better yours, the likelier he misses. Out, into the net, or down on your side:
 * a point. First to 7.
 * Three.js frame here; the court: net across x at z = -187, you on the south half (z < -187).
 */
const G = 9.81, DRAG = 0.22;          // terminal speed about 6.7 m/s
const GROUND = BAD.ground;
const CX = BAD.court[0], NET_Z = -BAD.netY, HALF_W = BAD.w / 2, HALF_L = BAD.l / 2;
const NET_TOP = GROUND + BAD.netTop;
const TO_WIN = 7;
const TRAIL = 14;

type Phase = 'serve' | 'rally' | 'point' | 'end';

/** A soft round dot for the trail. */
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

interface Body { a: Avatar; pos: THREE.Vector3; yaw: number; phase: number; idle: number; speed: number; J: Joints; swing: number; racket: THREE.Group }

export class Rally {
  done = false;
  private hud = new Hud();
  private me: Body; private him: Body;
  private shuttle: THREE.Object3D;
  private sp = new THREE.Vector3(); private sv = new THREE.Vector3();
  private phase: Phase = 'serve';
  private t = 0;
  private score = [0, 0];
  private lastHit: 0 | 1 = 1;          // who hit it last (0 you, 1 him)
  private cool = 0;
  private npcTarget = new THREE.Vector3();
  private npcWillMiss = false;
  private npcHitAt = -1;
  private quality = 0.5;
  private server: 0 | 1 = 1;
  private marker: THREE.Mesh;
  private trail: THREE.Points;
  private drop: THREE.Mesh;
  private halo: THREE.Sprite;
  private feet = [blob(0.95), blob(0.95)];   // shadows under you and him
  private trailPts: THREE.Vector3[] = [];
  private camPitch = 0.1;
  private shadow: THREE.Mesh;
  private back: THREE.Vector3;
  private wasFire = false;

  constructor(private scene: THREE.Scene, private camera: THREE.PerspectiveCamera, private player: Player, private crowd: Crowd,
    private meetHooks?: MeetHooks) {
    this.back = player.pos.clone();
    crowd.paused.shuttle = true;
    this.shuttle = crowd.shuttle;
    this.shuttle.visible = true;
    const npc = crowd.figs.find((f) => f.p.fixed === 'shuttle' && f.p.slot === 0)!.p;
    const a = fuse(buildAvatar({ gender: npc.gender, hair: npc.hair, hairColor: npc.hairColor }, true));
    scene.add(a.group);
    const mk = (av: Avatar, color: number): Body => {
      const racket = makeRacket(color);
      racket.position.set(0, -0.32, -0.02);             // in the hand (elbow pivot: -0.3, hand -0.63)
      racket.rotation.x = Math.PI;
      av.elbowR.add(racket);
      return { a: av, pos: new THREE.Vector3(), yaw: 0, phase: 0, idle: 0, speed: 0, J: newJoints(), swing: -1, racket };
    };
    this.me = mk(player.avatar, 0x2f8a5a);
    this.him = mk(a, 0xc23b3b);
    player.avatar.group.visible = true;
    this.marker = new THREE.Mesh(new THREE.RingGeometry(0.28, 0.36, 28).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0xffe08a, transparent: true, opacity: 0.7, depthWrite: false }));
    this.shadow = new THREE.Mesh(new THREE.CircleGeometry(0.13, 16).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.4, depthWrite: false }));
    // owner: hard to see where the shuttle is. It is drawn twice the size with a glow, leaves a short
    // bright trail, has a thin line down to its shadow, and an arrow at the screen edge points to it
    // when it is out of sight (the camera itself never moves on its own: owner)
    this.trail = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(new Float32Array(TRAIL * 3), 3))
      .setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(TRAIL * 3).map((_, i) => 1 - Math.floor(i / 3) / TRAIL), 3)),
      new THREE.PointsMaterial({ size: 0.1, map: dot(), vertexColors: true, transparent: true, opacity: 0.95, depthWrite: false, alphaTest: 0.05 }));
    this.trail.frustumCulled = false;
    this.drop = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 1, 6).translate(0, 0.5, 0),
      new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.35, depthWrite: false }));
    this.halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: dot(), color: 0xffc83a, transparent: true, opacity: 0.85, depthWrite: false }));
    this.halo.scale.setScalar(0.42);            // a warm glow round it: easy to pick out against the sky
    scene.add(this.marker, this.shadow, this.trail, this.drop, this.halo, ...this.feet);
    this.shuttle.scale.setScalar(2.2);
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
    this.server = 1;
    this.hud.end(null);
    this.player.yaw = Math.PI; this.camPitch = 0.05;     // facing the net once, at the start; then yours
    this.serve();
  }

  private serve() {
    this.phase = 'serve'; this.t = 0; this.cool = 0;
    this.me.pos.set(CX + 0.6, GROUND, NET_Z - 3.6);
    this.him.pos.set(CX - 0.6, GROUND, NET_Z + 3.6);
    this.me.yaw = Math.PI;                 // facing +z: the net (forward is (-sin yaw, -cos yaw))
    this.him.yaw = 0;
    this.hud.score(`你 ${this.score[0]} : ${this.score[1]} NPC`);
    this.hud.status(this.server === 0 ? '你发球：按左键（挥拍）' : '他发球');
    this.hud.hint('站到黄圈上 · 球落到身前上方时按左键 / 空格（挥拍）· 越接近最佳击球点回球越好 · Q 离开');
    this.shuttle.visible = true;
  }

  update(dt: number, f: Frame) {
    this.hud.tick();
    this.t += dt;
    if (f.quit && (!this.meetHooks || this.hud.confirmQuit())) { this.leave(); return; }
    if (this.phase === 'end' && f.use) { this.again(); return; }
    const sens = 0.0023 * this.player.sens;
    this.player.yaw -= f.lookDX * sens;
    // the camera is yours alone (owner): no automatic turning or tilting
    this.camPitch = THREE.MathUtils.clamp(this.camPitch - f.lookDY * sens, -0.5, 0.9);
    const me = this.me, him = this.him;
    // you move (your half only)
    if (this.phase !== 'end') {
      let mx = f.moveX, mz = f.moveY;
      const len = Math.hypot(mx, mz);
      if (len > 1) { mx /= len; mz /= len; }
      const v = f.run ? 5.0 : 3.8;
      const sy = Math.sin(this.player.yaw), cy = Math.cos(this.player.yaw);
      me.pos.x += (mx * cy - mz * sy) * v * dt;
      me.pos.z += (-mx * sy - mz * cy) * v * dt;
      me.speed = v * Math.min(1, len);
      me.pos.x = THREE.MathUtils.clamp(me.pos.x, CX - HALF_W - 1, CX + HALF_W + 1);
      me.pos.z = THREE.MathUtils.clamp(me.pos.z, NET_Z - HALF_L - 1.5, NET_Z - 0.4);
      me.yaw = this.player.yaw;
    }
    const swingNow = (f.fire && !this.wasFire) || f.jump;
    this.wasFire = f.fire;
    this.cool -= dt;
    if (swingNow && this.cool <= 0 && this.phase !== 'end' && this.phase !== 'point') { me.swing = 0; this.cool = 0.4; this.trySwing(); }
    if (this.phase === 'serve') {
      // held by the server, until the serve
      const s = this.server === 0 ? me : him;
      this.sp.set(s.pos.x + 0.35, GROUND + 1.0, s.pos.z + (this.server === 0 ? 0.35 : -0.35));
      this.sv.set(0, 0, 0);
      if (this.server === 1 && this.t > 1.4) { him.swing = 0; this.hit(1, 0.6); }
    } else if (this.phase === 'rally') {
      this.fly(dt);
      this.npcPlay(dt);
    } else if (this.phase === 'point') {
      if (this.t > 1.8) this.afterPoint();
    }
    separate(me.pos, him.pos, 0.6);
    this.pose(dt);
    this.place();
    this.player.pitch = this.camPitch;
    followCamera(this.camera, me.pos, this.player.yaw, this.camPitch, 4.6, dt);
    this.arrow();
  }

  /** An arrow at the edge of the screen towards the shuttle when it is out of sight. */
  private arrow() {
    const el = document.getElementById('mg-arrow')!;
    const v = this.sp.clone().project(this.camera);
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
  /** Your swing: is the shuttle within reach of the sweet spot (in front, above the racket shoulder)? */
  private trySwing() {
    const me = this.me;
    if (this.phase === 'serve') { if (this.server === 0) this.hit(0, 0.7); return; }
    if (this.phase !== 'rally' || this.lastHit === 0) return;
    const sweet = this.sweet(me);
    const d = sweet.distanceTo(this.sp);
    if (d > 1.15 || this.sp.y < GROUND + 0.25) { this.hud.flash('挥空', 700); return; }
    const q = 1 - d / 1.15;
    this.hud.flash(q > 0.75 ? '完美！' : q > 0.45 ? '不错' : '勉强', 700);
    this.hit(0, q);
  }

  private sweet(b: Body) {
    const fx = -Math.sin(b.yaw), fz = -Math.cos(b.yaw), rx = Math.cos(b.yaw), rz = -Math.sin(b.yaw);
    return new THREE.Vector3(b.pos.x + rx * 0.35 + fx * 0.35, GROUND + 2.05, b.pos.z + rz * 0.35 + fz * 0.35);
  }

  /**
   * Strike: aim at a spot on the other side, flatter and deeper and further from the other player the
   * better the quality; the launch speed is found by trying (the flight with drag has no neat formula).
   */
  private hit(who: 0 | 1, q: number) {
    this.quality = q;
    this.lastHit = who;
    this.phase = 'rally'; this.t = 0;
    const other = who === 0 ? this.him : this.me;
    const dir = who === 0 ? 1 : -1;                     // +z: towards his side
    // where to: your aim (camera yaw) picks the side; quality decides how deep and how wide of him
    let tx: number;
    if (who === 0) {
      const aim = wrap(this.player.yaw - Math.PI);       // 0 = straight down the court
      tx = CX + THREE.MathUtils.clamp(Math.tan(aim) * 5, -HALF_W + 0.4, HALF_W - 0.4);
      tx = THREE.MathUtils.lerp(other.pos.x, tx, 0.4 + 0.6 * q);
    } else {
      tx = CX + (Math.random() - 0.5) * (HALF_W * 2 - 1);
    }
    const deep = 1.5 + (who === 0 ? q : Math.random()) * (HALF_L - 2.2);
    const tz = NET_Z + dir * deep;
    const target = new THREE.Vector3(THREE.MathUtils.clamp(tx, CX - HALF_W + 0.3, CX + HALF_W - 0.3), GROUND, tz);
    // a poor return sometimes sails long or wide
    if (who === 0 && q < 0.3 && Math.random() < 0.4) target.x += (Math.random() < 0.5 ? -1 : 1) * (HALF_W - 0.1);
    const from = this.sp.clone();
    const flat = who === 0 ? q : 0.3 + Math.random() * 0.5;
    const elev = THREE.MathUtils.degToRad(THREE.MathUtils.lerp(52, 22, flat));
    const v = this.solve(from, target, elev);
    const h = new THREE.Vector3(target.x - from.x, 0, target.z - from.z).normalize();
    this.sv.set(h.x * Math.cos(elev) * v, Math.sin(elev) * v, h.z * Math.cos(elev) * v);
    if (who === 1) this.hud.status('');
    // his reply, decided now: where he will meet it, and whether he will miss
    if (who === 0) this.planNpc();
  }

  /** Launch speed that lands the shuttle at `to` (bisection on the drag flight). */
  private solve(from: THREE.Vector3, to: THREE.Vector3, elev: number) {
    const want = Math.hypot(to.x - from.x, to.z - from.z);
    let lo = 2, hi = 40;
    for (let i = 0; i < 22; i++) {
      const v = (lo + hi) / 2;
      if (this.range(from.y - GROUND, v, elev) < want) lo = v; else hi = v;
    }
    return (lo + hi) / 2;
  }
  private range(h0: number, v: number, elev: number) {
    let x = 0, y = h0, vx = v * Math.cos(elev), vy = v * Math.sin(elev);
    const dt = 1 / 120;
    for (let i = 0; i < 1200 && y > 0; i++) {
      const s = Math.hypot(vx, vy);
      vx -= DRAG * s * vx * dt; vy -= (G + DRAG * s * vy) * dt;
      x += vx * dt; y += vy * dt;
    }
    return x;
  }

  private planNpc() {
    // simulate ahead: where the shuttle comes down to his racket height (or the floor)
    const p = this.sp.clone(), v = this.sv.clone();
    const dt = 1 / 120;
    let tHit = -1;
    for (let i = 0; i < 600; i++) {
      const s = v.length();
      v.x -= DRAG * s * v.x * dt; v.z -= DRAG * s * v.z * dt; v.y -= (G + DRAG * s * v.y) * dt;
      p.addScaledVector(v, dt);
      if (p.z > NET_Z + 0.3 && v.y < 0 && p.y < GROUND + 2.0) { tHit = i * dt; break; }
    }
    this.npcHitAt = tHit;
    this.npcTarget.set(p.x - 0.35, GROUND, p.z + 0.35);
    const run = this.him.pos.distanceTo(this.npcTarget);
    const late = tHit < 0 || run / 4.6 > tHit;
    // the better your shot, the likelier he misses (and a far run makes it harder)
    this.npcWillMiss = late || Math.random() < 0.04 + 0.42 * this.quality * this.quality + Math.min(0.2, run * 0.03);
  }

  private npcPlay(dt: number) {
    const him = this.him;
    if (this.lastHit === 0) {
      // run to where he will meet it (a step short if he is going to miss)
      const to = this.npcWillMiss ? him.pos.clone().lerp(this.npcTarget, 0.75) : this.npcTarget;
      const d = to.clone().sub(him.pos).setY(0);
      const L = d.length(), step = Math.min(L, 4.6 * dt);
      if (L > 1e-3) him.pos.addScaledVector(d, step / L);
      him.speed = L > 0.1 ? 4.0 : 0;
      if (!this.npcWillMiss && this.npcHitAt >= 0 && this.t >= this.npcHitAt) { him.swing = 0; this.hit(1, 0.5 + Math.random() * 0.4); }
    } else {
      // back towards the middle of his half
      const home = new THREE.Vector3(CX, GROUND, NET_Z + 3.4);
      const d = home.sub(him.pos).setY(0), L = d.length();
      if (L > 0.05) him.pos.addScaledVector(d, Math.min(L, 2.5 * dt) / L);
      him.speed = L > 0.2 ? 2.2 : 0;
    }
  }

  // ------------------------------------------------------------------ the shuttle
  private fly(dt: number) {
    const n = 4, h = dt / n;
    for (let i = 0; i < n; i++) {
      const prevZ = this.sp.z;
      const s = this.sv.length();
      this.sv.x -= DRAG * s * this.sv.x * h; this.sv.z -= DRAG * s * this.sv.z * h;
      this.sv.y -= (G + DRAG * s * this.sv.y) * h;
      this.sp.addScaledVector(this.sv, h);
      // the net: crossing its plane below the tape is a fault of the one who hit it
      if ((prevZ - NET_Z) * (this.sp.z - NET_Z) < 0 && this.sp.y < NET_TOP && Math.abs(this.sp.x - CX) < HALF_W + 0.3) {
        this.sp.z = NET_Z - Math.sign(this.sv.z) * 0.03;
        this.sv.set(0, -1, 0);
        return this.point(this.lastHit === 0 ? 1 : 0, '下网');
      }
      if (this.sp.y <= GROUND + 0.03) {
        this.sp.y = GROUND + 0.03;
        const inX = Math.abs(this.sp.x - CX) <= HALF_W, inZ = Math.abs(this.sp.z - NET_Z) <= HALF_L;
        const side = this.sp.z < NET_Z ? 0 : 1;            // whose half it fell in
        if (!(inX && inZ)) return this.point(this.lastHit === 0 ? 1 : 0, '出界');
        return this.point(side === 0 ? 1 : 0, side === 0 ? '没接到' : '他没接到！');
      }
    }
  }

  private point(winner: 0 | 1, why: string) {
    this.score[winner]++;
    this.phase = 'point'; this.t = 0;
    this.server = winner as 0 | 1;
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
      // ready: racket up in front; swing: back, over the head, through
      J.shR = 0.9; J.elR = 1.2; J.shL = 0.5; J.elL = 0.6;
      if (b.swing >= 0) {
        b.swing += dt / 0.45;
        const u = b.swing;
        J.shR = u < 0.4 ? 0.9 + u / 0.4 * 2.1 : 3.0 - (u - 0.4) / 0.6 * 3.4;
        J.elR = u < 0.4 ? 1.2 + u : 1.6 - (u - 0.4) * 2.6;
        if (u >= 1) b.swing = -1;
      }
      J.kneeL -= 0.2; J.kneeR -= 0.2; J.hipL += 0.15; J.hipR += 0.15;
      applyPose(b.a, J, k, b.yaw, b.pos, 0);
      this.feet[b === this.me ? 0 : 1].position.set(b.pos.x, GROUND + 0.012, b.pos.z);
    }
  }

  private place() {
    const s = this.shuttle;
    s.position.copy(this.sp);
    if (this.sv.lengthSq() > 0.01) s.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), this.sv.clone().normalize());
    this.shadow.position.set(this.sp.x, GROUND + 0.012, this.sp.z);
    this.halo.position.copy(this.sp);
    const h = this.sp.y - GROUND;
    this.drop.visible = h > 0.2;
    this.drop.position.set(this.sp.x, GROUND, this.sp.z);
    this.drop.scale.set(1, Math.max(0.01, h), 1);
    if (this.phase === 'rally') this.trailPts.unshift(this.sp.clone()); else this.trailPts.length = 0;
    if (this.trailPts.length > TRAIL) this.trailPts.length = TRAIL;
    const tp = this.trail.geometry.getAttribute('position') as THREE.BufferAttribute;
    for (let i = 0; i < TRAIL; i++) {
      const q = this.trailPts[Math.min(i, this.trailPts.length - 1)] ?? this.sp;
      tp.setXYZ(i, q.x, q.y, q.z);
    }
    tp.needsUpdate = true;
    this.trail.visible = this.trailPts.length > 1;
    // where it will come down on your side (a help to get under it)
    let show = false;
    if (this.phase === 'rally' && this.lastHit === 1) {
      const p = this.sp.clone(), v = this.sv.clone();
      // where it comes down through racket height: stand there (the sweet spot is ahead-right of you)
      for (let i = 0; i < 600 && !(v.y < 0 && p.y < GROUND + 2.05) && p.y > GROUND + 0.05; i++) {
        const sp = v.length(), dt = 1 / 60;
        v.x -= DRAG * sp * v.x * dt; v.z -= DRAG * sp * v.z * dt; v.y -= (G + DRAG * sp * v.y) * dt;
        p.addScaledVector(v, dt);
      }
      this.marker.position.set(p.x + 0.35, GROUND + 0.015, p.z - 0.35);
      show = p.z < NET_Z;
    }
    this.marker.visible = show;
  }

  get playerPos() { return this.me.pos; }

  leave() {
    if (this.done) return;
    this.done = true;
    this.hud.show(false);
    this.crowd.paused.shuttle = false;
    this.me.a.elbowR.remove(this.me.racket);
    this.scene.remove(this.him.a.group, this.marker, this.shadow, this.trail, this.drop, this.halo, ...this.feet);
    this.shuttle.scale.setScalar(1);
    document.getElementById('mg-arrow')!.classList.add('hidden');
    disposeAvatar(this.him.a);
    this.player.pos.copy(this.back);
    this.player.vel.set(0, 0, 0);
  }
}
