import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { DEFAULT_PROFILE, HAIR_COLORS, type Look } from './profile';

/**
 * The player: an original stylised student (no real person's face) in the school uniform from the owner's
 * photos refs/uniform/ (2026-12-11): navy jacket with a stand-up collar edged in white, three white/grey
 * stripes across the chest and a white lower half, centre zip, the round badge on the left chest, navy
 * sleeves with white cuffs; navy trousers with white side stripes; white trainers.
 * GUESS: the back of the jacket (taken to match the front, without zip and badge).
 * The parts that swing (legs, arms) pivot at the hip / shoulder: player.ts animates their rotation.x.
 * Looks (menu → 角色): boy or girl in the same uniform (owner), three hairstyles each, three hair colours.
 * A girl is a little narrower in the shoulders, with a touch of lashes; everything else is shared.
 */

const NAVY = '#1c2742';
const WHITE = '#eef0f1';
const GREY = '#8d96a3';

function canvasTex(w: number, h: number, draw: (x: CanvasRenderingContext2D) => void) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  draw(c.getContext('2d')!);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

/** Jacket body panel. front: zip + badge; the stripes sit at the same height all round. */
export function jacketTex(front: boolean, badge?: HTMLImageElement) {
  return canvasTex(256, 320, (x) => {
    const W = 256, H = 320;
    const band = (y0: number, y1: number, c: string) => { x.fillStyle = c; x.fillRect(0, y0 * H, W, (y1 - y0) * H); };
    band(0, 1, WHITE);
    band(0, 0.3, NAVY);                                    // navy shoulders and chest
    band(0.30, 0.333, WHITE);                              // three stripes: white, grey, white, grey, white
    band(0.333, 0.352, GREY);
    band(0.352, 0.385, WHITE);
    band(0.385, 0.402, GREY);
    band(0.402, 0.44, WHITE);
    x.fillStyle = '#e3e6ea';                               // the white lower half, a touch darker
    x.fillRect(0, 0.44 * H, W, 0.56 * H);
    x.fillStyle = 'rgba(0,0,0,0.06)';                      // soft fold shading at the sides
    x.fillRect(0, 0, W * 0.06, H);
    x.fillRect(W * 0.94, 0, W * 0.06, H);
    if (front) {
      // open collar: white T-shirt showing in a small V
      x.fillStyle = WHITE;
      x.beginPath();
      x.moveTo(W * 0.42, 0);
      x.lineTo(W * 0.58, 0);
      x.lineTo(W * 0.5, H * 0.1);
      x.closePath();
      x.fill();
      x.fillStyle = '#2a3554';                             // zip
      x.fillRect(W * 0.5 - 2.5, H * 0.09, 5, H * 0.91);
      x.fillStyle = '#c9ccd1';
      x.fillRect(W * 0.5 - 1, H * 0.09, 2, H * 0.91);
      // badge on the wearer's left chest (the viewer's right)
      const bx = W * 0.72, by = H * 0.16, r = W * 0.075;
      x.fillStyle = WHITE;
      x.beginPath();
      x.arc(bx, by, r, 0, Math.PI * 2);
      x.fill();
      if (badge && badge.complete && badge.naturalWidth) {
        x.save();
        x.beginPath();
        x.arc(bx, by, r * 0.92, 0, Math.PI * 2);
        x.clip();
        x.drawImage(badge, bx - r * 0.92, by - r * 0.92, r * 1.84, r * 1.84);
        x.restore();
      } else {
        x.strokeStyle = NAVY;
        x.lineWidth = 3;
        x.beginPath();
        x.arc(bx, by, r * 0.75, 0, Math.PI * 2);
        x.stroke();
      }
    }
  });
}

/** Trouser leg: navy, two white stripes down the outer side (outer = true for that face). */
export function trouserTex(outer: boolean) {
  return canvasTex(64, 256, (x) => {
    x.fillStyle = '#18223a';
    x.fillRect(0, 0, 64, 256);
    if (outer) {
      x.fillStyle = WHITE;
      x.fillRect(22, 0, 5, 256);
      x.fillRect(37, 0, 5, 256);
    }
  });
}

export interface Avatar {
  group: THREE.Group;
  legL: THREE.Group;     // hips
  legR: THREE.Group;
  kneeL: THREE.Group;
  kneeR: THREE.Group;
  armL: THREE.Group;     // shoulders
  armR: THREE.Group;
  elbowL: THREE.Group;
  elbowR: THREE.Group;
  head: THREE.Group;
}

/** Keep the part v0..v1 of a box's picture (a leg split at the knee keeps its stripes continuous). */
function vPart(geo: THREE.BufferGeometry, v0: number, v1: number) {
  const uv = geo.getAttribute('uv');
  for (let i = 0; i < uv.count; i++) uv.setY(i, v0 + uv.getY(i) * (v1 - v0));
  return geo;
}

/**
 * joints: knees and elbows that bend (the player and the NPCs, owner 2026-12-12). Without: the original
 * one-piece legs and arms; the knee / elbow groups are then empty pivots that change nothing.
 */
export function buildAvatar(look: Look = DEFAULT_PROFILE.look, joints = false): Avatar {
  const g = new THREE.Group();
  const girl = look.gender === 'f';
  const tw = girl ? 0.43 : 0.46;                       // torso width
  const ax = girl ? 0.29 : 0.305;                      // shoulder pivots
  const lx = girl ? 0.1 : 0.105;                       // hip pivots
  const std = (o: THREE.MeshStandardMaterialParameters) =>
    new THREE.MeshStandardMaterial({ roughness: 0.8, envMapIntensity: 1, ...o });
  const col = (c: string | number, rough = 0.8) => std({ color: c, roughness: rough });
  const skin = col(0xe6bf9c, 0.7), hair = col((HAIR_COLORS[look.hairColor] ?? HAIR_COLORS.black)[0], 0.6), navy = col(NAVY, 0.75), white = col(WHITE, 0.7);
  const shoe = col(0xf2f2f0, 0.6), sole = col(0x9a9a98, 0.8), eye = col(0x141414, 0.4), brow = col(0x2a211a, 0.7);
  const lip = col(0xc58f7c, 0.7);
  // what each material is (npc/body.ts bakes the NPCs from this same figure: cloth can be recoloured,
  // hair takes its colour per person, textured faces go to an atlas)
  for (const [m, kind] of [[skin, 'skin'], [hair, 'hair'], [navy, 'cloth'], [white, 'cloth'], [shoe, 'shoe'],
    [sole, 'shoe'], [eye, 'face'], [brow, 'face'], [lip, 'face']] as const) m.userData.kind = kind;

  const badge = new Image();
  const front = std({ map: jacketTex(true) });
  badge.onload = () => { front.map = jacketTex(true, badge); front.needsUpdate = true; };
  badge.src = './assets/ui/badge.png';
  front.userData = { kind: 'cloth', tex: 'front' };
  const side = std({ map: jacketTex(false) });
  side.userData = { kind: 'cloth', tex: 'side' };
  const back = side;
  const topBot = navy;
  const mesh = (geo: THREE.BufferGeometry, m: THREE.Material | THREE.Material[]) => {
    const o = new THREE.Mesh(geo, m);
    o.castShadow = true;
    return o;
  };
  const rbox = (w: number, h: number, d: number, r: number) => new RoundedBoxGeometry(w, h, d, 2, r);

  // ---- legs (pivot at the hip): trousers with side stripes, white trainers
  const legOuterL = std({ map: trouserTex(true) }), legPlain = std({ map: trouserTex(false) });
  legOuterL.userData = { kind: 'trouser', tex: 'legOuter' };
  legPlain.userData = { kind: 'trouser', tex: 'legPlain' };
  // legs: hip pivot (thigh) and knee pivot (shin, shoe); a short cylinder fills the knee when it bends
  const leg = (x: number, outerIsPlusX: boolean) => {
    const p = new THREE.Group();
    p.position.set(x, 0.86, 0);
    // box faces: +x, -x, +y, -y, +z (back), -z (front)
    const mats = outerIsPlusX ? [legOuterL, legPlain, navy, navy, legPlain, legPlain]
      : [legPlain, legOuterL, navy, navy, legPlain, legPlain];
    if (!joints) {                                   // the original leg: one piece, hip pivot only
      const l = mesh(rbox(0.19, 0.8, 0.21, 0.05), mats);
      l.position.y = -0.4;
      const s = mesh(rbox(0.2, 0.1, 0.32, 0.04), shoe);
      s.position.set(0, -0.82, -0.045);
      const so = mesh(new THREE.BoxGeometry(0.205, 0.03, 0.325), sole);
      so.position.set(0, -0.865, -0.045);
      const k = new THREE.Group();
      k.position.y = -0.42;
      p.add(l, s, so, k);
      g.add(p);
      return { p, k };
    }
    const th = mesh(vPart(rbox(0.19, 0.42, 0.21, 0.05), 0.475, 1), mats);      // upper part of the picture
    th.position.y = -0.21;
    const kc = mesh(new THREE.CylinderGeometry(0.098, 0.098, 0.186, 14).rotateZ(Math.PI / 2), navy);
    kc.position.y = -0.42;
    const k = new THREE.Group();
    k.position.y = -0.42;
    const sh = mesh(vPart(rbox(0.19, 0.38, 0.21, 0.05), 0, 0.475), mats);
    sh.position.y = -0.19;
    const s = mesh(rbox(0.2, 0.1, 0.32, 0.04), shoe);
    s.position.set(0, -0.4, -0.045);
    const so = mesh(new THREE.BoxGeometry(0.205, 0.03, 0.325), sole);
    so.position.set(0, -0.445, -0.045);
    k.add(sh, s, so);
    p.add(th, kc, k);
    g.add(p);
    return { p, k };
  };
  const { p: legL, k: kneeL } = leg(-lx, false);
  const { p: legR, k: kneeR } = leg(lx, true);

  // ---- torso: jacket (front with zip and badge), collar, hem
  const torso = mesh(rbox(tw, 0.6, 0.25, 0.06), [side, side, topBot, white, back, front]);
  torso.position.y = 1.15;
  const hem = mesh(rbox(tw + 0.01, 0.05, 0.26, 0.02), white);
  hem.position.y = 0.87;
  const collar = mesh(new THREE.CylinderGeometry(0.11, 0.125, 0.07, 16, 1, true), navy);
  collar.position.y = 1.47;
  (collar.material as THREE.MeshStandardMaterial).side = THREE.DoubleSide;
  const collarEdge = mesh(new THREE.TorusGeometry(0.11, 0.008, 6, 20), white);
  collarEdge.rotation.x = Math.PI / 2;
  collarEdge.position.y = 1.505;
  const neck = mesh(new THREE.CylinderGeometry(0.06, 0.065, 0.1, 12), skin);
  neck.position.y = 1.48;

  // ---- arms: shoulder pivot (upper sleeve), elbow pivot (forearm, white cuff, hand)
  const arm = (x: number) => {
    const p = new THREE.Group();
    p.position.set(x, 1.41, 0);
    if (!joints) {                                   // the original arm: one piece, shoulder pivot only
      const sl = mesh(rbox(0.14, 0.58, 0.15, 0.05), navy);
      sl.position.y = -0.27;
      const cuff = mesh(rbox(0.145, 0.04, 0.155, 0.015), white);
      cuff.position.y = -0.54;
      const hand = mesh(rbox(0.1, 0.12, 0.11, 0.04), skin);
      hand.position.y = -0.63;
      const e = new THREE.Group();
      e.position.y = -0.3;
      p.add(sl, cuff, hand, e);
      g.add(p);
      return { p, e };
    }
    const up = mesh(rbox(0.14, 0.32, 0.15, 0.05), navy);
    up.position.y = -0.14;
    const ec = mesh(new THREE.CylinderGeometry(0.068, 0.068, 0.136, 12).rotateZ(Math.PI / 2), navy);
    ec.position.y = -0.3;
    const e = new THREE.Group();
    e.position.y = -0.3;
    const fo = mesh(rbox(0.14, 0.255, 0.15, 0.05), navy);
    fo.position.y = -0.1275;
    const cuff = mesh(rbox(0.145, 0.04, 0.155, 0.015), white);
    cuff.position.y = -0.24;
    const hand = mesh(rbox(0.1, 0.12, 0.11, 0.04), skin);
    hand.position.y = -0.33;
    e.add(fo, cuff, hand);
    p.add(up, ec, e);
    g.add(p);
    return { p, e };
  };
  const { p: armL, e: elbowL } = arm(-ax);
  const { p: armR, e: elbowR } = arm(ax);

  // ---- head: face, ears, eyes, brows, mouth, short hair with a fringe
  const head = new THREE.Group();
  head.position.y = 1.49;
  const face = mesh(rbox(0.3, 0.32, 0.29, 0.08), skin);
  face.position.y = 0.17;
  const earL = mesh(rbox(0.04, 0.08, 0.06, 0.015), skin), earR = earL.clone();
  earL.position.set(-0.155, 0.16, 0.01);
  earR.position.set(0.155, 0.16, 0.01);
  const hairParts = buildHair(look.hair, hair, mesh, rbox);
  const e1 = mesh(rbox(0.045, 0.05, 0.012, 0.01), eye), e2 = e1.clone();
  e1.position.set(-0.07, 0.19, -0.149);
  e2.position.set(0.07, 0.19, -0.149);
  const b1 = mesh(new THREE.BoxGeometry(0.07, 0.014, 0.01), brow), b2 = b1.clone();
  b1.position.set(-0.07, 0.235, -0.149);
  b2.position.set(0.07, 0.235, -0.149);
  const mouth = mesh(new THREE.BoxGeometry(0.07, 0.014, 0.01), lip);
  mouth.position.set(0, 0.085, -0.149);
  head.add(face, earL, earR, ...hairParts, e1, e2, b1, b2, mouth);
  if (girl) {                                          // a fine lash line over each eye
    const l1 = mesh(new THREE.BoxGeometry(0.056, 0.01, 0.01), eye), l2 = l1.clone();
    l1.position.set(-0.07, 0.218, -0.15);
    l2.position.set(0.07, 0.218, -0.15);
    head.add(l1, l2);
  }

  g.add(torso, hem, collar, collarEdge, neck, head);
  return { group: g, legL, legR, kneeL, kneeR, armL, armR, elbowL, elbowR, head };
}

type MeshFn = (geo: THREE.BufferGeometry, m: THREE.Material | THREE.Material[]) => THREE.Mesh;
type RBox = (w: number, h: number, d: number, r: number) => THREE.BufferGeometry;

/** Hair pieces in head space (face centre y 0.17, front face z -0.145, back +0.145). */
function buildHair(style: string, m: THREE.Material, mesh: MeshFn, rbox: RBox): THREE.Object3D[] {
  const at = (geo: THREE.BufferGeometry, x: number, y: number, z: number, rx = 0, rz = 0) => {
    const o = mesh(geo, m);
    o.position.set(x, y, z);
    o.rotation.set(rx, 0, rz);
    return o;
  };
  const sides = (h: number, d: number, y: number, z: number) => [
    at(rbox(0.03, h, d, 0.012), -0.152, y, z), at(rbox(0.03, h, d, 0.012), 0.152, y, z)];
  switch (style) {
    case 'buzz':                                       // 寸头: a close crop, no fringe
      return [at(rbox(0.31, 0.08, 0.3, 0.04), 0, 0.3, 0.005), at(rbox(0.31, 0.14, 0.05, 0.02), 0, 0.24, 0.128),
        ...sides(0.08, 0.2, 0.26, 0.03)];
    case 'side':                                       // 偏分: more volume, the fringe swept to one side
      return [at(rbox(0.325, 0.15, 0.315, 0.06), 0, 0.32, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        at(rbox(0.2, 0.07, 0.05, 0.02), 0.045, 0.285, -0.137, 0, -0.18),
        at(rbox(0.1, 0.05, 0.045, 0.02), -0.1, 0.3, -0.135, 0, 0.1), ...sides(0.13, 0.2, 0.24, 0.03)];
    case 'pony': {                                     // 马尾: full bangs, tied at the back
      const band = at(new THREE.CylinderGeometry(0.035, 0.035, 0.03, 10), 0, 0.27, 0.17, Math.PI / 2);
      return [at(rbox(0.32, 0.13, 0.31, 0.06), 0, 0.315, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        at(rbox(0.29, 0.06, 0.05, 0.02), 0, 0.272, -0.135), ...sides(0.16, 0.2, 0.22, 0.03), band,
        at(rbox(0.07, 0.3, 0.07, 0.03), 0, 0.12, 0.2, 0.22)];
    }
    case 'bob':                                        // 齐耳短发: bangs, straight to the jaw
      return [at(rbox(0.33, 0.13, 0.32, 0.06), 0, 0.315, 0.005), at(rbox(0.33, 0.28, 0.08, 0.04), 0, 0.19, 0.12),
        at(rbox(0.29, 0.06, 0.05, 0.02), 0, 0.272, -0.135), ...sides(0.26, 0.26, 0.17, 0.01)];
    case 'long':                                       // 披肩长发: bangs, falling past the shoulders at the back
      return [at(rbox(0.33, 0.13, 0.32, 0.06), 0, 0.315, 0.005), at(rbox(0.34, 0.56, 0.08, 0.04), 0, 0.05, 0.13),
        at(rbox(0.29, 0.06, 0.05, 0.02), 0, 0.272, -0.135), ...sides(0.36, 0.24, 0.12, 0.02)];
    default:                                           // 短碎发 (the original look)
      return [at(rbox(0.32, 0.13, 0.31, 0.06), 0, 0.315, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        at(rbox(0.29, 0.06, 0.05, 0.02), 0, 0.275, -0.135), ...sides(0.12, 0.2, 0.24, 0.03)];
  }
}

/** Free the GPU buffers and textures of an avatar that is being replaced. */
export function disposeAvatar(a: Avatar) {
  a.group.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.dispose();
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
      (mat as THREE.MeshStandardMaterial).map?.dispose();
      mat.dispose();
    }
  });
}
