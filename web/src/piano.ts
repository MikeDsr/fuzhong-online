/**
 * The grand piano in the rear lobby (owner 2026-12-21): sit on its bench (E) and play.
 *
 * Sound: every note is synthesised once into a buffer (additive: the string's partials with the piano's
 * inharmonicity and the strike point's missing partials, two strings a hair apart that beat and give the
 * two-stage decay, a short felt-hammer thump; bright and long in the bass, short and pure in the treble), then
 * played through a small room reverb. The dampers stop a note on key-up unless the sustain pedal is down.
 *
 * Keys: the computer keyboard as two rows of a piano (Z S X D C V … for the lower octave, Q 2 W 3 E R … for the
 * upper one), ← / → move both an octave, Shift holds the sustain pedal, Space (or Esc) gets up. On screen: a
 * keyboard one can click or touch (several fingers, sliding), buttons for the octave, the pedal, getting up.
 */

const LOWER: [string, number][] = [
  ['KeyZ', 0], ['KeyS', 1], ['KeyX', 2], ['KeyD', 3], ['KeyC', 4], ['KeyV', 5], ['KeyG', 6], ['KeyB', 7],
  ['KeyH', 8], ['KeyN', 9], ['KeyJ', 10], ['KeyM', 11], ['Comma', 12], ['KeyL', 13], ['Period', 14],
  ['Semicolon', 15], ['Slash', 16],
];
const UPPER: [string, number][] = [
  ['KeyQ', 12], ['Digit2', 13], ['KeyW', 14], ['Digit3', 15], ['KeyE', 16], ['KeyR', 17], ['Digit5', 18],
  ['KeyT', 19], ['Digit6', 20], ['KeyY', 21], ['Digit7', 22], ['KeyU', 23], ['KeyI', 24], ['Digit9', 25],
  ['KeyO', 26], ['Digit0', 27], ['KeyP', 28], ['BracketLeft', 29], ['Equal', 30], ['BracketRight', 31],
];
const KEYMAP = new Map<string, number>([...LOWER, ...UPPER]);
const LABEL = new Map<string, string>([
  ['Comma', ','], ['Period', '.'], ['Semicolon', ';'], ['Slash', '/'], ['BracketLeft', '['], ['Equal', '='],
  ['BracketRight', ']'],
]);
const keyLabel = (code: string) => LABEL.get(code) ?? code.replace(/^Key|^Digit/, '');
const BLACK = new Set([1, 3, 6, 8, 10]);
const NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];

/** Small deterministic random (the strings' detuning per note stays the same every time). */
function rnd(seed: number) {
  let s = seed * 9301 + 49297;
  return () => { s = (s * 9301 + 49297) % 233280; return s / 233280; };
}

/** One note, mono, at rate sr: the string's partials (two strings), the hammer, the decays. */
export function renderNote(midi: number, sr: number): Float32Array<ArrayBuffer> {
  const f0 = 440 * Math.pow(2, (midi - 69) / 12);
  const pos = (midi - 21) / 87;                                   // 0 bass .. 1 treble
  const dur = Math.max(1.4, 7.5 - pos * 6.2);
  const n = Math.floor(dur * sr);
  const out = new Float32Array(new ArrayBuffer(n * 4));
  const B = Math.min(3e-3, Math.max(5e-5, 1.3e-4 * Math.exp(0.05 * (midi - 60))));   // inharmonicity
  const tau0 = Math.min(4.5, Math.max(0.35, 2.6 * Math.pow(440 / f0, 0.55)));      // fundamental's decay (s)
  const fc = 1800 + 3200 * (1 - pos * 0.5);                       // hammer brightness
  const r = rnd(midi);
  const cents = 0.4 + r() * 0.9;                                  // the unison strings' mistuning
  const nyq = Math.min(sr / 2 - 600, 9000);
  for (let k = 1; k <= 40; k++) {
    const fk = k * f0 * Math.sqrt(1 + B * k * k);
    if (fk > nyq) break;
    // strike near 1/8 of the string: the 8th, 16th … partials all but missing
    let a = Math.abs(Math.sin(Math.PI * k / 8.2)) / Math.pow(k, 0.85);
    a /= 1 + Math.pow(fk / fc, 2);
    if (k === 1 && midi < 40) a *= 0.55;                          // a big string's fundamental is weak
    if (a < 2e-4) continue;
    const tauK = tau0 / (1 + 0.0009 * fk + 0.12 * (k - 1));
    for (let s = 0; s < 2; s++) {
      const det = Math.pow(2, ((s ? 1 : -1) * cents) / 2400);
      const w = 2 * Math.PI * fk * det / sr;
      const c = Math.cos(w), sn = Math.sin(w);
      let x = Math.sin(r() * 6.28), y = Math.cos(r() * 6.28);  // the phase (a rotating phasor)
      // two-stage decay: the strings' vertical motion dies fast, the horizontal lingers
      const tA = tauK * 0.45, tB = tauK * 1.9;
      const dA = Math.exp(-1 / (tA * sr)), dB = Math.exp(-1 / (tB * sr));
      let eA = 0.62 * a * 0.5, eB = 0.38 * a * 0.5;
      for (let i = 0; i < n; i++) {
        const nx = x * c - y * sn;
        y = x * sn + y * c;
        x = nx;
        out[i] += x * (eA + eB);
        eA *= dA; eB *= dB;
        if (eA + eB < 1e-6) break;
      }
    }
  }
  // the felt hammer: a short dull thump at the start
  const r2 = rnd(midi + 1000);
  let lp = 0;
  const th = Math.floor(0.025 * sr), k1 = Math.min(0.5, 2 * Math.PI * (900 + 2400 * pos) / sr);
  for (let i = 0; i < th; i++) {
    lp += k1 * ((r2() * 2 - 1) - lp);
    out[i] += lp * 0.18 * Math.exp(-i / (0.004 * sr));
  }
  // attack (2 ms) and the level: the treble a little softer, as a real one sounds
  let peak = 0;
  for (let i = 0; i < n; i++) {
    if (i < 0.002 * sr) out[i] *= i / (0.002 * sr);
    peak = Math.max(peak, Math.abs(out[i]));
  }
  const g = (0.32 - 0.08 * pos) / (peak || 1);
  for (let i = 0; i < n; i++) out[i] *= g;
  // the last 50 ms fade to nothing
  const f = Math.floor(0.05 * sr);
  for (let i = 0; i < f; i++) out[n - 1 - i] *= i / f;
  return out;
}

interface Voice { src: AudioBufferSourceNode; gain: GainNode; midi: number; held: boolean }

export interface Hands { l: number; r: number; hitL: number; hitR: number }

export class Piano {
  active = false;
  /** The hands over the keys (metres, across the keyboard from its middle; + is the pianist's right) and how
   * hard each just struck (1 = now, decays): player.ts poses the arms from it. */
  hands: Hands = { l: -0.18, r: 0.18, hitL: 0, hitR: 0 };
  onLeave: () => void = () => {};

  private ctx: AudioContext | null = null;
  private out: GainNode | null = null;
  private sr = 24000;
  private buffers = new Map<number, AudioBuffer>();
  private voices = new Map<number, Voice>();
  private down = new Map<string, number>();        // pressed (computer key or pointer id) -> midi
  private octave = 0;
  private pedal = false;
  private pedalLatch = false;                       // the on-screen pedal button (touch) toggles
  private el: HTMLElement;
  private keyEls = new Map<number, HTMLElement>();
  private queue: number[] = [];

  constructor(root: HTMLElement) {
    this.el = root;
    this.build();
  }

  // ---------------------------------------------------------------- the keyboard on screen
  private lowest() { return 48 + this.octave * 12; }   // the lower row's C (C3 at octave 0)

  private build() {
    const kb = this.el.querySelector('.pk-keys') as HTMLElement;
    kb.innerHTML = '';
    this.keyEls.clear();
    const lo = this.lowest();
    const span = 32;                                   // C .. G two octaves and a half up
    const whites: number[] = [];
    for (let m = lo; m < lo + span; m++) if (!BLACK.has(m % 12)) whites.push(m);
    const ww = 100 / whites.length;
    const label = new Map<number, string>();
    for (const [code, off] of LOWER) label.set(lo + off, keyLabel(code));
    for (const [code, off] of UPPER) label.set(lo + off, keyLabel(code));   // (where both rows reach: the upper)
    let wi = 0;
    for (let m = lo; m < lo + span; m++) {
      const black = BLACK.has(m % 12);
      const k = document.createElement('div');
      k.className = black ? 'pk-k pk-b' : 'pk-k pk-w';
      k.style.left = black ? `${wi * ww - ww * 0.3}%` : `${wi * ww}%`;
      k.style.width = black ? `${ww * 0.6}%` : `${ww}%`;
      const oct = Math.floor(m / 12) - 1;
      k.innerHTML = `<span class="pk-l">${label.get(m) ?? ''}</span>` +
        (m % 12 === 0 ? `<span class="pk-n">C${oct}</span>` : '');
      k.dataset.m = String(m);
      kb.appendChild(k);
      this.keyEls.set(m, k);
      if (!black) wi++;
    }
    const oc = this.el.querySelector('.pk-oct') as HTMLElement;
    oc.textContent = `${NAMES[lo % 12]}${Math.floor(lo / 12) - 1} – G${Math.floor((lo + 31) / 12) - 1}`;
  }

  private wire() {
    const kb = this.el.querySelector('.pk-keys') as HTMLElement;
    // pointer: press, slide (glissando), several fingers
    const at = (e: PointerEvent): HTMLElement | null => {
      const t = document.elementFromPoint(e.clientX, e.clientY) as HTMLElement | null;
      return t?.closest('.pk-k') as HTMLElement | null;
    };
    const vel = (e: PointerEvent, k: HTMLElement) => {
      const r = k.getBoundingClientRect();
      return 0.55 + 0.45 * Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));   // further down: louder
    };
    kb.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      kb.setPointerCapture(e.pointerId);
      const k = at(e);
      if (k) this.press(`p${e.pointerId}`, Number(k.dataset.m), vel(e, k));
    });
    kb.addEventListener('pointermove', (e) => {
      const id = `p${e.pointerId}`;
      if (!this.down.has(id)) return;
      const k = at(e);
      const m = k ? Number(k.dataset.m) : -1;
      if (m !== this.down.get(id)) {
        this.release(id);
        if (k) this.press(id, m, vel(e, k));
      }
    });
    const up = (e: PointerEvent) => this.release(`p${e.pointerId}`);
    kb.addEventListener('pointerup', up);
    kb.addEventListener('pointercancel', up);
    const btn = (sel: string, fn: () => void) =>
      (this.el.querySelector(sel) as HTMLElement).addEventListener('pointerdown', (e) => { e.preventDefault(); fn(); });
    btn('.pk-down', () => this.shift(-1));
    btn('.pk-up', () => this.shift(1));
    btn('.pk-pedal', () => { this.pedalLatch = !this.pedalLatch; this.setPedal(this.pedalLatch); });
    btn('.pk-leave', () => this.onLeave());
  }
  private wired = false;

  private shift(d: number) {
    const o = Math.max(-2, Math.min(2, this.octave + d));
    if (o === this.octave) return;
    for (const id of [...this.down.keys()]) this.release(id);
    this.octave = o;
    this.build();
    this.prepare();
  }

  // ---------------------------------------------------------------- sound
  private audio() {
    if (this.ctx) return this.ctx;
    const ctx = new AudioContext({ latencyHint: 'interactive' });
    this.sr = Math.min(32000, ctx.sampleRate);
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -10; comp.ratio.value = 4; comp.attack.value = 0.003; comp.release.value = 0.2;
    comp.connect(ctx.destination);
    const out = ctx.createGain();
    out.gain.value = 0.9;
    // a lobby's reverb: decaying noise, a little darker as it goes
    const len = Math.floor(ctx.sampleRate * 1.8);
    const ir = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch);
      const r = rnd(7 + ch);
      let lp = 0;
      for (let i = 0; i < len; i++) {
        const t = i / ctx.sampleRate;
        const a = Math.min(1, 0.5 + t * 40);
        lp += (0.35 - 0.25 * Math.min(1, t / 1.5)) * ((r() * 2 - 1) - lp);
        d[i] = lp * a * Math.exp(-t * 3.6) * (t < 0.012 ? 0 : 1);
      }
    }
    const conv = ctx.createConvolver();
    conv.buffer = ir;
    const wet = ctx.createGain();
    wet.gain.value = 0.32;
    out.connect(comp);
    out.connect(conv);
    conv.connect(wet);
    wet.connect(comp);
    this.ctx = ctx;
    this.out = out;
    return ctx;
  }

  private buffer(midi: number) {
    let b = this.buffers.get(midi);
    if (!b) {
      const ctx = this.audio();
      const data = renderNote(midi, this.sr);
      b = ctx.createBuffer(1, data.length, this.sr);
      b.copyToChannel(data, 0);
      this.buffers.set(midi, b);
    }
    return b;
  }

  /** Render the notes in reach a few at a time, between frames (the first press of one is then instant). */
  private prepare() {
    const lo = this.lowest();
    const want: number[] = [];
    for (let m = lo; m < lo + 32; m++) if (!this.buffers.has(m)) want.push(m);
    // the middle first: what one plays first
    want.sort((a, b) => Math.abs(a - (lo + 14)) - Math.abs(b - (lo + 14)));
    this.queue = want;
  }

  private press(id: string, midi: number, vel = 0.8) {
    if (midi < 21 || midi > 108 || this.down.get(id) === midi) return;
    if (this.down.has(id)) this.release(id);
    this.down.set(id, midi);
    const ctx = this.audio();
    if (ctx.state !== 'running') void ctx.resume();
    const old = this.voices.get(midi);                 // the same string struck again: the old sound stops
    if (old) this.fade(old, 0.03);
    const src = ctx.createBufferSource();
    src.buffer = this.buffer(midi);
    const gain = ctx.createGain();
    gain.gain.value = vel;
    src.connect(gain);
    gain.connect(this.out!);
    src.start();
    const v: Voice = { src, gain, midi, held: true };
    src.onended = () => { if (this.voices.get(midi) === v) this.voices.delete(midi); gain.disconnect(); };
    this.voices.set(midi, v);
    this.keyEls.get(midi)?.classList.add('on');
    // the hands: below middle C the left, else the right; where on the keyboard (metres from its middle)
    const x = -0.068 + (midi - 60) * (1.40 / 87);      // middle C a little left of the middle (the 1.40 m keyboard)
    if (midi < 60) { this.hands.l = Math.max(-0.68, Math.min(0.05, x)); this.hands.hitL = 1; }
    else { this.hands.r = Math.min(0.68, Math.max(-0.05, x)); this.hands.hitR = 1; }
  }

  private release(id: string) {
    const midi = this.down.get(id);
    if (midi === undefined) return;
    this.down.delete(id);
    if ([...this.down.values()].includes(midi)) return;      // still held by another finger / key
    this.keyEls.get(midi)?.classList.remove('on');
    const v = this.voices.get(midi);
    if (!v) return;
    v.held = false;
    if (!this.pedal) this.damp(v);
  }

  private damp(v: Voice) {
    // the damper: the top strings have none (they ring on)
    if (v.midi > 88) return;
    this.fade(v, 0.09);
  }

  private fade(v: Voice, tc: number) {
    const ctx = this.ctx!;
    const t = ctx.currentTime;
    v.gain.gain.cancelScheduledValues(t);
    v.gain.gain.setValueAtTime(v.gain.gain.value, t);
    v.gain.gain.setTargetAtTime(0, t, tc);
    try { v.src.stop(t + tc * 8); } catch { /* already stopped */ }
    if (this.voices.get(v.midi) === v) this.voices.delete(v.midi);
  }

  private setPedal(on: boolean) {
    this.pedal = on;
    (this.el.querySelector('.pk-pedal') as HTMLElement).classList.toggle('on', on);
    if (!on) for (const v of [...this.voices.values()]) if (!v.held) this.damp(v);
  }

  // ---------------------------------------------------------------- open / close, keys, frames
  open() {
    if (!this.wired) { this.wire(); this.wired = true; }
    this.active = true;
    this.el.classList.remove('hidden');
    this.audio();
    if (this.ctx!.state !== 'running') void this.ctx!.resume();
    this.prepare();
  }

  close() {
    this.active = false;
    this.el.classList.add('hidden');
    for (const id of [...this.down.keys()]) this.release(id);
    this.pedalLatch = false;
    this.setPedal(false);
    for (const v of [...this.voices.values()]) this.fade(v, 0.5);    // let it die away
  }

  /** The keyboard while seated (input.ts hands every key here first): true = the piano took it. */
  key(e: KeyboardEvent, down: boolean): boolean {
    if (!this.active) return false;
    if (e.code === 'Space' || e.code === 'Escape') {
      if (down) { e.preventDefault(); this.onLeave(); }
      return true;
    }
    if (e.code === 'ShiftLeft' || e.code === 'ShiftRight') {
      if (!this.pedalLatch) this.setPedal(down);
      return true;
    }
    if (e.code === 'ArrowLeft' || e.code === 'ArrowRight') {
      if (down && !e.repeat) this.shift(e.code === 'ArrowLeft' ? -1 : 1);
      e.preventDefault();
      return true;
    }
    const off = KEYMAP.get(e.code);
    if (off === undefined) return e.code === 'KeyE' || e.code === 'KeyV' || e.code === 'KeyQ';
    if (e.ctrlKey || e.metaKey || e.altKey) return false;
    e.preventDefault();
    if (down) { if (!e.repeat) this.press(e.code, this.lowest() + off); }
    else this.release(e.code);
    return true;
  }

  update(dt: number) {
    const k = Math.exp(-dt * 7);
    this.hands.hitL *= k;
    this.hands.hitR *= k;
    // render a note or two in reach each frame
    const t0 = performance.now();
    while (this.queue.length && performance.now() - t0 < 6) this.buffer(this.queue.shift()!);
  }
}
