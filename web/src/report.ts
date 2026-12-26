import { CLUBS, clubScore } from './club';
import { BEST_MAX, CLUB_MAX, CULTURE_MAX, DAYS, EVENTS, MEET_MAX, RECENT_MAX, SPORTS_MAX, TOTAL_MAX, clubsScore, cultureScore, fmt, sportsParts, sportsScore, totalScore, type BoardEntry, type Growth } from './growth';
import type { Look } from './profile';
import redPaper from './ui/red.webp';

/**
 * 成绩单 and 佳贤榜 as pictures (PNG, drawn on a canvas so they look the same everywhere) and the board as a table (CSV). They look like the
 * pages of the menu (menu.css): a paper marked in red, an honour roll on red paper. Game records only: every picture says so.
 */

const W = 900, S = 2;                     // drawn at 900 px wide, saved at twice that
const INK = '#23262b', GREY = '#6d6a62', PEN = '#d3241b', GOLD = '#ffd87a', PALE = '#ffe9b8';
const SONG = '"Songti SC", "STSong", "Noto Serif SC", "SimSun", serif', KAI = '"Kaiti SC", "STKaiti", "KaiTi", "FZKai-Z03", serif', SANS = '"PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui, sans-serif';
const HEAD = `"FZ Song", ${SONG}`, HAND = '"FZ Pen", cursive', BRUSH = `"FZ Brush", ${KAI}`;
const DISCLAIMER = '本图为游戏《附中Online》内的成绩记录，非官方文件，与学校无关。';
type X = CanvasRenderingContext2D;

function canvas(h: number): { c: HTMLCanvasElement; x: X } {
  const c = document.createElement('canvas');
  c.width = W * S; c.height = h * S;
  const x = c.getContext('2d')!;
  x.scale(S, S);
  x.textBaseline = 'alphabetic';
  return { c, x };
}
const picture = (src: string) => new Promise<HTMLImageElement | null>((r) => { const i = new Image(); i.onload = () => r(i); i.onerror = () => r(null); i.src = src; });
const fonts = (...l: string[]) => Promise.all(l.map((f) => document.fonts.load(`40px ${f}`, '附中佳贤榜0123').catch(() => [])));

function text(x: X, s: string, px: number, py: number, font: string, color: string, o: { align?: CanvasTextAlign; max?: number; spacing?: number } = {}) {
  x.font = font; x.fillStyle = color; x.textAlign = o.align ?? 'left';
  (x as any).letterSpacing = `${o.spacing ?? 0}px`;
  let t = s;
  if (o.max) while (t.length > 1 && x.measureText(t).width > o.max) t = t.slice(0, -1);
  if (t !== s) t = t.slice(0, -1) + '…';
  x.fillText(t, px + (o.align === 'center' ? (o.spacing ?? 0) / 2 : 0), py);
  (x as any).letterSpacing = '0px';
  return x.measureText(t).width;
}
const rule = (x: X, l: number, t: number, w: number, color = INK, h = 1) => { x.fillStyle = color; x.fillRect(l, t, w, h); };
/** A line as a pen draws it: not quite straight. */
function stroke(x: X, l: number, t: number, w: number, bend: number, wide: number) {
  x.strokeStyle = PEN; x.lineWidth = wide; x.lineCap = 'round';
  x.beginPath(); x.moveTo(l, t); x.quadraticCurveTo(l + w * 0.45, t - bend, l + w, t - 1); x.stroke();
}

const stamp = (t: number) => {
  const d = new Date(t), p = (v: number) => String(v).padStart(2, '0');
  return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())}`;
};

/** 我的成绩单: a paper of 750 points, marked. photo: a picture's address. */
export async function transcript(g: Growth, name: string, rank: number | null, photo: string) {
  const [img] = await Promise.all([picture(photo), fonts('"FZ Song"', '"FZ Pen"')]);
  const recent = g.meets.slice(0, 5), clubs = CLUBS.map((c) => [c.name, c.record()]), L = 118, R = W - 56, w = R - L;
  const h = 860 + clubs.length * 34 + (recent.length ? 62 + recent.length * 38 : 0) + 96;
  const { c, x } = canvas(h);
  // the paper: warm white, a little uneven
  x.fillStyle = '#faf7ef'; x.fillRect(0, 0, W, h);
  for (let i = 0; i < 1400; i++) { x.fillStyle = `rgba(120,100,60,${Math.random() * 0.05})`; x.fillRect(Math.random() * W, Math.random() * h, 1 + Math.random() * 3, 1); }
  // the edge that is folded over
  x.strokeStyle = '#8b8a86'; x.lineWidth = 1.5; x.setLineDash([7, 6]); x.beginPath(); x.moveTo(82, 0); x.lineTo(82, h); x.stroke(); x.setLineDash([]);
  x.save(); x.translate(44, h / 2 + 170); x.rotate(-Math.PI / 2); text(x, '密 封 线 内 不 要 答 题', 0, 0, `400 17px ${SONG}`, GREY, { spacing: 12 }); x.restore();
  text(x, '附中Online 综合素质测评', L, 86, `900 38px ${HEAD}`, INK);
  text(x, `满分 ${TOTAL_MAX} 分　${stamp(Date.now())}`, L, 122, `400 17px ${SONG}`, GREY);
  // who
  if (img) { x.fillStyle = '#fff'; x.fillRect(R - 128, 46, 128, 158); x.drawImage(img, R - 122, 52, 116, 146); x.strokeStyle = 'rgba(0,0,0,0.25)'; x.lineWidth = 1; x.strokeRect(R - 128, 46, 128, 158); }
  text(x, '姓名', L, 180, `400 19px ${SONG}`, INK); text(x, name, L + 56, 180, `400 30px ${KAI}`, INK, { max: 250 }); rule(x, L + 50, 190, 260);
  text(x, `玩家编号 ${g.pid.slice(0, 8).toUpperCase()}`, L + 326, 180, `400 15px ${SONG}`, GREY, { max: 170 });
  // the table of marks
  const cols: [string, number, number][] = [['一 文化', CULTURE_MAX, cultureScore(g)], ['二 体育', SPORTS_MAX, sportsScore(g)], ['三 社团', CLUB_MAX, clubsScore()], ['总分', TOTAL_MAX, totalScore(g)]], T = 232, cw = w / 5;
  x.strokeStyle = INK; x.lineWidth = 1.2;
  for (const [y, k] of [[T, 40], [T + 40, 36], [T + 76, 74]]) for (let i = 0; i < 5; i++) x.strokeRect(L + i * cw, y, cw, k);
  ['题号', '满分', '得分'].forEach((t, i) => text(x, t, L + cw / 2, [T + 27, T + 65, T + 121][i], `400 18px ${SONG}`, INK, { align: 'center' }));
  cols.forEach(([n, m, v], i) => { const cx = L + (i + 1.5) * cw; text(x, n, cx, T + 27, `700 18px ${SONG}`, INK, { align: 'center' }); text(x, String(m), cx, T + 65, `400 18px ${SONG}`, INK, { align: 'center' }); text(x, fmt(v), cx, T + 132, `400 ${i === 3 ? 62 : 50}px ${HAND}`, PEN, { align: 'center' }); });
  stroke(x, L + 4 * cw + 22, T + 142, cw - 44, 3, 2.4);
  if (rank) { x.save(); x.translate(R - 250, 142); x.rotate(-0.1); x.strokeStyle = PEN; x.lineWidth = 3; x.strokeRect(-66, -31, 132, 46); text(x, `佳贤榜第 ${rank} 名`, 0, 0, `700 18px ${KAI}`, PEN, { align: 'center' }); x.restore(); }
  // question by question
  let y = 430;
  const title = (t: string, m: string) => { const k = text(x, t, L, y, `700 22px ${SONG}`, INK); text(x, m, L + k + 12, y, `400 16px ${SONG}`, GREY); y += 36; };
  const line = (t: string, v: number, m: number) => {
    text(x, t, L, y, `400 17px ${SONG}`, INK); text(x, fmt(Math.round(v * 10) / 10), R - 54, y + 3, `400 34px ${HAND}`, PEN, { align: 'right' }); text(x, `/ ${m}`, R, y, `400 16px ${SONG}`, GREY, { align: 'right' });
    rule(x, L, y + 13, w, '#a9a69c'); if (v > 0) stroke(x, L, y + 12, w * Math.min(1, v / m), 1.5, 4); y += 44;
  };
  title('一、文化', `共 ${CULTURE_MAX} 分`); text(x, '校园任务还在开发。', L, y, `400 17px ${SONG}`, GREY); y += 50;
  const sp = sportsParts(g), cl = clubScore();
  title('二、体育', `共 ${SPORTS_MAX} 分`); line(`最好一届运动会${g.best ? `（${fmt(g.best.total)} / ${MEET_MAX}，${stamp(g.best.at).split(' ')[0]}）` : ''}`, sp.best, BEST_MAX); line(`近 ${DAYS} 天参赛积累`, sp.recent, RECENT_MAX); y += 14;
  title('三、社团', `共 ${CLUB_MAX} 分`); line('社团最高记录', cl.best, BEST_MAX); line(`近 ${DAYS} 天社团积累`, cl.recent, RECENT_MAX);
  for (const [n, r] of clubs) { text(x, n, L, y, `700 17px ${SONG}`, INK); text(x, r, L + 96, y, `400 17px ${SONG}`, INK, { max: w - 96 }); y += 34; }
  if (recent.length) {
    y += 24; text(x, '最近几届运动会', L, y, `700 19px ${SONG}`, INK); y += 34;
    for (const r of recent) { text(x, fmt(r.total), L + 44, y + 4, `400 30px ${HAND}`, PEN, { align: 'right' }); text(x, EVENTS.map((e) => `${e.name} ${fmt(r.pts[e.key])}`).join('　'), L + 66, y, `400 16px ${SONG}`, INK, { max: 430 }); text(x, stamp(r.at), R, y, `400 14px ${SONG}`, GREY, { align: 'right' }); y += 38; }
  }
  text(x, DISCLAIMER, L + w / 2, h - 34, `400 14px ${SONG}`, GREY, { align: 'center' });
  return c;
}

/** 佳贤榜: the top ten by 综合分, on red paper. photo: a picture's address for a look. */
export async function boardPicture(top: BoardEntry[], me: string, online: boolean, photo: (l: Look) => string) {
  const [red, ...faces] = await Promise.all([picture(redPaper), ...top.slice(0, 3).map((e) => (e.look ? picture(photo(e.look)) : null)), fonts('"FZ Brush"')]) as (HTMLImageElement | null)[];
  const h = 1290, { c, x } = canvas(h), num = '一二三四五六七八九十';
  x.fillStyle = '#b21c18'; x.fillRect(0, 0, W, h);
  if (red) { const p = x.createPattern(red, 'repeat')!; x.fillStyle = p; x.fillRect(0, 0, W, h); }
  // darker towards the edges, the frame
  const g = x.createRadialGradient(W / 2, h * 0.36, 200, W / 2, h * 0.5, 820); g.addColorStop(0, 'rgba(255,120,60,0.16)'); g.addColorStop(1, 'rgba(60,0,0,0.42)'); x.fillStyle = g; x.fillRect(0, 0, W, h);
  x.strokeStyle = '#e9bd62'; x.lineWidth = 5; x.strokeRect(26, 26, W - 52, h - 52); x.lineWidth = 1.5; x.strokeRect(37, 37, W - 74, h - 74);
  for (const [a, b, u, v] of [[37, 37, 1, 1], [W - 37, 37, -1, 1], [37, h - 37, 1, -1], [W - 37, h - 37, -1, -1]]) {   // (a meander in the corners)
    x.beginPath(); x.moveTo(a, b + 54 * v); x.lineTo(a + 40 * u, b + 54 * v); x.lineTo(a + 40 * u, b + 16 * v); x.lineTo(a + 16 * u, b + 16 * v); x.lineTo(a + 16 * u, b + 38 * v); x.lineTo(a + 28 * u, b + 38 * v); x.lineTo(a + 28 * u, b + 28 * v); x.moveTo(a + 40 * u, b + 27 * v); x.lineTo(a + 54 * u, b + 27 * v); x.lineTo(a + 54 * u, b); x.lineWidth = 3; x.stroke();
  }
  x.shadowColor = 'rgba(70,0,0,0.7)'; x.shadowOffsetY = 6; x.shadowBlur = 5;
  text(x, '佳贤榜', W / 2, 186, `400 138px ${BRUSH}`, GOLD, { align: 'center', spacing: 40 });
  x.shadowColor = 'transparent'; x.shadowOffsetY = x.shadowBlur = 0;
  text(x, `附中Online　综合分前十　满分 ${TOTAL_MAX}`, W / 2, 232, `400 21px ${KAI}`, PALE, { align: 'center', spacing: 2 });
  // the first three with their photos
  for (const [i, cx, t, pw] of [[1, 190, 326, 158], [2, W - 190, 326, 158], [0, W / 2, 270, 200]]) {
    const e = top[i], ph = pw * 1.25, l = cx - pw / 2;
    x.fillStyle = '#ffe3a0'; x.fillRect(l - 9, t - 9, pw + 18, ph + 18); x.fillStyle = '#8f1511'; x.fillRect(l, t, pw, ph);
    if (e && faces[i]) x.drawImage(faces[i]!, l, t, pw, ph); else text(x, '虚位以待', cx, t + ph / 2 + 8, `400 ${pw * 0.15}px ${BRUSH}`, 'rgba(255,216,122,0.6)', { align: 'center' });
    x.beginPath(); x.arc(cx, t + ph + 10, 25, 0, 7); x.fillStyle = GOLD; x.fill(); text(x, num[i], cx, t + ph + 21, `400 32px ${BRUSH}`, '#8d140e', { align: 'center' });
    if (!e) continue;
    text(x, e.name, cx, t + ph + 72, `700 ${i ? 27 : 34}px ${KAI}`, e.pid === me ? '#fff' : PALE, { align: 'center', max: 250 }); text(x, fmt(e.total), cx, t + ph + (i ? 124 : 134), `400 ${i ? 50 : 66}px ${BRUSH}`, GOLD, { align: 'center' });
    text(x, `文化 ${fmt(e.culture)}　体育 ${fmt(e.sports)}　社团 ${fmt(e.club)}`, cx, t + ph + (i ? 150 : 162), `400 15px ${KAI}`, PALE, { align: 'center' });
  }
  for (let i = 3; i < 10; i++) {
    const e = top[i], y = 764 + (i - 3) * 60, l = 84, r = W - 84;
    rule(x, l, y + 18, r - l, 'rgba(233,189,98,0.45)');
    text(x, num[i], l + 20, y + 2, `400 32px ${BRUSH}`, GOLD, { align: 'center' });
    if (!e) { text(x, '虚位以待', l + 66, y, `400 23px ${BRUSH}`, 'rgba(255,233,184,0.45)'); continue; }
    text(x, e.name, l + 66, y, `700 26px ${KAI}`, e.pid === me ? '#fff' : PALE, { max: 230 }); text(x, `文化 ${fmt(e.culture)}　体育 ${fmt(e.sports)}　社团 ${fmt(e.club)}`, 390, y - 1, `400 17px ${KAI}`, PALE); text(x, fmt(e.total), r, y + 3, `400 38px ${BRUSH}`, GOLD, { align: 'right' });
  }
  text(x, `${stamp(Date.now())}${online ? '' : '　当前为本机成绩，服务器开通后显示所有玩家'}`, W / 2, h - 82, `400 16px ${KAI}`, PALE, { align: 'center' });
  text(x, DISCLAIMER, W / 2, h - 56, `400 14px ${KAI}`, 'rgba(255,233,184,0.75)', { align: 'center' });
  return c;
}

/** The board as a table (UTF-8 with a BOM, so Excel reads the Chinese). */
export function boardCsv(top: BoardEntry[]) {
  const q = (v: string) => `"${v.replace(/"/g, '""')}"`;
  const lines = [['名次', '名字', '综合分（750）', '文化分（150）', '体育分（300）', '社团分（300）', '更新时间'].join(',')];
  top.forEach((e, i) => lines.push([i + 1, q(e.name), fmt(e.total), fmt(e.culture), fmt(e.sports), fmt(e.club), q(stamp(e.at))].join(',')));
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
