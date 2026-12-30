import * as THREE from 'three';
import { buildAvatar, jacketTex, trouserTex } from '../avatar';
import type { Gender } from '../profile';

/**
 * The NPC figures: the player's own avatar (avatar.ts), baked into a few merged parts (body, head with
 * hair, arm, leg) that are drawn as InstancedMesh: all NPCs together cost about fifteen draw calls,
 * which phones can afford. One texture atlas holds the uniform's pictures (jacket, trousers); plain
 * surfaces use a white corner of it with vertex colours. A per-vertex `tint` says which surfaces take
 * the per-person colour (instanceColor): hair, and a teacher's or guard's clothes.
 */
export type Outfit = 'uniform' | 'plain';
export type PartKind = 'body' | 'head' | 'arm' | 'legL' | 'legR';

const AW = 512, AH = 640;
const RECT: Record<string, [number, number, number, number]> = {      // x, y, w, h in the atlas
  front: [0, 0, 256, 320], side: [256, 0, 256, 320], legOuter: [0, 320, 64, 256], legPlain: [64, 320, 64, 256],
  white: [200, 400, 16, 16],
};

let atlas: THREE.CanvasTexture | null = null;
function getAtlas() {
  if (atlas) return atlas;
  const c = document.createElement('canvas');
  c.width = AW; c.height = AH;
  const x = c.getContext('2d')!;
  const draw = (key: string, tex: THREE.CanvasTexture) => {
    const [rx, ry, rw, rh] = RECT[key];
    x.drawImage(tex.image as HTMLCanvasElement, rx, ry, rw, rh);
    tex.dispose();
  };
  draw('front', jacketTex(true));
  draw('side', jacketTex(false));
  draw('legOuter', trouserTex(true));
  draw('legPlain', trouserTex(false));
  x.fillStyle = '#fff';
  x.fillRect(...RECT.white);
  atlas = new THREE.CanvasTexture(c);
  atlas.colorSpace = THREE.SRGBColorSpace;
  atlas.anisotropy = 4;
  atlas.flipY = false;
  const badge = new Image();
  badge.onload = () => { draw('front', jacketTex(true, badge)); atlas!.needsUpdate = true; };
  badge.src = './assets/ui/badge.png';
  return atlas;
}

/** Bake one part of an avatar (a group of meshes under one pivot) into a single geometry. */
function bakePart(root: THREE.Object3D, meshes: THREE.Mesh[], outfit: Outfit) {
  root.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(root.matrixWorld).invert();
  const P: number[] = [], N: number[] = [], U: number[] = [], C: number[] = [], T: number[] = [];
  const nm = new THREE.Matrix3();
  const v = new THREE.Vector3(), n = new THREE.Vector3(), col = new THREE.Color();
  const [wx, wy, ww, wh] = RECT.white;
  for (const m of meshes) {
    const M = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld);
    nm.getNormalMatrix(M);
    const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry;
    const pos = g.getAttribute('position'), nor = g.getAttribute('normal'), uv = g.getAttribute('uv');
    const mats = Array.isArray(m.material) ? m.material : [m.material];
    const groups = g.groups.length ? g.groups : [{ start: 0, count: pos.count, materialIndex: 0 }];
    for (const gr of groups) {
      const mat = (Array.isArray(m.material) ? mats[gr.materialIndex ?? 0] : m.material) as THREE.MeshStandardMaterial;
      const kind = mat.userData.kind as string, tex = mat.userData.tex as string | undefined;
      const recolour = outfit === 'plain' && (kind === 'cloth' || kind === 'trouser');
      const tint = kind === 'hair' || recolour ? 1 : 0;
      const rect = !recolour && tex ? RECT[tex] : null;
      if (recolour || kind === 'hair') col.set(0xffffff); else if (rect) col.set(0xffffff); else col.copy(mat.color);
      for (let i = gr.start; i < gr.start + gr.count; i++) {
        v.fromBufferAttribute(pos, i).applyMatrix4(M);
        n.fromBufferAttribute(nor, i).applyMatrix3(nm).normalize();
        P.push(v.x, v.y, v.z); N.push(n.x, n.y, n.z);
        if (rect && uv) {
          const u0 = uv.getX(i), v0 = uv.getY(i);
          // canvas textures are drawn with flipY: v = 1 at the top of the picture
          U.push((rect[0] + u0 * rect[2]) / AW, (rect[1] + (1 - v0) * rect[3]) / AH);
        } else {
          U.push((wx + ww / 2) / AW, (wy + wh / 2) / AH);
        }
        C.push(col.r, col.g, col.b);
        T.push(tint);
      }
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2));
  geo.setAttribute('color', new THREE.Float32BufferAttribute(C, 3));
  geo.setAttribute('tint', new THREE.Float32BufferAttribute(T, 1));
  geo.computeBoundingSphere();
  return geo;
}

function meshesUnder(o: THREE.Object3D) {
  const out: THREE.Mesh[] = [];
  o.traverse((c) => { if ((c as THREE.Mesh).isMesh) out.push(c as THREE.Mesh); });
  return out;
}

export interface PartSet {
  body: THREE.BufferGeometry; head: THREE.BufferGeometry;
  upper: THREE.BufferGeometry; fore: THREE.BufferGeometry;            // arm above / below the elbow
  thighL: THREE.BufferGeometry; thighR: THREE.BufferGeometry; shinL: THREE.BufferGeometry; shinR: THREE.BufferGeometry;
  pivots: { leg: number; arm: number; knee: number; elbow: number };   // hip / shoulder x, knee / elbow y
}

const cache = new Map<string, THREE.BufferGeometry>();
const sets = new Map<string, PartSet>();
/** Geometries for one kind of figure. Heads depend on gender and hair; the rest on gender and outfit. */
export function parts(gender: Gender, hair: string, outfit: Outfit): PartSet {
  const id = `${gender}:${hair}:${outfit}`, l = sets.get(id);
  if (l) return l;                                       // (a whole figure is built below only to take its parts: 12 ms, for each of 40 people who come on at once)
  const a = buildAvatar({ gender, hair, hairColor: 'black' }, true);
  const g = a.group;
  const key = (k: string) => `${k}:${gender}:${outfit}${k === 'head' ? ':' + hair : ''}`;
  const get = (k: string, make: () => THREE.BufferGeometry) => {
    const kk = key(k);
    if (!cache.has(kk)) cache.set(kk, make());
    return cache.get(kk)!;
  };
  const own = (o: THREE.Object3D) => o.children.filter((c) => (c as THREE.Mesh).isMesh) as THREE.Mesh[];
  const set: PartSet = {
    body: get('body', () => bakePart(g, own(g), outfit)),
    head: get('head', () => bakePart(a.head, meshesUnder(a.head), outfit)),
    upper: get('upper', () => bakePart(a.armR, own(a.armR), outfit)),
    fore: get('fore', () => bakePart(a.elbowR, meshesUnder(a.elbowR), outfit)),
    thighL: get('thighL', () => bakePart(a.legL, own(a.legL), outfit)),
    thighR: get('thighR', () => bakePart(a.legR, own(a.legR), outfit)),
    shinL: get('shinL', () => bakePart(a.kneeL, meshesUnder(a.kneeL), outfit)),
    shinR: get('shinR', () => bakePart(a.kneeR, meshesUnder(a.kneeR), outfit)),
    pivots: { leg: a.legR.position.x, arm: a.armR.position.x, knee: a.kneeR.position.y, elbow: a.elbowR.position.y },
  };
  g.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    m.geometry.dispose();
    for (const mat of Array.isArray(m.material) ? m.material : [m.material]) { (mat as any).map?.dispose(); mat.dispose(); }
  });
  sets.set(id, set);
  return set;
}

/** One material for every NPC part: the atlas, vertex colours, and the instance colour where tinted. */
export function npcMaterial() {
  const m = new THREE.MeshStandardMaterial({ map: getAtlas(), vertexColors: true, roughness: 0.8, envMapIntensity: 1 });
  m.onBeforeCompile = (sh) => {
    // (chunks are still #include lines here: replace the whole colour chunk, with the tint in it)
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute float tint;')
      .replace('#include <color_vertex>', [
        'vColor = vec4( 1.0 );',
        '#ifdef USE_COLOR',
        '  vColor.rgb *= color;',
        '#endif',
        '#ifdef USE_INSTANCING_COLOR',
        '  vColor.rgb *= mix( vec3( 1.0 ), instanceColor.rgb, tint );',
        '#endif',
      ].join('\n'));
    if (!sh.vertexShader.includes('tint );')) console.warn('npc tint: shader chunk not found');
  };
  return m;
}
