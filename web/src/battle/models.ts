import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type { ItemKey, WeaponId } from './data';

/**
 * How the things of 和平附中 look (the numbers are in data.ts): water guns in the colours of the toy shop, and what else lies about.
 * All made of simple solids with a colour per vertex and one shared material, so a kind of thing is one draw call however many
 * lie on the campus. To give a weapon another look, change its function here; `HOLD` says where the hands and the eye go.
 * A gun points along -z, its grip at the origin, y up, in metres.
 */
type G = THREE.BufferGeometry;
const col = new THREE.Color();
function paint(g: G, c: number, gloss = 0.5): G {
  const o = g.index ? g.toNonIndexed() : g, n = o.attributes.position.count, a = new Float32Array(n * 3), r = new Float32Array(n);
  col.set(c);
  for (let i = 0; i < n; i++) { a[i * 3] = col.r; a[i * 3 + 1] = col.g; a[i * 3 + 2] = col.b; r[i] = gloss; }
  o.setAttribute('color', new THREE.BufferAttribute(a, 3));
  o.setAttribute('gloss', new THREE.BufferAttribute(r, 1));
  o.deleteAttribute('uv');
  return o;
}
const at = (g: G, x: number, y: number, z: number, rx = 0, ry = 0, rz = 0) => g.applyMatrix4(new THREE.Matrix4().compose(new THREE.Vector3(x, y, z),
  new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(1, 1, 1)));
const box = (w: number, h: number, d: number, c: number, x: number, y: number, z: number, r = 0.006, rx = 0, gloss = 0.5) =>
  at(paint(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.2, h / 2.2, d / 2.2)), c, gloss), x, y, z, rx);
/** A tube along z. */
const tube = (r0: number, r1: number, l: number, c: number, x: number, y: number, z: number, seg = 14, gloss = 0.5) =>
  at(paint(new THREE.CylinderGeometry(r1, r0, l, seg), c, gloss), x, y, z, -Math.PI / 2);
const ring = (r: number, t: number, c: number, x: number, y: number, z: number) => at(paint(new THREE.TorusGeometry(r, t, 6, 16), c, 0.5), x, y, z);
const ball = (r: number, c: number, x: number, y: number, z: number, sx = 1, sy = 1, sz = 1, gloss = 0.6) =>
  at(paint(new THREE.SphereGeometry(r, 16, 12).scale(sx, sy, sz), c, gloss), x, y, z);
/** A flat shape (side view: x = forward, y = up), w thick, with soft edges. */
function slab(pts: [number, number][], w: number, c: number, bevel = 0.004, gloss = 0.5, dx = 0): G {
  const s = new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)));
  const g = new THREE.ExtrudeGeometry(s, { depth: Math.max(0.001, w - bevel * 2), bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 2, curveSegments: 6 });
  g.translate(0, 0, -w / 2 + bevel);
  g.rotateY(Math.PI / 2);                              // the shape's x goes along -z (forward)
  g.translate(dx, 0, 0);
  return paint(g, c, gloss);
}
const join = (l: G[]) => {
  const g = mergeGeometries(l.map((o) => { if (!o.attributes.normal) o.computeVertexNormals(); return o; }), false)!;
  g.computeBoundingSphere();
  return g;
};

const BLUE = 0x1f7fd0, NAVY = 0x1c2f52, ORANGE = 0xff7a1a, YELLOW = 0xffc928, LIME = 0x7bc62d, TEAL = 0x16a39a, RED = 0xe23b33, WHITE = 0xf2f4f5, DARK = 0x23272e, GREY = 0x6d747e, STEEL = 0xaab2bb, WATER = 0x58bdf0;

export interface Hold {
  /** Right palm (always at the grip) and left palm, from the grip. */
  left: [number, number, number];
  sight: number;                       // height of the line of sight above the grip
  eye: number;                         // how far behind the grip the eye is when aiming (m)
  nozzle: [number, number, number];
  tank: { p: [number, number, number]; r: number; l: number; axis: 'x' | 'y' | 'z' } | null;    // the see-through tank with the water
  scopeAt: number;                     // where a sight is clipped on (z)
  one?: boolean;                       // held in one hand
}
export const HOLD: Record<WeaponId, Hold> = {
  pistol: { left: [-0.02, -0.03, 0.0], sight: 0.146, eye: 0.42, nozzle: [0, 0.06, -0.2], tank: { p: [0, 0.07, 0.045], r: 0.026, l: 0.07, axis: 'y' }, scopeAt: -0.02, one: true },
  smg: { left: [-0.01, 0.0, -0.25], sight: 0.13, eye: 0.24, nozzle: [0, 0.055, -0.42], tank: { p: [0, -0.075, -0.12], r: 0.027, l: 0.17, axis: 'y' }, scopeAt: -0.08 },
  ar: { left: [-0.01, 0.018, -0.36], sight: 0.143, eye: 0.24, nozzle: [0, 0.06, -0.66], tank: { p: [0, -0.07, -0.15], r: 0.034, l: 0.17, axis: 'y' }, scopeAt: -0.09 },
  shotgun: { left: [-0.01, 0.0, -0.36], sight: 0.108, eye: 0.27, nozzle: [0, 0.066, -0.68], tank: { p: [0, 0.012, -0.42], r: 0.027, l: 0.3, axis: 'z' }, scopeAt: -0.08 },
  dmr: { left: [-0.01, 0.018, -0.38], sight: 0.148, eye: 0.24, nozzle: [0, 0.062, -0.8], tank: { p: [0, -0.062, -0.15], r: 0.031, l: 0.14, axis: 'y' }, scopeAt: -0.09 },
  sniper: { left: [-0.01, 0.005, -0.36], sight: 0.14, eye: 0.25, nozzle: [0, 0.062, -0.95], tank: { p: [0, 0.012, 0.18], r: 0.036, l: 0.2, axis: 'z' }, scopeAt: -0.05 },
};

const grip = (c: number) => slab([[-0.028, 0.03], [0.022, 0.03], [0.004, -0.085], [-0.05, -0.085]], 0.034, c, 0.008, 0.25);
const guard = (z = -0.045) => [slab([[0.02, 0.028], [0.085, 0.028], [0.085, 0.022], [0.026, 0.022]], 0.012, DARK), slab([[0.08, 0.028], [0.088, 0.028], [0.078, -0.022], [0.07, -0.022]], 0.012, DARK),
  slab([[0.016, -0.016], [0.078, -0.016], [0.078, -0.023], [0.016, -0.023]], 0.012, DARK), box(0.008, 0.034, 0.008, ORANGE, 0, 0.004, z, 0.003, 0.3)];
const rail = (z0: number, z1: number, y: number) => { const l: G[] = [box(0.022, 0.007, z0 - z1, DARK, 0, y, (z0 + z1) / 2, 0.002, 0, 0.3)]; for (let z = z0 - 0.012; z > z1 + 0.01; z -= 0.02) l.push(box(0.024, 0.005, 0.01, DARK, 0, y + 0.005, z, 0.001, 0, 0.3)); return l; };

const GUNS: Record<WeaponId, () => G[]> = {
  // a little yellow duck one squirts at the pool with
  pistol: () => [
    slab([[-0.05, 0.03], [0.1, 0.03], [0.155, 0.045], [0.155, 0.078], [0.1, 0.09], [-0.05, 0.09]], 0.04, YELLOW, 0.012), grip(YELLOW), ...guard(),
    ball(0.034, YELLOW, 0, 0.1, -0.115, 1, 0.95, 1.05), box(0.026, 0.01, 0.03, ORANGE, 0, 0.094, -0.155, 0.005), ball(0.0065, DARK, -0.022, 0.112, -0.138), ball(0.0065, DARK, 0.022, 0.112, -0.138),
    tube(0.012, 0.009, 0.05, ORANGE, 0, 0.06, -0.175), slab([[-0.08, 0.075], [-0.05, 0.09], [-0.05, 0.05]], 0.03, YELLOW, 0.006),
    box(0.05, 0.026, 0.05, 0xf2b010, 0, 0.055, -0.02, 0.012), box(0.03, 0.012, 0.03, ORANGE, 0, 0.112, 0.045, 0.004), box(0.004, 0.016, 0.006, ORANGE, 0, 0.138, -0.12, 0.001)],
  smg: () => [
    slab([[-0.09, 0.02], [0.24, 0.02], [0.26, 0.036], [0.26, 0.08], [0.2, 0.092], [-0.09, 0.092]], 0.046, TEAL, 0.01), grip(DARK), ...guard(),
    slab([[0.02, 0.05], [0.2, 0.05], [0.18, 0.066], [0.02, 0.066]], 0.05, WHITE, 0.004), slab([[-0.08, 0.03], [-0.02, 0.03], [-0.03, 0.05], [-0.08, 0.05]], 0.05, ORANGE, 0.004),
    tube(0.017, 0.017, 0.1, DARK, 0, 0.055, -0.3), tube(0.022, 0.017, 0.05, ORANGE, 0, 0.055, -0.385), ring(0.019, 0.004, WHITE, 0, 0.055, -0.35),
    box(0.032, 0.07, 0.03, DARK, 0, -0.015, -0.24, 0.01, 0.12, 0.25), box(0.04, 0.03, 0.05, DARK, 0, 0.005, -0.12, 0.006), box(0.036, 0.014, 0.042, ORANGE, 0, -0.165, -0.12, 0.005),
    box(0.012, 0.016, 0.16, DARK, 0.016, 0.06, 0.16, 0.004), box(0.012, 0.016, 0.16, DARK, -0.016, 0.06, 0.16, 0.004), box(0.044, 0.09, 0.016, DARK, 0, 0.04, 0.245, 0.006, 0, 0.25), ...rail(0.07, -0.2, 0.097)],
  ar: () => [
    slab([[-0.1, 0.022], [0.2, 0.022], [0.22, 0.036], [0.22, 0.096], [-0.1, 0.096], [-0.12, 0.08]], 0.05, BLUE, 0.01), grip(DARK), ...guard(),
    slab([[0.22, 0.03], [0.46, 0.036], [0.46, 0.086], [0.22, 0.094]], 0.056, WHITE, 0.01), slab([[0.25, 0.052], [0.43, 0.054], [0.43, 0.068], [0.25, 0.07]], 0.06, ORANGE, 0.004),
    slab([[-0.06, 0.066], [0.14, 0.066], [0.16, 0.084], [-0.06, 0.084]], 0.054, WHITE, 0.004), slab([[-0.02, 0.034], [0.1, 0.034], [0.09, 0.05], [-0.02, 0.05]], 0.054, NAVY, 0.003),
    tube(0.015, 0.015, 0.16, DARK, 0, 0.062, -0.54), tube(0.024, 0.018, 0.06, ORANGE, 0, 0.062, -0.63), ring(0.02, 0.004, WHITE, 0, 0.062, -0.595),
    box(0.05, 0.03, 0.062, DARK, 0, 0.012, -0.15, 0.006), box(0.046, 0.016, 0.052, ORANGE, 0, -0.16, -0.15, 0.005),
    slab([[-0.33, -0.03], [-0.3, -0.036], [-0.12, 0.034], [-0.12, 0.07], [-0.33, 0.064]], 0.032, BLUE, 0.009), box(0.026, 0.012, 0.13, DARK, 0, 0.07, 0.235, 0.005, 0, 0.15), slab([[-0.345, -0.034], [-0.328, -0.034], [-0.328, 0.068], [-0.345, 0.068]], 0.038, DARK, 0.004, 0.2),
    box(0.03, 0.01, 0.12, DARK, 0, 0.02, -0.36, 0.004), ...rail(0.09, -0.43, 0.101),
    at(paint(new THREE.CylinderGeometry(0.007, 0.007, 0.05, 8), STEEL, 0.8), 0.035, 0.075, 0.02, 0, 0, Math.PI / 2)],
  shotgun: () => [
    slab([[-0.09, 0.02], [0.17, 0.02], [0.17, 0.095], [-0.09, 0.09], [-0.11, 0.07]], 0.05, RED, 0.01), grip(DARK), ...guard(),
    tube(0.02, 0.02, 0.5, GREY, 0, 0.066, -0.42, 16, 0.75), tube(0.034, 0.024, 0.06, YELLOW, 0, 0.066, -0.65), ring(0.026, 0.005, DARK, 0, 0.066, -0.62),
    slab([[0.29, -0.006], [0.44, -0.006], [0.45, 0.01], [0.44, 0.032], [0.29, 0.032]], 0.066, YELLOW, 0.012), ...[0.31, 0.34, 0.37, 0.4].map((z) => box(0.07, 0.024, 0.008, 0xd89a10, 0, 0.01, -z - 0.01, 0.003)),
    tube(0.03, 0.03, 0.03, DARK, 0, 0.012, -0.58), tube(0.03, 0.03, 0.02, DARK, 0, 0.012, -0.265),
    slab([[-0.34, -0.045], [-0.31, -0.05], [-0.1, 0.03], [-0.1, 0.078], [-0.34, 0.06]], 0.042, RED, 0.012), slab([[-0.356, -0.05], [-0.338, -0.05], [-0.338, 0.064], [-0.356, 0.064]], 0.044, DARK, 0.004, 0.2),
    slab([[-0.04, 0.05], [0.1, 0.05], [0.1, 0.07], [-0.04, 0.07]], 0.054, WHITE, 0.003), box(0.014, 0.008, 0.3, DARK, 0, 0.09, -0.42, 0.002), box(0.006, 0.014, 0.008, ORANGE, 0, 0.098, -0.6, 0.002), box(0.024, 0.012, 0.03, DARK, 0, 0.097, 0.03, 0.003)],
  dmr: () => [
    slab([[-0.11, 0.022], [0.21, 0.022], [0.23, 0.036], [0.23, 0.098], [-0.11, 0.098], [-0.13, 0.08]], 0.048, LIME, 0.01), grip(DARK), ...guard(),
    slab([[0.23, 0.034], [0.52, 0.042], [0.52, 0.082], [0.23, 0.092]], 0.05, DARK, 0.01, 0.35), slab([[0.27, 0.054], [0.48, 0.057], [0.48, 0.069], [0.27, 0.071]], 0.054, LIME, 0.003),
    tube(0.013, 0.012, 0.24, STEEL, 0, 0.063, -0.63, 14, 0.8), tube(0.021, 0.016, 0.07, WHITE, 0, 0.063, -0.77), ring(0.017, 0.004, LIME, 0, 0.063, -0.73),
    box(0.048, 0.03, 0.058, DARK, 0, 0.012, -0.15, 0.006), box(0.044, 0.014, 0.05, WHITE, 0, -0.138, -0.15, 0.005),
    slab([[-0.36, -0.035], [-0.33, -0.042], [-0.13, 0.036], [-0.13, 0.09], [-0.3, 0.098], [-0.36, 0.09]], 0.04, LIME, 0.01), slab([[-0.375, -0.04], [-0.358, -0.04], [-0.358, 0.096], [-0.375, 0.096]], 0.044, DARK, 0.004, 0.2),
    slab([[-0.05, 0.05], [0.14, 0.05], [0.15, 0.076], [-0.05, 0.076]], 0.053, WHITE, 0.004), ...rail(0.09, -0.48, 0.102)],
  sniper: () => [
    slab([[-0.36, -0.05], [-0.33, -0.055], [-0.12, 0.02], [0.02, 0.018], [0.42, 0.026], [0.44, 0.05], [0.1, 0.058], [-0.12, 0.062], [-0.36, 0.066]], 0.046, NAVY, 0.012), grip(NAVY), ...guard(),
    tube(0.022, 0.02, 0.22, STEEL, 0, 0.068, -0.06, 16, 0.8), tube(0.0165, 0.0125, 0.62, STEEL, 0, 0.064, -0.48, 16, 0.85), tube(0.024, 0.017, 0.09, ORANGE, 0, 0.064, -0.86), ring(0.018, 0.004, WHITE, 0, 0.064, -0.805),
    ...[0.835, 0.855, 0.875].map((z) => ring(0.0225, 0.003, DARK, 0, 0.064, -z)),
    at(paint(new THREE.CylinderGeometry(0.006, 0.006, 0.06, 8), STEEL, 0.85), 0.042, 0.06, 0.05, 0, 0, 1.2), ball(0.013, DARK, 0.071, 0.05, 0.05),
    slab([[-0.375, -0.055], [-0.358, -0.055], [-0.358, 0.07], [-0.375, 0.07]], 0.048, ORANGE, 0.004, 0.2), slab([[0.1, 0.03], [0.34, 0.034], [0.34, 0.044], [0.1, 0.044]], 0.05, ORANGE, 0.003),
    slab([[-0.27, 0.06], [-0.13, 0.058], [-0.13, 0.07], [-0.27, 0.076]], 0.03, DARK, 0.006, 0.25), ...rail(0.05, -0.17, 0.092)],
};
/** Red dot (the see-through one) and scopes, clipped on at HOLD.scopeAt; y = 0 is the rail. SIGHT_H: the line of sight above it. */
const SIGHT_H: Record<number, number> = { 1: 0.028, 3: 0.032, 6: 0.036 };
const SIGHTS: Record<number, () => G[]> = {
  1: () => [box(0.03, 0.012, 0.05, DARK, 0, 0.006, 0, 0.003, 0, 0.3), box(0.005, 0.034, 0.034, DARK, -0.0185, 0.028, -0.004, 0.002, 0, 0.3), box(0.005, 0.034, 0.034, DARK, 0.0185, 0.028, -0.004, 0.002, 0, 0.3), box(0.042, 0.005, 0.034, DARK, 0, 0.046, -0.004, 0.002, 0, 0.3)],
  3: () => [box(0.024, 0.02, 0.03, DARK, 0, 0.008, 0.03, 0.003), box(0.024, 0.02, 0.03, DARK, 0, 0.008, -0.04, 0.003), tube(0.019, 0.019, 0.13, DARK, 0, 0.032, 0, 18, 0.4), tube(0.019, 0.026, 0.03, DARK, 0, 0.032, -0.078, 18, 0.4), tube(0.023, 0.019, 0.03, DARK, 0, 0.032, 0.075, 18, 0.4), box(0.012, 0.012, 0.014, ORANGE, 0, 0.054, 0, 0.003)],
  6: () => [box(0.024, 0.02, 0.03, DARK, 0, 0.008, 0.05, 0.003), box(0.024, 0.02, 0.03, DARK, 0, 0.008, -0.05, 0.003), tube(0.017, 0.017, 0.22, DARK, 0, 0.036, 0, 18, 0.4), tube(0.017, 0.03, 0.05, DARK, 0, 0.036, -0.125, 18, 0.4), tube(0.03, 0.03, 0.05, DARK, 0, 0.036, -0.17, 18, 0.4), tube(0.026, 0.017, 0.05, DARK, 0, 0.036, 0.13, 18, 0.4),
    box(0.016, 0.018, 0.018, GREY, 0, 0.058, 0, 0.004), box(0.018, 0.016, 0.018, GREY, 0.022, 0.036, 0, 0.004)],
};
const RAIL_Y: Record<WeaponId, number> = { pistol: 0.108, smg: 0.104, ar: 0.108, shotgun: 0.1, dmr: 0.109, sniper: 0.099 };
/** These have a bead and no rail: nothing is clipped on for 1 x. */
const PLAIN = new Set<WeaponId>(['pistol', 'shotgun']);
export const sightLine = (w: WeaponId, scope: number) => PLAIN.has(w) ? HOLD[w].sight : RAIL_Y[w] + SIGHT_H[scope];
export const hasDot = (w: WeaponId) => !PLAIN.has(w);

const cache = new Map<string, G>();
const keep = (k: string, make: () => G) => { let g = cache.get(k); if (!g) cache.set(k, g = make()); return g; };
/** The gun with its sight, and (solid) with its tank, as others carry it or as it lies about. */
export function gunGeo(w: WeaponId, scope: number, solid: boolean): G {
  return keep(`${w}${scope}${solid}`, () => {
    const l = GUNS[w]();
    if (!PLAIN.has(w)) { for (const g of SIGHTS[scope]()) l.push(g.translate(0, RAIL_Y[w], HOLD[w].scopeAt)); }
    const t = HOLD[w].tank;
    if (solid && t) l.push(paint(tankGeo(t.r, t.l, t.axis).translate(...t.p), WATER, 0.9));
    return join(l);
  });
}
export function tankGeo(r: number, l: number, axis: 'x' | 'y' | 'z') {
  const g = new THREE.CapsuleGeometry(r, Math.max(0.01, l - r * 1.2), 6, 16);
  if (axis === 'z') g.rotateX(Math.PI / 2); else if (axis === 'x') g.rotateZ(Math.PI / 2);
  return g;
}

const bottle = (r: number, h: number, c: number, cap: number, y = 0): G[] => [at(paint(new THREE.CylinderGeometry(r, r, h * 0.7, 14), c, 0.9), 0, y + h * 0.35, 0), at(paint(new THREE.CylinderGeometry(r * 0.42, r, h * 0.14, 14), c, 0.9), 0, y + h * 0.77, 0), at(paint(new THREE.CylinderGeometry(r * 0.45, r * 0.45, h * 0.12, 12), cap, 0.5), 0, y + h * 0.9, 0), at(paint(new THREE.CylinderGeometry(r * 1.02, r * 1.02, h * 0.25, 14, 1, true), WHITE, 0.5), 0, y + h * 0.36, 0)];
const six = (r: number, h: number, c: number, cap: number, nx: number, nz: number) => { const l: G[] = []; for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) l.push(...bottle(r, h, c, cap).map((g) => g.translate((i - (nx - 1) / 2) * r * 2.1, 0, (j - (nz - 1) / 2) * r * 2.1))); return l; };
/** Things on the floor: standing on y = 0. */
const THINGS: Record<string, () => G[]> = {
  'a:light': () => six(0.032, 0.17, 0x8fd4f5, 0x2f86d6, 3, 2),
  'a:mid': () => six(0.043, 0.25, 0x74c4f0, ORANGE, 3, 2),
  'a:heavy': () => [at(paint(new THREE.CylinderGeometry(0.075, 0.075, 0.24, 18), RED, 0.7), -0.09, 0.13, 0), at(paint(new THREE.CylinderGeometry(0.075, 0.075, 0.24, 18), RED, 0.7), 0.09, 0.13, 0), ball(0.075, RED, -0.09, 0.25, 0, 1, 0.5, 1), ball(0.075, RED, 0.09, 0.25, 0, 1, 0.5, 1),
    box(0.04, 0.05, 0.04, DARK, -0.09, 0.31, 0), box(0.04, 0.05, 0.04, DARK, 0.09, 0.31, 0), box(0.34, 0.03, 0.05, YELLOW, 0, 0.16, 0.055, 0.006)],
  'h:towel': () => [box(0.3, 0.07, 0.2, 0xf6f3ea, 0, 0.035, 0, 0.03, 0, 0.1), box(0.29, 0.06, 0.19, 0x86c5e8, 0, 0.095, 0, 0.028, 0, 0.1), box(0.302, 0.03, 0.03, 0x2f86d6, 0, 0.05, 0.06, 0.012, 0, 0.1), box(0.292, 0.03, 0.03, WHITE, 0, 0.105, -0.05, 0.012, 0, 0.1)],
  'h:dryer': () => [at(paint(new THREE.CylinderGeometry(0.055, 0.045, 0.2, 18), 0xe86aa0, 0.6), 0, 0.17, 0, Math.PI / 2), at(paint(new THREE.CylinderGeometry(0.06, 0.055, 0.04, 18), DARK, 0.4), 0, 0.17, 0.11, Math.PI / 2), at(paint(new THREE.CylinderGeometry(0.035, 0.046, 0.05, 18), DARK, 0.4), 0, 0.17, -0.12, Math.PI / 2), box(0.04, 0.16, 0.05, 0xe86aa0, 0, 0.075, 0.05, 0.012, 0.2), box(0.012, 0.04, 0.02, WHITE, 0, 0.1, 0.022, 0.004, 0.2)],
  'h:clinic': () => [box(0.36, 0.22, 0.17, WHITE, 0, 0.115, 0, 0.02), box(0.11, 0.032, 0.18, RED, 0, 0.115, 0, 0.004), box(0.032, 0.11, 0.18, RED, 0, 0.115, 0, 0.004), box(0.12, 0.02, 0.025, DARK, 0, 0.25, 0, 0.006), box(0.02, 0.04, 0.025, DARK, -0.055, 0.235, 0, 0.005), box(0.02, 0.04, 0.025, DARK, 0.055, 0.235, 0, 0.005), box(0.365, 0.008, 0.175, GREY, 0, 0.17, 0, 0.002)],
  'h:tea': () => [at(paint(new THREE.CylinderGeometry(0.052, 0.038, 0.16, 18), 0xb98052, 0.5), 0, 0.08, 0), at(paint(new THREE.CylinderGeometry(0.056, 0.056, 0.014, 18), WHITE, 0.5), 0, 0.166, 0), at(paint(new THREE.CylinderGeometry(0.0075, 0.0075, 0.22, 8), RED, 0.5), 0.012, 0.19, 0, 0, 0, -0.12), at(paint(new THREE.CylinderGeometry(0.0535, 0.0445, 0.06, 18, 1, true), 0xf0dcc0, 0.4), 0, 0.09, 0), ...[0, 1, 2, 3, 4].map((i) => ball(0.009, 0x2a1710, Math.cos(i * 1.26) * 0.034, 0.022, Math.sin(i * 1.26) * 0.034))],
  't:balloon': () => [ball(0.085, 0x2f8fe0, 0, 0.085, 0, 1, 1.05, 1, 0.9), at(paint(new THREE.ConeGeometry(0.02, 0.03, 10), 0x2f8fe0, 0.8), 0, 0.185, 0, Math.PI), ball(0.07, RED, 0.14, 0.07, 0.03, 1, 1.05, 1, 0.9), at(paint(new THREE.ConeGeometry(0.017, 0.026, 10), RED, 0.8), 0.14, 0.153, 0.03, Math.PI)],
  't:chalk': () => [box(0.17, 0.07, 0.11, 0xd8b98a, 0, 0.035, 0, 0.004, 0, 0.1), ...[0, 1, 2, 3, 4, 5].map((i) => tube(0.008, 0.008, 0.09, [WHITE, 0xf7d774, 0xf2a0a8, WHITE, 0x9cd0f0, WHITE][i], -0.06 + i * 0.024, 0.074, 0, 8, 0.05))],
  coat: () => [box(0.42, 0.05, 0.3, 0xffffff, 0, 0.028, 0, 0.02, 0, 0.7), box(0.4, 0.045, 0.14, 0xffffff, 0, 0.065, -0.06, 0.02, 0, 0.7), box(0.12, 0.05, 0.1, 0xe8e8e8, 0, 0.07, 0.1, 0.02, 0, 0.7), box(0.02, 0.012, 0.28, 0x333333, 0, 0.056, 0.02, 0.003)],
  hat: () => [at(paint(new THREE.SphereGeometry(0.15, 20, 10, 0, 6.3, 0, 1.57), 0xffffff, 0.75), 0, 0.02, 0), at(paint(new THREE.CylinderGeometry(0.17, 0.175, 0.018, 24), 0xffffff, 0.6), 0, 0.02, -0.012), box(0.04, 0.02, 0.27, 0xdddddd, 0, 0.16, 0, 0.008)],
  bag: () => [box(0.32, 0.4, 0.17, 0xffffff, 0, 0.21, 0, 0.06, 0, 0.2), box(0.24, 0.17, 0.06, 0xdadada, 0, 0.14, 0.1, 0.03, 0, 0.2), box(0.1, 0.03, 0.03, 0x333333, 0, 0.425, 0, 0.012), box(0.05, 0.34, 0.03, 0x333333, -0.09, 0.2, -0.09, 0.012), box(0.05, 0.34, 0.03, 0x333333, 0.09, 0.2, -0.09, 0.012)],
};
const TINT: Record<string, number> = { coat1: 0xbfe6f2, coat2: 0xffcf3a, coat3: 0x2f6b46, hat1: 0xf0a5c4, hat2: 0x3a7bd0, hat3: 0xffc21a, bag1: 0x7f9dbb, bag2: 0x2c3e66 };
/** A thing as it lies on the floor. */
export function thingGeo(k: ItemKey): G {
  return keep(k, () => {
    const [a, b] = k.split(':');
    if (a === 'w') {
      const g = gunGeo(b as WeaponId, 1, true).clone();
      g.rotateZ(Math.PI / 2); g.computeBoundingBox();
      const c = g.boundingBox!;
      return g.translate(0, -c.min.y + 0.005, -(c.min.z + c.max.z) / 2);
    }
    if (a === 's') { const g = join(SIGHTS[Number(b)]()); return g.scale(1.6, 1.6, 1.6); }
    if (THINGS[k]) return join(THINGS[k]());
    const g = join(THINGS[k.slice(0, -1)]()), c = g.attributes.color, t = new THREE.Color(TINT[k]);
    for (let i = 0; i < c.count; i++) if (c.getX(i) > 0.3) c.setXYZ(i, c.getX(i) * t.r, c.getY(i) * t.g, c.getZ(i) * t.b);
    return g;
  });
}
/** Half a shell over a rather square head (their hair is), its edge at y0; and the band around that edge. */
function dome(rx: number, ry: number, rz: number, y0: number, c: number, gloss: number): G {
  const g = new THREE.SphereGeometry(1, 28, 12, 0, 6.2832, 0, Math.PI / 2), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), y = p.getY(i), z = p.getZ(i), k = Math.pow(x ** 4 + y ** 4 + z ** 4, -0.25); p.setXYZ(i, x * k * rx, y * k * ry + y0, z * k * rz); }
  g.computeVertexNormals();
  return paint(g, c, gloss);
}
function rim(rx: number, rz: number, y: number, t: number, c: number): G {
  const g = new THREE.TorusGeometry(1, 0.08, 6, 28).rotateX(Math.PI / 2), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), r = Math.hypot(x, z), k = Math.pow((x / r) ** 4 + (z / r) ** 4, -0.25), o = 1 + (r - 1) * t / 0.08 / rx; p.setXYZ(i, x / r * k * rx * o, y + p.getY(i) * t / 0.08, z / r * k * rz * o); }
  g.computeVertexNormals();
  return paint(g, c, 0.4);
}
/** Worn: hat on the head (origin: the head's pivot), bag on the back (origin: the feet), coat (a rain vest). */
export function wornGeo(k: 'hat1' | 'hat2' | 'hat3' | 'bag1' | 'bag2' | 'coat1' | 'coat2' | 'coat3'): G {
  return keep('worn' + k, () => {
    const t = TINT[k], l: G[] = [];
    if (k === 'hat1') l.push(dome(0.213, 0.265, 0.21, 0.2, t, 0.55), rim(0.215, 0.212, 0.2, 0.018, WHITE));
    else if (k === 'hat2') l.push(dome(0.205, 0.25, 0.215, 0.215, t, 0.85), ...[-0.1, 0, 0.1].map((x) => box(0.03, 0.02, 0.27, DARK, x, 0.456 - Math.abs(x) * 0.12, 0.01, 0.008)), rim(0.206, 0.216, 0.218, 0.013, DARK), box(0.3, 0.02, 0.07, DARK, 0, 0.226, -0.225, 0.01));
    else if (k === 'hat3') l.push(dome(0.208, 0.25, 0.21, 0.22, t, 0.85), rim(0.216, 0.218, 0.22, 0.014, t), box(0.32, 0.018, 0.1, t, 0, 0.222, -0.235, 0.008, 0.12, 0.85), ...[-0.075, 0, 0.075].map((x) => box(0.03, 0.022, 0.3, 0xe9ab14, x, 0.462 - Math.abs(x) * 0.1, 0, 0.01)));
    else if (k.startsWith('bag')) l.push(box(k === 'bag2' ? 0.36 : 0.3, k === 'bag2' ? 0.46 : 0.36, k === 'bag2' ? 0.19 : 0.14, t, 0, 1.14, k === 'bag2' ? 0.225 : 0.2, 0.06, 0, 0.2), box(0.24, 0.18, 0.06, DARK, 0, 1.04, k === 'bag2' ? 0.325 : 0.27, 0.03, 0, 0.2),
      box(0.05, 0.4, 0.02, DARK, -0.14, 1.24, -0.128, 0.008, 0, 0.2), box(0.05, 0.4, 0.02, DARK, 0.14, 1.24, -0.128, 0.008, 0, 0.2), box(0.05, 0.02, 0.27, DARK, -0.14, 1.455, 0, 0.008, 0, 0.2), box(0.05, 0.02, 0.27, DARK, 0.14, 1.455, 0, 0.008, 0, 0.2));
    else {                                                                    // a rain vest, sleeveless and open: the uniform stays to be seen (owner)
      const edge = k === 'coat2' ? 0xf4f6f7 : k === 'coat3' ? 0x1d4630 : WHITE, belt = k === 'coat1' ? 0x7fb4c8 : DARK;
      l.push(box(0.47, 0.44, 0.026, t, 0, 1.09, 0.142, 0.012, 0, 0.8), box(0.475, 0.02, 0.03, edge, 0, 0.875, 0.142, 0.006));
      for (const s of [-1, 1]) {
        l.push(box(0.026, 0.37, 0.29, t, s * 0.24, 1.055, 0, 0.012, 0, 0.8), box(0.09, 0.44, 0.024, t, s * 0.2, 1.09, -0.14, 0.01, 0, 0.8),
          box(0.012, 0.44, 0.03, edge, s * 0.153, 1.09, -0.14, 0.004), box(0.096, 0.02, 0.03, edge, s * 0.2, 0.875, -0.14, 0.006), box(0.03, 0.02, 0.29, edge, s * 0.24, 0.875, 0, 0.006),
          box(0.062, 0.17, 0.02, t, s * 0.183, 1.375, -0.135, 0.008, 0, 0.8), box(0.062, 0.17, 0.02, t, s * 0.183, 1.375, 0.138, 0.008, 0, 0.8), box(0.062, 0.018, 0.29, t, s * 0.183, 1.458, 0, 0.007, 0, 0.8));
        if (k !== 'coat1') l.push(box(0.094, 0.03, 0.03, 0xe9eef2, s * 0.2, 1.2, -0.14, 0.006, 0, 0.95), box(0.032, 0.03, 0.295, 0xe9eef2, s * 0.24, 1.2, 0, 0.006, 0, 0.95));
        if (k === 'coat3') l.push(box(0.088, 0.12, 0.035, 0x3d8058, s * 0.2, 0.99, -0.158, 0.01), box(0.09, 0.03, 0.04, 0x1d4630, s * 0.2, 1.045, -0.158, 0.008));
      }
      if (k !== 'coat1') l.push(box(0.475, 0.03, 0.03, 0xe9eef2, 0, 1.2, 0.142, 0.006, 0, 0.95));
      l.push(box(0.32, 0.026, 0.014, belt, 0, 0.93, -0.142, 0.004), box(0.05, 0.04, 0.02, DARK, 0, 0.93, -0.15, 0.006));       // the buckle in front
      l.push(box(0.26, 0.11, 0.07, t, 0, 1.4, 0.155, 0.032, -0.25, 0.8), box(0.2, 0.015, 0.02, edge, 0, 1.45, 0.17, 0.005));   // the hood, folded at the neck
    }
    return join(l);
  });
}

const UM = [0x2f7fd0, 0xf4f6f8];
/** The umbrella one glides under: eight panels, blue and white; its handle's end at the origin. */
export function umbrellaGeo(): G {
  return keep('umbrella', () => {
    const l: G[] = [], n = 8, R = 1.45, H = 0.62, y0 = 1.25;
    for (let i = 0; i < n; i++) {
      const a0 = i / n * 6.2832, a1 = (i + 1) / n * 6.2832, P: number[] = [];
      const p = (a: number, r: number, sag: number) => [Math.cos(a) * r * R, y0 + H * (1 - r * r) - sag, Math.sin(a) * r * R];
      for (let k = 0; k < 6; k++) {
        const r0 = k / 6, r1 = (k + 1) / 6;
        for (let q = 0; q < 4; q++) {
          const b0 = a0 + (a1 - a0) * q / 4, b1 = a0 + (a1 - a0) * (q + 1) / 4, s = (u: number, r: number) => Math.sin(u * Math.PI) * -0.05 * r;
          const A = p(b0, r0, s(q / 4, r0)), B = p(b1, r0, s((q + 1) / 4, r0)), C = p(b1, r1, s((q + 1) / 4, r1)), D = p(b0, r1, s(q / 4, r1));
          P.push(...A, ...B, ...C, ...A, ...C, ...D);
        }
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.computeVertexNormals();
      l.push(paint(g, UM[i % 2], 0.3));
    }
    l.push(at(paint(new THREE.CylinderGeometry(0.016, 0.016, 1.9, 8), STEEL, 0.8), 0, 0.92, 0), at(paint(new THREE.CylinderGeometry(0.026, 0.026, 0.2, 10), ORANGE, 0.4), 0, 0, 0));
    return join(l);
  });
}
/** The paper plane that carries everybody in: folded from an exam sheet, 14 m long; flies along -z. */
export function planeGeo(): G {
  return keep('plane', () => {
    const v = (x: number, y: number, z: number) => [x, y, z];
    const tip = v(0, 0, -7), tail = v(0, 0, 7), keel = v(0, -1.7, 6.2), l = v(-4.6, 0.7, 6.4), r = v(4.6, 0.7, 6.4), fl = v(-0.5, 0.15, 6.8), fr = v(0.5, 0.15, 6.8);
    const tri = (a: number[], b: number[], c: number[], co: number) => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([...a, ...b, ...c], 3)); g.computeVertexNormals(); return paint(g, co, 0.1); };
    const L = [tri(tip, l, fl, 0xfbfaf5), tri(tip, fr, r, 0xf4f3ee), tri(tip, fl, keel, 0xe6e4dc), tri(tip, keel, fr, 0xdedcd3), tri(fl, tail, keel, 0xe6e4dc), tri(tail, fr, keel, 0xdedcd3)];
    for (let i = 1; i < 6; i++) {                                              // ruled lines
      const k = i / 6, z = -7 + 13.4 * k;
      for (const s of [-1, 1]) L.push(tri(v(s * 0.5 * k, 0.15 * k + 0.03, z), v(s * 4.6 * k, 0.7 * k + 0.03, z), v(s * 4.6 * k, 0.7 * k + 0.03, z + 0.1), 0x9db8d8));
    }
    return join(L);
  });
}
export function crateGeo(): G {
  return keep('crate', () => [join([box(1.1, 0.85, 1.1, 0xd9472f, 0, 0.45, 0, 0.05), box(1.14, 0.1, 1.14, WHITE, 0, 0.82, 0, 0.03), box(1.13, 0.16, 1.13, YELLOW, 0, 0.42, 0, 0.01), ...[[-0.52, -0.52], [0.52, -0.52], [-0.52, 0.52], [0.52, 0.52]].map(([x, z]) => box(0.1, 0.9, 0.1, WHITE, x, 0.45, z, 0.02)),
    at(paint(new THREE.CylinderGeometry(0.2, 0.17, 0.03, 20), WHITE, 0.6), 0, 0.89, 0)])][0]);
}

let mat: THREE.MeshStandardMaterial | null = null;
/** The one material of all of them: colour and gloss per vertex. own: another one like it (the gun before one's eyes). */
export function toyMaterial(own = false) {
  if (mat && !own) return mat;
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.5, metalness: 0, envMapIntensity: 1.6, side: THREE.DoubleSide });
  m.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute float gloss; varying float vGloss;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvGloss = gloss;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vGloss;').replace('#include <roughnessmap_fragment>', 'float roughnessFactor = mix( 0.92, 0.16, vGloss );');
  };
  m.customProgramCacheKey = () => 'battle-toy';
  if (!own) mat = m;
  return m;
}
