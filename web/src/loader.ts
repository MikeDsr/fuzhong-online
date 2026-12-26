/**
 * Start-up downloads: reads manifest.json (written by vite.config.ts), downloads every file in parallel
 * and reports real progress over all of them, and keeps the files in the browser through the service
 * worker (public/sw.js) so a second visit loads from the device.
 */

export interface Manifest {
  scene: 'campus' | 'gate';
  files: Record<string, { size: number; hash: string }>;
  scenes?: Record<string, string>;     // quality tier -> its scene model (src/tier.ts)
  tiers?: Record<string, string[]>;    // quality tier -> the files it downloads
  later?: Record<string, { size: number; hash: string }>;   // loaded after the start (教学楼 interior)
}

const CACHE = 'fz-assets-v1';

export class Downloads {
  private got = new Map<string, number>();
  private jobs = new Map<string, Promise<ArrayBuffer>>();
  readonly total: number;
  /** The files this quality tier needs (all of them for an older manifest without tiers). */
  readonly list: string[];
  /** This tier's scene model. */
  readonly sceneFile: string;

  constructor(readonly manifest: Manifest, private onBytes: (loaded: number, total: number) => void, tier: string) {
    this.list = manifest.tiers?.[tier] ?? Object.keys(manifest.files);
    this.sceneFile = manifest.scenes?.[tier] ?? `assets/${manifest.scene}/scene.glb`;
    this.total = this.list.reduce((s, rel) => s + (manifest.files[rel]?.size ?? 0), 0);
  }

  static async open(onBytes: (loaded: number, total: number) => void, tier: string) {
    const m: Manifest = await fetch('./manifest.json', { cache: 'no-store' }).then((r) => {
      if (!r.ok) throw new Error(`manifest.json: HTTP ${r.status}`);
      return r.json();
    });
    return new Downloads(m, onBytes, tier);
  }

  /** URL with the content hash, so a changed file is a new URL (and the old copy is never used). */
  url(rel: string) {
    const f = this.manifest.files[rel] ?? this.manifest.later?.[rel];
    return f ? `./${rel}?v=${f.hash}` : `./${rel}`;
  }

  has(rel: string) { return rel in this.manifest.files || rel in (this.manifest.later ?? {}); }

  /** Start every download of this tier at once (the browser runs them side by side). */
  startAll() { for (const rel of this.list) this.get(rel); }

  get(rel: string): Promise<ArrayBuffer> {
    let job = this.jobs.get(rel);
    if (!job) { job = this.fetch(rel); this.jobs.set(rel, job); }
    return job;
  }

  async json<T = any>(rel: string): Promise<T> {
    return JSON.parse(new TextDecoder().decode(await this.get(rel)));
  }

  private report() {
    let n = 0;
    for (const [rel, b] of this.got) if (this.list.includes(rel)) n += Math.min(b, this.manifest.files[rel]?.size ?? b);
    this.onBytes(n, this.total);
  }

  /**
   * The opening's own pictures first (1.3 MB; on a slow line they stood in the queue behind the whole campus and the loading page
   * stayed empty): until release() only a few campus files at a time, and those of low priority.
   */
  private room = 3;
  private queue: (() => void)[] = [];
  release() { this.room = Infinity; for (const go of this.queue.splice(0)) go(); }

  private async fetch(rel: string): Promise<ArrayBuffer> {
    if (this.room > 0) this.room--; else await new Promise<void>((go) => this.queue.push(go));
    try { return await this.load(rel); } finally { const next = this.queue.shift(); if (next) next(); else this.room++; }
  }

  /** The insides, which come while one already plays, are tried again (5 times, over a minute) before they are given up. */
  private async load(rel: string): Promise<ArrayBuffer> {
    for (let n = 0; ; n++) {
      try { return await this.once(rel); } catch (e) {
        if (n >= 5 || !(rel in (this.manifest.later ?? {}))) throw e;
        await new Promise((r) => setTimeout(r, Math.min(30, 2 * 2 ** n) * 1000));
      }
    }
  }

  private async once(rel: string): Promise<ArrayBuffer> {
    const res = await fetch(this.url(rel), { priority: 'low' });
    if (!res.ok || !res.body) throw new Error(`${rel}: HTTP ${res.status}`);
    const reader = res.body.getReader();
    const parts: Uint8Array[] = [];
    let n = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      parts.push(value);
      n += value.length;
      this.got.set(rel, n);
      this.report();
    }
    const out = new Uint8Array(n);
    let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    this.got.set(rel, this.manifest.files[rel]?.size ?? n);
    this.report();
    return out.buffer;
  }

  /** Drop copies of files that are no longer in the manifest (older bakes). */
  async pruneCache() {
    if (!('caches' in self)) return;
    try {
      const keep = new Set([...Object.keys(this.manifest.files), ...Object.keys(this.manifest.later ?? {})]
        .map((rel) => new URL(this.url(rel), location.href).href));
      const c = await caches.open(CACHE);
      for (const req of await c.keys()) if (!keep.has(req.url)) await c.delete(req);
    } catch { /* storage may be unavailable (private mode): nothing to clean */ }
  }
}

/** Keep the downloaded files on the device (production builds; needs https). */
export function registerServiceWorker() {
  if (!import.meta.env.PROD || !('serviceWorker' in navigator)) return;
  navigator.serviceWorker.register('./sw.js').catch(() => { /* not available here: plain downloads */ });
}
