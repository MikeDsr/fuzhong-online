import * as THREE from 'three';
import type { ClubContext, ClubGame } from '../club';
import type { Frame } from '../input';
import { Lobby } from './lobby';
import { NoServer } from './net';
import { addMatch, battleScore, matchPoints, type Mode } from './record';
import { parts } from '../npc/body';
import { HAIRS, HAIR_COLORS, type Gender, type Look } from '../profile';
import { Bots } from './bots';
import { Cast } from './cast';
import { HEALS, LEVELS, NAMES, RULES, THROWS, WEAPONS, ZONE, itemName, type HealId, type ItemKey, type Level, type ThrowId } from './data';
import type { Door } from '../world';
import { Figures } from './figures';
import { Fx } from './fx';
import { Hud, type HudState } from './hud';
import { ICON_KEYS, takeIcons } from './icons';
import { BattleNav } from './nav';
import { CROUCH, EYE, Sim, pick, wrap, type Ev, type Fighter, type Item } from './sim';
import { Sound } from './sound';
import { ViewGun } from './viewgun';

/**
 * 和平附中, one's own side of it: keys, buttons, the way one walks, the view over the shoulder and through the sights, the kick of the
 * gun; it feeds the match (sim.ts, bots.ts) and hands what happens to the drawing, the sound and the screen.
 */
const TIPS = ['蹲下来开枪更稳，被水泼到也更难看清你。', '听脚步：地图上的小脚印就是附近有人。', '屋里的抽屉和角落比操场的东西多。', '粉笔灰能挡住所有人的视线，转移时先扔一个。', '圈外会一直被淋，别贪最后一瓶水。', '奶茶补能量：慢慢变干，还跑得更快。', '长管水枪一枪很疼，但打完要等一会儿。'];
const smooth = (t: number) => { t = Math.max(0, Math.min(1, t)); return t * t * (3 - 2 * t); };
const clamp = THREE.MathUtils.clamp;
interface Mark { x: number; z: number; t: number; kind: 'shot' | 'step' }

/** Into the lobby (lobby.ts); from there matches are started, and back there one comes after each. */
export async function startBattle(ctx: ClubContext): Promise<ClubGame> {
  const b = new Battle(ctx);
  try { await b.enter(); } catch (e) { b.leave(); throw e; }
  return b;
}

class Battle implements ClubGame {
  done = false;
  readonly playerPos: THREE.Vector3;
  private nav!: BattleNav; private cast!: Cast; private sim!: Sim; private bots!: Bots;
  private figures!: Figures; private fx!: Fx; private gun!: ViewGun;
  private sound = new Sound(); private hud: Hud;
  private me!: Fighter;
  private mate: Fighter | null = null;                      // 双排: the other one
  private mode: Mode = 'solo'; private level: Level = 'normal';
  private lobby: Lobby | null = null; private stuff: Promise<void> | null = null; private stuffError: unknown = null; private landed0 = false;
  private phase: HudState['phase'] = 'plane';
  private light: boolean;
  private paused = false; private ready = false;
  // hands
  private held = false; private tapT = 0; private fired = false; private rmbT = 0;
  private aimHeld: ThrowId | null = null;
  private lookX = 0; private lookY = 0;
  private jump = false; private act = false; private door = false;
  private fp: boolean;                                      // the view chosen with V
  // recoil: still to come, and to be given back
  private kickP = 0; private kickY = 0; private owed = 0; private sway = 0;
  // the camera
  private dist = 2.4; private side = 0.5; private eyeY = 0; private fov = 70; private shake = 0; private flinch = 0; private run = 0;
  private pivot = new THREE.Vector3(); private dir = new THREE.Vector3(); private right = new THREE.Vector3(); private v = new THREE.Vector3(); private aimAt = new THREE.Vector3(); private e = new THREE.Euler(0, 0, 0, 'YXZ');
  private near: Item[] = []; private nearT = 0; private autoT = 0; private bans = new Set<number>();
  private marks: Mark[] = [];
  private watchId = -1; private endT = -1; private shown = false; private heads = 0; private hot = false; private hotT = 0; private doorName = '';
  private rise = 0;                                  // the view still comes up after the landing
  private baseFov: number; private baseNear: number; private before: { pos: THREE.Vector3; yaw: number; pitch: number; fp: boolean; doors: number[]; shadow: boolean };
  private off: (() => void)[] = [];

  constructor(private ctx: ClubContext) {
    const p = ctx.player;
    this.playerPos = p.pos;
    this.light = ctx.tier.tier === 'low' || ctx.touch;
    this.fp = p.firstPerson;
    this.baseFov = ctx.camera.fov; this.baseNear = ctx.camera.near;
    this.before = { pos: p.pos.clone(), yaw: p.yaw, pitch: p.pitch, fp: p.firstPerson, doors: ctx.world.doors.map((d) => d.target), shadow: p.shadow.visible };
    document.body.classList.add('at-battle');
    this.hud = new Hud(ctx.touch, {
      pick: (id) => { const i = this.near.find((o) => o.id === id); if (i) this.take(i); }, drop: (k) => this.drop(k), use: (h) => this.use(h), heal: () => this.heal(), slot: (i) => this.slot(i), scope: () => this.scope(),
      bag: () => this.bag(!this.hud.bagOpen), again: () => void this.match(), leave: () => void this.toLobby(), watch: () => this.watch(),
      fire: (on) => this.trigger(on), aim: () => { this.setAim(!this.me.aiming); }, jump: () => { this.jump = true; }, crouch: () => this.crouch(), reload: () => this.sim.reload(this.me), act: () => { this.act = true; }, door: () => { this.door = true; },
      throwing: (id, on) => this.throwing(id, on), look: (x, y) => { this.lookX += x; this.lookY += y; },
    });
    this.hud.root.classList.add('hidden');
    const cv = ctx.renderer.domElement, listen = (t: EventTarget, k: string, f: (e: never) => void, o?: AddEventListenerOptions) => { t.addEventListener(k, f as EventListener, o); this.off.push(() => t.removeEventListener(k, f as EventListener, o)); };
    if (!ctx.touch) {
      const locked = () => document.pointerLockElement === cv;
      listen(cv, 'mousedown', (e: MouseEvent) => {
        if (!locked() || !this.ready || this.lobby) return;
        if (e.button === 0) { if (this.phase === 'watch') this.nextWatched(); else this.trigger(true); }
        if (e.button === 2) { this.rmbT = performance.now(); this.setAim(!this.me.aiming); }
      });
      listen(window, 'mouseup', (e: MouseEvent) => { if (e.button === 0) this.trigger(false); if (e.button === 2 && this.me?.aiming && performance.now() - this.rmbT > 230) this.setAim(false); });
      listen(cv, 'contextmenu', (e: Event) => e.preventDefault());
      listen(cv, 'wheel', (e: WheelEvent) => { if (locked() && this.ready) this.cycle(e.deltaY > 0 ? 1 : -1); }, { passive: true });
      listen(window, 'blur', () => { this.trigger(false); this.aimHeld = null; });
    }
  }

  // ---------------------------------------------------------------- the lobby
  /** Whether the mouse is needed for something on the page now (main.ts does not take it then). */
  get freeMouse() { return !!this.lobby || this.shown || this.hud.bagOpen; }
  /** In a match: the menu offers the way back to the lobby (main.ts). */
  get inMatch() { return !this.lobby && this.ready; }
  get idle() { return this.lobby ? 'lobby' : this.ready || this.warming ? '' : 'hidden'; }
  private warming = false;
  async enter() {
    this.ctx.keys((e, down) => this.key(e, down));
    await this.openLobby();
    // everything a match needs comes in behind the lobby
    this.stuff = this.prepare().catch((e) => { this.stuffError = e; });
  }
  /** Out of a match (or its scores), back to the lobby. */
  async toLobby() {
    if (!this.ready || this.lobby) return;
    this.ready = false; this.giveUp(); this.endMatch(); this.paused = false;
    this.hud.clear(); this.hud.root.classList.add('hidden');
    this.ctx.minimap.overlay = null; this.ctx.minimap.toggle(false); this.gun.root.visible = false;
    this.ctx.world.doors.forEach((d, i) => { d.target = this.before.doors[i] ?? 0; });
    await this.openLobby({ mode: this.mode, level: this.level });
  }
  private openLobby(as?: { mode: Mode; level: Level }) {
    this.lobby = new Lobby(this.ctx, new NoServer(), { start: (mode, level) => { this.mode = mode; this.level = level; void this.match(); }, leave: () => this.leave(), menu: () => this.ctx.menu() }, as);
    return this.lobby.open();
  }
  private starting = false;
  /** A match with what was chosen in the lobby, or another one like the last. */
  private async match() {
    if (this.starting || this.done) return;
    this.starting = true; this.ready = false;
    this.hud.root.classList.remove('hidden');
    this.hud.clear(); this.hud.load('正在打开校门…', 0.03, pick(TIPS));
    const mate = this.lobby?.mate ?? this.mateLook;
    this.lobby?.dispose(); this.lobby = null; this.mateLook = mate; this.shown = false;
    this.ctx.mouse(false);                                                    // (while the click still counts: later the browser may refuse)
    this.endMatch();
    this.ctx.crowd.hide(true);
    try {
      await this.stuff;
      if (this.stuffError) throw this.stuffError;
      if (this.done) return;
      await this.begin();
    } catch (e) { console.error(e); this.starting = false; this.leave(); this.ctx.toast('和平附中没能开局：有文件没下载成功，请刷新页面再进'); return; }
    this.starting = false;
    if (this.done) return;
    this.hud.load(null); this.ready = true; this.warming = false;
    this.ctx.minimap.overlay = (c, at, m, dpr, full) => this.map(c, at, m, dpr, full);
    if (!document.pointerLockElement) this.ctx.mouse(false);
  }
  private mateLook: { name: string; look: Look } | null = null;

  // ---------------------------------------------------------------- before the match
  private async prepare() {
    const { ctx, hud } = this;
    void this.sound.open(ctx.breathe);
    // the buildings must be there: one walks and shoots in them
    let there = false;
    const t0 = performance.now();
    void ctx.insides.then(() => { there = true; });
    while (!there) { await new Promise((r) => setTimeout(r, 120)); if (this.done) return; const s = (performance.now() - t0) / 1000; hud.load('正在布置各栋楼的室内…', 0.05 + 0.5 * (1 - Math.exp(-s / 12))); }
    if (ctx.world.failed.size) throw new Error('without insides: ' + [...ctx.world.failed]);      // (behind the doors would be holes)
    hud.load('正在发水枪…', 0.6);
    this.nav = await BattleNav.load(ctx.nav, ctx.file);
    await ctx.breathe();
    if (this.done) return;                                                    // (gone from the lobby meanwhile)
    this.cast = new Cast(ctx.world);
    const icons = await takeIcons(ctx.renderer, ctx.breathe);
    if (this.done) { URL.revokeObjectURL(icons.url); return; }
    hud.setIcons(icons);
    hud.load('正在擦亮瞄准镜…', 0.72);
    this.gun = new ViewGun(ctx.scene, parts(ctx.profile.look.gender, ctx.profile.look.hair, 'uniform'));
    this.gun.root.visible = false;
    ctx.camera.layers.enable(1);
  }

  /** A new match. */
  private async begin() {
    const { ctx } = this;
    this.cast.refresh();
    const duo = this.mode === 'duo', sim = this.sim = new Sim(this.nav, this.cast, this.level, duo ? 2 : 1);
    this.me = sim.add(ctx.profile.name.trim() || '无名同学', false, ctx.profile.look);
    const names = [...NAMES].sort(() => Math.random() - 0.5);
    this.mate = null;
    if (duo) { const m = this.mateLook ?? { name: names[0], look: randomLook() }; this.mate = sim.add(m.name, true, m.look); names.splice(names.indexOf(m.name), 1); }
    for (let i = sim.fighters.length; i < RULES.players; i++) sim.add(names[i % names.length], true, randomLook());
    sim.hurt = LEVELS[this.level].hurt;
    this.warming = true;                                                      // (from here on its things must be drawn once)
    await ctx.breathe();
    if (this.done) return;                                                    // (left meanwhile: nothing to clear away yet)
    this.bots = new Bots(sim);
    this.live = true;
    this.figures = new Figures(ctx.scene, sim);
    this.fx = new Fx(ctx.scene, sim, this.light);
    await this.figures.warm(ctx.breathe); await this.fx.warm(ICON_KEYS, ctx.breathe);
    if (this.done) return;
    // every drawing program and every shape on the graphics card before the first shot
    this.hud.load('正在折纸飞机…', 0.85);
    this.fx.show(true); this.fx.show(true, this.figures.group);
    this.gun.root.visible = true;
    await Promise.race([Promise.all([ctx.shaders(this.fx.group), ctx.shaders(this.figures.group), ctx.shaders(this.gun.root)]), new Promise((r) => setTimeout(r, 9000))]);
    this.hud.load('正在登机…', 0.96);
    for (let i = 0; i < 3; i++) await new Promise((r) => setTimeout(r, 60));
    this.fx.show(false); this.fx.show(false, this.figures.group);
    this.gun.root.visible = false;
    if (this.done) return;                                                    // (left meanwhile)
    sim.emit = (e) => this.event(e);
    sim.door = (x, y, z) => { for (const d of ctx.world.doors) if (d.target < 0.5 && Math.abs(d.center.x - x) < 1.3 && Math.abs(d.center.z - z) < 1.3 && Math.abs(d.center.y - y - 1) < 1.6) d.target = 1; };
    ctx.world.doors.forEach((d, i) => { d.target = this.before.doors[i] ?? 0; });
    this.phase = 'plane'; this.endT = -1; this.shown = false; this.landed0 = false; this.score = null; this.watchId = -1; this.heads = 0; this.marks = []; this.bans.clear(); this.near = []; this.held = false; this.aimHeld = null; this.run = 0;
    this.kickP = this.kickY = this.owed = this.owedY = 0; this.dist = 20;
    ctx.player.shadow.visible = false; ctx.player.vel.set(0, 0, 0); if (ctx.player.seat) ctx.player.stand();
    ctx.player.yaw = sim.plane.yaw; ctx.player.pitch = -0.32;
    this.hud.clear();
    this.hud.banner(duo ? '和平附中 · 双排' : '和平附中', duo ? `纸飞机已经进校，${this.mate!.name} 会跟着你跳` : '纸飞机已经进校，选个地方跳下去', 5);
    this.sound.play('bell', 0.5);
  }
  private endMatch() { this.sound.air(0); if (this.live) { this.live = false; this.fx.dispose(); this.figures.dispose(); } if (this.sim) this.sim.emit = () => {}; }
  private live = false;

  // ---------------------------------------------------------------- keys and buttons
  private key(e: KeyboardEvent, down: boolean): boolean {
    if (!down) { if (e.code === 'KeyG' && this.aimHeld === 'balloon') this.throwing('balloon', false); if (e.code === 'KeyT' && this.aimHeld === 'chalk') this.throwing('chalk', false); return false; }
    if (this.lobby) return this.lobby.key(e);
    if (!this.ready) return e.code !== 'Tab';
    const mine = ['KeyF', 'KeyE', 'KeyR', 'KeyC', 'KeyG', 'KeyT', 'KeyH', 'KeyX', 'KeyB', 'KeyV', 'KeyQ', 'ControlLeft', 'Digit1', 'Digit2', 'Digit3', 'Digit4', 'Digit5', 'Digit6', 'Digit7'].includes(e.code);
    if (!mine) return false;
    e.preventDefault();
    if (e.repeat) return true;
    switch (e.code) {
      case 'KeyF': this.act = true; break;
      case 'KeyE': this.door = true; break;
      case 'KeyR': this.sim.reload(this.me); break;
      case 'KeyC': case 'ControlLeft': this.crouch(); break;
      case 'KeyG': this.throwing('balloon', true); break;
      case 'KeyT': this.throwing('chalk', true); break;
      case 'KeyH': this.heal(); break;
      case 'KeyX': this.scope(); break;
      case 'KeyB': this.bag(!this.hud.bagOpen); break;
      case 'KeyV': this.fp = !this.fp; break;
      case 'Digit1': case 'Digit2': case 'Digit3': this.slot(Number(e.code.slice(-1)) - 1); break;
      case 'Digit4': this.use('towel'); break; case 'Digit5': this.use('dryer'); break; case 'Digit6': this.use('clinic'); break; case 'Digit7': this.use('tea'); break;
    }
    return true;
  }
  private trigger(on: boolean) {
    if (on && this.aimHeld) { this.throwing(this.aimHeld, false); return; }
    if (on && this.phase !== 'ground') return;
    this.held = on; this.fired = false;
    if (on) this.tapT = 0.16;                                                  // (a click a moment too early still counts)
  }
  private setAim(on: boolean) {
    const f = this.me;
    if (!f || this.phase !== 'ground' || on === f.aiming) return;
    if (on && !this.fp) {
      // from over the shoulder to the eye: onto what was in the middle before
      const c = this.ctx.camera, h = this.cast.first(c.position.x, c.position.y, c.position.z, this.dir.x, this.dir.y, this.dir.z, 200), d = h ? h.d : 200;
      this.v.copy(c.position).addScaledVector(this.dir, d).sub(this.pivot);
      if (this.v.length() > 5) { this.ctx.player.yaw = Math.atan2(-this.v.x, -this.v.z); this.ctx.player.pitch = Math.asin(clamp(this.v.y / this.v.length(), -1, 1)); }
    }
    f.aiming = on;
    if (on && f.heal) f.heal = null;
  }
  private slot(i: number) { if (this.phase === 'ground' && this.sim.swap(this.me, i)) { this.sound.play('swap', 0.5); this.held = false; } }
  private cycle(d: number) { const f = this.me; for (let n = 1; n < 3; n++) { const i = (f.cur + d * n + 6) % 3; if (f.guns[i]) { this.slot(i); return; } } }
  private crouch() { if (this.phase === 'ground') this.me.crouched = !this.me.crouched; }
  private scope() {
    const f = this.me, g = this.sim.gun(f);
    if (!g) return;
    const l = this.sim.sights(f, g).slice().sort((a, b) => a - b);
    if (l.length < 2) return;
    g.scope = l[(l.indexOf(g.scope) + 1) % l.length];
    this.sound.play('swap', 0.35, 1.3); this.hud.note(g.scope === 1 ? '红点镜' : `${g.scope} 倍镜`);
  }
  private use(h: HealId) {
    const f = this.me;
    if (f.heal?.id === h) { f.heal = null; return; }
    if (!f.heals[h]) { this.hud.note(`没有${HEALS[h].name}了`); return; }
    if (!this.sim.use(f, h)) this.hud.note(h === 'tea' ? '现在不需要奶茶' : f.hp >= HEALS[h].to ? `${HEALS[h].name}只能擦到 ${HEALS[h].to}` : '现在用不了'); else f.aiming = false;
  }
  private heal() {
    const f = this.me;
    if (this.phase !== 'ground') return;
    if (f.heal) { f.heal = null; return; }
    const h = this.sim.bestHeal(f);
    if (h) this.use(h); else this.hud.note(f.hp >= 90 ? '现在很干爽' : '没有合适的东西擦干');
  }
  private throwing(id: ThrowId, on: boolean) {
    if (on) { if (this.phase === 'ground' && this.me.throws[id] && !this.aimHeld) { this.aimHeld = id; this.me.aiming = false; } else if (!this.me.throws[id]) this.hud.note(`没有${THROWS[id].name}`); return; }
    if (this.aimHeld !== id) return;
    this.aimHeld = null; this.fx.aim(null);
    const o = this.toss();
    this.sim.throw(this.me, id, o.x, o.y, o.z, o.vx, o.vy, o.vz);
  }
  private toss() {
    const p = this.pivot, d = this.dir, r = this.right, sp = 15.5;
    const o = { x: p.x + r.x * 0.24 + d.x * 0.2, y: p.y + 0.08, z: p.z + r.z * 0.24 + d.z * 0.2 };
    if (!this.cast.clear(p.x, p.y, p.z, o.x, o.y, o.z)) { o.x = p.x; o.y = p.y; o.z = p.z; }
    return { ...o, vx: d.x * sp + this.me.mx * this.me.speed * 0.5, vy: d.y * sp + 3.2, vz: d.z * sp + this.me.mz * this.me.speed * 0.5 };
  }
  private bag(on: boolean) {
    if (on && (this.phase !== 'ground' || this.me.state !== 'ground')) return;
    this.hud.setBag(on); this.ctx.mouse(on);
    if (on) { this.held = false; this.me.aiming = false; }
  }
  /** 双排: dries the other one off, or stops doing it. */
  private help() {
    const { sim, me, mate } = this;
    if (me.help >= 0) { me.help = -1; return true; }
    if (!sim.canHelp(me, mate)) return false;
    me.aiming = false; this.held = false; this.speed = 0;
    return sim.help(me, mate);
  }
  private take(i: Item) { if (Math.hypot(i.x - this.me.x, i.z - this.me.z) < RULES.reach + 0.4) { if (!this.sim.take(this.me, i)) this.hud.note(i.key.startsWith('s:') ? '已经有这个倍镜了' : '背包装不下了'); this.nearT = 0; } }
  private drop(k: ItemKey) { const n = this.sim.drop(this.me, k); if (n >= 0) { this.bans.add(n); if (k.startsWith('w:')) this.bans.add(n - 1); this.sound.play('throw', 0.3); this.nearT = 0; } }

  // ---------------------------------------------------------------- what happens
  private event(e: Ev) {
    const me = this.me, S = this.sound, cam = this.ctx.camera.position, far = (x: number, z: number) => Math.hypot(x - cam.x, z - cam.z), own = (f: Fighter | null) => f === me;
    switch (e.t) {
      case 'shot': {
        this.bots.hear(e.x, e.y, e.z, e.f.id, e.w.sound);
        if (own(e.f)) S.play(e.w.id, 0.75); else {
          S.at(e.w.id, e.x, e.y, e.z, 1, e.w.sound * 1.7);
          if (Math.hypot(e.x - me.x, e.z - me.z) < e.w.sound) this.mark(e.x, e.z, 'shot');
        }
        break;
      }
      case 'dry': if (own(e.f)) { S.play('dry', 0.6); this.hud.note(me.ammo[WEAPONS[me.guns[me.cur]!.id].ammo] ? this.ctx.touch ? '该装水了' : '按 R 装水' : '没有水了'); } break;
      case 'splash': { const d = far(e.x, e.z); this.fx.splash(e.x, e.y, e.z, e.nx, e.ny, e.nz, e.big, e.on === 'world', d); if (e.on !== 'body') S.at('splash', e.x, e.y, e.z, 0.5, 32); break; }
      case 'hit':
        if (own(e.by) && !own(e.f)) { this.hud.hit(e.part === 'head' ? 'head' : e.shield ? 'shield' : 'body'); S.play(e.part === 'head' ? 'head' : 'hit', e.part === 'head' ? 0.5 : 0.32); if (e.part === 'head') this.heads++; }
        if (own(e.f)) { this.hud.hurt(e.by?.x ?? e.x, e.by?.z ?? e.z, e.dmg); S.play('hurt', 0.6); this.flinch = Math.min(1, this.flinch + e.dmg / 40); }
        S.at('body', e.x, e.y, e.z, 0.7, 40);
        break;
      case 'out': {
        this.fx.soak(e.f.x, e.f.y, e.f.z); S.at('out', e.f.x, e.f.y, e.f.z, 0.7, 60);
        this.hud.feed(e.by?.name ?? '', e.f.name, e.how === 'zone' ? '在巡查范围外湿透了' : e.how || '湿透了', e.head, own(e.by) || own(e.f));
        if (own(e.by) && !own(e.f)) { this.hud.hit('out'); this.hud.banner(`淋湿了 ${e.f.name}`, `第 ${me.kills} 个${e.head ? ' · 爆头' : ''}`, 2.4, 'kill'); S.play('out', 0.5); }
        if (own(e.f)) { this.drop0(); this.watchId = this.mate && this.mate.state !== 'out' ? this.mate.id : e.by ? e.by.id : -1; if (this.watchId === this.mate?.id) this.watchT = 1.8; this.outBy = e.by ? `被 ${e.by.name} 用${e.how === 'zone' ? '巡查' : e.how}淋湿了` : e.how === 'zone' ? '在巡查范围外湿透了' : `被自己的${e.how}淋湿了`; }
        break;
      }
      case 'down': {
        this.fx.soak(e.f.x, e.f.y, e.f.z); S.at('out', e.f.x, e.f.y, e.f.z, 0.55, 50);
        this.hud.feed(e.by?.name ?? '', e.f.name, `${e.how === 'zone' ? '在巡查范围外淋透了' : e.how || '淋透了'} · 走不动`, e.head, own(e.by) || e.f.team === me.team);
        if (own(e.by) && !own(e.f)) { this.hud.hit('out'); this.hud.banner(`${e.f.name} 走不动了`, '队友还能把他擦干', 2, 'kill'); S.play('out', 0.4); }
        if (own(e.f)) { this.drop0(); this.hud.banner('你湿透了，走不动', `${this.mate!.name} 正赶过来，先爬到掩体后面`, 3.5); }
        else if (e.f === this.mate) { this.hud.banner(`${e.f.name} 走不动了`, this.ctx.touch ? '走到旁边，点“擦干队友”' : '走到旁边按 F 帮忙擦干', 3.5); S.play('warn', 0.4); }
        break;
      }
      case 'helping': S.at('reload', e.f.x, e.f.y + 1, e.f.z, 0.4, 14, 0.7); break;
      case 'helped': S.at('reloaded', e.f.x, e.f.y + 1, e.f.z, 0.7, 20); if (own(e.who)) { S.play('heal', 0.5); this.hud.banner('又能走了', '先找地方擦干', 2.4); } else if (own(e.f)) { S.play('heal', 0.4); this.hud.note(`${e.who.name} 又能走了`); } break;
      case 'team': if (e.team === me.team) { this.endT = this.phase === 'watch' ? 1.4 : 1.6; } break;
      case 'spot': { const d = (Math.atan2(me.x - e.foe.x, e.foe.z - me.z) * 57.29578 + 540) % 360, m = Math.hypot(e.foe.x - me.x, e.foe.z - me.z); this.hud.say(e.f.name, `${DIRS[Math.round(d / 45) % 8]}边 ${Math.round(m / 5) * 5} 米有人`); this.mark(e.foe.x, e.foe.z, 'shot'); break; }
      case 'throw': S.at('throw', e.f.x, e.f.y + 1.5, e.f.z, 0.5, 18); break;
      case 'burst': this.fx.burst(e.x, e.y, e.z, e.id === 'balloon'); S.at(e.id === 'balloon' ? 'burst' : 'chalk', e.x, e.y, e.z, 1, 90); if (e.id === 'balloon') { this.shake = Math.max(this.shake, 1 - Math.hypot(e.x - cam.x, e.y - cam.y, e.z - cam.z) / 16); this.bots.hear(e.x, e.y, e.z, -1, 60); } break;
      case 'reload': S.at('reload', e.f.x, e.f.y + 1.2, e.f.z, own(e.f) ? 0.7 : 0.4, 14, 1.6 / Math.max(0.8, Math.min(2, e.time))); break;
      case 'reloaded': S.at('reloaded', e.f.x, e.f.y + 1.2, e.f.z, own(e.f) ? 0.7 : 0.4, 14); break;
      case 'pick': if (own(e.f)) { S.play(e.key.startsWith('w:') ? 'weapon' : 'pick', 0.45); this.hud.note(`拾取 ${itemName(e.key)}${e.n > 1 ? ` ×${e.n}` : ''}`); } break;
      case 'step': {
        if (own(e.f)) S.play('step', (e.run ? 0.34 : 0.2) * (1 - me.crouch * 0.6), 0.95); else {
          const reach = e.f.crouched ? 6 : e.run ? 30 : 17, d = Math.hypot(e.f.x - me.x, e.f.z - me.z);
          S.at('step', e.f.x, e.f.y, e.f.z, 0.9, reach);
          if (d < reach * 0.9 && me.state === 'ground' && Math.abs(e.f.y - me.y) < 8) this.mark(e.f.x, e.f.z, 'step');
        }
        break;
      }
      case 'open': S.at('umbrella', e.f.x, e.f.y + 2, e.f.z, 0.8, 50); break;
      case 'land': S.at('step', e.f.x, e.f.y, e.f.z, 1, 25, 0.7); if (own(e.f)) this.landed(1); break;
      case 'healing': if (own(e.f)) S.play('throw', 0.25, 0.8); break;
      case 'healed': if (own(e.f)) { S.play('heal', 0.4); this.hud.note(`${HEALS[e.id].name}用完了`); } break;
      case 'zone': if (e.phase === 'call') { S.play('bell', 0.55); this.hud.banner(e.text, e.step ? '看地图上的白圈' : '白圈是安全区，记得进圈', 4); } else if (e.phase === 'move') { S.play('warn', 0.5); this.hud.banner(e.text, '', 3); } break;
      case 'drop': this.hud.banner('加餐箱正在空投', '跟着橙色的烟走，里面有好东西', 3.5); S.play('pick', 0.5, 0.6); break;
      case 'dropped': S.at('burst', e.crate.x, e.crate.y, e.crate.z, 0.5, 60, 0.6); break;
      case 'end': if (e.team === me.team) { this.endT = 1.8; S.play('win', 0.7); this.hud.banner('放学铃响了', this.mate ? '全校只有你们俩还是干的' : '全校只有你还是干的', 3); } else if (this.phase === 'watch') this.endT = 1.2; break;
    }
  }
  private outBy = ''; private watchT = 0;
  /** Hands off everything: soaked. */
  private drop0() { const me = this.me; me.aiming = false; this.held = false; this.aimHeld = null; this.speed = 0; this.fx.aim(null); if (this.hud.bagOpen) this.bag(false); }
  private mark(x: number, z: number, kind: Mark['kind']) { const o = this.marks.find((k) => k.kind === kind && Math.hypot(k.x - x, k.z - z) < 5); if (o) { o.x = x; o.z = z; o.t = 0; } else { if (this.marks.length > 24) this.marks.shift(); this.marks.push({ x, z, t: 0, kind }); } }
  private landed(hard: number) { this.gun.land(); this.figures.anims[this.me.id].land = Math.min(1, hard); this.shake = Math.max(this.shake, 0.18 * hard); }

  /** Into the book: once per match; the place is the team's. */
  private book(rank: number, win: boolean) {
    if (this.score) return;
    const f = this.me, sim = this.sim, of = RULES.players / sim.size;
    const m = { at: Date.now(), mode: this.mode, level: this.level, rank, of, win, out: f.state === 'out' || f.state === 'down' || !win, kills: f.kills, dealt: Math.round(f.dealt), shots: f.shots, hits: Math.min(f.hits, f.shots), heads: this.heads, time: Math.round(f.state === 'out' ? f.outT : sim.time), helps: f.helps, pts: 0 };
    m.pts = matchPoints(m);
    const was = battleScore(), s = battleScore(addMatch(m));
    this.score = { rank, of, unit: sim.size > 1 ? '队' : '人', kills: f.kills, dealt: f.dealt, acc: f.shots ? Math.round(m.hits / f.shots * 100) : 0, heads: this.heads, time: m.time, by: win ? '' : this.outBy, best: m.pts > 0 && s.best > was.best + 0.01,
      pts: m.pts, club: s.best + s.recent, up: s.best + s.recent - was.best - was.recent, mate: this.mate ? { name: this.mate.name, kills: this.mate.kills } : null, helps: f.helps, mode: this.mode, level: LEVELS[this.level].name };
    this.ctx.scored();
  }
  /** Left in the middle of it: counts with the place one had then (else leaving would save the K/D). */
  private giveUp() { if (this.sim && this.me && !this.score && this.landed0) this.book(this.me.rank || this.sim.teams, false); }
  /** The scores, once: when the team is out, when it has won, when a watched match is over. */
  private finish() {
    const won = this.sim.over && this.me.rank === 1;
    if (!this.score) this.book(this.me.rank, won);
    if (won || this.sim.over) this.phase = 'end';
    this.shown = true;
    this.hud.watching(null); this.hud.setBag(false);
    this.hud.result(this.score!, this.sim.over);
    this.ctx.minimap.toggle(false);
    this.ctx.mouse(true);
  }
  private score: Parameters<Hud['result']>[0] = null;
  /** On with the match one is out of. */
  private watch() {
    if (this.phase === 'watch' && !this.shown) { this.nextWatched(); return; }
    this.hud.result(null); this.shown = false; this.phase = 'watch'; this.dist = 3;
    if (this.watchId < 0 || this.sim.fighters[this.watchId].state === 'out') this.nextWatched(); else this.hud.watching(this.sim.fighters[this.watchId].name);
    this.ctx.mouse(false);
  }
  private nextWatched() {
    const l = this.sim.fighters, n = l.length;
    for (let i = 1; i <= n; i++) { const f = l[(this.watchId + i + n) % n]; if (f.state !== 'out' && f !== this.me) { this.watchId = f.id; this.hud.watching(f.name); return; } }
  }

  // ---------------------------------------------------------------- every frame
  update(dt: number, fr: Frame) {
    if (this.lobby) { this.lobby.update(dt, this.paused); return; }
    if (!this.ready || this.done) return;
    const { sim, me, ctx } = this, P = ctx.player, C = ctx.camera;
    if (this.paused) { this.draw(0); return; }
    fr.lookDX += this.lookX; fr.lookDY += this.lookY; this.lookX = this.lookY = 0;
    if (this.hud.bagOpen && !ctx.touch) fr.lookDX = fr.lookDY = 0;
    if (fr.jump) this.jump = true;
    // ---- the look
    const zoom = Math.tan(THREE.MathUtils.degToRad(C.fov / 2)) / Math.tan(THREE.MathUtils.degToRad(this.baseFov / 2));
    let sens = 0.0023 * P.sens * Math.pow(zoom, 0.92);
    if (ctx.touch && this.phase === 'ground') sens *= this.assist(dt, Math.hypot(fr.lookDX, fr.lookDY) > 0.5 || this.held);
    const dx = -fr.lookDX * sens, dy = -fr.lookDY * sens;
    P.yaw = wrap(P.yaw + dx); P.pitch = clamp(P.pitch + dy, -1.35, 1.25);
    // just landed: still looking down at the ground from the air, so the view comes up by itself (until one looks around)
    if (this.phase !== 'ground') this.rise = 1; else if (this.rise > 0) { this.rise = Math.abs(dy) > 0.004 ? 0 : this.rise - dt; if (P.pitch < -0.1) P.pitch += (-0.1 - P.pitch) * Math.min(1, dt * 5); }
    if (dx) this.owedY = Math.sign(this.owedY) * Math.max(0, Math.abs(this.owedY) - Math.max(0, -dx * Math.sign(this.owedY)));
    if (dy < 0) this.owed = Math.max(0, this.owed + dy);                         // (pulled down by hand: that much less comes back by itself)
    // the kick arrives over a few hundredths of a second, most of it comes back once one stops
    const g = sim.gun(me), w = g ? WEAPONS[g.id] : null, k = Math.min(1, dt * 30), up = this.kickP * k, sd = this.kickY * k;
    this.kickP -= up; this.kickY -= sd; P.pitch = Math.min(1.25, P.pitch + up); P.yaw = wrap(P.yaw + sd);
    if (w && sim.time - me.shotT > clamp(60 / w.rpm * 0.8, 0.09, 0.2) && (this.owed > 0 || this.owedY)) { const q = Math.min(1, dt * w.settle), b = this.owed * q, y = this.owedY * q; this.owed -= b; P.pitch -= b; this.owedY -= y; P.yaw = wrap(P.yaw - y); }
    me.yaw = P.yaw; me.pitch = P.pitch;

    // ---- the way
    if (me.state === 'plane') this.fly();
    else if (me.state === 'dive' || me.state === 'glide') this.air(dt, fr);
    else if (me.state === 'ground') { this.landed0 = true; this.walk(dt, fr); } else if (me.state === 'down') this.crawl(dt, fr);
    this.jump = false;
    sim.update(dt); this.bots.update(dt, this.light ? 1 : 1.5); this.lanes();
    if (me.state !== 'ground' && me.state !== 'down' && me.state !== 'out') P.pos.set(me.x, me.y, me.z);
    if (this.phase !== 'end' && this.phase !== 'watch') this.phase = me.state === 'plane' ? 'plane' : me.state === 'ground' || me.state === 'down' || me.state === 'out' ? 'ground' : 'air';
    for (const m of this.marks) m.t += dt;
    if (this.marks.length && this.marks[0].t > 3) this.marks = this.marks.filter((m) => m.t < 3);
    if (this.endT > 0 && (this.endT -= dt) <= 0) this.finish();
    // out, but the other one still stands: looking on over their shoulder
    if (this.watchT > 0 && (this.watchT -= dt) <= 0 && this.phase === 'ground' && me.state === 'out' && this.mate && this.mate.state !== 'out') { this.phase = 'watch'; this.dist = 3; this.watchId = this.mate.id; this.hud.watching(this.mate.name); }
    if (this.phase === 'watch' && !this.shown && this.watchId >= 0 && sim.fighters[this.watchId].state === 'out' && !sim.over && sim.time - sim.fighters[this.watchId].outT > 1.5) this.nextWatched();

    this.view(dt);
    if (this.phase === 'ground' && me.state === 'ground') { this.shoot(dt); this.reachFor(dt); if (this.aimHeld) this.fx.aim(this.toss()); }
    this.act = this.door = false;                                               // (only now: reachFor() needs them)
    this.draw(dt, dx + sd, dy + up);
  }

  /** The gates in the 图书馆 let everybody through (annex.ts turnGates knows only the player). */
  private lanes() {
    const l = this.gates ??= this.ctx.world.doors.filter((d) => d.label === '闸机');
    if (!l.length) return;
    const c = l[0].center;
    for (const f of this.sim.fighters) {
      if (!f.bot || f.state !== 'ground' || Math.abs(f.x - c.x) > 1.7 || Math.abs(f.y - c.y) > 1.8) continue;
      for (const d of l) if (Math.abs(f.z - d.center.z) < 0.75) d.target = 1;
    }
  }
  private gates: Door[] | null = null;

  private fly() {
    const { sim, me } = this;
    if (sim.plane.s > 45 && (this.act || this.jump || sim.plane.s > sim.plane.len - 12)) { sim.jump(me); this.sound.play('throw', 0.6, 0.7); this.ctx.player.pitch = -0.7; }
  }
  private air(dt: number, fr: Frame) {
    const { sim, me } = this, y = me.yaw, l = Math.min(1, Math.hypot(fr.moveX, fr.moveY)), n = Math.hypot(fr.moveX, fr.moveY) || 1;
    const fx = l > 0.05 ? (-Math.sin(y) * fr.moveY + Math.cos(y) * fr.moveX) / n * l : 0, fz = l > 0.05 ? (-Math.cos(y) * fr.moveY - Math.sin(y) * fr.moveX) / n * l : 0;
    if (me.state === 'dive' && (this.act || this.jump)) { me.state = 'glide'; this.event({ t: 'open', f: me }); }
    sim.fall(me, dt, fx, fz, clamp((-me.pitch - 0.25) * 1.3, 0, 1));
    me.speed = 0; me.body = me.yaw;
    this.sound.air(clamp(Math.hypot(me.vy, me.mx, me.mz) / 34, 0, 1));
    if ((me.state as string) === 'ground') { this.sound.air(0); this.ctx.player.pos.set(me.x, me.y + 0.02, me.z); this.ctx.player.vel.set(0, 0, 0); this.ctx.player.onGround = true; }
  }
  private walk(dt: number, fr: Frame) {
    const { sim, me, ctx } = this, P = ctx.player, y = me.yaw, len = Math.min(1, Math.hypot(fr.moveX, fr.moveY)), g = sim.gun(me), w = g ? WEAPONS[g.id] : null;
    let mx = 0, mz = 0;
    if (len > 0.05) { const n = Math.hypot(fr.moveX, fr.moveY); mx = (-Math.sin(y) * fr.moveY + Math.cos(y) * fr.moveX) / n; mz = (-Math.cos(y) * fr.moveY - Math.sin(y) * fr.moveX) / n; }
    const busy = this.held || me.aiming || !!me.heal || !!this.aimHeld || me.throwing > 0;
    const run = fr.run && len > 0.6 && fr.moveY > 0.35 && !busy;
    if (run && me.crouched) me.crouched = false;
    let v = me.crouched ? RULES.crouch : run ? RULES.run : RULES.walk;
    v *= (w?.move ?? 1) * (me.energy > 50 ? 1.07 : 1) * (me.aiming ? RULES.aimed : 1) * (me.heal ? 0.5 : 1) * (fr.moveY < -0.3 ? 0.82 : 1) * Math.max(0.35, len);
    if (len < 0.05) v = 0;
    // a body has weight: it takes a moment to get going and to stop
    this.speed += (v - this.speed) * Math.min(1, dt * (v > this.speed ? 9 : 13));
    if (len > 0.05) { this.wx += (mx - this.wx) * Math.min(1, dt * 14); this.wz += (mz - this.wz) * Math.min(1, dt * 14); }
    if (this.speed < 0.05) this.speed = 0;
    const wl = Math.hypot(this.wx, this.wz) || 1;
    if (this.jump && me.crouched) { me.crouched = false; this.jump = false; }
    const was = P.onGround, vy = P.vel.y, ox = P.pos.x, oz = P.pos.z;
    P.walk(dt, this.speed ? this.wx / wl : 0, this.speed ? this.wz / wl : 0, this.speed, this.jump, ctx.world.colliders);
    if (!was && P.onGround) { this.sound.play('step', clamp(0.3 - vy * 0.05, 0.3, 0.9), 0.75); this.landed(clamp(-vy / 9, 0.2, 1)); }
    // others are solid
    for (const o of sim.fighters) {
      if (o === me || o.state !== 'ground' || Math.abs(o.y - P.pos.y) > 1.5) continue;
      const ax = P.pos.x - o.x, az = P.pos.z - o.z, d = Math.hypot(ax, az);
      if (d < 0.55 && d > 1e-3) { P.pos.x = o.x + ax / d * 0.55; P.pos.z = o.z + az / d * 0.55; }
    }
    me.x = P.pos.x; me.y = P.pos.y; me.z = P.pos.z;
    const real = dt > 0 ? Math.min(this.speed, Math.hypot(P.pos.x - ox, P.pos.z - oz) / dt) : 0;
    me.speed = P.onGround ? real : 0;
    if (real > 0.1) { me.mx = this.wx / wl; me.mz = this.wz / wl; const t = wrap(Math.atan2(-me.mx, -me.mz) - me.body); me.body = wrap(me.body + t * Math.min(1, dt * 12)); } else me.body = me.yaw;
    this.run += ((run && real > 5 ? 1 : 0) - this.run) * Math.min(1, dt * 9);
    // off a roof or out of a window: the umbrella opens by itself
    if (!P.onGround && P.vel.y < -7) {
      const h = this.cast.first(me.x, me.y + 0.5, me.z, 0, -1, 0, 60);
      if (!h || h.d > 5.5) { me.state = 'glide'; me.vy = P.vel.y; me.mx = this.wx / wl * this.speed; me.mz = this.wz / wl * this.speed; me.aiming = false; me.reload = 0; this.held = false; this.event({ t: 'open', f: me }); }
    }
  }
  /** Soaked: on hands and knees. */
  private crawl(dt: number, fr: Frame) {
    const { sim, me, ctx } = this, P = ctx.player, y = me.yaw, n = Math.hypot(fr.moveX, fr.moveY), go = n > 0.1 && !sim.fighters.some((o) => o.help === me.id);
    const mx = go ? (-Math.sin(y) * fr.moveY + Math.cos(y) * fr.moveX) / n : 0, mz = go ? (-Math.cos(y) * fr.moveY - Math.sin(y) * fr.moveX) / n : 0;
    P.walk(dt, mx, mz, go ? RULES.crawl : 0, false, ctx.world.colliders);
    me.x = P.pos.x; me.y = P.pos.y; me.z = P.pos.z; me.speed = go && P.onGround ? RULES.crawl : 0; this.run = 0; this.speed = 0;
    if (go) { me.mx = mx; me.mz = mz; me.body = wrap(me.body + wrap(Math.atan2(-mx, -mz) - me.body) * Math.min(1, dt * 4)); }
  }
  private speed = 0; private wx = 0; private wz = -1;

  /** Phones: the look slows down over somebody, and is drawn a little towards them while one aims or fires. */
  private assist(dt: number, busy: boolean) {
    const { sim, me, ctx } = this, c = ctx.camera.position;
    let best = 1e9, bx = 0, by = 0;
    for (const f of sim.fighters) {
      if (f.team === me.team || (f.state !== 'ground' && f.state !== 'down')) continue;
      const x = f.x - c.x, y = f.y + 1.15 - f.crouch * CROUCH - c.y, z = f.z - c.z, d = Math.hypot(x, y, z);
      if (d > 70) continue;
      const a = wrap(Math.atan2(-x, -z) - me.yaw), b = Math.asin(y / d) - me.pitch, o = Math.hypot(a, b);
      if (o < Math.min(0.12, 1.3 / d + 0.02) && o < best && this.cast.clear(c.x, c.y, c.z, f.x, f.y + 1.15 - f.crouch * CROUCH, f.z)) { best = o; bx = a; by = b; }
    }
    if (best > 1) return 1;
    if (busy && (me.aiming || this.held)) { const k = Math.min(1, dt * 2.6); ctx.player.yaw = wrap(ctx.player.yaw + bx * k); ctx.player.pitch += by * k * 0.7; }
    return 0.62;
  }

  // ---- the camera
  private view(dt: number) {
    const { sim, me, ctx, cast } = this, P = ctx.player, C = ctx.camera;
    this.flinch *= Math.exp(-dt * 9); this.shake *= Math.exp(-dt * 6); this.sway += dt;
    const g = sim.gun(me), a = this.phase === 'ground' ? me.ads : 0;
    // breath and a hit move the view a little (less when crouched)
    const br = a * (1 - me.crouch * 0.5) * (g && g.scope > 1 ? 0.00075 : 0.0005), jx = Math.sin(this.sway * 1.3) * br + (Math.random() - 0.5) * this.shake * 0.03, jy = Math.sin(this.sway * 2.1 + 1) * br + (Math.random() - 0.5) * this.shake * 0.03 + this.flinch * 0.012;
    const yaw = P.yaw + jx, pit = P.pitch + jy;
    this.dir.set(-Math.sin(yaw) * Math.cos(pit), Math.sin(pit), -Math.cos(yaw) * Math.cos(pit)); this.right.set(Math.cos(yaw), 0, -Math.sin(yaw));
    let want = this.baseFov, px = P.pos.x, py = P.pos.y, pz = P.pos.z, back: number, side = 0, eye = EYE - me.crouch * CROUCH;
    const w = this.phase === 'watch' && this.watchId >= 0 ? sim.fighters[this.watchId] : null;
    if (me.state === 'plane') { const q = sim.planeAt(sim.plane.s); px = q.x; pz = q.z; py = sim.plane.y; back = 21; eye = 2; }
    else if (w) { px = w.x; py = w.y; pz = w.z; eye = EYE - w.crouch * CROUCH + 0.1; back = 3.2; }
    else if (me.state === 'dive') { back = 6.5; eye = 1.6; want = this.baseFov + 9; } else if (me.state === 'glide') { back = 7.5; eye = 1.9; }
    else if (me.state === 'out') { back = 4; eye = 1; }
    else { back = 2.45; side = 0.56; want = this.baseFov + this.run * 4; }
    // up and down stairs evenly
    const ey = py + eye; this.eyeY = Math.abs(this.eyeY - ey) > 1.2 || me.state !== 'ground' ? ey : this.eyeY + (ey - this.eyeY) * Math.min(1, dt * 16);
    this.pivot.set(px, this.eyeY, pz);
    const first = this.phase === 'ground' && me.state === 'ground' ? this.fp ? 1 : smooth(a / 0.55) : 0;
    this.eyes = first;
    if (this.phase === 'ground' && a > 0 && g) {
      const m = g.scope > 1 ? smooth((a - 0.5) * 2) : smooth(a), mag = g.scope > 1 ? g.scope : WEAPONS[g.id].pellets > 1 ? 1.15 : 1.35;
      want = THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(want / 2)) / (1 + (mag - 1) * m)));
      this.fov = want;
    } else this.fov += (want - this.fov) * Math.min(1, dt * 12);
    // over the shoulder: first to the side as far as there is room, then back
    let s = side * (1 - first);
    if (s > 0.02) { const h = cast.first(px, this.eyeY + 0.1, pz, this.right.x, 0, this.right.z, s + 0.2); if (h) s = Math.max(0, h.d - 0.2); }
    this.side += (s - this.side) * (s < this.side ? 1 : Math.min(1, dt * 9));
    const ox = px + this.right.x * this.side, oy = this.eyeY + 0.1 * (1 - first), oz = pz + this.right.z * this.side;
    let d = back * (1 - first);
    if (d > 0.02) { const h = cast.first(ox, oy, oz, -this.dir.x, -this.dir.y, -this.dir.z, d + 0.22); if (h) d = Math.max(0.05, h.d - 0.22); }
    this.dist = d < this.dist ? d : this.dist + (d - this.dist) * Math.min(1, dt * 7);
    C.position.set(ox - this.dir.x * this.dist, oy - this.dir.y * this.dist, oz - this.dir.z * this.dist);
    C.quaternion.setFromEuler(this.e.set(pit, yaw, this.flinch * 0.01 * (Math.sin(this.sway * 40) > 0 ? 1 : -1), 'YXZ'));
    // close beside a wall the corners of the picture would reach through it into the next room: the picture then starts nearer
    const near = me.state === 'ground' && this.tight(C.position) ? Math.min(this.baseNear, 0.08) : this.baseNear;
    if (Math.abs(C.fov - this.fov) > 0.01 || C.near !== near) { C.fov = this.fov; C.near = near; C.updateProjectionMatrix(); }
    C.updateMatrixWorld();
    this.sound.ears(C.position.x, C.position.y, C.position.z, yaw);
  }
  private tight(c: THREE.Vector3) {
    const { dir, right, cast } = this;
    for (const k of [1, -1]) for (const f of [0, 0.7]) {
      const x = right.x * k + dir.x * f, z = right.z * k + dir.z * f, l = Math.hypot(x, z);
      if (cast.first(c.x, c.y, c.z, x / l, 0, z / l, 0.6)) return true;
    }
    return false;
  }
  private eyes = 0;

  // ---- shooting
  private shoot(dt: number) {
    const { sim, me } = this, g = sim.gun(me), c = this.ctx.camera.position, d = this.dir;
    if (this.tapT > 0) this.tapT -= dt;
    // what is in the middle of the view (ten times a second is enough for the colour of the cross)
    const go = !!g && (this.held || this.tapT > 0) && !this.aimHeld && !this.hud.bagOpen, w = g ? WEAPONS[g.id] : null;
    const pull = go && w && (w.auto ? this.held || (!this.fired && this.tapT > 0) : !this.fired);
    if (!pull && (this.hotT -= dt) > 0) return;
    const start = this.dist * 0.9 + 0.3;                                       // (not what stands between the camera and oneself)
    const sx = c.x + d.x * start, sy = c.y + d.y * start, sz = c.z + d.z * start;
    const wall = this.cast.first(sx, sy, sz, d.x, d.y, d.z, 260), wd = wall ? wall.d : 260, body = sim.body(sx, sy, sz, d.x, d.y, d.z, wd, me.id, w?.size);
    this.hotT = 0.1; this.hot = !!body && body.d < 200;
    if (!w) { this.stop.set(0, 0, 0); return; }
    // How far off the water shall meet the middle of the view: at whoever is there; at somebody close beside it, too (one aims ahead of them
    // when they run: with the wall far behind them taken instead, it went past above and beside them); else at what stands behind.
    let far = body ? body.d : wd;
    if (!body) {
      let near = 1e9;
      for (const f of sim.fighters) {
        if (f.team === me.team || (f.state !== 'ground' && f.state !== 'down')) continue;
        const x = f.x - sx, y = f.y + 1.05 - f.crouch * CROUCH - sy, z = f.z - sz, t = x * d.x + y * d.y + z * d.z;
        if (t < 2 || t > wd + 1) continue;
        const off = Math.sqrt(Math.max(0, x * x + y * y + z * z - t * t));
        if (off < 0.9 + f.speed * (t / w.speed + 0.12) + t * 0.012 && off < near) { near = off; far = t; }
      }
    }
    far = Math.max(2.5, far);
    this.aimAt.set(sx + d.x * far, sy + d.y * far, sz + d.z * far);
    // from the nozzle; or from the shoulder, when the nozzle is behind a wall
    const p = this.pivot, n = this.v;
    if (this.eyes > 0.6) n.copy(c).addScaledVector(d, 0.35).addScaledVector(this.right, 0.07 * (1 - me.ads)).setY(c.y + d.y * 0.35 - 0.06); else n.copy(this.figures.anims[me.id].M.nozzle);
    if (n.distanceTo(p) > 1.6 || !this.cast.clear(p.x, p.y - 0.1, p.z, n.x, n.y, n.z)) n.set(p.x, p.y - 0.08, p.z);
    let ax = this.aimAt.x - n.x, ay = this.aimAt.y - n.y, az = this.aimAt.z - n.z; const l = Math.hypot(ax, ay, az);
    // something in the way that the eye sees past (a sill, a corner beside the shoulder): shown where the water would end
    const bar = l > 1 ? this.cast.first(n.x, n.y, n.z, ax / l, ay / l, az / l, l - 0.5) : null;
    if (bar && bar.d < l * 0.75) this.stop.set(bar.x, bar.y, bar.z); else this.stop.set(0, 0, 0);
    if (!pull) return;
    // sighted in: out to a good distance for the gun the water comes down where the middle of the view is, beyond that one aims higher
    const zero = Math.min(l, w.near * 1.6) / w.speed; ay += 0.5 * w.drop * zero * zero * l / Math.min(l, w.near * 1.6);
    { const q = Math.hypot(ax, ay, az); ax /= q; ay /= q; az /= q; }
    if (!sim.fire(me, n.x, n.y, n.z, ax, ay, az)) { if (g!.mag <= 0 && me.reload <= 0) { this.fired = true; if (me.ammo[w.ammo] > 0) sim.reload(me); } return; }
    this.fired = true; this.tapT = 0;
    const m = this.eyes > 0.6 && this.gun.root.visible ? this.gun.nozzle : n;
    this.fx.muzzle(m.x, m.y, m.z, d.x, d.y, d.z, w.pellets > 1 ? 1 : 0.6);
    // the kick: up, and to the side it likes, a little less when crouched or on the sights of a scope
    const calm = (1 - 0.28 * me.crouch) * (g!.scope > 1 && me.ads > 0.5 ? 0.62 : 1) * (me.ads > 0.5 ? 1 : 0.85);
    const run = Math.min(1, me.bloom / (w.bloomMax || 1)), u = w.kick * calm * (0.8 + Math.random() * 0.4);
    this.kickP += u; this.owed = Math.min(0.2, this.owed + u * (w.auto ? 0.72 : 1));             // (single shots: the sight is back on them for the next one)
    this.drift = clamp(this.drift + (Math.random() - 0.5) * 0.9, -1, 1); const sd = w.side * calm * (this.drift * (0.5 + run) + (Math.random() - 0.5) * 0.6); this.kickY += sd; if (!w.auto) this.owedY += sd;
    this.gun.kick(w.kick);
    if (w.kick > 0.04) this.shake = Math.max(this.shake, 0.22);
  }
  private drift = 0; private owedY = 0;
  private stop = new THREE.Vector3();                                           // where the water would end too early; 0: nowhere

  // ---- what lies near by, doors
  private reachFor(dt: number) {
    const { sim, me, ctx } = this;
    if ((this.nearT -= dt) <= 0) {
      this.nearT = 0.12;
      const sy = Math.sin(me.yaw), cy = Math.cos(me.yaw), l: [Item, number][] = [];
      for (const i of sim.items) {
        const x = i.x - me.x, z = i.z - me.z, d = Math.hypot(x, z);
        if (d > RULES.reach || Math.abs(i.y - me.y) > 1.5) continue;
        l.push([i, d * 0.6 - (d > 0.2 ? (-x * sy - z * cy) / d : 0.5) - (i.key.startsWith('w:') ? 0.35 : 0) - Math.min(4, sim.worth(me, i)) * 0.12]);
      }
      this.near = l.sort((a, b) => a[1] - b[1]).slice(0, 14).filter(([i]) => this.cast.clear(me.x, me.y + 1.1, me.z, i.x, i.y + 0.25, i.z)).map((o) => o[0]);
      const d = ctx.world.doorNear(ctx.player.pos, me.yaw);
      this.doorName = d ? `${d.target > 0.5 ? '关' : '开'}${ctx.touch ? '门' : d.label}` : '';
    }
    // what is of use comes along by itself, one thing after the other
    if ((this.autoT -= dt) <= 0) {
      this.autoT = 0.22;
      const i = this.near.find((o) => !this.bans.has(o.id) && Math.hypot(o.x - me.x, o.z - me.z) < 1.5 && sim.worth(me, o) > 0);
      if (i && !me.heal && sim.time - me.shotT > 0.5) { sim.take(me, i); this.nearT = 0; }
    }
    if (this.act) { if (this.help()) { /* the other one first */ } else if (this.near.length) this.take(this.near[0]); else this.door = true; }
    if (this.door) ctx.world.toggleDoorsNear(ctx.player.pos, me.yaw);
  }

  // ---- drawing
  private draw(dt: number, dx = 0, dy = 0) {
    const { sim, me, ctx } = this, C = ctx.camera, g = sim.gun(me);
    const inHand = this.phase === 'ground' && me.state === 'ground' && this.eyes > 0.6, mag = inHand && g && g.scope > 1 && me.ads > 0.86 ? g.scope : 0;
    const see = !inHand && me.state !== 'plane' && (this.dist > 0.55 || this.phase === 'watch') && !(me.state === 'out' && sim.time - me.outT > 3.2);
    const a = ctx.player.avatar;
    a.group.visible = see;
    // (its nozzle and steps are needed also when it is not seen)
    this.figures.update(dt, C, { id: me.id, avatar: a, hidden: !see }, this.light ? 170 : 260);
    this.gun.update(dt, inHand && !mag, C, me, dx, dy, this.run);
    this.fx.update(dt, C);
    // the screen
    const spread = sim.spread(me), H = ctx.renderer.domElement.clientHeight, ground = this.phase === 'ground' && me.state === 'ground';
    const out = sim.step >= 0 ? Math.hypot(me.x - sim.zone.x, me.z - sim.zone.z) - sim.zone.r : 0;
    let prompt = '';
    const T = ctx.touch, mate = this.mate, aid = ground && sim.canHelp(me, mate);
    if (!T && !document.pointerLockElement && !this.freeMouse && !this.paused) prompt = '点击画面继续';      // (first: until then the view does not follow the mouse)
    else if (this.phase === 'plane') prompt = sim.plane.s < 45 ? '准备跳伞' : T ? '点“跳伞”按钮' : '按 F 或 空格 跳伞';
    else if (me.state === 'dive') prompt = T ? '往下看俯冲 · 点“开伞”提前开伞' : 'W A S D 控制方向 · 往下看俯冲 · 按 F 提前开伞';
    else if (me.state === 'down') prompt = sim.fighters.some((o) => o.help === me.id) ? `${mate?.name ?? ''} 在帮你擦干，别动` : `等 ${mate?.name ?? '队友'} 来擦干 · 可以慢慢爬`;
    else if (me.help >= 0) prompt = T ? '再点一下停下' : '走动或再按 F 停下';
    else if (aid && !T) prompt = `按 F 帮 ${mate!.name} 擦干`;
    else if (ground && this.doorName && !this.near.length && !T) prompt = `按 E ${this.doorName}`;
    let height = 0;
    if (this.phase === 'air') { const h = this.cast.first(me.x, me.y + 1, me.z, 0, -1, 0, 200); height = h ? h.d - 1 : me.y; }
    const v = this.phase === 'watch' && this.watchId >= 0 ? sim.fighters[this.watchId] : me;
    this.hud.update(dt, { me, view: v, sim, yaw: ctx.player.yaw, phase: this.phase, near: ground ? this.near : [], prompt, act: this.phase === 'plane' ? (sim.plane.s < 45 ? '' : '跳伞') : me.state === 'dive' ? '开伞' : aid ? me.help >= 0 ? '停下' : '擦干队友' : ground && this.near.length ? '拾取' : '', door: ground ? this.doorName : '',
      gap: Math.max(3, Math.tan(spread) / Math.tan(THREE.MathUtils.degToRad(C.fov / 2)) * H / 2), cross: ground && !!g && !mag && !(me.ads > 0.6 && !(g && WEAPONS[g.id].pellets > 1)) && this.run < 0.6 && !this.aimHeld && !me.heal, hot: this.hot, stop: ground && !!g && !mag && this.run < 0.6 && !this.aimHeld && !me.heal ? this.stopAt(H) : null, scope: mag, height, throwId: this.aimHeld, outside: ground || me.state === 'down' ? Math.max(0, out) : 0, mate });
    if (mate) this.tag(mate, H);
  }

  /** Where on the screen the water would end too early, if that is not where one aims. */
  private stopAt(H: number): [number, number] | null {
    if (this.stop.lengthSq() < 1e-6) return null;
    const C = this.ctx.camera, v = this.v.copy(this.stop).project(C), x = v.x * C.aspect * H / 2, y = -v.y * H / 2;
    return v.z > 1 || Math.hypot(x, y) < H * 0.045 ? null : [C.aspect * H / 2 + x, H / 2 + y];
  }

  /** The other one's name over their head, also through walls. */
  private tag(o: Fighter, H: number) {
    const C = this.ctx.camera, v = this.v.set(o.x, o.y + (o.state === 'down' ? 1.15 : o.state === 'glide' || o.state === 'dive' ? 2.6 : 2.0), o.z), d = v.distanceTo(C.position);
    v.project(C);
    this.hud.tag(this.phase !== 'end' && o.state !== 'out' && o.state !== 'plane' && !(this.phase === 'watch' && this.watchId === o.id) && v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1, (v.x * 0.5 + 0.5) * C.aspect * H, (0.5 - v.y * 0.5) * H, d, o);
  }

  /** On both maps: the circles, the way of the plane, the 加餐箱, what was heard. */
  private map(c: CanvasRenderingContext2D, at: (x: number, z: number) => [number, number], m: number, dpr: number, full: boolean) {
    const { sim, me } = this;
    if (!sim) return;
    const ring = (o: { x: number; z: number; r: number }, col: string, w: number) => { const [x, y] = at(o.x, o.z); c.beginPath(); c.arc(x, y, o.r * m, 0, 6.2832); c.strokeStyle = col; c.lineWidth = w * dpr; c.stroke(); };
    if (sim.step >= 0) {
      const [x, y] = at(sim.zone.x, sim.zone.z);
      c.beginPath(); c.rect(0, 0, c.canvas.width, c.canvas.height); c.arc(x, y, sim.zone.r * m, 0, 6.2832, true); c.fillStyle = 'rgba(40,110,215,0.26)'; c.fill();
      ring(sim.zone, '#3d8bff', 2.2);
    }
    if (sim.time >= ZONE.steps[0].at && !sim.over) {
      ring(sim.next, '#ffffff', 2);
      if (me.state === 'ground' && Math.hypot(me.x - sim.next.x, me.z - sim.next.z) > sim.next.r) { const [a, b] = at(me.x, me.z), [x, y] = at(sim.next.x, sim.next.z); c.setLineDash([5 * dpr, 4 * dpr]); c.beginPath(); c.moveTo(a, b); c.lineTo(x, y); c.strokeStyle = 'rgba(255,255,255,0.85)'; c.lineWidth = 1.5 * dpr; c.stroke(); c.setLineDash([]); }
    }
    const p = sim.plane;
    if (p.on && me.state !== 'ground') { const [a, b] = at(p.x0, p.z0), [x, y] = at(p.x0 + p.dx * p.len, p.z0 + p.dz * p.len); c.beginPath(); c.moveTo(a, b); c.lineTo(x, y); c.setLineDash([8 * dpr, 6 * dpr]); c.strokeStyle = '#ffe08a'; c.lineWidth = 2.2 * dpr; c.stroke(); c.setLineDash([]); const q = sim.planeAt(p.s), [u, v] = at(q.x, q.z); c.beginPath(); c.arc(u, v, 4 * dpr, 0, 6.3); c.fillStyle = '#ffe08a'; c.fill(); }
    for (const k of sim.crates) { const [x, y] = at(k.x, k.z), s = (full ? 7 : 5) * dpr; c.fillStyle = '#e8502e'; c.strokeStyle = '#fff'; c.lineWidth = 1.5 * dpr; c.fillRect(x - s, y - s, s * 2, s * 2); c.strokeRect(x - s, y - s, s * 2, s * 2); }
    // the other one of the team: an arrow with the way they look, at the rim when far
    const t = this.mate;
    if (t && t.state !== 'out' && t.state !== 'plane') {
      let [x, y] = at(t.x, t.z); const [x1, y1] = at(t.x - Math.sin(t.yaw), t.z - Math.cos(t.yaw)), a = Math.atan2(y1 - y, x1 - x), Q = c.canvas.width / 2;
      if (!full) { const d = Math.hypot(x - Q, y - Q), l = Q - 9 * dpr; if (d > l) { x = Q + (x - Q) / d * l; y = Q + (y - Q) / d * l; } }
      c.save(); c.translate(x, y); c.rotate(a); c.beginPath(); c.moveTo(8 * dpr, 0); c.lineTo(-5 * dpr, 5.5 * dpr); c.lineTo(-2.5 * dpr, 0); c.lineTo(-5 * dpr, -5.5 * dpr); c.closePath(); c.fillStyle = t.state === 'down' ? '#ff5a48' : '#ffd23c'; c.fill(); c.strokeStyle = 'rgba(20,30,40,0.9)'; c.lineWidth = 1.4 * dpr; c.stroke(); c.restore();
    }
    // sounds: on the small map those from outside it sit on its rim
    const R = c.canvas.width / 2;
    for (const o of this.marks) {
      let [x, y] = at(o.x, o.z);
      if (!full) { const d = Math.hypot(x - R, y - R), l = R - 9 * dpr; if (d > l) { x = R + (x - R) / d * l; y = R + (y - R) / d * l; } }
      c.globalAlpha = Math.max(0, 1 - o.t / 3);
      c.fillStyle = o.kind === 'shot' ? '#ff4b30' : '#ffb02e'; c.strokeStyle = 'rgba(255,255,255,0.9)'; c.lineWidth = dpr;
      c.beginPath();
      if (o.kind === 'shot') { c.arc(x, y, 4.6 * dpr, 0, 6.3); c.fill(); c.stroke(); c.beginPath(); c.arc(x, y, (5 + o.t * 7) * dpr, 0, 6.3); c.strokeStyle = '#ff4b30'; c.stroke(); } else { c.ellipse(x - 2 * dpr, y - 1.5 * dpr, 1.7 * dpr, 3 * dpr, 0, 0, 6.3); c.ellipse(x + 2 * dpr, y + 1.5 * dpr, 1.7 * dpr, 3 * dpr, 0, 0, 6.3); c.fill(); }
      c.globalAlpha = 1;
    }
  }

  // ---------------------------------------------------------------- away again
  pause(on: boolean) { this.paused = on; if (this.lobby) return; this.sound.pause(on); if (on) { this.held = false; this.aimHeld = null; this.fx?.aim(null); if (this.hud.bagOpen) this.hud.setBag(false); } }
  leave() {
    if (this.done) return;
    if (this.ready) this.giveUp();
    this.done = true; this.ready = false;
    this.lobby?.dispose(); this.lobby = null;
    const { ctx } = this, P = ctx.player, C = ctx.camera, b = this.before;
    this.endMatch(); this.gun?.dispose(); this.sound.close(); this.hud.dispose();
    for (const f of this.off) f();
    ctx.keys(null); ctx.minimap.overlay = null; ctx.minimap.toggle(false);
    document.body.classList.remove('at-battle');
    Figures.release(P.avatar); P.avatar.group.visible = true;
    P.pos.copy(b.pos); P.onGround = true; P.vel.set(0, 0, 0); P.yaw = b.yaw; P.pitch = b.pitch; P.firstPerson = b.fp; P.shadow.visible = b.shadow;
    C.layers.disable(1); C.fov = this.baseFov; C.near = this.baseNear; C.updateProjectionMatrix();
    ctx.world.doors.forEach((d, i) => { if (b.doors[i] !== undefined) d.target = b.doors[i]; });
    ctx.crowd.hide(false);
    ctx.mouse(false);
  }
}

const DIRS = ['北', '东北', '东', '东南', '南', '西南', '西', '西北'];
export function randomLook(): Look {
  const gender: Gender = Math.random() < 0.5 ? 'm' : 'f';
  return { gender, hair: pick(HAIRS[gender])[0], hairColor: pick(Object.keys(HAIR_COLORS)) };
}
