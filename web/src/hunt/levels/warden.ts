import * as THREE from 'three';
import type { Door } from '../../world';
import type { Game, Outcome, Script } from '../hunt';
import { caught } from '../chase';
import { pick, rnd, type Actor } from '../people';
import { TEXT } from '../words';

/** 躲宿管: a dark corridor of the 2号学生公寓. Five who sit in other people's rooms are fetched and led back to the stairs, each in the steps of the one before; the warden walks up and down with a torch. */
const H = 4.41, Y = 8.35, X0 = -100, X1 = -49.6, HOME = -52.2, SEE = 12.5, HALF = 1.14, TILT = 0.0154;      // the corridor (Blender): along x, its middle y at the stairs
/** The building stands a little askew: the middle of the corridor (Blender y) at x. */
const mid = (x: number) => Y + 0.055 - TILT * (x + 54.2);
interface Kid { a: Actor; door: Door; at: THREE.Vector3; state: 'in' | 'tail' | 'back' | 'home'; tag: string; strip?: THREE.Mesh }

export function* warden(g: Game): Script<Outcome> {
  const W = g.ctx.world, M = g.moves, scene = g.ctx.scene;
  g.crowd(false); g.allowDoor = true;
  const doors = W.doors.filter((d) => d.close && Math.abs(d.center.y - H - 1) < 0.8 && d.center.x > X0 && d.center.x < X1 && Math.abs(-d.center.z - Y) < 2.4 && d.obj.name.startsWith('door_dorm'));
  if (doors.length < 12) throw new Error('warden: no rooms');
  const was = doors.map((d) => d.target);
  // the middle of each doorway (d.center is the leaf's: it goes aside with an open door)
  const way = new Map(doors.map((d) => { const o = d.obj.getWorldPosition(new THREE.Vector3()); return [d, d.center.clone().sub(o).applyAxisAngle(new THREE.Vector3(0, 1, 0), -d.swing * d.t * d.t * (3 - 2 * d.t)).add(o)] as const; })), at = (d: Door) => way.get(d)!;
  // the torch: light on the floor as far as he sees, a beam above it, a lamp in his hand
  const tex = beamTex(), flat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, opacity: 0.75, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
  const g1 = beamGeo(), light = new THREE.Mesh(g1, flat); light.renderOrder = 3; light.frustumCulled = false; scene.add(light);
  const g2 = new THREE.ConeGeometry(1.15, 9, 20, 1, true).rotateX(Math.PI / 2).translate(0, 0, -4.5), air = new THREE.MeshBasicMaterial({ color: 0xffe9b0, transparent: true, opacity: 0.1, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide }), beam = new THREE.Mesh(g2, air); beam.renderOrder = 4; beam.frustumCulled = false; scene.add(beam);
  const g3 = new THREE.PlaneGeometry(0.95, 0.3).rotateX(-Math.PI / 2), glow = new THREE.MeshBasicMaterial({ color: 0xffc94a, transparent: true, opacity: 0.8, depthWrite: false, toneMapped: false, blending: THREE.AdditiveBlending });
  const strips: THREE.Mesh[] = [];
  let strikes = 0, home = Math.min(4, g.from), all = 0;
  try {
    const kids: Kid[] = [];
    let six!: Actor, man!: Actor;
    yield* g.black(() => {
      doors.forEach((d) => { d.target = 0; });
      g.put(HOME + 0.6, -mid(HOME), H, Math.PI / 2);
      const far = doors.filter((d) => at(d).x < HOME - 6).sort((a, b) => at(b).x - at(a).x), step = far.length / 5;
      for (let i = 0; i < 5; i++) {
        const d = far[Math.min(far.length - 1, Math.floor(i * step + rnd(0, step * 0.85)))], c = at(d), a = g.people.add(c.x, H, c.z, i === 4 ? { gender: 'm', hair: 'short', hairColor: 'brown' } : undefined); a.on = false;
        kids.push({ a, door: d, at: c, state: i < home ? 'home' : 'in', tag: i === 4 ? '夜猫子' : '' }); if (i < home) continue;
        const s = new THREE.Mesh(g3, glow); s.position.set(c.x, H + 0.03, c.z + (-c.z > mid(c.x) ? 0.34 : -0.34)); s.renderOrder = 3; scene.add(s); strips.push(s); kids[i].strip = s;
      }
      six = kids[4].a;
      // some rooms stand open: to hide in
      const rest = doors.filter((d) => kids.every((k) => k.door !== d)); for (let i = 1; i < rest.length; i += 3) rest[i].target = 1;
      man = g.people.add(0, 0, 0, { gender: 'm', hair: 'buzz', hairColor: 'black' }, { top: 0x39424e, legs: 0x20242a }); man.scale = 1.05; M.put(man, X0 + 6, H, -mid(X0 + 6)); man.pose = 'guard'; man.turn = -Math.PI / 2;
    });
    g.ui.dim(0.5); g.ui.edge('dark', 0.55); g.sfx.music('spooky', 0.4); g.sfx.music('mole', 0.4);
    g.ui.goal('把五个串门的送回楼梯口', g.ctx.touch ? '去门缝有光的寝室点“敲门”。手电筒照过来就躲进寝室' : '去门缝有光的寝室按 <kbd>E</kbd> 叫人。手电筒照过来就躲进寝室');
    const trail: { x: number; z: number; y: number }[] = [{ x: g.pos.x, y: g.pos.y, z: g.pos.z }];
    let dir = 1, face = 1, swing = 0, wait = 0, alert = 0, goal: number | null = null, say = 3, cool = 0, turnT = rnd(9, 16), hint = true, clk = 0;
    const tail = () => kids.filter((k) => k.state === 'tail');
    while (home < 5) {
      const dt = g.dt; all += dt; wait -= dt; say -= dt; cool -= dt; alert -= dt; turnT -= dt; clk -= dt;
      const p = g.pos, bx = p.x, by = -p.z;
      // ---- through a door one slides past its frame
      if (Math.abs(g.f.moveX) + Math.abs(g.f.moveY) > 0.2) for (const d of doors) {
        const c = at(d), ex = c.x - bx; if (d.target !== 1 || Math.abs(ex) > 0.75 || Math.abs(ex) < 0.04 || Math.abs(c.z - p.z) > 1) continue;
        const gz = -Math.cos(g.player.yaw) * g.f.moveY - Math.sin(g.player.yaw) * g.f.moveX, gx = -Math.sin(g.player.yaw) * g.f.moveY + Math.cos(g.player.yaw) * g.f.moveX;
        if (Math.abs(gz) > Math.abs(gx) * 0.8) p.x += Math.sign(ex) * Math.min(Math.abs(ex), 1.6 * dt);
        break;
      }
      // ---- the trail and who walks in it
      const L = trail[trail.length - 1], moved = Math.hypot(p.x - L.x, p.z - L.z);
      if (moved > 0.12) { trail.push({ x: p.x, y: p.y, z: p.z }); if (trail.length > 160) trail.shift(); }
      let i = 0;
      for (const k of kids) {
        const a = k.a;
        if (k.state === 'tail') {
          i++;
          let left = 0.92 * i, x = p.x, z = p.z, y = p.y;
          for (let q = trail.length - 1; q >= 0 && left > 0; q--) { const t = trail[q], d = Math.hypot(t.x - x, t.z - z); if (d >= left) { x += (t.x - x) * left / d; z += (t.z - z) * left / d; y = t.y; left = 0; } else { left -= d; x = t.x; z = t.z; y = t.y; } }
          const dx = x - a.x, dz = z - a.z, d = Math.hypot(dx, dz), v = Math.min(9, d * 7), s = Math.min(d, v * dt);
          if (d > 0.01) { a.x += dx / d * s; a.z += dz / d * s; } a.y += (y - a.y) * Math.min(1, dt * 12);
          a.speed += ((d > 0.02 ? s / Math.max(dt, 1e-3) : 0) - a.speed) * Math.min(1, dt * 10); if (a.speed < 0.25) { a.speed = 0; a.look2 = man; } else { a.turn = Math.atan2(-dx, -dz); a.look2 = null; }
          a.pose = g.slowWalk || a.speed < 2 ? 'stand' : 'stand';
        } else if (k.state === 'back') {
          const tx = k.at.x, dx = tx - a.x, dz = -mid(a.x) - a.z; a.k = -1; const d = Math.abs(dx), s = 6 * dt; a.speed = 6;
          if (d > 0.4) { a.x += Math.sign(dx) * Math.min(d, s); a.z += dz * Math.min(1, dt * 6); a.turn = dx > 0 ? -Math.PI / 2 : Math.PI / 2; } else { a.on = false; k.state = 'in'; a.speed = 0; k.strip!.visible = true; k.door.target = 0; g.sfx.at('stamp', a.x, a.y, a.z, 0.8, 30); }
        }
      }
      // ---- the warden
      const mx = man.x, run = g.f.run && Math.hypot(g.f.moveX, g.f.moveY) > 0.2, dm = Math.hypot(bx - mx, p.z - man.z);
      if (run && dm < 17 && dm > 3 && cool <= 0 && Math.abs(p.y - man.y) < 1) { cool = 7; goal = bx; alert = 5; g.say(man, '谁在跑？', 2); g.sfx.at('gasp', man.x, man.y, man.z, 0.8, 40); g.ui.msg('back', '他听见脚步声了，别跑！', undefined, true); }
      const sp = alert > 0 ? 2.6 : 1.45 + home * 0.1;
      // (he stops for a moment before he turns round: time to get out of the way)
      if (dir !== face) { M.stop(man, dt); if (swing <= 0) swing = 1; else if ((swing -= dt) <= 0) { face = dir; swing = 0; g.sfx.at('whoosh', man.x, man.y, man.z, 0.35, 25); } }
      else if (wait > 0) { M.stop(man, dt); }
      else {
        if (goal !== null) dir = goal > mx ? 1 : -1;
        const got = dir !== face ? 1 : M.step(man, dt, dir, (-mid(mx) - man.z) * 0.9, sp);
        if (goal !== null && Math.abs(goal - mx) < 1.5) { goal = null; wait = 1.8; g.say(man, pick(['没人啊……', '听错了？', '怪了']), 1.6); }
        else if ((dir > 0 && mx > HOME - 3) || (dir < 0 && mx < X0 + 3) || got < 0.1) { dir = -dir; wait = 0.8; goal = null; }
        else if (turnT <= 0 && goal === null && (dm > SEE + 4.5 || Math.abs(by - mid(bx)) > 1.5)) { turnT = rnd(12, 20); wait = 0.9; dir = -dir; if (dm < 30) g.say(man, pick(['嗯？', '几点了还不睡', '我看见你了啊']), 1.5); }
      }
      man.turn = face > 0 ? -Math.PI / 2 : Math.PI / 2;
      const fx = -Math.sin(man.yaw), fz = -Math.cos(man.yaw);
      light.position.set(man.x, man.y + 0.05, -mid(man.x)); light.rotation.y = Math.abs(Math.sin(man.yaw)) > 0.5 ? (Math.sin(man.yaw) < 0 ? -Math.PI / 2 : Math.PI / 2) - TILT : man.yaw;
      beam.position.set(man.x + fx * 0.3, man.y + 1.15, man.z + fz * 0.3); beam.rotation.set(-0.1, man.yaw, 0, 'YXZ');
      flat.opacity = 0.62 + 0.1 * Math.sin(g.t * 13) * Math.sin(g.t * 3.1);
      // ---- whom the light falls on
      const lit = (o: { x: number; y: number; z: number }) => { if (Math.abs(o.y - man.y) > 1) return false; const f = (o.x - man.x) * Math.sign(fx || 1), l = Math.abs(-o.z - mid(o.x)); if (Math.hypot(o.x - man.x, o.z - man.z) < 1.25 && l < HALF + 0.3) return true; return Math.abs(fx) > 0.6 && f > 0.2 && f < SEE && l < HALF; };
      const back = (k: Kid) => { k.state = 'back'; k.a.look2 = null; const c = -mid(k.a.x); k.a.z = Math.max(c - 0.8, Math.min(c + 0.8, k.a.z)); };
      if (lit(p)) {
        strikes++; g.sfx.play('whistle', 0.7); g.sfx.play('wrong', 0.6); g.quake(0.1); g.ui.edge('red', 0.9); g.ui.big('几点了还串寝！', 'r', 1700, `${'●'.repeat(Math.max(0, 3 - strikes))}${'○'.repeat(Math.min(3, strikes))}`); g.say(man, '都给我回去！', 2.4);
        for (const k of tail()) back(k);
        g.hold = true; for (let t = 0; t < 1.7; t += g.dt) { M.stop(man, g.dt); yield; } g.hold = false;
        if (strikes >= 3) { g.from = home; return { win: false, stars: 0, lines: [['送回去了', `${home} 个`]], note: '宿管把你也登记了' }; }
        yield* g.black(() => { g.put(HOME + 0.6, -mid(HOME), H, Math.PI / 2); trail.length = 0; trail.push({ x: g.pos.x, y: g.pos.y, z: g.pos.z }); M.put(man, X0 + 6, H, -mid(X0 + 6)); dir = face = 1; swing = 0; wait = 1; goal = null; });
        g.ui.edge('dark', 0.55); continue;
      }
      const t = tail(), hitK = t.findIndex((k) => lit(k.a));
      if (hitK >= 0) { g.sfx.play('gasp', 0.8); g.ui.big(`${t.length - hitK} 个被照到了`, 'r s', 1300, '他们跑回去了，再去叫一次'); g.say(man, '站住！', 2); for (const k of t.slice(hitK)) back(k); wait = 1.4; }
      // ---- fetching them, bringing them home
      const near = kids.find((k) => k.state === 'in' && Math.hypot(k.at.x - p.x, k.at.z - p.z) < 1.5);
      if (near) { g.act = { text: '敲门叫人', short: '敲门', fn: () => {} }; if (g.f.use) { g.f.use = false; g.act = null; g.sfx.play('knock', 0.5); near.state = 'tail'; near.a.on = true; near.a.x = near.at.x; near.a.z = near.at.z; near.a.y = H; near.a.seen = false; near.a.soft = true; near.strip!.visible = false; g.say(near.a, near.tag ? '被你找到了，走走走' : pick(['来了来了', '再打一把……', '嘘——', '等我穿鞋', '宿管呢？']), 2); g.ui.big(`带上 ${tail().length} 个`, 's g', 800); } }
      if (bx > HOME - 0.9 && t.length) {
        for (const k of t) { k.state = 'home'; home++; g.say(k.a, pick(['谢了！', '欠你一瓶水', '下次还叫我', '溜了溜了']), 1.6); }
        g.sfx.play('coin', 0.8); g.ui.big(t.length >= 3 ? `一次送回 ${t.length} 个！` : `送回 ${home} / 5`, 'g s', 1200);
        for (const k of t) k.a.t = 1;
      }
      for (const k of kids) if (k.state === 'home') { M.stop(k.a, dt); if ((k.a.t -= dt) < 0 && !k.tag) k.a.on = false; }
      const d1 = man.on ? dm : 99, front = (bx - man.x) * Math.sign(fx || 1) > 0;
      if (front && d1 < 20 && Math.abs(by - mid(bx)) < 2) { if (clk <= 0) { clk = 0.35 + d1 / 28; g.sfx.play('heart', 0.4 + 0.5 * (1 - d1 / 20)); } }
      g.ui.look(front && d1 < 26 ? Math.max(0, 1 - Math.max(0, d1 - 4) / 22) : null, d1 < SEE + 3);
      g.ui.num2(`<small>送回</small> <em>${home}</em><small>/ 5　身后</small> <em>${t.length}</em>　${'●'.repeat(3 - strikes)}<span class="bad">${'○'.repeat(strikes)}</span>`);
      let nk: Kid | null = null, nd = 1e9; for (const k of kids) if (k.state === 'in') { const d = Math.abs(k.at.x - p.x); if (d < nd) { nd = d; nk = k; } }
      if (nk && t.length < 3) g.ui.mark(0, { x: nk.at.x, y: H + 1.7, z: nk.at.z }, '在这间'); else g.ui.mark(0, null);
      g.ui.mark(1, t.length || home === 5 ? { x: HOME + 0.8, y: H + 2, z: -mid(HOME) } : null, '楼梯口', 'g');
      g.ui.mark(2, { x: man.x, y: man.y + 1.95, z: man.z }, '宿管', 'r', false);
      if (hint && dm < 22 && front) { hint = false; g.ui.msg('mate', '光过来了！随便找个开着门的寝室躲进去，往里站一点'); }
      yield;
    }
    g.ui.look(null); g.ui.num2(null); g.ui.unmark(); g.ui.edge(''); g.ui.goal('');
    light.visible = beam.visible = false; man.on = false;
    g.ui.dim(0.25);
    if (!six.on) six.on = true;
    const w = g.player.yaw; six.k = -1; six.x = g.pos.x - Math.sin(w) * 1.15; six.z = -mid(six.x); six.y = H; six.pose = 'stand';
    const pic = yield* caught(g, six, TEXT.warden.caught); g.from = 0;
    return { win: true, stars: strikes === 0 && all < 170 ? 3 : strikes <= 1 ? 2 : 1, lines: [['用时', `${Math.round(all)} 秒`], ['被逮到', `${strikes} 次`]], note: '', best: all, photo: pic };
  } finally {
    light.removeFromParent(); beam.removeFromParent(); for (const s of strips) s.removeFromParent();
    for (const o of [g1, g2, g3]) o.dispose(); for (const o of [flat, air, glow]) o.dispose(); tex.dispose();
    doors.forEach((d, i) => { d.target = was[i]; });
  }
}
/** The lit part of the corridor in front of him: narrow at his feet, then as wide as the corridor. */
function beamGeo() {
  const g = new THREE.BufferGeometry(), v = [-0.25, 0, -0.3, 0.25, 0, -0.3, -1.12, 0, -2.6, 1.12, 0, -2.6, -1.12, 0, -SEE, 1.12, 0, -SEE], u = [0.4, 0, 0.6, 0, 0, 0.18, 1, 0.18, 0, 1, 1, 1];
  g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(u, 2)); g.setIndex([0, 1, 2, 1, 3, 2, 2, 3, 4, 3, 5, 4]);
  return g;
}
function beamTex() {
  const c = document.createElement('canvas'); c.width = 64; c.height = 128; const x = c.getContext('2d')!;
  const l = x.createLinearGradient(0, 128, 0, 0); l.addColorStop(0, 'rgba(255,238,190,0.95)'); l.addColorStop(0.6, 'rgba(255,226,150,0.55)'); l.addColorStop(1, 'rgba(255,214,120,0)');
  x.fillStyle = l; x.fillRect(0, 0, 64, 128);
  x.globalCompositeOperation = 'destination-in'; const q = x.createLinearGradient(0, 0, 64, 0); q.addColorStop(0, 'rgba(0,0,0,0.25)'); q.addColorStop(0.25, '#000'); q.addColorStop(0.75, '#000'); q.addColorStop(1, 'rgba(0,0,0,0.25)'); x.fillStyle = q; x.fillRect(0, 0, 64, 128);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
