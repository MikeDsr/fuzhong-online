import * as THREE from 'three';
import type { Game, Outcome, Script } from '../hunt';
import { caught } from '../chase';
import { randomLook, rnd, wrap, type Actor } from '../people';
import { TEXT } from '../words';

/** 第九节晚自习: the corridor of the 4th floor, again and again. Something is wrong: back. All as it was: on. Eight right ones in a row. */
const H = 12.3, Y = 102.4, A = 21, B = 80, S = -104.21, N = -100.65;               // the corridor along x (Blender), its walls (three.js z)
interface Set9 { reader: Actor; two: [Actor, Actor]; duty: Actor; teacher: Actor; all: Actor[]; pass: number; dir: number }
type Odd = { id: string; say: string; go: (g: Game, s: Set9, t: number, dt: number) => void; start?: (g: Game, s: Set9) => void; end?: (g: Game, s: Set9) => void };
const face = (a: Actor, x: number, z: number) => { a.turn = Math.atan2(a.x - x, a.z - z); };
const place = (a: Actor, x: number, z: number, yaw: number) => { a.x = x; a.z = z; a.y = H; a.k = -1; a.yaw = a.turn = yaw; a.on = true; a.scale = 1; a.roll = 0; a.held = false; a.look2 = null; a.speed = 0; a.seen = false; a.pose = 'stand'; };

export const ODD: Odd[] = [
  { id: 'wall', say: '看书的同学，脸贴着墙', start: (_g, s) => { s.reader.z = S + 0.3; s.reader.turn = s.reader.yaw = 0; s.reader.pose = 'stare'; }, go: () => {} },
  { id: 'stare', say: '所有人都在盯着你', go: (g, s) => { for (const a of s.all) { a.look2 = g.pos; if (a !== s.teacher) face(a, g.pos.x, g.pos.z); a.pose = 'stare'; } } },
  { id: 'giant', say: '值日生有两米五', start: (_g, s) => { s.duty.scale = 1.42; }, go: () => {} },
  { id: 'tiny', say: '老师只有一米高', start: (_g, s) => { s.teacher.scale = 0.55; }, go: () => {} },
  { id: 'back', say: '老师在倒着走', go: (_g, s) => { s.teacher.turn = s.dir > 0 ? Math.PI / 2 : -Math.PI / 2; } },
  { id: 'roof', say: '有个人站在天花板上', start: (_g, s) => { s.duty.y = H + 2.98; s.duty.roll = Math.PI; s.duty.x = 57; s.duty.z = -Y; }, go: (g, s) => { s.duty.turn = Math.atan2(g.pos.x - s.duty.x, s.duty.z - g.pos.z); }, end: (_g, s) => { s.duty.roll = 0; s.duty.y = H; } },
  { id: 'line', say: '走廊正中间排着一队人', start: (g) => { for (let i = 0; i < 7; i++) { const a = g.people.add(0, 0, 0, { gender: 'f', hair: 'long', hairColor: 'black' }); place(a, 56 + i * 0.95, -Y + 0.75, -Math.PI / 2); a.pose = 'stare'; a.tag = 'odd'; } }, go: () => {} },
  { id: 'door', say: '有一扇门开着，里面站着人', start: (g) => { const d = door(g, 39.1); if (d) d.target = 1; const a = g.people.add(0, 0, 0, { gender: 'm', hair: 'short', hairColor: 'black' }); place(a, 39.1, S - 0.75, Math.PI); a.pose = 'stare'; a.tag = 'odd'; }, go: (g) => { for (const a of g.people.list) if (a.tag === 'odd') a.look2 = g.pos; } },
  { id: 'doors', say: '所有教室的门都开了', start: (g) => { for (const d of doors(g)) d.target = 1; }, go: () => {} },
  { id: 'none', say: '一个人都没有', start: (_g, s) => { for (const a of s.all) a.on = false; }, go: () => {} },
  { id: 'tail', say: '有人一直跟在你身后', start: (g, s) => { const a = g.people.add(0, 0, 0, { gender: 'f', hair: 'long', hairColor: 'black' }); place(a, A - 2.5, -Y, -Math.PI / 2); a.tag = 'odd'; a.t = 0; s.pass = 0; }, go: (g, _s, t, dt) => { for (const a of g.people.list) if (a.tag === 'odd') { const d = Math.hypot(a.x - g.pos.x, a.z - g.pos.z), seen = Math.abs(wrap(Math.atan2(g.pos.x - a.x, g.pos.z - a.z) - g.player.yaw)) < 0.95; if (t > 2.5 && !seen && d > 1.5) { const v = d > 5 ? 7 : 3.4; a.x += (g.pos.x - a.x) / d * v * dt; a.z += (g.pos.z - a.z) / d * v * dt; a.speed = v; } else a.speed = 0; if (seen) { a.pose = 'stare'; a.held = true; } else { a.held = false; a.pose = 'stand'; } if (!a.held) face(a, g.pos.x, g.pos.z); } } },
  { id: 'steps', say: '身后有脚步声，却没有人', go: (g, _s, t) => { if (t > 2 && t % 0.42 < g.dt) g.sfx.at('step', g.pos.x + Math.sin(g.player.yaw) * 2.6, g.pos.y, g.pos.z + Math.cos(g.player.yaw) * 2.6, 1.6, 20, 0.8); } },
  { id: 'piano', say: '四楼不应该有钢琴声', go: (g, _s, t) => { if (t > 1.5 && t % 1.9 < g.dt) g.sfx.at('key', 60, H + 1, -Y, 1, 70, [1, 0.89, 1.19, 0.75][Math.floor(t / 1.9) % 4]); } },
  { id: 'red', say: '灯光变红了', go: (g, _s, t) => { if (t > 1) g.ui.dim(Math.min(0.42, (t - 1) * 0.14), '120,8,4'); }, end: (g) => g.ui.dim(DARK) },
  { id: 'air', say: '有人坐在空气上', start: (_g, s) => { s.two[0].pose = 'sit'; s.two[0].y = H + 0.02; }, go: () => {} },
  { id: 'spin', say: '有个人的头一直在转', go: (_g, s, t) => { s.duty.head = (t * 5) % 6.283; s.duty.look2 = null; s.duty.pose = 'stare'; } },
  { id: 'rush', say: '老师朝你跑过来了', go: (g, s, t) => { if (t > 0.5 && Math.abs(s.teacher.x - g.pos.x) > 0.9) s.pass = 5.4; else s.pass = 0; } },
  { id: 'poster', say: '寻人启事上是你的照片', start: (g) => paint(g, 'you'), go: () => {}, end: (g) => paint(g, '') },
  { id: 'number', say: '倒计时变成了 0 天', start: (g) => paint(g, 'zero'), go: () => {}, end: (g) => paint(g, '') },
  { id: 'flip', say: '墙上的字全都倒过来了', start: (g) => paint(g, 'flip'), go: () => {}, end: (g) => paint(g, '') },
  { id: 'freeze', say: '所有人都定住了', go: (_g, s, t) => { if (t > 0.6) for (const a of s.all) a.held = true; s.pass = 0; }, end: (_g, s) => { for (const a of s.all) a.held = false; } },
  { id: 'you', say: '前面那个背影，是你自己', start: (g) => { const a = g.people.add(0, 0, 0, { ...g.skills.look }); place(a, 66, -Y, -Math.PI / 2); a.tag = 'odd'; a.pose = 'stare'; }, go: (g) => { for (const a of g.people.list) if (a.tag === 'odd') { const d = Math.abs(a.x - g.pos.x); a.turn = g.player.heading; if (d < 9 && a.x < 78) { a.x += Math.min(7, 9 - d + 2) * g.dt; a.speed = 4; } else a.speed = 0; } } },
];
const DARK = 0.34;
let list: ReturnType<Game['ctx']['world']['doors']['slice']> = [];
const doors = (g: Game) => list.length ? list : (list = g.ctx.world.doors.filter((d) => Math.abs(d.center.y - H - 1.1) < 0.6 && d.label === '教室门' && d.center.x > 20 && d.center.x < 83 && -d.center.z > 100 && -d.center.z < 105));
const door = (g: Game, x: number) => doors(g).find((d) => Math.abs(d.center.x - x) < 0.5 && -d.center.z > 103);

// ---- what hangs on the walls
interface Board { m: THREE.Mesh; c: HTMLCanvasElement; tex: THREE.CanvasTexture; kind: string; is?: string }
let boards: Board[] = [], face0: HTMLImageElement | null = null, tally = 0;
function draw(b: Board, how: string) {
  const is = b.kind === 'sign' ? how + tally : how === 'flip' || (how === 'zero' && b.kind === 'days') || (how === 'you' && b.kind === 'who') ? how : '';
  if (is === b.is) return;                               // (six pictures sent to the graphics card at every turn were a jolt)
  b.is = is;
  const x = b.c.getContext('2d')!, W = b.c.width, h = b.c.height;
  x.setTransform(1, 0, 0, 1, 0, 0);
  if (how === 'flip') x.setTransform(-1, 0, 0, -1, W, h);
  x.fillStyle = b.kind === 'sign' ? '#1d3a2c' : '#f6f0df'; x.fillRect(0, 0, W, h); x.strokeStyle = b.kind === 'sign' ? '#c8b06a' : '#b23a2a'; x.lineWidth = 10; x.strokeRect(9, 9, W - 18, h - 18);
  x.textAlign = 'center'; x.textBaseline = 'middle';
  const T = (t: string, y: number, s: number, c: string, f = '"FZ Hunt", sans-serif') => { x.fillStyle = c; x.font = `${s}px ${f}`; x.fillText(t, W / 2, y); };
  if (b.kind === 'sign') { T('第九节晚自习', h * 0.3, 54, '#ffe9a8'); T(`连对 ${tally} / 8`, h * 0.68, 66, '#fff'); }
  else if (b.kind === 'days') { T('距离高考还有', h * 0.22, 40, '#7a2a1e'); T(how === 'zero' ? '0' : '100', h * 0.53, 150, '#c8321f', 'Georgia, serif'); T('天', h * 0.84, 46, '#7a2a1e'); }
  else if (b.kind === 'who') { if (how === 'you') { T('寻人启事', h * 0.13, 54, '#c8321f'); if (face0?.complete) x.drawImage(face0, W * 0.24, h * 0.22, W * 0.52, h * 0.5); T('走失于第九节晚自习', h * 0.81, 30, '#333'); T('见到请不要出声', h * 0.91, 30, '#333'); } else { T('光荣榜', h * 0.15, 60, '#c8321f'); for (let i = 0; i < 6; i++) { x.fillStyle = '#d9cfb4'; x.fillRect(W * (0.14 + (i % 3) * 0.26), h * (0.29 + Math.floor(i / 3) * 0.31), W * 0.2, h * 0.24); } T('静以修身　俭以养德', h * 0.92, 26, '#7a2a1e'); } }
  else { T('入室即静', h * 0.36, 64, '#26384a'); T('入座即学', h * 0.66, 64, '#26384a'); }
  b.tex.needsUpdate = true;
}
function paint(_g: Game, how: string) { for (const b of boards) draw(b, how); }
function hang(g: Game) {
  const mk = (kind: string, x: number, w: number, h: number, y: number, north = false) => {
    const c = document.createElement('canvas'); c.width = 384; c.height = Math.round(384 * h / w); const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, color: 0xd8d8d8 }));
    m.position.set(x, H + y, north ? N - 0.03 : S + 0.03); m.rotation.y = north ? Math.PI : 0; g.ctx.scene.add(m); boards.push({ m, c, tex, kind });
  };
  mk('sign', 27, 1.9, 1.1, 1.75); mk('days', 35.7, 1.1, 1.35, 1.75); mk('who', 61.4, 1.5, 1.7, 1.7, true); mk('rule', 62.5, 1.7, 1.1, 1.75); mk('days', 71.1, 1.1, 1.35, 1.75); mk('sign', 79.3, 1.9, 1.1, 1.75);
}
function unhang() { for (const b of boards) { b.m.removeFromParent(); b.m.geometry.dispose(); (b.m.material as THREE.Material).dispose(); b.tex.dispose(); } boards = []; list = []; }

export function* class9(g: Game): Script<Outcome> {
  const P = g.people; let wrong = 0, all = 0; tally = g.from ? 4 : 0;
  g.crowd(false); g.allowDoor = false;
  face0 = new Image(); face0.src = g.ctx.photo();
  const was = doors(g).map((d) => d.target);
  hang(g);
  try {
    const mk = (l = randomLook(), staff?: { top: number; legs: number }) => P.add(0, H, 0, l, staff);
    const s: Set9 = { reader: mk({ gender: 'f', hair: 'pony', hairColor: 'black' }), two: [mk({ gender: 'm', hair: 'short', hairColor: 'black' }), mk({ gender: 'f', hair: 'bob', hairColor: 'darkbrown' })], duty: mk({ gender: 'm', hair: 'side', hairColor: 'black' }), teacher: mk({ gender: 'm', hair: 'buzz', hairColor: 'black' }, { top: 0x4a5568, legs: 0x23272e }), all: [], pass: 1.2, dir: -1 };
    s.all = [s.reader, ...s.two, s.duty, s.teacher];
    const lay = () => {
      for (let i = P.list.length - 1; i >= 0; i--) if (P.list[i].tag === 'odd') P.remove(P.list[i]);
      for (const d of doors(g)) d.target = 0;
      place(s.reader, 32, S + 0.5, Math.PI); s.reader.pose = 'phone';
      place(s.two[0], 46, -Y - 0.9, -Math.PI / 2); place(s.two[1], 47.1, -Y - 0.9, Math.PI / 2); s.two[0].pose = s.two[1].pose = 'chat'; s.two[0].talk = true; s.two[1].talk = false;
      place(s.duty, 64, N - 0.55, 0); s.duty.pose = 'guard';
      place(s.teacher, 74, -Y + 0.95, Math.PI / 2); s.pass = 1.25; s.dir = -1;
      g.ui.dim(DARK); paint(g, '');
    };
    lay();
    yield* g.black(() => { g.put(A, -Y, H, -Math.PI / 2); g.player.pitch = -0.04; });
    g.ui.edge('dark', 0.45); g.sfx.music('mole', 0.32);
    g.ui.goal('第九节晚自习', '不对劲就掉头往回走，一切正常就走到底');
    yield* g.talk([['学霸', '先看清楚，正常的走廊长什么样。', 2.6]]);
    let odd: Odd | null = null, first = tally === 0, bag = [...ODD].sort(() => Math.random() - 0.5), dry = 0, t = 0, went = false;
    while (tally < 8) {
      const dt = g.dt; t += dt; all += dt;
      const x = g.pos.x;
      // the usual life of the corridor
      const T = s.teacher; if (!T.held && T.on) { T.x += s.dir * s.pass * dt; T.speed = s.pass; if (odd?.id !== 'back') T.turn = s.dir > 0 ? -Math.PI / 2 : Math.PI / 2; if (T.x < 25) s.dir = 1; if (T.x > 77) s.dir = -1; if (odd?.id !== 'rush') { const near = Math.abs(T.x - x) < 1.4 && Math.abs(T.z - g.pos.z) < 0.7; s.pass = near ? 0 : 1.25; } }
      s.two[0].t -= dt; if (s.two[0].t < 0) { s.two[0].t = rnd(2, 4); s.two[0].talk = !s.two[0].talk; s.two[1].talk = !s.two[0].talk; }
      odd?.go(g, s, t, dt);
      if (x > A + 5) went = true;
      g.ui.num2(`<small>连对</small> <em>${tally}</em><small>/ 8</small>`);
      const on = x > B, back = (went || t > 0.8) && x < A - 1.5;      // (also straight away: some of it one sees from the start)
      if (on || back) {
        const right = odd ? back : on, was9 = odd;
        g.sfx.play('low', 0.7); g.ui.fade(true, 110); yield* g.wait(0.16);
        odd?.end?.(g, s);
        if (right) { tally++; g.sfx.play('coin', 0.5); g.ui.big(`${tally} / 8`, 's g', 900, was9 ? `没错：${was9.say}` : tally === 1 ? '对，刚才就是正常的样子' : '这次一切正常'); if (tally === 4) { g.from = 1; g.ui.msg('sys', '已经走对四次，走错从这里重来', undefined, true); } }
        else { wrong++; tally = tally >= 4 ? 4 : 0; g.sfx.play('wrong', 0.6); g.sfx.play('heart', 0.8); g.quake(0.08); g.ui.big('走错了', 's r', 1700, was9 ? `刚才${was9.say}` : '刚才其实一切正常'); }
        lay(); g.put(A, -Y, H, -Math.PI / 2); g.player.pitch = -0.04;
        first = false; went = false; t = 0;
        // about three in five are odd, never the same twice until all were there, never more than two of a kind in a row
        const p = dry >= 2 ? 1 : dry <= -2 ? 0 : 0.62;
        if (tally < 8 && Math.random() < p) { if (!bag.length) bag = [...ODD].sort(() => Math.random() - 0.5); odd = bag.pop()!; dry = Math.min(0, dry) - 1; } else { odd = null; dry = Math.max(0, dry) + 1; }
        odd?.start?.(g, s);
        if (import.meta.env.DEV) (window as unknown as { __odd?: string }).__odd = odd?.id;      // (for the test player)
        yield; g.ui.fade(false, 200);
        if (wrong >= 9) return { win: false, stars: 0, lines: [['最多连对', `${tally} 次`]], note: '下课铃响了，你还在走廊里' };
      }
      void first;
      yield;
    }
    // ---- out: the last classroom, somebody reads there alone
    g.ui.num2(null); g.ui.goal('走廊尽头有人', '过去看看');
    lay(); for (const a of s.all) a.on = false;
    const six = mk({ gender: 'm', hair: 'side', hairColor: 'black' }); place(six, 70, -Y, -Math.PI / 2); six.pose = 'phone'; six.ring = null;
    g.ui.dim(0.15); g.ui.edge('');
    let hit = false;
    while (!hit) { const d = g.near(six); g.ui.mark(0, { x: six.x, y: six.y + 2.2, z: six.z }, '学霸', 'r'); if (d < 7) six.look2 = g.pos; if (d < 2.2) { g.act = { text: '下课了', short: '下课了', fn: () => {} }; if (g.f.use) hit = true; } six.idle += 0; yield; }
    g.ui.unmark(); g.ui.dim(0);
    const pic = yield* caught(g, six, TEXT.class9.caught);
    g.from = 0;
    return { win: true, stars: wrong === 0 ? 3 : wrong <= 2 ? 2 : 1, lines: [['走错', `${wrong} 次`], ['用时', `${Math.round(all)} 秒`]], note: '', best: all, photo: pic };
  } finally { doors(g).forEach((d, i) => { d.target = was[i] ?? 0; }); unhang(); }
}
