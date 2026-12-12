/**
 * Start-up downloads: reads manifest.json (written by vite.config.ts), downloads every file in parallel
 * and reports real progress over all of them, and keeps the files in the browser through the service
 * worker (public/sw.js) so a second visit loads from the device.
 */

export interface Manifest { scene: 'campus' | 'gate'; files: Record<string, { size: number; hash: string }> }

const CACHE = 'fz-assets-v1';

export class Downloads {
  private got = new Map<string, number>();
  private jobs = new Map<string, Promise<ArrayBuffer>>();
  readonly total: number;

  constructor(readonly manifest: Manifest, private onBytes: (loaded: number, total: number) => void) {
    this.total = Object.values(manifest.files).reduce((s, f) => s + f.size, 0);
  }

  static async open(onBytes: (loaded: number, total: number) => void) {
    const m: Manifest = await fetch('./manifest.json', { cache: 'no-store' }).then((r) => {
      if (!r.ok) throw new Error(`manifest.json: HTTP ${r.status}`);
      return r.json();
    });
    return new Downloads(m, onBytes);
  }

  /** URL with the content hash, so a changed file is a new URL (and the old copy is never used). */
  url(rel: string) {
    const f = this.manifest.files[rel];
    return f ? `./${rel}?v=${f.hash}` : `./${rel}`;
  }

  has(rel: string) { return rel in this.manifest.files; }

  /** Start every download at once (the browser runs them side by side). */
  startAll() { for (const rel of Object.keys(this.manifest.files)) this.get(rel); }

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
    for (const [rel, b] of this.got) n += Math.min(b, this.manifest.files[rel]?.size ?? b);
    this.onBytes(n, this.total);
  }

  private async fetch(rel: string): Promise<ArrayBuffer> {
    const res = await fetch(this.url(rel));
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
      const keep = new Set(Object.keys(this.manifest.files).map((rel) => new URL(this.url(rel), location.href).href));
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
