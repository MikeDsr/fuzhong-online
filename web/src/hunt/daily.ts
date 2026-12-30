import * as THREE from 'three';
import type { Game, Script } from './hunt';
import { pick, rnd, type Actor } from './people';
import { today } from './save';
import { SPOTS, view, type Spot } from './spots';
import { statueRound } from './levels/statue';
import { wave, type TagState } from './levels/rabbit';
import { DAILY_OUT } from './words';

/** 每日课间十分钟: five photos to find on the map (60 points) and two small games (20 each), the same for everybody on the same day. */
const seeded = (s: string) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return (h >>> 0) / 4294967296; }; };
type Mini = { id: string; name: string; how: string; run: (g: Game) => Script<number> };      // 0..1
const MINIS: Mini[] = [
  { id: 'statue', name: '木头人', how: '一轮定胜负，越快认出来分越高', run: function* (g) {
    const w = { n: 0 }; g.crowd(false); yield* g.black(() => { g.people.clear(); g.put(49.12, -72.5, 0, Math.PI); }); g.sfx.music('sneak', 0.4); g.ui.goal('他在人群里', g.ctx.touch ? '点“哨子”，看谁最后停下来' : '按 <kbd>F</kbd> 吹哨，看谁最后停下来');
    const t0 = g.t, a = yield* statueRound(g, { n: 32, late: 0.5, time: 60, decoy: 1 }, w); return a ? Math.max(0.3, 1.1 - (g.t - t0) / 65 - w.n * 0.15) : 0; } },
  { id: 'tag', name: '越抓越多', how: '四十秒，看你能带走多少人', run: function* (g) {
    const S: TagState = { free: [], help: [] }; g.crowd(false); g.solids = false; yield* g.black(() => { g.people.clear(); g.put(-47, -100, 0, 0); }); g.sfx.music('tag', 0.42); g.ui.goal('碰到谁，谁就来帮你', '连着抓能加时间');
    const r = yield* wave(g, S, 16, 6.2, 40, '抓到'); return Math.min(1, (16 - r.left) / 16 * 0.8 + (r.left ? 0 : 0.1 + r.time / 60)); } },
  { id: 'chairs', name: '抢圈', how: '音乐一停，马上站到亮着的圈里', run: chairs },
];

function* chairs(g: Game): Script<number> {
  const cx = 49, cz = -52, geo = new THREE.RingGeometry(0.5, 0.72, 32).rotateX(-Math.PI / 2), mat = new THREE.MeshBasicMaterial({ color: 0xffd23f, transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false });
  const rings = new THREE.InstancedMesh(geo, mat, 14), m = new THREE.Matrix4(); rings.frustumCulled = false; rings.renderOrder = 2; g.ctx.scene.add(rings);
  g.crowd(false); g.solids = false;
  yield* g.black(() => { g.people.clear(); g.put(cx, cz - 6, 0, Math.PI); });
  const L: Actor[] = []; for (let i = 0; i < 11; i++) { const a = g.people.add(0, 0, 0); g.moves.put(a, cx + Math.sin(i) * 6, 0, cz + Math.cos(i) * 6); L.push(a); }
  let win = 0;
  try {
    for (let r = 0; r < 4; r++) {
      const n = [8, 5, 3, 1][r], spots: { x: number; z: number; by: Actor | 'me' | null }[] = [];
      while (L.length > n + 1) { const a = L.pop()!; a.tag = 'out'; a.pose = 'cheer'; a.gx = cx + 11 * Math.sin(L.length); a.gz = cz + 11 * Math.cos(L.length); }
      rings.count = 0;
      g.ui.goal('绕着圈走，音乐一停就抢圈', `第 ${r + 1} / 4 轮，只有 ${n} 个圈`); g.sfx.music('campus'); g.sfx.music('tag', 0.45);
      const dur = rnd(4, 9);
      for (let t = 0; t < dur; t += g.dt) { L.forEach((a, i) => { const w = g.t * 0.32 + i / L.length * 6.283; const dx = cx + Math.sin(w) * 6.2 - a.x, dz = cz + Math.cos(w) * 6.2 - a.z; g.moves.step(a, g.dt, dx, dz, Math.min(3, Math.hypot(dx, dz) * 2)); a.pose = 'stand'; }); idle(g); if (Math.hypot(g.pos.x - cx, g.pos.z - cz) < 3.6) { g.ui.big('别站在中间等', 's', 500); g.pos.x += (g.pos.x - cx || 1) * g.dt * 2; g.pos.z += (g.pos.z - cz || 1) * g.dt * 2; } yield; }
      g.sfx.music('none'); g.sfx.play('whistle', 0.7); g.ui.big('停！', 'y', 700);
      for (let i = 0; i < n; i++) { const w = rnd(0, 6.283), q = n === 1 ? 0 : rnd(0.8, 3.4); let x = cx + Math.sin(w + i) * q, z = cz + Math.cos(w + i) * q; for (let k = 0; k < 12 && spots.some((s) => Math.hypot(s.x - x, s.z - z) < 1.5); k++) { x = cx + rnd(-3.6, 3.6); z = cz + rnd(-3.6, 3.6); } spots.push({ x, z, by: null }); rings.setMatrixAt(i, m.makeTranslation(x, 0.05, z)); }
      rings.count = n; rings.instanceMatrix.needsUpdate = true;
      for (const a of L) a.t = rnd(0.35, 1.0) - r * 0.06;
      let me = -1;
      for (let t = 0; t < 7 && me < 0 && spots.some((s) => !s.by); t += g.dt) {
        for (const a of L) {
          if (a.mate) continue; a.t -= g.dt; if (a.t > 0) { g.moves.stop(a, g.dt); continue; }
          let b = null as (typeof spots)[number] | null, bd = 99; for (const s of spots) { if (s.by) continue; const d = Math.hypot(s.x - a.x, s.z - a.z); if (d < bd) { bd = d; b = s; } }
          if (!b) { g.moves.stop(a, g.dt); continue; } if (bd < 0.4) { b.by = a; a.mate = a; a.pose = 'cheer'; g.moves.stop(a, g.dt); } else g.moves.step(a, g.dt, b.x - a.x, b.z - a.z, 4.6 + r * 0.25);
        }
        spots.forEach((s, i) => { if (!s.by && Math.hypot(s.x - g.pos.x, s.z - g.pos.z) < 0.62) { s.by = 'me'; me = i; } });
        g.moves.apart(L, g.dt); idle(g); g.ui.num2(`<small>空圈</small> <em>${spots.filter((s) => !s.by).length}</em>`);
        yield;
      }
      for (const a of L) a.mate = null;
      g.ui.num2(null);
      if (me < 0) { g.sfx.play('wrong', 0.7); g.ui.big('没抢到', 'r', 1300); yield* g.wait(1.4); break; }
      win++; g.sfx.play('coin', 0.8); g.ui.big('站住了！', 'g', 900); yield* g.wait(1.1);
    }
  } finally { rings.removeFromParent(); rings.dispose(); geo.dispose(); mat.dispose(); }
  return win / 4;
}
const idle = (g: Game) => { for (const a of g.people.list) if (a.tag === 'out') { const dx = a.gx - a.x, dz = a.gz - a.z, d = Math.hypot(dx, dz); g.moves.step(a, g.dt, dx, dz, d > 0.5 ? 3 : 0); if (d <= 0.5) a.turn = Math.atan2(a.x - 49, a.z + 52); } };

/** One photo: where is it? A click on the map answers. 0..12. */
function* guess(g: Game, s: Spot, i: number, sum: number): Script<number> {
  const pic = g.picture(view(s, 1.15), 720, 480), ui = g.ui, T = g.ctx.touch;
  ui.ask(`<div class="h-geo"><div class="h-gp"></div><div class="h-gm"><canvas></canvas></div><header><b>第 ${i + 1} / 5 张</b><span>这是在哪儿拍的？在地图上${T ? '点一下' : '点一下鼠标'}</span><em>15</em><u>${sum} 分</u></header></div>`, 'h-g0');
  const el = ui.cardEl, map = el.querySelector('.h-gm canvas') as HTMLCanvasElement; el.querySelector('.h-gp')!.append(pic);
  const M = g.ctx.minimap.sheet(map); let at: [number, number] | null = null;
  const f = (e: PointerEvent) => { if (at) return; const r = map.getBoundingClientRect(); if (r.width < 2 || g.isPaused) return; at = M.from((e.clientX - r.left) * map.width / r.width, (e.clientY - r.top) * map.height / r.height); };
  map.addEventListener('pointerdown', f); g.ctx.mouse(true); g.hold = true; g.sfx.play('shutter', 0.5);
  let left = 15;
  while (!at && left > 0) { left -= g.raw; const n = Math.ceil(left); const e = el.querySelector('em')!; if (e.textContent !== String(n)) { e.textContent = String(Math.max(0, n)); if (n <= 5) g.sfx.play('tick', 0.7); } yield; }
  const d = at ? Math.min(Math.hypot(at[0] - s.x, at[1] + s.y), Math.hypot(at[0] - s.at[0], at[1] + s.at[1])) : 999, pts = Math.round(12 * Math.max(0, Math.min(1, 1 - (d - 14) / 95)));
  const x = M.ctx, k = M.dpr, dot = (p: [number, number], c: string, r: number) => { x.beginPath(); x.arc(p[0], p[1], r * k, 0, 7); x.fillStyle = c; x.fill(); x.lineWidth = 2.5 * k; x.strokeStyle = '#fff'; x.stroke(); };
  const B = M.at(s.x, -s.y); if (at) { const A = M.at(at[0], at[1]); x.beginPath(); x.moveTo(...A); x.lineTo(...B); x.setLineDash([7 * k, 5 * k]); x.lineWidth = 3 * k; x.strokeStyle = '#e4572e'; x.stroke(); x.setLineDash([]); dot(A, '#4a74c9', 7); } dot(B, '#e4572e', 9);
  el.querySelector('span')!.innerHTML = `<b>${s.name}</b>　${at ? `差 ${Math.round(d)} 米` : '时间到'}　+${pts}`; g.sfx.play(pts >= 9 ? 'coin' : pts ? 'pop' : 'wrong', 0.7);
  yield* g.wait(2.1);
  return pts;
}

export function* daily(g: Game): Script<null> {
  const day = today(), R = seeded('fz' + day), s = g.save, by = new Map<string, Spot[]>();
  for (const q of SPOTS) if (q.id !== 'fi1') by.set(q.name, [...(by.get(q.name) ?? []), q]);
  const names = [...by.keys()].map((k) => [R(), k] as const).sort((a, b) => a[0] - b[0]).slice(0, 5), five = names.map(([, k]) => { const l = by.get(k)!; return l[Math.floor(R() * l.length)]; });
  const two = MINIS.map((m) => [R(), m] as const).sort((a, b) => a[0] - b[0]).slice(0, 2).map((q) => q[1]);
  yield* g.title({ no: day, name: '课间十分钟', sub: '今天的题，全校都一样。', how: ['五张照片，在地图上点出是在哪儿拍的，每张 12 分', ...two.map((m) => `${m.name}：${m.how}，20 分`)], photo: g.picture(view(five[0], 0.5), 480, 420), go: g.ctx.touch ? '开始' : '开始（E）' });
  g.loading = true; g.ui.sub('里面还在布置，请稍等一下'); yield* g.over(g.ctx.insides); g.loading = false; g.ui.sub('');
  g.sfx.music('campus', 0.3);
  let sum = 0; const lines: [string, string][] = [];
  try { for (let i = 0; i < 5; i++) sum += yield* guess(g, five[i], i, sum); } finally { g.ui.title(null); g.ctx.mouse(false); g.hold = false; }
  lines.push(['看照片点地图', `${sum} / 60`]);
  for (const m of two) { g.ui.big(m.name, 'y', 1400, m.how); yield* g.wait(1.2); const v = yield* m.run(g), p = Math.round(20 * Math.max(0, Math.min(1, v))); lines.push([m.name, `${p} / 20`]); sum += p; g.people.clear(); g.ui.clean(); g.canWhistle = false; }
  const pts = 1 + Math.min(4, Math.floor(sum / 22)), was = s.daily.list.find((d) => d.day === day), best = sum > s.daily.best;
  if (was) was.pts = Math.max(was.pts, pts); else s.daily.list.unshift({ day, pts }); s.daily.list.length = Math.min(20, s.daily.list.length); s.daily.best = Math.max(s.daily.best, sum); g.store();
  if (sum >= 60) g.ui.confetti(); g.sfx.music('win', 0.35);
  g.ui.result({ name: `${sum} 分`, stars: sum >= 85 ? 3 : sum >= 60 ? 2 : sum >= 35 ? 1 : 0, lines, note: DAILY_OUT[Math.min(4, Math.floor(sum / 21))], gain: best ? `新的最高记录，文化分最高记录一栏 ${Math.round(sum * 0.45 * 10) / 10} / 45` : `最高记录 ${s.daily.best} 分`, go: g.ctx.touch ? '回校园' : '回校园（E）', photo: g.picture(view(pick(five)), 560, 620) });
  g.ui.cardEl.querySelector('.h-stamp')!.textContent = '下课'; g.ui.cardEl.querySelector('small')!.textContent = '课间十分钟';
  yield* g.press(); g.ui.title(null);
  return null;
}
