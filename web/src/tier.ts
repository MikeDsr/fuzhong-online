import * as THREE from 'three';
import { isTouch } from './input';

/**
 * Quality tiers (owner): 高 = a computer with its own graphics card, exactly the game as it was (v1.2);
 * 中 = a computer with integrated graphics; 低 = phones. The aim is to keep the picture and lighten what a
 * weaker device pays for:
 *  - 中: the same model and textures as 高; drawn at up to 1.5 x the screen's CSS pixels (高: 2 x) and, if
 *    it still runs slow, at a lower resolution until it does (render scale, see Adaptive); grass a bit sparser.
 *  - 低: as 中, plus the baked colour atlases at 2048 instead of 4096 (scene_low.glb, tools/tiers.mjs: GPU
 *    memory 1.1 GB -> under 0.5 GB, the light maps with their sharp shadows stay 4K), the phone grass, drawn
 *    at up to 2 x (sharp on dense phone screens) and without the logarithmic depth buffer.
 *  - 中 / 低: the sky drawn once into a cube texture; the render scale only steps down, never oscillates.
 * Chosen automatically from the graphics chip the browser reports (menu 游戏 → 画质 overrides; ?q=high|mid|low
 * for tests): 高 only when the card is clearly strong, 中 when unsure; if 自动 then runs slow it steps down
 * (TierWatch). The model and textures are picked at start, so a manual change applies after reloading.
 */
export type Tier = 'high' | 'mid' | 'low';
export type Quality = 'auto' | Tier;
export const TIER_NAME: Record<Tier, string> = { high: '高', mid: '中', low: '低' };

export interface TierCfg {
  tier: Tier;
  maxRatio: number;        // pixel ratio to start at (times CSS pixels, capped by the screen's own)
  minRatio: number;        // the render scale never goes below this (sharpness floor)
  grass: 0 | 1 | 2;        // 0 full (computers in v1.2), 1 a little sparser, 2 phones (as in v1.2 on phones)
  adaptive: boolean;       // step the resolution down if it keeps running slow (never back up: no hitches)
  lowScene: boolean;       // scene_low.glb (2K colour atlases)
  skyCube: number;         // 0: the sky shader every frame (高); else drawn once into a cube texture this size
  logDepth: boolean;       // logarithmic depth buffer (no flicker of thin layers far off; costly on phone GPUs)
  pack: boolean;           // the big textures compressed on the card (texpack.ts)
  lodPx: number;           // far things with fewer triangles: the error allowed, in drawn pixels (lod.ts; 0: never)
  near: number;            // camera near plane (m): further out = finer depth without the log buffer
}

export function tierCfg(t: Tier): TierCfg {
  // 高 is v1.2 as it was, phones included (1.5 x, phone grass)
  if (t === 'high') return { tier: t, maxRatio: isTouch ? 1.5 : 2, minRatio: isTouch ? 1.5 : 2, grass: isTouch ? 2 : 0, adaptive: false, lowScene: false, skyCube: 0, logDepth: true, pack: false, lodPx: 0, near: 0.1 };
  if (t === 'mid') return { tier: t, maxRatio: 1.5, minRatio: 0.85, grass: isTouch ? 2 : 1, adaptive: true, lowScene: false, skyCube: 1024, logDepth: false, pack: true, lodPx: 0.7, near: 0.25 };
  // phones: sharp (up to 2 x; the screens are small and dense), never below 1.25 x. No log depth buffer:
  // writing depth per pixel stops phone GPUs from skipping hidden pixels; with the near plane at 0.25 m the
  // screenshots match 高 except a few edge pixels (tools/views.py, distant window frames)
  // (a computer at 低 has a weak chip and a big screen: it may go as low as 中 does)
  return { tier: t, maxRatio: isTouch ? 2 : 1.5, minRatio: isTouch ? 1.25 : 0.85, grass: 2, adaptive: true, lowScene: true, skyCube: 512, logDepth: false, pack: true, lodPx: 1.1, near: 0.25 };
}

/** The graphics chip's name, read from a throwaway context before the game's renderer is made. */
export function probeGpu(): string {
  try {
    const c = document.createElement('canvas');
    const gl = (c.getContext('webgl2') ?? c.getContext('webgl')) as WebGL2RenderingContext | null;
    if (!gl) return '';
    const name = gpuName(gl);
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return name;
  } catch { return ''; }
}

/** The graphics chip's name as the browser gives it ('' if it hides it). */
export function gpuName(gl: WebGLRenderingContext | WebGL2RenderingContext): string {
  try {
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    const s = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    return String(s ?? '');
  } catch { return ''; }
}

/**
 * Which tier suits this device. 高 only for a graphics card that is clearly strong enough; whenever the
 * chip is unknown or in between (thin-and-light laptops: MX, RTX x050 / GTX laptop chips, the Arc built
 * into Intel Core Ultra, mobile Radeons, a renderer the browser hides) it starts at 中 (owner). If it then
 * still runs slow, TierWatch steps it down.
 */
export function detectTier(gpu: string): Tier {
  const g = gpu.toLowerCase();
  const ua = navigator.userAgent;
  const phone = /android|iphone|ipod|mobile|harmonyos/i.test(ua) || (navigator as any).userAgentData?.mobile === true
    || (/macintosh/i.test(ua) && navigator.maxTouchPoints > 1)                       // iPad (says Mac)
    || /ipad|tablet/i.test(ua);
  if (phone) return 'low';
  if (/swiftshader|llvmpipe|software|microsoft basic/.test(g)) return 'low';        // no real graphics chip
  let t: Tier = strongGpu(g) ? 'high' : 'mid';                                       // unknown / in between: 中
  // the weakest built-in chips: measured on a Radeon 610M 2026-12-26 中 ran at 31-47 frames, 低 at 47-93 (Intel HD / UHD are of the same class: a guess)
  if (/radeon(?:\(tm\))?\s*(610m|r[2-7]\b)|intel(?:\(r\))?\s*u?hd graphics/.test(g)) return 'low';
  if (t === 'mid' && isTouch && !/nvidia|geforce|radeon|intel|iris|uhd|apple|vega|arc/.test(g)) t = 'low';
  const mem = (navigator as any).deviceMemory as number | undefined;                // Chrome: GB of RAM, rounded
  if (mem !== undefined && mem <= 4) t = t === 'high' ? 'mid' : 'low';
  const cores = navigator.hardwareConcurrency;
  if (t === 'high' && cores > 0 && cores <= 4) t = 'mid';                           // a weak CPU: NPCs, physics
  return t;
}

/** A graphics card that runs 高 (v1.2: 2 x resolution, full grass, live sky) without trouble. */
export function strongGpu(g: string): boolean {
  const laptop = /laptop|max-q|mobile|notebook/.test(g);
  let m = g.match(/rtx\s*(\d{4})/);                         // GeForce RTX 2060 .. 5090 (x050: in between)
  if (m && !/rtx\s*a\d/.test(g)) return Math.floor((+m[1] % 100) / 10) >= 6;    // laptops too: x060 and up
  m = g.match(/gtx\s*(\d{3,4})/);                           // desktop GTX 1060 / 1070 / 1080 / 1660
  if (m) return !laptop && +m[1] >= 1060 && Math.floor((+m[1] % 100) / 10) >= 6;
  if (/titan/.test(g)) return true;
  m = g.match(/radeon(?:\(tm\))?\s*rx\s*(\d{3,4})([a-z]?)\b/);         // (suffix glued on: 6600m)
  if (m) {
    const n = +m[1], mob = m[2] === 'm' || m[2] === 's';  // 6600M, 7600S: laptop chips
    const cls = n >= 1000 ? Math.floor((n % 1000) / 100) : (n >= 470 && n < 600 && n % 100 >= 70 ? 6 : 0);
    return mob ? cls >= 7 : cls >= 6;                       // RX 470/570/580, 5600 and up; not 5500/6400/6500
  }
  m = g.match(/arc\(tm\)\s*a(\d)\d{2}(m?)/);                // Arc A580/A750/A770 (desktop); not the built-in Arc
  if (m) return +m[1] >= 5 && !m[2];
  return /apple m\d+ (pro|max|ultra)/.test(g);
}

/**
 * The tier to run: ?q= (tests), else the menu choice, else detected. For 自动, a tier this graphics chip
 * was found too slow for before (profile.autoCap, set by TierWatch) is not used again.
 */
export function chooseTier(choice: Quality, gpu: string, cap: { gpu: string; tier: Tier } | null) {
  const detected = detectTier(gpu);
  const capped = cap && cap.gpu === gpu && RANK[cap.tier] < RANK[detected] ? cap.tier : null;
  const autoTier: Tier = capped ?? detected;
  const q = new URLSearchParams(location.search).get('q');
  if (q === 'high' || q === 'mid' || q === 'low') return { tier: q as Tier, auto: false, detected, autoTier, capped: !!capped };
  if (choice !== 'auto') return { tier: choice as Tier, auto: false, detected, autoTier, capped: !!capped };
  return { tier: autoTier, auto: true, detected, autoTier, capped: !!capped };
}

export const RANK: Record<Tier, number> = { low: 0, mid: 1, high: 2 };

/**
 * 自动 only: watches the frame rate while the game is played (every 2 s, after a settling time) and says
 * when it has been slow (under 38 fps) for 6 s in a row. main.ts then steps 高 down to 中 on the spot (same
 * model, lower resolution, sparser grass, baked sky), and when 中 is already at its lowest resolution and
 * still slow, remembers 低 for the next start (低 is a different model: it needs a reload).
 */
export class TierWatch {
  private acc = 0;
  private n = 0;
  private slow = 0;
  private wait = 8;                // seconds before measuring (loading, shader compiles, first paths)

  /** `ready` = allowed to judge now (for 中: the render scale is already at its floor). True = too slow. */
  update(dt: number, active: boolean, ready = true): boolean {
    if (!active || dt > 0.25) { this.acc = 0; this.n = 0; return false; }   // menu, hidden tab, a hitch
    if (this.wait > 0) { this.wait -= dt; return false; }
    this.acc += dt; this.n++;
    if (this.acc < 2) return false;
    const fps = this.n / this.acc;
    this.acc = 0; this.n = 0;
    if (!ready || fps >= 38) { this.slow = 0; return false; }
    if (++this.slow < 3) return false;
    this.slow = 0;
    this.wait = 8;
    return true;
  }
}

/**
 * Render scale for 中 / 低: every 2 s look at the frame rate; after two slow windows in a row (under
 * 40 fps for 4 s) draw at a lower resolution, one step at a time down to the tier's floor. It never goes
 * back up: each change of resolution is itself a hitch, and going up and down was felt as stutter.
 */
const SCALE = 'fz-scale-v1';                     // (forgotten after 14 days: drivers and browsers get better)
export class Adaptive {
  private acc = 0;
  private n = 0;
  private slow = 0;
  private wait = 6;                // seconds before measuring (loading, shader compiles, first paths)
  private readonly step: number;

  constructor(private renderer: THREE.WebGLRenderer, readonly max: number, readonly min: number, private who: string) {
    this.step = Math.max(0.1, (max - min) / 3);
    // where it ended up last time on this chip: it starts there, for a change in the middle of the game is a hitch (up to 1 s on a Radeon 610M)
    try {
      const s = JSON.parse(localStorage.getItem(SCALE) ?? 'null');
      if (s?.who === who && s.ratio >= min && s.ratio < max && innerWidth * innerHeight >= s.css * 0.8 && Date.now() - s.at < 14 * 864e5) {
        renderer.setPixelRatio(s.ratio); renderer.setSize(innerWidth, innerHeight);
      }
    } catch { /* begins at the top */ }
  }

  get scale() { return this.renderer.getPixelRatio() / this.max; }

  /** At the lowest resolution it will go to. */
  get atFloor() { return this.renderer.getPixelRatio() <= this.min + 1e-3; }

  /** Call once a frame with the frame time; `active` = the game is being played (not the menu). */
  update(dt: number, active: boolean) {
    if (!active || dt > 0.25) { this.acc = 0; this.n = 0; return; }   // menu, hidden tab, a hitch
    if (this.wait > 0) { this.wait -= dt; return; }
    this.acc += dt; this.n++;
    if (this.acc < 2) return;
    const fps = this.n / this.acc;
    this.acc = 0; this.n = 0;
    const r = this.renderer.getPixelRatio();
    if (fps >= 40 || r <= this.min + 1e-3) { this.slow = 0; return; }
    if (++this.slow < 2) return;
    this.slow = 0;
    this.wait = 3;                 // let the new size settle before judging it
    this.renderer.setPixelRatio(Math.max(this.min, r - this.step));
    this.renderer.setSize(innerWidth, innerHeight);
    try { localStorage.setItem(SCALE, JSON.stringify({ who: this.who, ratio: this.renderer.getPixelRatio(), css: innerWidth * innerHeight, at: Date.now() })); } catch { /* found again next time */ }
  }
}
