import type { Game, Script } from './hunt';
import { rnd } from './people';

/** Now and then on the free campus somebody takes one's own picture from behind: turn round and catch him, for a laugh and a star on the record. */
let next = 0;
export function* prank(g: Game, over: () => boolean = () => false): Script {   // over: one has something better to do (arrived, chose another on the phone)
  if (!next) next = g.t + rnd(45, 80);
  if (g.t < next || g.t < 20 || g.ui.phoneOpen || !g.player.onGround || g.nav.indoor(g.cell)) return;
  next = g.t + rnd(150, 260);
  const p = g.pos, y = g.player.yaw, R = 9;
  const x = p.x + Math.sin(y + 0.25) * R, z = p.z + Math.cos(y + 0.25) * R;
  if (!g.cast.clear(p.x, p.y + 1.5, p.z, x, p.y + 1.5, z)) { next = g.t + 6; return; }
  const a = g.people.add(x, p.y, z);
  if (!g.moves.put(a, x, p.y, z) || Math.abs(a.y - p.y) > 0.8) { g.people.remove(a); next = g.t + 6; return; }
  a.turn = a.yaw = Math.atan2(a.x - p.x, a.z - p.z); a.pose = 'phone';
  const c = g.picture({ x: a.x, y: a.y + 1.55, z: a.z, yaw: Math.atan2(a.x - p.x, a.z - p.z), pitch: -0.05, fov: 34 }, 480, 320, { me: true });
  g.sfx.at('shutter', a.x, a.y, a.z, 1, 40);
  yield* g.wait(0.5);
  g.ui.msg('six', '回头', c); g.ui.big('你被偷拍了！', 'r s', 1500, '他就在你身后');
  let t = 0, hit = false; a.dirX = a.x - p.x; a.dirZ = a.z - p.z; { const l = Math.hypot(a.dirX, a.dirZ) || 1; a.dirX /= l; a.dirZ /= l; }
  const solid = g.solids; g.solids = false;
  try {
    while (t < 22 && !over()) {
      t += g.dt;
      const d = g.near(a);
      if (t > 1.1) { a.pose = 'stand'; g.moves.flee(a, g.dt, 7 - Math.min(1.6, t * 0.09), [p], { fear: 20 }); } else g.moves.stop(a, g.dt);
      g.ui.mark(1, { x: a.x, y: a.y + 2.2, z: a.z }, '偷拍的', 'r');
      if (d < 1.05) { hit = true; break; }
      if (d > 48) break;
      yield;
    }
  } finally { g.ui.mark(1, null); g.solids = solid; }
  if (hit) { a.pose = 'caught'; g.sfx.play('catch', 0.7); g.say(a, '删了删了，我这就删', 2.4); g.ui.big('逮住了！', 'g s', 1200); g.save.caught++; g.store(); for (let i = 0; i < 2.5; i += g.dt) { g.moves.stop(a, g.dt); yield; } } else if (!over()) g.ui.msg('six', '拍得不错吧，发朋友圈了');
  a.pose = 'stand';
  for (let i = 0; i < 6 && g.near(a) < 30 && !over(); i += g.dt) { g.moves.flee(a, g.dt, 6, [p], { fear: 40 }); yield; }
  g.people.remove(a);
}
