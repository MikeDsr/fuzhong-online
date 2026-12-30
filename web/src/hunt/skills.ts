import type { Game } from './hunt';
import { pick, randomLook, type Actor } from './people';
import type { Look } from '../profile';
import type { SkillId } from './save';
import type { SkillView } from './ui';
import { SECRETS } from './words';

/** What one learns from each 老六. In a chase every one of them works once; what it does to the others is the level's business (host). */
export const SKILLS: { id: SkillId; key: string; name: string; what: string }[] = [
  { id: 'whistle', key: 'F', name: '哨子', what: '吹一声，附近的人全部定住' },
  { id: 'hair', key: '1', name: '换发型', what: '20 秒内没人认得出你' },
  { id: 'dash', key: '2', name: '冲刺', what: '3 秒内跑得比谁都快' },
  { id: 'lunch', key: '3', name: '开饭了', what: '喊一嗓子，附近的人都往餐厅跑' },
  { id: 'door', key: '4', name: '关门', what: '把身后的人关在门后几秒' },
  { id: 'see', key: '5', name: '识破', what: '说出一个秘密，追你的人全停下来听' },
  { id: 'twin', key: '6', name: '替身', what: '放出一个你，往反方向跑' },
];
export type Host = (id: SkillId) => boolean;

export class Skills {
  private on = new Map<SkillId, boolean>();              // there: usable; true: used up
  private host: Host | null = null;
  private view: SkillView[] = []; twin: Actor | null = null; private twinT = 0;
  private lookBack = 0;
  private worn: Look | null = null;
  /** What one looks like now. */
  get look() { return this.worn ?? this.g.ctx.profile.look; }
  constructor(private g: Game) {}
  has(id: SkillId) { return this.g.save.seen.includes('skill:' + id); }
  learn(id: SkillId) { if (!this.has(id)) this.g.save.seen.push('skill:' + id); }
  /** Lays out what one has (or the given ones), each for one use. */
  arm(host: Host, only?: SkillId[]) {
    this.on.clear(); this.host = host;
    for (const s of SKILLS) if (this.has(s.id) && (!only || only.includes(s.id))) this.on.set(s.id, false);
    this.view = SKILLS.filter((s) => this.on.has(s.id)).map((s) => ({ id: s.id, key: s.key, name: s.name, state: 'on', left: 0 }));
    if (this.on.has('whistle')) { this.g.canWhistle = true; this.g.onWhistle = () => this.use('whistle'); this.g.ui.whistleBtn(true); }
  }
  clear() { this.on.clear(); this.host = null; this.view = []; this.twin = null; this.unwig(); }
  get left() { return [...this.on.values()].filter((u) => !u).length; }
  byKey(n: number) { const s = SKILLS.find((q) => q.key === String(n)); if (s) this.use(s.id); }
  use(id: SkillId) {
    const g = this.g;
    if (!this.host || this.on.get(id) !== false || g.hold || g.dt === 0) return;
    if (!this.host(id)) return;
    this.on.set(id, true); this.view.find((v) => v.id === id)!.state = 'used';
    const p = g.pos;
    switch (id) {
      case 'whistle': g.sfx.play('whistle', 0.8); g.ui.big('定！', 'y s', 900); break;
      case 'hair': { g.sfx.play('smoke', 0.7); this.wig(20); g.me('（换了个发型）'); break; }
      case 'dash': g.dash = 3; g.sfx.play('sprint', 0.8); break;
      case 'lunch': g.sfx.play('gasp', 0.6); g.me('开饭了！！', 2.2); g.ui.big('开饭了！', 'y s', 1100); break;
      case 'door': g.sfx.play('knock', 0.9); g.sfx.play('stamp', 0.8); g.me('先别过来！'); break;
      case 'see': g.sfx.play('gasp', 0.5); g.me(pick(SECRETS), 3); break;
      case 'twin': { g.sfx.play('smoke', 0.8); const a = g.people.add(p.x, p.y, p.z, { ...g.skills.look }); g.moves.put(a, p.x, p.y, p.z); a.dirX = Math.sin(g.player.yaw); a.dirZ = Math.cos(g.player.yaw); a.tag = 'twin'; this.twin = a; this.twinT = 9; break; }
    }
  }
  /** Another head for a while. */
  wig(sec: number) { const g = this.g, l = this.look; g.look0 ??= { ...l }; let n = randomLook(l.gender); for (let i = 0; i < 8 && n.hair === l.hair; i++) n = randomLook(l.gender); g.player.setLook(n); this.worn = n; g.disguise = sec; this.lookBack = 1; }
  private unwig() { if (this.lookBack && this.g.look0) { this.g.player.setLook(this.g.look0); this.g.look0 = null; } this.worn = null; this.lookBack = 0; }
  show() {
    const g = this.g;
    if (this.lookBack && g.disguise <= 0) { this.unwig(); g.sfx.play('pop', 0.4); }
    if (this.twin) { this.twinT -= g.dt; g.moves.flee(this.twin, g.dt, 6.8, [g.pos], { fear: 60 }); if (this.twinT <= 0) { g.sfx.at('smoke', this.twin.x, this.twin.y, this.twin.z, 0.8, 60); g.people.remove(this.twin); this.twin = null; } }
    g.ui.skills(this.view);
  }
}
