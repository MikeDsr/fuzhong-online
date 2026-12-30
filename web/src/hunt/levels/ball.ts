import type { Game, Outcome, Script } from '../hunt';
import { Hoops } from '../../mini/hoops';
import { Rally } from '../../mini/rally';
import { Pong } from '../../mini/pong';
import type { MeetHooks } from '../../mini/common';
import { caught, chase } from '../chase';
import { TEXT } from '../words';

/** 约球: one of the campus' own games against him (src/mini); then he runs, tired or not. */
export function* ball(g: Game): Script<Outcome> {
  const { scene, camera, player, crowd } = g.ctx;
  const which = yield* g.choose(`<div class="h-q"><h2>比什么？</h2><p>随便挑，他说他都行。赢了他，待会儿他跑不动；输了也能追，就是难一点。</p><div class="h-row"><button data-a="hoops">篮球单挑<small>攻防各五回合</small></button><button data-a="rally">羽毛球<small>先得 7 分</small></button><button data-a="pong">乒乓球<small>先得 7 分</small></button></div></div>`);
  let score: [number, number] | null = null;
  const hooks: MeetHooks = { title: `约球：${{ hoops: '篮球单挑', rally: '羽毛球', pong: '乒乓球' }[which]}`, next: '抓住他！', note: ([a, b]) => `<div class="mg-pts">${a > b ? '他腿都软了，正准备溜' : a === b ? '打平了，他想赖账' : '他赢了，得意地往后退了两步'}</div>`, onDone: (s) => { score = s; }, leave: ['不打了', '他会笑你好几天'] };
  g.crowd(true); player.shadow.visible = false;
  g.sfx.music('none'); g.ui.clean();
  const m = which === 'hoops' ? new Hoops(scene, camera, player, crowd, hooks) : which === 'rally' ? new Rally(scene, camera, player, crowd, hooks) : new Pong(scene, camera, player, crowd, hooks);
  g.mini = m;
  try { while (!score && !m.done) yield; } finally { g.mini = null; if (!m.done) m.leave(); player.shadow.visible = true; }
  const sc = score as [number, number] | null;
  if (!sc) return { win: false, stars: 0, lines: [], note: '球还没打完呢' };
  const win = sc[0] > sc[1];
  // ---- he runs
  const six = g.people.add(0, 0, 0, { gender: 'm', hair: 'buzz', hairColor: 'black' }), p = g.pos;
  yield* g.black(() => { g.put(p.x, p.z, p.y, g.player.yaw); let ok = false; for (let r = 7; r > 3 && !ok; r -= 1.2) for (let i = 0; i < 10 && !ok; i++) { const w = g.player.yaw + Math.PI + i * 0.63, x = p.x + Math.sin(w) * r, z = p.z + Math.cos(w) * r; ok = g.moves.free(g.cell < 0 ? g.moves.cell(p.x, p.y, p.z) : g.cell, p.x, p.z, Math.sin(w), Math.cos(w), r) >= r - 0.6 && g.moves.put(six, x, p.y, z); } if (!ok) g.moves.put(six, p.x + 4, p.y, p.z + 4); g.player.yaw = Math.atan2(g.pos.x - six.x, g.pos.z - six.z); });
  g.say(six, win ? '我……我去喝口水' : '承让承让，回见！', 2.4); g.ui.big('他跑了！', 'r', 1300);
  const t = yield* chase(g, six, { speed: win ? 6.7 : 7.3, tire: win ? 15 : 26, max: 90, lead: win ? 0.8 : 1.2 });
  if (t < 0) return { win: false, stars: 0, lines: [['比分', `${sc[0]} : ${sc[1]}`]], note: '让他溜了，球也没还你' };
  const pic = yield* caught(g, six, TEXT.ball.caught);
  return { win: true, stars: win ? (t < 30 ? 3 : 2) : 1, lines: [['比分', `${sc[0]} : ${sc[1]}`], ['追了', `${Math.round(t)} 秒`]], note: '', best: t, photo: pic };
}
