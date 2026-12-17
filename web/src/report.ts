import { EVENTS, SPORTS_MAX, fmt, sportsScore, totalScore, type BoardEntry, type Growth, type MeetRecord } from './growth';

/**
 * 成绩单 and 佳贤榜 as pictures (PNG, drawn on a canvas so they look the same everywhere) and the board
 * as a table (CSV). Game records only: every picture says it is not an official school document.
 */

const W = 900, S = 2;                     // drawn at 900 px wide, saved at twice that
const GOLD = '#e3c48f', GREEN = '#7fc4a3', INK = '#f4f1ea', MUTED = '#b9b3a6';
const FONT = '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui, sans-serif';
const DISCLAIMER = '本图为游戏《附中Online》内的成绩记录，非官方文件，与学校无关。';

function canvas(h: number) {
  const c = document.createElement('canvas');
  c.width = W * S; c.height = h * S;
  const x = c.getContext('2d')!;
  x.scale(S, S);
  // background: deep green-grey with a soft light from the top left, a fine frame in gold
  const g = x.createLinearGradient(0, 0, W * 0.6, h);
  g.addColorStop(0, '#24332c'); g.addColorStop(1, '#0f1613');
  x.fillStyle = g; x.fillRect(0, 0, W, h);
  const r = x.createRadialGradient(120, 60, 10, 120, 60, 620);
  r.addColorStop(0, 'rgba(227,196,143,0.10)'); r.addColorStop(1, 'rgba(227,196,143,0)');
  x.fillStyle = r; x.fillRect(0, 0, W, h);
  x.strokeStyle = 'rgba(227,196,143,0.55)'; x.lineWidth = 1.5;
  round(x, 22, 22, W - 44, h - 44, 20); x.stroke();
  x.strokeStyle = 'rgba(227,196,143,0.18)'; x.lineWidth = 1;
  round(x, 30, 30, W - 60, h - 60, 15); x.stroke();
  x.textBaseline = 'alphabetic';
  return { c, x };
}

function round(x: CanvasRenderingContext2D, l: number, t: number, w: number, h: number, r: number) {
  r = Math.min(r, w / 2, h / 2);
  x.beginPath();
  x.moveTo(l + r, t); x.arcTo(l + w, t, l + w, t + h, r); x.arcTo(l + w, t + h, l, t + h, r);
  x.arcTo(l, t + h, l, t, r); x.arcTo(l, t, l + w, t, r); x.closePath();
}

function text(x: CanvasRenderingContext2D, s: string, px: number, py: number, size: number, color: string,
  o: { weight?: number; align?: CanvasTextAlign; max?: number; spacing?: number } = {}) {
  x.font = `${o.weight ?? 400} ${size}px ${FONT}`;
  x.fillStyle = color;
  x.textAlign = o.align ?? 'left';
  if (o.spacing) (x as any).letterSpacing = `${o.spacing}px`;
  let t = s;
  if (o.max) while (t.length > 1 && x.measureText(t).width > o.max) t = t.slice(0, -1);
  if (t !== s) t = t.slice(0, -1) + '…';
  x.fillText(t, px, py);
  if (o.spacing) (x as any).letterSpacing = '0px';
}

function header(x: CanvasRenderingContext2D, title: string, sub: string) {
  text(x, '附中', 64, 104, 42, INK, { weight: 700, spacing: 4 });
  x.font = `700 42px ${FONT}`;
  const w = x.measureText('附中').width + 8;
  text(x, 'Online', 64 + w + 6, 104, 38, GOLD, { weight: 300 });
  text(x, title, W - 64, 102, 30, GOLD, { weight: 600, align: 'right', spacing: 6 });
  text(x, sub, 64, 140, 17, MUTED);
  const g = x.createLinearGradient(64, 0, W - 64, 0);
  g.addColorStop(0, 'rgba(227,196,143,0.75)'); g.addColorStop(1, 'rgba(227,196,143,0.05)');
  x.fillStyle = g; x.fillRect(64, 164, W - 128, 1.5);
}

function footer(x: CanvasRenderingContext2D, h: number, extra?: string) {
  x.fillStyle = 'rgba(255,255,255,0.08)'; x.fillRect(64, h - 104, W - 128, 1);
  if (extra) text(x, extra, W / 2, h - 74, 15, MUTED, { align: 'center' });
  text(x, DISCLAIMER, W / 2, h - (extra ? 50 : 64), 14, 'rgba(185,179,166,0.8)', { align: 'center' });
}

const stamp = (t: number) => {
  const d = new Date(t), p = (v: number) => String(v).padStart(2, '0');
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())}`;
};

/** A bar from green to gold, `f` of it filled. */
function bar(x: CanvasRenderingContext2D, l: number, t: number, w: number, h: number, f: number) {
  x.fillStyle = 'rgba(255,255,255,0.08)'; round(x, l, t, w, h, h / 2); x.fill();
  if (f <= 0) return;
  const g = x.createLinearGradient(l, 0, l + w, 0);
  g.addColorStop(0, GREEN); g.addColorStop(1, GOLD);
  x.fillStyle = g; round(x, l, t, Math.max(h, w * Math.min(1, f)), h, h / 2); x.fill();
}

function eventRows(x: CanvasRenderingContext2D, r: MeetRecord, top: number) {
  EVENTS.forEach((e, i) => {
    const y = top + i * 64;
    x.fillStyle = 'rgba(255,255,255,0.035)'; round(x, 64, y, W - 128, 52, 12); x.fill();
    text(x, e.name, 88, y + 34, 21, INK, { weight: 600 });
    text(x, `${r.scores[e.key][0]} : ${r.scores[e.key][1]}`, 300, y + 34, 19, MUTED, { align: 'center' });
    bar(x, 360, y + 21, 330, 10, r.pts[e.key] / 10);
    text(x, fmt(r.pts[e.key]), W - 128, y + 35, 24, INK, { weight: 700, align: 'right' });
    text(x, '/ 10', W - 88, y + 35, 15, MUTED, { align: 'right' });
  });
}

/** 我的成绩单: the three scores, the best meet, the latest meets. */
export function transcript(g: Growth, name: string, rank: number | null) {
  const recent = g.meets.slice(0, 5);
  const h = 486 + (g.best ? 22 + 3 * 64 : 50) + (recent.length ? 74 + recent.length * 46 : 0) + 150;
  const { c, x } = canvas(h);
  header(x, '成 绩 单', `成长记录 · 生成于 ${stamp(Date.now())}`);
  // who
  text(x, name, 64, 232, 46, INK, { weight: 700, max: 520 });
  text(x, `玩家编号 ${g.pid.slice(0, 8).toUpperCase()}`, 66, 266, 15, MUTED, { spacing: 1 });
  if (rank) {
    const label = `佳贤榜 第 ${rank} 名`;
    x.font = `600 19px ${FONT}`;
    const w = x.measureText(label).width + 36;
    const gr = x.createLinearGradient(W - 64 - w, 0, W - 64, 0);
    gr.addColorStop(0, '#f1d9a6'); gr.addColorStop(1, '#c9a463');
    x.fillStyle = gr; round(x, W - 64 - w, 200, w, 40, 20); x.fill();
    text(x, label, W - 64 - w / 2, 227, 19, '#2a2214', { weight: 700, align: 'center' });
  }
  // the three scores
  const boxes: [string, number, string, boolean][] = [
    ['综合分', totalScore(g), '文化分 + 体育分', true],
    ['文化分', g.culture, '任务系统开发中', false],
    ['体育分', sportsScore(g), `满分 ${SPORTS_MAX} · 运动会最好成绩`, false],
  ];
  const bw = (W - 128 - 2 * 18) / 3;
  boxes.forEach(([label, v, sub, main], i) => {
    const l = 64 + i * (bw + 18), t = 300;
    const gr = x.createLinearGradient(0, t, 0, t + 132);
    gr.addColorStop(0, main ? 'rgba(227,196,143,0.16)' : 'rgba(255,255,255,0.07)');
    gr.addColorStop(1, main ? 'rgba(227,196,143,0.05)' : 'rgba(255,255,255,0.025)');
    x.fillStyle = gr; round(x, l, t, bw, 132, 16); x.fill();
    if (main) { x.strokeStyle = 'rgba(227,196,143,0.45)'; x.lineWidth = 1.2; round(x, l, t, bw, 132, 16); x.stroke(); }
    text(x, label, l + 22, t + 36, 17, MUTED);
    text(x, fmt(v), l + 22, t + 92, 50, main ? GOLD : INK, { weight: 700 });
    text(x, sub, l + 22, t + 118, 14, MUTED, { max: bw - 36 });
  });
  // the best meet
  let y = 486;
  text(x, '运动会 · 最好的一届', 64, y, 21, GOLD, { weight: 600 });
  if (g.best) {
    text(x, `${stamp(g.best.at)} · 体育分 ${fmt(g.best.total)}`, W - 64, y, 16, MUTED, { align: 'right' });
    eventRows(x, g.best, y + 22);
    y += 22 + 3 * 64;
  } else {
    text(x, '还没有参加过运动会', 64, y + 44, 18, MUTED);
    y += 50;
  }
  // the latest meets
  if (recent.length) {
    y += 52;
    text(x, '最近参赛', 64, y, 21, GOLD, { weight: 600 });
    recent.forEach((r, i) => {
      const t = y + 22 + i * 46;
      if (i) { x.fillStyle = 'rgba(255,255,255,0.06)'; x.fillRect(64, t, W - 128, 1); }
      text(x, stamp(r.at), 64, t + 31, 15, MUTED);
      text(x, EVENTS.map((e) => `${e.name} ${fmt(r.pts[e.key])}`).join('  ·  '), 280, t + 31, 16, INK, { max: 440 });
      text(x, fmt(r.total), W - 64, t + 32, 22, r === g.best ? GOLD : INK, { weight: 700, align: 'right' });
    });
  }
  footer(x, h);
  return c;
}

/** 佳贤榜: the top ten by 综合分. */
export function boardPicture(top: BoardEntry[], me: string, online: boolean) {
  const rows = Math.max(1, top.length);
  const h = 320 + rows * 78;
  const { c, x } = canvas(h);
  header(x, '佳 贤 榜', `综合分前十 · ${stamp(Date.now())}`);
  const medal = ['#f1d9a6', '#d9dde2', '#d8a77a'];
  if (!top.length) text(x, '还没有成绩', W / 2, 240, 20, MUTED, { align: 'center' });
  top.forEach((e, i) => {
    const t = 196 + i * 78;
    if (e.pid === me) { x.fillStyle = 'rgba(127,196,163,0.13)'; round(x, 56, t, W - 112, 66, 14); x.fill(); }
    else if (i % 2 === 0) { x.fillStyle = 'rgba(255,255,255,0.03)'; round(x, 56, t, W - 112, 66, 14); x.fill(); }
    const cx = 100, cy = t + 33;
    x.beginPath(); x.arc(cx, cy, 20, 0, Math.PI * 2);
    if (i < 3) { x.fillStyle = medal[i]; x.fill(); }
    else { x.strokeStyle = 'rgba(255,255,255,0.25)'; x.lineWidth = 1.5; x.stroke(); }
    text(x, String(i + 1), cx, cy + 7, 19, i < 3 ? '#2a2214' : INK, { weight: 700, align: 'center' });
    text(x, e.name, 140, t + 32, 24, e.pid === me ? GREEN : INK, { weight: 600, max: 420 });
    text(x, `文化 ${fmt(e.culture)}  ·  体育 ${fmt(e.sports)}`, 140, t + 55, 15, MUTED);
    text(x, fmt(e.total), W - 80, t + 44, 34, i < 3 ? GOLD : INK, { weight: 700, align: 'right' });
  });
  footer(x, h, online ? undefined : '当前为本机成绩：排行榜接入服务器后显示所有玩家');
  return c;
}

/** The board as a table (UTF-8 with a BOM, so Excel reads the Chinese). */
export function boardCsv(top: BoardEntry[]) {
  const q = (v: string) => `"${v.replace(/"/g, '""')}"`;
  const lines = [['名次', '名字', '综合分', '文化分', '体育分', '最好一届运动会'].join(',')];
  top.forEach((e, i) => lines.push([i + 1, q(e.name), fmt(e.total), fmt(e.culture), fmt(e.sports), q(stamp(e.at))].join(',')));
  return new Blob(['﻿' + lines.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
}

/** File names: letters, digits, spaces and . _ - only. */
export const safeName = (s: string) => s.replace(/[^\p{L}\p{N} ._-]/gu, '').trim() || '玩家';
export const today = () => { const d = new Date(); return `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`; };

export function download(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = name;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export function savePng(c: HTMLCanvasElement, name: string) {
  c.toBlob((b) => { if (b) download(b, name); }, 'image/png');
}
