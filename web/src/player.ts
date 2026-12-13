import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { Frame } from './input';
import type { Collider } from './world';
import { buildAvatar, disposeAvatar, type Avatar } from './avatar';
import type { Look } from './profile';
import { gait, newJoints } from './gait';

const RADIUS = 0.28;
const HEIGHT = 1.72;
const EYE = 1.6;
const WALK = 4.6;     // owner: normal walking as fast as the old run
const RUN = 7.5;
const GRAVITY = -22;
const JUMP_V = 6.2;
const STEP = 0.45;     // walk up kerbs and steps up to this height (the 主席台 tiers are 0.4 m)
const STEP_N = 6;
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

  constructor(private scene: THREE.Scene, spawn: THREE.Vector3, yaw: number, look?: Look) {
    this.avatar = buildAvatar(look, true);
    this.pos.copy(spawn);
    this.yaw = this.facing = yaw;
    scene.add(this.avatar.group, this.shadow);
  }

  /** Swap the avatar for another look (menu → 角色); position, facing and pose carry over. */
  setLook(look: Look) {
    const old = this.avatar;
    const a = buildAvatar(look, true);
    a.group.position.copy(old.group.position);
    a.group.rotation.copy(old.group.rotation);
    a.group.visible = old.group.visible;
    for (const k of ['legL', 'legR', 'kneeL', 'kneeR', 'armL', 'armR', 'elbowL', 'elbowR'] as const) a[k].rotation.copy(old[k].rotation);
    this.scene.remove(old.group);
    disposeAvatar(old);
    this.scene.add(a.group);
    this.avatar = a;
  }

  update(dt: number, f: Frame, colliders: Collider[], camera: THREE.PerspectiveCamera) {
    // look
    const sens = 0.0023 * this.sens;
    this.yaw -= f.lookDX * sens;
    this.pitch = THREE.MathUtils.clamp(this.pitch - f.lookDY * sens, -1.35, 1.2);
    if (f.toggleView) this.firstPerson = !this.firstPerson;

    // horizontal movement relative to camera yaw
    const len = Math.min(1, Math.hypot(f.moveX, f.moveY));
    const speed = (f.run ? RUN : WALK) * len;
    const sy = Math.sin(this.yaw), cy = Math.cos(this.yaw);
    const fx = -sy, fz = -cy; // forward
    const rx = cy, rz = -sy; // right
    let mx = 0, mz = 0;
    if (len > 0.05) {
      const n = Math.hypot(f.moveX, f.moveY);
      mx = (fx * f.moveY + rx * f.moveX) / n;
      mz = (fz * f.moveY + rz * f.moveX) / n;
    }
    if (f.jump && this.onGround) { this.vel.y = JUMP_V; this.onGround = false; }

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
    this.phase += dt * (moving ? 2.6 + moving * 1.6 : 0);
    this.idle += dt;
    const j = this.joints;
    if (moving) {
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
    const hit = this.ray.intersectObject(colliders[0].mesh, false)[0];
    this.shadow.visible = !!hit && !this.firstPerson;
    if (hit) {
      this.shadow.position.set(this.pos.x, hit.point.y + 0.015, this.pos.z);
      const fade = THREE.MathUtils.clamp(1 - (this.pos.y - hit.point.y) / 3, 0.2, 1);
      this.shadow.scale.setScalar(fade);
    }

    this.updateCamera(dt, camera, colliders[0].mesh);
  }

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
    this.pos.x += dx * k;
    this.pos.z += dz * k;
    this.collide(colliders);
    if (Math.hypot(this.pos.x - from.x, this.pos.z - from.z) <= got + want * 0.3) { this.pos.copy(this.stepRes); return; }
    for (let n = 0; n <= STEP_N + 1; n++) {
      const y = this.pos.y;
      this.pos.y -= inc;
      this.collide(colliders);
      if (this.pos.y > y - inc * 0.5) break;      // landed
    }
    const top = this.pos.y;
    if (top < from.y + 0.02) { this.pos.copy(this.stepRes); return; }   // nothing to step onto
    // keep the normal stride, lifted onto the step (the edge is then below the capsule's round bottom)
    this.pos.set(from.x + dx, top, from.z + dz);
    this.vel.y = 0;
  }

  private collide(colliders: Collider[]) {
    for (const c of colliders) {
      const bvh = (c.mesh.geometry as any).boundsTree as MeshBVH;
      this.inv.copy(c.mesh.matrixWorld).invert();
      this.seg.start.set(this.pos.x, this.pos.y + HEIGHT - RADIUS, this.pos.z).applyMatrix4(this.inv);
      this.seg.end.set(this.pos.x, this.pos.y + RADIUS, this.pos.z).applyMatrix4(this.inv);
      this.box.makeEmpty().expandByPoint(this.seg.start).expandByPoint(this.seg.end);
      this.box.min.addScalar(-RADIUS);
      this.box.max.addScalar(RADIUS);
      const triPt = new THREE.Vector3(), capPt = new THREE.Vector3();
      let touched = false;
      bvh.shapecast({
        intersectsBounds: (b) => b.intersectsBox(this.box),
        intersectsTriangle: (tri) => {
          const d = tri.closestPointToSegment(this.seg, triPt, capPt);
          if (d < RADIUS) {
            const depth = RADIUS - d;
            const dir = capPt.sub(triPt).normalize();
            if (dir.y > WALKABLE) {
              // standing on walkable ground (also a slope): push straight up, so gravity does not
              // slide the capsule down along the slope's normal
              const up = Math.min(depth / dir.y, RADIUS);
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

  private updateCamera(dt: number, camera: THREE.PerspectiveCamera, world: THREE.Mesh) {
    const cp = Math.cos(this.pitch);
    const dir = this.tA.set(-Math.sin(this.yaw) * cp, Math.sin(this.pitch), -Math.cos(this.yaw) * cp);
    if (this.firstPerson) {
      camera.position.set(this.pos.x, this.pos.y + EYE, this.pos.z);
      camera.lookAt(this.tB.copy(camera.position).add(dir));
      return;
    }
    this.camTarget.set(this.pos.x, this.pos.y + 1.5, this.pos.z);
    // keep the camera out of walls
    const back = this.tB.copy(dir).negate();
    this.ray.set(this.camTarget, back);
    this.ray.far = this.camDist;
    this.ray.firstHitOnly = true;
    const hit = this.ray.intersectObject(world, false)[0];
    const dist = hit ? Math.max(0.4, hit.distance - 0.25) : this.camDist;
    this.camWant.copy(this.camTarget).addScaledVector(back, dist);
    camera.position.lerp(this.camWant, Math.min(1, dt * 18));
    if (camera.position.distanceTo(this.camWant) > 4) camera.position.copy(this.camWant);
    camera.lookAt(this.camTarget);
  }
}
