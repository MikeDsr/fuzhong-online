/**
 * Walkable ground for the NPCs, from tools/navgrid.mjs (assets/campus/nav.png + nav.json): 0.5 m cells
 * measured on the game's own colliders, so NPCs go where a player can walk. Blender axes (x, y into
 * campus); heights are three.js y. Paths: A* over the cells (8 neighbours, no corner cutting), kept away
 * from walls and off steps where it can, then pulled straight where the line of sight allows.
 * Everything here is deterministic: every client finds the same path (multiplayer later).
 */
export type Path = { pts: Float32Array; cum: Float32Array; len: number };   // pts: x,y pairs; cum: lengths

export class Nav {
  readonly x0: number; readonly y0: number; readonly cs: number; readonly nx: number; readonly ny: number;
  readonly h: Float32Array;
  readonly f: Uint8Array;
  readonly clear: Uint8Array;       // cells to the nearest blocked cell (4-neighbour steps), capped at 6
  private g: Float32Array;
  private parent: Int32Array;
  private stamp: Uint32Array;
  private closed: Uint32Array;
  private gen = 1;
  private heap: Int32Array;
  private heapF: Float32Array;

  private constructor(meta: { x0: number; y0: number; cs: number; nx: number; ny: number }, rgba: Uint8ClampedArray) {
    this.x0 = meta.x0; this.y0 = meta.y0; this.cs = meta.cs; this.nx = meta.nx; this.ny = meta.ny;
    const n = this.nx * this.ny;
    this.h = new Float32Array(n);
    this.f = new Uint8Array(n);
    for (let k = 0; k < n; k++) {
      this.f[k] = rgba[k * 4 + 2];
      this.h[k] = ((rgba[k * 4] << 8 | rgba[k * 4 + 1]) - 2000) / 100;
    }
    this.clear = new Uint8Array(n);
    this.computeClearance();
    this.g = new Float32Array(n);
    this.parent = new Int32Array(n);
    this.stamp = new Uint32Array(n);
    this.closed = new Uint32Array(n);
    this.heap = new Int32Array(n);
    this.heapF = new Float32Array(n);
  }

  static async load(get: (rel: string) => Promise<ArrayBuffer>): Promise<Nav> {
    const [meta, png] = await Promise.all([
      get('assets/campus/nav.json').then((b) => JSON.parse(new TextDecoder().decode(b))),
      get('assets/campus/nav.png'),
    ]);
    const bmp = await createImageBitmap(new Blob([png], { type: 'image/png' }),
      { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
    const c = new OffscreenCanvas(bmp.width, bmp.height);
    const x = c.getContext('2d', { willReadFrequently: true })!;
    x.drawImage(bmp, 0, 0);
    return new Nav(meta, x.getImageData(0, 0, bmp.width, bmp.height).data);
  }

  private computeClearance() {
    const { nx, ny, f, clear } = this;
    const q = new Int32Array(nx * ny);
    let qh = 0, qt = 0;
    for (let k = 0; k < nx * ny; k++) {
      if (f[k] & 1) clear[k] = 255;
      else { clear[k] = 0; q[qt++] = k; }
    }
    while (qh < qt) {
      const k = q[qh++];
      const d = clear[k] + 1;
      if (d > 6) continue;
      const i = k % nx;
      for (const m of [i > 0 ? k - 1 : -1, i < nx - 1 ? k + 1 : -1, k - nx, k + nx]) {
        if (m < 0 || m >= nx * ny || clear[m] <= d) continue;
        clear[m] = d;
        q[qt++] = m;
      }
    }
    for (let k = 0; k < nx * ny; k++) if (clear[k] === 255) clear[k] = 6;
  }

  cellOf(x: number, y: number) {
    const i = Math.floor((x - this.x0) / this.cs), j = Math.floor((y - this.y0) / this.cs);
    return i < 0 || j < 0 || i >= this.nx || j >= this.ny ? -1 : j * this.nx + i;
  }
  cx(k: number) { return this.x0 + (k % this.nx + 0.5) * this.cs; }
  cy(k: number) { return this.y0 + (Math.floor(k / this.nx) + 0.5) * this.cs; }
  walkable(x: number, y: number, minClear = 0) {
    const k = this.cellOf(x, y);
    return k >= 0 && (this.f[k] & 1) !== 0 && this.clear[k] > minClear;
  }

  /** Ground height (three.js y) at a point: bilinear over the walkable cells around it. */
  height(x: number, y: number) {
    const u = (x - this.x0) / this.cs - 0.5, v = (y - this.y0) / this.cs - 0.5;
    const i = Math.floor(u), j = Math.floor(v), fu = u - i, fv = v - j;
    let s = 0, w = 0;
    for (const [di, dj, ww] of [[0, 0, (1 - fu) * (1 - fv)], [1, 0, fu * (1 - fv)], [0, 1, (1 - fu) * fv], [1, 1, fu * fv]]) {
      const ii = i + di, jj = j + dj;
      if (ii < 0 || jj < 0 || ii >= this.nx || jj >= this.ny) continue;
      const k = jj * this.nx + ii;
      if (!(this.f[k] & 1) || ww <= 0) continue;
      s += this.h[k] * ww; w += ww;
    }
    if (w > 0) return s / w;
    const k = this.cellOf(x, y);
    return k >= 0 ? this.h[k] : 0;
  }

  /** The nearest walkable cell centre with some room around it, searching out to r metres. */
  snap(x: number, y: number, r = 8, minClear = 1): [number, number] | null {
    const k0 = this.cellOf(x, y);
    if (k0 >= 0 && (this.f[k0] & 1) && this.clear[k0] > minClear) return [x, y];
    const R = Math.ceil(r / this.cs);
    const i0 = Math.floor((x - this.x0) / this.cs), j0 = Math.floor((y - this.y0) / this.cs);
    let best = -1, bd = Infinity;
    for (let dj = -R; dj <= R; dj++) {
      for (let di = -R; di <= R; di++) {
        const i = i0 + di, j = j0 + dj;
        if (i < 0 || j < 0 || i >= this.nx || j >= this.ny) continue;
        const k = j * this.nx + i;
        if (!(this.f[k] & 1) || this.clear[k] <= minClear) continue;
        const d = di * di + dj * dj;
        if (d < bd) { bd = d; best = k; }
      }
    }
    return best < 0 ? null : [this.cx(best), this.cy(best)];
  }

  /** Can one walk straight from a to b (every 0.25 m on walkable ground with room, no step over 0.45 m)? */
  los(ax: number, ay: number, bx: number, by: number, minClear = 1) {
    const d = Math.hypot(bx - ax, by - ay);
    const n = Math.max(1, Math.ceil(d / 0.25));
    let lastK = -1;
    for (let s = 0; s <= n; s++) {
      const t = s / n;
      const k = this.cellOf(ax + (bx - ax) * t, ay + (by - ay) * t);
      if (k < 0 || !(this.f[k] & 1) || this.clear[k] <= minClear) return false;
      if (lastK >= 0 && k !== lastK) {
        if (Math.abs(this.h[k] - this.h[lastK]) > 0.45 || !this.joined(lastK, k)) return false;
      }
      lastK = k;
    }
    return true;
  }

  /** Are two touching cells (side or corner) walkable to each other? */
  private joined(a: number, b: number): boolean {
    const nx = this.nx, f = this.f;
    const d = b - a;
    if (d === 1) return (f[a] & 2) !== 0;
    if (d === -1) return (f[b] & 2) !== 0;
    if (d === nx) return (f[a] & 4) !== 0;
    if (d === -nx) return (f[b] & 4) !== 0;
    // corners: both ways round must be open
    const ai = a % nx, bi = b % nx;
    if (Math.abs(ai - bi) !== 1) return false;
    const c1 = a + (bi - ai), c2 = b - (bi - ai);
    return this.joined(a, c1) && this.joined(c1, b) && this.joined(a, c2) && this.joined(c2, b);
  }

  /** A* from a to b; null if there is no way. Points are cell centres, pulled straight afterwards. */
  findPath(ax: number, ay: number, bx: number, by: number): Path | null {
    const it = this.pathSteps(ax, ay, bx, by);
    for (;;) { const r = it.next(); if (r.done) return r.value; }
  }

  /**
   * The same search in slices: it pauses every few thousand steps, so the caller can spread one long
   * path over several frames (one search at a time: they share the scratch arrays).
   */
  *pathSteps(ax: number, ay: number, bx: number, by: number): Generator<void, Path | null> {
    const sa = this.snap(ax, ay, 6, 0), sb = this.snap(bx, by, 6, 0);
    if (!sa || !sb) return null;
    const start = this.cellOf(sa[0], sa[1]), goal = this.cellOf(sb[0], sb[1]);
    const { nx, f, h, clear, g, parent, stamp, closed, heap, heapF } = this;
    const gen = ++this.gen;
    const gi = goal % nx, gj = Math.floor(goal / nx);
    const hEst = (k: number) => {
      const dx = Math.abs(k % nx - gi), dy = Math.abs(Math.floor(k / nx) - gj);
      return (dx + dy + (Math.SQRT2 - 2) * Math.min(dx, dy));
    };
    let hn = 0;
    const push = (k: number, fv: number) => {
      let i = hn++;
      while (i > 0) {
        const p = (i - 1) >> 1;
        if (heapF[p] <= fv) break;
        heap[i] = heap[p]; heapF[i] = heapF[p]; i = p;
      }
      heap[i] = k; heapF[i] = fv;
    };
    const pop = () => {
      const top = heap[0];
      const k = heap[--hn], fv = heapF[hn];
      let i = 0;
      for (;;) {
        let c = 2 * i + 1;
        if (c >= hn) break;
        if (c + 1 < hn && heapF[c + 1] < heapF[c]) c++;
        if (heapF[c] >= fv) break;
        heap[i] = heap[c]; heapF[i] = heapF[c]; i = c;
      }
      heap[i] = k; heapF[i] = fv;
      return top;
    };
    stamp[start] = gen; g[start] = 0; parent[start] = -1;
    push(start, hEst(start));
    let found = false, iter = 0;
    while (hn > 0) {
      const k = pop();
      if (closed[k] === gen) continue;
      closed[k] = gen;
      if (k === goal) { found = true; break; }
      if (++iter > 400000) break;
      if (iter % 1500 === 0) yield;
      const i = k % nx;
      for (let n = 0; n < 8; n++) {
        let m: number, base: number;
        switch (n) {
          case 0: if (!(f[k] & 2)) continue; m = k + 1; base = 1; break;
          case 1: if (i === 0 || !(f[k - 1] & 2)) continue; m = k - 1; base = 1; break;
          case 2: if (!(f[k] & 4)) continue; m = k + nx; base = 1; break;
          case 3: if (k < nx || !(f[k - nx] & 4)) continue; m = k - nx; base = 1; break;
          case 4: m = k + 1 + nx; base = Math.SQRT2; break;
          case 5: m = k - 1 + nx; base = Math.SQRT2; break;
          case 6: m = k + 1 - nx; base = Math.SQRT2; break;
          default: m = k - 1 - nx; base = Math.SQRT2; break;
        }
        if (m < 0 || m >= f.length || closed[m] === gen) continue;
        if (n >= 4 && (Math.abs((m % nx) - i) !== 1 || !this.joined(k, m))) continue;
        let cost = base;
        const cl = clear[m];
        if (cl <= 1) cost *= 2.5; else if (cl === 2) cost *= 1.5; else if (cl === 3) cost *= 1.15;   // keep off walls
        if (Math.abs(h[m] - h[k]) > 0.2) cost += 2;                                       // and off steps
        const gv = g[k] + cost;
        if (stamp[m] === gen && g[m] <= gv) continue;
        stamp[m] = gen; g[m] = gv; parent[m] = k;
        push(m, gv + hEst(m));
      }
    }
    if (!found) return null;
    const cells: number[] = [];
    for (let k = goal; k >= 0; k = parent[k]) cells.push(k);
    cells.reverse();
    // pull straight: from each kept point, go as far ahead as the line of sight allows
    const raw = cells.map((k) => [this.cx(k), this.cy(k)]);
    raw[0] = [sa[0], sa[1]];
    raw[raw.length - 1] = [sb[0], sb[1]];
    const out: number[][] = [raw[0]];
    let i = 0;
    let checks = 0;
    while (i < raw.length - 1) {
      let j = Math.min(raw.length - 1, i + 1);
      while (j + 1 < raw.length && this.los(raw[i][0], raw[i][1], raw[j + 1][0], raw[j + 1][1], 1)) {
        j++;
        if (++checks % 150 === 0) yield;
      }
      out.push(raw[j]);
      i = j;
    }
    return makePath(out.flat());
  }
}

export function makePath(xy: number[]): Path {
  const pts = new Float32Array(xy);
  const n = pts.length / 2;
  const cum = new Float32Array(n);
  for (let i = 1; i < n; i++) cum[i] = cum[i - 1] + Math.hypot(pts[i * 2] - pts[i * 2 - 2], pts[i * 2 + 1] - pts[i * 2 - 1]);
  return { pts, cum, len: n ? cum[n - 1] : 0 };
}

/** Point and direction at distance s along a path. */
export function along(p: Path, s: number, out: { x: number; y: number; dx: number; dy: number }) {
  const n = p.pts.length / 2;
  if (n === 1 || s <= 0) {
    out.x = p.pts[0]; out.y = p.pts[1];
    const k = n > 1 ? 1 : 0;
    const dx = p.pts[k * 2] - p.pts[0], dy = p.pts[k * 2 + 1] - p.pts[1], d = Math.hypot(dx, dy) || 1;
    out.dx = dx / d; out.dy = dy / d;
    return out;
  }
  if (s >= p.len) s = p.len;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (p.cum[mid] <= s) lo = mid; else hi = mid; }
  const seg = p.cum[hi] - p.cum[lo] || 1;
  const t = (s - p.cum[lo]) / seg;
  const x0 = p.pts[lo * 2], y0 = p.pts[lo * 2 + 1], x1 = p.pts[hi * 2], y1 = p.pts[hi * 2 + 1];
  out.x = x0 + (x1 - x0) * t; out.y = y0 + (y1 - y0) * t;
  const d = Math.hypot(x1 - x0, y1 - y0) || 1;
  out.dx = (x1 - x0) / d; out.dy = (y1 - y0) / d;
  return out;
}
