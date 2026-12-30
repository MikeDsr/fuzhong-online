import { bellTone, env, make, band, RECIPES, Sound, SR, type Name } from '../battle/sound';

/** The sounds of 抓老六, calculated like 和平附中's; and its music, played note by note by a small band of oscillators. */
export type Own = 'whistle' | 'shutter' | 'ding' | 'pop' | 'catch' | 'wrong' | 'tick' | 'heart' | 'cheer' | 'whoosh' | 'stamp' | 'knock' | 'creak' | 'key' | 'gasp' | 'coin' | 'sit' | 'low' | 'sprint' | 'smoke';
const T = 6.2832;
const voice = (f0: number, f1: number, len: number, vow: number) => { let p = 0; const b = band((t) => vow * (1 + 0.1 * Math.sin(t * 30)), 0.35); return (t: number) => { const f = f0 + (f1 - f0) * Math.min(1, t / len); p += f / SR; const saw = (p % 1) * 2 - 1; return (saw * 0.5 + b(t) * 0.5) * (t < len ? Math.sin(Math.PI * Math.min(1, t / len)) : 0); }; };
const OWN: Record<Own, () => Float32Array> = {
  whistle: () => { const b = band(() => 2700, 0.5); let p = 0; return make(0.95, (t) => { const a = t < 0.16 ? env(t, 0.008, 0.2) : t < 0.24 ? 0 : t < 0.8 ? 1 : Math.exp(-(t - 0.8) * 40); p += T * (2350 + 170 * Math.sin(T * 34 * t)) / SR; return a * (Math.sin(p) + 0.35 * Math.sin(p * 1.012) + 0.25 * b(t)) * (0.75 + 0.25 * Math.sin(T * 34 * t)); }); },
  shutter: () => { const h = band(() => 3400, 0.4), g = band(() => 1500, 0.5); return make(0.2, (t) => h(t) * env(t, 0.0008, 0.008) + (t > 0.075 ? g(t) * env(t - 0.075, 0.0008, 0.014) * 1.2 : 0)); },
  ding: () => make(0.5, (t) => bellTone(t, 1180, 0.1) * 0.7 + (t > 0.085 ? bellTone(t - 0.085, 1570, 0.16) : 0)),
  pop: () => make(0.12, (t) => Math.sin(T * (320 + 1500 * t * 6) * t) * env(t, 0.002, 0.03)),
  catch: () => { const b = band((t) => 1800 * Math.exp(-t * 6) + 200, 0.5); return make(1.1, (t) => { let s = b(t) * env(t, 0.002, 0.08) * 1.2 + Math.sin(T * (70 + 120 * Math.exp(-t * 25)) * t) * env(t, 0.001, 0.12); [523, 659, 784, 1047].forEach((f, i) => { const u = t - 0.07 - i * 0.06; if (u > 0) s += bellTone(u, f, 0.32) * 0.32; }); return s; }); },
  wrong: () => make(0.42, (t) => { const f = t < 0.16 ? 196 : 155; return (((f * t) % 1) * 2 - 1) * 0.5 * (t < 0.16 ? env(t, 0.004, 0.2) : env(t - 0.16, 0.004, 0.12)); }),
  tick: () => make(0.05, (t) => Math.sin(T * 1500 * t) * env(t, 0.0006, 0.007)),
  heart: () => make(0.42, (t) => Math.sin(T * 58 * t) * env(t, 0.004, 0.05) + (t > 0.17 ? Math.sin(T * 50 * (t - 0.17)) * env(t - 0.17, 0.004, 0.06) * 0.8 : 0)),
  cheer: () => { const n = 16, v = Array.from({ length: n }, (_, i) => ({ s: Math.random() * 0.5, f: voice(240 + Math.random() * 260, 330 + Math.random() * 330, 0.7 + Math.random() * 0.9, 900 + Math.random() * 900), i })), b = band(() => 1300, 0.9); return make(2.1, (t) => { let s = b(t) * 0.5 * env(t, 0.2, 0.7); for (const o of v) if (t > o.s) s += o.f(t - o.s) * 0.5; return s; }); },
  whoosh: () => { const b = band((t) => 400 + 2600 * Math.sin(Math.min(1, t / 0.35) * 3.14), 0.4); return make(0.36, (t) => b(t) * Math.sin(Math.min(1, t / 0.35) * 3.14)); },
  stamp: () => { const b = band((t) => 900 * Math.exp(-t * 20) + 120, 0.6); return make(0.3, (t) => b(t) * env(t, 0.001, 0.03) * 1.4 + Math.sin(T * 85 * t) * env(t, 0.001, 0.05)); },
  knock: () => make(0.7, (t) => { let s = 0; for (let i = 0; i < 3; i++) { const u = t - i * 0.19; if (u > 0) s += (Math.sin(T * 190 * u) + 0.5 * Math.sin(T * 430 * u)) * env(u, 0.001, 0.025); } return s; }),
  creak: () => { let p = 0; return make(1.3, (t) => { p += (90 + 60 * Math.sin(t * 5) + 25 * Math.sin(t * 37)) / SR; const c = Math.pow(Math.max(0, Math.sin(T * p)), 12); return c * Math.sin(T * 760 * t) * Math.sin(Math.min(1, t / 1.3) * 3.14); }); },
  key: () => make(2.2, (t) => bellTone(t, 261.6, 0.8) * 0.8 + 0.3 * Math.sin(T * 130.8 * t) * Math.exp(-t * 2) + 0.4 * bellTone(t, 277.2, 0.7)),
  gasp: () => { const v = voice(330, 560, 0.34, 1100), w = voice(240, 420, 0.38, 800); return make(0.42, (t) => v(t) + w(t) * 0.8); },
  coin: () => make(0.5, (t) => bellTone(t, 988, 0.08) + (t > 0.07 ? bellTone(t - 0.07, 1319, 0.28) : 0)),
  sit: () => { const b = band(() => 500, 0.8); return make(0.25, (t) => b(t) * env(t, 0.003, 0.04) + Math.sin(T * 120 * t) * env(t, 0.002, 0.04)); },
  low: () => make(3.6, (t) => (Math.sin(T * 41 * t) + 0.6 * Math.sin(T * 61.7 * t) + 0.3 * Math.sin(T * 43.5 * t)) * Math.sin(Math.min(1, t / 3.6) * 3.14)),
  sprint: () => { const b = band((t) => 700 + 2500 * Math.exp(-t * 4), 0.35); return make(0.55, (t) => b(t) * env(t, 0.02, 0.16)); },
  smoke: () => { const b = band((t) => 2200 * Math.exp(-t * 5) + 300, 0.7); return make(0.6, (t) => b(t) * env(t, 0.004, 0.14) + bellTone(t, 1760, 0.12) * 0.2); },
};
const keep: Name[] = ['step', 'bell'];
export type Mood = 'none' | 'campus' | 'sneak' | 'chase' | 'spooky' | 'race' | 'tag' | 'mole' | 'finale' | 'win';

/** What the band plays: bars of 16 steps; notes as half tones above the key, '.' nothing. */
interface Tune { bpm: number; key: number; chords: number[][]; bass: string; arp: string; lead: string[]; drum: string; soft?: number; pad?: boolean; swing?: number }
const TUNES: Partial<Record<Mood, Tune>> = {
  // each step of bass / arp: index into the chord; drum: k kick, s snare, h hat
  campus: { bpm: 92, key: 57, chords: [[0, 4, 7, 11], [-3, 0, 4, 7], [-7, -3, 0, 4], [-5, -1, 2, 5]], bass: '0.....0...0.....', arp: '..2.1.3...2.1.2.', lead: ['7...4...2.......', '4...2...0.......', '.....0..2..4....', '2...............'], drum: 'k..h..h.k.h...h.', soft: 0.6, swing: 0.12 },
  sneak: { bpm: 104, key: 50, chords: [[0, 3, 7, 10], [0, 3, 7, 10], [-4, 0, 3, 7], [-5, -1, 2, 5]], bass: '0...0...2...1...', arp: '....2.3.....1...', lead: ['..7.6.5.3.......', '................', '..8.7.5.3.2.....', '................'], drum: '..h...h...h..hh.', soft: 0.75, swing: 0.2 },
  tag: { bpm: 138, key: 55, chords: [[0, 4, 7, 12], [0, 4, 7, 12], [5, 9, 12, 17], [7, 11, 14, 17]], bass: '0..0..2.0..0.2..', arp: '1.2.3.2.1.2.3.2.', lead: ['12..9.7.4.7.9...', '12..14.12.9.....', '17..14.12.9.12..', '14......11......'], drum: 'k.h.s.h.k.k.s.hh' },
  chase: { bpm: 156, key: 45, chords: [[0, 3, 7, 12], [0, 3, 7, 12], [-4, 0, 3, 8], [-2, 2, 5, 10]], bass: '0.00.0.00.00.0.1', arp: '2.3.2.1.2.3.2.1.', lead: ['12..15..14.12...', '................', '12..15..17.15...', '14..10..........'], drum: 'k.h.s.hkk.h.s.hh' },
  race: { bpm: 168, key: 48, chords: [[0, 4, 7, 12], [-3, 0, 4, 9], [5, 9, 12, 17], [7, 11, 14, 19]], bass: '0.2.0.2.0.2.0.2.', arp: '..3...3...3...3.', lead: ['12.12.16.12.19..', '16.16.12.9......', '17.17.21.17.24..', '23.19.14........'], drum: 'k.s.k.s.k.s.k.ss' },
  mole: { bpm: 84, key: 47, chords: [[0, 3, 7, 10], [-2, 1, 5, 8], [-4, 0, 3, 7], [-5, -1, 2, 5]], bass: '0.......0.......', arp: '..1...2...3...2.', lead: ['................', '....10..8.7.....', '................', '....5...4.......'], drum: '....h.......h...', soft: 0.7 },
  finale: { bpm: 164, key: 43, chords: [[0, 3, 7, 12], [-4, 0, 3, 8], [-2, 2, 5, 10], [-5, -1, 2, 7]], bass: '0.00.0.00.00.0.0', arp: '3.2.1.2.3.2.1.2.', lead: ['12..15..19..15..', '20..19..15......', '17..14..17.19.17', '14......11......'], drum: 'k.hks.h.k.hks.ss', pad: true },
  win: { bpm: 112, key: 60, chords: [[0, 4, 7, 12], [5, 9, 12, 17], [7, 11, 14, 19], [0, 4, 7, 12]], bass: '0...2...0...2...', arp: '1.2.3.2.1.2.3.2.', lead: ['12...16..19.....', '21..19..17......', '19..17..14..11..', '12..............'], drum: 'k.h.s.h.k.h.s.h.', pad: true, soft: 0.85 },
};
const parse = (s: string) => { const out: (number | null)[] = []; for (let i = 0; i < 16; i++) out.push(null); let i = 0, p = 0; while (p < s.length && i < 16) { const m = /^\d+/.exec(s.slice(p)); if (m && s.length > 16 - 1) { out[i] = +m[0]; p += m[0].length; i++; } else { p++; i++; } } return out; };
const LEADS = new Map<string, (number | null)[]>();

export class Sfx extends Sound<Own> {
  private mood: Mood = 'none'; private next = 0; private step = 0; private mix!: GainNode; private noise!: AudioBuffer; private level = 0.5;
  constructor() { super({ ...OWN, ...Object.fromEntries(keep.map((k) => [k, RECIPES[k]])) } as Record<Own | Name, () => Float32Array>); }
  async open(breathe: () => Promise<void>) {
    await super.open(breathe);
    if (!this.ctx) return;
    this.mix = this.ctx.createGain(); this.mix.gain.value = 0; this.mix.connect(this.out);
    this.noise = this.ctx.createBuffer(1, 8000, SR);
    const d = this.noise.getChannelData(0); for (let i = 0; i < 8000; i++) d[i] = Math.random() * 2 - 1;
  }
  get tune() { return this.mood; }
  music(m: Mood, level = 0.42) {
    if (!this.ctx || !this.mix) return;
    this.level = level;
    if (m === this.mood) return;
    this.mood = m; this.step = 0;
    const t = this.ctx.currentTime;
    this.mix.gain.cancelScheduledValues(t);
    this.mix.gain.setTargetAtTime(0, t, 0.12);
    this.next = t + 0.45;
    if (m !== 'none') this.mix.gain.setTargetAtTime(level, t + 0.42, 0.25);
  }
  /** The band falls silent for a moment (everybody frozen), then goes on. */
  hush(sec: number) { if (!this.ctx || !this.mix) return; const t = this.ctx.currentTime; this.mix.gain.cancelScheduledValues(t); this.mix.gain.setTargetAtTime(0.0001, t, 0.02); this.mix.gain.setTargetAtTime(this.level, t + sec, 0.05); }
  private note(f: number, t: number, len: number, v: number, type: OscillatorType, cut: number) {
    const c = this.ctx!, o = c.createOscillator(), g = c.createGain(), l = c.createBiquadFilter();
    o.type = type; o.frequency.value = f; l.type = 'lowpass'; l.frequency.setValueAtTime(cut, t); l.frequency.exponentialRampToValueAtTime(Math.max(120, cut * 0.3), t + len);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(v, t + 0.008); g.gain.exponentialRampToValueAtTime(0.0008, t + len);
    o.connect(l).connect(g).connect(this.mix); o.start(t); o.stop(t + len + 0.02); o.onended = () => g.disconnect();
  }
  private hit(t: number, k: string, v: number) {
    const c = this.ctx!, g = c.createGain();
    g.connect(this.mix);
    if (k === 'k') { const o = c.createOscillator(); o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(46, t + 0.11); g.gain.setValueAtTime(v * 1.1, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.19); o.connect(g); o.start(t); o.stop(t + 0.2); o.onended = () => g.disconnect(); return; }
    const s = c.createBufferSource(), f = c.createBiquadFilter(), len = k === 's' ? 0.13 : 0.04;
    s.buffer = this.noise; f.type = k === 's' ? 'bandpass' : 'highpass'; f.frequency.value = k === 's' ? 1900 : 7200;
    g.gain.setValueAtTime(v * (k === 's' ? 0.6 : 0.22), t); g.gain.exponentialRampToValueAtTime(0.001, t + len);
    s.connect(f).connect(g); s.start(t, Math.random() * 0.08, len + 0.02); s.onended = () => g.disconnect();
  }
  /** Every frame: the next quarter of a second is written down. */
  play4(heat = 1) {
    const c = this.ctx, u = TUNES[this.mood];
    if (!c || !u || !this.mix || c.state !== 'running') return;
    if (this.next < c.currentTime - 0.3) this.next = c.currentTime + 0.05;
    while (this.next < c.currentTime + 0.25) {
      const i = this.step % 16, bar = Math.floor(this.step / 16), ch = u.chords[bar % u.chords.length], d = 60 / (u.bpm * (0.94 + 0.06 * heat)) / 4, s = u.soft ?? 1;
      const t = this.next + (i % 2 ? d * (u.swing ?? 0) : 0), hz = (n: number) => 440 * Math.pow(2, (u.key + n - 69) / 12);
      const b = u.bass[i], a = u.arp[i], k = u.drum[i];
      if (b !== '.') this.note(hz(ch[+b] - 12), t, d * 2.4, 0.26 * s, 'triangle', 700);
      if (a !== '.') this.note(hz(ch[+a] + 12), t, d * 1.8, 0.07 * s, 'square', 2200);
      if (k !== '.' && (bar > 0 || u.bpm > 120)) this.hit(t, k, 0.3 * s);
      const ls = u.lead[(bar % 8 < 4 ? bar : bar + 0) % u.lead.length];
      let L = LEADS.get(ls); if (!L) LEADS.set(ls, L = parse(ls));
      const n = L[i];
      if (n !== null && bar % 8 >= 4) this.note(hz(n + 12), t, d * 3.2, 0.1 * s, 'triangle', 3400);
      if (u.pad && i === 0) for (const q of ch.slice(0, 3)) this.note(hz(q), t, d * 15, 0.035, 'sawtooth', 900);
      this.next += d; this.step++;
    }
  }
}
