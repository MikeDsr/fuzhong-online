import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { Frame } from './input';
import type { Collider } from './world';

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

/** Original blocky student avatar in a blue-and-white school tracksuit. */
function buildAvatar() {
  const g = new THREE.Group();
  const mat = (c: number) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.85, envMapIntensity: 1 });
  const skin = mat(0xe8c4a2), blue = mat(0x0f3270), white = mat(0xf1f1ee), hair = mat(0x1b1612),
    pants = mat(0x141c38), shoe = mat(0xeeeeee), eye = mat(0x1a1a1a);
  const box = (w: number, h: number, d: number, m: THREE.Material) => {
    const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    b.castShadow = true;
    return b;
  };
  // limbs pivot at the top so they swing naturally
  const limb = (w: number, h: number, d: number, m: THREE.Material, x: number, y: number, cuff?: THREE.Material) => {
    const pivot = new THREE.Group();
    pivot.position.set(x, y, 0);
    const b = box(w, h, d, m);
    b.position.y = -h / 2;
    pivot.add(b);
    if (cuff) {
      const c = box(w * 1.02, h * 0.18, d * 1.02, cuff);
      c.position.y = -h * 0.91;
      pivot.add(c);
    }
    g.add(pivot);
    return pivot;
  };
  const legL = limb(0.2, 0.78, 0.22, pants, -0.11, 0.82, shoe);
  const legR = limb(0.2, 0.78, 0.22, pants, 0.11, 0.82, shoe);
  const torso = box(0.46, 0.62, 0.26, blue);
  torso.position.y = 1.13;
  const stripe = box(0.465, 0.2, 0.265, white);
  stripe.position.y = 1.3;
  const armL = limb(0.15, 0.62, 0.17, blue, -0.31, 1.42, skin);
  const armR = limb(0.15, 0.62, 0.17, blue, 0.31, 1.42, skin);
  const head = new THREE.Group();
  head.position.y = 1.44;
  const face = box(0.34, 0.34, 0.32, skin);
  face.position.y = 0.17;
  const hairTop = box(0.36, 0.1, 0.34, hair);
  hairTop.position.y = 0.35;
  const hairBack = box(0.36, 0.22, 0.06, hair);
  hairBack.position.set(0, 0.24, 0.15);
  const e1 = box(0.05, 0.05, 0.01, eye), e2 = box(0.05, 0.05, 0.01, eye);
  e1.position.set(-0.08, 0.2, -0.161);
  e2.position.set(0.08, 0.2, -0.161);
  head.add(face, hairTop, hairBack, e1, e2);
  g.add(torso, stripe, head);
  return { group: g, legL, legR, armL, armR, head };
}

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
  avatar = buildAvatar();
  shadow = blobShadow();
  private facing = 0;
  private phase = 0;
  private camDist = 3.4;

  // scratch
  private seg = new THREE.Line3();
  private box = new THREE.Box3();
  private inv = new THREE.Matrix4();
  private tA = new THREE.Vector3();
  private tB = new THREE.Vector3();
  private ray = new THREE.Raycaster();

  constructor(scene: THREE.Scene, spawn: THREE.Vector3, yaw: number) {
    this.pos.copy(spawn);
    this.yaw = this.facing = yaw;
    scene.add(this.avatar.group, this.shadow);
  }

  update(dt: number, f: Frame, colliders: Collider[], camera: THREE.PerspectiveCamera) {
    // look
    const sens = 0.0023;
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
    a.group.rotation.y = this.facing;
    const moving = len > 0.05 && this.onGround ? speed : 0;
    this.phase += dt * (moving ? 2.6 + moving * 1.6 : 0);
    const amp = moving ? Math.min(0.9, 0.35 + moving * 0.12) : 0;
    const s = Math.sin(this.phase) * amp;
    const k = Math.min(1, dt * 10);
    a.legL.rotation.x += (s - a.legL.rotation.x) * k;
    a.legR.rotation.x += (-s - a.legR.rotation.x) * k;
    a.armL.rotation.x += (-s * 0.8 - a.armL.rotation.x) * k;
    a.armR.rotation.x += (s * 0.8 - a.armR.rotation.x) * k;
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
