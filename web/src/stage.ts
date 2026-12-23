/**
 * The pictures of the opening (intro.ts has the page, the sound and the order of things). Owner 2026-12-22.
 *
 * 1. While the campus loads: 《附中》, a pop-up book on a dark desk. It opens, and on every double page the school's own
 *    buildings stand up out of the paper: a September morning at the gate, ginkgo leaves, a winter evening with the
 *    windows lighting up one after another, the run to the canteen in April, the track in June, the class photograph.
 *    Then September again: it goes round (about 23 s) for as long as the loading takes.
 * 2. enter(): into the book, and out in front of a blackboard in the late sun. A piece of chalk writes the owner's line,
 *    every stroke in its true order, the camera close by it, then drawing back.
 * 3. The writing goes up in dust, the dust settles as a chalk drawing of what the game shows at this very moment (the
 *    school gate), and colour runs through the drawing until the canvas is clear and the game itself is there.
 *
 * It runs in a worker of its own (stage.worker.ts) on an OffscreenCanvas, so nothing the page does (unpacking models,
 * building colliders) can make it stutter; on a browser without that, on the page. No DOM in here for that reason.
 * Pictures: blender/tools/make_book_cutouts.py, make_book_tex.py, make_intro_tex.py.
 */
import * as THREE from 'three';

export interface StageOptions { w: number; h: number; dpr: number; base: string; low: boolean; at?: number }
export interface Sketch { image: ImageBitmap; points: Float32Array }
type Post = (m: { t: string; [k: string]: unknown }) => void;

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const mix = (a: number, b: number, t: number) => a + (b - a) * t;
const smooth = (a: number, b: number, x: number) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const hash = (n: number) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };

// ------------------------------------------------------------------------------------------------ the book: what is on it
/** One cut-out: picture, middle x, depth z (+ = towards us), width in units (or height for figures); d: when it rises. */
interface Piece { k: string; x: number; z: number; w?: number; h?: number; d?: number; flip?: boolean; go?: number; bob?: number }
/** Hanging from threads: cell of bits.webp, x, y, z, size, slow drift. */
interface Hang { c: number; x: number; y: number; z: number; s: number; drift?: number }
interface Light { amb: number; ambI: number; key: number; keyI: number; from: [number, number, number]; bg: number }
interface Spread { pieces: Piece[]; hang: Hang[]; light: Light; fall?: 0 | 1 | 2; planes?: boolean; lit?: boolean; flash?: boolean }

const SUN = 5, MOON = 6, STAR = 7, CA = 3, CB = 4;
const SPREADS: Spread[] = [
  { // September, the gate
    pieces: [
      { k: 'broad', x: -1.75, z: -1.0, w: 1.75, d: 0 }, { k: 'broad', x: 1.85, z: -0.95, w: 1.7, d: 0.05, flip: true },
      { k: 'cedar', x: 2.75, z: -0.55, w: 1.05, d: 0.12 }, { k: 'cedar', x: -2.8, z: -0.5, w: 1.0, d: 0.1, flip: true },
      { k: 'gate', x: 0, z: -0.42, w: 4.5, d: 0.2 },
      { k: 'fig_walk1', x: -2.2, z: 0.12, h: 0.60, d: 0.45, go: 0.16, bob: 1 }, { k: 'fig_walk2', x: 2.35, z: 0.2, h: 0.60, d: 0.5, flip: true, go: -0.14, bob: 1 },
      { k: 'fig_back1', x: -0.2, z: 0.34, h: 0.66, d: 0.55, bob: 1 }, { k: 'fig_back2', x: 0.24, z: 0.4, h: 0.65, d: 0.6, bob: 1 },
    ],
    hang: [{ c: SUN, x: 1.95, y: 2.35, z: -1.15, s: 0.62 }, { c: CA, x: -1.6, y: 2.45, z: -0.8, s: 0.95, drift: 0.05 }, { c: CB, x: 2.75, y: 2.3, z: -0.9, s: 0.7, drift: -0.03 }],
    light: { amb: 0xcfdcf0, ambI: 1.7, key: 0xffe2b4, keyI: 2.5, from: [-3.2, 4.2, 3.4], bg: 0x2a211a },
  },
  { // October, ginkgo leaves
    pieces: [
      { k: 'ginkgo', x: -1.2, z: -1.05, w: 1.35, d: 0 }, { k: 'broad', x: 2.6, z: -1.0, w: 1.6, d: 0.04 },
      { k: 'library', x: 0.15, z: -0.6, w: 4.7, d: 0.14 },
      { k: 'ginkgo', x: -2.45, z: -0.12, w: 1.42, d: 0.3 }, { k: 'ginkgo', x: 2.3, z: 0.0, w: 1.3, d: 0.36, flip: true },
      { k: 'fig_walk2', x: -1.3, z: 0.38, h: 0.64, d: 0.5, go: 0.13, bob: 1 }, { k: 'fig_walk1', x: -0.85, z: 0.3, h: 0.66, d: 0.54, go: 0.13, bob: 1 },
      { k: 'fig_stand_f2', x: 1.15, z: 0.42, h: 0.62, d: 0.6 },
    ],
    hang: [{ c: SUN, x: -2.1, y: 2.3, z: -1.2, s: 0.55 }, { c: CB, x: 1.6, y: 2.45, z: -1.0, s: 0.9, drift: 0.05 }],
    light: { amb: 0xf0dcc0, ambI: 1.6, key: 0xffcf8a, keyI: 2.7, from: [3.6, 3.4, 3.0], bg: 0x2e2114 }, fall: 0,
  },
  { // December, evening classes
    pieces: [
      { k: 'cedar_snow', x: -2.55, z: -0.95, w: 1.15, d: 0 }, { k: 'cedar_snow', x: 2.6, z: -0.9, w: 1.1, d: 0.04, flip: true },
      { k: 'teach', x: 0, z: -0.5, w: 5.5, d: 0.14 },
      { k: 'cedar_snow', x: -2.7, z: 0.2, w: 1.2, d: 0.36, flip: true }, { k: 'cedar_snow', x: 2.75, z: 0.26, w: 1.05, d: 0.4 },
      { k: 'fig_back2', x: -0.75, z: 0.42, h: 0.62, d: 0.55, bob: 1 }, { k: 'fig_back1', x: -0.35, z: 0.36, h: 0.64, d: 0.58, bob: 1 },
    ],
    hang: [{ c: MOON, x: 2.0, y: 2.5, z: -1.0, s: 0.55 }, { c: STAR, x: -2.2, y: 2.35, z: -1.1, s: 0.2 }, { c: STAR, x: -1.35, y: 2.7, z: -0.9, s: 0.26 }, { c: STAR, x: 1.1, y: 2.75, z: -1.1, s: 0.18 }, { c: STAR, x: 2.75, y: 2.05, z: -0.8, s: 0.22 }],
    light: { amb: 0x6f86c8, ambI: 1.05, key: 0x9db6ff, keyI: 0.75, from: [3.0, 4.6, 2.2], bg: 0x0f1424 }, fall: 2, lit: true,
  },
  { // April, to the canteen
    pieces: [
      { k: 'broad', x: 2.55, z: -1.0, w: 1.5, d: 0 }, { k: 'cherry', x: -1.4, z: -1.0, w: 1.9, d: 0.03 },
      { k: 'canteen', x: 0.55, z: -0.55, w: 4.3, d: 0.14 },
      { k: 'cherry', x: -2.4, z: -0.1, w: 1.95, d: 0.3, flip: true }, { k: 'cherry', x: 2.75, z: 0.1, w: 1.35, d: 0.38 },
      { k: 'fig_run1', x: -2.3, z: 0.28, h: 0.62, d: 0.45, go: 0.42, bob: 2 }, { k: 'fig_run2', x: -2.9, z: 0.42, h: 0.60, d: 0.5, go: 0.42, bob: 2 },
      { k: 'fig_run3', x: -1.55, z: 0.44, h: 0.62, d: 0.55, go: 0.42, bob: 2 }, { k: 'fig_run2', x: -3.4, z: 0.2, h: 0.60, d: 0.6, go: 0.46, bob: 2 },
    ],
    hang: [{ c: CA, x: -1.7, y: 2.55, z: -1.1, s: 0.9, drift: 0.05 }, { c: SUN, x: 2.1, y: 2.45, z: -1.2, s: 0.5 }],
    light: { amb: 0xdfe6f2, ambI: 1.85, key: 0xfff0d6, keyI: 2.4, from: [-2.4, 5.0, 3.0], bg: 0x2a2320 }, fall: 1,
  },
  { // June, the track at sunset
    pieces: [
      { k: 'broad', x: -2.2, z: -1.1, w: 1.5, d: 0 }, { k: 'broad', x: 2.5, z: -1.1, w: 1.6, d: 0.02, flip: true },
      { k: 'stand', x: 0.2, z: -0.75, w: 4.3, d: 0.12 }, { k: 'flag', x: -2.45, z: -0.45, w: 1.15, d: 0.26 },
      { k: 'fig_run3', x: -1.5, z: -0.02, h: 0.54, d: 0.42, go: 0.26, bob: 2 }, { k: 'fig_run1', x: -2.4, z: 0.14, h: 0.56, d: 0.46, go: 0.27, bob: 2 },
      { k: 'fig_back1', x: 1.0, z: 0.5, h: 0.66, d: 0.6 }, { k: 'fig_back2', x: 1.4, z: 0.52, h: 0.65, d: 0.62 }, { k: 'fig_cheer_m', x: 1.85, z: 0.46, h: 0.88, d: 0.66 },
    ],
    hang: [{ c: SUN, x: -1.0, y: 1.95, z: -1.2, s: 1.0 }, { c: CB, x: 1.5, y: 2.45, z: -1.0, s: 1.0, drift: 0.04 }, { c: CA, x: -2.3, y: 2.6, z: -0.9, s: 0.75, drift: 0.04 }],
    light: { amb: 0xe0a0a8, ambI: 1.25, key: 0xff9a52, keyI: 3.0, from: [-4.6, 1.9, 2.2], bg: 0x3a1c18 }, planes: true,
  },
  { // the class photograph
    pieces: [
      { k: 'broad', x: -2.5, z: -1.0, w: 1.7, d: 0 }, { k: 'broad', x: 2.55, z: -1.0, w: 1.6, d: 0.03, flip: true },
      { k: 'teach', x: 0, z: -0.62, w: 5.3, d: 0.12 },
      { k: 'fig_stand_m1', x: -1.05, z: 0.12, h: 0.74, d: 0.4 }, { k: 'fig_stand_f0', x: -0.63, z: 0.1, h: 0.73, d: 0.42 }, { k: 'fig_cheer_m', x: -0.12, z: 0.08, h: 0.98, d: 0.44 },
      { k: 'fig_stand_f1', x: 0.40, z: 0.1, h: 0.73, d: 0.46 }, { k: 'fig_stand_m2', x: 0.82, z: 0.12, h: 0.74, d: 0.48 }, { k: 'fig_wave_f', x: 1.3, z: 0.1, h: 0.86, d: 0.5 },
      { k: 'fig_stand_f2', x: -0.85, z: 0.44, h: 0.66, d: 0.56 }, { k: 'fig_stand_m0', x: -0.38, z: 0.46, h: 0.67, d: 0.58 }, { k: 'fig_cheer_f', x: 0.18, z: 0.42, h: 0.88, d: 0.6 }, { k: 'fig_stand_m1', x: 0.68, z: 0.46, h: 0.67, d: 0.62 },
    ],
    hang: [{ c: CA, x: -1.8, y: 2.5, z: -1.0, s: 0.95, drift: 0.05 }, { c: CB, x: 1.7, y: 2.6, z: -1.1, s: 0.85, drift: -0.04 }],
    light: { amb: 0xe8e4e6, ambI: 1.8, key: 0xffe6bc, keyI: 2.4, from: [2.6, 4.4, 3.8], bg: 0x2a211a }, flash: true,
  },
];
// (owner: the turning itself unhurried, only the time a finished page stands there short)
const PERIOD = 3.75, FOLD = 2.1, TURN = 2.42;       // seconds: a double page, when its pieces lie down, when the leaf turns
const OPENING = 2.2;                               // the cover
const W = 3.2, D = 2.5, H = 0.17;                  // a page; the block's height
const pageY = (x: number) => H - 0.115 * Math.exp(-Math.pow(Math.abs(x) / 0.2, 1.25));

// ------------------------------------------------------------------------------------------------ the blackboard: the line the owner chose
const WIDE = ['十里店南街21号，', '千山风雪，一灯年少'], TALL = ['十里店南街21号，', '千山风雪，', '一灯年少'];
const adv = (c: string) => ('21'.includes(c) ? 0.52 : 0.92);
const WRITE = 4.4;                                 // seconds of writing
interface ChalkMeta { cell: number; cols: number; rows: number; chars: Record<string, { at: [number, number]; way: [number, number][][]; ink: [number, number][] }> }
interface Stroke { g: number; way: [number, number][]; len: number; ink: [number, number]; a: number; b: number; ta: number; tb: number }

const PANE_GLSL = /* glsl */`
  uniform float uT; uniform float uDay;
  float pane(vec2 q) {                                  // the sun through a window: two by three panes, soft with distance
    q.x += q.y * 0.42;
    vec2 c = q / vec2(3.6, 2.5), f = fract(c), i = floor(c);
    float in1 = step(-1.0, i.x) * step(i.x, 1.0) * step(-1.0, i.y) * step(i.y, 1.0);
    vec2 e = smoothstep(vec2(0.0), vec2(0.13), f) * smoothstep(vec2(0.0), vec2(0.13), 1.0 - f - 0.05);
    return in1 * e.x * e.y;
  }`;
const LIGHT_GLSL = PANE_GLSL + /* glsl */`
  float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
  float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
  float fbm(vec2 p) { return vn(p) * 0.5 + vn(p * 2.03 + 7.1) * 0.28 + vn(p * 4.1 + 3.7) * 0.14 + vn(p * 8.3) * 0.08; }
  float leaves(vec2 p) {                                // the tree outside it, moving: soft small leaves, thicker up on the right
    vec2 s = vec2(sin(uT * 0.7) * 0.16 + sin(uT * 1.9) * 0.05, cos(uT * 0.9) * 0.08);
    float n = vn((p + s) * vec2(2.3, 2.9)) * 0.5 + vn((p - s * 0.6) * 5.1 + 3.0) * 0.32 + vn((p + s * 1.7) * 9.7) * 0.10 + 0.04;
    float m = smoothstep(-5.5, 5.0, p.x * 0.8 + p.y * 1.5 + vn(p * 0.6) * 3.0 - 1.2);
    return 1.0 - 0.80 * smoothstep(0.50 - 0.22 * m, 0.92 - 0.22 * m, n);
  }
  vec3 boardLight(vec2 p, vec2 c) {
    float s = pane(p - c) * leaves(p - c);
    return vec3(0.50, 0.56, 0.60) * uDay + vec3(2.55, 1.62, 0.80) * s * uDay;
  }`;

export class Stage {
  private r: THREE.WebGLRenderer;
  private cam = new THREE.PerspectiveCamera(28, 1, 0.1, 80);
  private aspect = 1;
  private mode: 'wait' | 'book' | 'dive' | 'board' | 'over' = 'wait';
  private t0 = 0;                                  // when the mode began
  private last = 0;
  private now = 0;
  private tex = new Map<string, THREE.Texture>();
  private size: Record<string, { w: number; h: number }> = {};
  private px = 0; private py = 0; private sx = 0; private sy = 0;      // the visitor's pointer, eased
  private stopped = false;

  constructor(canvas: HTMLCanvasElement | OffscreenCanvas, private o: StageOptions, private post: Post) {
    this.r = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: 'high-performance' });
    this.r.outputColorSpace = THREE.SRGBColorSpace;
    this.r.toneMapping = THREE.NoToneMapping;
    this.r.shadowMap.enabled = true;
    this.r.shadowMap.type = THREE.PCFShadowMap;
    this.r.autoClear = false;
    this.resize(o.w, o.h, o.dpr);
    void this.load();
    const raf: (f: (t: number) => void) => void = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (f) => setTimeout(() => f(performance.now()), 16);
    const loop = () => {
      if (this.stopped) return;
      const n = performance.now() / 1000;
      try { this.frame(n, Math.min(0.05, n - (this.last || n))); } catch (e) { this.stopped = true; this.post({ t: 'fail', e: String(e) }); return; }
      this.last = n;
      raf(loop);
    };
    raf(loop);
  }

  resize(w: number, h: number, dpr: number) {
    this.r.setPixelRatio(dpr);
    this.r.setSize(w, h, false);
    this.aspect = w / h;
    this.cam.aspect = this.aspect;
    this.cam.updateProjectionMatrix();
  }
  pointer(x: number, y: number) { this.px = x; this.py = y; }
  /** Gives its memory back bit by bit: dropping the whole context at once held the graphics card up for half a second. */
  dispose() {
    this.stopped = true;
    const left: { dispose(): void }[] = [...this.tex.values()];
    for (const s of [this.book, this.board, this.flat]) s.traverse((o) => {
      const m = o as THREE.Mesh;
      if (m.geometry) left.push(m.geometry);
      if (m.material) left.push(m.material as THREE.Material);
    });
    if (this.key.shadow.map) left.push(this.key.shadow.map);
    left.push({ dispose: () => this.r.setSize(1, 1, false) });
    const next = () => { left.shift()?.dispose(); if (left.length) setTimeout(next, 25); };
    setTimeout(next, 600);
  }

  // ------------------------------------------------------------------------------ loading its own pictures
  private async picture(file: string, srgb = true, mip = true) {
    const b = await fetch(this.o.base + file).then((x) => { if (!x.ok) throw new Error(file); return x.blob(); });
    const im = await createImageBitmap(b, { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const t = new THREE.Texture(im as unknown as HTMLImageElement);
    t.flipY = false;
    t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.generateMipmaps = mip;
    t.minFilter = mip ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
    t.anisotropy = this.o.low ? 2 : 8;
    t.needsUpdate = true;
    this.r.initTexture(t);
    return t;
  }
  private async need(k: string, file = `book/${k}.webp`, srgb = true) {
    if (!this.tex.has(k)) this.tex.set(k, await this.picture(file, srgb));
    return this.tex.get(k)!;
  }
  private boardGo!: () => void;
  private boardIn = new Promise<void>((ok) => { this.boardGo = ok; });      // the blackboard is ready (or never will be)
  private async load() {
    try {
      this.size = await fetch(this.o.base + 'book/book.json').then((x) => x.json());
      await Promise.all(['cover', 'desk', 'bits'].map((k) => this.need(k)));
      this.buildBook();
      for (let i = 0; i < SPREADS.length; i++) {
        const s = SPREADS[i], ks = new Set(s.pieces.map((p) => p.k));
        await Promise.all([this.need(`page${i + 1}`), ...[...ks].map((k) => this.need(k)), s.lit ? this.need('teach_win', undefined, false) : null]);
        this.buildSpread(i);
        if (i === 0) { if (!this.entering) this.setMode('book'); this.post({ t: 'book' }); }
        if (i === 1) void this.buildBoard().then(this.boardGo, (e) => { console.warn('board:', e); this.boardGo(); });
      }
      this.post({ t: 'all' });
    } catch (e) { this.post({ t: 'fail', e: String(e) }); this.boardGo(); }
  }
  private setMode(m: Stage['mode']) { this.mode = m; this.t0 = performance.now() / 1000; }

  // ------------------------------------------------------------------------------ the book
  private book = new THREE.Scene();
  private amb = new THREE.AmbientLight(0xffffff, 1);
  private key = new THREE.DirectionalLight(0xffffff, 2);
  private left = new THREE.Group();                 // the half that lies on top while the book is closed
  private pageL!: THREE.MeshLambertMaterial;
  private pageR!: THREE.MeshLambertMaterial;
  private leafA!: THREE.MeshLambertMaterial;
  private leafB!: THREE.MeshLambertMaterial;
  private leaf!: { pos: THREE.BufferAttribute; geoA: THREE.BufferGeometry; geoB: THREE.BufferGeometry; group: THREE.Group };
  private spreads: { group: THREE.Group; items: { p: Piece; hinge: THREE.Group; card: THREE.Mesh; w: number; h: number }[]; hangs: { h: Hang; g: THREE.Group }[]; lit?: { value: number }; planes: THREE.Group[] }[] = [];
  private fall!: THREE.Mesh<THREE.InstancedBufferGeometry, THREE.ShaderMaterial>;
  private veil!: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial>;
  private flat = new THREE.Scene();                 // over everything, in screen space
  private flatCam = new THREE.OrthographicCamera(-1, 1, 1, -1, -1, 1);

  private buildBook() {
    const S = this.book, T = (k: string) => this.tex.get(k)!;
    S.add(this.amb, this.key, this.key.target);
    this.key.castShadow = true;
    const sh = this.key.shadow, m = this.o.low ? 1024 : 2048;
    sh.mapSize.set(m, m);
    Object.assign(sh.camera, { left: -4, right: 4, top: 3.6, bottom: -2.6, near: 0.5, far: 14 });
    sh.bias = -0.0012; sh.normalBias = 0.012; sh.radius = 3;
    // the reading lamp: a pool of warm light on the desk
    const lamp = new THREE.SpotLight(0xffc27a, 70, 18, 0.66, 1.0, 1.7);
    lamp.position.set(-2.2, 6.2, 3.4);
    lamp.target.position.set(0, 0, 0.1);
    S.add(lamp, lamp.target);
    const desk = T('desk');
    desk.wrapS = desk.wrapT = THREE.RepeatWrapping;
    desk.repeat.set(6, 6);
    desk.needsUpdate = true;
    const top = new THREE.Mesh(new THREE.PlaneGeometry(52, 52), new THREE.MeshLambertMaterial({ map: desk, color: 0xb79c86 }));
    top.rotation.x = -Math.PI / 2;
    top.position.set(0, -0.05, -3);
    top.receiveShadow = true;
    S.add(top);
    // covers, page blocks with their dip at the back, the two open pages
    const cloth = new THREE.MeshLambertMaterial({ color: 0x24443a });
    const right = new THREE.Group();
    S.add(right, this.left);
    for (const [g, s] of [[right, 1], [this.left, -1]] as const) {
      const c = new THREE.Mesh(new THREE.BoxGeometry(W + 0.12, 0.045, D + 0.16), cloth);
      c.position.set(s * (W + 0.12) / 2, -0.0225, 0);
      c.castShadow = c.receiveShadow = true;
      g.add(c);
    }
    const face = new THREE.Mesh(new THREE.PlaneGeometry(W + 0.12, D + 0.16), new THREE.MeshLambertMaterial({ map: T('cover') }));
    face.rotation.set(Math.PI / 2, 0, 0);            // the outer side of the front cover: down while the book lies open
    face.scale.y = -1;
    face.scale.x = -1;
    (face.material as THREE.Material).side = THREE.DoubleSide;
    face.position.set(-(W + 0.12) / 2, -0.0465, 0);
    this.left.add(face);
    const N = 30, stripes = new Uint8Array(4 * 64);
    for (let i = 0; i < 64; i++) { const v = 196 + 46 * hash(i * 3.3); stripes.set([v, v * 0.95, v * 0.83, 255], i * 4); }
    const st = new THREE.DataTexture(stripes, 1, 64);
    st.colorSpace = THREE.SRGBColorSpace;
    st.magFilter = THREE.LinearFilter;
    st.needsUpdate = true;
    for (const [g, s] of [[right, 1], [this.left, -1]] as const) {
      const P: number[] = [], U: number[] = [], I: number[] = [], P2: number[] = [], U2: number[] = [], I2: number[] = [];
      for (let i = 0; i <= N; i++) {
        const x = W * Math.pow(i / N, 1.7), y = pageY(x);
        for (const z of [-D / 2, D / 2]) { P.push(s * x, y, z); U.push(0.5 + s * x / W / 2, 0.5 - z / D); }
        P2.push(s * x, 0, D / 2, s * x, y, D / 2);
        U2.push(0, 0, 0, y / H);
        if (i < N) {
          const a = i * 2;
          if (s > 0) { I.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); I2.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
          else { I.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); I2.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
        }
      }
      const n = P2.length / 3;                       // the outer side
      P2.push(s * W, 0, D / 2, s * W, H, D / 2, s * W, 0, -D / 2, s * W, H, -D / 2);
      U2.push(0, 0, 0, 1, 1, 0, 1, 1);
      if (s > 0) I2.push(n, n + 2, n + 1, n + 1, n + 2, n + 3); else I2.push(n, n + 1, n + 2, n + 1, n + 3, n + 2);
      const geo = (p: number[], u: number[], ix: number[]) => {
        const q = new THREE.BufferGeometry();
        q.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
        q.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2));
        q.setIndex(ix);
        q.computeVertexNormals();
        return q;
      };
      const mat = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide });
      const pg = new THREE.Mesh(geo(P, U, I), mat);
      pg.receiveShadow = true;
      const edge = new THREE.Mesh(geo(P2, U2, I2), new THREE.MeshLambertMaterial({ map: st, side: THREE.DoubleSide }));
      edge.receiveShadow = edge.castShadow = true;
      g.add(pg, edge);
      if (s > 0) this.pageR = mat; else this.pageL = mat;
    }
    // the leaf that turns: one bending sheet with a picture on either side
    {
      const M = 34, idx: number[] = [], ua: number[] = [], ub: number[] = [];
      const pos = new THREE.BufferAttribute(new Float32Array((M + 1) * 2 * 3), 3);
      for (let i = 0; i <= M; i++) {
        for (const z of [0, 1]) { ua.push(0.5 + i / M / 2, 1 - z); ub.push(0.5 - i / M / 2, 1 - z); }
        if (i < M) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
      }
      const mk = (u: number[]) => { const q = new THREE.BufferGeometry(); q.setAttribute('position', pos); q.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); q.setIndex(idx); q.computeVertexNormals(); return q; };
      const geoA = mk(ua), geoB = mk(ub), group = new THREE.Group();
      this.leafA = new THREE.MeshLambertMaterial({ side: THREE.FrontSide });
      this.leafB = new THREE.MeshLambertMaterial({ side: THREE.BackSide });
      const a = new THREE.Mesh(geoA, this.leafA), b = new THREE.Mesh(geoB, this.leafB);
      a.castShadow = b.castShadow = true;
      a.frustumCulled = b.frustumCulled = false;
      group.add(a, b);
      group.visible = false;
      S.add(group);
      this.leaf = { pos, geoA, geoB, group };
    }
    // leaves, petals, snow
    {
      const n = this.o.low ? 90 : 190, g = new THREE.InstancedBufferGeometry(), q = new THREE.PlaneGeometry(1, 1);
      g.index = q.index;
      g.setAttribute('position', q.getAttribute('position'));
      g.setAttribute('uv', q.getAttribute('uv'));
      const a = new Float32Array(n * 4);
      for (let i = 0; i < a.length; i++) a[i] = hash(i * 1.37 + 5);
      g.setAttribute('rnd', new THREE.InstancedBufferAttribute(a, 4));
      g.instanceCount = n;
      this.fall = new THREE.Mesh(g, new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide,
        uniforms: { map: { value: T('bits') }, uT: { value: 0 }, cell: { value: 0 }, amt: { value: 0 }, tint: { value: new THREE.Color(1, 1, 1) } },
        vertexShader: /* glsl */`
          attribute vec4 rnd; uniform float uT, cell, amt; varying vec2 vUv; varying float vA;
          void main() {
            bool snow = cell > 1.5;
            float sp = snow ? 0.34 + rnd.y * 0.2 : 0.30 + rnd.y * 0.28, t = uT * sp + rnd.x * 9.0, H = 3.6;
            float y = H - mod(t, H);
            vec3 c = vec3((rnd.z - 0.5) * 7.2, y, (rnd.w - 0.55) * 3.4);
            c.x += sin(t * 2.6 + rnd.w * 40.0) * (snow ? 0.10 : 0.24) + (H - y) * 0.16;
            c.z += cos(t * 2.1 + rnd.z * 30.0) * 0.12;
            float a = t * (snow ? 0.0 : 3.4) + rnd.x * 6.28, b = snow ? 0.0 : sin(t * 3.1 + rnd.y * 9.0) * 1.1;
            vec2 q = mat2(cos(a), sin(a), -sin(a), cos(a)) * position.xy * vec2(cos(b), 1.0);
            float s = snow ? 0.022 + 0.026 * rnd.w : cell > 0.5 ? 0.055 + 0.03 * rnd.w : 0.10 + 0.05 * rnd.w;
            vec4 m = viewMatrix * vec4(c, 1.0);
            m.xy += q * s;
            vUv = (uv + vec2(cell, 1.0)) / vec2(4.0, 2.0);
            vA = amt * smoothstep(0.02, 0.35, y) * smoothstep(H, H - 0.5, y);
            gl_Position = projectionMatrix * m;
          }`,
        fragmentShader: /* glsl */`
          uniform sampler2D map; uniform vec3 tint; varying vec2 vUv; varying float vA;
          void main() { vec4 c = texture2D(map, vUv); gl_FragColor = vec4(c.rgb * tint, c.a * vA); if (gl_FragColor.a < 0.01) discard;
            #include <colorspace_fragment>
          }`,
      }));
      this.fall.frustumCulled = false;
      this.fall.renderOrder = 5;
      S.add(this.fall);
    }
    // vignette, fade to dark, the camera's flash
    this.veil = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, premultipliedAlpha: true,
      uniforms: { dark: { value: 0 }, flash: { value: 0 }, vig: { value: 0.8 } },
      vertexShader: 'varying vec2 v; void main() { v = position.xy; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      fragmentShader: /* glsl */`uniform float dark, flash, vig; varying vec2 v;
        void main() { float a = max(dark, vig * smoothstep(0.55, 1.55, length(v * vec2(0.92, 1.0)))); gl_FragColor = vec4(vec3(1.0, 0.97, 0.90) * flash, max(a * (1.0 - flash), flash)); }`,
    }));
    this.veil.frustumCulled = false;
    this.veil.renderOrder = 100;
    this.flat.add(this.veil);
  }

  private buildSpread(i: number) {
    const s = SPREADS[i], group = new THREE.Group(), out: Stage['spreads'][number] = { group, items: [], hangs: [], planes: [] };
    group.visible = false;
    for (const p of s.pieces) {
      const z = this.size[p.k], h = p.h ?? p.w! * z.h / z.w, w = p.w ?? p.h! * z.w / z.h;
      const geo = new THREE.PlaneGeometry(w, h);
      geo.translate(0, h / 2, 0);
      const mat = new THREE.MeshLambertMaterial({ map: this.tex.get(p.k)!, alphaTest: 0.5, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, alphaToCoverage: true });
      if (s.lit && p.k === 'teach') {                 // the classrooms' lights, one window after another
        out.lit = { value: 0 };
        const u = { winMap: { value: this.tex.get('teach_win')! }, lit: out.lit };
        mat.onBeforeCompile = (sd) => {
          Object.assign(sd.uniforms, u);
          sd.fragmentShader = sd.fragmentShader.replace('#include <common>', '#include <common>\nuniform sampler2D winMap; uniform float lit;')
            .replace('#include <emissivemap_fragment>', `vec4 wm = texture2D(winMap, vMapUv);
              float on = step(0.12, wm.r) * smoothstep(wm.r - 0.03, wm.r + 0.01, lit * 1.06);
              diffuseColor.rgb *= 1.0 - 0.55 * on;
              totalEmissiveRadiance += vec3(0.92, 0.51, 0.16) * on * (0.72 + 0.36 * vMapUv.y) + vec3(1.0, 0.48, 0.14) * wm.g * 0.30 * lit * lit;`);
        };
      }
      const card = new THREE.Mesh(geo, mat), hinge = new THREE.Group();
      card.castShadow = true;
      card.receiveShadow = true;
      if (p.flip) card.scale.x = -1;
      hinge.position.set(p.x, 0.1, p.z);
      hinge.add(card);
      group.add(hinge);
      out.items.push({ p, hinge, card, w, h });
    }
    for (const h of s.hang) {
      const g = new THREE.Group(), q = new THREE.PlaneGeometry(h.s, h.s), uv = q.getAttribute('uv');
      const cx = h.c % 4, cy = h.c < 4 ? 1 : 0;
      for (let k = 0; k < uv.count; k++) uv.setXY(k, (uv.getX(k) + cx) / 4, (uv.getY(k) + cy) / 2);
      const glow = (h.c === SUN || h.c === MOON || h.c === STAR) ? 0.55 : 0.12;
      const mat = new THREE.MeshLambertMaterial({ map: this.tex.get('bits')!, alphaTest: 0.5, side: THREE.DoubleSide, alphaToCoverage: true, emissive: 0xffffff, emissiveMap: this.tex.get('bits')!, emissiveIntensity: glow });
      const m = new THREE.Mesh(q, mat);
      m.position.y = -4;
      m.castShadow = true;
      const str = new THREE.Mesh(new THREE.BoxGeometry(0.006, 4, 0.006), new THREE.MeshLambertMaterial({ color: 0xd8c8a8 }));
      str.position.y = -2 + h.s * 0.12;
      g.add(m, str);
      g.position.set(h.x, h.y + 4, h.z);
      group.add(g);
      out.hangs.push({ h, g });
    }
    if (s.planes) {                                   // paper planes
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.Float32BufferAttribute([0, 0, -0.5, -0.32, 0.06, 0.4, -0.03, 0.02, 0.4, 0, 0, -0.5, 0.03, 0.02, 0.4, 0.32, 0.06, 0.4,
        0, 0, -0.5, -0.03, 0.02, 0.4, 0, -0.16, 0.36, 0, 0, -0.5, 0, -0.16, 0.36, 0.03, 0.02, 0.4], 3));
      g.computeVertexNormals();
      for (let k = 0; k < 3; k++) {
        const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({ color: 0xfdf6e6, side: THREE.DoubleSide, emissive: 0x40342a }));
        m.castShadow = true;
        const q = new THREE.Group();
        m.scale.setScalar(0.42 - k * 0.06);
        q.add(m);
        group.add(q);
        out.planes.push(q);
      }
    }
    this.book.add(group);
    this.spreads[i] = out;
    void this.r.compileAsync?.(group, this.cam, this.book)?.catch?.(() => {});
  }

  private spreadAt = 0;                               // the double page that is open
  private phase = -OPENING;                           // its time (negative: the cover is still opening)
  private turned = false;
  private rounds = 0;                                 // how often the book has been through
  private mayEnd = false;                             // the campus is in: no further round
  private ended = false;
  /** The campus is loaded: once the book has been through, its open page stays and 'end' is said (owner 2026-12-22). */
  ready() { this.mayEnd = true; }

  private bookFrame(dt: number, open: number) {
    if (this.mode === 'book' || this.mode === 'dive') this.phase += dt;
    let ph = this.phase;
    const n = this.spreads.length, next = (this.spreadAt + 1) % n;
    if (this.mayEnd && !this.ended && this.mode === 'book' && ph >= FOLD && ph - dt < FOLD && (this.rounds > 0 || this.spreadAt === n - 1)) {
      this.ended = true;
      this.post({ t: 'end' });
    }
    if (this.ended && this.mode === 'book') ph = this.phase = Math.min(ph, FOLD);
    if (ph > TURN && !this.turned) { this.turned = true; if (this.mode === 'book') this.post({ t: 'turn' }); }
    if (ph >= PERIOD) { this.spreadAt = next; this.phase -= PERIOD; ph = this.phase; this.turned = false; if (!next) this.rounds++; }
    const cur = this.spreads[this.spreadAt], S = SPREADS[this.spreadAt], S2 = SPREADS[(this.spreadAt + 1) % n];
    const page = (i: number) => this.tex.get(`page${i % n + 1}`)!;
    // the leaf
    const e = clamp((ph - TURN) / (PERIOD - TURN)), turning = e > 0;
    this.leaf.group.visible = turning;
    const set = (m: THREE.MeshLambertMaterial, t: THREE.Texture) => { if (m.map !== t) { const first = !m.map; m.map = t; if (first) m.needsUpdate = true; } };
    set(this.pageL, page(this.spreadAt));
    set(this.pageR, page(turning ? this.spreadAt + 1 : this.spreadAt));
    if (turning) {
      set(this.leafA, page(this.spreadAt));
      set(this.leafB, page(this.spreadAt + 1));
      this.bend(e * e * (3 - 2 * e));
    }
    // the cover: the left half lies on the right one, face up, and swings over
    const c = smooth(-OPENING + 0.5, 0, ph);
    this.left.rotation.z = -Math.PI * (1 - c);
    this.left.position.y = (1 - c) * (H * 2 + 0.01);
    // the cards
    for (let i = 0; i < n; i++) if (this.spreads[i]) this.spreads[i].group.visible = i === this.spreadAt && ph > -0.1;
    if (cur && ph > -0.1) {
      const down = clamp((ph - FOLD) / 0.55);
      for (const it of cur.items) {
        const u = ph + 0.05 - (it.p.d ?? 0) * 0.8;
        const up = u <= 0 ? 0 : 1 - Math.exp(-5.2 * u) * (Math.cos(7 * u) + 0.55 * Math.sin(7 * u));
        const dn = smooth(0, 1, down * 1.45 - (0.7 - (it.p.d ?? 0)) * 0.6);
        const f = Math.max(0, up) * (1 - dn);
        it.hinge.visible = f > 0.03;
        it.card.rotation.x = -(1 - Math.min(f, 1.25)) * Math.PI / 2;
        it.card.scale.y = 0.6 + 0.4 * clamp(f);
        const go = it.p.go ? it.p.go * 1.35 * Math.max(0, u - 0.1) : 0, b = it.p.bob ?? 0;
        it.hinge.position.set(it.p.x + go, mix(0.19, 0.115, clamp(f)) + (b ? Math.abs(Math.sin(ph * (b > 1 ? 9 : 5.2) + it.p.x * 3)) * 0.022 * b * clamp(f) : 0), it.p.z);
        it.card.rotation.z = b ? Math.sin(ph * (b > 1 ? 9 : 5.2) + it.p.x * 3) * 0.035 : 0;
        if (Math.abs(it.hinge.position.x) > 3.05) it.hinge.visible = false;
      }
      for (const { h, g } of cur.hangs) {
        const u = clamp((ph + 0.05 - hash(h.x) * 0.3) / 1.0), k = 1 - Math.pow(1 - u, 3), o2 = smooth(0, 1, down * 1.2);
        g.position.set(h.x + (h.drift ?? 0) * ph, h.y - 0.34 + 4 + (1 - k) * 3 + o2 * 3, h.z);
        g.rotation.z = Math.sin(this.now * 0.9 + h.x * 2) * 0.018 + (1 - k) * 0.1;
        g.children[0].rotation.y = Math.sin(this.now * 0.7 + h.x) * 0.28;
      }
      if (cur.lit) cur.lit.value = smooth(0.4, 1.9, ph) * (1 - smooth(0, 1, down * 1.5));
      cur.planes.forEach((q, k) => {
        const u = (ph - 0.1 - k * 0.25) / 2.1, v = clamp(u);
        q.visible = u > 0 && u < 1;
        const at = (a: number) => new THREE.Vector3(mix(-3.4, 3.6, a), 0.9 + k * 0.3 + Math.sin(a * 4.2 + k) * 0.32 + a * 0.75, 0.75 - k * 0.45 - Math.sin(a * 3) * 0.7);
        const p = at(v), p2 = at(v + 0.02);
        q.position.copy(p);
        q.lookAt(p.clone().multiplyScalar(2).sub(p2));
        q.rotateZ(Math.sin(v * 7 + k) * 0.35);
      });
    }
    // the light of the season, running over into the next
    const k = smooth(FOLD + 0.2, PERIOD, ph), A = S.light, B = S2.light, C = (x: number, y: number) => new THREE.Color(x).lerp(new THREE.Color(y), k);
    const wake = smooth(-OPENING, -0.4, ph);
    this.amb.color.copy(C(A.amb, B.amb));
    this.amb.intensity = mix(A.ambI, B.ambI, k) * mix(0.35, 1, wake);
    this.key.color.copy(C(A.key, B.key));
    this.key.intensity = mix(A.keyI, B.keyI, k) * mix(0.4, 1, wake);
    this.key.position.set(mix(A.from[0], B.from[0], k), mix(A.from[1], B.from[1], k), mix(A.from[2], B.from[2], k)).multiplyScalar(1.35);
    this.book.background = C(A.bg, B.bg).multiplyScalar(0.55);
    const fu = this.fall.material.uniforms;
    fu.uT.value = this.now;
    if (S.fall !== undefined) fu.cell.value = S.fall;
    fu.amt.value = S.fall === undefined ? 0 : smooth(0, 0.6, ph) * (1 - smooth(FOLD, TURN + 0.45, ph));
    fu.tint.value.copy(this.amb.color).lerp(new THREE.Color(1, 1, 1), 0.6);
    this.fall.visible = fu.amt.value > 0.01;
    // the photograph
    const f = S.flash ? ph - 1.5 : -1;
    this.veil.material.uniforms.flash.value = f > 0 ? Math.min(1, f / 0.05) * Math.exp(-Math.max(0, f - 0.09) * 4.6) : 0;
    if (S.flash && f > 0 && f - dt <= 0 && this.mode === 'book') this.post({ t: 'flash' });
    // the camera: never quite still, a little closer on every page; into the page at the end
    this.sx += (this.px - this.sx) * Math.min(1, dt * 2.2);
    this.sy += (this.py - this.sy) * Math.min(1, dt * 2.2);
    const tall = this.aspect < 1, fov = tall ? 38 : 28;
    const wide = tall ? 5.0 : 7.5;
    const need = wide / 2 / (Math.tan(fov * Math.PI / 360) * this.aspect), flat = smooth(1.85, 2.1, this.aspect), dist = Math.max(need, 8.3) * (1 + 0.05 * flat);      // (flat: a phone on its side)
    const near = smooth(0, PERIOD, ph > 0 ? ph : 0) * 0.55 * (1 - k);
    const ang = Math.sin(this.now * 0.19) * 0.17 + this.sx * 0.10, el = (tall ? 0.46 : 0.40) + Math.sin(this.now * 0.13 + 1) * 0.045 - this.sy * 0.05 + (1 - c) * 0.35;
    const R = (dist - near) * mix(1.0, 0.10, open), cx = (1 - c) * W * 0.5;
    if (this.cam.fov !== fov) { this.cam.fov = fov; this.cam.updateProjectionMatrix(); }
    this.cam.position.set(cx + Math.sin(ang) * Math.cos(el) * R, 0.72 + Math.sin(el) * R * mix(1, 0.55, open), -0.2 + Math.cos(ang) * Math.cos(el) * R);
    this.cam.lookAt(cx, mix(tall ? 0.70 : 0.86 - 0.26 * flat, 0.85, open), -0.2);
  }

  /** The turning leaf at e (0 on the right .. 1 on the left): the rim lags behind, so the sheet curls. */
  private bend(e: number) {
    const P = this.leaf.pos, M = P.count / 2 - 1, ds = W / M;
    let x = 0, y = pageY(0) + 0.006;
    for (let i = 0; i <= M; i++) {
      const s = i / M, sl = Math.atan((pageY(s * W + 0.02) - pageY(s * W)) / 0.02);
      const q = smooth(0, 1, e * 1.45 - 0.45 * s), a = mix(sl, Math.PI - sl, q);
      if (i) { x += Math.cos(a) * ds; y += Math.sin(a) * ds; }
      y = Math.max(y, pageY(x) + 0.006);
      P.setXYZ(i * 2, x, y, -D / 2 + 0.004);
      P.setXYZ(i * 2 + 1, x, y, D / 2 - 0.004);
    }
    P.needsUpdate = true;
    this.leaf.geoA.computeVertexNormals();
    this.leaf.geoB.setAttribute('normal', this.leaf.geoA.getAttribute('normal'));
  }

  // ------------------------------------------------------------------------------ the blackboard
  private board = new THREE.Scene();
  private meta!: ChalkMeta;
  private ink: Uint8ClampedArray | null = null;       // the chalk sheet's pixels (the dust starts from them)
  private inkW = 0;
  private lu = { uT: { value: 0 }, uDay: { value: 0 }, uSun: { value: new THREE.Vector2() } };
  private glyphs: { ch: string; x: number; y: number; s: number; u: { p: { value: number }; gone: { value: number } }; mesh: THREE.Mesh }[] = [];
  private strokes: Stroke[] = [];
  private block = { w: 1, h: 1 };
  private stick!: THREE.Group;
  private shade!: THREE.Mesh;
  private dust!: { pts: THREE.Points; pos: Float32Array; vel: Float32Array; life: Float32Array; i: number };
  private motes!: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private tip = new THREE.Vector3();
  private look = new THREE.Vector3();
  private sketch: Sketch | null = null;
  private draw: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial> | null = null;
  private swarm: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial> | null = null;
  private hole: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial> | null = null;
  private rim: THREE.Mesh<THREE.PlaneGeometry, THREE.ShaderMaterial> | null = null;

  private async buildBoard() {
    const chalkBlob = fetch(this.o.base + 'chalk.webp').then((x) => x.blob());
    const [meta, base, chalk] = await Promise.all([
      fetch(this.o.base + 'chalk.json').then((x) => x.json()) as Promise<ChalkMeta>,
      this.picture('board.webp'), this.picture('chalk.webp', false)]);
    this.meta = meta;
    this.tex.set('board', base);
    this.tex.set('chalk', chalk);
    base.wrapS = base.wrapT = THREE.MirroredRepeatWrapping;
    base.needsUpdate = true;
    {
      const im = await createImageBitmap(await chalkBlob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
      const c = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(im.width, im.height) : Object.assign(document.createElement('canvas'), { width: im.width, height: im.height });
      const g = c.getContext('2d', { willReadFrequently: true }) as OffscreenCanvasRenderingContext2D;
      g.drawImage(im, 0, 0);
      this.ink = g.getImageData(0, 0, im.width, im.height).data;
      this.inkW = im.width;
      im.close();
    }
    const S = this.board, u = this.lu;
    S.add(new THREE.AmbientLight(0xcfe0f0, 1.5));
    const dl = new THREE.DirectionalLight(0xffd9a0, 2.4);
    dl.position.set(-3, 4, 6);
    S.add(dl);
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.ShaderMaterial({
      uniforms: { ...u, map: { value: base } },
      vertexShader: 'varying vec2 vP; void main() { vP = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `uniform sampler2D map; uniform vec2 uSun; varying vec2 vP; ${LIGHT_GLSL}
        void main() {
          vec3 c = texture2D(map, vP / vec2(24.0, 13.5) + 0.5).rgb;
          float g = vn(vP * 46.0) * 0.5 + vn(vP * 110.0) * 0.5;                       // the slate's grain, close by
          float s = vn(vec2(vP.x * 3.0 + vP.y * 0.6, vP.y * 60.0));                   // and the wiper's hairs
          c *= 0.90 + 0.18 * g + 0.045 * s;
          gl_FragColor = vec4(c * boardLight(vP, uSun), 1.0);
          #include <colorspace_fragment>
        }`,
    }));
    S.add(wall);
    // the chalk
    const geo = new THREE.CylinderGeometry(0.052, 0.045, 0.74, 14);
    geo.translate(0, 0.37, 0);
    const body = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color: 0xf7f3e8 }));
    body.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(0.62, -0.42, 0.66).normalize());
    this.stick = new THREE.Group();
    this.stick.add(body);
    const sg = new THREE.PlaneGeometry(1.0, 0.24);
    sg.translate(0.42, 0, 0);
    this.shade = new THREE.Mesh(sg, new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, uniforms: { k: { value: 0.5 } },
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'uniform float k; varying vec2 vUv; void main() { float a = smoothstep(0.0, 0.5, 0.5 - abs(vUv.y - 0.5)) * smoothstep(0.0, 0.08, vUv.x) * smoothstep(1.0, 0.35, vUv.x); gl_FragColor = vec4(0.0, 0.0, 0.0, a * k); }',
    }));
    this.shade.rotation.z = -0.78;
    S.add(this.stick, this.shade);
    {                                                   // dust falling from the tip
      const n = 420, pos = new Float32Array(n * 3).fill(999), life = new Float32Array(n), g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      g.setAttribute('life', new THREE.BufferAttribute(life, 1));
      const pts = new THREE.Points(g, new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, uniforms: { px: { value: 1 } },
        vertexShader: 'attribute float life; uniform float px; varying float a; void main() { vec4 m = modelViewMatrix * vec4(position, 1.0); a = life; gl_Position = projectionMatrix * m; gl_PointSize = max(1.0, px * 0.013 * (0.5 + life) / -m.z); }',
        fragmentShader: 'varying float a; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; gl_FragColor = vec4(0.97, 0.95, 0.88, smoothstep(1.0, 0.2, d) * min(1.0, a * 1.4) * 0.75); }',
      }));
      pts.frustumCulled = false;
      S.add(pts);
      this.dust = { pts, pos, vel: new Float32Array(n * 3), life, i: 0 };
    }
    {                                                   // motes in the sunbeam
      const n = this.o.low ? 160 : 420, p = new Float32Array(n * 3);
      for (let i = 0; i < n; i++) p.set([(hash(i) - 0.5) * 22, (hash(i + 0.3) - 0.5) * 12, 0.4 + hash(i + 0.7) * 5], i * 3);
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(p, 3));
      this.motes = new THREE.Points(g, new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, uniforms: { ...u, px: { value: 1 } },
        vertexShader: /* glsl */`uniform float px; uniform vec2 uSun; varying float a; ${PANE_GLSL}
          void main() { vec3 p = position; float k = dot(p, vec3(3.1, 5.7, 9.3));
            p += vec3(sin(uT * 0.21 + k), sin(uT * 0.17 + k * 1.7) + uT * 0.05, cos(uT * 0.19 + k)) * 0.5; p.y = mod(p.y + 6.0, 12.0) - 6.0;
            float s = pane(p.xy + vec2(p.z * 0.35, -p.z * 0.25) - uSun);
            a = (0.05 + 0.75 * s) * (0.55 + 0.45 * sin(uT * 1.3 + k * 9.0)) * uDay;
            vec4 m = viewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * m; gl_PointSize = clamp(px * 0.030 / -m.z, 1.0, px * 0.02); a *= smoothstep(0.3, 2.0, -m.z); }`,
        fragmentShader: 'varying float a; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; gl_FragColor = vec4(vec3(1.0, 0.84, 0.58), smoothstep(1.0, 0.0, d) * a * 0.6); }',
      }));
      this.motes.frustumCulled = false;
      S.add(this.motes);
    }
    this.setLines();
    void this.r.compileAsync?.(S, this.cam)?.catch?.(() => {});
  }

  /** The line set out for this screen, and a moment for every stroke. */
  private setLines() {
    const lines = this.aspect < 0.95 ? TALL : WIDE, tall = lines === TALL;
    const wid = (l: string) => [...l].reduce((a, c) => a + adv(c), 0);
    const w = Math.max(...lines.map(wid)), gap = tall ? 1.28 : 1.5, h = gap * (lines.length - 1) + 1;
    this.block = { w, h };
    const chalk = this.tex.get('chalk')!, m = this.meta;
    lines.forEach((l, i) => {
      let x = tall ? -wid(l) / 2 : i ? -w / 2 + 0.38 : -w / 2 - 0.18;
      const y = h / 2 - 0.5 - i * gap;
      for (const ch of l) {
        const c = m.chars[ch], a = adv(ch), n = this.glyphs.length, jy = Math.sin(n * 2.3) * 0.035, rot = Math.sin(n * 1.7) * 0.012;
        const g = new THREE.PlaneGeometry(1, 1), uv = g.getAttribute('uv');
        for (let k = 0; k < uv.count; k++) uv.setXY(k, (uv.getX(k) + c.at[0]) / m.cols, 1 - (1 - uv.getY(k) + c.at[1]) / m.rows);
        const u = { p: { value: 0 }, gone: { value: 0 } };
        const mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({
          transparent: true, depthWrite: false, uniforms: { ...this.lu, ...u, map: { value: chalk } },
          vertexShader: 'varying vec2 vUv, vP; void main() { vUv = uv; vec4 w = modelMatrix * vec4(position, 1.0); vP = w.xy; gl_Position = projectionMatrix * viewMatrix * w; }',
          fragmentShader: /* glsl */`uniform sampler2D map; uniform float p, gone; uniform vec2 uSun; varying vec2 vUv, vP; ${LIGHT_GLSL}
            void main() {
              vec2 q = texture2D(map, vUv).rg;
              float on = p >= 1.0 ? 1.0 : p <= 0.0 ? 0.0 : 1.0 - smoothstep(p - 0.006, p + 0.002, q.r);
              float fresh = p < 1.0 ? smoothstep(p - 0.10, p, q.r) * on : 0.0;
              float n = vn(vP * 26.0) * 0.6 + vn(vP * 7.0) * 0.4;
              float a = q.g * on * (1.0 - smoothstep(n - 0.12, n + 0.02, gone * 1.15));
              if (a < 0.004) discard;
              vec3 c = vec3(0.97, 0.96, 0.90) * (boardLight(vP, uSun) * 0.62 + 0.42) + fresh * 0.25;
              gl_FragColor = vec4(min(c, vec3(1.25)), min(1.0, a * 1.12));
              #include <colorspace_fragment>
            }`,
        }));
        const cx = x + a / 2;
        mesh.position.set(cx, y + jy, 0.004);
        mesh.rotation.z = rot;
        this.board.add(mesh);
        this.glyphs.push({ ch, x: cx, y: y + jy, s: 1, u, mesh });
        c.way.forEach((way, k) => {
          let len = 0;
          for (let j = 1; j < way.length; j++) len += Math.hypot(way[j][0] - way[j - 1][0], way[j][1] - way[j - 1][1]);
          this.strokes.push({ g: n, way, len, ink: c.ink[k], a: 0, b: 0, ta: 0, tb: 0 });
        });
        x += a;
      }
    });
    // work: ink and the ways through the air; the hand begins slowly, finds its pace, and takes its time over the last word
    let at = 0, prev: [number, number] | null = null, pg = -1;
    for (const s of this.strokes) {
      const p = this.onBoard(s.g, s.way[0]);
      if (prev) at += 0.13 + 0.30 * Math.hypot(p[0] - prev[0], p[1] - prev[1]) + (s.g !== pg ? 0.10 : 0);
      s.a = at;
      at += s.len + 0.10;
      s.b = at;
      prev = this.onBoard(s.g, s.way[s.way.length - 1]);
      pg = s.g;
    }
    const N = 600, sp = (x: number) => mix(0.42, 1.25, smooth(0.0, 0.42, x)) * mix(1, 0.62, smooth(0.86, 1, x));
    const cum = [0];
    for (let i = 1; i <= N; i++) cum.push(cum[i - 1] + sp((i - 0.5) / N));
    this.workAt = (t: number) => { const f = clamp(t / WRITE) * N, i = Math.min(N - 1, Math.floor(f)); return mix(cum[i], cum[i + 1], f - i) / cum[N] * at; };
    const inv = (w: number) => { let a = 0, b = WRITE; for (let i = 0; i < 22; i++) { const m2 = (a + b) / 2; if (this.workAt(m2) < w) a = m2; else b = m2; } return a; };
    for (const s of this.strokes) { s.ta = inv(s.a); s.tb = inv(s.b); }
  }
  private workAt: (t: number) => number = () => 0;
  private onBoard(g: number, p: [number, number]): [number, number] { const q = this.glyphs[g]; return [q.x + p[0] - 0.5, q.y + 0.5 - p[1]]; }

  /** From the page: the campus is in and the visitor wants to go there. */
  private entering = false;
  async enter() {
    this.entering = true;
    if (this.mode === 'book') this.setMode('dive');                     // (not there yet, on a slow line: straight to the board)
    await this.boardIn;
    if (!this.strokes.length) { this.post({ t: 'done' }); return; }
    const wait = this.mode !== 'dive' ? 0 : 0.95 - (performance.now() / 1000 - this.t0);
    if (wait > 0) await new Promise((r) => setTimeout(r, wait * 1000));
    const s0 = this.strokes[0], p = this.onBoard(s0.g, s0.way[0]);
    this.tip.set(p[0], p[1], 0.6);
    this.look.set(p[0] + 0.5, p[1] - 0.1, 0);
    this.setMode('board');
    this.post({ t: 'write', from: 0.65, dur: WRITE, strokes: this.strokes.map((s) => [s.ta, s.tb - s.ta]) });
  }
  /** What the game shows now, as lines (intro.ts makeSketch). */
  setSketch(s: Sketch) { this.sketch = s; }

  private boardFrame(dt: number, t: number) {
    const tw = t - 0.65, u = this.lu;
    const T1 = WRITE + 0.75, T2 = T1 + 2.85, T3 = T2 + 1.6;          // the dust rises; the colours come; the end
    u.uT.value = this.now;
    u.uDay.value = smooth(0, 1.0, t);
    u.uSun.value.set(-1.2 + t * 0.085, 0.3 - t * 0.012);
    // writing
    const w = this.workAt(tw), aim = new THREE.Vector3();
    let writing = false;
    for (const s of this.strokes) {
      const f = tw <= 0 ? 0 : clamp((w - s.a) / (s.b - s.a));
      if (f <= 0) continue;
      const g = this.glyphs[s.g].u.p;
      g.value = Math.max(g.value, f >= 1 ? s.ink[1] + (s.ink[1] > 0.999 ? 0.01 : 0) : mix(s.ink[0], s.ink[1], f));
    }
    let i = this.strokes.findIndex((s) => w < s.b);
    if (i < 0) i = this.strokes.length;
    if (i < this.strokes.length && tw > -0.01) {
      const s = this.strokes[i];
      if (w >= s.a) {                                   // on the board
        const f = (w - s.a) / (s.b - s.a) * (s.way.length - 1), k = Math.min(s.way.length - 2, Math.floor(f));
        const a = this.onBoard(s.g, s.way[Math.max(0, k)]), b = this.onBoard(s.g, s.way[Math.min(s.way.length - 1, k + 1)]);
        aim.set(mix(a[0], b[0], f - k), mix(a[1], b[1], f - k), 0.01);
        writing = true;
      } else {                                          // through the air to the next stroke
        const q = this.strokes[Math.max(0, i - 1)], a = this.onBoard(q.g, q.way[q.way.length - 1]), b = this.onBoard(s.g, s.way[0]);
        const f = smooth(0, 1, (w - q.b) / Math.max(1e-4, s.a - q.b));
        aim.set(mix(a[0], b[0], f), mix(a[1], b[1], f), 0.01 + Math.sin(f * Math.PI) * Math.min(0.16, 0.05 + 0.2 * Math.hypot(b[0] - a[0], b[1] - a[1])));
      }
      this.tip.copy(aim);
      if (tw < 0.25) this.tip.z += 0.55 * (1 - smooth(-0.7, 0.05, tw));
    } else if (tw > 0) this.tip.lerp(new THREE.Vector3(this.tip.x + 0.4, this.tip.y - 0.5, 4), Math.min(1, dt * 1.1));     // done: put away
    else { const s = this.strokes[0], p = this.onBoard(s.g, s.way[0]); this.tip.set(p[0], p[1], 0.01 + 1.6 * (1 - smooth(-0.65, 0, tw))); }
    this.stick.position.copy(this.tip);
    this.stick.rotation.z = Math.sin(this.now * 7) * 0.02 + (writing ? Math.sin(this.now * 23) * 0.015 : 0);
    this.stick.visible = this.tip.z < 3.4;
    this.shade.position.set(this.tip.x + this.tip.z * 0.4, this.tip.y - this.tip.z * 0.4, 0.006);
    (this.shade.material as THREE.ShaderMaterial).uniforms.k.value = 0.5 * clamp(1 - this.tip.z / 1.2);
    this.shade.visible = this.tip.z < 1.2;
    // its dust
    const P = this.dust, n = P.life.length;
    if (writing) for (let k = 0; k < 3; k++) {
      const j = P.i = (P.i + 1) % n;
      P.pos.set([this.tip.x + (Math.random() - 0.5) * 0.05, this.tip.y + (Math.random() - 0.5) * 0.05, 0.02 + Math.random() * 0.03], j * 3);
      P.vel.set([(Math.random() - 0.45) * 0.35, 0.10 - Math.random() * 0.25, 0.12 + Math.random() * 0.35], j * 3);
      P.life[j] = 0.7 + Math.random() * 0.5;
    }
    for (let j = 0; j < n; j++) if (P.life[j] > 0) {
      P.life[j] -= dt * 0.8;
      P.vel[j * 3 + 1] -= dt * 0.55;
      for (let a = 0; a < 3; a++) { P.vel[j * 3 + a] *= 1 - dt * 0.9; P.pos[j * 3 + a] += P.vel[j * 3 + a] * dt; }
    }
    P.pts.geometry.getAttribute('position').needsUpdate = true;
    P.pts.geometry.getAttribute('life').needsUpdate = true;
    const px = this.r.domElement.height / (2 * Math.tan(this.cam.fov * Math.PI / 360));
    (P.pts.material as THREE.ShaderMaterial).uniforms.px.value = px;
    this.motes.material.uniforms.px.value = px;
    // the camera: by the chalk, then back until the whole line is there
    const fov = 30, half = Math.tan(fov * Math.PI / 360);
    if (this.cam.fov !== fov) { this.cam.fov = fov; this.cam.updateProjectionMatrix(); }
    const full = Math.max(this.block.w / 0.84 / (2 * half * this.aspect), this.block.h / 0.46 / (2 * half));
    const close = Math.min(full, Math.max(3.1 / (2 * half), 3.2 / (2 * half * this.aspect)));
    const back = smooth(WRITE * 0.30, WRITE + 0.3, tw);
    const d = Math.exp(mix(Math.log(close), Math.log(full), back)) * (1 - 0.02 * smooth(WRITE, WRITE + 6, tw)) + 1.2 * (1 - smooth(-0.65, 0.5, tw));
    const hold = 1 - smooth(0.35, 0.95, back);
    const gx = (this.tip.x + 0.35) * hold, gy = (this.tip.y - 0.05) * hold;
    if (tw < WRITE) { this.look.x += (gx - this.look.x) * Math.min(1, dt * 4.2); this.look.y += (gy - this.look.y) * Math.min(1, dt * 4.2); }
    else { this.look.x += (0 - this.look.x) * Math.min(1, dt * 3); this.look.y += (0 - this.look.y) * Math.min(1, dt * 3); }
    const tilt = 1 - back;
    this.cam.position.set(this.look.x - d * 0.34 * tilt + Math.sin(this.now * 0.5) * 0.02 * d * tilt, this.look.y - d * 0.13 * tilt, d * mix(0.93, 1, back));
    this.cam.up.set(0.05 * tilt, 1, 0).normalize();
    this.cam.lookAt(this.look.x, this.look.y, 0);
    // the writing becomes a drawing
    if (tw > T1 && !this.swarm) this.raise();
    const s = tw - T1, U = 0.65;
    if (s > 0) {
      if (!this.said) { this.said = 1; this.post({ t: 'rise' }); }
      for (const g of this.glyphs) g.u.gone.value = clamp((s - U * (g.x / this.block.w + 0.5)) / 0.7);
      if (this.swarm) { this.swarm.material.uniforms.s.value = s; this.swarm.material.uniforms.px.value = this.r.domElement.height; this.swarm.visible = s < 5; }
      if (this.draw) { const q = this.draw.material.uniforms; q.s.value = s; q.uT.value = this.now; q.uDay.value = 1; }
    }
    const v = clamp((tw - T2) / (T3 - T2));
    if (tw > T2 - 0.35 && this.said < 2) { this.said = 2; this.post({ t: 'reveal' }); }
    for (const m of [this.hole, this.rim]) if (m) { m.visible = v > 0; m.material.uniforms.k.value = v * v * (1.6 - 0.6 * v); m.material.uniforms.uT.value = this.now; }
    this.veil.material.uniforms.vig.value = 0.62 * smooth(0, 1, t) * (1 - v);
    this.veil.material.uniforms.dark.value = 1 - smooth(0, 0.7, t);
    this.veil.material.uniforms.flash.value = 0;
    if (tw > T3 + 0.1) { this.setMode('over'); this.post({ t: 'done' }); }
  }
  private said = 0;

  /** The chalk of the letters takes off for the drawing: every grain knows where it comes from and where it goes. */
  private raise() {
    const sk = this.sketch, to = sk?.points ?? new Float32Array(0), n = Math.max(this.o.low ? 9000 : 26000, 1);
    const A = new Float32Array(n * 3), B = new Float32Array(n * 3), R = new Float32Array(n * 2), v = new THREE.Vector3(), cell = this.meta.cell;
    this.cam.updateMatrixWorld();
    const nt = to.length / 2;
    let k = 0, guard = 0;
    while (k < n && guard++ < n * 60) {
      const g = this.glyphs[Math.floor(Math.random() * this.glyphs.length)], c = this.meta.chars[g.ch].at;
      const x = Math.random(), y = Math.random();
      const o = ((Math.floor((c[1] + y) * cell)) * this.inkW + Math.floor((c[0] + x) * cell)) * 4;
      if (!this.ink || this.ink[o + 1] < 110) continue;
      v.set(g.x + x - 0.5, g.y + 0.5 - y, 0).project(this.cam);
      A.set([v.x, v.y, 0], k * 3);
      if (nt) { const j = Math.floor(Math.random() * nt); B.set([to[j * 2], to[j * 2 + 1], 0], k * 3); } else B.set([(Math.random() - 0.5) * 2.2, (Math.random() - 0.5) * 2.2, 0], k * 3);
      R.set([Math.random(), Math.random()], k * 2);
      k++;
    }
    const q = new THREE.BufferGeometry();
    q.setAttribute('position', new THREE.BufferAttribute(A, 3));
    q.setAttribute('to', new THREE.BufferAttribute(B, 3));
    q.setAttribute('rnd', new THREE.BufferAttribute(R, 2));
    this.swarm = new THREE.Points(q, new THREE.ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false, uniforms: { s: { value: 0 }, px: { value: 1 }, asp: { value: this.aspect } },
      vertexShader: /* glsl */`
        attribute vec3 to; attribute vec2 rnd; uniform float s, px, asp; varying float a; varying vec3 c;
        vec2 curl(vec2 p, float t) { return vec2(cos(p.y * 3.1 + t) + 0.6 * cos(p.y * 6.7 - t * 1.3 + p.x * 2.0), -cos(p.x * 2.7 - t * 0.8) - 0.6 * cos(p.x * 5.9 + t + p.y * 2.3)); }
        void main() {
          float d = 0.65 * (position.x * 0.5 / 0.84 + 0.5) + rnd.x * 0.28, u = clamp((s - d) / (1.3 + rnd.y * 0.4), 0.0, 1.0), e = u * u * (3.0 - 2.0 * u);
          vec2 p = mix(position.xy, to.xy, e);
          float m = sin(u * 3.14159);
          vec2 q = p * vec2(asp, 1.0);
          p += m * (curl(q * 1.1 + rnd * 0.5, s * 0.9 + rnd.x * 0.8) * vec2(0.13 / asp, 0.13) + vec2(0.10 * (rnd.x - 0.2) / asp, 0.20 * rnd.y + 0.04));
          a = smoothstep(0.0, 0.06, u) * (1.0 - smoothstep(2.2, 3.2, s)) * (0.55 + 0.45 * rnd.x);
          c = mix(vec3(0.98, 0.96, 0.89), vec3(1.0, 0.80, 0.46), m * (0.35 + 0.65 * step(0.6, rnd.y)));
          gl_Position = vec4(p, 0.0, 1.0);
          gl_PointSize = max(1.2, px * (0.0021 + 0.0016 * rnd.y) * (1.0 + 0.9 * m));
        }`,
      fragmentShader: 'varying float a; varying vec3 c; void main() { float d = length(gl_PointCoord - 0.5) * 2.0; gl_FragColor = vec4(c, smoothstep(1.0, 0.25, d) * a); }',
    }));
    this.swarm.frustumCulled = false;
    this.swarm.renderOrder = 20;
    this.flat.add(this.swarm);
    const quad = (o: THREE.ShaderMaterialParameters, order: number) => {
      const m = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false,
        vertexShader: 'varying vec2 v; void main() { v = position.xy; gl_Position = vec4(position.xy, 0.0, 1.0); }', ...o }));
      m.frustumCulled = false;
      m.renderOrder = order;
      this.flat.add(m);
      return m;
    };
    if (sk) {
      const t = new THREE.Texture(sk.image as unknown as HTMLImageElement);
      t.flipY = false;
      t.colorSpace = THREE.NoColorSpace;
      t.minFilter = THREE.LinearFilter;
      t.generateMipmaps = false;
      t.needsUpdate = true;
      this.tex.set('sketch', t);
      this.draw = quad({
        uniforms: { map: { value: t }, s: { value: 0 }, asp: { value: this.aspect }, uT: { value: 0 }, uDay: { value: 1 } },
        fragmentShader: `uniform sampler2D map; uniform float s, asp; varying vec2 v; ${LIGHT_GLSL}
          void main() {
            vec2 q = texture2D(map, v * 0.5 + 0.5).rg, p = v * vec2(asp, 1.0);
            float g = vn(p * 210.0) * 0.6 + vn(p * 90.0) * 0.4, th = fbm(p * 2.2);
            float on = smoothstep(0.0, 0.6, s - 1.1 - 0.8 * (v.x * 0.5 + 0.5) - 0.35 * th);
            vec2 r = vec2(p.x * 0.80 + p.y * 0.60, p.y * 0.80 - p.x * 0.60);                       // laid on with the side of the chalk, slanting
            float h = vn(vec2(r.x * 7.0, r.y * 95.0)) * 0.55 + vn(vec2(r.x * 16.0, r.y * 230.0)) * 0.45;
            float a = q.r * (0.45 + 0.75 * g) + q.g * q.g * 0.40 * smoothstep(0.30, 0.95, h * 0.62 + g * 0.42);
            gl_FragColor = vec4(vec3(0.97, 0.955, 0.90), clamp(a, 0.0, 0.96) * on);
          }`,
      }, 15) as typeof this.draw;
    }
    // the colours: holes in this canvas, with a wet, uneven rim; the game is drawn behind it
    const FRONT = `uniform float k, asp, uT; varying vec2 v;
      float h2(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x), mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y); }
      float front() { vec2 p = v * vec2(asp, 1.0);
        float n = vn(p * 1.7 + 3.0) * 0.5 + vn(p * 4.3) * 0.27 + vn(p * 11.0) * 0.15 + vn(p * 31.0) * 0.08;
        float d = length((p - vec2(0.0, 0.12)) * vec2(0.8, 1.0)) / length(vec2(asp * 0.8, 1.15));
        return k * 1.75 - (d * 0.95 + (n - 0.5) * 0.62) - 0.12; }`;
    const uni = () => ({ k: { value: 0 }, asp: { value: this.aspect }, uT: { value: 0 } });
    this.hole = quad({ uniforms: uni(), blending: THREE.CustomBlending, blendSrc: THREE.ZeroFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneMinusSrcAlphaFactor,
      fragmentShader: `${FRONT} void main() { gl_FragColor = vec4(0.0, 0.0, 0.0, smoothstep(0.0, 0.16, front())); }` }, 110) as typeof this.hole;
    this.rim = quad({ uniforms: uni(), blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      fragmentShader: `${FRONT} void main() { float f = front(), a = exp(-pow((f - 0.05) / 0.055, 2.0)) * (1.0 - smoothstep(0.75, 1.0, k)); vec2 p = v * vec2(asp, 1.0);
        gl_FragColor = vec4(vec3(1.0, 0.80, 0.48) * a * (0.30 + 0.75 * step(0.93, h2(floor(p * 190.0)))), 0.0); }` }, 111) as typeof this.rim;
  }

  // ------------------------------------------------------------------------------ every frame
  private frame(n: number, dt: number) {
    this.now = this.o.at !== undefined ? this.o.at : n;
    if (this.mode === 'wait' || this.mode === 'over') return;
    const t = n - this.t0;
    this.r.setClearColor(0x000000, 1);
    if (this.mode === 'book' || this.mode === 'dive') {
      const open = this.mode === 'dive' ? Math.pow(clamp(t / 0.95), 2.2) : 0;
      this.bookFrame(dt, open);
      const v = this.veil.material.uniforms;
      v.dark.value = this.mode === 'dive' ? smooth(0.42, 0.92, t) : 1 - smooth(0, 1.4, t);
      v.vig.value = 0.8;
      this.r.clear();
      this.r.render(this.book, this.cam);
      this.r.clearDepth();
      this.r.render(this.flat, this.flatCam);
    } else {
      this.boardFrame(dt, t);
      this.r.clear();
      this.r.render(this.board, this.cam);
      this.r.clearDepth();
      this.r.render(this.flat, this.flatCam);
    }
  }

  /** For looking at one moment: the double page and its time. */
  show(i: number, ph: number) { if (this.spreads[i]) { this.spreadAt = i; this.phase = ph; this.turned = ph > TURN; } }
}
