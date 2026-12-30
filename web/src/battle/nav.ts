import type { Nav } from '../npc/nav';

/**
 * Where the bots walk: the outdoor grid of the NPCs (npc/nav.ts, 0.5 m) and the storeys inside the buildings (assets/battle/
 * indoor.bin, 0.3 m, navbuild.ts) as one network of cells. Cells are numbers: 0..outer-1 outdoors, the rest indoors. Where a cell
 * of the one lies on a cell of the other one steps across. Blender axes, heights three.js y.
 */
export interface Way { x: Float32Array; y: Float32Array; h: Float32Array; n: number }

export class BattleNav {
  readonly outer: number;
  readonly size: number;
  private I: Int16Array; private J: Int16Array; private H: Int16Array; private F: Uint8Array;
  private cs: number;
  private E: Int32Array;                     // indoor: the cells at +x, -x, +y, -y (-1: none)
  private twinOut: Int32Array;               // indoor cell -> outdoor cell it lies on
  private twinIn = new Map<number, number>();
  private g: Float32Array; private from: Int32Array; private stamp: Uint32Array; private closed: Uint32Array;
  private heap: Int32Array; private heapF: Float32Array; private gen = 0;
  /** Indoor cells per building with open floor around (for loot and for places to stand). */
  readonly rooms: number[][] = [[], [], [], [], [], []];
  private cols = new Map<number, number[]>();

  static async load(nav: Nav, file: (rel: string) => Promise<ArrayBuffer>) {
    const zip = await file('assets/battle/indoor.bin');
    const buf = await new Response(new Blob([zip]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
    return new BattleNav(nav, buf);
  }

  constructor(readonly nav: Nav, buf: ArrayBuffer) {
    const dv = new DataView(buf), n = dv.getUint32(0, true);
    this.cs = dv.getFloat32(4, true);
    this.I = new Int16Array(buf, 8, n); this.J = new Int16Array(buf, 8 + n * 2, n); this.H = new Int16Array(buf, 8 + n * 4, n); this.F = new Uint8Array(buf, 8 + n * 6, n);
    this.outer = nav.nx * nav.ny;
    this.size = this.outer + n;
    this.E = new Int32Array(n * 4).fill(-1);
    this.twinOut = new Int32Array(n).fill(-1);
    for (let k = 0; k < n; k++) {
      const c = this.col(this.I[k], this.J[k]), l = this.cols.get(c);
      if (l) l.push(k); else this.cols.set(c, [k]);
    }
    const next = (k: number, di: number, dj: number) => (this.cols.get(this.col(this.I[k] + di, this.J[k] + dj)) ?? []).find((m) => Math.abs(this.H[m] - this.H[k]) <= 46) ?? -1;
    for (let k = 0; k < n; k++) {
      if (this.F[k] & 1) { const m = next(k, 1, 0); if (m >= 0) { this.E[k * 4] = m; this.E[m * 4 + 1] = k; } }
      if (this.F[k] & 2) { const m = next(k, 0, 1); if (m >= 0) { this.E[k * 4 + 2] = m; this.E[m * 4 + 3] = k; } }
      if (this.F[k] & 4) {
        const o = nav.cellOf(this.x(this.outer + k), this.y(this.outer + k));
        if (o >= 0 && (nav.f[o] & 1)) { this.twinOut[k] = o; if (!this.twinIn.has(o)) this.twinIn.set(o, k + this.outer); }
      }
    }
    for (let k = 0; k < n; k++) if (!(this.F[k] & 4) && this.open(k)) this.rooms[this.F[k] >> 4].push(k + this.outer);
    const N = this.size;
    this.g = new Float32Array(N); this.from = new Int32Array(N); this.stamp = new Uint32Array(N); this.closed = new Uint32Array(N);
    this.heap = new Int32Array(N * 2); this.heapF = new Float32Array(N * 2);
  }
  private col(i: number, j: number) { return (i + 2000) * 4096 + (j + 1000); }
  private open(k: number) {
    for (let d = 0; d < 4; d++) { const m = this.E[k * 4 + d]; if (m < 0 || Math.abs(this.H[m] - this.H[k]) > 5) return false; }
    return true;
  }

  x(k: number) { return k < this.outer ? this.nav.cx(k) : (this.I[k - this.outer] + 0.5) * this.cs; }
  y(k: number) { return k < this.outer ? this.nav.cy(k) : (this.J[k - this.outer] + 0.5) * this.cs; }
  h(k: number) { return k < this.outer ? this.nav.h[k] : this.H[k - this.outer] / 100; }
  indoor(k: number) { return k >= this.outer; }
  /** The building a cell is in, or -1. */
  building(k: number) { return k >= this.outer && !(this.F[k - this.outer] & 4) ? this.F[k - this.outer] >> 4 : -1; }

  /** The cell nearest to a place at that height (within r metres), or -1. */
  at(x: number, y: number, h: number, r = 2.5) {
    let best = -1, bd = Infinity;
    const i = Math.floor(x / this.cs), j = Math.floor(y / this.cs), R = Math.ceil(r / this.cs);
    for (let q = 0; q <= R && best < 0; q++) {
      for (let dj = -q; dj <= q; dj++) for (let di = -q; di <= q; di++) {
        if (Math.max(Math.abs(di), Math.abs(dj)) !== q) continue;
        for (const m of this.cols.get(this.col(i + di, j + dj)) ?? []) {
          const dh = Math.abs(this.H[m] / 100 - h);
          if (dh > 1.2) continue;
          const d = di * di + dj * dj + dh * dh * 30;
          if (d < bd) { bd = d; best = m + this.outer; }
        }
      }
    }
    if (best >= 0 && bd < 4) return best;
    const s = this.nav.snap(x, y, r, 0);
    if (s) { const k = this.nav.cellOf(s[0], s[1]); if (Math.abs(this.nav.h[k] - h) < 2) return k; }
    return best;
  }

  /** The outdoor ground cell at a place, or -1. */
  ground(x: number, y: number, r = 6) { const s = this.nav.snap(x, y, r, 1); return s ? this.nav.cellOf(s[0], s[1]) : -1; }

  /** From cell k towards the place (x, y), which must lie in k or a cell next to it: the cell one is in then, -1 if there is no way. */
  /** tight: also through cells right beside a wall. */
  step(k: number, x: number, y: number, tight = false): number {
    const nav = this.nav;
    if (k < this.outer) {
      const m = nav.cellOf(x, y);
      if (m === k) return k;
      if (m >= 0 && (nav.f[m] & 1) && (tight || nav.clear[m] > 1) && this.side(k, m)) return m;
      const t = this.twinIn.get(k);
      return t === undefined ? -1 : this.inside(t - this.outer, x, y);
    }
    const r = this.inside(k - this.outer, x, y);
    if (r >= 0) return r;
    const o = this.twinOut[k - this.outer];
    if (o < 0) return -1;
    const m = nav.cellOf(x, y);
    return m === o || (m >= 0 && (nav.f[m] & 1) && this.side(o, m)) ? m : -1;
  }
  private inside(k: number, x: number, y: number): number {
    const di = Math.floor(x / this.cs) - this.I[k], dj = Math.floor(y / this.cs) - this.J[k];
    if (Math.abs(di) > 3 || Math.abs(dj) > 3) return -1;
    let c = k, a = di, b = dj;
    // both ways round a corner are tried
    for (const first of [0, 1]) {
      c = k; a = di; b = dj;
      while ((a || b) && c >= 0) {
        const alongX = first === 0 ? a !== 0 : b === 0;
        if (alongX) { c = this.E[c * 4 + (a > 0 ? 0 : 1)]; a -= Math.sign(a); } else { c = this.E[c * 4 + (b > 0 ? 2 : 3)]; b -= Math.sign(b); }
      }
      if (c >= 0) return c + this.outer;
    }
    return -1;
  }
  private side(a: number, b: number): boolean {
    const nx = this.nav.nx, f = this.nav.f, d = b - a;
    if (d === 0) return true;
    if (d === 1) return (f[a] & 2) !== 0;
    if (d === -1) return (f[b] & 2) !== 0;
    if (d === nx) return (f[a] & 4) !== 0;
    if (d === -nx) return (f[b] & 4) !== 0;
    const di = b % nx - a % nx;
    if (Math.abs(di) !== 1 || Math.abs(Math.floor(b / nx) - Math.floor(a / nx)) !== 1) return false;
    return (this.side(a, a + di) && this.side(a + di, b)) || (this.side(a, b - di) && this.side(b - di, b));
  }

  /** Straight from cell k to a place: the cell there, or -1 if something is in the way. */
  line(k: number, x0: number, y0: number, x1: number, y1: number) {
    const d = Math.hypot(x1 - x0, y1 - y0), n = Math.max(1, Math.ceil(d / 0.22));
    for (let s = 1; s <= n && k >= 0; s++) k = this.step(k, x0 + (x1 - x0) * s / n, y0 + (y1 - y0) * s / n);
    return k;
  }

  /** The cells next to k with what it costs to go there (m); how many. */
  near(k: number, out: Int32Array, w: Float32Array): number {
    let n = 0;
    if (k < this.outer) {
      const nx = this.nav.nx, f = this.nav.f, cl = this.nav.clear, i = k % nx;
      const c = cl[k] <= 1 ? 2.2 : cl[k] === 2 ? 1.3 : 1;
      const put = (m: number, d: number) => { out[n] = m; w[n++] = d * c; };
      const e = f[k] & 2, s = f[k] & 4, wst = i > 0 && f[k - 1] & 2, nr = k >= nx && f[k - nx] & 4;
      if (e) put(k + 1, 0.5); if (wst) put(k - 1, 0.5); if (s) put(k + nx, 0.5); if (nr) put(k - nx, 0.5);
      if (e && s && f[k + 1] & 4 && f[k + nx] & 2) put(k + nx + 1, 0.707);
      if (wst && s && f[k - 1] & 4 && f[k + nx - 1] & 2) put(k + nx - 1, 0.707);
      if (e && nr && f[k + 1 - nx] & 4 && f[k - nx] & 2) put(k - nx + 1, 0.707);
      if (wst && nr && f[k - 1 - nx] & 4 && f[k - nx - 1] & 2) put(k - nx - 1, 0.707);
      const t = this.twinIn.get(k);
      if (t !== undefined) { out[n] = t; w[n++] = 0.2; }
      return n;
    }
    const q = k - this.outer, E = this.E, o = this.outer;
    const e = E[q * 4], wst = E[q * 4 + 1], s = E[q * 4 + 2], nr = E[q * 4 + 3];
    const c = e >= 0 && wst >= 0 && s >= 0 && nr >= 0 ? 1 : 1.6, d = this.cs * c;
    if (e >= 0) { out[n] = e + o; w[n++] = d; } if (wst >= 0) { out[n] = wst + o; w[n++] = d; }
    if (s >= 0) { out[n] = s + o; w[n++] = d; } if (nr >= 0) { out[n] = nr + o; w[n++] = d; }
    for (const [a, b] of [[e, 2], [e, 3], [wst, 2], [wst, 3]]) {
      if (a < 0) continue;
      const m = E[a * 4 + b], other = E[q * 4 + b];
      if (m >= 0 && other >= 0 && E[other * 4 + (a === e ? 0 : 1)] === m) { out[n] = m + o; w[n++] = d * 1.414; }
    }
    if (this.twinOut[q] >= 0) { out[n] = this.twinOut[q]; w[n++] = 0.2; }
    return n;
  }

  /** The way from cell a to cell b, in slices (yields every 1200 cells); null: none. One search at a time. */
  *find(a: number, b: number, max = 260000): Generator<void, Way | null> {
    const { g, from, stamp, closed, heap, heapF } = this, gen = ++this.gen;
    const bx = this.x(b), by = this.y(b), bh = this.h(b);
    const est = (k: number) => Math.hypot(this.x(k) - bx, this.y(k) - by) + Math.abs(this.h(k) - bh) * 1.2;
    let hn = 0;
    const push = (k: number, v: number) => {
      let i = hn++;
      while (i > 0) { const p = (i - 1) >> 1; if (heapF[p] <= v) break; heap[i] = heap[p]; heapF[i] = heapF[p]; i = p; }
      heap[i] = k; heapF[i] = v;
    };
    const pop = () => {
      const top = heap[0], k = heap[--hn], v = heapF[hn];
      let i = 0;
      for (;;) {
        let c = 2 * i + 1;
        if (c >= hn) break;
        if (c + 1 < hn && heapF[c + 1] < heapF[c]) c++;
        if (heapF[c] >= v) break;
        heap[i] = heap[c]; heapF[i] = heapF[c]; i = c;
      }
      heap[i] = k; heapF[i] = v;
      return top;
    };
    const nb = new Int32Array(12), w = new Float32Array(12);
    stamp[a] = gen; g[a] = 0; from[a] = -1; push(a, est(a));
    let it = 0, found = false;
    while (hn > 0) {
      const k = pop();
      if (closed[k] === gen) continue;
      closed[k] = gen;
      if (k === b) { found = true; break; }
      if (++it > max || hn > heap.length - 16) break;
      if (it % 1200 === 0) { yield; if (this.gen !== gen) return null; }      // (another search has begun meanwhile: the arrays are its now)
      const n = this.near(k, nb, w), hk = this.h(k);
      for (let q = 0; q < n; q++) {
        const m = nb[q];
        if (closed[m] === gen) continue;
        const v = g[k] + w[q] + Math.abs(this.h(m) - hk) * 1.2;
        if (stamp[m] === gen && g[m] <= v) continue;
        stamp[m] = gen; g[m] = v; from[m] = k;
        push(m, v + est(m) * 1.05);
      }
    }
    if (!found) return null;
    const cells: number[] = [];
    for (let k = b; k >= 0; k = from[k]) cells.push(k);
    cells.reverse();
    yield;
    // pulled straight where one can walk straight (not on stairs: there the height matters)
    const X = [this.x(a)], Y = [this.y(a)], H = [this.h(a)];
    let i = 0, tries = 0;
    while (i < cells.length - 1) {
      let j = i + 1, hop = 24;
      while (hop > 0) {
        const m = Math.min(cells.length - 1, j + hop);
        if (m > j && Math.abs(this.h(cells[m]) - this.h(cells[i])) < 0.5 && this.line(cells[i], this.x(cells[i]), this.y(cells[i]), this.x(cells[m]), this.y(cells[m])) >= 0) j = m;
        else hop >>= 1;
        if (++tries % 60 === 0) yield;
        if (j === cells.length - 1) break;
      }
      X.push(this.x(cells[j])); Y.push(this.y(cells[j])); H.push(this.h(cells[j]));
      i = j;
    }
    return { x: Float32Array.from(X), y: Float32Array.from(Y), h: Float32Array.from(H), n: X.length };
  }
}
