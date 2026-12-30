/**
 * The sounds of 和平附中, all made by calculation (no files): water under pressure, splashes, steps on the ground, the school bell.
 * Each is worked out once into a short buffer before the match; heard with distance (quieter, duller) and from its side.
 */
export type Name = 'pistol' | 'smg' | 'ar' | 'shotgun' | 'dmr' | 'sniper' | 'splash' | 'body' | 'step' | 'dry' | 'reload' | 'reloaded' | 'pick' | 'weapon' | 'hit' | 'head' | 'out' | 'burst' | 'throw' | 'chalk' | 'bell' | 'warn' | 'hurt' | 'heal' | 'umbrella' | 'win' | 'swap' | 'wind';
export const SR = 32000;

export function make(sec: number, f: (t: number, i: number) => number) {
  const n = Math.floor(sec * SR), a = new Float32Array(n);
  let peak = 1e-6;
  for (let i = 0; i < n; i++) { a[i] = f(i / SR, i); peak = Math.max(peak, Math.abs(a[i])); }
  const k = 0.95 / peak, fade = Math.min(400, n);
  for (let i = 0; i < n; i++) a[i] *= k * Math.min(1, (n - i) / fade);
  return a;
}
/** Noise through a two-pole band (centre, width in Hz), both may move. */
export function band(fc: (t: number) => number, q: number) {
  let lo = 0, bp = 0;
  return (t: number) => { const f = 2 * Math.sin(Math.PI * Math.min(0.24, fc(t) / SR)); lo += f * bp; bp += f * (Math.random() * 2 - 1 - lo - q * bp); return bp; };
}
export const env = (t: number, a: number, d: number) => t < a ? t / a : Math.exp(-(t - a) / d);
/** A jet: a thump of air, then water hissing out, with a wet warble. */
function jet(sec: number, low: number, hi: number, thump: number, d: number) {
  const hiss = band((t) => hi * (0.55 + 0.45 * Math.exp(-t * 18)), 0.5), body = band((t) => low * 3 * (1 + Math.exp(-t * 30)), 0.7);
  let ph = 0;
  return make(sec, (t) => {
    ph += 2 * Math.PI * (low * (1 + 1.6 * Math.exp(-t * 55))) / SR;
    return Math.sin(ph) * thump * env(t, 0.001, 0.035 + d * 0.25) + body(t) * 0.8 * env(t, 0.002, d * 0.7) + hiss(t) * 0.75 * env(t, 0.003, d) * (1 + 0.35 * Math.sin(t * 260 + 3 * Math.sin(t * 90)));
  });
}
function drops(sec: number, n: number, f0: number, f1: number) {
  const l = Array.from({ length: n }, (_, i) => ({ t: Math.pow(i / n, 1.4) * sec * 0.7, f: f0 + Math.random() * (f1 - f0), a: Math.random() }));
  return (t: number) => { let s = 0; for (const o of l) { const u = t - o.t; if (u > 0 && u < 0.05) s += Math.sin(2 * Math.PI * o.f * u * (1 + u * 9)) * Math.exp(-u * 95) * o.a; } return s; };
}
export const bellTone = (t: number, f: number, d: number) => (Math.sin(6.2832 * f * t) + 0.5 * Math.sin(6.2832 * f * 2.76 * t) * Math.exp(-t * 3) + 0.25 * Math.sin(6.2832 * f * 5.4 * t) * Math.exp(-t * 6)) * Math.exp(-t / d);

export const RECIPES: Record<Name, () => Float32Array> = {
  pistol: () => jet(0.2, 210, 5200, 0.6, 0.045), smg: () => jet(0.17, 190, 4600, 0.7, 0.038), ar: () => jet(0.26, 135, 4000, 1, 0.055),
  shotgun: () => jet(0.55, 78, 2600, 1.5, 0.14), dmr: () => jet(0.36, 110, 3700, 1.2, 0.08), sniper: () => jet(0.8, 66, 3000, 1.7, 0.19),
  splash: () => { const b = band((t) => 2400 - 3000 * t, 0.7), k = drops(0.26, 9, 900, 2800); return make(0.26, (t) => b(t) * env(t, 0.002, 0.04) + k(t) * 0.5); },
  body: () => { const b = band((t) => 1500 - 2000 * t, 0.6), k = drops(0.3, 7, 600, 1800); return make(0.3, (t) => b(t) * env(t, 0.002, 0.06) * 1.2 + Math.sin(6.28 * 150 * t) * Math.exp(-t * 40) * 0.5 + k(t) * 0.4); },
  step: () => { const b = band(() => 420, 0.9), h = band(() => 2300, 1.1); return make(0.14, (t) => b(t) * env(t, 0.004, 0.028) + h(t) * 0.28 * env(t, 0.002, 0.016)); },
  dry: () => { const h = band(() => 3300, 0.4); return make(0.07, (t) => h(t) * env(t, 0.0006, 0.007) + Math.sin(6.28 * 900 * t) * env(t, 0.0006, 0.009) * 0.5); },
  reload: () => { const h = band(() => 2500, 0.35), g = band((t) => 700 + 900 * t, 0.25); return make(0.5, (t) => h(t) * (env(t, 0.001, 0.01) + (t > 0.2 ? env(t - 0.2, 0.001, 0.014) * 0.9 : 0)) + g(t) * 0.35 * (t > 0.05 && t < 0.42 ? Math.sin((t - 0.05) / 0.37 * 3.14) * (0.5 + 0.5 * Math.sin(t * 75)) : 0)); },
  reloaded: () => { const h = band(() => 2900, 0.35); return make(0.2, (t) => h(t) * (env(t, 0.001, 0.008) + (t > 0.09 ? env(t - 0.09, 0.001, 0.012) * 1.3 : 0)) + (t > 0.09 ? Math.sin(6.28 * 240 * t) * env(t - 0.09, 0.001, 0.018) * 0.7 : 0)); },
  swap: () => { const h = band((t) => 1300 + 3000 * t, 0.5); return make(0.16, (t) => h(t) * (Math.sin(Math.min(1, t / 0.1) * 3.14) * 0.4 + (t > 0.09 ? env(t - 0.09, 0.001, 0.01) : 0))); },
  pick: () => make(0.16, (t) => Math.sin(6.28 * (620 + (t > 0.05 ? 320 : 0)) * t) * env(t, 0.003, 0.05)),
  weapon: () => { const h = band(() => 2100, 0.35); return make(0.24, (t) => h(t) * (env(t, 0.001, 0.012) + (t > 0.1 ? env(t - 0.1, 0.001, 0.016) * 1.2 : 0)) + Math.sin(6.28 * 520 * t) * env(t, 0.004, 0.06) * 0.25); },
  hit: () => make(0.07, (t) => (Math.sin(6.28 * 1750 * t) + 0.5 * Math.sin(6.28 * 2650 * t)) * env(t, 0.0008, 0.014)),
  head: () => make(0.16, (t) => (Math.sin(6.28 * 2300 * t) + 0.6 * Math.sin(6.28 * 3480 * t)) * env(t, 0.0008, 0.035)),
  out: () => { const b = band((t) => 1800 * Math.exp(-t * 3), 0.6), k = drops(0.8, 22, 500, 2200); return make(0.8, (t) => b(t) * env(t, 0.005, 0.16) + k(t) * 0.6 + bellTone(t, 880, 0.18) * 0.25 + (t > 0.09 ? bellTone(t - 0.09, 1320, 0.22) * 0.25 : 0)); },
  burst: () => { const b = band((t) => 260 + 2600 * Math.exp(-t * 9), 0.45), k = drops(1, 40, 400, 2400); return make(1, (t) => b(t) * env(t, 0.002, 0.16) * 1.4 + Math.sin(6.28 * (60 + 90 * Math.exp(-t * 22)) * t) * env(t, 0.002, 0.13) + k(t) * 0.55); },
  throw: () => { const b = band((t) => 500 + 1800 * Math.sin(Math.min(1, t / 0.25) * 3.14), 0.4); return make(0.26, (t) => b(t) * Math.sin(Math.min(1, t / 0.25) * 3.14)); },
  chalk: () => { const b = band((t) => 1100 * Math.exp(-t * 1.6) + 200, 0.8); return make(0.9, (t) => b(t) * env(t, 0.02, 0.25)); },
  bell: () => make(3.4, (t) => { let s = 0; for (let i = 0; i < 4; i++) { const u = t - i * 0.55; if (u > 0) s += bellTone(u, [660, 523, 587, 392][i], 0.55); } return s; }),
  warn: () => make(0.9, (t) => { let s = 0; for (let i = 0; i < 3; i++) { const u = t - i * 0.2; if (u > 0) s += bellTone(u, 780, 0.14); } return s; }),
  hurt: () => { const b = band((t) => 700 - 900 * t, 0.6); return make(0.22, (t) => b(t) * env(t, 0.002, 0.05) + Math.sin(6.28 * 95 * t) * env(t, 0.002, 0.05)); },
  heal: () => make(0.6, (t) => bellTone(t, 660, 0.2) * 0.6 + (t > 0.12 ? bellTone(t - 0.12, 990, 0.26) * 0.6 : 0)),
  umbrella: () => { const b = band((t) => 300 + 900 * Math.exp(-t * 8), 0.6); return make(0.45, (t) => b(t) * env(t, 0.012, 0.09) * (1 + 0.4 * Math.sin(t * 130))); },
  win: () => make(3, (t) => { let s = 0; [523, 659, 784, 1047, 784, 1047].forEach((f, i) => { const u = t - i * 0.17; if (u > 0) s += bellTone(u, f, i > 4 ? 0.8 : 0.3); }); return s; }),
  wind: () => { const b = band((t) => 420 + 160 * Math.sin(t * 3.14), 0.9); return make(2, (t) => b(t)); },
};

/** N: the names of its sounds (the 抓老六 game brings its own on top of these: src/hunt/sound.ts). */
export class Sound<N extends string = Name> {
  protected ctx: AudioContext | null = null;
  constructor(private recipes: Partial<Record<N | Name, () => Float32Array>> = RECIPES as Partial<Record<N | Name, () => Float32Array>>) {}
  protected out!: GainNode; private master!: GainNode;
  private buf = new Map<N | Name, AudioBuffer>();
  private voices = 0;
  private wind: { s: AudioBufferSourceNode; g: GainNode } | null = null;
  private x = 0; private y = 0; private z = 0; private rx = 1; private rz = 0;
  private last = new Map<N | Name, number>();

  /** Must follow a click or a tap; works the sounds out a few at a time. */
  async open(breathe: () => Promise<void>) {
    try {
      const ctx = this.ctx = new AudioContext({ latencyHint: 'interactive' });
      this.master = ctx.createGain(); this.master.gain.value = 0.55;
      const c = ctx.createDynamicsCompressor();
      c.threshold.value = -16; c.ratio.value = 5; c.attack.value = 0.002; c.release.value = 0.12;
      this.out = ctx.createGain();
      this.out.connect(c).connect(this.master).connect(ctx.destination);
      void ctx.resume();
      for (const k of Object.keys(this.recipes) as (N | Name)[]) {
        await breathe();
        const a = this.recipes[k]!(), b = ctx.createBuffer(1, a.length, SR);
        b.copyToChannel(a as Float32Array<ArrayBuffer>, 0);
        this.buf.set(k, b);
      }
    } catch (e) { console.warn('battle sound:', e); }
  }
  /** Where the ears are. */
  ears(x: number, y: number, z: number, yaw: number) { this.x = x; this.y = y; this.z = z; this.rx = Math.cos(yaw); this.rz = -Math.sin(yaw); }

  play(k: N | Name, vol = 1, rate = 1) { this.start(k, vol, rate, 0, 20000); }
  /** From a place: how far it carries (m). */
  at(k: N | Name, x: number, y: number, z: number, vol: number, reach: number, rate = 1) {
    const dx = x - this.x, dy = y - this.y, dz = z - this.z, d = Math.hypot(dx, dy, dz);
    if (d > reach) return;
    const g = vol * Math.pow(1 - d / reach, 1.6) / (1 + d * 0.035);
    if (g < 0.008) return;
    this.start(k, g, rate, d < 0.6 ? 0 : Math.max(-0.85, Math.min(0.85, (dx * this.rx + dz * this.rz) / d * 0.9)), 16000 * Math.exp(-d / 48) + 500);
  }
  private start(k: N | Name, vol: number, rate: number, pan: number, cut: number) {
    const c = this.ctx, b = this.buf.get(k);
    if (!c || !b || c.state !== 'running' || this.voices > 26) return;
    const t = c.currentTime;
    if (t - (this.last.get(k) ?? -1) < 0.018) return;                       // (nine drops of one shot are one sound)
    this.last.set(k, t);
    const s = c.createBufferSource(), g = c.createGain();
    s.buffer = b; s.playbackRate.value = rate * (0.96 + Math.random() * 0.08);
    g.gain.value = vol;
    let n: AudioNode = s;
    if (cut < 15000) { const f = c.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = cut; n = n.connect(f); }
    n = n.connect(g);
    if (pan) { const p = c.createStereoPanner(); p.pan.value = pan; n = n.connect(p); }
    n.connect(this.out);
    this.voices++;
    s.onended = () => { this.voices--; n.disconnect(); };
    s.start();
  }
  /** Air rushing by while falling: 0..1. */
  air(v: number) {
    const c = this.ctx, b = this.buf.get('wind');
    if (!c || !b) return;
    if (!this.wind) { if (v < 0.02) return; const s = c.createBufferSource(), g = c.createGain(); s.buffer = b; s.loop = true; g.gain.value = 0; s.connect(g).connect(this.out); s.start(); this.wind = { s, g }; }
    this.wind.g.gain.setTargetAtTime(v * 0.5, c.currentTime, 0.15);
    this.wind.s.playbackRate.setTargetAtTime(0.7 + v * 0.8, c.currentTime, 0.2);
  }
  pause(on: boolean) { if (this.ctx) void (on ? this.ctx.suspend() : this.ctx.resume()); }
  close() { const c = this.ctx; this.ctx = null; if (c) setTimeout(() => void c.close(), 600); }
}
