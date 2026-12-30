import * as THREE from 'three';
import type { Sfx } from './sound';
import type { SkillId } from './save';
import './hunt.css';

/** The player's class: the group on the phone (owner). Its room is on the fifth floor of the 教学楼 (blender/campus/classes.json): lunch.ts starts there. */
const CLASS = '高三24班';
/** Everything of 抓老六 that is not in the campus itself: what to do, the photo, the phone with the 班级群, the skills, the big words. */
const h = (cls: string, html = '', tag = 'div') => { const e = document.createElement(tag); e.className = cls; if (html) e.innerHTML = html; return e; };
export const WHO: Record<string, { name: string; face: string; c: string }> = {
  mate: { name: '同桌', face: '桌', c: '#3f8f6b' }, back: { name: '后桌', face: '后', c: '#4a74c9' }, rep: { name: '课代表', face: '课', c: '#c9743a' },
  six: { name: '老六', face: '六', c: '#22262b' }, dean: { name: '年级主任', face: '主', c: '#8a3b3b' }, all: { name: CLASS, face: '班', c: '#7a63b8' }, me: { name: '我', face: '我', c: '#2f9e6b' }, sys: { name: '', face: '', c: '' },
};
export interface Msg { from: string; text: string; photo?: HTMLCanvasElement | string }
export interface SkillView { id: SkillId; key: string; name: string; state: 'on' | 'wait' | 'used' | 'off'; left: number }
export interface Card { id: string; name: string; tag: string; text: string; state: 'locked' | 'open' | 'done'; stars: number; photo?: HTMLCanvasElement | null; on: boolean }
const clock = () => { const d = new Date(); return `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`; };

export class UI {
  readonly root = h('', '', 'div');
  private obj = h('h-obj h-no', '<b></b><span></span><i class="h-bar"><u></u></i>');
  private num = h('h-num h-no'); private list = h('h-list'); private pic = h('h-pic h-no', '<div class="h-tape"></div><canvas width="384" height="252"></canvas><p></p><i><u></u></i>');
  private bigs = h('h-bigs'); private vig = h('h-vig'); private fadeEl = h('h-fade'); private card = h('h-card h-no'); private sk = h('h-sk h-no'); private subs = h('h-sub h-no'); private lines = h('h-lines');
  private bub = h('h-bub'); private phone = h('h-phone h-no'); private btns = h('h-btns touch-only'); private dark = h('h-dark'); private eye = h('h-eye h-no', '<svg viewBox="0 0 64 36"><path class="o" d="M2 18 Q32 -10 62 18 Q32 46 2 18Z"/><circle class="p" cx="32" cy="18" r="9"/></svg><i><u></u></i>');
  private topEl = h('h-top');
  readonly log: Msg[] = []; private unread = 0;
  private bubbles: { el: HTMLElement; o: { x: number; y: number; z: number; scale?: number } | null; until: number; up: number; txt: string }[] = [];
  private tags: { el: HTMLElement; x: number; y: number; z: number; on: boolean; edge: boolean }[] = [];
  onPick: (id: string) => void = () => {}; onPhone: (open: boolean) => void = () => {}; onWhistle: () => void = () => {}; onSkill: (id: SkillId) => void = () => {}; onSlow: () => void = () => {}; onQuit: () => void = () => {};
  cards: () => Card[] = () => []; extra: () => string = () => ''; onExtra: (id: string) => void = () => {};
  phoneOpen = false; private tab: 'chat' | 'wanted' | 'more' = 'chat';

  constructor(private sfx: Sfx, private touch: boolean) {
    this.root.id = 'hunt'; this.bar(null); this.topEl.append(this.obj, this.eye, this.num);
    this.root.append(this.dark, this.vig, this.lines, this.bub, this.topEl, this.pic, this.list, this.sk, this.subs, this.bigs, this.btns, this.phone, this.card, this.fadeEl);
    document.getElementById('hud')!.append(this.root);
    for (let i = 0; i < 12; i++) { const el = h('h-say h-no'); this.bub.append(el); this.bubbles.push({ el, o: null, until: 0, up: 2.05, txt: '' }); }
    for (let i = 0; i < 6; i++) { const el = h('h-tag h-no', '<b></b><i></i>'); this.bub.append(el); this.tags.push({ el, x: 0, y: 0, z: 0, on: false, edge: true }); }
    this.phone.innerHTML = '<div class="h-ph"><header><span class="h-t"></span><b>' + CLASS + '</b><button class="h-x" aria-label="收起">收起</button></header><nav><button data-t="chat">群聊</button><button data-t="wanted">通缉名单</button><button data-t="more">课间</button></nav><section></section></div>';
    this.phone.addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest('button');
      if (!b) { if (e.target === this.phone) this.openPhone(false); return; }
      if (b.dataset.t) { this.tab = b.dataset.t as 'chat'; this.fill(); } else if (b.classList.contains('h-x')) this.openPhone(false);
      else if (b.dataset.go) { this.openPhone(false); this.onPick(b.dataset.go); } else if (b.dataset.do) this.onExtra(b.dataset.do);
    });
    if (touch) {
      const mk = (cls: string, t: string, f: () => void) => { const b = h('tbtn ' + cls, t, 'button'); b.addEventListener('pointerdown', (e) => { e.preventDefault(); b.classList.add('on'); f(); }); for (const ev of ['pointerup', 'pointercancel', 'pointerleave']) b.addEventListener(ev, () => b.classList.remove('on')); this.btns.append(b); return b; };
      mk('h-b1 h-no', '哨子', () => this.onWhistle()); mk('h-b2', '慢走', () => this.onSlow()); mk('h-b3', '手机', () => this.openPhone(!this.phoneOpen)); mk('h-b4', '退出', () => this.onQuit());
    }
    this.sk.addEventListener('pointerdown', (e) => { const b = (e.target as HTMLElement).closest('[data-k]') as HTMLElement | null; if (b) { e.preventDefault(); this.onSkill(b.dataset.k as SkillId); } });
  }
  dispose() { this.root.remove(); }
  private show(e: HTMLElement, on: boolean) { e.classList.toggle('h-no', !on); }

  private objT = ''; private barV = -2;
  /** What to do now, in one line; small: how. */
  goal(t: string, small = '') { const k = t + '|' + small; if (k === this.objT) return; this.objT = k; this.show(this.obj, !!t); (this.obj.children[0] as HTMLElement).textContent = t; const s = this.obj.children[1] as HTMLElement; s.innerHTML = small; s.style.display = small ? '' : 'none'; this.obj.classList.remove('h-new'); void this.obj.offsetWidth; this.obj.classList.add('h-new'); }
  bar(v: number | null, c = '#ffd23f') { const b = this.obj.children[2] as HTMLElement; const q = v === null ? -1 : Math.round(Math.max(0, Math.min(1, v)) * 200); if (q === this.barV) return; this.barV = q; b.style.display = v === null ? 'none' : ''; const u = b.firstChild as HTMLElement; u.style.transform = `scaleX(${q / 200})`; u.style.background = c; }
  private numT = '';
  num2(html: string | null) { if ((html ?? '') === this.numT) return; this.numT = html ?? ''; this.show(this.num, !!html); if (html) this.num.innerHTML = html; }
  private eyeV = -1;
  /** How suspicious somebody is of one: null hides it. */
  look(v: number | null, seen = false) { const q = v === null ? -1 : Math.round(v * 100) + (seen ? 1000 : 0); if (q === this.eyeV) return; this.eyeV = q; this.show(this.eye, v !== null); if (v === null) return; this.eye.classList.toggle('h-see', seen); (this.eye.querySelector('u') as HTMLElement).style.transform = `scaleX(${v})`; this.eye.style.setProperty('--v', String(v)); }

  /** A message on the phone (it stays in the 班级群's log). */
  msg(from: string, text: string, photo?: HTMLCanvasElement | string, quiet = false) {
    this.log.push({ from, text, photo }); if (this.log.length > 80) this.log.shift();
    if (!quiet) this.sfx.play('ding', 0.4);
    if (this.phoneOpen) { if (this.tab === 'chat') this.fill(); return; }
    this.unread++;
    const w = WHO[from] ?? WHO.all, el = h('h-msg', `<i style="background:${w.c}">${w.face}</i><div><b>${w.name}</b><small>${clock()}</small><p></p></div>`);
    el.querySelector('p')!.textContent = text;
    this.list.append(el);
    while (this.list.children.length > (innerHeight < 480 ? 1 : 3)) this.list.firstChild!.remove();
    setTimeout(() => { el.classList.add('h-out'); setTimeout(() => el.remove(), 400); }, 4200 + text.length * 110);
  }
  hushMsgs() { this.list.replaceChildren(); }
  openPhone(on: boolean, tab?: 'chat' | 'wanted' | 'more') {
    if (tab) this.tab = tab;
    if (on === this.phoneOpen) { if (on) this.fill(); return; }
    this.phoneOpen = on; this.show(this.phone, on); this.sfx.play(on ? 'pop' : 'tick', 0.4);
    if (on) { this.unread = 0; this.list.replaceChildren(); this.fill(); }
    this.onPhone(on);
  }
  private fill() {
    const s = this.phone.querySelector('section')!;
    this.phone.querySelector('.h-t')!.textContent = clock();
    this.phone.querySelectorAll('nav button').forEach((b) => b.classList.toggle('on', (b as HTMLElement).dataset.t === this.tab));
    s.className = 'h-s-' + this.tab; s.replaceChildren();
    if (this.tab === 'chat') {
      for (const m of this.log) {
        if (m.from === 'sys') { s.append(h('h-sys', m.text)); continue; }
        const w = WHO[m.from] ?? WHO.all, e = h('h-line' + (m.from === 'me' ? ' h-me' : ''), `<i style="background:${w.c}">${w.face}</i><div><b>${w.name}</b><p></p></div>`), p = e.querySelector('p')!;
        p.textContent = m.text;
        if (m.photo) { const im = typeof m.photo === 'string' ? Object.assign(new Image(), { src: m.photo }) : this.copy(m.photo); im.className = 'h-im'; p.append(im); }
        s.append(e);
      }
      s.scrollTop = s.scrollHeight;
    } else if (this.tab === 'wanted') {
      for (const c of this.cards()) {
        const e = h(`h-w h-${c.state}${c.on ? ' h-sel' : ''}`, `<div class="h-wp"></div><div><small>${c.tag}</small><b>${c.name}</b><p>${c.text}</p>${c.state === 'locked' ? '' : `<button data-go="${c.id}">${c.state === 'done' ? '再抓一次' : c.on ? '正在追' : '去抓他'}</button>`}<em>${c.state === 'done' ? '★'.repeat(c.stars) + '☆'.repeat(3 - c.stars) : ''}</em></div>`);
        if (c.photo) e.firstElementChild!.append(this.copy(c.photo)); else e.firstElementChild!.textContent = c.state === 'locked' ? '？' : '六';
        s.append(e);
      }
    } else s.innerHTML = this.extra();
  }
  refresh() { if (!this.phoneOpen) return; const s = this.phone.querySelector('section')!, y = s.scrollTop; this.fill(); if (this.tab !== 'chat') s.scrollTop = y; }
  /** The list of the wanted is being read. */
  get reading() { return this.phoneOpen && this.tab === 'wanted'; }
  private copy(c: HTMLCanvasElement) { const d = document.createElement('canvas'); d.width = 320; d.height = Math.round(320 * c.height / c.width); d.getContext('2d')!.drawImage(c, 0, 0, d.width, d.height); return d; }

  /** The photo one is after, stuck to the edge of the screen; heat 0..1: how near one is. */
  photo(c: HTMLCanvasElement | null, cap = '') { this.show(this.pic, !!c); if (!c) return; const v = this.pic.querySelector('canvas')!; v.height = Math.round(384 * c.height / c.width); v.getContext('2d')!.drawImage(c, 0, 0, v.width, v.height); this.pic.querySelector('p')!.textContent = cap; this.pic.classList.remove('h-drop'); void this.pic.offsetWidth; this.pic.classList.add('h-drop'); }
  private heatV = -1;
  heat(v: number) { const q = Math.round(v * 40); if (q === this.heatV) return; this.heatV = q; (this.pic.querySelector('u') as HTMLElement).style.transform = `scaleX(${q / 40})`; this.pic.style.setProperty('--c', v > 0.85 ? '#ff4d2e' : v > 0.6 ? '#ff9b2e' : v > 0.35 ? '#ffd23f' : '#7db7e8'); }

  big(t: string, cls = '', ms = 1500, small = '') { const e = h('h-big ' + cls, `<b>${[...t].map((c, i) => `<span style="--i:${i}">${c}</span>`).join('')}</b>${small ? `<small>${small}</small>` : ''}`); while (this.bigs.children.length > 1) this.bigs.firstChild!.remove(); this.bigs.append(e); setTimeout(() => { e.classList.add('h-out'); setTimeout(() => e.remove(), 350); }, ms); }
  /** Spoken words at the bottom, like in a film. */
  sub(t: string, who = '') { this.show(this.subs, !!t); if (t) this.subs.innerHTML = `${who ? `<b>${who}</b>` : ''}<span>${t}</span>`; }
  private vigK = '';
  edge(kind: '' | 'red' | 'cold' | 'dark' | 'gold' | 'ice', v = 1) { const k = kind + Math.round(v * 20); if (k === this.vigK) return; this.vigK = k; this.vig.className = 'h-vig ' + (kind ? 'h-v-' + kind : ''); this.vig.style.opacity = kind ? String(v) : '0'; }
  speed(v: number) { this.lines.style.opacity = v > 0.05 ? String(v) : '0'; }
  dim(v: number, c = '6,9,22') { this.dark.style.background = `rgb(${c})`; this.dark.style.opacity = String(v); }
  fade(on: boolean, ms = 260) { this.fadeEl.style.transitionDuration = ms + 'ms'; this.fadeEl.classList.toggle('h-on', on); }

  /** The page before a level; its way on is a key or a tap (hunt.ts). */
  title(o: { no: string; name: string; sub: string; how: string[]; photo?: HTMLCanvasElement | null; go: string } | null) {
    if (!o) { this.card.classList.add('h-no'); this.card.replaceChildren(); return; }
    this.card.className = 'h-card h-ti'; this.card.innerHTML = `<div class="h-poster"><div class="h-pp"></div><div class="h-tx"><small>${o.no}</small><h2>${o.name}</h2><h3>${o.sub}</h3><ul>${o.how.map((l) => `<li>${l}</li>`).join('')}</ul><button class="h-go">${o.go}</button></div></div>`;
    if (o.photo) this.card.querySelector('.h-pp')!.append(this.copy(o.photo));
  }
  result(o: { name: string; stars: number; lines: [string, string][]; note: string; gain: string; go: string; photo?: HTMLCanvasElement | null; more?: string }) {
    this.card.className = 'h-card h-re'; this.card.innerHTML = `<div class="h-poster"><div class="h-pp"><span class="h-stamp">已抓获</span></div><div class="h-tx"><small>抓捕记录</small><h2>${o.name}</h2><div class="h-st">${[0, 1, 2].map((i) => `<i class="${i < o.stars ? 'on' : ''}" style="--i:${i}">★</i>`).join('')}</div><dl>${o.lines.map(([a, b]) => `<dt>${a}</dt><dd>${b}</dd>`).join('')}</dl><p>${o.note}</p>${o.gain ? `<div class="h-gain">${o.gain}</div>` : ''}<button class="h-go">${o.go}</button>${o.more ?? ''}</div></div>`;
    if (o.photo) this.card.querySelector('.h-pp')!.prepend(this.copy(o.photo));
  }
  ask(html: string, cls = '') { this.card.className = 'h-card h-as ' + cls; this.card.innerHTML = html; }
  get cardEl() { return this.card; }
  get cardOn() { return !this.card.classList.contains('h-no'); }

  private skT = '';
  skills(l: SkillView[]) {
    const k = l.map((s) => s.id + s.state + Math.ceil(s.left * 20)).join(); if (k === this.skT) return;
    const ids = l.map((s) => s.id).join(); this.skT = k; this.show(this.sk, l.length > 0);
    if (this.sk.dataset.ids !== ids) { this.sk.dataset.ids = ids; this.sk.innerHTML = l.map((s) => `<div data-k="${s.id}"><i>${ICON[s.id]}</i><u></u><b>${s.key}</b><span>${s.name}</span></div>`).join(''); }
    l.forEach((s, i) => { const e = this.sk.children[i] as HTMLElement; e.className = 'h-k-' + s.state; (e.children[1] as HTMLElement).style.transform = `scaleY(${s.left})`; });
  }
  whistleBtn(on: boolean) { this.btns.querySelector('.h-b1')?.classList.toggle('h-no', !on); }
  slowBtn(on: boolean) { this.btns.querySelector('.h-b2')?.classList.toggle('h-hold', on); }

  say(o: { x: number; y: number; z: number; scale?: number }, t: string, sec = 1.8, up = 2.05) {
    const b = this.bubbles.find((q) => q.o === o) ?? this.bubbles.find((q) => !q.o) ?? this.bubbles.reduce((a, q) => q.until < a.until ? q : a);
    b.o = o; b.until = performance.now() + sec * 1000; b.up = up; if (b.txt !== t) { b.txt = t; b.el.textContent = t; } b.el.classList.remove('h-no');
  }
  unsay() { for (const b of this.bubbles) { b.o = null; b.el.classList.add('h-no'); } }
  /** A mark at a place; off the screen it sits at its edge (edge). i: 0-5. */
  mark(i: number, p: { x: number; y: number; z: number } | null, t = '', cls = '', edge = true) { const m = this.tags[i]; if (!p) { if (m.on) { m.on = false; m.el.classList.add('h-no'); } return; } m.x = p.x; m.y = p.y; m.z = p.z; m.edge = edge; const c = 'h-tag ' + cls; if (!m.on || m.el.dataset.t !== t + cls) { m.el.dataset.t = t + cls; m.el.className = c; (m.el.firstChild as HTMLElement).textContent = t; } m.on = true; }
  unmark() { for (let i = 0; i < this.tags.length; i++) this.mark(i, null); }

  private v = new THREE.Vector3();
  update(camera: THREE.PerspectiveCamera) {
    const W = innerWidth, H = innerHeight, t = performance.now();
    for (const b of this.bubbles) {
      if (!b.o) continue;
      if (t > b.until) { b.o = null; b.el.classList.add('h-no'); continue; }
      const v = this.v.set(b.o.x, b.o.y + b.up * (b.o.scale ?? 1), b.o.z), d = v.distanceTo(camera.position);
      v.project(camera);
      const on = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1 && d < 60;
      b.el.style.visibility = on ? '' : 'hidden';
      if (on) b.el.style.transform = `translate(${Math.round((v.x * 0.5 + 0.5) * W)}px,${Math.round((0.5 - v.y * 0.5) * H)}px) translate(-50%,-100%) scale(${Math.max(0.55, Math.min(1.05, 9 / Math.max(6, d))).toFixed(2)})`;
    }
    for (const m of this.tags) {
      if (!m.on) continue;
      const v = this.v.set(m.x, m.y, m.z), d = v.distanceTo(camera.position);
      v.project(camera);
      let x = v.x, y = v.y; const back = v.z > 1;
      if (back) { x = -x; y = -y; }
      const mx = 1 - (this.touch && x > 0 ? 220 : 60) / W, my = 1 - 70 / H, out = back || Math.abs(x) > mx || Math.abs(y) > my;       // (on a phone the buttons are at the right)
      if (out && !m.edge) { m.el.style.visibility = 'hidden'; continue; }
      if (out) { const k = Math.min(mx / Math.max(1e-3, Math.abs(x)), my / Math.max(1e-3, Math.abs(y))); x *= k; y *= k; }
      m.el.style.visibility = ''; m.el.classList.toggle('h-edge', out);
      (m.el.lastChild as HTMLElement).textContent = `${Math.round(d)} 米`;
      m.el.style.transform = `translate(${Math.round((x * 0.5 + 0.5) * W)}px,${Math.round((0.5 - y * 0.5) * H)}px) translate(-50%,-100%)`;
    }
  }
  confetti() {
    const box = h('h-conf'); const C = ['#ffd23f', '#e4572e', '#2f9e6b', '#4a74c9', '#fff'];
    box.innerHTML = Array.from({ length: 46 }, (_, i) => `<i style="left:${(Math.random() * 100).toFixed(1)}%;background:${C[i % 5]};--r:${Math.round(Math.random() * 900)}deg;--x:${Math.round(Math.random() * 160 - 80)}px;animation-delay:${(Math.random() * 0.5).toFixed(2)}s;animation-duration:${(1.6 + Math.random() * 1.4).toFixed(2)}s"></i>`).join('');
    this.root.append(box); setTimeout(() => box.remove(), 3600);
  }
  clean() { this.title(null); this.goal(''); this.bar(null); this.num2(null); this.look(null); this.photo(null); this.edge(''); this.speed(0); this.sub(''); this.unsay(); this.unmark(); this.skills([]); this.dim(0); this.whistleBtn(false); }
}
let rehearsed = false;
/**
 * Every kind of thing that can come up on the screen, once, behind the waiting page and too faint to be seen: for the first shadow, gradient, round
 * corner or mask of a kind the browser builds a drawing program, and the game stood still for 0.2-0.5 s (at the first 下课！, the first room of the 宿管).
 */
export async function rehearse(touch: boolean) {
  if (rehearsed) return;
  rehearsed = true;
  const ui = new UI({ play() {} } as unknown as Sfx, touch), r = ui.root, c = document.createElement('canvas'), P = { x: 0, y: 0, z: 0 };
  c.width = 320; c.height = 210; c.getContext('2d')!.fillRect(0, 0, 320, 210);
  r.style.cssText = 'opacity:0.004;pointer-events:none;z-index:9'; r.inert = true;
  const drawn = async (n = 8) => { for (let i = 0; i < n; i++) await new Promise((f) => { const t = setTimeout(f, 120); requestAnimationFrame(() => { clearTimeout(t); f(0); }); }); };      // (a tab in the background draws nothing: on it goes all the same)
  try {
    ui.goal('他在人群里', '按 <kbd>F</kbd> 吹哨，走近按 <kbd>E</kbd>'); ui.bar(0.5); ui.num2('<em>15</em> <small>秒</small><i class="on"></i>'); ui.look(0.5, true); ui.sub('这道题我再讲两分钟', '老师'); ui.photo(c, '这是哪儿？'); ui.heat(0.9);
    ui.msg('six', '猜猜我在哪儿'); ui.say(P, '来追我呀'); ui.mark(0, P, '老六', 'r'); ui.mark(1, P, '餐厅');
    ui.skills((Object.keys(ICON) as SkillId[]).map((id, i) => ({ id, key: String(i), name: id, state: (['on', 'wait', 'used'] as const)[i % 3], left: 0.5 })));
    for (const [k, v] of [['red', 0.5], ['cold', 1], ['dark', 0.55], ['gold', 0.8], ['ice', 0.9]] as const) { ui.edge(k, v); ui.big('下课！', { red: 'r', cold: 'y s', dark: 's', gold: 'g s', ice: 'y' }[k], 900, '就在你身后'); ui.speed(k === 'red' ? 0.85 : 0); ui.dim(0.5); await drawn(); }
    ui.confetti(); ui.title({ no: '第一幕', name: '木头人', sub: '他就在人群里', how: ['按 <kbd>F</kbd> 吹哨'], photo: c, go: '开始（E）' }); await drawn();
    ui.result({ name: '木头人', stars: 2, lines: [['用时', '20 秒']], note: '抓到了', gain: '文化分', go: '继续（E）', photo: c }); await drawn();
    ui.ask('<div class="h-q"><h2>比什么？</h2><p>随便挑</p><div class="h-row"><button data-a="">篮球单挑<small>五回合</small></button><button data-a="" disabled>羽毛球</button></div></div>'); await drawn();
    ui.title(null); ui.cards = () => (['locked', 'open', 'done'] as const).map((state) => ({ id: state, name: '木头人', tag: '第一幕', text: '还没露面', state, stars: 2, photo: c, on: state === 'open' }));
    for (const t of ['chat', 'wanted'] as const) { ui.openPhone(true, t); await drawn(); }
  } finally { ui.dispose(); }
}
const s = (p: string) => `<svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">${p}</svg>`;
export const ICON: Record<SkillId, string> = {
  whistle: s('<circle cx="12" cy="19" r="7"/><path d="M12 12h16v5h-9M12 19h.1M24 5v3M29 6l-2 2"/>'),
  hair: s('<path d="M7 18c-2-9 4-13 9-13s11 4 9 13c-1-4-3-6-6-7-3 3-8 3-10 3-1 1-2 2-2 4z"/><path d="M9 19c0 5 3 8 7 8s7-3 7-8"/>'),
  dash: s('<path d="M18 4 8 18h7l-2 10 11-15h-8z"/>'),
  lunch: s('<path d="M4 16h24c0 6-5 10-12 10S4 22 4 16zM11 11c-2-2 1-3 0-5M17 11c-2-2 1-3 0-5M23 11c-2-2 1-3 0-5"/>'),
  door: s('<path d="M9 28V4h14v24M5 28h22M19 16h.1"/>'),
  see: s('<path d="M3 16s5-8 13-8 13 8 13 8-5 8-13 8S3 16 3 16z"/><circle cx="16" cy="16" r="3.6"/>'),
  twin: s('<circle cx="12" cy="10" r="4"/><path d="M4 27c0-6 3-10 8-10s8 4 8 10"/><path d="M20 6a4 4 0 0 1 0 8M23 17c4 1 6 5 6 10" stroke-dasharray="3 3"/>'),
};
