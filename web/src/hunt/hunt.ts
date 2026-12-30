import * as THREE from 'three';
import type { ClubContext, ClubGame } from '../club';
import type { Frame } from '../input';
import type { Joints } from '../gait';
import { BattleNav } from '../battle/nav';
import { Cast } from '../battle/cast';
import { Moves, type Flow } from './moves';
import { People, pick, rnd, wrap, type Actor } from './people';
import { photo, Snap, type View } from './snap';
import { Sfx } from './sound';
import { rehearse, UI } from './ui';
import { loadHunt, saveHunt, type HuntSave, type LevelId, type SkillId } from './save';
import { Skills } from './skills';
import { story } from './story';

/**
 * 《附中抓老六》, the 文化分 part: somebody posts a photo of a corner of the school, one runs there and catches him, each time in another way.
 * A level (levels/*.ts) is a generator: it goes on by one frame at every `yield`, so what happens reads from top to bottom. This class is
 * what they all stand on: the player, the people, the sounds, the words on the screen, the cameras.
 */
export type Script<T = void> = Generator<void, T, void>;
export interface Outcome { win: boolean; stars: number; lines: [string, string][]; note: string; best?: number; photo?: HTMLCanvasElement | null; again?: boolean }
export interface Shot { x: number; y: number; z: number; tx: number; ty: number; tz: number; fov?: number; ease?: number }

export class Game implements ClubGame {
  done = false;
  dt = 0; raw = 0; t = 0; f!: Frame;
  readonly people: People; readonly moves: Moves; readonly cast: Cast; readonly snap: Snap; readonly skills: Skills;
  save: HuntSave = loadHunt();
  /** What E does now (a level sets it every frame), else doors and seats. */
  act: { text: string; short: string; fn: () => void } | null = null;
  hold = false;                       // the player stands still (words, a scene)
  shot: Shot | null = null;           // another camera
  slow = 1; private slowT = 0;        // time runs slower for a moment
  slowWalk = false; dash = 0; disguise = 0;
  allowSeat = false; allowDoor = true; canRun = true; canWhistle = false; onWhistle: (() => void) | null = null;
  crowdOn = true; tense = 0;
  /** How often in a row one failed at the part one is in: it gets a little easier (never said aloud). */
  fails = 0;
  inLevel = false; abort = false; from = 0;       // from: the part of the level one starts at (after 再来一次: where one failed)
  target: LevelId | null = null; markAt: [number, number] | null = null;      // whom one is after on the free campus; the place on the map, once it is known
  solids = true;                      // one cannot walk through people
  /** One of the campus' ball games has the player, the camera and the keys (levels/ball.ts). */
  mini: { update(dt: number, f: Frame): void; playerPos: THREE.Vector3; done: boolean } | null = null;
  private script: Generator<void, unknown, void>;
  private go = false; private waitGo = false; private paused = false; private doorT = 0;
  private before: { pos: THREE.Vector3; yaw: number; pitch: number; fp: boolean; doors: number[]; fov: number };
  private baseFov: number; private baseNear: number;
  private shake = 0; private pk = -1; private pkT = 0;
  private seatAt = new THREE.Vector3();

  constructor(readonly ctx: ClubContext, readonly nav: BattleNav, readonly sfx: Sfx, readonly ui: UI, start: LevelId | 'daily' | '') {
    this.people = new People(ctx.scene, ctx.crowd, ctx.crowd.lods);
    this.moves = new Moves(nav, ctx.world); this.cast = new Cast(ctx.world);
    this.snap = new Snap(ctx.renderer, ctx.scene, ctx.camera, ctx.see);
    this.skills = new Skills(this);
    const p = ctx.player;
    this.before = { pos: p.pos.clone(), yaw: p.yaw, pitch: p.pitch, fp: p.firstPerson, doors: ctx.world.doors.map((d) => d.target), fov: ctx.camera.fov };
    this.baseFov = ctx.camera.fov; this.baseNear = ctx.camera.near;
    p.firstPerson = false;
    this.script = story(this, start);
    ctx.world.passLeaves = true;
    ui.onWhistle = () => this.whistle(); ui.onSlow = () => this.toggleSlow(); ui.onSkill = (id) => this.skills.use(id); ui.onQuit = () => this.quit();
    ui.onPhone = (on) => { ctx.mouse(on); };
    ui.cardEl.addEventListener('click', this.onCard);
  }
  private onCard = (e: Event) => { if ((e.target as HTMLElement).closest('.h-go')) this.go = true; };

  get player() { return this.ctx.player; }
  get pos() { return this.ctx.player.pos; }
  get playerPos() { return this.at; }
  /** What the campus is drawn for: where the camera looks at, in a scene elsewhere. */
  private at = new THREE.Vector3();
  get freeMouse() { return this.ui.phoneOpen || this.ui.cardOn; }
  get inMatch() { return this.inLevel; }
  /** Nobody plays just now (a page to read, waiting for the insides): what is still being unpacked goes on at full speed (main.ts). */
  get idle(): '' | 'lobby' { return this.loading || this.waitGo ? 'lobby' : ''; }
  loading = false;
  toLobby() { this.abort = true; }
  /** The cell one is in (looked up a few times a second). */
  get cell() { return this.pk; }

  // ------------------------------------------------------------------ for the levels
  *wait(sec: number): Script { for (let t = 0; t < sec; t += this.dt) yield; }
  *until(f: () => boolean, max = Infinity): Script<boolean> { for (let t = 0; t < max; t += this.dt) { if (f()) return true; yield; } return false; }
  *over(p: Promise<unknown>): Script { let on = true; void p.catch((e) => console.warn(e)).then(() => { on = false; }); while (on) yield; }
  /** The title page; on with E, a click, a tap. */
  *title(o: Parameters<UI['title']>[0]): Script {
    this.ui.title(o); yield* this.press(); this.ui.title(null);
  }
  /** Waits for "go on" on a page that is shown. */
  *press(): Script {
    this.waitGo = true; this.go = false; this.ctx.mouse(true); this.hold = true;
    try { let t = 0; while (!this.go || t < 0.35) { if (t < 0.35) this.go = false; t += this.raw; yield; } } finally { this.waitGo = false; this.hold = false; this.ctx.mouse(false); }
    this.sfx.play('stamp', 0.5);
  }
  /** A page with choices (buttons with data-a); gives back which. */
  *choose(html: string, cls = ''): Script<string> {
    let got = ''; const f = (e: Event) => { const b = (e.target as HTMLElement).closest('[data-a]') as HTMLElement | null; if (b && !(b as HTMLButtonElement).disabled) got = b.dataset.a!; };
    this.ui.ask(html, cls); this.ui.cardEl.addEventListener('click', f); this.ctx.mouse(true); this.hold = true;
    try { while (!got) { for (let i = 1; i <= 4; i++) if (this.keyNow === 'Digit' + i) got = (this.ui.cardEl.querySelectorAll('[data-a]')[i - 1] as HTMLElement | undefined)?.dataset.a ?? ''; yield; } } finally { this.ui.cardEl.removeEventListener('click', f); this.ui.title(null); this.ctx.mouse(false); this.hold = false; }
    this.sfx.play('stamp', 0.4);
    return got;
  }
  keyNow = '';
  *black(f: () => void, ms = 260): Script { this.ui.fade(true, ms); yield* this.wait(ms / 1000 + 0.05); f(); yield; yield; this.ui.fade(false, ms); }
  /** Words, one after the other. */
  *talk(lines: [string, string, number?][]): Script { try { for (const [who, t, s] of lines) { this.ui.sub(t, who); yield* this.wait(s ?? 1.1 + t.length * 0.1); } } finally { this.ui.sub(''); } }
  put(x: number, z: number, y: number, yaw: number) {
    const k = this.moves.cell(x, y, z, 4), n = this.nav;
    if (k >= 0) { y = n.h(k); if (Math.hypot(n.x(k) - x, -n.y(k) - z) > 0.6) { x = n.x(k); z = -n.y(k); } }
    this.player.place(x, y + 0.05, z, yaw); this.player.pitch = -0.1; this.pk = k; this.pkT = 0;
  }
  dist(a: { x: number; z: number }) { return Math.hypot(a.x - this.pos.x, a.z - this.pos.z); }
  near(a: Actor) { return Math.abs(a.y - this.pos.y) < 1.6 ? this.dist(a) : Infinity; }
  /** The angle between where one looks and a place (0: straight at it). */
  off(a: { x: number; z: number }, yaw = this.player.yaw) { return Math.abs(wrap(Math.atan2(this.pos.x - a.x, this.pos.z - a.z) - yaw)); }
  /** Whom one means: near, and looked at. */
  aim(l: readonly Actor[], reach: number): Actor | null {
    let best: Actor | null = null, bs = 1.5;
    for (const a of l) { if (!a.on) continue; const d = this.near(a); if (d > reach) continue; const s = this.off(a) + d * 0.22; if (s < bs || (d < 0.9 && s < 2.2)) { bs = s; best = a; } }
    return best;
  }
  /** Does somebody at (x, y, z) see the player (over the shoulder of nobody: people do not hide one)? */
  sees(a: { x: number; y: number; z: number }) { const p = this.pos, up = this.player.seat ? 0.75 : 1.35; return this.cast.clear(a.x, a.y + 1.5, a.z, p.x, p.y + up, p.z) || this.cast.clear(a.x, a.y + 1.5, a.z, p.x, p.y + 0.7, p.z); }
  slowmo(v: number, sec: number) { this.slow = v; this.slowT = sec; }
  quake(v: number) { this.shake = Math.max(this.shake, v); }
  say(a: Actor, t: string, sec = 1.8) { this.ui.say(a, t, sec, 2.05); }
  me(t: string, sec = 1.8) { this.ui.say(this.player.pos, t, sec); }
  whistle() { if (!this.canWhistle || this.hold) return; this.onWhistle?.(); }
  toggleSlow() { this.slowWalk = !this.slowWalk; this.ui.slowBtn(this.slowWalk); this.sfx.play('tick', 0.4); }
  private mine: Flow | null = null;
  /** The field of distances to the player (made anew as one moves, in the background). */
  near2(max = 160) { if (!this.mine || !this.moves.flows.includes(this.mine)) this.mine = this.moves.flow(max); this.mine.want(this.pk, this.dt, 0.45); return this.mine; }
  /** A photo of the campus for later. */
  picture(v: View, w = 640, h = 420, o: { me?: boolean; people?: boolean; mirrored?: boolean } = {}) {
    const c = photo(w, h), hide: THREE.Object3D[] = [];
    if (!o.me) hide.push(this.player.avatar.group, this.player.shadow);
    if (!o.people) hide.push(this.people.group);
    this.snap.take(c, v, this.at, hide, o.mirrored);
    return c;
  }
  store() { saveHunt(this.save); this.ctx.scored(); }

  /** Everything a level brought is taken away again. */
  reset() {
    this.people.clear(); this.moves.clear(); this.moves.shut(); this.ui.clean(); this.skills.clear();
    this.act = null; this.loading = false; this.hold = false; this.shot = null; this.slow = 1; this.slowT = 0; this.dash = this.disguise = 0; this.allowSeat = false; this.allowDoor = true; this.canRun = true; this.canWhistle = false; this.onWhistle = null; this.solids = true;
    this.player.posed = null; this.tense = 0; this.crowd(true);
    if (this.slowWalk) this.toggleSlow();
    if (this.player.seat) this.player.stand();
  }
  crowd(on: boolean) { if (on === this.crowdOn) return; this.crowdOn = on; this.ctx.crowd.hide(!on); }
  quit() {
    if (this.waitGo && !this.inLevel) return;
    if (this.inLevel) { this.abort = true; return; }
    this.leave();
  }

  // ------------------------------------------------------------------ every frame
  key = (e: KeyboardEvent, down: boolean): boolean => {
    if (!down) return false;
    if (e.repeat) return ['KeyF', 'KeyC', 'KeyT'].includes(e.code);
    const u = this.ui;
    this.keyNow = e.code;
    if (this.mini) return false;
    if (this.waitGo) { if (e.code === 'KeyE' || e.code === 'Enter' || e.code === 'Space') { this.go = true; return true; } return e.code !== 'KeyQ' && e.code !== 'Tab'; }
    if (u.cardOn) return e.code !== 'Tab';
    if (e.code === 'KeyT') { if (!this.hold || u.phoneOpen) u.openPhone(!u.phoneOpen); return true; }
    if (u.phoneOpen) { if (e.code === 'KeyE' || e.code === 'Escape') { u.openPhone(false); return true; } return false; }
    if (e.code === 'KeyF') { this.whistle(); return true; }
    if (e.code === 'KeyC') { this.toggleSlow(); return true; }
    if (/^Digit[1-6]$/.test(e.code)) { this.skills.byKey(+e.code.slice(5)); return true; }
    return false;
  };
  private mouseF = false;

  update(raw: number, f: Frame) {
    const p = this.player, ctx = this.ctx, cam = ctx.camera;
    // (the menu is open: everything waits)
    if (this.paused) { this.dt = 0; this.people.update(0, cam); this.noHint(); return; }
    this.raw = raw; this.f = f;
    if (this.slowT > 0 && (this.slowT -= raw) <= 0) this.slow = 1;
    const dt = this.dt = this.ui.phoneOpen && this.inLevel ? 0 : Math.min(raw, 0.06) * this.slow;      // (the phone out in the middle of it: the world waits)
    this.t += dt;
    if (this.waitGo && (f.use || f.jump)) this.go = true;
    if (f.quit && !this.mini) { this.quit(); if (this.done) return; }
    if (f.fire && !this.mouseF && this.canWhistle && !ctx.touch) this.whistle();
    this.mouseF = f.fire;
    this.act = null;
    this.pkT -= dt;
    if (this.pkT <= 0) { this.pkT = 0.12; const k = this.moves.cell(p.pos.x, p.pos.y, p.pos.z, 1.5); if (k >= 0) this.pk = k; }
    // ---- what happens
    const r = this.script.next();
    this.keyNow = '';
    if (r.done) { this.leave(); return; }
    if (this.done) return;
    if (this.mini) {
      this.noHint();
      if (!this.mini.done) this.mini.update(raw, f);
      this.at.copy(this.mini.playerPos); ctx.crowd.update(raw, cam, this.at, false); this.people.update(dt, cam); this.ui.update(cam);
      const want = ctx.touch ? THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(41)) / cam.aspect)), 40, this.baseFov) : this.baseFov;      // (main.ts gameFov)
      if (Math.abs(cam.fov - want) > 0.01) { cam.fov = want; cam.updateProjectionMatrix(); }
      return;
    }
    // ---- the player
    const still = this.hold || this.ui.phoneOpen;
    let ran = f.run && this.canRun;
    if (still) { f.moveX = f.moveY = 0; f.jump = false; if (this.ui.phoneOpen || this.waitGo) f.lookDX = f.lookDY = 0; }
    if (this.slowWalk && ran) this.toggleSlow();
    if (this.dash > 0) { this.dash -= dt; ran = true; }
    const slow = this.slowWalk && !ran;
    p.pace.walk = slow ? 1.45 : 4.6; p.pace.like = slow; p.pace.run = this.canRun ? (this.dash > 0 ? 10.4 : 7.5) : 4.6; f.run = ran;
    if (this.disguise > 0) this.disguise -= dt;
    this.use(f, still);
    if (this.solids && !p.seat) for (const a of this.people.list) {
      if (!a.on || a.soft || a.pose === 'sit') continue;
      let dx = p.pos.x - a.x, dz = p.pos.z - a.z; const d2 = dx * dx + dz * dz;
      if (d2 > 0.27 || Math.abs(p.pos.y - a.y) > 1.5) continue;
      let d = Math.sqrt(d2); if (d < 1e-3) { dx = 1; dz = 0; d = 1; }
      p.pos.x = a.x + dx / d * 0.52; p.pos.z = a.z + dz / d * 0.52;
    }
    p.update(dt, f, ctx.world.colliders, cam);
    if (f.moveX || f.moveY) { this.stepT -= dt * Math.hypot(p.vel.x, 1) * (ran ? 1.55 : slow ? 0.62 : 1); if (this.stepT <= 0 && p.onGround) { this.stepT = 0.42; this.sfx.play('step', slow ? 0.03 : ran ? 0.14 : 0.08); } }
    // ---- the others
    if (this.crowdOn) {
      ctx.crowd.forEachVisible((x, y, z) => { const dx = p.pos.x - x, dz = p.pos.z - z, d = Math.hypot(dx, dz); if (d < 0.56 && d > 1e-4 && Math.abs(p.pos.y - y) < 1.6) { p.pos.x = x + dx / d * 0.56; p.pos.z = z + dz / d * 0.56; } });
      ctx.crowd.update(dt, cam, p.pos, true);
    }
    this.moves.work(ctx.tier.tier === 'low' ? 1.2 : 1.8);
    this.doorT -= dt;
    if (this.inLevel && this.doorT <= 0) { this.doorT = 0.12; this.goers.length = 0; for (const a of this.people.list) if (a.on && a.speed > 0.3 && (a.k < 0 || this.nav.indoor(a.k))) this.goers.push(a); if (this.allowDoor) this.goers.push(p.pos); if (this.goers.length) this.moves.doors(this.goers); }
    // ---- the camera
    this.view(raw, cam);
    this.people.update(dt, cam);
    this.ui.speed(this.dash > 0 ? 0.85 : 0);
    this.skills.show();
    this.ui.update(cam);
    this.sfx.ears(p.pos.x, p.pos.y + 1.5, p.pos.z, p.yaw);
    this.sfx.play4(1 + this.tense);
  }
  private stepT = 0; private goers: { x: number; y: number; z: number }[] = [];
  private look = new THREE.Vector3(); private inShot = false;
  private view(dt: number, cam: THREE.PerspectiveCamera) {
    const s = this.shot, p = this.player;
    this.at.copy(p.pos);
    if (s) {
      const k = !this.inShot || !s.ease ? 1 : 1 - Math.exp(-dt * s.ease);
      this.eye.lerp(this.tmp.set(s.x, s.y, s.z), k); this.look.lerp(this.tmp.set(s.tx, s.ty, s.tz), k);
      cam.position.copy(this.eye); cam.up.set(0, 1, 0); cam.lookAt(this.look);
      const fov = s.fov ?? this.baseFov; if (Math.abs(cam.fov - fov) > 0.05) { cam.fov += (fov - cam.fov) * k; cam.updateProjectionMatrix(); }
      this.inShot = true; this.at.copy(this.eye); this.at.y -= 1.4;
    } else {
      this.eye.copy(cam.position); cam.getWorldDirection(this.tmp); this.look.copy(cam.position).addScaledVector(this.tmp, 5);
      const fov = this.baseFov + (this.dash > 0 ? 11 : 0);
      if (Math.abs(cam.fov - fov) > 0.05) { cam.fov += (fov - cam.fov) * Math.min(1, dt * 8); cam.updateProjectionMatrix(); }
      this.inShot = false;
    }
    const near = this.nav.indoor(this.pk) || s ? Math.min(this.baseNear, 0.12) : this.baseNear;
    if (cam.near !== near) { cam.near = near; cam.updateProjectionMatrix(); }
    if (this.shake > 0.002) { this.shake *= Math.exp(-dt * 6); cam.position.x += rnd(-1, 1) * this.shake; cam.position.y += rnd(-1, 1) * this.shake; }
    cam.updateMatrixWorld(true);
  }
  private eye = new THREE.Vector3(); private tmp = new THREE.Vector3();

  /** The hint line and the phone's round button away. */
  private noHint(): void { for (const id of ['prompt', 'btn-use']) document.getElementById(id)!.classList.add('hidden'); }
  /** E: what the level says, else stand up, a door, a seat; and the words for it. */
  private use(f: Frame, still: boolean) {
    const p = this.player, w = this.ctx.world, el = document.getElementById('prompt')!, btn = document.getElementById('btn-use')!, T = this.ctx.touch;
    let text = '', short = '';
    if (still) { el.classList.add('hidden'); btn.classList.add('hidden'); return; }
    if (this.act) { text = this.act.text; short = this.act.short; if (f.use) this.act.fn(); }
    else {
      const door = !p.seat && this.allowDoor ? w.doorNear(p.pos, p.yaw) : null, seat = !door && !p.seat && this.allowSeat ? w.seatNear(p.pos, p.yaw) : null;
      if (f.use) { if (p.seat) p.stand(); else if (door) w.toggleDoorsNear(p.pos, p.yaw); else if (seat) { this.seatAt.copy(p.pos); p.sit(seat); this.sfx.play('sit', 0.4); } }
      if (p.seat) { text = '站起来'; short = '站起'; } else if (door && (!this.inLevel || door.close)) { short = door.target > 0.5 ? '关门' : '开门'; text = short; } else if (seat) { text = '坐下'; short = '坐下'; }
    }
    const say = T ? `点“${short}”` : `按 E ${text}`;
    if (text && el.textContent !== say) { el.textContent = say; btn.textContent = short; }
    el.classList.toggle('hidden', !text); btn.classList.toggle('hidden', !text);
  }

  pause(on: boolean) { this.paused = on; this.sfx.pause(on); if (on && this.ui.phoneOpen) this.ui.openPhone(false); if (!on && this.freeMouse) this.ctx.mouse(true); }
  get isPaused() { return this.paused; }
  leave() {
    if (this.done) return;
    this.done = true;
    this.script.return(undefined);
    this.reset();
    this.noHint();
    const { player: p, camera: c, world: w, minimap, touch } = this.ctx, b = this.before;
    minimap.overlay = null; this.ctx.keys(null);
    p.pace.walk = 4.6; p.pace.run = 7.5; p.pace.like = false; p.firstPerson = b.fp;
    if (this.look0) p.setLook(this.look0);
    w.passLeaves = false;
    w.doors.forEach((d, i) => { d.target = b.doors[i] ?? 0; });
    c.fov = this.baseFov; c.near = this.baseNear; c.updateProjectionMatrix();
    this.people.dispose(); this.ui.dispose(); this.sfx.close();
    if (!touch && document.getElementById('panel')!.classList.contains('hidden')) this.ctx.mouse(false);
  }
  /** The player's own look, while one wears another. */
  look0: ClubContext['profile']['look'] | null = null;
  /** A pose for the player as long as f says (joint angles as in gait.ts). */
  pose(f: ((j: Joints, dt: number) => boolean) | null) { this.player.posed = f; }
}
export { pick, rnd, wrap };

export async function startHunt(ctx: ClubContext, start: LevelId | 'daily' | '' = ''): Promise<ClubGame> {
  const sfx = new Sfx(), ui = new UI(sfx, ctx.touch);
  ui.fade(true, 0);
  try {
    const nav = await BattleNav.load(ctx.nav, ctx.file);
    await ctx.breathe();
    void sfx.open(ctx.breathe);
    const g = new Game(ctx, nav, sfx, ui, start);
    ctx.keys(g.key);
    g.people.warm();
    g.people.prime(true);
    await Promise.all([ctx.shaders(g.people.group), rehearse(ctx.touch)]);
    g.people.prime(false);
    ui.fade(false, 500);
    return g;
  } catch (e) { ui.dispose(); sfx.close(); throw e; }
}
