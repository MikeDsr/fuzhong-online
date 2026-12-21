import * as THREE from 'three';

/**
 * ?perf=1: a small panel with what a frame costs — CPU time of the frame (game logic + handing the draws to the
 * GPU), GPU time (EXT_disjoint_timer_query_webgl2, where the browser has it), draw calls, triangles, programs,
 * textures — and window.__perf.sample(seconds) for scripted measurements at fixed viewpoints. Without ?perf it
 * does nothing (no queries, renderer.info as before).
 */
/** ?perfoff=1: the render optimisations off (meshes cut into pieces, doors batched, trees culled one by one),
 * to compare the picture and the frame times with and without them. */
export const PERF_OFF = /[?&]perfoff=1/.test(location.search);

interface Stats { fps: number; cpu: number; cpu95: number; gpu: number; calls: number; tris: number }

export class Perf {
  readonly on = /[?&]perf=1/.test(location.search);
  private gl: WebGL2RenderingContext;
  private ext: any = null;
  private pending: { q: WebGLQuery }[] = [];
  private free: WebGLQuery[] = [];
  private cur: WebGLQuery | null = null;
  private t0 = 0;
  private last = 0;
  private el: HTMLElement | null = null;
  private win: { dt: number[]; cpu: number[]; gpu: number[]; calls: number[]; tris: number[] } = { dt: [], cpu: [], gpu: [], calls: [], tris: [] };
  private shown = 0;
  private rec: typeof this.win | null = null;

  constructor(private renderer: THREE.WebGLRenderer) {
    this.gl = renderer.getContext() as WebGL2RenderingContext;
    if (!this.on) return;
    renderer.info.autoReset = false;            // several renders a frame (the floor mirror): count them all
    this.ext = this.gl.getExtension('EXT_disjoint_timer_query_webgl2');
    const el = document.createElement('div');
    el.style.cssText = 'position:fixed;left:8px;bottom:8px;z-index:50;font:12px/1.35 monospace;color:#fff;' +
      'background:rgba(0,0,0,.6);padding:6px 8px;border-radius:6px;pointer-events:none;white-space:pre';
    document.body.appendChild(el);
    this.el = el;
    (window as any).__perf = this;
  }

  /** At the start of the frame callback. */
  begin() {
    if (!this.on) return;
    this.t0 = performance.now();
    this.renderer.info.reset();
    this.poll();
    if (this.ext && !this.cur) {
      this.cur = this.free.pop() ?? this.gl.createQuery();
      if (this.cur) this.gl.beginQuery(this.ext.TIME_ELAPSED_EXT, this.cur);
    }
  }

  /** After the last render of the frame. */
  end() {
    if (!this.on) return;
    const now = performance.now();
    if (this.cur) { this.gl.endQuery(this.ext.TIME_ELAPSED_EXT); this.pending.push({ q: this.cur }); this.cur = null; }
    const dt = this.last ? now - this.last : 0;
    this.last = now;
    const i = this.renderer.info.render;
    for (const w of this.rec ? [this.win, this.rec] : [this.win]) {
      if (dt) w.dt.push(dt);
      w.cpu.push(now - this.t0); w.calls.push(i.calls); w.tris.push(i.triangles);
    }
    if (now - this.shown > 500) { this.show(); this.shown = now; }
  }

  private poll() {
    const gl = this.gl;
    while (this.pending.length) {
      const p = this.pending[0];
      if (!gl.getQueryParameter(p.q, gl.QUERY_RESULT_AVAILABLE)) break;
      this.pending.shift();
      if (!gl.getParameter(this.ext.GPU_DISJOINT_EXT)) {
        const ms = gl.getQueryParameter(p.q, gl.QUERY_RESULT) / 1e6;
        this.win.gpu.push(ms);
        this.rec?.gpu.push(ms);
      }
      this.free.push(p.q);
    }
  }

  private static stats(w: { dt: number[]; cpu: number[]; gpu: number[]; calls: number[]; tris: number[] }): Stats {
    const avg = (a: number[]) => a.length ? a.reduce((s, v) => s + v, 0) / a.length : 0;
    const p95 = (a: number[]) => a.length ? [...a].sort((x, y) => x - y)[Math.floor(a.length * 0.95)] : 0;
    return { fps: w.dt.length ? 1000 / avg(w.dt) : 0, cpu: avg(w.cpu), cpu95: p95(w.cpu), gpu: avg(w.gpu),
      calls: Math.round(avg(w.calls)), tris: Math.round(avg(w.tris)) };
  }

  private show() {
    const s = Perf.stats(this.win);
    const m = this.renderer.info.memory, pr = this.renderer.info.programs?.length ?? 0;
    this.el!.textContent = `${s.fps.toFixed(0)} fps  cpu ${s.cpu.toFixed(1)} ms (p95 ${s.cpu95.toFixed(1)})  ` +
      `gpu ${this.ext ? s.gpu.toFixed(1) + ' ms' : 'n/a'}\ncalls ${s.calls}  tris ${(s.tris / 1e6).toFixed(2)} M  ` +
      `geo ${m.geometries}  tex ${m.textures}  programs ${pr}`;
    this.win = { dt: [], cpu: [], gpu: [], calls: [], tris: [] };
  }

  /** Measure for a while (scripts): averages over the frames drawn meanwhile. */
  async sample(seconds = 2): Promise<Stats> {
    this.rec = { dt: [], cpu: [], gpu: [], calls: [], tris: [] };
    await new Promise((r) => setTimeout(r, seconds * 1000));
    await new Promise((r) => setTimeout(r, 200));     // the last GPU timings
    this.poll();
    const s = Perf.stats(this.rec);
    this.rec = null;
    return s;
  }
}
