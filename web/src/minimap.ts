/**
 * Minimap (top-left, turns with the camera so "ahead" is up) and a full campus map (M key, or tap
 * the minimap). Drawn from assets/campus/map.json (blender/tools/make_map.py: site plan + plaza layout).
 *
 * Map data is in the campus frame (X along the street, Y into campus); three.js gives X = x, Y = -z.
 * The pre-rendered base map has the street/gate at the top: canvas px = (maxX - X), py = (Y - minY).
 */
import * as THREE from 'three';

type Pt = [number, number];
interface Poly { ext: Pt[]; holes: Pt[][] }
interface MapData {
  boundary: Pt[]; streets: Pt[][]; roads: Poly[]; paving: Poly[]; lawn: Poly[];
  pool: [number, number, number]; trees: [number, number, number][]; water?: Poly[];
  track: { centre: Pt; axis: Pt; straight: number; r_inner: number; lanes: number; lane_w: number };
  buildings: { id: string; name: string; floors: number; planned: boolean; poly: Pt[] }[];
  gate: Pt; passages?: Pt[][];
}

const PX = 4; // base map pixels per metre
const VIEW_M = 55; // minimap radius in metres
const HIDE_LABEL = new Set(['old_teach4', 'wc']); // duplicate / tiny labels
// [text, x, y, small?] in the campus frame. Road names from the school's map board.
const EXTRA_LABELS: [string, number, number, boolean?][] = [
  ['五彩广场', 49, 50], ['大门', 0, -14], ['园子', 52, 194],
  ['篮球场', -118, 102.5, true], ['排球场', -127.5, 146.5, true], ['羽毛球场', -127.5, 187, true],
  ['五城路', -80, 22, true], ['玄风桥路', 6, 150, true], ['和平门路', 93.2, 150, true], ['城固路', -60, 222.5, true],
]; // 大门: on the street side
const C = {
  outside: '#cfcbc2', campus: '#e9e5dc', street: '#8f8f8c', road: '#a4a3a0', paving: '#dcaaa2',
  lawn: '#b2cc9f', tree: 'rgba(58,105,48,0.42)', field: '#79a865', track: '#c4664f', pool: '#86b9cf',
  bldg: '#c8c0b6', bldgEdge: '#8d8378', brick: '#b8604f', brickEdge: '#7d3a2f',
};

export class Minimap {
  private data!: MapData;
  private base = document.createElement('canvas');
  private minX = 0; private maxX = 0; private minY = 0; private maxY = 0;
  private mini: HTMLCanvasElement;
  private full: HTMLCanvasElement;
  private fullWrap: HTMLElement;
  private labels: { text: string; x: number; y: number; big: boolean; area: number }[] = [];
  private placed: [number, number, number, number][] = []; // label boxes drawn this frame
  open = false;
  /** Drawn over both maps by a club: at(x, z) gives the place on the canvas (three.js axes), m the pixels of a metre. */
  overlay: ((ctx: CanvasRenderingContext2D, at: (x: number, z: number) => [number, number], m: number, dpr: number, full: boolean) => void) | null = null;

  constructor() {
    this.mini = document.getElementById('minimap') as HTMLCanvasElement;
    this.fullWrap = document.getElementById('fullmap')!;
    this.full = document.getElementById('fullmap-canvas') as HTMLCanvasElement;
    this.mini.addEventListener('pointerdown', (e) => { e.stopPropagation(); this.toggle(); });
    this.fullWrap.addEventListener('pointerdown', () => this.toggle(false));
  }

  moveLabel(text: string, x: number) {
    for (const l of this.labels) if (l.text === text) l.x = x;
  }

  async load(data: Promise<any>) {
    this.data = await data;
    const xs = this.data.boundary.map((p) => p[0]), ys = this.data.boundary.map((p) => p[1]);
    const m = 30;
    this.minX = Math.min(...xs) - m; this.maxX = Math.max(...xs) + m;
    this.minY = Math.min(...ys, -25) - m; this.maxY = Math.max(...ys) + m;
    this.drawBase();
    for (const b of this.data.buildings) {
      if (HIDE_LABEL.has(b.id) || !b.name) continue;
      const cx = b.poly.reduce((s, p) => s + p[0], 0) / b.poly.length;
      const cy = b.poly.reduce((s, p) => s + p[1], 0) / b.poly.length;
      let area = 0;
      b.poly.forEach((p, i) => { const q = b.poly[(i + 1) % b.poly.length]; area += p[0] * q[1] - q[0] * p[1]; });
      this.labels.push({ text: b.name, x: cx, y: cy, big: false, area: Math.abs(area) / 2 });
    }
    const t = this.data.track.centre;
    this.labels.push({ text: '操场', x: t[0], y: t[1], big: true, area: 1e9 });
    for (const [text, x, y, small] of EXTRA_LABELS) this.labels.push({ text, x, y, big: !small, area: small ? 5e7 : 1e8 });
    // big places first; a label that would overlap one already drawn is skipped
    this.labels.sort((a, b) => b.area - a.area);
    this.mini.parentElement!.classList.remove('hidden');
  }

  /** campus X,Y -> base canvas px */
  private bx(X: number) { return (this.maxX - X) * PX; }
  private by(Y: number) { return (Y - this.minY) * PX; }

  private path(ctx: CanvasRenderingContext2D, pts: Pt[]) {
    pts.forEach((p, i) => (i ? ctx.lineTo(this.bx(p[0]), this.by(p[1])) : ctx.moveTo(this.bx(p[0]), this.by(p[1]))));
    ctx.closePath();
  }

  private fillPolys(ctx: CanvasRenderingContext2D, ps: Poly[], color: string) {
    ctx.fillStyle = color;
    for (const p of ps) {
      ctx.beginPath();
      this.path(ctx, p.ext);
      for (const h of p.holes) this.path(ctx, h);
      ctx.fill('evenodd');
    }
  }

  private stadium(ctx: CanvasRenderingContext2D, r: number) {
    const { centre, axis, straight } = this.data.track;
    const u = axis, w: Pt = [-axis[1], axis[0]], h = straight / 2;
    const pts: Pt[] = [];
    for (const [sgn, a0] of [[1, -Math.PI / 2], [-1, Math.PI / 2]] as const) {
      const cx = centre[0] + u[0] * h * sgn, cy = centre[1] + u[1] * h * sgn;
      for (let i = 0; i <= 24; i++) {
        const a = a0 + (Math.PI * i) / 24;
        pts.push([cx + r * (Math.cos(a) * u[0] + Math.sin(a) * w[0]), cy + r * (Math.cos(a) * u[1] + Math.sin(a) * w[1])]);
      }
    }
    this.path(ctx, pts);
  }

  private drawBase() {
    const d = this.data, cv = this.base;
    cv.width = Math.ceil((this.maxX - this.minX) * PX);
    cv.height = Math.ceil((this.maxY - this.minY) * PX);
    const ctx = cv.getContext('2d')!;
    ctx.fillStyle = C.outside;
    ctx.fillRect(0, 0, cv.width, cv.height);
    ctx.fillStyle = C.street;
    for (const s of d.streets) { ctx.beginPath(); this.path(ctx, s); ctx.fill(); }
    ctx.fillStyle = C.campus;
    ctx.beginPath(); this.path(ctx, d.boundary); ctx.fill();
    ctx.strokeStyle = '#6f6a62'; ctx.lineWidth = 3; ctx.stroke();
    this.fillPolys(ctx, d.roads, C.road);
    this.fillPolys(ctx, d.lawn, C.lawn);
    this.fillPolys(ctx, d.paving, C.paving);
    // running track + pitch
    const t = d.track, rOut = t.r_inner + t.lanes * t.lane_w;
    ctx.fillStyle = C.track; ctx.beginPath(); this.stadium(ctx, rOut); ctx.fill();
    ctx.fillStyle = C.field; ctx.beginPath(); this.stadium(ctx, t.r_inner); ctx.fill();
    const [px, py, pr] = d.pool;
    ctx.fillStyle = C.pool; ctx.beginPath(); ctx.arc(this.bx(px), this.by(py), pr * PX, 0, Math.PI * 2); ctx.fill();
    if (d.water) this.fillPolys(ctx, d.water, C.pool);               // 园子 pond
    ctx.fillStyle = C.tree;
    for (const [x, y, r] of d.trees) { ctx.beginPath(); ctx.arc(this.bx(x), this.by(y), r * PX * 0.8, 0, Math.PI * 2); ctx.fill(); }
    for (const b of d.buildings) {
      const brick = b.id.startsWith('old_teach');
      ctx.fillStyle = brick ? C.brick : C.bldg;
      ctx.strokeStyle = brick ? C.brickEdge : C.bldgEdge;
      ctx.lineWidth = 2;
      ctx.beginPath(); this.path(ctx, b.poly); ctx.fill(); ctx.stroke();
    }
    // roads through a building (passage under the upper floors): road colour, dashed edge
    ctx.fillStyle = C.road; ctx.strokeStyle = C.brickEdge; ctx.lineWidth = 2; ctx.setLineDash([6, 5]);
    for (const p of d.passages ?? []) { ctx.beginPath(); this.path(ctx, p); ctx.fill(); ctx.stroke(); }
    ctx.setLineDash([]);
  }

  /** screen angle (canvas coords) of the camera heading, from three.js yaw (0 = looking -Z) */
  private heading(yaw: number) {
    return Math.atan2(Math.cos(yaw), Math.sin(yaw)); // forward in base px: (sin yaw, cos yaw)
  }

  private label(ctx: CanvasRenderingContext2D, text: string, x: number, y: number, size: number, avoid = true) {
    ctx.font = `600 ${size}px "Microsoft YaHei", "PingFang SC", sans-serif`;
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    if (avoid) {
      const w = ctx.measureText(text).width / 2 + size * 0.2, h = size * 0.65;
      const box: [number, number, number, number] = [x - w, y - h, x + w, y + h];
      if (this.placed.some((o) => box[0] < o[2] && box[2] > o[0] && box[1] < o[3] && box[3] > o[1])) return;
      this.placed.push(box);
    }
    ctx.lineWidth = Math.max(2, size / 4); ctx.strokeStyle = 'rgba(255,255,255,0.85)';
    ctx.strokeText(text, x, y);
    ctx.fillStyle = '#2b2a27';
    ctx.fillText(text, x, y);
  }

  private arrow(ctx: CanvasRenderingContext2D, x: number, y: number, rot: number, s: number) {
    ctx.save();
    ctx.translate(x, y); ctx.rotate(rot);
    ctx.beginPath();
    ctx.moveTo(0, -s); ctx.lineTo(s * 0.7, s * 0.8); ctx.lineTo(0, s * 0.4); ctx.lineTo(-s * 0.7, s * 0.8);
    ctx.closePath();
    ctx.fillStyle = '#e8412c'; ctx.strokeStyle = '#fff'; ctx.lineWidth = Math.max(1.5, s / 6);
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  private fit(cv: HTMLCanvasElement) {
    const dpr = Math.min(devicePixelRatio, 2);
    const w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    return dpr;
  }

  update(pos: THREE.Vector3, yaw: number) {
    if (!this.data) return;
    const X = pos.x, Y = -pos.z;
    const phi = this.heading(yaw);
    this.drawMini(X, Y, phi);
    if (this.open) this.drawFull(X, Y, phi);
  }

  private drawMini(X: number, Y: number, phi: number) {
    if (this.mini.clientWidth < 8) return; // HUD hidden (start/pause screen)
    const cv = this.mini, dpr = this.fit(cv), ctx = cv.getContext('2d')!;
    const W = cv.width, R = W / 2;
    const s = R / (VIEW_M * PX); // base px -> canvas px
    const rot = -Math.PI / 2 - phi; // turn the map so the heading points up
    ctx.clearRect(0, 0, W, W);
    ctx.save();
    ctx.beginPath(); ctx.arc(R, R, R - 1, 0, Math.PI * 2); ctx.clip();
    ctx.fillStyle = C.outside; ctx.fillRect(0, 0, W, W);
    ctx.translate(R, R); ctx.rotate(rot); ctx.scale(s, s);
    ctx.translate(-this.bx(X), -this.by(Y));
    ctx.drawImage(this.base, 0, 0);
    ctx.restore();
    // labels stay upright: transform their positions by hand
    const c = Math.cos(rot), sn = Math.sin(rot);
    this.placed = [];
    for (const l of this.labels) {
      const dx = (this.bx(l.x) - this.bx(X)) * s, dy = (this.by(l.y) - this.by(Y)) * s;
      const x = R + dx * c - dy * sn, y = R + dx * sn + dy * c;
      if ((x - R) ** 2 + (y - R) ** 2 < (R - 14 * dpr) ** 2) this.label(ctx, l.text, x, y, (l.big ? 12 : 11) * dpr);
    }
    if (this.overlay) {
      ctx.save();
      ctx.beginPath(); ctx.arc(R, R, R - 1, 0, Math.PI * 2); ctx.clip();
      this.overlay(ctx, (x, z) => {
        const dx = (this.bx(x) - this.bx(X)) * s, dy = (this.by(-z) - this.by(Y)) * s;
        return [R + dx * c - dy * sn, R + dx * sn + dy * c];
      }, s * PX, dpr, false);
      ctx.restore();
    }
    // north marker on the rim. 北 = towards the main gate (campus -Y), as people at the school say it;
    // the surveyed north is ~20 deg off that, but nobody uses it.
    const nAng = -Math.PI / 2 + rot;
    this.label(ctx, '北', R + Math.cos(nAng) * (R - 10 * dpr), R + Math.sin(nAng) * (R - 10 * dpr), 12 * dpr, false);
    this.arrow(ctx, R, R, 0, 9 * dpr);
    ctx.beginPath(); ctx.arc(R, R, R - 1, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(255,255,255,0.8)'; ctx.lineWidth = 2 * dpr; ctx.stroke();
  }

  /** The whole map on another canvas (抓老六: 看照片点地图); gives back the campus place (three.js x, z) under a spot of it, and the other way. */
  sheet(cv: HTMLCanvasElement) {
    const dpr = this.fit(cv), ctx = cv.getContext('2d')!, s = Math.min(cv.width / this.base.width, cv.height / this.base.height);
    const ox = (cv.width - this.base.width * s) / 2, oy = (cv.height - this.base.height * s) / 2;
    const draw = () => {
      ctx.clearRect(0, 0, cv.width, cv.height); ctx.drawImage(this.base, ox, oy, this.base.width * s, this.base.height * s); this.placed = [];
      for (const l of this.labels) this.label(ctx, l.text, ox + this.bx(l.x) * s, oy + this.by(l.y) * s, (l.big ? 14 : 11) * dpr);
    };
    draw();
    return { ctx, dpr, draw, at: (x: number, z: number): [number, number] => [ox + this.bx(x) * s, oy + this.by(-z) * s], from: (px: number, py: number): [number, number] => [this.maxX - (px - ox) / s / PX, -((py - oy) / s / PX + this.minY)] };
  }

  private drawFull(X: number, Y: number, phi: number) {
    if (this.full.clientWidth < 8) return;
    const cv = this.full, dpr = this.fit(cv), ctx = cv.getContext('2d')!;
    const s = Math.min(cv.width / this.base.width, cv.height / this.base.height);
    const ox = (cv.width - this.base.width * s) / 2, oy = (cv.height - this.base.height * s) / 2;
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.drawImage(this.base, ox, oy, this.base.width * s, this.base.height * s);
    this.placed = [];
    for (const l of this.labels) this.label(ctx, l.text, ox + this.bx(l.x) * s, oy + this.by(l.y) * s, (l.big ? 16 : 13) * dpr);
    this.overlay?.(ctx, (x, z) => [ox + this.bx(x) * s, oy + this.by(-z) * s], s * PX, dpr, true);
    this.arrow(ctx, ox + this.bx(X) * s, oy + this.by(Y) * s, phi + Math.PI / 2, 12 * dpr);
    this.label(ctx, '北 ↑', cv.width - 34 * dpr, 24 * dpr, 16 * dpr, false);   // the gate side is up
  }

  toggle(force?: boolean) {
    this.open = force ?? !this.open;
    this.fullWrap.classList.toggle('hidden', !this.open);
  }
}
