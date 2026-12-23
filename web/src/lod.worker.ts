/** Lighter versions of the campus' pieces, worked out in their own thread (lod.ts). */
// @ts-expect-error (three ships it without types)
import { MeshoptSimplifier as S } from 'three/examples/jsm/libs/meshopt_simplifier.module.js';

/** One source mesh: its vertices once, and the triangle lists of its pieces. open: no picture on it, so its vertices may be
 * joined over the edges where only the shade or the normal changes. attr: what else must stay (shades, texture places), per
 * vertex; per: how much of the allowed error a change of 1 in each is worth. thin: rails, bars and cords keep their width: a dark bar far
 * thinner than a pixel still shows against the sky, and a fence without it is a gap. */
export interface LodJob { id: number; pos: Float32Array; attr: Float32Array | null; per: number[]; open: boolean; thin: boolean; scale: number; pieces: Uint32Array[]; errors: number[] }
interface Part { ix: number[]; width: number; size: number }
/** The connected parts of a triangle list, with how wide (a bar's cross-section) and how large each one is. */
function partsOf(ix: Uint32Array, pos: Float32Array): Part[] {
  const n = pos.length / 3, first = new Map<string, number>(), par = new Int32Array(n);
  for (let i = 0; i < n; i++) {
    const k = `${Math.round(pos[i * 3] * 5000)},${Math.round(pos[i * 3 + 1] * 5000)},${Math.round(pos[i * 3 + 2] * 5000)}`, f = first.get(k);
    if (f === undefined) first.set(k, i);
    par[i] = f ?? i;
  }
  const root = (i: number) => { while (par[i] !== i) i = par[i] = par[par[i]]; return i; };
  for (let i = 0; i < ix.length; i += 3) { const a = root(ix[i]); par[root(ix[i + 1])] = a; par[root(ix[i + 2])] = a; }
  const all = new Map<number, Part & { b: number[] }>();
  for (let i = 0; i < ix.length; i += 3) {
    const r = root(ix[i]);
    let p = all.get(r);
    if (!p) all.set(r, p = { ix: [], width: 0, size: 0, b: [1e9, 1e9, 1e9, -1e9, -1e9, -1e9] });
    const [a, b, c] = [ix[i] * 3, ix[i + 1] * 3, ix[i + 2] * 3];
    p.ix.push(ix[i], ix[i + 1], ix[i + 2]);
    for (const v of [a, b, c]) for (let k = 0; k < 3; k++) { p.b[k] = Math.min(p.b[k], pos[v + k]); p.b[k + 3] = Math.max(p.b[k + 3], pos[v + k]); }
    const ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2];
    const wx = pos[c] - pos[a], wy = pos[c + 1] - pos[a + 1], wz = pos[c + 2] - pos[a + 2];
    p.width += Math.hypot(uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx) / 2;       // (the surface, for now)
  }
  for (const p of all.values()) { p.size = Math.hypot(p.b[3] - p.b[0], p.b[4] - p.b[1], p.b[5] - p.b[2]); p.width /= 4 * (p.size || 1); }
  return [...all.values()];
}

/** Longer than 8 times its width, and too thin for an error of e. */
const bar = (p: Part, e: number) => p.size > p.width * 8 && p.width < e * 3;

export interface LodDone { id: number; lods: (Uint32Array | null)[][] }

const me = self as unknown as { onmessage: (e: MessageEvent<LodJob>) => void; postMessage(m: unknown, t: Transferable[]): void };
me.onmessage = async ({ data: j }) => {
  await (S as { ready: Promise<void> }).ready;
  const S3 = j.per.length;
  const give: Transferable[] = [], lods: (Uint32Array | null)[][] = [];
  for (const src of j.pieces) {
    // only this piece's vertices, numbered anew: the work is then as small as the piece
    const at = new Map<number, number>(), back: number[] = [], ix = new Uint32Array(src.length);
    for (let i = 0; i < src.length; i++) {
      let k = at.get(src[i]);
      if (k === undefined) { at.set(src[i], k = back.length); back.push(src[i]); }
      ix[i] = k;
    }
    const pos = new Float32Array(back.length * 3), at2 = j.attr ? new Float32Array(back.length * S3) : null;
    for (let i = 0; i < back.length; i++) {
      for (let a = 0; a < 3; a++) pos[i * 3 + a] = j.pos[back[i] * 3 + a] * j.scale;
      if (at2) for (let a = 0; a < S3; a++) at2[i * S3 + a] = j.attr![back[i] * S3 + a];
    }
    const mine: (Uint32Array | null)[] = [];
    let cur: Uint32Array = ix;
    const parts = j.thin ? partsOf(ix, pos) : null;
    let kept: number[] = [];                                     // bars that stay as they are from here on
    let loose = parts;                                           // the rest, simplified further and further
    let work: Uint32Array = ix;
    for (const e of j.errors) {
      // e metres of deviation at most, and pieces smaller than that go
      const f = (j.open ? ['ErrorAbsolute', 'Prune', 'Permissive'] : ['ErrorAbsolute', 'Prune']) as never[];
      if (loose) {
        const go = loose.filter((p) => !bar(p, e));
        if (go.length < loose.length) {
          // (only between levels of the original: a bar is judged once, by its own width)
          const gone = new Set<number>();
          for (const p of loose) if (bar(p, e)) for (const i of p.ix) gone.add(i);
          const stay: number[] = [], on: number[] = [];
          for (let i = 0; i < work.length; i += 3) (gone.has(work[i]) ? stay : on).push(work[i], work[i + 1], work[i + 2]);
          kept = kept.concat(stay);
          work = Uint32Array.from(on);
          loose = go;
        }
      }
      let out: Uint32Array;
      if (work.length) [out] = (at2 ? S.simplifyWithAttributes(work, pos, 3, at2, S3, j.per.map((k) => k * e), null, 0, e, f)
        : S.simplify(work, pos, 3, 0, e, f)) as [Uint32Array, number];
      else out = work;
      work = out;
      if (kept.length) { const w = new Uint32Array(out.length + kept.length); w.set(out); w.set(kept, out.length); out = w; }
      if (out.length > cur.length * 0.88) { mine.push(null); continue; }      // (not worth a list of its own: the level before)
      cur = out;
      const o = new Uint32Array(out.length);
      for (let i = 0; i < out.length; i++) o[i] = back[out[i]];
      mine.push(o);
      give.push(o.buffer);
    }
    lods.push(mine);
  }
  me.postMessage({ id: j.id, lods } satisfies LodDone, give);
};
