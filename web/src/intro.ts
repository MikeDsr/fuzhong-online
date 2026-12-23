/**
 * The opening (owner 2026-12-22: 炫酷、回忆杀、催人泪下): the page around it, its sound, the order of things. What one sees is
 * drawn by stage.ts, in a worker: a pop-up book of the school while the campus loads, then the blackboard whose writing
 * turns into the school gate.
 *
 * - Nobody waits for it: once the campus is in, 进入校园 is there; 跳过 / Esc ends the rest at once.
 *   In the same browser tab it plays once (the book still turns while loading); ?intro=0 leaves it out, ?intro=1 always
 *   plays it, ?npc=0 (screenshot scripts): out.
 * - While the stage covers everything the game does not draw (covers), and that is when the interiors are unpacked.
 * - Sound: browsers allow it only after a tap or key. All of it is made here: the bell, the chalk, and the
 *   melody of 送别 (J. P. Ordway, 1868; words by 李叔同: long out of copyright) on the game's own piano (piano.ts).
 */
import { renderNote } from './piano';
import type { Sketch, Stage } from './stage';

const $ = (id: string) => document.getElementById(id)!;
const Q = location.search;
const SEEN = 'fz-intro-seen';
const BASE = new URL('./assets/ui/intro/', location.href).href;
const PLAIN = /[?&](npc|intro)=0/.test(Q);

// ---------------------------------------------------------------- sound
const SR = 24000;
/** 送别, C major, quarter = 1: [midi, beats]. */
const M = (() => {
  const a: [number, number][] = [[67, 1], [64, .5], [67, .5], [72, 2], [69, 1], [72, 1], [67, 2], [67, 1], [60, .5], [62, .5], [64, 1], [62, .5], [60, .5], [62, 4]];
  const b: [number, number][] = [[67, 1], [64, .5], [67, .5], [72, 1.5], [71, .5], [69, 1], [72, 1], [67, 2], [67, 1], [62, .5], [64, .5], [65, 1.5], [59, .5], [60, 4]];
  const c: [number, number][] = [[69, 1], [72, 1], [72, 2], [71, 1], [69, .5], [71, .5], [72, 2], [69, .5], [71, .5], [72, .5], [69, .5], [69, .5], [67, .5], [64, .5], [60, .5], [62, 4]];
  return [...a, ...b, ...c, ...b];
})();
/** Left hand: one broken chord per half bar (root, fifth, tenth, fifth). */
const CH: Record<string, number[]> = { C: [36, 43, 52, 55], F: [41, 48, 57, 60], G: [43, 50, 59, 62], A: [45, 52, 60, 64] };
const HARM = 'CCFCCCGGCCFCGGCCFFGCFCGGCCFCGGCC'.split('');

class Sound {
  ctx: AudioContext | null = null;
  private out!: GainNode;
  private music!: GainNode;
  private fx!: GainNode;                 // bell, chalk, eraser
  private notes = new Map<number, Float32Array<ArrayBuffer>>();
  private until = 0;                      // the song's end on the audio clock
  muted = false;

  /** The piano's notes, one at a time between other work, before anyone may ask for them. */
  async prepare() {
    const need = new Set([...M.map((n) => n[0]), ...Object.values(CH).flat()]);
    for (const m of need) {
      await new Promise((r) => setTimeout(r, 60));
      this.note(m);
    }
  }
  private note(m: number) {
    let d = this.notes.get(m);
    if (!d) { d = renderNote(m, SR); this.notes.set(m, d); }
    return d;
  }

  /** On a tap / key: only then may a page make a sound. */
  unlock() {
    if (this.ctx) { if (this.ctx.state === 'suspended') void this.ctx.resume(); return; }
    let ctx: AudioContext;
    try { ctx = new AudioContext(); } catch { return; }
    this.ctx = ctx;
    this.out = ctx.createGain();
    this.out.gain.value = this.muted ? 0 : 0.9;
    this.out.connect(ctx.destination);
    // a big empty hall: decaying noise, darker as it dies
    const len = Math.floor(ctx.sampleRate * 3.2), ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch);
      let lp = 0;
      for (let i = 0; i < len; i++) {
        const t = i / len;
        lp += (0.5 - 0.42 * t) * ((Math.random() * 2 - 1) - lp);
        d[i] = lp * Math.pow(1 - t, 3.2);
      }
    }
    const rev = ctx.createConvolver();
    rev.buffer = ir;
    const wet = ctx.createGain();
    wet.gain.value = 0.42;
    this.fx = ctx.createGain();
    this.fx.connect(this.out);
    this.music = ctx.createGain();
    this.music.connect(this.out);
    this.music.connect(rev).connect(wet).connect(this.out);
  }
  mute(on: boolean) {
    this.muted = on;
    if (this.ctx) this.out.gain.setTargetAtTime(on ? 0 : 0.9, this.ctx.currentTime, 0.08);
  }

  /** The song, all of it put on the audio clock at once: it plays on through any stutter of the page. */
  song(after = 0.2) {
    const c = this.ctx;
    if (!c || c.currentTime < this.until) return;
    const beat = 60 / 69, t0 = c.currentTime + after;
    const play = (midi: number, at: number, vel: number) => {
      const data = this.note(midi), b = c.createBuffer(1, data.length, SR);
      b.copyToChannel(data, 0);
      const s = c.createBufferSource(), g = c.createGain();
      s.buffer = b;
      g.gain.value = vel;
      s.connect(g).connect(this.music);
      s.start(Math.max(c.currentTime, t0 + at));
    };
    let x = 0;
    const total = M.reduce((s, n) => s + n[1], 0);
    this.until = t0 + total * beat + 3;
    const slow = (q: number) => q * beat + (q > total - 6 ? (q - total + 6) ** 2 * 0.05 : 0);      // the end lingers
    for (const [m, d] of M) { play(m, slow(x) + 0.012, x % 4 === 0 ? 0.95 : 0.8); x += d; }
    HARM.forEach((h, i) => CH[h].forEach((m, k) => play(m, slow(i * 2 + k * 0.5), k ? 0.26 : 0.4)));
  }
  /** The board is gone (or skipped): no chalk or bell after it, the song goes on. */
  hush() { if (this.ctx) this.fx.gain.setTargetAtTime(0, this.ctx.currentTime, 0.12); }
  fade(sec: number) {
    if (this.ctx) this.music?.gain.setTargetAtTime(0, this.ctx.currentTime, sec / 3);
  }
  close(sec: number) {
    const c = this.ctx;
    this.fade(sec);
    if (c) setTimeout(() => void c.close().catch(() => {}), sec * 1000 + 1500);
    this.notes.clear();
  }

  private noise(at: number, dur: number, freq: number, q: number, vol: number, type: BiquadFilterType = 'bandpass') {
    const c = this.ctx;
    if (!c) return;
    const n = Math.floor(dur * c.sampleRate), b = c.createBuffer(1, n, c.sampleRate), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.sin(Math.PI * Math.min(1, (i / n) * 1.02)) ** .6;
    const s = c.createBufferSource(), f = c.createBiquadFilter(), g = c.createGain();
    s.buffer = b; f.type = type; f.frequency.value = freq; f.Q.value = q; g.gain.value = vol;
    s.connect(f).connect(g).connect(this.fx);
    s.start(c.currentTime + at);
  }
  /** One stroke of chalk: the tap as it lands, the dry scrape after it. */
  chalk(at: number, dur: number) {
    this.noise(at, 0.018, 1700, 1.5, 0.5);
    this.noise(at + 0.012, Math.max(0.04, dur), 3100 + Math.random() * 1500, 1.1, 0.075);
  }
  /** A page turned; a camera's shutter; the dust taking off. */
  page() { this.noise(0.02, 0.42, 2100, 0.5, 0.10); this.noise(0.34, 0.16, 900, 0.7, 0.09); }
  shutter() { this.noise(0, 0.02, 2600, 1.2, 0.35); this.noise(0.07, 0.03, 1700, 1.2, 0.30); }
  wind() { this.noise(0, 3.6, 620, 0.5, 0.10); this.noise(0.4, 3.0, 2400, 0.8, 0.030); }

  /** The electric bell in the corridor: a clapper on a steel gong, ~13 strokes a second. */
  bell(dur = 2.7) {
    const c = this.ctx;
    if (!c) return;
    const sr = c.sampleRate, n = Math.floor((dur + 1.3) * sr), b = c.createBuffer(1, n, sr), d = b.getChannelData(0);
    const part: [number, number, number][] = [[742, .5, .9], [1187, .8, .55], [1893, 1, .42], [2764, .75, .28], [3718, .5, .18], [5021, .3, .1]];
    const hits: number[] = [];
    for (let t = 0; t < dur; t += 0.076 + Math.random() * 0.004) hits.push(t);
    for (const [f, a, tau] of part) {
      // each stroke adds to what still rings
      let e = 0, k = 0;
      const dec = Math.exp(-1 / (tau * .5 * sr)), w = 2 * Math.PI * f / sr;
      for (let i = 0; i < n; i++) {
        if (k < hits.length && i >= hits[k] * sr) { e = Math.min(1.5, e + .75); k++; }
        d[i] += Math.sin(w * i) * e * a * .12;
        e *= dec;
      }
    }
    const s = c.createBufferSource(), g = c.createGain(), lp = c.createBiquadFilter();
    s.buffer = b; lp.type = 'lowpass'; lp.frequency.value = 4200;             // heard through the corridor
    g.gain.value = 0.30;
    s.connect(lp).connect(g).connect(this.fx);
    s.start(c.currentTime + 0.05);
  }
}

// ---------------------------------------------------------------- the stage, in its worker (or here, on an old browser)
type Msg = { t: string; [k: string]: unknown };
class Theatre {
  private w: Worker | null = null;
  private s: Stage | null = null;
  constructor(canvas: HTMLCanvasElement, private on: (m: Msg) => void) {
    const phone = matchMedia('(pointer: coarse)').matches;
    const size = () => ({ w: innerWidth, h: innerHeight, dpr: Math.min(devicePixelRatio || 1, phone ? 1.5 : 2) });
    const o = { ...size(), base: BASE, low: phone };
    if (typeof canvas.transferControlToOffscreen === 'function' && typeof Worker === 'function') {
      this.w = new Worker(new URL('./stage.worker.ts', import.meta.url), { type: 'module' });
      this.w.onmessage = (e) => this.on(e.data as Msg);
      this.w.onerror = (e) => { console.warn('stage:', e.message); this.on({ t: 'fail' }); };
      const c = canvas.transferControlToOffscreen();
      this.w.postMessage({ t: 'open', canvas: c, o }, [c]);
    } else {
      void import('./stage').then((m) => { this.s = new m.Stage(canvas, o, (x) => this.on(x)); }).catch(() => this.on({ t: 'fail' }));
    }
    addEventListener('resize', () => { const z = size(); this.w?.postMessage({ t: 'resize', ...z }); this.s?.resize(z.w, z.h, z.dpr); });
    addEventListener('pointermove', (e) => {
      const x = e.clientX / innerWidth * 2 - 1, y = e.clientY / innerHeight * 2 - 1;
      this.w?.postMessage({ t: 'pointer', x, y });
      this.s?.pointer(x, y);
    }, { passive: true });
  }
  ready() { this.w?.postMessage({ t: 'ready' }); this.s?.ready(); }
  enter() { this.w?.postMessage({ t: 'enter' }); void this.s?.enter(); }
  sketch(k: Sketch) { this.w?.postMessage({ t: 'sketch', k }, [k.image, k.points.buffer]); this.s?.setSketch(k); }
  show(i: number, ph: number) { this.w?.postMessage({ t: 'show', i, ph }); this.s?.show(i, ph); }
  close() {
    this.w?.postMessage({ t: 'close' });                                  // (it empties itself slowly and then sleeps)
    this.s?.dispose();
    this.w = this.s = null;
  }
}

/** The game's picture as a chalk drawing: its lines (red), its light parts (green), and places on the lines for the dust. */
async function makeSketch(src: HTMLCanvasElement): Promise<Sketch> {
  const w = Math.min(1400, src.width), h = Math.round(src.height * w / src.width);
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d', { willReadFrequently: true })!;
  g.imageSmoothingQuality = 'high';
  g.drawImage(src, 0, 0, w, h);
  const d = g.getImageData(0, 0, w, h), p = d.data, L = new Float32Array(w * h), M = new Float32Array(w * h);
  for (let i = 0; i < L.length; i++) L[i] = (p[i * 4] * 0.35 + p[i * 4 + 1] * 0.45 + p[i * 4 + 2] * 0.2) / 255;
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x;
    const gx = L[i - w + 1] + 2 * L[i + 1] + L[i + w + 1] - L[i - w - 1] - 2 * L[i - 1] - L[i + w - 1];
    const gy = L[i + w - 1] + 2 * L[i + w] + L[i + w + 1] - L[i - w - 1] - 2 * L[i - w] - L[i - w + 1];
    M[i] = Math.hypot(gx, gy);
  }
  const P: number[] = [];
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x, m = M[i];
    const near = x && y && x < w - 1 && y < h - 1 ? (M[i - 1] + M[i + 1] + M[i - w] + M[i + w]) / 4 : 0;
    const e = Math.min(1, Math.max(0, (Math.max(m, near * 0.8) - 0.12) / 0.42));
    p[i * 4] = e * 255; p[i * 4 + 1] = L[i] * 255; p[i * 4 + 2] = 0; p[i * 4 + 3] = 255;
    if (e > 0.45 && Math.random() < 0.6) P.push(x / w * 2 - 1, 1 - y / h * 2);
  }
  g.putImageData(d, 0, 0);
  const image = await createImageBitmap(c, { imageOrientation: 'flipY', colorSpaceConversion: 'none' });
  return { image, points: new Float32Array(P) };
}

// ---------------------------------------------------------------- the whole
export class Intro {
  /** Plays the board after loading (else the loading page goes straight to the menu). */
  readonly on = /[?&]intro=1/.test(Q) || (!PLAIN && !seen());
  running = true;
  /** The stage hides the game completely: no need to draw it. */
  covers = false;
  private root = $('loading');
  private sound = new Sound();
  private stage: Theatre | null = null;
  private skip!: () => void;
  private skipped = new Promise<void>((r) => { this.skip = r; });
  private waits = new Map<string, (m: Msg) => void>();
  private failed = PLAIN;
  /** The book has opened (or cannot, or takes too long). */
  first: Promise<unknown> = Promise.resolve();
  all: Promise<unknown> = Promise.resolve();

  constructor() {
    if (!PLAIN) {
      try { this.stage = new Theatre($('stage') as HTMLCanvasElement, (m) => this.heard(m)); } catch (e) { console.warn('stage:', e); this.failed = true; }
      if (/[?&]stage=1/.test(Q)) (window as unknown as { __stage: unknown }).__stage = this.stage;      // (for looking at single moments)
    }
    if (!this.failed) this.first = Promise.race([this.until('book'), new Promise((r) => setTimeout(r, 6000))]);
    // the campus' downloads go at full speed once all the book's pictures are here
    if (!this.failed && this.on) this.all = Promise.race([this.until('all'), new Promise((r) => setTimeout(r, 12000))]);
    if (!this.on) { $('intro-sound').classList.add('hidden'); return; }
    setTimeout(() => void this.sound.prepare(), 1200);
    // the first tap or key brings the piano; later taps of the button only mute
    this.root.addEventListener('pointerdown', (e) => {
      if ((e.target as HTMLElement).closest('#intro-sound') && this.sound.ctx) {
        this.sound.mute(!this.sound.muted);
        this.root.classList.toggle('muted', this.sound.muted);
      } else if (!(e.target as HTMLElement).closest('#intro-go, #intro-skip')) this.wake();
    });
  }
  private wake() {
    if (!this.running) return;
    this.sound.unlock();
    this.sound.song(this.root.classList.contains('bell') ? 2.0 : 0.25);
    this.root.classList.add('sounding');
  }

  private heard(m: Msg) {
    if (m.t === 'fail') { this.failed = true; this.root.classList.add('plain'); for (const f of this.waits.values()) f(m); this.waits.clear(); return; }
    if (m.t === 'book') this.root.classList.add('play');
    if (m.t === 'turn') { this.sound.page(); if (this.sound.ctx) this.sound.song(1); }                  // (again once it has ended)
    if (m.t === 'flash') this.sound.shutter();
    this.waits.get(m.t)?.(m);
    this.waits.delete(m.t);
  }
  private until(t: string) { return new Promise<Msg>((r) => (this.failed ? r({ t: 'fail' }) : this.waits.set(t, r))); }

  /**
   * The campus is ready: offer the way in, play the board; ends when the menu may open. picture(): draws the game once,
   * now, and returns its canvas.
   */
  async finish(picture: () => HTMLCanvasElement) {
    if (!this.on) return this.leave();
    const root = this.root;
    root.classList.add('ready');
    this.covers = !this.failed;
    const key = (e: KeyboardEvent) => {
      if (e.code === 'Escape') { e.preventDefault(); this.skip(); }
      if ((e.code === 'Space' || e.code === 'Enter') && !root.classList.contains('bell')) { e.preventDefault(); $('intro-go').click(); }
    };
    addEventListener('keydown', key);
    $('intro-skip').addEventListener('click', () => this.skip());
    try { await Promise.race([this.skipped, this.play(picture)]); } catch (e) { console.warn('intro:', e); }
    removeEventListener('keydown', key);
    try { sessionStorage.setItem(SEEN, '1'); } catch { /* private mode */ }
    this.leave();
  }

  private leave() {
    this.running = this.covers = false;
    this.sound.hush();
    this.root.classList.add('hidden');
    this.stage?.close();
    this.stage = null;
  }

  /** The visitor is walking now: the song dies away. */
  quiet() { this.sound.close(5); }

  private async play(picture: () => HTMLCanvasElement) {
    const root = this.root;
    // the button, or by itself once the book has been through (owner 2026-12-22: no second round when all is loaded)
    const byItself = await new Promise<boolean>((r) => {
      $('intro-go').addEventListener('click', () => r(false), { once: true });
      void this.until('end').then((m) => { if (m.t === 'end') r(true); });
      this.stage?.ready();
    });
    if (!this.running) return;
    root.classList.add('bell');
    const write = this.until('write');
    this.stage?.enter();                                                 // (first: opening the sound takes a moment)
    // (nobody has touched the page yet: the browser allows no sound, and a bell kept back would ring at the first tap)
    if (!byItself || this.sound.ctx) { this.wake(); this.sound.bell(); }
    if (this.failed || !this.stage) return;
    const m = await write;
    if (!this.running || m.t !== 'write') return;
    const from = m.from as number;
    for (const [a, d] of m.strokes as [number, number][]) this.sound.chalk(from + a, d * 0.85);
    const rise = this.until('rise'), reveal = this.until('reveal'), done = this.until('done');
    void rise.then(() => { if (this.running) this.sound.wind(); });
    void reveal.then(() => { this.covers = false; });                     // the game draws again, the board is about to open
    await new Promise((r) => setTimeout(r, 1500));
    if (!this.running) return;
    this.covers = false;                                                 // a few frames of the game, so its camera is in place
    for (let i = 0; i < 4; i++) await new Promise((r) => requestAnimationFrame(r));
    if (!this.running) return;
    this.covers = true;
    this.stage.sketch(await makeSketch(picture()));
    await done;
  }
}

function seen() {
  try { return !!sessionStorage.getItem(SEEN); } catch { return false; }
}
