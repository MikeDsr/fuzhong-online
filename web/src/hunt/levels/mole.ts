import type { Game, Outcome, Script } from '../hunt';
import { caught, chase } from '../chase';
import type { Actor } from '../people';
import { SIX, type LevelId } from '../save';
import { HELP_NAME, TEXT } from '../words';

/** 揪内鬼: one of the three who gave hints lied now and then. They stand in the 图书馆; what they said is held against where it really was. */
const LOOKS = [{ gender: 'm', hair: 'short', hairColor: 'black' }, { gender: 'm', hair: 'buzz', hairColor: 'darkbrown' }, { gender: 'f', hair: 'pony', hairColor: 'black' }] as const;
const EXCUSE = ['我一直都在帮你啊，你翻翻记录', '别看我，我说的都是我以为的', '我每次都查过地图才说的'];
export function* mole(g: Game): Script<Outcome> {
  const s = g.save, who = s.mole;
  // (levels played before the hints were kept, or started from the menu: what each would have said)
  for (const id of SIX) for (let w = 0; w < 3; w++) if (!s.asked.some((q) => q.startsWith(`${w}|${id}|`))) s.asked.push(`${w}|${id}|${((SIX.indexOf(id) + who) % 2 === 0 && w === who ? TEXT[id].lie : TEXT[id].hint)[w]}`);
  g.crowd(false);
  const L: Actor[] = [];
  const [cx, cy, h] = SPOT;
  yield* g.black(() => { g.put(cx, -cy - 3.6, h, Math.PI); for (let i = 0; i < 3; i++) { const a = g.people.add(0, 0, 0, { ...LOOKS[i] }); g.moves.put(a, cx + (i - 1) * 1.5, h, -(cy - (i === 1 ? 0.4 : 0))); a.turn = a.yaw = 0; a.pose = 'guard'; a.look2 = g.pos; L.push(a); } });
  g.sfx.music('mole', 0.45);
  g.ui.goal('他们三个里面，有一个在报信', g.ctx.touch ? '走近谁就能指认谁；点“手机”看说过的话' : '走近谁就能按 <kbd>E</kbd> 指认谁；按 <kbd>1</kbd> 翻聊天记录');
  g.hold = true; g.shot = { x: cx + 1.1, y: h + 1.7, z: -cy - 3.7, tx: cx - 0.1, ty: h + 1.1, tz: -cy, fov: 52 };
  yield* g.talk([['课代表', '人都到齐了，说吧，什么事。'], ['后桌', '六个老六都抓完了，不该庆祝吗？'], ['同桌', '他是想说，我们中间有人给老六报信。']]);
  g.shot = null; g.hold = false;
  const log = () => `<div class="h-q" style="width:min(760px,94vw)"><h2>聊天记录</h2><p>左边是最后抓到人的地方。谁说的地方对不上，谁就有问题。</p><div class="h-tab">${SIX.map((id) => `<div><b>${TEXT[id].place}</b>${[0, 1, 2].map((w) => `<p><i>${HELP_NAME[w]}</i>${said(s.asked, w, id)}</p>`).join('')}</div>`).join('')}</div><div class="h-row"><button data-a="ok">看完了</button></div></div>`;
  yield* g.choose(log());
  let got = -1, t = 0;
  while (got < 0) {
    t += g.dt;
    for (const a of L) { g.moves.stop(a, g.dt); a.turn = Math.atan2(a.x - g.pos.x, a.z - g.pos.z); }
    const a = g.aim(L, 2.4), i = a ? L.indexOf(a) : -1;
    L.forEach((b, q) => g.ui.mark(q, { x: b.x, y: b.y + 2.15, z: b.z }, HELP_NAME[q], q === i ? 'r' : '', false));
    if (i >= 0) g.act = { text: `指认${HELP_NAME[i]}`, short: '就是你', fn: () => {} };
    if (i >= 0 && g.f.use) { g.f.use = false; g.say(L[i], EXCUSE[i], 3); const c = yield* g.choose(`<div class="h-q"><h2>是${HELP_NAME[i]}吗？</h2><p>“${EXCUSE[i]}”</p><p>只有一次机会。选错了，最后没人帮你。</p><div class="h-row"><button data-a="yes">就是你</button><button data-a="log">再看看聊天记录</button><button data-a="no">再想想</button></div></div>`); if (c === 'yes') got = i; else if (c === 'log') yield* g.choose(log()); }
    else if (g.keyNow === 'Digit1' || (g.ctx.touch && t > 14 && t < 14.02)) yield* g.choose(log());
    yield;
  }
  g.ui.unmark();
  const right = got === who; s.moleWrong = !right;
  const six = L[who];
  if (right) yield* g.talk([[HELP_NAME[who], '……'], [HELP_NAME[(who + 1) % 3], '真的是你？'], [HELP_NAME[who], '他们答应每天帮我占座！']]);
  else { g.sfx.play('wrong', 0.8); g.ui.big('冤枉人了', 'r', 1500); yield* g.talk([[HELP_NAME[got], '不是我。算了，你自己玩吧。'], [HELP_NAME[who], '哈哈，其实是我！']]); }
  g.say(six, '再见了各位！', 2.2); g.ui.big('内鬼跑了！', 'r', 1300);
  const rest = L.filter((a) => a !== six);
  const n = yield* chase(g, six, { speed: right ? 6.9 : 7.2, tire: 24, max: 90, lead: 1.7, indoors: true, goal: `追上${HELP_NAME[who]}！`, lines: ['占座真的很香啊', '图书馆里不许跑！', '我也是有苦衷的', '他们给得太多了'], each: (dt) => { if (right) for (const [i, a] of rest.entries()) { const d = Math.hypot(a.x - six.x, a.z - six.z); if (d > 2.5) g.moves.descend(a, dt, g.near2(), 5.6, i ? 1 : -1); else g.moves.stop(a, dt); } } });
  if (n < 0) return { win: false, stars: 0, lines: [], note: `${HELP_NAME[who]}从书架后面溜走了` };
  const pic = yield* caught(g, six, TEXT.mole.caught);
  return { win: true, stars: right ? (n < 30 ? 3 : 2) : 1, lines: [['内鬼', HELP_NAME[who]], ['你选的', HELP_NAME[got]]], note: right ? `${HELP_NAME[(who + 1) % 3]}和${HELP_NAME[(who + 2) % 3]}说，以后有事随时叫他们。` : '真正的内鬼抓到了，可是被冤枉的那个还在生气。终章里没人帮你了。', photo: pic };
}
const SPOT = [123.9, 40.7, 1.5] as const;          // an open place between the shelves, a wall behind them
const said = (l: string[], w: number, id: LevelId) => l.find((q) => q.startsWith(`${w}|${id}|`))?.split('|')[2] ?? '（没说话）';
