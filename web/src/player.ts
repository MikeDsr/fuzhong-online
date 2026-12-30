import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { Frame } from './input';
import type { Collider, Seat } from './world';
import type { Hands } from './piano';
import { FIG_SCALE, buildAvatar, fuse, disposeAvatar, type Avatar } from './avatar';
import type { Look } from './profile';
import { gait, newJoints, strideRate, type Joints } from './gait';

const RADIUS = 0.28;
const HEIGHT = 1.72;
const EYE = 1.55;         // first-person eye height (the figure's eyes at FIG_SCALE 0.95)
const WALK = 4.6;     // owner: normal walking as fast as the old run
const RUN = 7.5;
const GRAVITY = -22;
const JUMP_V = 6.2;
const BODY = [[0, 1.6], [0, 1.15], [1, 1.25], [-1, 1.25], [0, 0.7]];      // where the camera has to see the player: to the side (x 0.2 m), up
const BOTH_SIDES = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });      // (for the camera's ray only, never drawn)
const FROM_BEHIND = new THREE.MeshBasicMaterial({ side: THREE.BackSide });        // (likewise: from the player's side, what the camera sees the front of)
const CAM_K = 22;      // how fast the view follows (1/s): it trails 1/22 s behind, as it did at 60-120 frames
const STEP = 0.45;     // walk up kerbs and steps up to this height (the 主席台 tiers are 0.4 m)
const STEP_N = 6;
const R_FURN = 0.2;     // capsule radius against classroom furniture: the aisles between desks are 0.43 m
const WALKABLE = Math.cos(THREE.MathUtils.degToRad(50)); // steeper than this is a wall: you slide off it

function blobShadow() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d')!;
  const grd = x.createRadialGradient(32, 32, 4, 32, 32, 32);
  grd.addColorStop(0, 'rgba(0,0,0,0.45)');
  grd.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = grd;
  x.fillRect(0, 0, 64, 64);
  const m = new THREE.Mesh(
    new THREE.PlaneGeometry(0.9, 0.9).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, toneMapped: false }),
  );
  m.renderOrder = 1;
  return m;
}

export class Player {
  pos = new THREE.Vector3();
  vel = new THREE.Vector3();
  yaw = 0; // camera yaw (0 = looking toward -Z)
  pitch = -0.08;
  onGround = false;
  firstPerson = false;
  avatar: Avatar;
  shadow = blobShadow();
  private facing = 0;
  private phase = 0;
  private idle = 0;
  private joints = newJoints();
  private camDist = 3.4;

  // scratch
  private seg = new THREE.Line3();
  private box = new THREE.Box3();
  private inv = new THREE.Matrix4();
  private tA = new THREE.Vector3();
  private tB = new THREE.Vector3();
  private ray = new THREE.Raycaster();

  sens = 1;          // look sensitivity multiplier (menu → 设置)
  /** For a game that wants another pace (抓老六: a slow walk like everybody's, a sprint, legs of lead); like: walks as the NPCs do. */
  pace = { walk: WALK, run: RUN, like: false };
  /** Another pose than walking or standing (joint angles are written into j); true: taken as it is. */
  posed: ((j: Joints, dt: number) => boolean) | null = null;

  /** Puts the player down somewhere, facing and looking that way. */
  place(x: number, y: number, z: number, yaw = this.yaw) {
    this.stand();
    this.pos.set(x, y, z); this.vel.set(0, 0, 0);
    this.yaw = this.facing = yaw; this.onGround = true;
  }
  /** The way the body looks (yaw is the camera's). */
  get heading() { return this.facing; }
  face(yaw: number) { this.facing = yaw; }

  constructor(private scene: THREE.Scene, spawn: THREE.Vector3, yaw: number, look?: Look) {
    this.avatar = fuse(buildAvatar(look, true));
    this.avatar.group.scale.setScalar(FIG_SCALE);
    this.pos.copy(spawn);
    this.yaw = this.facing = yaw;
    scene.add(this.avatar.group, this.shadow);
  }

  /** Swap the avatar for another look (menu → 角色); position, facing and pose carry over. */
  setLook(look: Look) {
    const old = this.avatar;
    const a = fuse(buildAvatar(look, true));
    a.group.scale.setScalar(FIG_SCALE);
    a.group.position.copy(old.group.position);
    a.group.rotation.copy(old.group.rotation);
    a.group.visible = old.group.visible;
    for (const k of ['legL', 'legR', 'kneeL', 'kneeR', 'armL', 'armR', 'elbowL', 'elbowR'] as const) a[k].rotation.copy(old[k].rotation);
    this.scene.remove(old.group);
    // (only once the new one has been drawn: with the last material of a kind its shader goes too, and making it again stopped the game for 0.1 s)
    setTimeout(() => disposeAvatar(old), 1000);
    this.scene.add(a.group);
    this.avatar = a;
  }

  // ---- sitting on a classroom chair (E; walking or jumping stands up)
  seat: Seat | null = null;
  private standPos = new THREE.Vector3();
  private sitDrop = 0;                 // how far the hips come down when seated (figure scale)

  sit(s: Seat) {
    this.standPos.copy(this.pos);
    this.seat = s;
    this.vel.set(0, 0, 0);
    this.facing = s.facing;
    // hips on the seat (0.445 m): the hip pivot stands 0.86 up, the shin and shoe are 0.45 long
    this.sitDrop = (this.avatar.legL.position.y - 0.45) * FIG_SCALE;
  }

  /** At the piano: where the hands are over the keys (piano.ts); null elsewhere. */
  hands: Hands | null = null;

  stand() {
    if (!this.seat) return;
    this.seat = null;
    this.hands = null;
    this.avatar.armL.rotation.z = this.avatar.armR.rotation.z = 0;
    this.pos.copy(this.standPos);
    this.vel.set(0, 0, 0);
    this.sitDrop = 0;
  }

  private updateSeated(dt: number, colliders: Collider[], camera: THREE.PerspectiveCamera) {
    const s = this.seat!, a = this.avatar;
    this.pos.copy(s.p);
    this.onGround = true;
    a.group.position.set(s.p.x, s.p.y - this.sitDrop, s.p.z);
    a.group.rotation.set(0, s.facing, 0);
    a.group.visible = !this.firstPerson;
    // thighs forward, shins down, forearms on the desk
    const k = Math.min(1, dt * 8);
    const ease = (o: THREE.Object3D, v: number) => { o.rotation.x += (v - o.rotation.x) * k; };
    ease(a.legL, 1.5); ease(a.legR, 1.5); ease(a.kneeL, -1.5); ease(a.kneeR, -1.5);
    const h = this.hands;
    if (h) {
      // at the piano: forearms out over the keys, each hand to its notes (the shoulders swing it across),
      // a little dip as it strikes
      const sx = 0.29;                                  // the shoulders, either side of the bench's middle (m)
      const side = (o: THREE.Object3D, x: number, s0: number) => {
        const want = Math.asin(THREE.MathUtils.clamp((x - s0) / 0.55, -0.85, 0.85));
        o.rotation.z += (want - o.rotation.z) * Math.min(1, dt * 14);
      };
      side(a.armL, h.l, -sx); side(a.armR, h.r, sx);
      ease(a.armL, 0.5 - 0.05 * h.hitL); ease(a.armR, 0.5 - 0.05 * h.hitR);
      ease(a.elbowL, 1.22 - 0.22 * h.hitL); ease(a.elbowR, 1.22 - 0.22 * h.hitR);
    } else {
      ease(a.armL, 0.55); ease(a.armR, 0.55); ease(a.elbowL, 1.0); ease(a.elbowR, 1.0);
    }
    this.shadow.visible = false;
    this.updateCamera(dt, camera, colliders.filter((c) => (c.static || c.solid) && !c.off).map((c) => c.mesh));
  }

  update(dt: number, f: Frame, colliders: Collider[], camera: THREE.PerspectiveCamera) {
    // look
    const sens = 0.0023 * this.sens;
    this.yaw -= f.lookDX * sens;
    this.pitch = THREE.MathUtils.clamp(this.pitch - f.lookDY * sens, -1.35, 1.2);
    if (f.toggleView) this.firstPerson = !this.firstPerson;
    if (this.seat) {
      if (Math.hypot(f.moveX, f.moveY) > 0.3 || f.jump) this.stand();
      else { this.updateSeated(dt, colliders, camera); return; }
    }

    // horizontal movement relative to camera yaw
    const len = Math.min(1, Math.hypot(f.moveX, f.moveY));
    const speed = (f.run ? this.pace.run : this.pace.walk) * len;
    const sy = Math.sin(this.yaw), cy = Math.cos(this.yaw);
    const fx = -sy, fz = -cy; // forward
    const rx = cy, rz = -sy; // right
    let mx = 0, mz = 0;
    if (len > 0.05) {
      const n = Math.hypot(f.moveX, f.moveY);
      mx = (fx * f.moveY + rx * f.moveX) / n;
      mz = (fz * f.moveY + rz * f.moveX) / n;
    }
    this.walk(dt, mx, mz, speed, f.jump, colliders);
    const all = colliders;

    // avatar
    const a = this.avatar;
    a.group.position.copy(this.pos);
    if (len > 0.05) {
      const target = Math.atan2(-mx, -mz);
      let d = target - this.facing;
      d = Math.atan2(Math.sin(d), Math.cos(d));
      this.facing += d * Math.min(1, dt * 12);
    }
    // walk and run (owner: like the original swing, upright, nothing forced): the old leg and arm swing
    // and pace, with a soft knee bend while a leg swings through and a slight bend at the elbows
    const moving = len > 0.05 && this.onGround ? speed : 0;
    const like = this.pace.like && moving > 0 && moving < 2.4;           // (slowly, as the NPCs walk: gait.ts)
    this.phase += dt * (like ? strideRate(moving) : moving ? 2.6 + moving * 1.6 : 0);
    this.idle += dt;
    const j = this.joints;
    if (this.posed?.(j, dt)) { /* as it says */ } else if (like) gait(this.phase, moving, this.idle, j);
    else if (moving) {
      const amp = Math.min(0.75, 0.3 + moving * 0.09);
      const sn = Math.sin(this.phase) * amp, c = Math.cos(this.phase);
      const bend = (x: number) => Math.pow(Math.max(0, x), 1.4);
      j.hipL = sn; j.hipR = -sn; j.shL = -sn * 0.75; j.shR = sn * 0.75;
      j.kneeL = -(0.05 + 0.6 * amp * bend(c)); j.kneeR = -(0.05 + 0.6 * amp * bend(-c));
      j.elL = 0.15 + 0.3 * amp; j.elR = 0.15 + 0.3 * amp;
    } else {
      gait(0, 0, this.idle, j);
    }
    const k = Math.min(1, dt * 10);
    const ease = (o: THREE.Object3D, v: number) => { o.rotation.x += (v - o.rotation.x) * k; };
    ease(a.legL, j.hipL); ease(a.legR, j.hipR); ease(a.kneeL, j.kneeL); ease(a.kneeR, j.kneeR);
    ease(a.armL, j.shL); ease(a.armR, j.shR); ease(a.elbowL, j.elL); ease(a.elbowR, j.elR);
    a.group.rotation.set(0, this.facing, 0);
    a.group.visible = !this.firstPerson;

    // blob shadow on the ground below
    this.ray.set(this.tA.set(this.pos.x, this.pos.y + 0.5, this.pos.z), this.tB.set(0, -1, 0));
    this.ray.far = 6;
    this.ray.firstHitOnly = true;
    // (one pass over the 3500 colliders for both lists, no new arrays: they were rubbish to collect every frame)
    const statics = this.floors, solids = this.solids;      // campus + 教学楼 interior; what the camera stays out of
    statics.length = solids.length = 0;
    for (const c of all) if (!c.off) { if (c.static) statics.push(c.mesh); if (c.static || c.solid) solids.push(c.mesh); }
    const hit = this.ray.intersectObjects(statics, false)[0];
    this.shadow.visible = !!hit && !this.firstPerson;
    if (hit) {
      this.shadow.position.set(this.pos.x, hit.point.y + 0.015, this.pos.z);
      const fade = THREE.MathUtils.clamp(1 - (this.pos.y - hit.point.y) / 3, 0.2, 1);
      this.shadow.scale.setScalar(fade);
    }

    this.updateCamera(dt, camera, solids);
  }
  /** The body alone, one frame on: (mx, mz) the way (length 1 or 0), speed in m/s; walls, steps, gravity (also for 和平附中, which has its own view and poses). */
  walk(dt: number, mx: number, mz: number, speed: number, jump: boolean, colliders: Collider[]) {
    if (jump && this.onGround) { this.vel.y = JUMP_V; this.onGround = false; }
    colliders = this.nearby(colliders, speed * dt);

    // integrate in substeps with capsule-vs-BVH collision
    const steps = Math.max(2, Math.ceil(dt / 0.01));
    const h = dt / steps;
    for (let i = 0; i < steps; i++) {
      const wasGround = this.onGround;
      this.vel.y += GRAVITY * h;
      const before = this.tA.copy(this.pos);
      const dx = mx * speed * h, dz = mz * speed * h;
      this.pos.x += dx;
      this.pos.z += dz;
      this.pos.y += this.vel.y * h;
      this.collide(colliders);
      const want = Math.hypot(dx, dz);
      if (this.onGround && want > 1e-5) {
        const got = Math.hypot(this.pos.x - before.x, this.pos.z - before.z);
        if (got < want * 0.5) this.stepUp(before, dx, dz, want, got, colliders);
      }
      const delta = this.tB.subVectors(this.pos, before);
      const vertMove = this.vel.y * h;
      let ground = delta.y > vertMove + Math.abs(vertMove) * 0.25 && this.vel.y <= 0;
      if (!ground && wasGround && this.vel.y <= 0) {
        // walking down a ramp or slope: stay on the ground instead of falling a little every step
        // (that made the avatar slide down with its legs together). Snap down as far as a ~50 deg slope
        // drops over this step; nothing there = a real edge, keep falling.
        const sx = this.pos.x, sy = this.pos.y, sz = this.pos.z;
        // (also down kerbs and stair steps up to 25 cm while walking, so the legs keep walking)
        const sd = Math.max(0.02 + Math.max(want, Math.abs(vertMove)) * 1.2, want > 1e-5 ? 0.25 : 0);
        const inc = 0.04;                         // small probes: a deep one would sink the capsule into it
        for (let dropped = 0; dropped < sd && !ground; dropped += inc) {
          const y = this.pos.y;
          this.pos.y -= Math.min(inc, sd - dropped);
          this.collide(colliders);
          if (this.pos.y > y - Math.min(inc, sd - dropped) + 1e-4) ground = true;
        }
        if (!ground) this.pos.set(sx, sy, sz);
      }
      this.onGround = ground;
      if (this.onGround) this.vel.y = 0;
      else if (delta.y < vertMove - 1e-4 && this.vel.y > 0) this.vel.y = 0; // bumped head
    }
    if (this.pos.y < -20) this.pos.set(0, 2, 10);
  }

  private floors: THREE.Mesh[] = [];
  private solids: THREE.Mesh[] = [];

  private stepRes = new THREE.Vector3();
  private stepFrom = new THREE.Vector3();

  /** Blocked while walking: try the same move from up to STEP higher, then settle down onto the step. */
  private stepUp(before: THREE.Vector3, dx: number, dz: number, want: number, got: number, colliders: Collider[]) {
    this.stepRes.copy(this.pos);
    const from = this.stepFrom.copy(before);
    const inc = STEP / STEP_N;
    this.pos.copy(from);
    for (let k = 0; k < STEP_N; k++) { this.pos.y += inc; this.collide(colliders); }
    if (this.pos.y < from.y + STEP * 0.9) { this.pos.copy(this.stepRes); return; }   // no head room
    // probe a capsule radius ahead: the capsule's centre has to be over the step to land on it
    const k = Math.max(1, (RADIUS + 0.06) / want);
    // in short moves, each collided: one jump of 0.34 m could pass a thin wall (0.2 m partitions) and land on
    // what is behind it (a urinal, a step), the player then bobbed up and down against the wall
    const nk = Math.max(1, Math.ceil((want * k) / 0.1));
    for (let i = 0; i < nk; i++) {
      this.pos.x += (dx * k) / nk;
      this.pos.z += (dz * k) / nk;
      this.collide(colliders);
    }
    if (Math.hypot(this.pos.x - from.x, this.pos.z - from.z) <= got + want * 0.3) { this.pos.copy(this.stepRes); return; }
    for (let n = 0; n <= STEP_N + 1; n++) {
      const y = this.pos.y;
      this.pos.y -= inc;
      this.collide(colliders);
      if (this.pos.y > y - inc * 0.5) break;      // landed
    }
    const top = this.pos.y;
    if (top < from.y + 0.02) { this.pos.copy(this.stepRes); return; }   // nothing to step onto
    if (this.onFurniture(colliders, top)) { this.pos.copy(this.stepRes); return; }   // chairs, desks: no
    // keep the normal stride, lifted onto the step (the edge is then below the capsule's round bottom)
    this.pos.set(from.x + dx, top, from.z + dz);
    this.vel.y = 0;
  }

  private downRay = new THREE.Raycaster();
  /** Would the capsule stand on classroom furniture at height top? (one is not stepped onto a chair) */
  private onFurniture(colliders: Collider[], top: number) {
    const ms = colliders.filter((c) => c.furniture).map((c) => c.mesh);
    if (!ms.length) return false;
    const r = this.downRay;
    r.set(new THREE.Vector3(this.pos.x, top + 0.3, this.pos.z), new THREE.Vector3(0, -1, 0));
    r.far = 0.4;
    for (const [ox, oz] of [[0, 0], [R_FURN, 0], [-R_FURN, 0], [0, R_FURN], [0, -R_FURN]]) {
      r.ray.origin.set(this.pos.x + ox, top + 0.3, this.pos.z + oz);
      const h = r.intersectObjects(ms, false)[0];
      if (h && h.point.y > top - 0.06) return true;
    }
    return false;
  }

  private near: Collider[] = [];
  private sph = new THREE.Sphere();

  /**
   * The colliders that can touch the capsule this frame (performance: there are ~900, most of them door parts
   * all over the 教学楼; every collide() went through all of them, 10-30 times a frame). A collider is kept when
   * its bounding sphere comes within the capsule's reach plus this frame's move and a wide margin (steps, probes
   * ahead, snapping down), so the result is the same as testing them all.
   */
  /** The wider surroundings (6 m more), from which each frame picks: gone through anew after 2 m, 20 frames or when colliders were added. */
  private wide: Collider[] = [];
  private wideAt = new THREE.Vector3(Infinity, 0, 0);
  private wideOf = 0;
  private wideAge = 0;
  private nearby(colliders: Collider[], move: number) {
    const out = this.near;
    out.length = 0;
    const cx = this.pos.x, cy = this.pos.y + HEIGHT / 2, cz = this.pos.z;
    const reach = HEIGHT / 2 + RADIUS + move + 3;
    const anew = colliders.length !== this.wideOf || ++this.wideAge > 20 || !(this.wideAt.distanceToSquared(this.pos) < 4);
    if (anew) { this.wide.length = 0; this.wideOf = colliders.length; this.wideAge = 0; this.wideAt.copy(this.pos); }
    for (const c of anew ? colliders : this.wide) {
      if (c.off && !anew) continue;
      // where it is: worked out again only after it has moved (about 900 of them, nearly all still)
      const e = c.mesh.matrixWorld.elements;
      let b = c.ball;
      if (!b || b[4] !== e[0] || b[5] !== e[2] || b[6] !== e[12] || b[7] !== e[13] || b[8] !== e[14]) {
        const g = c.mesh.geometry;
        if (!g.boundingSphere) g.computeBoundingSphere();
        const s = this.sph.copy(g.boundingSphere!).applyMatrix4(c.mesh.matrixWorld);
        c.ball = b = [s.center.x, s.center.y, s.center.z, s.radius, e[0], e[2], e[12], e[13], e[14]];
      }
      const dx = b[0] - cx, dy = b[1] - cy, dz = b[2] - cz, r = b[3] + reach, d = dx * dx + dy * dy + dz * dz;
      if (anew && d < (r + 6) * (r + 6)) this.wide.push(c);
      if (d < r * r && !c.off && !c.soft) out.push(c);
    }
    return out;
  }

  private triPt = new THREE.Vector3();
  private capPt = new THREE.Vector3();

  private collide(colliders: Collider[]) {
    for (const c of colliders) {
      const R = c.furniture ? R_FURN : RADIUS;
      const bvh = (c.mesh.geometry as any).boundsTree as MeshBVH;
      this.inv.copy(c.mesh.matrixWorld).invert();
      this.seg.start.set(this.pos.x, this.pos.y + HEIGHT - RADIUS, this.pos.z).applyMatrix4(this.inv);
      this.seg.end.set(this.pos.x, this.pos.y + RADIUS, this.pos.z).applyMatrix4(this.inv);
      this.box.makeEmpty().expandByPoint(this.seg.start).expandByPoint(this.seg.end);
      this.box.min.addScalar(-R);
      this.box.max.addScalar(R);
      const triPt = this.triPt, capPt = this.capPt;
      let touched = false;
      bvh.shapecast({
        intersectsBounds: (b) => b.intersectsBox(this.box),
        intersectsTriangle: (tri) => {
          const d = tri.closestPointToSegment(this.seg, triPt, capPt);
          if (d < R) {
            const depth = R - d;
            const dir = capPt.sub(triPt).normalize();
            if (dir.y > WALKABLE) {
              // standing on walkable ground (also a slope): push straight up, so gravity does not
              // slide the capsule down along the slope's normal
              const up = Math.min(depth / dir.y, R);
              this.seg.start.y += up;
              this.seg.end.y += up;
            } else {
              this.seg.start.addScaledVector(dir, depth);
              this.seg.end.addScaledVector(dir, depth);
            }
            touched = true;
          }
        },
      });
      if (touched) {
        this.seg.end.applyMatrix4(c.mesh.matrixWorld);
        this.pos.set(this.seg.end.x, this.seg.end.y - RADIUS, this.seg.end.z);
      }
    }
  }

  private camTarget = new THREE.Vector3();
  private camWant = new THREE.Vector3();
  private camWas = new THREE.Vector3();    // where it wanted to be the frame before
  private camOn = false;
  private tC = new THREE.Vector3();
  private tD = new THREE.Vector3();
  /** The building the camera must stay in (its frame, and its inside there: x, y), while the player is in the dormitories. */
  camRoom: { inv: THREE.Matrix4; box: THREE.Box3 } | null = null;

  /**
   * The nearest thing the camera's ray meets, from either side: window panes, glass doors and the like are modelled from outside only, and the view
   * went out through them when one stood with one's back to a window.
   */
  private firstHit(world: THREE.Mesh[], side = BOTH_SIDES) {
    let best: THREE.Intersection | undefined;
    for (const m of world) {
      const own = m.material;
      m.material = side;
      const hit = this.ray.intersectObject(m, false)[0];
      m.material = own;
      if (hit && (!best || hit.distance < best.distance)) best = hit;
    }
    return best;
  }
  private hitRay = new THREE.Vector3();
  private hitFrom = new THREE.Vector3();
  /**
   * How far back the camera may go so that the player is not hidden whole (head, chest, shoulders and hips all behind something): by a mirror, a
   * board, a high cabinet, a shut door, the edge of a wall beside a door. What hides only a part, a lamp, a plant or a chair's back, may
   * pass before the view. Walls count only from the side they are drawn on. After each step forward it is looked at again: there may be a next thing.
   */
  private unhidden(back: THREE.Vector3, dist: number, walls: THREE.Mesh[]) {
    if (this.seat) return dist;
    const L = this.things;
    L.length = 0;
    for (const c of this.near) if ((c.furniture || c.leaf) && !c.off) L.push(c.mesh);
    const sx = Math.cos(this.yaw) * 0.2, sz = -Math.sin(this.yaw) * 0.2;
    while (dist > 0.1) {
      let least = Infinity;
      for (const [side, up] of BODY) {
        const o = this.hitFrom.set(this.pos.x + sx * side, this.pos.y + up, this.pos.z + sz * side);
        const d = this.hitRay.copy(this.camTarget).addScaledVector(back, dist).sub(o), far = d.length();
        this.ray.set(o, d.divideScalar(far));
        this.ray.far = far;
        const thing = this.firstHit(L), wall = this.firstHit(walls, FROM_BEHIND);
        const hit = thing && wall ? (thing.distance < wall.distance ? thing : wall) : thing ?? wall;
        if (!hit) return dist;
        least = Math.min(least, hit.point.sub(this.camTarget).dot(back));
      }
      dist = Math.max(0.1, Math.min(dist, least) - 0.25);
    }
    return dist;
  }
  private things: THREE.Mesh[] = [];

  private updateCamera(dt: number, camera: THREE.PerspectiveCamera, world: THREE.Mesh[]) {
    const cp = Math.cos(this.pitch);
    const dir = this.tA.set(-Math.sin(this.yaw) * cp, Math.sin(this.pitch), -Math.cos(this.yaw) * cp);
    if (this.firstPerson) {
      this.camOn = false;
      camera.position.set(this.pos.x, this.pos.y + EYE - this.sitDrop, this.pos.z);
      camera.lookAt(this.tB.copy(camera.position).add(dir));
      return;
    }
    this.camTarget.set(this.pos.x, this.pos.y + 1.45 - this.sitDrop, this.pos.z);
    // keep the camera out of walls
    const back = this.tB.copy(dir).negate();
    this.ray.set(this.camTarget, back);
    this.ray.far = this.camDist;
    this.ray.firstHitOnly = true;
    const hit = this.firstHit(world);
    let dist = hit ? Math.max(0.4, hit.distance - 0.25) : this.camDist;
    if (this.camRoom) {                                          // (window glass is one-sided: the ray goes out through it)
      const o = this.tC.copy(this.camTarget).applyMatrix4(this.camRoom.inv), b = this.camRoom.box;
      const d = this.tD.copy(back).transformDirection(this.camRoom.inv);
      for (const a of ['x', 'y'] as const) {
        if (Math.abs(d[a]) > 1e-4) dist = Math.min(dist, Math.max(0.4, ((d[a] > 0 ? b.max[a] : b.min[a]) - o[a]) / d[a]));
      }
    }
    dist = this.unhidden(back, dist, world);
    if (dist < 0.35) this.avatar.group.visible = false;          // (one's back right against it: seen from the eyes)
    this.camWant.copy(this.camTarget).addScaledVector(back, dist);
    // follow softly: the exact answer for a spring-less pull towards a place that moves evenly during the frame. (The usual
    // lerp by dt * 18 trails further behind on short frames than on long ones: with uneven frames the view jerked back and
    // forth by centimetres while walking.)
    const was = this.camWas, k = CAM_K * dt;
    if (!this.camOn || was.distanceTo(this.camWant) > 4 || camera.position.distanceTo(this.camWant) > 4) camera.position.copy(this.camWant);
    else if (k > 1e-6) {
      const left = Math.exp(-k), c = this.tC.subVectors(this.camWant, was).divideScalar(k);
      camera.position.sub(was).add(c).multiplyScalar(left).add(this.camWant).sub(c);
    }
    was.copy(this.camWant);
    this.camOn = true;
    camera.lookAt(this.camTarget);
  }
}
