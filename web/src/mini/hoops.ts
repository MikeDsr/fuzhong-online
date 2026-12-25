import * as THREE from 'three';
import { buildAvatar, disposeAvatar, fuse, type Avatar } from '../avatar';
import { gait, newJoints, strideRate, type Joints } from '../gait';
import type { Frame } from '../input';
import type { Player } from '../player';
import { BALL_R, HOOP } from '../npc/games';
import type { Crowd } from '../npc/crowd';
import { BallSim, RIM, idealSpeed } from './ballsim';
import { applyPose, blob, followCamera, Hud, type MeetHooks, separate, wrap } from './common';

/**
 * Basketball one-on-one (owner): walk up to the two playing on the court by the canteen and press E.
 * Ten possessions, five each. Attack: move and the ball is dribbled; hold the mouse button (or 投篮) to
 * charge and let go to shoot: the power, the angle (look up / down) and the direction (look at the rim)
 * make the arc; the ball bounces off rim and glass. Defence: stand in front of the shooter, within reach,
 * and jump (space / 跳) as he lets go: a block. Two points, three from beyond 6.75 m.
 * Played at the hoop where the two were playing (they step out for it); everything else carries on.
 */
const GROUND = HOOP.ground;
const HALF_W = 6.7, Z_END = -89.8, Z_MID = -104.0;    // the half court, three.js frame
const THREE_PT = 6.75;
const TOP = new THREE.Vector3(0, GROUND, RIM.z - 6.8);      // (x: RIM.x, set when a game starts)
const POSS = 10;

type Phase = 'setup' | 'play' | 'flight' | 'result' | 'end';

interface Body {
  a: Avatar; pos: THREE.Vector3; yaw: number; phase: number; idle: number; jump: number; vy: number; speed: number;
  J: Joints;
}

export class Hoops {
  done = false;
  private sim = new BallSim();
  private me: Body; private him: Body;
  private ball: THREE.Mesh;
  private hud = new Hud();
  private poss = 0;
  private score = [0, 0];
  private phase: Phase = 'setup';
  private t = 0;                     // time in the phase
  private charge = 0;                // seconds the button has been held (attack), -1 when not
  private wasFire = false;
  private shotPts = 2;
  private outcome = '';
  private npcSpot = new THREE.Vector3();
  private npcShootAt = 0;
  private npcGather = -1;
  private jumpAt = -10;               // when the player last jumped (s since phase start)
  private dribble = 0;
  private back: THREE.Vector3;
  private aimErr = 0;
  private shadows = [blob(0.95), blob(0.95), blob(0.4, 0.4)];     // you, him, the ball
  private hist: { t: number; x: number; z: number }[] = [];
  private hisVel = new THREE.Vector3();
  private gap = 1.35;
  private react = 0.25;
  private modeUntil = 0;
  private reach = 0;

  constructor(private scene: THREE.Scene, private camera: THREE.PerspectiveCamera, private player: Player,
    private crowd: Crowd, private meetHooks?: MeetHooks) {
    this.back = player.pos.clone();
    crowd.paused.ball = true;
    this.ball = crowd.ball;
    this.ball.visible = true;
    const npc = crowd.figs.find((f) => f.p.fixed === 'ball' && f.p.slot === 1)!.p;
    const a = fuse(buildAvatar({ gender: npc.gender, hair: npc.hair, hairColor: npc.hairColor }, true));
    scene.add(a.group);
    const body = (av: Avatar): Body => ({ a: av, pos: new THREE.Vector3(), yaw: 0, phase: 0, idle: 0, jump: 0, vy: 0, speed: 0, J: newJoints() });
    this.me = body(player.avatar);
    this.him = body(a);
    player.avatar.group.visible = true;
    scene.add(...this.shadows);
    this.hud.onAgain = () => this.again();
    this.hud.onLeave = () => this.leave();
    this.hud.show(true);
    this.hud.fireLabel('投篮');
    if (this.meetHooks) this.hud.meet(this.meetHooks);
    this.restart();
  }

  /** E / the button on the end card: in a meet the next event, otherwise another game. */
  private again() {
    if (this.meetHooks) this.meetHooks.onDone([this.score[0], this.score[1]]);
    else this.restart();
  }

  private restart() {
    this.poss = 0; this.score = [0, 0];
    this.hud.end(null);
    this.setup();
  }

  private get attack() { return this.poss % 2 === 0; }

  private setup() {
    this.phase = 'setup'; this.t = 0; this.charge = -1; this.npcGather = -1; this.jumpAt = -10;
    this.hist = []; this.hisVel.set(0, 0, 0); this.modeUntil = 0;
    const off = this.attack ? this.me : this.him, def = this.attack ? this.him : this.me;
    off.pos.copy(TOP).setX(RIM.x).add(new THREE.Vector3((Math.random() - 0.5) * 2, 0, 0));
    const toRim = RIM.clone().setY(GROUND).sub(off.pos).normalize();
    def.pos.copy(off.pos).addScaledVector(toRim, 1.5);
    off.yaw = def.yaw + Math.PI;
    off.yaw = Math.atan2(-toRim.x, -toRim.z);
    def.yaw = off.yaw + Math.PI;
    this.player.yaw = this.attack ? off.yaw : Math.atan2(-(off.pos.x - def.pos.x), -(off.pos.z - def.pos.z));
    this.player.pitch = this.attack ? 0.12 : -0.05;
    for (const b of [this.me, this.him]) { b.jump = 0; b.vy = 0; }
    // where the NPC will try to shoot from, and when
    const ang = (Math.random() - 0.5) * 2.4, dist = 2.4 + Math.random() * 4.2;
    this.npcSpot.set(RIM.x + Math.sin(ang) * dist, GROUND, RIM.z - Math.cos(ang) * dist);
    this.npcShootAt = 2.2 + Math.random() * 2.8;
    this.hud.score(`你 ${this.score[0]} : ${this.score[1]} NPC`);
    this.hud.status(`第 ${this.poss + 1} / ${POSS} 回合 · ${this.attack ? '你进攻' : '你防守'}`);
    this.hud.hint(this.attack
      ? '移动会自动运球 · 按住左键（投篮）蓄力，松开出手 · 抬头压低决定弧线，准星对准篮筐 · Q 离开'
      : '站到他和篮筐之间、离他一两步远 · 他出手的瞬间按空格（跳）盖帽 · Q 离开');
    this.hud.aim(this.attack);
    this.hud.meter(false);
  }

  update(dt: number, f: Frame) {
    this.hud.tick();
    this.t += dt;
    if (f.quit && (!this.meetHooks || this.hud.confirmQuit())) { this.leave(); return; }
    if (this.phase === 'end') {
      if (f.use) { this.again(); return; }
      this.pose(dt, false); this.cameraFollow(dt); return;
    }
    // look (the player's own sensitivity)
    const sens = 0.0023 * this.player.sens;
    this.player.yaw -= f.lookDX * sens;
    this.player.pitch = THREE.MathUtils.clamp(this.player.pitch - f.lookDY * sens, -0.6, 0.9);
    // the player moves (not while charging a shot, nor in the air)
    const me = this.me, him = this.him;
    const moving = this.phase === 'play' || this.phase === 'flight';
    let mx = f.moveX, mz = f.moveY;
    const len = Math.hypot(mx, mz);
    if (len > 1) { mx /= len; mz /= len; }
    const charging = this.attack && this.phase === 'play' && this.charge >= 0;
    const sp = charging || me.jump > 0 || !moving ? 0 : (f.run ? 4.4 : 3.3);
    const sy = Math.sin(this.player.yaw), cy = Math.cos(this.player.yaw);
    me.pos.x += (mx * cy - mz * sy) * sp * dt;
    me.pos.z += (-mx * sy - mz * cy) * sp * dt;
    me.speed = sp * Math.min(1, len);
    me.yaw = this.player.yaw;
    // jumping (defence: the block; attack: the jump shot is started by the release)
    if (f.jump && me.jump <= 0 && !this.attack && moving) { me.vy = 3.6; this.jumpAt = this.t; me.jump = 0.001; }
    for (const b of [me, him]) {
      if (b.jump > 0 || b.vy > 0) { b.vy -= 9.81 * dt; b.jump = Math.max(0, b.jump + b.vy * dt); if (b.jump === 0) b.vy = 0; }
    }
    if (this.phase === 'setup') {
      if (this.t > 1.2) { this.phase = 'play'; this.t = 0; }
    } else if (this.phase === 'play') {
      if (this.attack) this.playAttack(dt, f); else this.playDefence(dt);
      if (this.t > 14 && this.phase === 'play') this.finish('超时', 0);
    } else if (this.phase === 'flight') {
      this.flight(dt);
      him.speed = 0;
    } else if (this.phase === 'result') {
      if (this.t > 1.6) this.next();
    }
    // keep both in the half court and apart
    for (const b of [me, him]) {
      b.pos.x = THREE.MathUtils.clamp(b.pos.x, RIM.x - HALF_W, RIM.x + HALF_W);
      b.pos.z = THREE.MathUtils.clamp(b.pos.z, Z_MID, Z_END);
    }
    separate(me.pos, him.pos, 0.62);
    this.pose(dt, charging);
    this.cameraFollow(dt);
  }

  // ------------------------------------------------------------------ attack
  private playAttack(dt: number, f: Frame) {
    const me = this.me, him = this.him;
    this.defend(dt);
    // charging and the meter
    if (f.fire && this.charge < 0) this.charge = 0;
    if (this.charge >= 0) this.charge += dt;
    const p = this.power();
    const from = this.releasePoint();
    const a = this.angle();
    const ideal = idealSpeed(from, a);
    const pz = (ideal - 4) / 7;
    this.hud.meter(this.charge >= 0, p, pz - 0.05, pz + 0.05);
    const dist = Math.hypot(RIM.x - me.pos.x, RIM.z - me.pos.z);
    this.shotPts = dist > THREE_PT ? 3 : 2;
    this.hud.status(`第 ${this.poss + 1} / ${POSS} 回合 · 你进攻 · 距离 ${dist.toFixed(1)} 米${this.shotPts === 3 ? '（三分）' : ''} · 出手角度 ${Math.round(a * 180 / Math.PI)}°`);
    if (this.wasFire && !f.fire && this.charge >= 0) this.shoot(p, pz, from, a);
    this.wasFire = f.fire;
  }

  /**
   * His defence (owner: not glued to you): he reads you a quarter of a second late, has a top speed and
   * an acceleration (a quick change of direction gets you past him for a moment), and changes how close
   * he plays every couple of seconds: right up on you, normal, or sagging off to guard the drive. Now and
   * then he reaches in. When you charge a shot he closes out, if he is quick enough.
   */
  private defend(dt: number) {
    const me = this.me, him = this.him;
    this.hist.push({ t: this.t, x: me.pos.x, z: me.pos.z });
    while (this.hist.length > 2 && this.hist[1].t < this.t - this.react) this.hist.shift();
    const seen = this.hist[0];
    if (this.t > this.modeUntil) {
      const r = Math.random();
      this.gap = r < 0.3 ? 0.95 : r < 0.75 ? 1.3 : 1.8;
      this.react = 0.18 + Math.random() * 0.2;
      this.modeUntil = this.t + 1.4 + Math.random() * 1.8;
      this.reach = Math.random() < 0.35 ? 0.35 : 0;
    }
    const sx = seen.x, sz = seen.z;
    const toRim = new THREE.Vector3(RIM.x - sx, 0, RIM.z - sz);
    const d = toRim.length();
    toRim.normalize();
    let gap = Math.min(this.gap, d * 0.6);
    if (this.charge >= 0) gap = Math.min(gap, 1.0);                     // closing out on the shot
    const side = Math.sin(this.t * 1.7) * 0.25;                          // never quite still: shuffles
    const want = new THREE.Vector3(sx + toRim.x * gap - toRim.z * side, GROUND, sz + toRim.z * gap + toRim.x * side);
    // steer with limited acceleration and speed
    const to = want.sub(him.pos).setY(0);
    const desired = to.clone().multiplyScalar(Math.min(1, to.length() / 0.6) * 3.9 / Math.max(1e-3, to.length()));
    if (to.length() < 1e-3) desired.set(0, 0, 0);
    const dv = desired.sub(this.hisVel);
    const maxDv = 9 * dt;
    if (dv.length() > maxDv) dv.setLength(maxDv);
    this.hisVel.add(dv);
    him.pos.addScaledVector(this.hisVel, dt);
    him.speed = this.hisVel.length();
    him.yaw = Math.atan2(-(me.pos.x - him.pos.x), -(me.pos.z - him.pos.z));
    if (this.reach > 0) this.reach = Math.max(0, this.reach - dt);
  }

  /** 0..1..0 over 2.4 s of holding: let go at the top of the green band. */
  private power() {
    if (this.charge < 0) return 0;
    const u = (this.charge / 1.2) % 2;
    return u < 1 ? u : 2 - u;
  }
  private angle() { return THREE.MathUtils.degToRad(THREE.MathUtils.clamp(50 + this.player.pitch * 57.3 * 0.9, 30, 72)); }
  /** Where the ball leaves the hands: above the head, a little in front (the set pose holds it there). */
  private releasePoint() {
    const me = this.me;
    if (this.charge >= 0 && this.ball.position.y > GROUND + 1.5) return this.ball.position.clone();
    const fx = -Math.sin(me.yaw), fz = -Math.cos(me.yaw);
    return new THREE.Vector3(me.pos.x + fx * 0.22, GROUND + 2.1, me.pos.z + fz * 0.22);
  }

  private shoot(p: number, pz: number, from: THREE.Vector3, a: number) {
    const me = this.me, him = this.him;
    this.charge = -1;
    this.hud.meter(false);
    me.vy = 3.0; me.jump = 0.001;
    // direction: where the screen centre points at the rim's distance
    const cam = this.camera.position, dir = new THREE.Vector3();
    this.camera.getWorldDirection(dir);
    const hd = Math.hypot(RIM.x - cam.x, RIM.z - cam.z) / Math.max(0.2, Math.hypot(dir.x, dir.z));
    const P = cam.clone().addScaledVector(dir, hd);
    let yaw = Math.atan2(P.x - from.x, P.z - from.z);
    const rimYaw = Math.atan2(RIM.x - from.x, RIM.z - from.z);
    this.aimErr = wrap(yaw - rimYaw);
    if (Math.abs(this.aimErr) < THREE.MathUtils.degToRad(6)) yaw = rimYaw;          // close enough: on line
    let v = 4 + 7 * p;
    if (Number.isFinite(pz) && Math.abs(p - pz) <= 0.05) v = idealSpeed(from, a) + (Math.random() - 0.5) * 0.12;
    const vel = new THREE.Vector3(Math.sin(yaw) * Math.cos(a) * v, Math.sin(a) * v, Math.cos(yaw) * Math.cos(a) * v);
    // a block? he must be close in front and get up in time (his read of it: better the closer he is)
    const toHim = him.pos.clone().sub(me.pos).setY(0), dh = toHim.length();
    const toRim = RIM.clone().sub(me.pos).setY(0).normalize();
    const inFront = dh > 0 && toHim.normalize().dot(toRim) > Math.cos(THREE.MathUtils.degToRad(32));
    const set = Math.max(0, 1 - this.hisVel.length() / 3);           // a defender still running is late
    if (inFront && dh < 1.7 && Math.random() < (0.1 + 0.5 * (1.7 - dh) / 1.2) * (0.4 + 0.6 * set)) {
      him.vy = 3.6; him.jump = 0.001;
      this.sim.launch(from, new THREE.Vector3((Math.random() - 0.5) * 3, -1.5, 0).addScaledVector(toRim, -2.2));
      this.outcome = 'block';
    } else {
      this.sim.launch(from, vel);
      this.outcome = '';
    }
    this.phase = 'flight'; this.t = 0;
  }

  // ------------------------------------------------------------------ defence
  private playDefence(dt: number) {
    const him = this.him;
    const toRim = RIM.clone().setY(GROUND).sub(him.pos);
    if (this.npcGather < 0) {
      // dribble to his spot; if you stand right on his line, he goes round you
      const want = this.npcSpot.clone();
      const toMe = this.me.pos.clone().sub(him.pos);
      if (toMe.length() < 1.1) want.add(new THREE.Vector3(-toMe.z, 0, toMe.x).normalize().multiplyScalar(1.2));
      this.chase(him, want, dt, 2.6);
      him.yaw = Math.atan2(-toRim.x, -toRim.z);
      if (this.t > this.npcShootAt || him.pos.distanceTo(this.npcSpot) < 0.3) this.npcGather = this.t;
    } else {
      him.speed = 0;
      him.yaw = Math.atan2(-toRim.x, -toRim.z);
      if (this.t - this.npcGather > 0.5) this.npcShot();
    }
  }

  private npcShot() {
    const me = this.me, him = this.him;
    him.vy = 3.0; him.jump = 0.001;
    const fx = -Math.sin(him.yaw), fz = -Math.cos(him.yaw);
    const from = this.ball.position.y > GROUND + 1.5 ? this.ball.position.clone()
      : new THREE.Vector3(him.pos.x + fx * 0.22, GROUND + 2.1, him.pos.z + fz * 0.22);
    const a = THREE.MathUtils.degToRad(50 + Math.random() * 6);
    const d = Math.hypot(RIM.x - from.x, RIM.z - from.z);
    const v = idealSpeed(from, a) * (1 + (Math.random() - 0.5) * (0.02 + d * 0.007));
    const yaw = Math.atan2(RIM.x - from.x, RIM.z - from.z) + (Math.random() - 0.5) * THREE.MathUtils.degToRad(3.5);
    this.shotPts = Math.hypot(RIM.x - him.pos.x, RIM.z - him.pos.z) > THREE_PT ? 3 : 2;
    // your block: in front of him, within reach, at the top of your jump as he lets go
    const toMe = me.pos.clone().sub(him.pos).setY(0), dm = toMe.length();
    const toRim = RIM.clone().sub(him.pos).setY(0).normalize();
    const inFront = dm > 0 && toMe.normalize().dot(toRim) > Math.cos(THREE.MathUtils.degToRad(40));
    const apex = this.jumpAt + 3.6 / 9.81;
    if (inFront && dm > 0.4 && dm < 1.9 && Math.abs(apex - this.t) < 0.24) {
      this.sim.launch(from, new THREE.Vector3((Math.random() - 0.5) * 3, -1.2, 0).addScaledVector(toRim, -2.4));
      this.outcome = 'block';
    } else {
      this.sim.launch(from, new THREE.Vector3(Math.sin(yaw) * Math.cos(a) * v, Math.sin(a) * v, Math.cos(yaw) * Math.cos(a) * v));
      this.outcome = '';
    }
    this.phase = 'flight'; this.t = 0;
  }

  // ------------------------------------------------------------------ the ball in the air
  private flight(dt: number) {
    const ev = this.sim.step(dt);
    if (ev === 'score' && this.outcome === '') this.outcome = 'score';
    const settled = this.sim.bounces >= 2 || this.t > 4;
    if (this.outcome === 'block' && (this.t > 1.2 || this.sim.bounces >= 1)) this.finish(this.attack ? '被盖帽！' : '盖帽！', 0);
    else if (this.outcome === 'score' && (this.sim.bounces >= 1 || this.t > 2.5)) this.finish(`进了！+${this.shotPts}`, this.shotPts);
    else if (this.outcome === '' && settled) this.finish(this.sim.touchedRim ? '打铁，没进' : '没进', 0);
  }

  private finish(text: string, pts: number) {
    if (pts) this.score[this.attack ? 0 : 1] += pts;
    this.hud.flash(this.attack ? text : (pts ? `他进了 +${pts}` : text === '盖帽！' ? '盖帽！' : text === '超时' ? '他超时了' : '他没进'));
    this.hud.score(`你 ${this.score[0]} : ${this.score[1]} NPC`);
    this.hud.meter(false);
    this.phase = 'result'; this.t = 0; this.charge = -1;
  }

  private next() {
    this.poss++;
    if (this.poss >= POSS) {
      this.phase = 'end';
      const [a, b] = this.score;
      const verdict = a > b ? '你赢了！' : a < b ? '他赢了，再来！' : '平局';
      this.hud.end(`${verdict}<br><span style="font-size:30px">${a} : ${b}</span>${this.meetHooks ? this.meetHooks.note([a, b]) : ''}`);
      this.hud.aim(false);
      return;
    }
    this.setup();
  }

  private chase(b: Body, to: THREE.Vector3, dt: number, v: number) {
    const d = to.clone().sub(b.pos).setY(0);
    const L = d.length();
    const step = Math.min(L, v * dt);
    if (L > 1e-3) b.pos.addScaledVector(d, step / L);
    b.speed = L > 0.15 ? Math.min(v, L * 3) : 0;
  }

  // ------------------------------------------------------------------ looks
  private pose(dt: number, charging: boolean) {
    const k = Math.min(1, dt * 14);
    const ballHolder = this.phase === 'setup' || this.phase === 'play' ? (this.attack ? this.me : this.him) : null;
    for (const b of [this.me, this.him]) {
      b.phase += dt * strideRate(b.speed);
      b.idle += dt;
      const J = gait(b.phase, b.speed, b.idle, b.J);
      const has = b === ballHolder;
      const gathering = b === this.him && this.npcGather >= 0 && this.phase === 'play';
      if (has && (charging && b === this.me || gathering)) {           // set: ball up in both hands
        J.shL = J.shR = 2.5; J.elL = J.elR = 0.9; J.kneeL -= 0.35; J.kneeR -= 0.35; J.hipL += 0.25; J.hipR += 0.25;
      } else if (has) {                                                 // dribbling at the hip
        const c = Math.cos(this.dribble * Math.PI * 2);
        J.shR = 0.3 + 0.12 * c; J.elR = 0.75 - 0.3 * c; J.kneeL -= 0.3; J.kneeR -= 0.3; J.hipL += 0.25; J.hipR += 0.25; J.lean += 0.15;
      } else if (this.phase === 'play' || this.phase === 'setup') {    // guarding: low, arms out, a reach-in
        J.shL = J.shR = 0.6; J.elL = J.elR = 0.4; J.kneeL -= 0.4; J.kneeR -= 0.4; J.hipL += 0.35; J.hipR += 0.35; J.lean += 0.1;
        if (b === this.him && this.reach > 0) { J.shR = 1.3 + Math.sin(this.reach * 18) * 0.2; J.elR = 0.1; J.lean += 0.15; }
        if (b === this.him && this.charge >= 0) { J.shL = J.shR = 2.6; J.elL = J.elR = 0.2; }
      }
      if (b.jump > 0.02) { J.shL = J.shR = 2.9; J.elL = J.elR = 0.25; J.kneeL = J.kneeR = -0.2; J.hipL = J.hipR = 0.1; }
      applyPose(b.a, J, k, b.yaw, b.pos.clone().setY(GROUND), b.jump);
      b.a.group.updateMatrixWorld(true);
    }
    // the ball: dribbled, held, or flying
    this.dribble += dt * 1.8;
    if (this.phase === 'flight' || this.phase === 'result' || this.phase === 'end') {
      if (this.phase !== 'end') this.ball.position.copy(this.sim.pos);
    } else if (ballHolder) {
      // the ball stays at the hands (owner): bounced from the right palm to the floor, or held up in both
      const b = ballHolder;
      const held = (b === this.me && charging) || (b === this.him && this.npcGather >= 0 && this.phase === 'play');
      const hR = new THREE.Vector3(0, -0.39, 0).applyMatrix4(b.a.elbowR.matrixWorld);
      if (held) {
        const hL = new THREE.Vector3(0, -0.39, 0).applyMatrix4(b.a.elbowL.matrixWorld);
        this.ball.position.copy(hR).add(hL).multiplyScalar(0.5);
        this.ball.position.y += 0.08;
      } else {
        const top = hR.y - BALL_R, floor = GROUND + BALL_R;
        const h = Math.abs(Math.cos(this.dribble * Math.PI));
        this.ball.position.set(hR.x, floor + (top - floor) * h, hR.z);
      }
    }
    this.ball.rotation.x += dt * 4;
    // shadows on the court: smaller and fainter the higher (players in a jump, the ball in the air)
    const put = (m: THREE.Mesh, x: number, z: number, h: number) => {
      m.position.set(x, GROUND + 0.012, z);
      m.scale.setScalar(Math.max(0.5, 1 - h * 0.25));
      (m.material as THREE.MeshBasicMaterial).opacity = Math.max(0.35, 1 - h * 0.15);
    };
    put(this.shadows[0], this.me.pos.x, this.me.pos.z, this.me.jump);
    put(this.shadows[1], this.him.pos.x, this.him.pos.z, this.him.jump);
    put(this.shadows[2], this.ball.position.x, this.ball.position.z, this.ball.position.y - GROUND);
  }

  private cameraFollow(dt: number) {
    followCamera(this.camera, this.me.pos.clone().setY(GROUND + this.me.jump * 0.5), this.player.yaw, this.player.pitch, 3.6, dt);
  }

  get playerPos() { return this.me.pos; }

  leave() {
    if (this.done) return;
    this.done = true;
    this.hud.show(false);
    this.crowd.paused.ball = false;
    this.scene.remove(this.him.a.group, ...this.shadows);
    disposeAvatar(this.him.a);
    // back to the court side, where you came from
    this.player.pos.copy(this.back);
    this.player.vel.set(0, 0, 0);
  }
}
