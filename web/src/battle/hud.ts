import './battle.css';
import { AMMO, BAG, COAT, HAT, HEALS, RULES, THROWS, WEAPONS, ZONE, itemName, itemRank, type HealId, type ItemKey, type ThrowId } from './data';
import { ICON_KEYS, type Icons } from './icons';
import { MODE_NAME, type Mode } from './record';
import type { Fighter, Item, Sim } from './sim';

/**
 * What one sees over the picture in 和平附中 (its own words and drawings; styles in battle.css). Written into the page only where something
 * changed: the page's layout costs more than all the rest otherwise. On phones also the buttons.
 */
export interface HudHooks {
  pick: (id: number) => void; drop: (k: ItemKey) => void; use: (h: HealId) => void; heal: () => void; slot: (i: number) => void; scope: () => void;
  bag: () => void; again: () => void; leave: () => void; watch: () => void;
  fire: (on: boolean) => void; aim: () => void; jump: () => void; crouch: () => void; reload: () => void; act: () => void; door: () => void;
  throwing: (id: ThrowId, on: boolean) => void; look: (dx: number, dy: number) => void;
}
export interface HudState {
  me: Fighter; view: Fighter; sim: Sim; yaw: number; phase: 'plane' | 'air' | 'ground' | 'watch' | 'end';
  near: Item[]; prompt: string; act: string; door: string; gap: number; cross: boolean; hot: boolean; stop: [number, number] | null; scope: number; height: number; throwId: ThrowId | null; outside: number; mate: Fighter | null;
}
export interface Score {
  rank: number; of: number; unit: string; kills: number; dealt: number; acc: number; heads: number; time: number; by: string; best: boolean;
  pts: number; club: number; up: number; mate: { name: string; kills: number } | null; helps: number; mode: Mode; level: string;
}
const RANK = ['#dfe8ee', '#5fc2ff', '#b98cff', '#ffb02e'];
const el = (cls: string, parent: HTMLElement, tag = 'div') => { const e = document.createElement(tag); e.className = cls; parent.appendChild(e); return e; };
const esc = (t: string) => t.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

export class Hud {
  readonly root: HTMLElement;
  private icons: Icons | null = null;
  private was = new Map<HTMLElement, string>();
  private E: Record<string, HTMLElement> = {};
  private hurts: { e: HTMLElement; from: { x: number; z: number }; t: number }[] = [];
  private feedL: { e: HTMLElement; t: number }[] = [];
  private bannerT = 0; private hitT = 0; private wetA = 0; private slow = 0; private noteT = 0;
  bagOpen = false;
  private nearKey = ''; private bagKey = '';
  private btns: HTMLElement[] = [];

  constructor(private touch: boolean, private hooks: HudHooks) {
    const R = this.root = el('bt', document.getElementById('hud')!);
    R.id = 'battle';
    const D = (k: string, cls: string, p: HTMLElement = R, tag = 'div') => (this.E[k] = el(cls, p, tag));
    D('wet', 'bt-wet'); D('zone', 'bt-outside'); D('low', 'bt-low');
    const sc = D('scope', 'bt-scope hidden'); sc.innerHTML = '<i class="ring"></i><i class="h"></i><i class="v"></i><b></b><em></em>';
    // 双排: the other one, over their head and in the corner
    D('tag', 'bt-tag hidden').innerHTML = '<b></b><i></i><small></small>';
    D('mate', 'bt-mate hidden').innerHTML = '<b></b><span></span><div><i></i></div><p></p>';
    // compass
    const c = D('compass', 'bt-compass'), strip = D('strip', 'bt-strip', c);
    const names: Record<number, string> = { 0: '北', 45: '东北', 90: '东', 135: '东南', 180: '南', 225: '西南', 270: '西', 315: '西北' };
    for (let d = -180; d <= 540; d += 15) { const v = ((d % 360) + 360) % 360, m = el(names[v] ? 'n' : 't', strip, 'span'); m.style.left = `${(d + 180) * 4}px`; m.textContent = names[v] ?? String(v); }
    D('deg', 'bt-deg', c);
    // right above: how many are left, who soaked whom
    const top = D('top', 'bt-top'); D('alive', 'bt-alive', top); D('kills', 'bt-kills', top);
    D('feed', 'bt-feed');
    D('timer', 'bt-timer');
    const cr = D('cross', 'bt-cross'); for (const s of ['u', 'd', 'l', 'r', 'o']) el(s, cr, 'i');
    D('stop', 'bt-stop hidden').textContent = '×';
    D('hit', 'bt-hit').innerHTML = '<i></i><i></i><i></i><i></i>';
    D('banner', 'bt-banner'); D('note', 'bt-note'); D('prompt', 'bt-prompt');
    D('alt', 'bt-alt');
    const cast = D('casting', 'bt-casting hidden'); cast.innerHTML = '<svg viewBox="0 0 64 64"><circle cx="32" cy="32" r="28"/><circle class="p" cx="32" cy="32" r="28"/></svg><b></b><span></span>';
    // below: worn things, dryness, weapons
    const low = D('bottom', 'bt-bottom');
    const guns = D('guns', 'bt-guns', low);
    for (let i = 0; i < 3; i++) {
      const g = D(`g${i}`, 'bt-gun', guns); g.innerHTML = `<u>${i + 1}</u><i class="ic"></i><b></b><s></s>`;
      this.press(g, () => hooks.slot(i));
    }
    const hp = D('hp', 'bt-hp', low); hp.innerHTML = '<div class="e"><i></i></div><div class="h"><q></q><i></i></div><span></span>';
    const worn = D('worn', 'bt-worn', low);
    for (const k of ['hat', 'coat', 'bag']) D(k, 'w', worn).innerHTML = '<i class="ic"></i><b><q></q></b>';
    // quick things: what dries, what is thrown
    const q = D('quick', 'bt-quick', low);
    for (const [k, key] of [['heal', 'H'], ['balloon', 'G'], ['chalk', 'T']] as const) D(`q${k}`, 'q', q).innerHTML = `<u>${key}</u><i class="ic"></i><b></b>`;
    this.press(this.E.qheal, () => hooks.heal());
    for (const id of ['balloon', 'chalk'] as const) this.hold(this.E[`q${id}`], (on) => hooks.throwing(id, on));
    D('near', 'bt-near');
    D('bag', 'bt-bag hidden');
    D('end', 'bt-end hidden'); D('watch', 'bt-watch hidden');
    if (touch) this.buttons();
    D('load', 'bt-load').innerHTML = '<div><h2>和平附中</h2><p></p><div class="bar"><i></i></div><small></small></div>';
    this.E.near.addEventListener('pointerdown', (e) => { const r = (e.target as HTMLElement).closest<HTMLElement>('[data-id]'); if (r) { e.preventDefault(); hooks.pick(Number(r.dataset.id)); } });
    this.E.bag.addEventListener('pointerdown', (e) => {
      const t = e.target as HTMLElement, d = t.closest<HTMLElement>('[data-drop]'), u = t.closest<HTMLElement>('[data-use]'), n = t.closest<HTMLElement>('[data-id]');
      if (t.closest('.x')) hooks.bag(); else if (d) hooks.drop(d.dataset.drop as ItemKey); else if (n) hooks.pick(Number(n.dataset.id)); else if (u) hooks.use(u.dataset.use as HealId);
      this.bagKey = '';
    });
    this.E.end.addEventListener('click', (e) => { const k = (e.target as HTMLElement).dataset.k; if (k === 'again') hooks.again(); else if (k === 'leave') hooks.leave(); else if (k === 'watch') hooks.watch(); });
    this.press(this.E.watch, () => hooks.watch());
  }
  private press(e: HTMLElement, f: () => void) { e.addEventListener('pointerdown', (ev) => { ev.preventDefault(); ev.stopPropagation(); f(); }); }
  /** Down and up; moving meanwhile turns the view (phones). */
  private hold(e: HTMLElement, f: (on: boolean) => void) {
    let id = -1, x = 0, y = 0;
    e.addEventListener('pointerdown', (ev) => { ev.preventDefault(); if (id >= 0) return; id = ev.pointerId; x = ev.clientX; y = ev.clientY; try { e.setPointerCapture(id); } catch { /* gone already */ } e.classList.add('on'); f(true); });
    e.addEventListener('pointermove', (ev) => { if (ev.pointerId !== id) return; this.hooks.look((ev.clientX - x) * 1.6, (ev.clientY - y) * 1.6); x = ev.clientX; y = ev.clientY; });
    const up = (ev: PointerEvent) => { if (ev.pointerId !== id) return; id = -1; e.classList.remove('on'); f(false); };
    e.addEventListener('pointerup', up); e.addEventListener('pointercancel', up);
  }
  private buttons() {
    const h = this.hooks, B = (k: string, t: string) => { const b = this.E['b' + k] = el(`bt-btn b-${k}`, this.root, 'button'); b.innerHTML = t; this.btns.push(b); return b; };
    const drop = '<svg viewBox="0 0 24 24"><path d="M12 2.5C9 7 5.5 10.6 5.5 14.7a6.5 6.5 0 0 0 13 0C18.5 10.6 15 7 12 2.5z"/></svg>';
    for (const k of ['fire', 'fire2']) this.hold(B(k, drop), (on) => h.fire(on));
    const tap = (k: string, t: string, f: () => void) => { const b = B(k, t); this.press(b, () => { b.classList.add('on'); setTimeout(() => b.classList.remove('on'), 120); navigator.vibrate?.(8); f(); }); };
    tap('aim', '开镜', h.aim); tap('jump', '跳', h.jump); tap('crouch', '蹲', h.crouch); tap('reload', '装水', h.reload); tap('act', '', h.act); tap('door', '', h.door); tap('bag', '背包', h.bag); tap('scope', '倍镜', h.scope);
  }

  // ---------------------------------------------------------------- small helpers
  private txt(e: HTMLElement, t: string) { if (this.was.get(e) !== t) { this.was.set(e, t); e.textContent = t; } }
  private html(e: HTMLElement, t: string) { if (this.was.get(e) !== t) { this.was.set(e, t); e.innerHTML = t; } }
  private vars = new Map<HTMLElement, Record<string, string>>();
  private css(e: HTMLElement, k: string, v: string) { let o = this.vars.get(e); if (!o) this.vars.set(e, o = {}); if (o[k] !== v) { o[k] = v; e.style.setProperty(k, v); } }
  private on(e: HTMLElement, c: string, v: boolean) { if (e.classList.contains(c) !== v) e.classList.toggle(c, v); }
  setIcons(i: Icons) { this.icons = i; this.root.style.setProperty('--icons', `url("${i.url}")`); this.root.style.setProperty('--isize', `${i.nx * 100}% ${i.ny * 100}%`); }
  private ipos(k: ItemKey) { const i = ICON_KEYS.indexOf(k), n = this.icons; return n && i >= 0 ? `${(i % n.nx) / (n.nx - 1) * 100}% ${Math.floor(i / n.nx) / (n.ny - 1) * 100}%` : '-999px 0'; }
  private icon(e: HTMLElement, k: ItemKey | null) { const i = e.querySelector<HTMLElement>('.ic')!; this.css(i, 'background-position', k ? this.ipos(k) : '-999px 0'); this.on(i, 'none', !k); }

  // ---------------------------------------------------------------- moments
  load(text: string | null, f = 0, tip = '') {
    const e = this.E.load; this.on(e, 'hidden', text === null);
    if (text === null) return;
    this.txt(e.querySelector('p')!, text); (e.querySelector('.bar i') as HTMLElement).style.width = `${Math.round(f * 100)}%`; if (tip) this.txt(e.querySelector('small')!, tip);
  }
  feed(by: string, who: string, how: string, head: boolean, mine: boolean) {
    const e = el('f' + (mine ? ' mine' : ''), this.E.feed);
    e.innerHTML = `${by ? `<b>${esc(by)}</b>` : ''}<span>${esc(how)}${head ? '<em>爆头</em>' : ''}</span>${who ? `<b>${esc(who)}</b>` : ''}`;
    this.feedL.push({ e, t: 6 });
    if (this.feedL.length > (this.touch ? 4 : 6)) this.feedL.shift()!.e.remove();
  }
  banner(t: string, sub = '', sec = 3.2, kind = '') { const b = this.E.banner; b.className = `bt-banner on ${kind}`; b.innerHTML = `<b>${esc(t)}</b>${sub ? `<span>${esc(sub)}</span>` : ''}`; this.bannerT = sec; }
  note(t: string) { this.txt(this.E.note, t); this.E.note.classList.add('on'); this.noteT = 1.8; }
  /** The other one says something. */
  say(who: string, t: string) { const p = this.E.mate.querySelector('p')!; p.textContent = t; p.classList.add('on'); this.sayT = 4; this.feed(who, '', t, false, true); }
  private sayT = 0;
  tag(on: boolean, x: number, y: number, d: number, f: Fighter) {
    const e = this.E.tag; this.on(e, 'hidden', !on);
    if (!on) return;
    e.style.transform = `translate3d(${x.toFixed(1)}px,${y.toFixed(1)}px,0) translate(-50%,-100%)`;
    this.txt(e.querySelector('b')!, f.name); this.on(e, 'down', f.state === 'down'); this.txt(e.querySelector('small')!, d < 8 ? '' : `${Math.round(d)} 米`);
  }
  hit(kind: 'body' | 'head' | 'shield' | 'out') { const e = this.E.hit; e.className = 'bt-hit'; void e.offsetWidth; e.className = `bt-hit on ${kind}`; this.hitT = kind === 'out' ? 0.5 : 0.22; }
  /** Water from there. */
  hurt(x: number, z: number, dmg: number) {
    this.wetA = Math.min(1, this.wetA + dmg / 45);
    let h = this.hurts.find((o) => Math.hypot(o.from.x - x, o.from.z - z) < 4);
    if (!h) {
      if (this.hurts.length > 3) this.hurts.shift()!.e.remove();
      this.hurts.push(h = { e: el('bt-from', this.root), from: { x, z }, t: 0 });
    }
    h.t = 1.6;
  }

  // ---------------------------------------------------------------- every frame
  update(dt: number, s: HudState) {
    const { E } = this, f = s.view, sim = s.sim;
    // moving things: transforms and opacity only
    const deg = ((Math.atan2(Math.sin(s.yaw), -Math.cos(s.yaw)) * 57.29578) % 360 + 360) % 360;
    this.css(E.strip, 'transform', `translate3d(${(-(deg + 180) * 4).toFixed(1)}px,0,0)`);
    this.txt(E.deg, String(Math.round(deg) % 360));
    this.css(E.cross, '--g', `${Math.round(s.gap)}px`); this.on(E.cross, 'off', !s.cross); this.on(E.cross, 'hot', s.hot); this.on(E.cross, 'round', !!f.guns[f.cur] && WEAPONS[f.guns[f.cur]!.id].pellets > 1);
    this.on(E.stop, 'hidden', !s.stop); if (s.stop) this.css(E.stop, 'transform', `translate(-50%,-50%) translate(${s.stop[0].toFixed(0)}px,${s.stop[1].toFixed(0)}px)`);
    if (this.hitT > 0 && (this.hitT -= dt) <= 0) E.hit.className = 'bt-hit';
    this.wetA = Math.max(0, this.wetA - dt * 0.42);
    this.css(E.wet, 'opacity', (this.wetA * 0.9).toFixed(2));
    this.css(E.low, 'opacity', s.phase === 'ground' && f.hp < 40 ? (0.75 * (1 - f.hp / 40) + 0.15 + Math.sin(sim.time * 5) * 0.08).toFixed(2) : '0');
    this.css(E.zone, 'opacity', s.outside > 0 ? (0.55 + Math.sin(sim.time * 3) * 0.15).toFixed(2) : '0');
    for (const h of [...this.hurts]) {
      h.t -= dt;
      if (h.t <= 0) { h.e.remove(); this.hurts.splice(this.hurts.indexOf(h), 1); continue; }
      const a = Math.atan2(-(h.from.x - f.x), -(h.from.z - f.z)) - s.yaw;
      h.e.style.transform = `translate(-50%,-50%) rotate(${(-a * 57.3).toFixed(1)}deg)`; h.e.style.opacity = Math.min(1, h.t).toFixed(2);
    }
    for (const l of [...this.feedL]) { l.t -= dt; if (l.t < 0.6) l.e.style.opacity = (l.t / 0.6).toFixed(2); if (l.t <= 0) { l.e.remove(); this.feedL.splice(this.feedL.indexOf(l), 1); } }
    if (this.bannerT > 0 && (this.bannerT -= dt) <= 0) E.banner.classList.remove('on');
    if (this.noteT > 0 && (this.noteT -= dt) <= 0) E.note.classList.remove('on');
    this.on(E.scope, 'hidden', !s.scope); if (s.scope) { this.on(E.scope, 'six', s.scope === 6); this.txt(E.scope.querySelector('em')!, `${s.scope}×`); }
    // weapons and dryness at once: one looks there while shooting
    const g = f.guns[f.cur];
    for (let i = 0; i < 3; i++) {
      const o = f.guns[i], e = E[`g${i}`];
      this.on(e, 'sel', f.cur === i); this.on(e, 'none', !o);
      if (!o) { this.icon(e, null); this.txt(e.querySelector('b')!, ''); this.txt(e.querySelector('s')!, '空'); continue; }
      const w = WEAPONS[o.id];
      this.icon(e, `w:${o.id}`); this.html(e.querySelector('b')!, `<em class="${o.mag <= w.mag * 0.25 ? 'few' : ''}">${o.mag}</em>/${f.ammo[w.ammo]}`); this.txt(e.querySelector('s')!, w.name + (o.scope > 1 ? ` ${o.scope}×` : ''));
    }
    const hp = Math.ceil(f.hp), [en, he] = [E.hp.querySelector<HTMLElement>('.e i')!, E.hp.querySelector<HTMLElement>('.h i')!];
    this.css(he, 'transform', `scaleX(${(f.hp / 100).toFixed(3)})`); this.css(E.hp.querySelector<HTMLElement>('.h q')!, 'transform', `scaleX(${(f.hp / 100).toFixed(3)})`);
    this.css(en, 'transform', `scaleX(${(f.energy / 100).toFixed(2)})`); this.on(E.hp, 'low', f.hp < 30 || f.state === 'down'); this.txt(E.hp.querySelector('span')!, f.state === 'down' ? '走不动了' : `干爽 ${hp}`);
    if (this.sayT > 0 && (this.sayT -= dt) <= 0) E.mate.querySelector('p')!.classList.remove('on');
    const by = f.state === 'down' ? sim.fighters.find((o) => o.help === f.id) : null, aid = f.help >= 0 ? f : by;
    this.on(this.root, 'downed', f.state === 'down');
    const cast = aid ? { n: by ? '正在被擦干' : `帮 ${sim.fighters[f.help].name} 擦干`, t: aid.helpT, all: RULES.help } : f.heal ? { n: HEALS[f.heal.id].name, t: f.heal.t, all: HEALS[f.heal.id].time } : f.reload > 0 && g ? { n: '装水', t: f.reload, all: WEAPONS[g.id].reload } : null;
    this.on(E.casting, 'hidden', !cast);
    if (cast) { this.css(E.casting.querySelector<HTMLElement>('.p')!, 'stroke-dashoffset', (176 * cast.t / cast.all).toFixed(0)); this.txt(E.casting.querySelector('b')!, cast.t.toFixed(1)); this.txt(E.casting.querySelector('span')!, cast.n); }
    if (this.touch) { this.on(E.baim, 'on', f.aiming); this.on(E.bcrouch, 'on', f.crouched); }
    // the rest ten times a second
    if ((this.slow -= dt) > 0) return;
    this.slow = 0.1;
    this.html(E.alive, sim.size > 1 ? `剩余 <b>${sim.alive}</b> 人 · <b>${sim.teams}</b> 队` : `剩余 <b>${sim.alive}</b>`);
    const o = s.mate; this.on(E.mate, 'hidden', !o || s.phase === 'end');
    if (o) {
      const st = o.state === 'out' ? '已出局' : o.state === 'down' ? '走不动了' : o.state === 'plane' || o.state === 'dive' || o.state === 'glide' ? '空中' : o.help >= 0 ? this.touch ? '在帮你' : '在帮你擦干' : o.heal ? '在擦干' : `${Math.round(Math.hypot(o.x - f.x, o.z - f.z))} 米`;
      this.txt(E.mate.querySelector('b')!, o.name); this.txt(E.mate.querySelector('span')!, st); this.on(E.mate, 'down', o.state === 'down'); this.on(E.mate, 'out', o.state === 'out');
      this.css(E.mate.querySelector<HTMLElement>('div i')!, 'transform', `scaleX(${o.state === 'out' ? 0 : (o.hp / 100).toFixed(2)})`);
    }
 this.html(E.kills, `淋湿 <b>${s.me.kills}</b>`);
    const t = sim.timer(), mm = `${Math.floor(t.t / 60)}:${String(Math.floor(t.t % 60)).padStart(2, '0')}`;
    this.html(E.timer, !t.what ? '' : t.what === 'move' ? `<b class="go">巡查范围缩小中 ${mm}</b>${s.outside > 0 ? `<span>离安全区 ${Math.ceil(s.outside)} 米</span>` : ''}` : sim.time < ZONE.steps[0].at ? '' : `<b>${mm} 后缩小</b>`);
    this.on(E.hat, 'has', f.hat > 0); this.icon(E.hat, f.hat ? `hat${f.hat}` as ItemKey : null); this.css(E.hat.querySelector<HTMLElement>('q')!, 'height', f.hat ? `${f.hatHp / HAT[f.hat].hp * 100 | 0}%` : '0');
    this.on(E.coat, 'has', f.coat > 0); this.icon(E.coat, f.coat ? `coat${f.coat}` as ItemKey : null); this.css(E.coat.querySelector<HTMLElement>('q')!, 'height', f.coat ? `${f.coatHp / COAT[f.coat].hp * 100 | 0}%` : '0');
    this.on(E.bag, 'open', this.bagOpen); const bg = this.root.querySelector<HTMLElement>('.bt-worn .w:nth-child(3)')!; this.on(bg, 'has', f.bag > 0); this.icon(bg, f.bag ? `bag${f.bag}` as ItemKey : null);
    const best = sim.bestHeal(f) ?? (['towel', 'dryer', 'clinic', 'tea'] as const).find((h) => f.heals[h]) ?? null;
    this.icon(E.qheal, best ? `h:${best}` : null); this.txt(E.qheal.querySelector('b')!, best ? String(f.heals[best]) : ''); this.on(E.qheal, 'none', !best); this.on(E.qheal, 'want', !!best && f.hp < 60);
    for (const id of ['balloon', 'chalk'] as const) { const e = E[`q${id}`], n = f.throws[id]; this.icon(e, n ? `t:${id}` : null); this.txt(e.querySelector('b')!, n ? String(n) : ''); this.on(e, 'none', !n); }
    this.on(this.root, 'ground', s.phase === 'ground'); this.on(this.root, 'air', s.phase === 'plane' || s.phase === 'air'); this.on(this.root, 'watching', s.phase === 'watch'); this.on(this.root, 'ended', s.phase === 'end');
    this.on(E.alt, 'hidden', s.phase !== 'air'); if (s.phase === 'air') this.html(E.alt, `离地 <b>${Math.max(0, Math.round(s.height))}</b> 米`);
    this.txt(E.prompt, s.prompt); this.on(E.prompt, 'hidden', !s.prompt);
    if (this.touch) {
      this.txt(E.bact, s.act); this.on(E.bact, 'hidden', !s.act); this.txt(E.bdoor, s.door); this.on(E.bdoor, 'hidden', !s.door);
      this.on(E.bscope, 'hidden', !g || sim.sights(f, g).length < 2);
    }
    this.nearList(s); if (this.bagOpen) this.bagPage(s);
  }
  private row(k: ItemKey, n: number, extra: string, more = '') {
    return `<div class="it" style="--r:${RANK[itemRank(k)]}" ${extra}><i class="ic" style="background-position:${this.ipos(k)}"></i><span>${esc(itemName(k))}</span>${n > 1 ? `<b>${n}</b>` : ''}${more}</div>`;
  }
  private nearList(s: HudState) {
    const l = s.phase === 'ground' && !this.bagOpen ? s.near.slice(0, this.touch ? 4 : 5) : [], key = l.map((i) => `${i.id}:${i.n}`).join();
    if (key === this.nearKey) return;
    this.nearKey = key;
    this.E.near.innerHTML = l.map((i, n) => this.row(i.key, i.n, `data-id="${i.id}"`, !n && !this.touch ? '<u>F</u>' : '')).join('');
  }
  private bagPage(s: HudState) {
    const f = s.me, key = JSON.stringify([f.ammo, f.heals, f.throws, f.guns, [...f.scopes], f.coat, f.hat, f.bag, s.near.map((i) => i.id + ':' + i.n)]);
    if (key === this.bagKey) return;
    this.bagKey = key;
    const dr = (k: ItemKey) => `<u class="d" data-drop="${k}">丢</u>`, mine: string[] = [], gear: string[] = [];
    f.guns.forEach((g, i) => { if (g) gear.push(this.row(`w:${g.id}`, 1, 'data-gun', i < 2 ? dr(`w:${g.id}`) : '')); });
    if (f.hat) gear.push(this.row(`hat${f.hat}` as ItemKey, 1, '', dr(`hat${f.hat}` as ItemKey))); if (f.coat) gear.push(this.row(`coat${f.coat}` as ItemKey, 1, '', dr(`coat${f.coat}` as ItemKey))); if (f.bag) gear.push(this.row(`bag${f.bag}` as ItemKey, 1, '', dr(`bag${f.bag}` as ItemKey)));
    for (const h of Object.keys(HEALS) as HealId[]) if (f.heals[h]) mine.push(this.row(`h:${h}`, f.heals[h], `data-use="${h}" title="${HEALS[h].note}"`, dr(`h:${h}`)));
    for (const h of Object.keys(THROWS) as ThrowId[]) if (f.throws[h]) mine.push(this.row(`t:${h}`, f.throws[h], '', dr(`t:${h}`)));
    for (const h of Object.keys(AMMO) as (keyof typeof AMMO)[]) if (f.ammo[h]) mine.push(this.row(`a:${h}`, f.ammo[h], '', dr(`a:${h}`)));
    for (const x of f.scopes) if (x > 1) mine.push(this.row(`s:${x}` as ItemKey, 1, ''));
    this.E.bag.innerHTML = `<div class="x">×</div><section><h4>附近</h4>${s.near.map((i) => this.row(i.key, i.n, `data-id="${i.id}"`)).join('') || '<p>附近没有东西</p>'}</section>
      <section><h4>背包 <small>${BAG[f.bag].name || '没有书包'} · 点物品使用</small></h4>${mine.join('') || '<p>空的</p>'}</section><section><h4>身上</h4>${gear.join('')}</section>`;
  }
  setBag(on: boolean) { this.bagOpen = on; this.bagKey = ''; this.on(this.E.bag, 'hidden', !on); }

  watching(name: string | null) { this.on(this.E.watch, 'hidden', !name); if (name) this.html(this.E.watch, `正在观战 <b>${esc(name)}</b><span>${this.touch ? '点这里换人' : '点鼠标左键换人 · 按 Tab 离开'}</span>`); }
  result(o: Score | null, over = false) {
    this.on(this.E.end, 'hidden', !o);
    if (!o) return;
    this.bannerT = 0; this.E.banner.classList.remove('on');
    const win = o.rank === 1, mm = `${Math.floor(o.time / 60)} 分 ${String(Math.floor(o.time % 60)).padStart(2, '0')} 秒`, up = Math.round(o.up * 10) / 10;
    this.E.end.className = `bt-end ${win ? 'win' : ''}`;
    this.E.end.innerHTML = `<div class="c"><h3>${win ? o.mate ? '放学了，你们俩还是干的' : '放学了，全校只有你还是干的' : o.rank <= o.of / 4 ? '就差一点点' : '回家换身衣服吧'}</h3><div class="r"><b>${o.rank}</b><span>/ ${o.of} ${o.unit}</span></div>
      <p class="s">${MODE_NAME[o.mode]} · 对手${esc(o.level)} · 坚持了 ${mm}</p>${o.by ? `<p>${esc(o.by)}</p>` : ''}
      <ul><li><b>${o.kills}</b>淋湿</li><li><b>${Math.round(o.dealt)}</b>泼水量</li><li><b>${o.acc}%</b>命中率</li><li><b>${o.heads}</b>爆头</li>${o.mate ? `<li><b>${o.helps}</b>救队友</li>` : ''}</ul>${o.mate ? `<p class="s">队友 ${esc(o.mate.name)} 淋湿 ${o.mate.kills} 人</p>` : ''}
      <div class="pt"><div>本局得分<b>${o.pts}</b>${o.best ? '<em>个人最高</em>' : ''}</div><div>社团分<b>${Math.round(o.club * 10) / 10}</b>${up > 0 ? `<em>+${up}</em>` : ''}</div></div>
      <button class="go" data-k="again">再来一局</button><div class="two">${win || over ? '' : '<button data-k="watch">看完这一局</button>'}<button data-k="leave">返回大厅</button></div></div>`;
  }
  clear() {
    for (const h of this.hurts) h.e.remove(); for (const l of this.feedL) l.e.remove();
    this.hurts = []; this.feedL = []; this.wetA = 0; this.bannerT = 0; this.E.banner.className = 'bt-banner'; this.result(null); this.watching(null); this.setBag(false); this.slow = 0; this.sayT = 0; this.on(this.E.tag, 'hidden', true); this.on(this.E.mate, 'hidden', true);
  }
  dispose() { this.root.remove(); if (this.icons) URL.revokeObjectURL(this.icons.url); }
}
