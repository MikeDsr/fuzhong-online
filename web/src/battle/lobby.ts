import * as THREE from 'three';
import './lobby.css';
import battlePic from '../ui/battle.webp';
import type { ClubContext } from '../club';
import { HAIRS, HAIR_COLORS, type Look } from '../profile';
import { LEVELS, NAMES, WEAPONS, type Level, type WeaponId } from './data';
import { Figures } from './figures';
import { planeGeo, toyMaterial } from './models';
import type { OnlineService } from './net';
import { DAYS, MODE_NAME, battleScore, kd, loadBattle, titleOf, type Mode } from './record';
import { fighter, type Fighter } from './sim';

/**
 * The lobby of 和平附中: oneself (and in 双排 the other one) on the 五彩广场 in front of the 教学楼, with everything around to choose how to play.
 * Drawn in the campus itself, so it costs no more than standing there. The ways that need a server (开房间, 匹配, inviting) are here with
 * their places and go through net.ts; as long as that says it is not online they say 暂未开放 and do nothing.
 */
export interface LobbyHooks { start: (mode: Mode, level: Level) => void; leave: () => void; menu: () => void }
type Way = 'alone' | 'room' | 'match';
type Page = 'main' | 'record' | 'rules';
const KEY = 'fz-battle-lobby', STAGE = { x: 46, z: -46 };
const GUNS: WeaponId[] = ['ar', 'smg', 'shotgun', 'dmr', 'sniper', 'pistol'];
const esc = (t: string) => t.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);
const one = (v: number) => String(Math.round(v * 10) / 10), pct = (a: number, b: number) => (b ? `${Math.round(a / b * 100)}%` : '–');
const pick = <T>(l: readonly T[]) => l[Math.floor(Math.random() * l.length)];

export class Lobby {
  mate: { name: string; look: Look } | null = null;
  private root: HTMLElement;
  private mode: Mode = 'solo'; private level: Level = 'normal'; private way: Way = 'alone'; private page: Page = 'main'; private gun: WeaponId = 'ar';
  private sim = { fighters: [] as Fighter[], time: 0 };
  private figures: Figures | null = null;
  private things = new THREE.Group(); private rings: THREE.Mesh[] = []; private plane!: THREE.Mesh; private clean: (() => void)[] = [];
  private turn = 0; private turned = 0; private drag: { id: number; x: number; moved: number } | null = null; private mx = 0; private my = 0; private cx = 0; private cy = 0;
  private y = 0; private wide = 0; private t = 0; private open_ = false; private gone = false;

  constructor(private ctx: ClubContext, private net: OnlineService, private hooks: LobbyHooks, start?: { mode: Mode; level: Level }) {
    try { const o = JSON.parse(localStorage.getItem(KEY) ?? '{}'); if (o.mode === 'duo') this.mode = 'duo'; if (o.level in LEVELS) this.level = o.level; if (o.gun in WEAPONS) this.gun = o.gun; } catch { /* as it is */ }
    if (start) { this.mode = start.mode; this.level = start.level; }
    this.root = document.createElement('div');
    this.root.id = 'lobby'; this.root.className = 'lb';
    document.getElementById('hud')!.appendChild(this.root);
    document.body.classList.add('at-lobby');
    this.build();
  }

  /** The figures on their place; the drawing programs first, behind the cover. */
  async open() {
    const { ctx } = this, P = ctx.player;
    ctx.mouse(true);
    ctx.crowd.hide(false);
    if (P.seat) P.stand();
    this.y = ctx.nav.height(STAGE.x, -STAGE.z);
    P.pos.set(STAGE.x, this.y, STAGE.z); P.vel.set(0, 0, 0); P.shadow.visible = false;
    ctx.minimap.toggle(false);
    this.dress();
    this.people(); this.show();
    this.camera(1);
    if (this.figures) await Promise.race([Promise.all([ctx.shaders(this.figures.group), ctx.shaders(this.things)]), new Promise((r) => setTimeout(r, 6000))]);
    if (this.gone) return;
    this.open_ = true;
    this.root.classList.add('ready');
  }

  /** A ring of water under everybody's feet, a paper plane going round over the square. */
  private dress() {
    const c = document.createElement('canvas'), N = c.width = c.height = 256, x = c.getContext('2d')!;
    const g = x.createRadialGradient(N / 2, N / 2, 40, N / 2, N / 2, 120); g.addColorStop(0, 'rgba(120,215,255,0)'); g.addColorStop(0.8, 'rgba(120,215,255,0.34)'); g.addColorStop(1, 'rgba(120,215,255,0)');
    x.fillStyle = g; x.fillRect(0, 0, N, N);
    x.strokeStyle = 'rgba(255,255,255,0.95)'; x.lineWidth = 5; x.beginPath(); x.arc(N / 2, N / 2, 106, 0, 7); x.stroke();
    x.strokeStyle = '#ffd21e'; x.lineWidth = 9; for (let i = 0; i < 3; i++) { x.beginPath(); x.arc(N / 2, N / 2, 118, i * 2.094, i * 2.094 + 0.75); x.stroke(); }
    const t = new THREE.CanvasTexture(c), m = new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, toneMapped: false }), geo = new THREE.PlaneGeometry(1.36, 1.36).rotateX(-Math.PI / 2), toy = toyMaterial(true);
    t.colorSpace = THREE.SRGBColorSpace;
    for (let i = 0; i < 2; i++) { const o = new THREE.Mesh(geo, m); o.renderOrder = 1; this.rings.push(o); this.things.add(o); }
    this.plane = new THREE.Mesh(planeGeo(), toy); this.plane.scale.setScalar(0.16); this.things.add(this.plane);
    this.ctx.scene.add(this.things);
    this.clean.push(() => { this.things.removeFromParent(); t.dispose(); m.dispose(); geo.dispose(); toy.dispose(); });
  }
  /** Who stands there. */
  private people() {
    const { ctx } = this, me = fighter(0, ctx.profile.name.trim() || '无名同学', false, ctx.profile.look), all = [me];
    if (this.mode === 'duo') { this.mate ??= { name: pick(NAMES), look: { ...ctx.profile.look, ...somebody() } }; all.push(fighter(1, this.mate.name, true, this.mate.look)); }
    for (const f of all) { f.state = 'ground'; f.y = this.y; f.z = STAGE.z; f.bag = 2; }
    if (all[1]) { all[1].guns[0] = { id: 'smg', mag: 1, scope: 1 }; all[1].cur = 0; all[1].z -= 0.35; all[1].bag = 1; }
    this.hold(me);
    this.figures?.dispose();
    this.sim.fighters = all;
    this.figures = new Figures(ctx.scene, this.sim);
  }
  private hold(f: Fighter) { f.guns = [null, null, null]; f.cur = this.gun === 'pistol' ? 2 : 0; f.guns[f.cur] = { id: this.gun, mag: 1, scope: this.gun === 'sniper' ? 6 : this.gun === 'dmr' ? 3 : 1 }; }

  // ---------------------------------------------------------------- the page
  private build() {
    const R = this.root, n = this.ctx.profile.name.trim() || '无名同学';
    R.innerHTML = `<div class="lb-stage"></div>
      <header><button data-do="leave" class="lb-back">返回校园</button><h2>和平附中</h2>
        <nav><button data-page="main">大厅</button><button data-page="record">战绩</button><button data-page="rules">玩法</button></nav>
        <span class="lb-net"></span><button data-do="menu" class="lb-menu">菜单</button></header>
      <div class="lb-me"><img alt="" src="${this.ctx.photo()}" /><div><b>${esc(n)}</b><span></span></div><div class="lb-pts"></div><dl></dl></div>
      <div class="lb-names"></div>
      <aside class="lb-friends"><h3>在线同学</h3><p></p></aside>
      <section class="lb-play">
        <div class="lb-ways"><button data-way="alone" style="--pic:url(${battlePic})"><b>单机开局</b><span>和 NPC 打</span></button><button data-way="room"><b>开房间</b><span>约上朋友</span></button><button data-way="match"><b>匹配</b><span>遇上在线同学</span></button></div>
        <div class="lb-more"></div>
        <button class="lb-go" data-do="go"><i></i><i></i><b></b><span></span></button>
      </section>
      <section class="lb-page hidden"></section>`;
    R.addEventListener('click', (e) => this.click((e.target as HTMLElement).closest<HTMLElement>('button')));
    const s = R.querySelector<HTMLElement>('.lb-stage')!;
    s.addEventListener('pointerdown', (e) => { if (this.drag) return; this.drag = { id: e.pointerId, x: e.clientX, moved: 0 }; try { s.setPointerCapture(e.pointerId); } catch { /* gone */ } });
    s.addEventListener('pointermove', (e) => { const d = this.drag; if (d?.id !== e.pointerId) return; const v = e.clientX - d.x; d.x = e.clientX; d.moved += Math.abs(v); this.turn += v * 0.011; });
    const up = (e: PointerEvent) => {
      if (this.drag?.id !== e.pointerId) return;
      const tap = this.drag.moved < 6 && e.type === 'pointerup'; this.drag = null;
      if (tap) { this.gun = GUNS[(GUNS.indexOf(this.gun) + 1) % GUNS.length]; const f = this.sim.fighters[0]; if (f) { this.hold(f); f.draw = 0.4; } this.save(); this.show(); }
    };
    s.addEventListener('pointerup', up); s.addEventListener('pointercancel', up);
    if (!this.ctx.touch) R.addEventListener('pointermove', (e) => { this.mx = e.clientX / innerWidth - 0.5; this.my = e.clientY / innerHeight - 0.5; });
    this.show();
  }
  private $(q: string) { return this.root.querySelector<HTMLElement>(q)!; }
  private show() {
    const on = this.net.online, s = battleScore(), v = s.best + s.recent, alone = this.way === 'alone';
    this.root.querySelectorAll<HTMLElement>('nav button').forEach((b) => b.classList.toggle('on', b.dataset.page === this.page));
    this.root.querySelectorAll<HTMLElement>('[data-way]').forEach((b) => { b.classList.toggle('on', b.dataset.way === this.way); b.classList.toggle('shut', !on && b.dataset.way !== 'alone'); });
    this.$('.lb-net').textContent = on ? '已连接' : '服务器未开通，单机可玩';
    this.$('.lb-net').classList.toggle('on', on);
    this.$('.lb-me span').textContent = titleOf(v);
    this.$('.lb-pts').innerHTML = `社团分 <b>${one(v)}</b><small>/ 300</small><i style="width:${v / 3}%"></i>`;
    const { solo: A, duo: B } = loadBattle().sum, n = A.games + B.games;
    this.$('.lb-me dl').innerHTML = [['场次', n], ['获胜', A.wins + B.wins], ['K/D', n ? kd(A.kills + B.kills, A.outs + B.outs).toFixed(2) : '–']].map(([a, b]) => `<div><dt>${a}</dt><dd>${b}</dd></div>`).join('');
    this.$('.lb-friends').classList.toggle('hidden', this.page !== 'main');
    this.$('.lb-friends p').textContent = on ? '还没有同学在线' : '服务器开通后，这里会列出同时在线的同学，点名字就能邀请组队。现在暂未开放。';
    // what belongs to the way chosen
    const seg = (k: string, l: [string, string][], v2: string) => `<div class="lb-seg">${l.map(([a, b]) => `<button data-${k}="${a}" class="${a === v2 ? 'on' : ''}">${b}</button>`).join('')}</div>`;
    const modes = seg('mode', [['solo', '单排'], ['duo', '双排']], this.mode);
    this.$('.lb-more').innerHTML = alone ? `<label>队伍</label>${modes}<label>对手</label>${seg('level', (Object.keys(LEVELS) as Level[]).map((k) => [k, LEVELS[k].name]), this.level)}`
      : this.way === 'room' ? `<label>队伍</label>${modes}<label>房间号</label><div class="lb-code"><input ${on ? '' : 'disabled'} inputmode="numeric" maxlength="6" placeholder="朋友给你的 6 位号码" /><button data-do="join" ${on ? '' : 'disabled'}>加入</button></div>`
        : `<label>队伍</label>${modes}<label>组队</label><p>可以先邀请在线同学，再一起排队；人不够时由 NPC 补满 20 人。</p>`;
    const go = this.$('.lb-go') as HTMLButtonElement;
    go.disabled = !alone && !on;
    go.classList.toggle('shut', !alone && !on);
    go.querySelector('b')!.textContent = alone ? '开始游戏' : !on ? '暂未开放' : this.way === 'room' ? '创建房间' : '开始匹配';
    go.querySelector('span')!.textContent = alone ? `${MODE_NAME[this.mode]} · 20 人 · 约 10 分钟` : on ? MODE_NAME[this.mode] : '等联机服务器开通';
    // names over the heads
    const duo = this.mode === 'duo';
    this.$('.lb-names').innerHTML = `<div class="n0"><b>${esc(this.sim.fighters[0]?.name ?? '')}</b><small>${WEAPONS[this.gun].name}</small></div>${duo ? `<div class="n1"><b>${esc(this.mate?.name ?? '')}</b><small>NPC 队友</small><button data-do="other">换一个</button></div>` : '<div class="n1 add"><button data-mode="duo"><i></i>加个队友</button></div>'}`;
    const p = this.$('.lb-page');
    p.classList.toggle('hidden', this.page === 'main');
    this.root.classList.toggle('paged', this.page !== 'main');
    if (this.page === 'record') p.innerHTML = this.record(); else if (this.page === 'rules') p.innerHTML = this.rules();
    this.place();
  }
  private record() {
    const s = loadBattle(), sc = battleScore(s), { solo, duo } = s.sum, sum = { ...solo };
    for (const k of Object.keys(sum) as (keyof typeof sum)[]) sum[k] = k === 'most' ? Math.max(solo[k], duo[k]) : solo[k] + duo[k];
    if (!sum.games) return '<h3>战绩</h3><p class="lb-none">还没有打过。开一局回来，这里就有数了。</p>';
    const rows: [string, (o: typeof sum) => string][] = [['场次', (o) => String(o.games)], ['获胜', (o) => String(o.wins)], ['胜率', (o) => pct(o.wins, o.games)], ['进前四分之一', (o) => pct(o.top, o.games)], ['K/D', (o) => (o.games ? kd(o.kills, o.outs).toFixed(2) : '–')],
      ['淋湿人数', (o) => String(o.kills)], ['单局最多', (o) => String(o.most)], ['命中率', (o) => pct(o.hits, o.shots)], ['爆头率', (o) => pct(o.heads, o.hits)], ['救队友', (o) => String(o.helps)]];
    return `<div class="lb-two"><div><h3>战绩</h3><table><tr><th></th><th>全部</th><th>单排</th><th>双排</th></tr>${rows.map(([n, f]) => `<tr><td>${n}</td><td>${f(sum)}</td><td>${n === '救队友' ? '–' : f(solo)}</td><td>${f(duo)}</td></tr>`).join('')}</table></div>
      <div><h3>社团分 <b>${one(sc.best + sc.recent)}</b> / 300</h3>${sc.parts.map(([n, v, m, how]) => `<div class="lb-part"><b>${n}</b><span>${one(v)} / ${m}</span><i><u style="width:${v / m * 100}%"></u></i><small>${how}</small></div>`).join('')}
      <h3>最近</h3><ol>${s.matches.slice(0, 8).map((m) => { const d = new Date(m.at); return `<li class="${m.win ? 'win' : ''}"><b>第 ${m.rank} 名</b><span>${MODE_NAME[m.mode]} · ${LEVELS[m.level].name} · 淋湿 ${m.kills}</span><em>${m.pts} 分</em><time>${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}</time></li>`; }).join('')}</ol></div></div>`;
  }
  private rules() {
    const T = this.ctx.touch;
    return `<div class="lb-two"><div><h3>怎么玩</h3><p>纸飞机把 20 个人送进校园。跳下去，捡水枪和防水马甲，把别人淋湿，自己尽量干着。年级主任的巡查范围会一圈圈缩小，在圈外会慢慢湿透。留到放学铃响的那个人（或那一队）获胜。</p>
      <h3>双排</h3><p>两人一队，现在队友由 NPC 担任，会跟着你跳伞、搜东西、开火。湿透以后不会马上出局，只是走不动：队友走到旁边${T ? '点“擦干队友”' : '按 F'}，${'6 秒'}就能把人擦干。没人来救，或者两个人都倒下，这队才算出局。自己人的水淋不湿自己人。</p>
      ${T ? '' : `<h3>按键</h3><p class="lb-keys">${['左键 开火', '右键 开镜', 'R 装水', '1 2 3 / 滚轮 换枪', 'F 拾取、跳伞、擦干队友', 'E 开关门', 'C 蹲', 'G 水球', 'T 粉笔灰', 'H 擦干自己', 'X 换瞄准镜', 'B 背包', 'V 换视角', 'M 地图'].map((k) => `<span>${k}</span>`).join('')}</p>`}</div>
      <div><h3>一局怎么算分</h3><p>名次最多 50 分，获胜再加 10 分，每淋湿一个人 5 分（最多 40 分）。对手选普通打 85 折，轻松打 6 折。</p>
      <h3>社团分（300）</h3><p>最高记录占 210：单局最高 × 1.2（120）、K/D（50，到 5 满）、获胜场数（40，到 10 场满）。</p><p>近 ${DAYS} 天占 90：这段时间每一局的得分加起来，每 10 分记 1 分。隔久了不打，这部分会慢慢掉，回来再打就涨回去。</p><p>社团分计入佳贤榜总分。中途离开的一局按离开时的名次算。</p></div></div>`;
  }
  private click(b: HTMLElement | null) {
    if (!b || !this.open_) return;
    const d = b.dataset;
    if (d.page) this.page = d.page as Page;
    else if (d.way) this.way = d.way as Way;
    else if (d.level) this.level = d.level as Level;
    else if (d.mode) { if (d.mode !== this.mode) { this.mode = d.mode as Mode; this.people(); } }
    else if (d.do === 'other') { this.mate = null; this.people(); }
    else if (d.do === 'leave') { this.hooks.leave(); return; }
    else if (d.do === 'menu') { this.hooks.menu(); return; }
    else if (d.do === 'go') { if (this.way === 'alone') { this.save(); this.hooks.start(this.mode, this.level); return; } this.online(this.way === 'room' ? this.net.createRoom(this.mode, this.level) : this.net.match(this.mode)); }
    else if (d.do === 'join') this.online(this.net.joinRoom(this.$('.lb-code input') instanceof HTMLInputElement ? (this.$('.lb-code input') as HTMLInputElement).value : ''));
    this.save(); this.show();
  }
  private online(p: Promise<unknown>) { p.catch((e: Error) => this.ctx.toast(e.message)); }
  private save() { try { localStorage.setItem(KEY, JSON.stringify({ mode: this.mode, level: this.level, gun: this.gun })); } catch { /* not kept */ } }
  /** Esc: back from a page. (Tab opens the menu: main.ts.) */
  key(e: KeyboardEvent) {
    if (e.code === 'Tab' || (e.target as HTMLElement)?.tagName === 'INPUT') return false;
    if (e.code === 'Escape' && this.page !== 'main') { this.page = 'main'; this.show(); return true; }
    return true;
  }

  // ---------------------------------------------------------------- the picture
  private v = new THREE.Vector3();
  private camera(k: number) {
    const C = this.ctx.camera, tall = C.aspect < 1, duo = this.mode === 'duo', w = (duo ? 1 : 0);
    this.wide += (w - this.wide) * k; this.cx += (this.mx - this.cx) * k; this.cy += (this.my - this.cy) * k;
    // the figure left of the middle, clear of the choices on the right; on a phone held upright above them
    const low = !tall && innerHeight < 520, far = tall ? 8.2 + this.wide * 0.6 : (low ? 6 : 4.9) + this.wide * 0.45, side = tall ? 0 : low ? 0.3 : 0.42;
    C.position.set(STAGE.x + side + this.cx * 0.5, this.y + (tall ? 1.15 : 1.2) - this.cy * 0.16, STAGE.z + far);
    C.lookAt(STAGE.x + side + this.cx * 0.1, this.y + (tall ? 0.72 : low ? 1.12 : 1.02), STAGE.z);
    if (C.fov !== 32) { C.fov = 32; C.updateProjectionMatrix(); }
    C.updateMatrixWorld();
  }
  update(dt: number, paused: boolean) {
    if (this.gone) return;
    const { ctx } = this;
    this.t += dt; this.sim.time += dt;
    ctx.crowd.update(dt, ctx.camera, this.v.set(STAGE.x, this.y, STAGE.z), false);
    if (paused || !this.figures) return;
    const k = Math.min(1, dt * 6), [a, b] = this.sim.fighters;
    this.turned += (this.turn - this.turned) * Math.min(1, dt * 10);
    if (!this.drag) this.turn *= Math.exp(-dt * 0.35);                         // (slowly back to the front)
    const s = b ? 0.52 : 0;
    a.x = STAGE.x - s; a.yaw = a.body = Math.PI + (b ? -0.12 : 0.1) + this.turned; a.draw = Math.max(0, a.draw - dt);
    if (b) { b.x = STAGE.x + s + 0.05; b.yaw = b.body = Math.PI + 0.3; }
    // the rings turn, the plane goes round
    this.rings.forEach((r, i) => { const f = this.sim.fighters[i]; r.visible = !!f; if (f) { r.position.set(f.x, this.y + 0.03, f.z); r.rotation.y = this.t * (i ? -0.5 : 0.5); } });
    const p = this.t * 0.34, P = this.plane;
    P.position.set(STAGE.x + Math.cos(p) * 7.5, this.y + 4.1 + Math.sin(p * 2.3) * 0.5, STAGE.z - 6 + Math.sin(p) * 5); this.v.set(Math.sin(p) * 7.5, -Math.cos(p * 2.3) * 0.4, -Math.cos(p) * 5).add(P.position); P.lookAt(this.v); P.rotateZ(-0.35);
    this.camera(k);
    ctx.player.avatar.group.visible = true;
    this.figures.update(dt, ctx.camera, { id: 0, avatar: ctx.player.avatar, hidden: false });
    this.place();
  }
  /** Names where the heads are. */
  private place() {
    const C = this.ctx.camera, H = innerHeight, W = innerWidth;
    [0, 1].forEach((i) => {
      const e = this.root.querySelector<HTMLElement>(`.n${i}`), f = this.sim.fighters[i];
      if (!e) return;
      this.v.set(f?.x || STAGE.x + (innerWidth < innerHeight ? 0.85 : 0.95) * i, this.y + (f ? 1.9 : 1.15), f?.z ?? STAGE.z).project(C);
      e.style.transform = `translate3d(${((this.v.x * 0.5 + 0.5) * W).toFixed(1)}px,${((0.5 - this.v.y * 0.5) * H).toFixed(1)}px,0) translate(-50%,-100%)`;
    });
  }
  dispose() {
    if (this.gone) return;
    this.gone = true; this.ctx.player.avatar.group.visible = true;
    this.figures?.dispose(); this.figures = null;
    for (const f of this.clean) f();
    this.ctx.crowd.hide(false);
    document.body.classList.remove('at-lobby');
    this.root.remove();
  }
}
/** Anybody's looks. */
function somebody(): Partial<Look> { const g = Math.random() < 0.5 ? 'm' : 'f'; return { gender: g, hair: pick(HAIRS[g])[0], hairColor: Math.random() < 0.8 ? 'black' : pick(Object.keys(HAIR_COLORS)) }; }
