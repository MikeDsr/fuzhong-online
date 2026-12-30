import * as THREE from 'three';
import { buildAvatar, disposeAvatar, type Avatar } from './avatar';
import { HAIRS, HAIR_COLORS, saveProfile, type Gender, type Profile } from './profile';
import './menu.css';
import { culture, loadHunt, today as huntDay, type StoryStart } from './hunt/save';
import { BEST_MAX, DAYS, EVENTS, MEET_MAX, RECENT_MAX, clubsScore, cultureScore, fmt, sportsParts, sportsScore, totalScore, type Board, type Growth, type MeetRecord, type Parts } from './growth';
import { boardCsv, boardPicture, download, safeName, savePng, today, transcript } from './report';
import { TIER_NAME, type Tier } from './tier';
import { CLUBS, clubScore, type Club } from './club';
import { checkName, checkPassword, cleanName, type AccountService } from './account';

/**
 * The menu (Tab, Esc, or ≡ on phones): 游戏 (continue + settings), 角色 (looks + name, with a turning
 * preview), 成长 (scores, 运动会 sign-up, recent meets), 社团 (club.ts), 佳贤榜 (top ten), 游戏介绍, 关于作者.
 * Each page is a piece of paper from school (menu.css): 答题卡, 学生卡, 试卷, 宣传栏, 光荣榜, 校报, a ruled page for 关于作者.
 * It only edits the profile and calls back; main.ts applies the changes and runs the meet.
 */
export interface PanelHooks {
  onResume: () => void;                 // 继续游戏
  onLook: (p: Profile) => void;         // gender / hair / colour changed
  onSettings: (p: Profile) => void;     // sensitivity, fps shown
  onView: (firstPerson: boolean) => void;
  isFirstPerson: () => boolean;
  quality: () => { tier: Tier; auto: boolean; detected: Tier; autoTier: Tier; capped: boolean; gpu: string };   // the running tier
  onMeet: () => void;                   // 报名参加运动会
  meetBlocked: () => string;            // why a meet cannot start now ('' = it can)
  onClub: (c: Club) => void;            // 社团: start one
  onClubLeave: () => void;
  onLobby: () => void;                  // out of its game, back to its lobby
  clubOn: () => '' | 'lobby' | 'match'; // one is open: in its lobby / in a game
  onStory: (s: StoryStart) => void;     // 《附中抓老六》: go on with it / today's 课间
  storyOn: () => boolean;               // it is what is on
  onBoard: () => Promise<void>;         // one's own line on the 佳贤榜, worked out anew
  clubBlocked: () => string;            // why none can start now
  onEnter: () => void;                  // 进入校园 (as the logged-in player or as a guest)
}

const $ = (id: string) => document.getElementById(id)!;

export class Panel {
  isOpen = false;
  private tab = 'game';
  private preview: Preview | null = null;

  private result: { r: MeetRecord; best: boolean } | null = null;
  private sheet: HTMLCanvasElement | null = null;
  private get name() { return this.profile.name.trim() || '无名同学'; }

  /** false until the player first enters the campus from the 角色 page (logged in, registered or as a guest):
   * until then the menu does not close on Tab, Esc or a click beside it. */
  entered = false;
  private mode: 'login' | 'register' = 'login';
  private busy = false;

  constructor(private profile: Profile, private hooks: PanelHooks, private growth: Growth, private board: Board,
              private acct: AccountService) {
    const root = $('panel');
    root.querySelectorAll<HTMLButtonElement>('.tabs button').forEach((b) =>
      b.addEventListener('click', () => this.show(b.dataset.tab!)));
    $('resume').addEventListener('click', () => hooks.onResume());
    // a click on the dim backdrop (outside the card) also continues
    root.addEventListener('pointerdown', (e) => { if (e.target === root && this.entered) hooks.onResume(); });
    $('enter').addEventListener('click', () => { this.entered = true; hooks.onEnter(); });
    this.initAccount();

    // ---- 游戏
    const sens = $('set-sens') as HTMLInputElement;
    sens.value = String(profile.sens);
    const sensV = () => { $('set-sens-v').textContent = `${Math.round(profile.sens * 100)}%`; };
    sensV();
    sens.addEventListener('input', () => {
      profile.sens = Number(sens.value);
      sensV();
      this.save();
      hooks.onSettings(profile);
    });
    this.seg('set-view', (v) => hooks.onView(v === '1'));
    this.seg('set-fps', (v) => {
      profile.showFps = v === '1';
      this.save();
      hooks.onSettings(profile);
    });
    this.seg('set-quality', (v) => {
      profile.quality = v as Profile['quality'];
      if (v === 'auto') profile.autoCap = null;          // 自动 chosen again: detect afresh next start
      this.save();
      this.qualityInfo();
    });
    $('quality-info').addEventListener('click', (e) => { if ((e.target as HTMLElement).tagName === 'BUTTON') location.reload(); });

    // ---- 角色
    this.seg('role-gender', (v) => {
      const g = v as Gender;
      if (g === profile.look.gender) return;
      profile.look.gender = g;
      profile.look.hair = HAIRS[g][0][0];
      this.fillHair();
      this.lookChanged();
    });
    this.fillHair();
    const sw = $('role-color');
    for (const [key, [css, label]] of Object.entries(HAIR_COLORS)) {
      const b = document.createElement('button');
      b.dataset.v = key;
      b.title = label;
      b.style.background = css;
      b.addEventListener('click', () => {
        profile.look.hairColor = key;
        this.lookChanged();
      });
      sw.appendChild(b);
    }
    const name = $('role-name') as HTMLInputElement;
    name.value = profile.name;
    name.addEventListener('input', () => {
      if (this.acct.current()) return;               // a player with an account is called by the user name
      profile.name = name.value.slice(0, 12);
      $('id-name').textContent = this.name;
      this.save();
    });

    this.initClubs();
    // (考号 on the 答题卡: made from the player's random id)
    const no = [...growth.pid].slice(0, 8).map((c) => c.charCodeAt(0) % 10);
    $('omr-no').innerHTML = no.map((d) => `<div><b>${d}</b>${Array.from({ length: 10 }, (_, i) => `<i class="${i === d ? 'on' : ''}">${i}</i>`).join('')}</div>`).join('');
    $('id-no').textContent = no.join('');
    $('to-club').addEventListener('click', () => this.show('club'));
    $('back-lobby').addEventListener('click', () => hooks.onLobby());
    // ---- 成长
    $('meet-start').addEventListener('click', () => { if (!this.hooks.meetBlocked()) this.hooks.onMeet(); });
    $('sheet-open').addEventListener('click', () => void this.openSheet());
    $('sheet-close').addEventListener('click', () => $('sheet').classList.add('hidden'));
    $('sheet').addEventListener('pointerdown', (e) => { if (e.target === $('sheet')) $('sheet').classList.add('hidden'); });
    $('sheet-save').addEventListener('click', () => { if (this.sheet) savePng(this.sheet, `附中Online-成绩单-${safeName(this.name)}-${today()}.png`); });
    // ---- 佳贤榜
    $('board-png').addEventListener('click', async () => {
      await this.hooks.onBoard();
      savePng(await boardPicture(await this.board.top(10), this.growth.pid, this.board.online, (l) => this.photo(l)), `附中Online-佳贤榜-${today()}.png`);
    });
    $('board-csv').addEventListener('click', async () => download(boardCsv(await this.board.top(10)), `附中Online-佳贤榜-${today()}.csv`));
    this.refresh();
  }

  /** Show the meet just finished at the top of the 成长 page (the next open goes there). */
  meetResult(r: MeetRecord, best: boolean) {
    this.result = { r, best };
    this.tab = 'growth';
  }

  clearResult() { this.result = null; }

  open(tab?: string) {
    this.isOpen = true;
    const on = this.hooks.clubOn();
    $('leave-club').textContent = this.hooks.storyOn() ? '离开抓老六，回校园' : '离开社团，回校园'; $('back-lobby').textContent = this.hooks.storyOn() ? '退出这一关' : '退出这一局，回大厅';
    $('leave-club').classList.toggle('hidden', !on); $('back-lobby').classList.toggle('hidden', on !== 'match');
    $('omr-name').textContent = $('ex-name').textContent = this.name;
    $('panel').classList.remove('hidden');
    this.refresh();
    this.show(tab ?? this.tab);
    this.accountView();
  }

  close() {
    this.isOpen = false;
    $('panel').classList.add('hidden');
    $('sheet').classList.add('hidden');
    (document.activeElement as HTMLElement | null)?.blur?.();
    this.preview?.stop();
  }

  /** Opened behind the loading page: the figure is drawn four times a second only, the rest of the time goes to the loading. */
  unseen(v: boolean) { if (this.preview) this.preview.rare = v; }

  /** The figure's little renderer, made ready behind the opening (it held the first moment at the gate up). */
  warm() {
    this.preview ??= new Preview($('role-preview') as HTMLCanvasElement);
    this.preview.setLook(this.profile);
    this.preview.once();
  }

  /** A photo for the 佳贤榜 and the 成绩单 (kept: it is drawn once for every look). */
  private photos = new Map<string, string>();
  photo(look: Profile['look']) {
    const k = JSON.stringify(look);
    let v = this.photos.get(k);
    if (!v) { this.preview ??= new Preview($('role-preview') as HTMLCanvasElement); this.photos.set(k, v = this.preview.photo(look)); this.preview.setLook(this.profile); }
    return v;
  }

  private show(tab: string) {
    this.tab = tab;
    $('panel').querySelectorAll<HTMLElement>('.tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
    $('panel').querySelectorAll<HTMLElement>('section[data-page]').forEach((s) =>
      s.classList.toggle('hidden', s.dataset.page !== tab));
    if (tab === 'role' && this.isOpen) {
      this.preview ??= new Preview($('role-preview') as HTMLCanvasElement);
      this.preview.setLook(this.profile);
      this.preview.start();
    } else {
      this.preview?.stop();
    }
    if (tab === 'growth') this.renderGrowth();
    if (tab === 'club') for (const f of this.clubViews) f();
    if (tab === 'board') void this.renderBoard();
  }

  // ---------------------------------------------------------------- 社团 (src/club.ts)
  private initClubs() {
    const list = $('club-list');
    for (const c of CLUBS) {
      const e = document.createElement('article');
      e.className = 'poster';
      e.innerHTML = `<div class="ps-pic" style="background-image:url(${c.pic})"><h3>${c.name}</h3><p>${c.line}</p></div><div class="ps-text"><p>${c.about}</p><ul>${c.facts.map((t) => `<li>${t}</li>`).join('')}</ul><p class="ps-rec"></p><button class="go">进入大厅</button><p class="note ps-why"></p><small>社长 ${c.head}</small></div>`;
      const go = e.querySelector<HTMLButtonElement>('.go')!;
      go.addEventListener('click', () => { if (this.hooks.clubOn()) this.hooks.onResume(); else if (!this.hooks.clubBlocked()) this.hooks.onClub(c); });
      this.clubViews.push(() => {
        const on = this.hooks.clubOn(), why = on ? '' : this.hooks.clubBlocked();
        go.disabled = !!why; go.textContent = on === 'match' ? '回到这一局' : on ? '回到大厅' : '进入大厅';
        e.querySelector('.ps-why')!.textContent = why;
        e.querySelector('.ps-rec')!.textContent = c.record();
      });
      list.appendChild(e);
    }
    list.insertAdjacentHTML('beforeend', '<article class="call"><h3>社长招募</h3><p>有自己的玩法点子？</p><p>以后会开放共创：你来做玩法，审核通过就加进游戏，你就是这个社团的社长。</p></article><article class="blank"><p>这里空着，等你的社团</p></article>');
    $('leave-club').addEventListener('click', () => this.hooks.onClubLeave());
    $('story-go').addEventListener('click', () => { if (this.hooks.clubOn()) this.hooks.onResume(); else if (!this.hooks.clubBlocked()) { this.hooks.onResume(); this.hooks.onStory(''); } });
    $('story-daily').addEventListener('click', () => { if (!this.hooks.clubOn() && !this.hooks.clubBlocked()) { this.hooks.onResume(); this.hooks.onStory('daily'); } });
  }
  private clubViews: (() => void)[] = [];

  private renderGrowth() {
    const g = this.growth, all = totalScore(g);
    $('g-total').textContent = $('g-total2').textContent = fmt(all);
    $('g-culture').textContent = fmt(cultureScore(g));
    $('g-sports').textContent = fmt(sportsScore(g));
    $('g-club').textContent = fmt(clubsScore());
    const lines = (p: Parts, what: string, recent: string) => [[what, p.best, BEST_MAX], [recent, p.recent, RECENT_MAX]].map(([n, v, m]) => `<div class="part"><span>${n}</span><b>${fmt(Math.round(+v * 10) / 10)}</b><small>/ ${m}</small><i><u style="width:${+v / +m * 100}%"></u></i></div>`).join('');
    const h = loadHunt(), c = culture(h), n = Object.keys(h.done).length, on = this.hooks.clubOn(), no = on ? '' : this.hooks.clubBlocked(), did = h.daily.list.some((d) => d.day === huntDay());
    $('culture-parts').innerHTML = ([['抓老六主线', c.main, 60], ['课间十分钟最高记录', c.best, 45], [`近 ${DAYS} 天课间积累`, c.recent, 45]] as const).map(([t, v, m]) => `<div class="part"><span>${t}</span><b>${fmt(v)}</b><small>/ ${m}</small><i><u style="width:${v / m * 100}%"></u></i></div>`).join('');
    $('story-go').textContent = this.hooks.storyOn() ? '继续' : n === 0 ? '开始抓老六' : n < 9 ? `继续抓老六（${n} / 9）` : '再玩一遍抓老六';
    ($('story-go') as HTMLButtonElement).disabled = !!no || (!!on && !this.hooks.storyOn());
    ($('story-daily') as HTMLButtonElement).disabled = !!no || !!on || !h.done.statue; $('story-daily').textContent = !h.done.statue ? '每日课间十分钟（抓到第一个老六后开放）' : did ? '每日课间十分钟（今天已玩，可再刷高分）' : '每日课间十分钟';
    $('sports-parts').innerHTML = lines(sportsParts(g), `最好一届运动会${g.best ? `（${fmt(g.best.total)} / ${MEET_MAX}）` : ''}`, `近 ${DAYS} 天参赛积累`);
    $('club-parts').innerHTML = lines(clubScore(), '社团最高记录', `近 ${DAYS} 天社团积累`);
    const why = this.hooks.meetBlocked();
    ($('meet-start') as HTMLButtonElement).disabled = !!why;
    $('meet-why').textContent = why;
    $('meet-why').classList.toggle('hidden', !why);
    const res = $('meet-result');
    res.classList.toggle('hidden', !this.result);
    if (this.result) {
      const { r, best } = this.result;
      res.innerHTML = `<p>本届运动会 <b>${fmt(r.total)}</b> / ${MEET_MAX} 分${best ? '<em>新的最好成绩</em>' : ''}</p><div class="chips">${this.chips(r)}</div>`;
    }
    const hist = $('meet-hist');
    hist.textContent = '';
    if (!g.meets.length) hist.innerHTML = '<li class="empty">还没有参加过运动会</li>';
    for (const r of g.meets.slice(0, 6)) {
      const li = document.createElement('li');
      if (g.best && r.at === g.best.at) li.classList.add('best');
      li.innerHTML = `<b>${fmt(r.total)}</b><span class="chips">${this.chips(r)}</span><time>${when(r.at)}</time>`;
      hist.appendChild(li);
    }
  }

  /** One chip per event: name, points, the match score. */
  private chips(r: MeetRecord) {
    return EVENTS.map((e) => `<span class="chip">${e.name} ${fmt(r.pts[e.key])}<em>${r.scores[e.key][0]}:${r.scores[e.key][1]}</em></span>`).join('');
  }

  /** 我的成绩单: drawn as a picture, shown over the menu, saved as PNG. */
  private async openSheet() {
    await this.hooks.onBoard();
    const top = await this.board.top(10);
    const i = top.findIndex((e) => e.pid === this.growth.pid);
    this.sheet = await transcript(this.growth, this.name, i >= 0 ? i + 1 : null, this.photo(this.profile.look));
    ($('sheet-img') as HTMLImageElement).src = this.sheet.toDataURL('image/png');
    ($('sheet-img') as HTMLImageElement).alt = `${this.name} 的成绩单`;
    $('sheet').classList.remove('hidden');
  }

  private async renderBoard() {
    const list = $('board-list');
    await this.hooks.onBoard();
    const top = await this.board.top(10);
    list.textContent = '';
    for (let i = 0; i < 10; i++) {
      const e = top[i], li = document.createElement('li');
      li.className = `${i < 3 ? `p${i + 1}` : ''}${e ? '' : ' free'}${e?.pid === this.growth.pid ? ' me' : ''}`;
      const n = document.createElement('b');
      n.textContent = e?.name ?? '虚位以待';            // a player's own text: never as HTML
      li.innerHTML = `<span class="no">${'一二三四五六七八九十'[i]}</span>${i < 3 ? `<i class="ph">${e?.look ? `<img src="${this.photo(e.look)}" alt="" />` : ''}</i>` : ''}`;
      li.appendChild(n);
      if (e) li.insertAdjacentHTML('beforeend', `<em>${fmt(e.total)}</em><small>文化 ${fmt(e.culture)}　体育 ${fmt(e.sports)}　社团 ${fmt(e.club)}</small>`);
      list.appendChild(li);
    }
  }

  /** Mark the selected buttons to match the profile. */
  private refresh() {
    const p = this.profile;
    if (this.tab === 'growth' && this.isOpen) this.renderGrowth();
    this.mark('set-view', this.hooks.isFirstPerson() ? '1' : '3');
    this.mark('set-fps', p.showFps ? '1' : '0');
    this.mark('set-quality', p.quality);
    this.qualityInfo();
    this.mark('role-gender', p.look.gender);
    this.mark('role-hair', p.look.hair);
    this.mark('role-color', p.look.hairColor);
  }

  /** 画质: what runs now, what the chip was taken for, and a reload button when the choice differs. */
  private qualityInfo() {
    const q = this.hooks.quality();
    const kind: Record<Tier, string> = { high: '独显电脑', mid: '核显电脑', low: '手机或低配设备' };
    const chip = q.gpu.replace(/^ANGLE \((?:[^,]*), /, '').replace(/ (Direct3D|vs_|\(0x|OpenGL|Metal).*$/, '').replace(/,.*$/, '').trim();
    const auto = this.profile.autoCap ? q.autoTier : q.detected;     // (自动 just chosen again: no cap)
    const want: Tier = this.profile.quality === 'auto' ? auto : this.profile.quality;
    let t = `正在使用 <b>${TIER_NAME[q.tier]}</b>${q.auto ? '（自动）' : ''} · 本机识别为${kind[q.detected]}`;
    if (chip) t += `（${escapeHtml(chip)}）`;
    if (this.profile.autoCap && q.autoTier !== q.detected) t += `<br>之前运行较卡，自动画质已调为 ${TIER_NAME[q.autoTier]}`;
    if (want !== q.tier) t += `<br>已改为 ${TIER_NAME[want]}，重新加载后生效<button>重新加载</button>`;
    $('quality-info').innerHTML = t;
  }

  private fillHair() {
    const el = $('role-hair');
    el.textContent = '';
    for (const [key, label] of HAIRS[this.profile.look.gender]) {
      const b = document.createElement('button');
      b.dataset.v = key;
      b.textContent = label;
      b.addEventListener('click', () => {
        this.profile.look.hair = key;
        this.lookChanged();
      });
      el.appendChild(b);
    }
  }

  // ---------------------------------------------------------------- account (top of the 角色 page)
  private initAccount() {
    const name = $('acct-name') as HTMLInputElement, pass = $('acct-pass') as HTMLInputElement;
    const pass2 = $('acct-pass2') as HTMLInputElement;
    this.seg('acct-mode', (v) => { this.mode = v as 'login' | 'register'; this.msg(''); this.accountView(); });
    $('acct-form').addEventListener('submit', (e) => { e.preventDefault(); void this.submit(); });
    $('acct-logout').addEventListener('click', () => {
      this.acct.logout();
      this.msg('');
      this.profile.name = '';
      this.save();
      this.accountView();
    });
    // registering: say at once whether the name is free
    let t = 0;
    name.addEventListener('input', () => {
      clearTimeout(t);
      if (this.mode !== 'register') { this.msg(''); return; }
      t = window.setTimeout(async () => {
        const why = checkName(name.value);
        if (why) { this.msg(name.value ? why : '', 'err'); return; }
        const v = name.value, taken = await this.acct.nameTaken(v);
        if (v !== name.value || this.mode !== 'register') return;      // typed on meanwhile
        this.msg(taken ? '这个用户名已经有人用了，换一个吧' : '这个用户名可以用', taken ? 'err' : 'ok');
      }, 250);
    });
    for (const el of [pass, pass2]) el.addEventListener('input', () => this.msg(''));
    const a = this.acct.current();
    if (a) this.adopt(a.name, a.look);
    this.accountView();
  }

  private msg(t: string, kind: '' | 'err' | 'ok' = '') {
    const m = $('acct-msg');
    m.textContent = t;
    m.className = `acct-msg ${kind}`;
  }

  /** Show the form or "logged in as", the buttons' words, the name field. */
  private accountView() {
    const me = this.acct.current();
    $('acct-out').classList.toggle('hidden', !!me);
    $('acct-in').classList.toggle('hidden', !me);
    $('acct-local').classList.toggle('hidden', this.acct.online);
    if (me) $('acct-me').textContent = me.name;
    $('id-name').textContent = this.name; $('id-stamp').textContent = me ? '已注册' : '游客卡'; $('id-stamp').classList.toggle('in', !!me);
    const reg = this.mode === 'register';
    $('acct-pass2-row').classList.toggle('hidden', !reg);
    ($('acct-pass') as HTMLInputElement).autocomplete = reg ? 'new-password' : 'current-password';
    $('acct-go').textContent = reg ? '注册并登录' : '登录';
    $('role-title').textContent = reg && !me ? '选择角色（注册时一起保存）' : '选择角色';
    $('enter').textContent = me ? (this.entered ? '继续游戏' : '进入校园') : (this.entered ? '继续游戏（游客）' : '以游客身份进入');
    const nm = $('role-name') as HTMLInputElement;
    nm.disabled = !!me;
    nm.value = me ? me.name : this.profile.name;
    nm.placeholder = me ? '' : '游客的名字（可不填）';
    this.mark('acct-mode', this.mode);
  }

  private async submit() {
    if (this.busy) return;
    const name = ($('acct-name') as HTMLInputElement).value, pass = ($('acct-pass') as HTMLInputElement).value;
    const reg = this.mode === 'register';
    let why = checkName(name) || checkPassword(pass);
    if (!why && reg && pass !== ($('acct-pass2') as HTMLInputElement).value) why = '两次输入的密码不一样';
    if (why) { this.msg(why, 'err'); return; }
    this.busy = true;
    ($('acct-go') as HTMLButtonElement).disabled = true;
    this.msg(reg ? '正在注册…' : '正在登录…');
    try {
      const r = reg ? await this.acct.register(name, pass, this.profile.look) : await this.acct.login(name, pass);
      if (!r.ok) { this.msg(r.error, 'err'); return; }
      ($('acct-pass') as HTMLInputElement).value = '';
      ($('acct-pass2') as HTMLInputElement).value = '';
      this.adopt(r.account.name, r.account.look);
      this.msg(reg ? `注册成功，欢迎你，${cleanName(name)}` : `欢迎回来，${r.account.name}`, 'ok');
      this.accountView();
    } finally {
      this.busy = false;
      ($('acct-go') as HTMLButtonElement).disabled = false;
    }
  }

  /** The account's name and look become the player's. */
  private adopt(name: string, look: Profile['look']) {
    this.profile.name = name;
    this.profile.look = { ...look };
    this.save();
    this.fillHair();
    this.refresh();
    this.preview?.setLook(this.profile);
    this.hooks.onLook(this.profile);
  }

  private lookChanged() {
    void this.acct.saveLook(this.profile.look);        // a logged-in player's look goes with the account
    this.save();
    this.refresh();
    this.preview?.setLook(this.profile);
    this.hooks.onLook(this.profile);
  }

  private seg(id: string, fn: (v: string) => void) {
    $(id).addEventListener('click', (e) => {
      const b = (e.target as HTMLElement).closest('button');
      if (!b?.dataset.v) return;
      fn(b.dataset.v);
      this.refresh();
    });
  }

  private mark(id: string, v: string) {
    $(id).querySelectorAll<HTMLElement>('button').forEach((b) => b.classList.toggle('on', b.dataset.v === v));
  }

  private save() {
    saveProfile(this.profile);
  }
}

const escapeHtml = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!));

const when = (t: number) => {
  const d = new Date(t), p = (v: number) => String(v).padStart(2, '0');
  return `${d.getMonth() + 1}月${d.getDate()}日 ${p(d.getHours())}:${p(d.getMinutes())}`;
};

/** The turning figure on the 角色 page: its own small renderer, drawn only while that page is open. */
class Preview {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(30, 1, 0.1, 20);
  private avatar: Avatar | null = null;
  private spin = 0; private t = 0;
  private drag: { id: number; x: number } | null = null;
  private running = false;
  private last = 0;

  constructor(private canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.AgXToneMapping;
    this.renderer.toneMappingExposure = 0.9;
    this.scene.add(new THREE.HemisphereLight(0xdfe9f5, 0x6b675f, 1.6));
    const key = new THREE.DirectionalLight(0xfff3e0, 2.2);
    key.position.set(-2, 3, -3);
    const rim = new THREE.DirectionalLight(0xbcd3ec, 1.0);
    rim.position.set(2, 2, 3);
    this.scene.add(key, rim);
    const floor = new THREE.Mesh(new THREE.CircleGeometry(0.55, 40).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.18 }));
    floor.position.y = 0.001;
    this.scene.add(floor);
    this.camera.position.set(0, 1.45, -2.5);
    this.camera.lookAt(0, 1.3, 0);
    canvas.addEventListener('pointerdown', (e) => {
      this.drag = { id: e.pointerId, x: e.clientX };
      canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener('pointermove', (e) => {
      if (this.drag?.id !== e.pointerId) return;
      this.spin += (e.clientX - this.drag.x) * 0.012;
      this.drag.x = e.clientX;
    });
    const end = () => { this.drag = null; };
    canvas.addEventListener('pointerup', end);
    canvas.addEventListener('pointercancel', end);
  }

  private shown = '';
  setLook(p: Profile) {
    const key = JSON.stringify(p.look);
    if (this.avatar && key === this.shown) return;             // (building the same figure again compiled its shaders again)
    this.shown = key;
    if (this.avatar) {
      this.scene.remove(this.avatar.group);
      disposeAvatar(this.avatar);
    }
    this.avatar = buildAvatar(p.look, true);
    this.scene.add(this.avatar.group);
  }

  /** Head and shoulders in front of blue, as on a school photo. */
  photo(look: Profile['look']) {
    const R = this.renderer, a = buildAvatar(look, false), C = new THREE.PerspectiveCamera(20, 0.8, 0.1, 20), old = this.avatar;
    if (old) old.group.visible = false;
    this.scene.add(a.group);
    C.position.set(0, 1.6, -2.15); C.lookAt(0, 1.5, 0);
    const w = this.canvas.width, h = this.canvas.height, p = R.getPixelRatio();
    R.setPixelRatio(1); R.setSize(320, 400, false);
    this.scene.background = new THREE.Color('#4f8fd0');
    R.render(this.scene, C);
    const url = this.canvas.toDataURL('image/jpeg', 0.9);
    this.scene.background = null;
    this.scene.remove(a.group); disposeAvatar(a);
    if (old) old.group.visible = true;
    R.setSize(w, h, false); R.setPixelRatio(p);
    this.camera.aspect = w / h; this.camera.updateProjectionMatrix();
    return url;
  }

  once() { this.renderer.render(this.scene, this.camera); }

  rare = false;
  start() {
    if (this.running) return;
    this.running = true;
    this.last = performance.now();
    let n = 0;
    const loop = (t: number) => {
      if (!this.running) return;
      if (this.rare && n++ > 3 && t - this.last < 250) { requestAnimationFrame(loop); return; }
      const dt = Math.min(0.1, (t - this.last) / 1000);
      this.last = t;
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (w && h && (this.canvas.width !== Math.round(w * this.renderer.getPixelRatio()) ||
          this.canvas.height !== Math.round(h * this.renderer.getPixelRatio()))) {
        this.renderer.setSize(w, h, false);
        this.camera.aspect = w / h;
        this.camera.updateProjectionMatrix();
      }
      if (!this.drag) { this.t += dt; this.spin += (0.28 * Math.sin(this.t * 0.8) - this.spin) * Math.min(1, dt * 1.5); }      // (a photo: nearly from the front)
      if (this.avatar) this.avatar.group.rotation.y = this.spin;
      this.renderer.render(this.scene, this.camera);
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  stop() {
    this.running = false;
  }
}
