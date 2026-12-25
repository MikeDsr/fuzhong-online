import * as THREE from 'three';
import * as BufferGeometryUtils from 'three/examples/jsm/utils/BufferGeometryUtils.js';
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
/** Size of the people in the world (player and NPCs) relative to the model below. The figure is built with a
 * big head and wide body; at 1.0 it stands 1.90 m with its hair and made the classrooms look like a doll's
 * house (owner 2026-12-18): 0.95 gives about 1.80 m (0.9 was too small). The mini-games and the menu's preview keep 1.0. */
export const FIG_SCALE = 0.95;

export function buildAvatar(look: Look = DEFAULT_PROFILE.look, joints = false): Avatar {
  const g = new THREE.Group();
  const girl = look.gender === 'f';
  const tw = girl ? 0.43 : 0.46;                       // torso width
  const ax = girl ? 0.29 : 0.305;                      // shoulder pivots
  const lx = girl ? 0.1 : 0.105;                       // hip pivots
  const std = (o: THREE.MeshStandardMaterialParameters) =>
    new THREE.MeshStandardMaterial({ roughness: 0.8, envMapIntensity: 1, ...o });
  const col = (c: string | number, rough = 0.8) => std({ color: c, roughness: rough });
  // boys a touch more tanned, girls a touch fairer (owner 2026-12-21: boys masculine, girls soft)
  const skin = col(girl ? 0xeec7a8 : 0xe0b591, 0.7), hair = col((HAIR_COLORS[look.hairColor] ?? HAIR_COLORS.black)[0], 0.6), navy = col(NAVY, 0.75), white = col(WHITE, 0.7);
  const shoe = col(0xf2f2f0, 0.6), sole = col(0x9a9a98, 0.8), eye = col(0x141414, 0.4), brow = col(0x2a211a, 0.7);
  const lip = col(girl ? 0xc8645f : 0xa86a5c, 0.6), blush = col(0xebb9a5, 0.8);   // only a little warmer than the skin (owner: subtle)
  // eyes (2026-12-21, owner: make the figure look nicer): white, a dark brown iris, a small catch light
  const sclera = col(0xf3efe8, 0.35), iris = col(0x2a1b12, 0.25), glint = col(0xffffff, 0.2);
  // what each material is (npc/body.ts bakes the NPCs from this same figure: cloth can be recoloured,
  // hair takes its colour per person, textured faces go to an atlas)
  for (const [m, kind] of [[skin, 'skin'], [hair, 'hair'], [navy, 'cloth'], [white, 'cloth'], [shoe, 'shoe'],
    [sole, 'shoe'], [eye, 'face'], [brow, 'face'], [lip, 'face'], [sclera, 'face'], [iris, 'face'],
    [glint, 'face'], [blush, 'face']] as const) m.userData.kind = kind;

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
  const hairParts = buildHair(look.hair, hair, skin, mesh, rbox);
  // Face (owner 2026-12-21: nicer; boys masculine, girls soft). Layers stand out from the face's front
  // (z -0.145) one above the other, so nothing is coplanar (no z-fighting).
  // eyes: white, a dark brown iris, catch light(s), a dark upper lid line. Boys narrower, girls bigger and
  // rounder with lashes that flick out at the corners.
  const ew = girl ? 0.056 : 0.054, eh = girl ? 0.05 : 0.036, ey = girl ? 0.186 : 0.188;
  const faceParts: THREE.Object3D[] = [];
  const box = (w: number, h: number, d: number, m: THREE.Material, x: number, y: number, z: number, rz = 0) => {
    const o = mesh(new THREE.BoxGeometry(w, h, d), m);
    o.position.set(x, y, z);
    o.rotation.z = rz;
    faceParts.push(o);
    return o;
  };
  for (const sx of [-1, 1]) {
    const x = sx * 0.07;
    box(ew, eh, 0.012, sclera, x, ey, -0.145);                                        // front z -0.151
    box(girl ? 0.032 : 0.028, eh - 0.003, 0.012, iris, x + sx * 0.002, ey - 0.001, -0.148);  // -0.154
    box(girl ? 0.011 : 0.008, girl ? 0.011 : 0.008, 0.006, glint, x + sx * 0.008, ey + eh * 0.24, -0.1525);
    if (girl) box(0.005, 0.005, 0.006, glint, x - sx * 0.006, ey - eh * 0.25, -0.1525);
    box(ew + 0.006, girl ? 0.01 : 0.008, 0.014, eye, x, ey + eh / 2 + 0.002, -0.146);   // upper lid
    if (girl) box(0.016, 0.008, 0.014, eye, x + sx * (ew / 2 + 0.004), ey + eh / 2 + 0.006, -0.146, sx * 0.6);  // lash flick
  }
  // brows: boys thick, straight and a little lower; girls fine, higher, gently arched (outer ends down)
  for (const sx of [-1, 1]) {
    if (girl) {
      box(0.036, 0.01, 0.01, brow, sx * 0.058, 0.25, -0.149, sx * 0.1);
      box(0.03, 0.009, 0.01, brow, sx * 0.087, 0.246, -0.1492, -sx * 0.25);
    } else {
      box(0.072, 0.02, 0.01, brow, sx * 0.07, 0.237, -0.149, -sx * 0.04);
    }
  }
  // a small, low nose: just a slight bump that catches the light (owner: the first, bigger one looked odd)
  const nose = mesh(girl ? rbox(0.022, 0.024, 0.013, 0.006) : rbox(0.026, 0.03, 0.016, 0.007), skin);
  nose.position.set(0, 0.128, -0.146);
  faceParts.push(nose);
  // mouth (owner: the flat block looked odd): a thin line turning up a little at the corners, a gentle smile
  const mw = girl ? 0.04 : 0.05, mt = girl ? 0.011 : 0.009, my = girl ? 0.09 : 0.088;
  box(mw * 0.56, mt, 0.01, lip, 0, my, -0.149);
  for (const sx of [-1, 1]) box(mw * 0.3, mt, 0.01, lip, sx * mw * 0.36, my + 0.003, -0.1492, sx * 0.32);
  // girls: a faint blush on the cheeks
  if (girl) for (const sx of [-1, 1]) box(0.034, 0.012, 0.004, blush, sx * 0.092, 0.137, -0.1465);
  head.add(face, earL, earR, ...hairParts, ...faceParts);

  g.add(torso, hem, collar, collarEdge, neck, head);
  return { group: g, legL, legR, kneeL, kneeR, armL, armR, elbowL, elbowR, head };
}

type MeshFn = (geo: THREE.BufferGeometry, m: THREE.Material | THREE.Material[]) => THREE.Mesh;
type RBox = (w: number, h: number, d: number, r: number) => THREE.BufferGeometry;

/** Hair pieces in head space (face centre y 0.17, top 0.33, front face z -0.145, back +0.145, sides x ±0.15).
 * Owner 2026-12-21: nicer, and 短碎发 / 偏分 clearly different: 短碎发 a low crop with a jagged fringe of short
 * locks and a few tufts; 偏分 more height, a parting line (scalp) on one side and a big fringe swept across. The
 * girls' bangs are separate soft locks that stop above the brows. */
function buildHair(style: string, m: THREE.Material, scalp: THREE.Material, mesh: MeshFn, rbox: RBox): THREE.Object3D[] {
  const at = (geo: THREE.BufferGeometry, x: number, y: number, z: number, rx = 0, rz = 0, mat = m) => {
    const o = mesh(geo, mat);
    o.position.set(x, y, z);
    o.rotation.set(rx, 0, rz);
    return o;
  };
  const sides = (h: number, d: number, y: number, z: number) => [
    at(rbox(0.03, h, d, 0.012), -0.152, y, z), at(rbox(0.03, h, d, 0.012), 0.152, y, z)];
  // locks side by side across the forehead: [x, length, tilt]; tops at y top, front at z -0.16
  const locks = (top: number, w: number, ls: [number, number, number][], r = 0.02) =>
    ls.map(([x, h, rz], i) => at(rbox(w, h, 0.05 - (i % 2) * 0.006, r), x, top - h / 2, -0.135 + (i % 2) * 0.003, 0, rz));
  // the girls' bangs: five soft locks, the middle ones a little longer, all ending above the brows (y 0.255)
  const bangs = () => locks(0.312, 0.06, [[-0.122, 0.046, 0.1], [-0.064, 0.056, -0.05], [-0.005, 0.05, 0.06],
    [0.056, 0.058, -0.06], [0.118, 0.047, -0.1]], 0.01);
  // strands framing the face in front of the ears (bob, long)
  const frame = (h: number) => [at(rbox(0.035, h, 0.05, 0.015), -0.142, 0.3 - h / 2, -0.115),
    at(rbox(0.035, h, 0.05, 0.015), 0.142, 0.3 - h / 2, -0.115)];
  switch (style) {
    case 'buzz':                                       // 寸头: a close crop, no fringe
      return [at(rbox(0.31, 0.08, 0.3, 0.04), 0, 0.3, 0.005), at(rbox(0.31, 0.14, 0.05, 0.02), 0, 0.24, 0.128),
        ...sides(0.08, 0.2, 0.26, 0.03)];
    case 'side':                                       // 偏分: volume on top, parted on his right, swept across
      return [at(rbox(0.325, 0.15, 0.315, 0.06), 0, 0.325, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        // the parting: a line of scalp along the top, a little left of the middle (x -0.065)
        at(new THREE.BoxGeometry(0.01, 0.006, 0.2), -0.065, 0.4, -0.02, 0, 0, scalp),
        // the big side: a raised quiff over the right part of the top, sweeping down across the forehead
        at(rbox(0.21, 0.05, 0.24, 0.025), 0.045, 0.405, -0.01),
        at(rbox(0.25, 0.06, 0.05, 0.02), 0.035, 0.302, -0.138, 0, -0.2),
        at(rbox(0.08, 0.045, 0.045, 0.015), 0.135, 0.27, -0.132, 0, -0.4),
        // the short side of the parting
        at(rbox(0.07, 0.045, 0.045, 0.015), -0.115, 0.31, -0.133, 0, 0.1), ...sides(0.13, 0.2, 0.24, 0.03)];
    case 'pony': {                                     // 马尾: soft bangs, tied at the back, the tail tapering
      const band = at(new THREE.CylinderGeometry(0.035, 0.035, 0.03, 10), 0, 0.27, 0.17, Math.PI / 2);
      return [at(rbox(0.32, 0.13, 0.31, 0.06), 0, 0.315, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        ...bangs(), ...sides(0.16, 0.2, 0.22, 0.03), band,
        at(rbox(0.075, 0.18, 0.07, 0.03), 0, 0.17, 0.205, 0.22), at(rbox(0.055, 0.15, 0.055, 0.025), 0, 0.03, 0.235, 0.12)];
    }
    case 'bob':                                        // 齐耳短发: soft bangs, straight to the jaw
      return [at(rbox(0.33, 0.13, 0.32, 0.06), 0, 0.315, 0.005), at(rbox(0.33, 0.28, 0.08, 0.04), 0, 0.19, 0.12),
        ...bangs(), ...frame(0.2), ...sides(0.26, 0.26, 0.17, 0.01)];
    case 'long':                                       // 披肩长发: soft bangs, past the shoulders at the back
      return [at(rbox(0.33, 0.13, 0.32, 0.06), 0, 0.315, 0.005), at(rbox(0.34, 0.56, 0.08, 0.04), 0, 0.05, 0.13),
        ...bangs(), ...frame(0.3), ...sides(0.36, 0.24, 0.12, 0.02)];
    default:                                           // 短碎发: a low crop, a jagged fringe of short locks
      return [at(rbox(0.32, 0.11, 0.31, 0.05), 0, 0.318, 0.005), at(rbox(0.32, 0.2, 0.08, 0.04), 0, 0.23, 0.12),
        ...locks(0.318, 0.062, [[-0.125, 0.05, 0.16], [-0.075, 0.075, -0.1], [-0.022, 0.06, 0.14], [0.03, 0.08, -0.08],
          [0.08, 0.055, 0.12], [0.127, 0.065, -0.15]], 0.006),
        // a few tufts sticking up a little on top
        at(rbox(0.09, 0.035, 0.09, 0.015), -0.06, 0.375, -0.06, 0.15, 0.2),
        at(rbox(0.08, 0.03, 0.08, 0.015), 0.07, 0.373, -0.02, -0.1, -0.25),
        at(rbox(0.09, 0.03, 0.09, 0.015), 0.0, 0.372, 0.06, -0.2, 0.1),
        ...sides(0.12, 0.2, 0.24, 0.03)];
  }
}

/**
 * The same figure in a quarter of the draw calls (it was ~80 of the ~400 in a view: every box of the face, hair and shoes its own).
 * What hangs on one joint becomes one mesh per picture and one for all plain colours, with colour and roughness per vertex. The
 * joints stay, so it moves as before; nothing in the picture changes.
 */
export function fuse(a: Avatar): Avatar {
  const plain = new Map<THREE.Side, THREE.MeshStandardMaterial>();
  const plainMat = (side: THREE.Side) => {
    let m = plain.get(side);
    if (m) return m;
    plain.set(side, m = new THREE.MeshStandardMaterial({ vertexColors: true, envMapIntensity: 1, side }));
    m.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float rough;\nvarying float vRough;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRough = rough;');
      sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vRough;')
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = vRough;');
    };
    m.customProgramCacheKey = () => 'fused_avatar';
    return m;
  };
  for (const joint of [a.group, a.head, a.legL, a.legR, a.kneeL, a.kneeR, a.armL, a.armR, a.elbowL, a.elbowR]) {
    const by = new Map<THREE.Material, THREE.BufferGeometry[]>();
    for (const o of joint.children.filter((c) => (c as THREE.Mesh).isMesh) as THREE.Mesh[]) {
      o.updateMatrix();
      const g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(), mats = Array.isArray(o.material) ? o.material : [o.material];
      g.applyMatrix4(o.matrix);
      const all = [{ start: 0, count: g.attributes.position.count, materialIndex: 0 }];
      for (const r of Array.isArray(o.material) ? g.groups : all) {
        const m = mats[r.materialIndex ?? 0] as THREE.MeshStandardMaterial, p = new THREE.BufferGeometry();
        for (const k of m.map ? ['position', 'normal', 'uv'] : ['position', 'normal']) {
          const at = g.attributes[k];
          p.setAttribute(k, new THREE.BufferAttribute((at.array as Float32Array).slice(r.start * at.itemSize, (r.start + r.count) * at.itemSize), at.itemSize));
        }
        if (!m.map) {
          const c = new Float32Array(r.count * 3), q = new Float32Array(r.count).fill(m.roughness);
          for (let i = 0; i < r.count; i++) m.color.toArray(c, i * 3);
          p.setAttribute('color', new THREE.BufferAttribute(c, 3));
          p.setAttribute('rough', new THREE.BufferAttribute(q, 1));
        }
        const to = m.map ? m : plainMat(m.side);
        if (!by.has(to)) by.set(to, []);
        by.get(to)!.push(p);
      }
      joint.remove(o);
    }
    for (const [m, list] of by) joint.add(new THREE.Mesh(BufferGeometryUtils.mergeGeometries(list), m));
  }
  return a;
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
