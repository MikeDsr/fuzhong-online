"""佳賢圖書館, inside (plan: library_plan.py; pieces: roomkit.py). Baked on its own: bake_export --only library_in.

Owner 2026-12-26 (refs/library_in/{guoxue_room,stair_3f,stacks_k,moon_gate_shelf,reading_area}.jpg and the way in): through the front door, then the gates;
behind them reading areas left and right, ahead on the right the stairs. The rest from a 2017 photo blog (blog2017_*.jpg): entrance hall with
the painting, piers with grey stone, four tall plants, a cove light; the round reading room with ring lights and a bookcase round its column;
the meeting table before a round window; the lounge with three arched windows; the fan window over the entrance with a rail; the terrace.
GUESS: which room is on which floor (only 国学 = 3F's stairs side is hinted at), the service desk, the computers, the shelves' letters, what stands
in the terrace's round room, the closed rooms in the core.
"""
import json
import math
import random
import bpy
from mathutils import Vector, Matrix
from cbuild import mat
import library_plan as LP
import holes as holes_plan
import roomkit as RK
import teach_in as TI
import canteen_in as CI
from library_plan import ZF, ZC, FH, X0, X1, Y0, Y1, MYN, MYS, XB, XM, YC, CCX, CCY, RI, RO, SX0, SX1, SY0, SY1, SF0, SF1, LN, LS
from roomkit import (Kit, FB, hbox, rect_h, lbox, face, part, reveal, arch_in, curved, jambs, floor, sheet, sign, framed, fbox, door, Lane, flight,
                     flight_rail, level_rail, pair, spot, ring_lamp, rounds, curtain, radiator, table_set, chair, seat, stamp, tpl, frame_table, shelf_run,
                     glazed_case, pot_plant, small_plant, books, quad, P3, nrm, disc)
from roomkit import rect as box

Z = Vector((0, 0, 1))
rng = RK.rng


def materials():
    m = lambda n, c, **k: mat('lin_' + n, c, **k)                      # noqa: E731
    T = {
        'maple': m('maple', (.66, .50, .32), rough=.45, var=.10, var_scale=3, dark=.93), 'oak': m('oak', (.52, .33, .16), rough=.5, var=.12, var_scale=3, dark=.9),
        'rosewood': m('rosewood', (.30, .125, .045), rough=.35, var=.15, var_scale=4, dark=.85), 'rosewood_d': m('rosewood_d', (.20, .078, .028), rough=.4),
        'redtable': m('redtable', (.095, .014, .010), rough=.12), 'brass': m('brass', (.62, .42, .14), rough=.3),
        'label': m('label', (.82, .82, .80), rough=.7), 'skirt': m('skirt', (.62, .44, .20), rough=.5),
        'jar_dark': m('jar_dark', (.055, .030, .014), rough=.12, var=.6, var_scale=22, dark=.35), 'brick_red': m('brick_red', (.36, .045, .030), rough=.5),
        'green_d': m('green_d', (.020, .085, .022), rough=.55), 'beige_door': m('beige_door', (.70, .64, .52), rough=.45),
        'beige_frame': m('beige_frame', (.60, .54, .43), rough=.45), 'white_door': m('white_door', (.78, .79, .80), rough=.35),
        'mural_frame': m('mural_frame', (.20, .055, .035), rough=.3), 'mahogany': m('mahogany', (.070, .018, .012), rough=.35), 'cube': m('cube', (.115, .150, .165), rough=.6), 'cube2': m('cube2', (.20, .235, .245), rough=.6),
        'curtain_b': m('curtain_b', (.40, .27, .155), rough=.95), 'cove': m('cove', (.93, .97, 1.0), emit=5.0), 'celadon': m('celadon', (.16, .42, .36), rough=.12),
        'porcelain': m('porcelain', (.78, .80, .82), rough=.12), 'indigo': m('indigo', (.035, .075, .22), rough=.15), 'cushion': m('cushion', (.42, .30, .18), rough=.9),
        'floorline': m('floorline', (.30, .30, .30), rough=.3), 'nosing': m('nosing', (.045, .046, .048), rough=.4),
    }
    T.update(RK.book_mats(m))
    return T


DET = {'marble': ('lib_marble', 1.6, .16), 'greystone': ('lib_greystone', .8, .25), 'tile': ('lib_tile', 1.6, .14), 'oakfloor': ('lib_oakfloor', 2.4, .40),
       'granite': ('lib_granite', 1.0, .5)}
WALL = [(0.0, .10, 'skirt'), (.10, 99.0, 'white')]
STAIRW = [(0.0, 99.0, 'white')]
MARBLE = [(0.0, 99.0, 'marble')]

CIRC = lambda r: disc(CCX, CCY, r)                                          # noqa: E731
TMP = {'glass': dict(kind='glass', key='white_door', pane='clear', strip='red'), 'beige': dict(kind='panel', key='beige_door', frame='beige_frame', light=(.17, .72, 1.86))}


def region(k):
    """The rooms' floor on storey k, the round room and the core left out."""
    main = box(XB, MYN, X1, MYS) if k < 2 else box(XM, MYN, X1, MYS)
    if k < 2:
        main = main.difference(box(XB - 1, Y1, XM, MYS + 1)).union(box(X0, Y0, XB, Y1)).difference(box(X0 - 1, YC - 2.48, LP.XD + .12, YC + 2.48))
    main = main.difference(box(XB - .01, MYN - 1, CCX, CCY + (.19 if k < 2 else -1.0)).difference(CIRC(RO)))       # outside the cylinder
    if k == 2:
        main = main.difference(box(XM - .01, MYN - 1, CCX, CCY).difference(CIRC(RO)))
    return main.difference(CIRC((RI + RO) / 2)).difference(box(SX0 - .1, SY0 - .1, SX1 + .1, LP.SY2))


# ------------------------------------------------------------------ outer walls
def win_reveal(K, axis, c, out, tc, r, z0, z1, d, arched=False, sill=True, spring=None):
    top = spring if arched else z1
    mb, mi = K.put('white')
    e = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0))
    Q = lambda t, q, z: P3(axis, c + out * q, t, z)                        # noqa: E731
    for t, s in ((tc - r, 1), (tc + r, -1)):
        quad(mb, [Q(t, 0, z0), Q(t, d, z0), Q(t, d, top), Q(t, 0, top)], e * s, mi)
    if not arched:
        quad(mb, [Q(tc - r, 0, top), Q(tc + r, 0, top), Q(tc + r, d, top), Q(tc - r, d, top)], (0, 0, -1), mi)
    mb, mi = K.put('white' if sill else 'tile')
    quad(mb, [Q(tc - r, 0, z0), Q(tc + r, 0, z0), Q(tc + r, d, z0), Q(tc - r, d, z0)], Z, mi)
    if sill:                                                              # a stone board on it
        fbox(K, K.fix, axis, c, -out, tc - r - .06, tc + r + .06, -.02, .07, z0 - .035, z0 + .002, 'cream')


def day(K, axis, c, side, tc, r, z0, z1, g=8.0):
    """Sky light at a window."""
    w, h = 2 * r, z1 - z0
    p = P3(axis, c - side * .05, tc, (z0 + z1) / 2)
    rot = (side * math.pi / 2, 0, 0) if axis == 'x' else (0, -side * math.pi / 2, 0)
    if axis == 'x':
        K.light(p, w, h, g * w * h, rot=rot)
    else:
        K.light(p, h, w, g * w * h, rot=rot)


def outer(K, k):
    z, zc = ZF[k], ZC[k]
    d_f, d_m = LP.IN - .28 - .005, LP.IN - .26 - .005                      # face to glass: front, main block
    e = .012                                                               # the holes a finger narrower than the brick's: its cut sides stay hidden

    def wall(axis, c, side, t0, t1, wins, extra=(), bands=WALL):
        """wins: (centre, half width, sill, head or spring, arched, depth, own sill board)."""
        hs = [(w[0] - w[1] + e, w[0] + w[1] - e, w[2], (w[3] + w[1] - e) if w[4] else w[3]) for w in wins] + list(extra)
        face(K, axis, c, side, t0, t1, z, zc, hs, bands, z)
        for w in wins:
            r = w[1] - e
            win_reveal(K, axis, c, -side, w[0], r, w[2], w[3], w[5], w[4], w[6], w[3])
            if w[4]:
                arch_in(K, axis, c, -side, w[0], r, w[3], w[5])
            day(K, axis, c, side, w[0], r, w[2], w[3])
    sill, head = LP.row(k)
    rad = []
    if k < 2:
        tall = lambda t: (t, 1.0, 1.75, zc, False, d_f, True) if k == 0 else (t, 1.0, z, 6.6, True, d_f, False)     # noqa: E731
        wall('y', X0, 1, Y0, YC - 2.48, [tall(t) for t in LP.FRONT_WIN[:3]])
        wall('y', X0, 1, YC + 2.48, Y1, [tall(t) for t in LP.FRONT_WIN[3:]])
        wall('x', Y0, 1, X0, 108.02, [tall(t) for t in LP.NORTH_WIN])
        sd = [(LP.SD[0] + .01, LP.SD[1] - .01, z, z + LP.SD_H)] if k == 0 else []
        wall('x', Y1, -1, X0, XM, [], sd)
        if sd:
            reveal(K, 'x', Y1, 1, *sd[0], .36, 'white', sill='granite')
        # the walls round the portal's tunnel; its glass
        c = LP.XD + .12
        for y, s in ((YC - 2.48, -1), (YC + 2.48, 1)):
            face(K, 'x', y, s, X0, c, z, zc, [], WALL if k else MARBLE, z)
        if k == 0:
            h = (YC - 1.78, YC + 1.78, z, zc)
            face(K, 'y', c, 1, YC - 2.48, YC + 2.48, z, zc, [h], MARBLE, z)
            reveal(K, 'y', c, -1, *h, .14, 'marble', sill='granite')
            day(K, 'y', c, 1, YC, 1.7, z + .1, zc - .1)
        else:
            face(K, 'y', c, 1, YC - 2.48, YC + 2.48, z, zc, [(YC - 1.78, YC + 1.78, 5.2, 6.98)], WALL, z)
            arch_in(K, 'y', c, -1, YC, 1.78, 5.2, .13)
            rect_h(K.walls, c - .13, YC - 1.78, c, YC + 1.78, 5.2, True, K.pi('white'))
            day(K, 'y', c, 1, YC, 1.5, 5.3, 6.6)
            level_rail(K, [(c + .12, YC - 2.42), (c + .12, YC + 2.42)], z, 1.05)      # blog2017_8: a rail before the fan window
            for t in LP.FRONT_WIN:
                level_rail(K, [(X0 + .10, t - 1.12), (X0 + .10, t + 1.12)], z, 1.05)
            level_rail(K, [(LP.NORTH_WIN[0] - 1.12, Y0 + .10), (LP.NORTH_WIN[0] + 1.12, Y0 + .10)], z, 1.05)
        if k == 0:
            rad += [('y', X0, 1, t - .9, t + .9, .0) for t in LP.FRONT_WIN if abs(t - YC) > 3]
    mw = lambda t: (t, LP.W2, sill, head, k == 2, d_m, True)                   # noqa: E731
    east = [mw(t) for t in LP.E_WIN]
    if k == 2:
        east += [(t, LP.E3['r'], LP.E3['sill'], LP.E3['spring'], True, d_m, True) for t in LP.E3_WIN]
    wall('y', XM, 1, Y1 if k < 2 else CCY + math.sqrt(RO ** 2 - (CCX - XM) ** 2) - .05, MYS, east)
    wall('x', MYS, -1, XM, X1, [mw(t) for t in LP.S_WIN])
    wall('y', X1, -1, MYN, MYS, [mw(t) for t in LP.W_WIN])
    wall('x', MYN, 1, CCX + math.sqrt(RO ** 2 - (CCY - MYN) ** 2) - .05, X1, [mw(t) for t in LP.N_WIN])
    rad += [('x', MYS, -1, t - .6, t + .6, 0) for t in LP.S_WIN if not (k == 2 and t < 118)] + [('y', X1, -1, t - .6, t + .6, 0) for t in LP.W_WIN] + \
        [('x', MYN, 1, t - .6, t + .6, 0) for t in LP.N_WIN]
    for axis, c, s, a, b, _ in rad:
        radiator(K, axis, c, s, a, b, z + .10, .60)


# ------------------------------------------------------------------ the round room
def ring_flat(K, key, r0, r1, a0, a1, z, up, step=5.0):
    mb, mi = K.put(key)
    A, B = rounds(CCX, CCY, r0, a0, a1, step), rounds(CCX, CCY, r1, a0, a1, step)
    for p, q, s, t in zip(A, A[1:], B, B[1:]):
        quad(mb, [(*p, z), (*q, z), (*t, z), (*s, z)], Z if up else -Z, mi)


def at(r, a, z=0.0):
    return Vector((CCX + r * math.cos(math.radians(a)), CCY + r * math.sin(math.radians(a)), z))


def moved(K, M, fn):
    """Build with fn at the origin, then put it where M says (furniture, fittings)."""
    keep = K.furn, K.fix, K.seats, K.pics
    K.furn, K.fix, K.seats, K.pics = FB('_a', [], None), FB('_b', [], None), [], {}
    fn()
    new = K.furn, K.fix, K.seats
    K.furn, K.fix, K.seats, K.pics = keep
    for src, dst in zip(new[:2], keep[:2]):
        src.bm.verts.index_update()
        V = [dst.bm.verts.new(M @ v.co) for v in src.bm.verts]
        for f in src.bm.faces:
            g = dst.bm.faces.new([V[v.index] for v in f.verts])
            g.material_index, g.smooth = f.material_index, f.smooth
        src.bm.free()


def round_room(K, k):
    z, zc = ZF[k], ZC[k]
    dz = z + 2.45
    doors = [(a - LP.RD_W, a + LP.RD_W, z, dz) for a in LP.RD[k]]
    wz = (z + .85, z + 2.75)
    wins = [(a0 + .35, a1 - .35, *wz) for a0, a1 in LP.CYL_WIN]
    curved(K, CCX, CCY, RI, -180, 180, z, zc, True, WALL, z, 5.0, doors + wins)
    a_far = 179.0 if k < 2 else 152.6
    curved(K, CCX, CCY, RO, -46.0, a_far, z, zc, False, WALL, z, 5.0, doors)
    for a0, a1, _, _ in doors:
        jambs(K, CCX, CCY, RI, RO, a0, z, dz, 1, 'oak')
        jambs(K, CCX, CCY, RI, RO, a1, z, dz, -1, 'oak')
        ring_flat(K, 'oak', RI, RO, a0, a1, dz, False)
        for r, s in ((RI, -1), (RO, 1)):                                   # timber architrave
            for a in (a0, a1):
                p = at(r + s * .012, a + (-.55 if a == a0 else .55))
                lbox(K.fix, (p.x, p.y, z), math.radians(a), (-.014, -.055, 0), (.014, .055, dz - z + .10), K.pi('oak'))
            n = 4
            for i in range(n):
                p, q = at(r + s * .012, a0 + (a1 - a0) * i / n, dz + .05), at(r + s * .012, a0 + (a1 - a0) * (i + 1) / n, dz + .05)
                K.fix.bar(p, q, .028, .10, K.pi('oak'))
    for a0, a1, w0, w1 in wins:
        jambs(K, CCX, CCY, RI, LP.RG - .01, a0, w0, w1, 1)
        jambs(K, CCX, CCY, RI, LP.RG - .01, a1, w0, w1, -1)
        ring_flat(K, 'white', RI, LP.RG - .01, a0, a1, w1, False)
        ring_flat(K, 'cream', RI, LP.RG - .01, a0, a1, w0, True)
        m = (a0 + a1) / 2
        p = at(RG_ := RI + .22, m, (w0 + w1) / 2)
        K.light(p, w1 - w0, 1.55, 26, rot=(0, math.pi / 2, math.radians(m)))
        for s in (-1, 1):                                                  # beige curtains drawn aside (blog2017_9)
            a = (a0 - 1.2, a0 + 2.2) if s < 0 else (a1 - 2.2, a1 + 1.2)
            q = [at(RI - .07 + .035 * math.sin(i * 1.571), a[0] + (a[1] - a[0]) * i / 9) for i in range(10)]
            for i in range(9):
                for o, sg in ((-.003, 1), (.003, -1)):
                    u, v = q[i] + (q[i] - at(0, 0)).normalized() * o, q[i + 1] + (q[i + 1] - at(0, 0)).normalized() * o
                    f = K.bars.bm.faces.new([K.bars.bm.verts.new(w) for w in (u + Z * (z + .06), v + Z * (z + .06), v + Z * (w1 + .10), u + Z * (w1 + .10))])
                    f.material_index = K.pi('curtain_b')
                    f.normal_update()
                    if f.normal.dot(at(0, 0) - u) * sg < 0:
                        f.normal_flip()
        if m > -160 and m < -60:
            small_plant(K, *at(6.42, m + 3, w0), .15)
    sheet(K, 'tile', CIRC((RI + RO) / 2), z)
    sheet(K, 'ceil', CIRC(RI + .01), zc, False)
    ring_lamp(K, CCX, CCY, zc, 1.05, 1.27, power=60)
    for q in range(4):
        ring_lamp(K, CCX, CCY, zc, 2.75, 3.0, q * 90 + 8, q * 90 + 68, power=38)
    ring_lamp(K, CCX, CCY, zc, 5.25, 5.55, power=150)
    for i in range(12):
        p = at(4.15 if i % 2 else 2.05, i * 30 + 15)
        spot(K, p.x, p.y, zc)
    # the bookcase round the column
    f, oak = K.furn, K.pi('oak')
    f.cyl((CCX, CCY, z), (CCX, CCY, z + .10), .86, mat=oak, seg=24)
    for j in range(6):
        zz = z + .10 + j * .37
        f.cyl((CCX, CCY, zz), (CCX, CCY, zz + .025), .84, mat=oak, seg=24)
    f.cyl((CCX, CCY, z + 1.975), (CCX, CCY, z + 2.30), .86, mat=oak, seg=24)
    f.cyl((CCX, CCY, z + .1), (CCX, CCY, z + 2.0), .52, mat=oak, seg=16)
    K.walls.cyl((CCX, CCY, z + 2.30), (CCX, CCY, zc), .74, mat=K.pi('white'), seg=28)
    for i in range(12):
        a = i * 30
        lbox(f, (CCX, CCY, z), math.radians(a), (.52, -.012, .10), (.835, .012, 1.98), oak)
        for j in range(5):
            if rng.random() < .72:
                M = Matrix.Translation((CCX, CCY, 0)) @ Matrix.Rotation(math.radians(a + 15), 4, 'Z') @ Matrix.Translation((.52, 0, 0))
                w = .155
                moved(K, M, lambda zz=z + .126 + j * .37, w=w: books(K, K.furn, 'y', 0.0, 1, -w, w, zz, .31, .25, .95, True))
    # curved tables, chairs on both sides
    for q in range(4):
        a0, a1 = q * 90 + 12, q * 90 + 82
        A, B = rounds(CCX, CCY, 2.35, a0, a1, 7), rounds(CCX, CCY, 3.05, a0, a1, 7)
        t = K.pi('maple')
        for p, s, u, v in zip(A, A[1:], B, B[1:]):
            quad(f, [(*p, z + .75), (*s, z + .75), (*v, z + .75), (*u, z + .75)], Z, t)
            quad(f, [(*p, z + .722), (*s, z + .722), (*v, z + .722), (*u, z + .722)], -Z, t)
            for (g, h), sg in (((p, s), -1), ((u, v), 1)):
                quad(f, [(*g, z + .722), (*h, z + .722), (*h, z + .75), (*g, z + .75)], (Vector((*g, 0)) - Vector((CCX, CCY, 0))) * sg, t)
        for a, sg in ((a0, -1), (a1, 1)):
            p, u = at(2.35, a), at(3.05, a)
            d = (u - p).normalized()
            quad(f, [p + Z * (z + .722), u + Z * (z + .722), u + Z * (z + .75), p + Z * (z + .75)], Vector((-d.y, d.x, 0)) * sg, t)
        for a in (a0 + 3, (a0 + a1) / 2, a1 - 3):                          # U-shaped steel legs
            c = at(2.70, a)
            for y0, y1, z0, z1 in ((-.30, -.26, 0, .722), (.26, .30, 0, .722), (-.26, .26, 0, .03), (-.26, .26, .69, .722)):
                lbox(f, (c.x, c.y, z), math.radians(a), (y0, -.022, z0), (y1, .022, z1), K.pi('tube'))
        for i in range(4):
            a = a0 + (a1 - a0) * (i + .5) / 4
            p = at(3.22, a)
            chair(K, p.x, p.y, z, math.radians(a + 180))
        for i in range(2):
            a = a0 + (a1 - a0) * (i + .5) / 2
            p = at(2.16, a)
            chair(K, p.x, p.y, z, math.radians(a))
    for a0, a1 in LP.CYL_WIN[1:5]:                                         # tables along the windows
        m = (a0 + a1) / 2
        c = at(5.35, m)
        stamp(K.furn, frame_table(K, 1.6, .6), (c.x, c.y, z), math.radians(m + 90))
        for s in (-1, 1):
            p = at(4.86, m + s * 4.2)
            chair(K, p.x, p.y, z, math.radians(m))
    # low bookcases along the closed side
    free = [(a, a + 9.0) for a in range(-40, 176, 9)]
    for a0, a1 in free:
        m = (a0 + a1) / 2
        if any(abs(m - d) < LP.RD_W + 5.4 for d in LP.RD[k]) or m > 174:
            continue
        M = Matrix.Translation((CCX, CCY, 0)) @ Matrix.Rotation(math.radians(m), 4, 'Z') @ Matrix.Translation((RI - .03, 0, 0))
        moved(K, M, lambda: shelf_run(K, 'y', 0.0, -.45, 1, z, 'oak', 1.62, 4, False, -1, .30, full=(.45, .95)))


# ------------------------------------------------------------------ core: stairs
def stairs(K):
    top = LP.SH_TOP - .02
    levels = [*ZF, LP.ROOF]
    face(K, 'x', SY0, 1, SX0, SX1, ZF[0], top, [], STAIRW, cuts=(SF0, SF1))
    face(K, 'x', SY1, -1, SX0, SX1, ZF[0], top, [], STAIRW, cuts=(SF0, SF1))
    face(K, 'y', SX1, -1, SY0, SY1, ZF[0], top, [], STAIRW)
    H = []
    for k in range(4):
        z = levels[k]
        if k == 0:
            H.append((SY0, SY1, z, z + 2.75))
        elif k < 3:
            H.append((*DY, z, z + 2.2))
        else:
            H.append((DY[0] + .01, DY[1] - .01, z, z + 2.2))
    face(K, 'y', SX0, 1, SY0, SY1, ZF[0], top, H, STAIRW)
    rect_h(K.walls, SX0, SY0, SX1, SY1, top, False, K.pi('ceil'))
    # 1F: open to the hall; upper floors: a beige pair of doors straight ahead of the stairs (stair_3f.jpg)
    c = SX0 - .10
    h = H[0]
    reveal(K, 'y', SX0, -1, h[0], h[1], h[2], h[3], .20, 'marble', floor=False)
    for k in (1, 2):
        h = H[k]
        reveal(K, 'y', SX0, -1, *h, .20, 'white', sill='granite')
        door(K, 'y', c, .20, h[0], h[1], h[2], TMP['beige'], f'door_lib_{k + 1}f', -88, 2.12, h[3], 2, trim=.05, pane='clear')
        sign(K, f'{k + 1}F', 'y', SX0 + .006, 1, (h[0] + h[1]) / 2, h[3] + .30, .30)
        RK.exit_low(K, 'x', SY1, -1, SX0 + .75, h[2] + .42)
    reveal(K, 'y', SX0, -1, *H[3], .14, 'white', sill='granite')
    floor(K, 'granite', SX0 - .30, H[3][0], SX0 - .14, H[3][1], LP.ROOF)      # on to the terrace, through the wall
    sign(K, '4F', 'y', SX0 + .006, 1, (H[3][0] + H[3][1]) / 2, H[3][3] + .26, .30)
    keys = ('granite', 'granite', 'white')
    for k in range(3):
        z = levels[k]
        zm = z + 1.8
        A, B = Lane('x', SF0, 1, *LN), Lane('x', SF1, -1, *LS)
        flight(K, A, z, 12, .15, .29, keys, .15, (.17, 'nosing'), 'white', None, (False, True))
        flight(K, B, zm, 12, .15, .29, keys, .15, (.17, 'nosing'), 'white', None, (True, False))
        for x0, x1, zz, ex, n in ((SF1, SX1, zm, SF1, -1), (SX0, SF0, z + 3.6, SF0, 1)):
            floor(K, 'granite', x0, SY0, x1, SY1, zz)
            rect_h(K.walls, x0, SY0, x1, SY1, zz - .15, False, K.pi('white'))
            lanes = [(LN[1], LS[0])] + ([LN] if k == 2 and n > 0 else [])
            for a, b in lanes:
                mb, mi = K.put('granite')
                quad(mb, [(ex, a, zz - .15), (ex, b, zz - .15), (ex, b, zz), (ex, a, zz)], (n, 0, 0), mi)
            for y, s in ((SY0, 1), (SY1, -1)):                             # dark stone skirting on the landings
                fbox(K, K.fix, 'x', y, s, x0 + .002, x1 - .002, 0, .012, zz + .001, zz + .13, 'nosing')
        wa, wb = LN[1] - .06, LS[0] + .06
        flight_rail(K, A, wa, z, 12, .15, .29, tail=(0, .10))
        flight_rail(K, B, wb, zm, 12, .15, .29, tail=(0, .10))
        r = K.bars
        i = K.pi('inox')
        r.cyl((SF1 + .10, wa, zm + .92), (SF1 + .10, wb, zm + 1.07), .025, mat=i, seg=8)
        r.cyl((SF1 + .10, wb, zm + 1.07), (SF1, wb, zm + 1.07), .025, mat=i, seg=8)
        if k < 2:
            r.cyl((SF0 - .10, wb, z + 4.52), (SF0 - .10, wa, z + 4.67), .025, mat=i, seg=8)
            r.cyl((SF0 - .10, wa, z + 4.67), (SF0, wa, z + 4.67), .025, mat=i, seg=8)
        else:
            level_rail(K, [(SF0 - .10, wb), (SF0 - .10, SY0 + .05)], z + 3.6, .98)
        # pictures on the wall beside the way up (stair_3f.jpg)
        for j, (x, zz) in enumerate(((SF0 + 2.3, zm + 2.35), (SF0 + 1.1, zm + 2.95))):
            framed(K, f'pict{(k * 2 + j) % 4}', 'x', SY1, -1, x, zz, .56, 'black', .02)
        K.light(((SF0 + SF1) / 2, (SY0 + SY1) / 2, z + 3.6 + 1.2), 1.2, 1.2, 16 if k < 2 else 40)
        for x, zz in ((SX1 - .8, zm + 3.45 if k < 2 else top), (SX0 + .8, z + 3.45)):
            K.fix.cyl((x, 44.1, zz - .06), (x, 44.1, zz), .15, mat=K.pi('lamp_body'), seg=18)
            K.fix.cyl((x, 44.1, zz - .064), (x, 44.1, zz - .06), .125, mat=K.pi('lamp'), seg=18)
            K.light((x, 44.1, zz - .08), .3, .3, 20, disk=True)
    # 1F floor, the store under the second flight
    floor(K, 'marble', SX0 - .2, SY0, SX1, SY1, ZF[0])
    y = LN[1] + .10
    z0 = ZF[0]
    face(K, 'y', SF0 + .01, -1, y, SY1, z0, z0 + 3.45, [], WALL, z0)
    mb, mi = K.put('white')
    lo = lambda x: 3.15 + (4.80 - 3.15) * (SF1 - x) / (SF1 - SF0)          # noqa: E731
    quad(mb, [(SF0 + .01, y, z0), (SF1, y, z0), (SF1, y, 3.15), (SF0 + .01, y, lo(SF0 + .01))], (0, -1, 0), mi)
    quad(mb, [(SF1, y, z0), (SX1, y, z0), (SX1, y, 3.15), (SF1, y, 3.15)], (0, -1, 0), mi)
    framed(K, 'pict3', 'y', SF0 + .01, -1, 45.05, z0 + 1.62, .72, 'black', .02)


DY = (44.12, 45.78)                                                         # (= library.DOOR_Y)


def core(K, k):
    """The room sides of the core's walls."""
    z, zc = ZF[k], ZC[k]
    xe, xw, ys = SX0 - .20, SX1 + .20, LP.SY2 + .10
    hall = MARBLE if k == 0 else WALL
    ho = [(SY0, SY1, z, z + 2.75)] if k == 0 else [(*DY, z, z + 2.2)]
    yc = lambda x: CCY + math.sqrt(RO ** 2 - (CCX - x) ** 2) - .08          # noqa: E731
    face(K, 'y', xe, -1, yc(xe), ys, z, zc, ho, hall, z)
    face(K, 'y', xw, 1, yc(xw), ys, z, zc, [], WALL, z)
    face(K, 'x', ys, 1, xe, xw, z, zc, [], WALL, z)
    for x in ((115.6,) if k else (114.2, 117.0)):                          # shut rooms (GUESS)
        door(K, 'x', ys - .05, .10, x - .5, x + .5, z, TMP['beige'], None, 90, 2.1, trim=.05, pane='darkglass')


# ------------------------------------------------------------------ storeys
COLS = [(120.75, 42.6), (120.75, 48.9), (120.75, 54.7), (120.75, 60.9), (126.5, 36.6), (126.5, 42.6), (126.5, 48.9), (126.5, 54.7), (126.5, 60.9), (114.7, 60.9), (108.62, 60.9)]


def columns(K, k, skip=()):
    z, zc = ZF[k], ZC[k]
    for x, y in COLS:
        if (x, y) in skip or k == 2 and x < 110:
            continue
        for axis, c, s, t in (('x', y - .3, -1, x), ('x', y + .3, 1, x), ('y', x - .3, -1, y), ('y', x + .3, 1, y)):
            face(K, axis, c, s, t - .3, t + .3, z, zc, [], WALL, z)


def lamps(K, k, pts, power=30, along='x'):
    for x, y in pts:
        pair(K, x, y, ZC[k], 1.5, power, along)


def cube_table(K, x, y, z, n=3, a=0.0):
    """A small round table with cube stools (blog2017_10)."""
    f = K.furn
    f.cyl((x, y, z), (x, y, z + .02), .24, mat=K.pi('tube'), seg=20)
    f.cyl((x, y, z + .02), (x, y, z + .70), .028, mat=K.pi('tube'), seg=10)
    f.cyl((x, y, z + .70), (x, y, z + .725), .38, mat=K.pi('maple'), seg=28)
    for i in range(n):
        t = a + i * 2 * math.pi / n + rng.uniform(-.2, .2)
        cx, cy = x + .72 * math.cos(t), y + .72 * math.sin(t)
        cube(K, cx, cy, z, t + math.pi)


def cube(K, x, y, z, face_=0.0):
    b = K.pi(rng.choice(('cube', 'cube', 'cube2')))
    a = face_ + rng.uniform(-.25, .25)
    lbox(K.furn, (x, y, z), a, (-.23, -.23, .025), (.23, .23, .40), b)
    lbox(K.furn, (x, y, z), a, (-.225, -.225, .403), (.225, .225, .44), b)
    seat(K, x, y, z, face_)


def gates(K, x):
    """闸机: five slim steel cabinets, glass wings between them that swing away for whoever comes (door_lib_gate_*, world.ts)."""
    z = ZF[0]
    f, st = K.furn, K.pi('silver')
    W, w = 1.30, .22
    lane = .92
    ys = [YC + (i - 2) * (lane + w) for i in range(5)]
    for i, y in enumerate(ys):
        f.box(x - W / 2 + .04, y - w / 2 + .02, z, x + W / 2 - .04, y + w / 2 - .02, z + .10, K.pi('black'))
        f.box(x - W / 2, y - w / 2, z + .10, x + W / 2, y + w / 2, z + .93, st)
        f.box(x - W / 2 - .02, y - w / 2 - .015, z + .93, x + W / 2 + .02, y + w / 2 + .015, z + .985, K.pi('console'))
        for s in (-1, 1):
            f.box(x + s * (W / 2 - .28) - .10, y - .075, z + .985, x + s * (W / 2 - .28) + .10, y + .075, z + .990, K.pi('darkglass'))
            f.box(x + s * (W / 2 + .001) - .004, y - .05, z + .70, x + s * (W / 2 + .001) + .004, y + .05, z + .78, K.pi('blueled'))
            for a, b in ((-.42, -.10), (.10, .42)):                         # a dark panel in the cabinets' sides
                f.box(x + a, y + s * (w / 2 + .002) - .003, z + .30, x + b, y + s * (w / 2 + .002) + .003, z + .80, K.pi('darkglass'))
    mid = lane / 2 - .03
    for i in range(4):
        for j, (y, s) in enumerate(((ys[i] + w / 2, 1), (ys[i + 1] - w / 2, -1))):
            mb = FB(f'door_lib_gate_{i}_{j}', K.mats, K.C)
            y0, y1 = sorted((y + s * .012, y + s * mid))
            hbox(mb, x - .012, y0, z + .32, x + .012, y1, z + .90, K.pi('clear'))
            hbox(mb, x - .020, min(y, y + s * .05), z + .28, x + .020, max(y, y + s * .05), z + .92, K.pi('inox'))
            ob = mb.finish(recalc=False)
            o = Vector((x, y, z))
            ob.data.transform(Matrix.Translation(-o))
            ob.location = o
            ob['door_swing'] = -86 * s
    for y0, y1 in ((LP_N + .10, ys[0] - w / 2 - .02), (ys[-1] + w / 2 + .02, LP_S - .10)):      # glass barrier up to the walls
        n = max(1, round((y1 - y0) / 1.2))
        for i in range(n + 1):
            y = y0 + (y1 - y0) * i / n
            f.box(x - .02, y - .02, z, x + .02, y + .02, z + 1.0, K.pi('inox'))
        f.box(x - .02, y0 + .02, z + 1.0, x + .02, y1 - .02, z + 1.03, K.pi('inox'))
        for i in range(n):
            a, b = y0 + (y1 - y0) * i / n + .03, y0 + (y1 - y0) * (i + 1) / n - .03
            f.box(x - .005, a, z + .08, x + .005, b, z + .97, K.pi('clear'))


LP_N, LP_S = 42.40, 54.70                                                   # the hall's north and south walls


def desk(K):
    """Service desk on the left inside the door (GUESS): stone front, maple top, two screens."""
    z = ZF[0]
    f = K.furn
    x0, x1, y0, y1 = 104.95, 107.55, 52.35, 53.05
    f.box(x0, y0, z, x1, y0 + .06, z + 1.05, K.pi('maple'))
    f.box(x0, y0 - .015, z + .10, x1, y0, z + .92, K.pi('cream'))
    f.box(x0 - .04, y0 - .10, z + 1.05, x1 + .04, y0 + .28, z + 1.09, K.pi('maple'))
    f.box(x0, y0 + .06, z + .72, x1, y1, z + .75, K.pi('maple'))
    for x in (x0, x1 - .04):
        f.box(x, y0 + .06, z, x + .04, y1, z + .72, K.pi('maple'))
    for x in (105.65, 106.85):
        monitor(K, x, y0 + .36, z + .75, 1)
        chair(K, x, y1 + .28, z, -math.pi / 2)
    f.box(x0 + .10, y0 - .02, z + 1.09, x0 + .32, y0 + .14, z + 1.24, K.pi('paper'))
    small_plant(K, x1 - .16, y0 + .06, z + 1.09, .14)
    for i in range(5):                                                      # returned books
        f.box(106.10, y0 + .02 + i * .006, z + 1.09 + i * .028, 106.34, y0 + .19, z + 1.115 + i * .028, K.pi(rng.choice(RK.BOOKS)))


def monitor(K, x, y, z, side, axis='x'):
    """Flat screen on a foot; its picture looks the way `side` (+-y, or +-x for axis 'y')."""
    f = K.furn
    a = 0 if axis == 'x' else -math.pi / 2
    if side < 0:
        a += math.pi
    o = (x, y, z)
    lbox(f, o, a, (-.11, -.09, 0), (.11, .07, .012), K.pi('blk'))
    lbox(f, o, a, (-.02, -.05, .012), (.02, -.03, .22), K.pi('blk'))
    lbox(f, o, a, (-.27, -.03, .12), (.27, .0, .45), K.pi('blk'))
    M = Matrix.Translation(o) @ Matrix.Rotation(a, 4, 'Z')
    n = M.to_3x3() @ Vector((0, 1, 0))
    ax, s = ('x', 1 if n.y > 0 else -1) if abs(n.y) > .5 else ('y', 1 if n.x > 0 else -1)
    p = M @ Vector((0, .003, .285))
    sign(K, 'screen', ax, p.y if ax == 'x' else p.x, s, p.x if ax == 'x' else p.y, p.z, .51, .30)
    lbox(f, o, a, (-.21, .16, .0), (.21, .29, .018), K.pi('blk'))           # keyboard


def kiosk(K, x, y, z, face_):
    """Self-service machine: a white cabinet with a leaning screen."""
    f = K.furn
    lbox(f, (x, y, z), face_, (-.24, -.26, 0), (.20, .26, .92), K.pi('white_door'))
    M = Matrix.Translation((x, y, z + 1.10)) @ Matrix.Rotation(face_, 4, 'Z') @ Matrix.Rotation(-.35, 4, 'Y')
    f.boxm(M @ Matrix.Diagonal((.06, .50, .44, 1)), K.pi('console'))
    f.boxm(M @ Matrix.Translation((.033, 0, 0)) @ Matrix.Diagonal((.004, .43, .36, 1)), K.pi('blueled'))
    lbox(f, (x, y, z), face_, (.02, -.16, .92), (.20, .16, .935), K.pi('black'))


def vsheet(K, key, axis, c, side, shape):
    """Upright sheet of a Shape in (t, z)."""
    mb, mi = K.put(key)
    for t in shape.triangles():
        quad(mb, [P3(axis, c, p.x, p.y) for p in t], nrm(axis, side), mi)


def moon(K, axis, c, th, t0, t1, z, zc, tc, zz, r, neg='white', pos='white', rim='oak', seg=36):
    """A wall with a round opening and a timber ring in it."""
    wall = box(t0, z, t1, zc).difference(disc(tc, zz, r, seg))
    vsheet(K, neg, axis, c - th / 2, -1, wall)
    vsheet(K, pos, axis, c + th / 2, 1, wall)
    pts = [p for p in rounds(tc, zz, r, 0, 360, 360 / seg)]
    mb = K.walls
    n = th / 2 + .03
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        if (z0 + z1) / 2 < z - .005:
            continue
        z0, z1 = max(z0, z), max(z1, z)
        o = Vector((tc - (a0 + a1) / 2, zz - (z0 + z1) / 2))
        inn = P3(axis, 0, o.x, o.y) - P3(axis, 0, 0, 0)
        k = (r - .06) / r
        b0, b1 = (tc + (a0 - tc) * k, max(zz + (z0 - zz) * k, z)), (tc + (a1 - tc) * k, max(zz + (z1 - zz) * k, z))
        g0, g1 = (tc + (a0 - tc) * 1.05, max(zz + (z0 - zz) * 1.05, z)), (tc + (a1 - tc) * 1.05, max(zz + (z1 - zz) * 1.05, z))
        m = K.pi(rim)
        quad(mb, [P3(axis, c - n, *b0), P3(axis, c - n, *b1), P3(axis, c + n, *b1), P3(axis, c + n, *b0)], inn, m)
        for s in (-1, 1):
            quad(mb, [P3(axis, c + s * n, *b0), P3(axis, c + s * n, *b1), P3(axis, c + s * n, *g1), P3(axis, c + s * n, *g0)], nrm(axis, s), m)
            quad(mb, [P3(axis, c + s * n, *g0), P3(axis, c + s * n, *g1), P3(axis, c + s * th / 2, *g1), P3(axis, c + s * th / 2, *g0)], -inn, m)


def mural(K):
    """Ahead of the door: the painting of the Yellow River in its stepped frame, grey stone beside it (blog2017_11.jpg)."""
    z, zc = ZF[0], ZC[0]
    c, y = SX0 - .20, YC + .25
    w, h, zm = 4.3, 1.84, z + 1.62
    q, r = .15, .17                                                         # the picture's corners are cut out: only inside the frame
    for u0, u1, v0, v1 in ((q, w - q, 0, r), (0, w, r, h - r), (q, w - q, h - r, h)):
        TI._pic_quad(K, 'lib_mural', 'y', c - .035, [(y + w / 2 - u, zm - h / 2 + v) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))], -1,
                     uvs=((u0 / w, v0 / h), (u1 / w, v0 / h), (u1 / w, v1 / h), (u0 / w, v1 / h)))
    B = lambda a, b, z0, z1, d=.06: fbox(K, K.fix, 'y', c, -1, y + a, y + b, .0, d, zm + z0, zm + z1, 'mahogany')          # noqa: E731
    e = .11
    fbox(K, K.fix, 'y', c, -1, y - w / 2 + q, y + w / 2 - q, .0, .03, zm - h / 2, zm + h / 2, 'mahogany')
    B(-w / 2 + .20, w / 2 - .20, h / 2 - .02, h / 2 + e)
    B(-w / 2 + .20, w / 2 - .20, -h / 2 - e, -h / 2 + .02)
    B(-w / 2 - e, -w / 2 + .02, -h / 2 + .22, h / 2 - .22)
    B(w / 2 - .02, w / 2 + e, -h / 2 + .22, h / 2 - .22)
    for s in (-1, 1):                                                       # the corners step in
        a, b = sorted((s * (w / 2 - .20), s * (w / 2 + e)))
        for z0, z1 in ((h / 2 - .22, h / 2 - .12), (-h / 2 + .12, -h / 2 + .22)):
            B(a, b, z0, z1, .062)
        a, b = sorted((s * (w / 2 - .20), s * (w / 2 - .10)))
        for z0, z1 in ((h / 2 - .12, h / 2 + e), (-h / 2 - e, -h / 2 + .12)):
            B(a, b, z0, z1, .064)
        q = y + s * (w / 2 + .42)
        mb = K.det['greystone']
        hbox(mb, c - .02, q - .16, z + .35, c + .001, q + .16, z + 2.75)


def pier(K, x, y, z, zc, w=.80):
    """Marble pier with grey stone let into its faces."""
    for axis, c, s, t in (('x', y - w / 2, -1, x), ('x', y + w / 2, 1, x), ('y', x - w / 2, -1, y), ('y', x + w / 2, 1, y)):
        face(K, axis, c, s, t - w / 2, t + w / 2, z, zc, [], MARBLE, z)
        a, b = sorted((c, c + s * .012))
        mb = K.det['greystone']
        if axis == 'x':
            hbox(mb, t - .19, a, z + .40, t + .19, b, z + 2.70)
        else:
            hbox(mb, a, t - .19, z + .40, b, t + .19, z + 2.70)


def ground(K):
    k = 0
    z, zc = ZF[k], ZC[k]
    outer(K, k)
    round_room(K, k)
    core(K, k)
    R = region(k)
    hall = box(LP.XD - .1, LP_N, SX0 - .2, LP_S).difference(box(X0, YC + 2.48, LP.XD + .12, 99)).difference(box(X0, 0, LP.XD + .12, YC - 2.48)).union(
        box(LP.XD + .12, LP_N, SX0 - .2, LP_S)).union(box(X0, LP_N, LP.XD + .12, YC - 2.48)).union(box(X0, YC + 2.48, LP.XD + .12, LP_S))
    strips = [(x, YC - 1.9, x + .28, YC + 1.9) for x in (105.3, 106.6, 109.9, 111.2)]
    st = box(*strips[0])
    for s in strips[1:]:
        st = st.union(box(*s))
    sheet(K, 'marble', hall.difference(st), z)
    sheet(K, 'greystone', st, z)
    sheet(K, 'tile', R.difference(hall), z)
    cof = box(105.3, YC - 3.3, 111.3, YC + 3.3)                              # the hall's sunk ceiling with a light all round
    sheet(K, 'ceil', R.union(hall).difference(cof), zc, False)
    a, b, c, d = 105.3, YC - 3.3, 111.3, YC + 3.3
    zu = zc + .24
    rect_h(K.walls, a, b, c, d, zu, False, K.pi('ceil'))
    for axis, q, s, t0, t1 in (('x', b, 1, a, c), ('x', d, -1, a, c), ('y', a, 1, b, d), ('y', c, -1, b, d)):
        face(K, axis, q, s, t0, t1, zc, zu, [], [(0, 99, 'white')], zc)
        p, r = sorted((q, q + s * .16))
        n = (t0, p, t1, r) if axis == 'x' else (p, t0, r, t1)
        if axis == 'y':
            n = (p, t0 + .16, r, t1 - .16)
        rect_h(K.fix, n[0], n[1], n[2], n[3], zu - .004, False, K.pi('cove'))
    for axis, q in (('x', b + .1), ('x', d - .1)):
        K.light(((a + c) / 2, q, zu - .03), c - a, .14, 70)
    for q in (a + .1, c - .1):
        K.light((q, (b + d) / 2, zu - .03), .14, d - b, 60)
    for x in (107.0, 109.6):
        pair(K, x, YC, zu, 2.6, 44, 'y')
    columns(K, k)
    # hall walls: north with the round window, south with the notice boards
    moon_wall(K, z, zc)
    part(K, 'x', LP_S + .1, .20, X0, XB - .1, z, zc, [], MARBLE, WALL, z, ends=(False, True))
    pier(K, 108.60, LP_N + .52, z, zc)
    pier(K, 108.60, LP_S - .52, z, zc)
    mural(K)
    gates(K, 108.60 - .0)
    desk(K)
    for x, y, H, bow in ((109.55, YC - 3.35, 1.95, False), (109.55, YC + 3.35, 1.95, False), (111.55, YC - 2.45, 1.45, True), (111.55, YC + 2.95, 1.45, True)):
        pot_plant(K, x, y, z, H, .40, leaves=260 if H > 1.6 else 180, bow=bow)
    framed(K, 'notice', 'x', LP_S, -1, 104.2, z + 1.55, .62, 'silver', .02)
    kiosk(K, 111.72, 53.05, z, math.pi)
    kiosk(K, 111.72, 53.75, z, math.pi)
    # moon gate between the hall's north side and the meeting room
    moon(K, 'y', XB, .20, CCY + math.sqrt(RO ** 2 - (CCX - XB) ** 2) - .06, LP_N + .001, z, zc, 39.95, z + 1.06, 1.16)
    meeting(K, z)
    # left: reading area, stacks behind it
    for x in (110.45, 112.87, 116.55, 118.97):
        for y in (57.6, 63.9):
            table_set(K, x, y, z)
    table_set(K, 105.3, 57.3, z, 'x', 3, 2.4)
    stacks(K, z, [50.6 + 1.72 * i for i in range(8)], 'BDGHIKNOPQTZ')
    red_panels(K, z)
    # right, behind the round room: papers and magazines
    for x, y in ((123.6, 38.6), (129.3, 38.6), (123.6, 34.2), (129.3, 34.2)):
        cube_table(K, x, y, z, 4, .4)
    for y in (45.6, 47.3):
        shelf_run(K, 'x', y, 121.35, 4, z, 'maple', 1.42, 3, True, plates=('Z', 'Z'), full=(.4, .8))
    table_set(K, 128.9, 46.3, z, 'x', 3, 2.4)
    G = [(x, y) for x in (110.6, 113.7, 116.8) for y in (56.2, 59.2, 62.2, 65.2)] + [(x, y) for x in (123.6, 129.3) for y in (32.8, 36.8, 40.8, 44.8, 48.0, 51.4, 54.8, 58.2, 61.6, 65.0)] + \
        [(104.9, 57.0), (104.9, 60.0)] + [(104.9, 37.6), (104.9, 40.6)]
    lamps(K, k, G)
    pair(K, 110.2, 53.6, zc, 1.3, 24)
    pair(K, 110.3, 43.3, zc, 1.3, 24)
    trolley(K, 120.35, 57.7, z)


def moon_wall(K, z, zc):
    """The hall's north wall: a round window in it, a fine brass line round it on the meeting room's side (blog2017_7.jpg)."""
    c = LP_N - .1
    moon(K, 'x', c, .20, X0, XB + .1, z, zc, 105.3, z + 1.50, .60, neg='white', pos='marble')
    quad(K.det['marble'], [(XB + .1, c - .1, z), (XB + .1, c + .1, z), (XB + .1, c + .1, zc), (XB + .1, c - .1, zc)], (1, 0, 0))
    y = c - .1
    for a, b, z0, z1 in ((-1.45, 1.45, 2.45, 2.465), (-1.75, -1.45, 2.20, 2.215), (1.45, 1.75, 2.20, 2.215), (-1.45, -1.435, 2.20, 2.465), (1.435, 1.45, 2.20, 2.465),
                         (-1.75, -1.735, .50, 2.215), (1.735, 1.75, .50, 2.215), (-1.75, -1.45, .50, .515), (1.45, 1.75, .50, .515)):
        fbox(K, K.fix, 'x', y, -1, 105.3 + a, 105.3 + b, 0, .008, z + z0, z + z1, 'brass')
    f = K.furn
    v = (105.3, c, z + .90)                                                # a dark vase with a branch in the opening
    f.cyl(v, (v[0], v[1], v[2] + .05), .07, mat=K.pi('rosewood_d'), seg=12)
    f.cyl((v[0], v[1], v[2] + .05), (v[0], v[1], v[2] + .20), .06, mat=K.pi('jar_dark'), seg=14, r2=.085)
    f.cyl((v[0], v[1], v[2] + .20), (v[0], v[1], v[2] + .28), .085, mat=K.pi('jar_dark'), seg=14, r2=.04)
    b = Vector((v[0], v[1], v[2] + .27))
    for i in range(7):
        d = Vector((rng.uniform(-.24, .24), rng.uniform(-.06, .06), rng.uniform(.28, .52)))
        m = b + d * .5 + Vector((rng.uniform(-.05, .05), 0, 0))
        RK.tube(f, [b, m, b + d], .006, K.pi('bark'), 5)
        for j in range(4):
            p = b + d * rng.uniform(.45, 1.0)
            f.sphere(p + Vector((rng.uniform(-.03, .03), rng.uniform(-.03, .03), rng.uniform(-.01, .03))), .017, mat=K.pi(rng.choice(('red', 'coffee_red'))), seg=6)


def round_chair(K):
    def fn(mb):
        t = K.pi('redtable')
        mb.cyl((0, 0, .40), (0, 0, .47), .25, mat=K.pi('coffee_red'), seg=20)
        for s in (-1, 1):
            for y in (-.17, .17):
                mb.box(s * .19 - .02, y - .02, 0, s * .19 + .02, y + .02, .40, t)
        P = rounds(0, 0, .27, -15, 195, 15)
        for (x0, y0), (x1, y1) in zip(P, P[1:]):
            mb.bar((x0, y0, .60), (x1, y1, .60), .026, .30, t)
    return tpl(K, 'round_chair', fn)


def meeting(K, z):
    """The long dark red table running up to the round window (blog2017_7.jpg)."""
    f, t = K.furn, K.pi('redtable')
    x, y0, y1 = 105.3, 37.1, 41.55
    f.box(x - .62, y0, z + .71, x + .62, y1, z + .76, t)
    f.box(x - .56, y0 + .06, z + .62, x + .56, y1 - .06, z + .71, t)
    for y in (y0 + .7, y1 - .7):
        f.box(x - .32, y - .20, z, x + .32, y + .20, z + .62, t)
    for i in range(5):
        y = y0 + .5 + i * .86
        for s in (-1, 1):
            stamp(f, round_chair(K), (x + s * .92, y, z), -s * math.pi / 2)
            seat(K, x + s * .92, y, z, math.pi if s > 0 else 0.0)
    small_plant(K, x, 39.4, z + .76, .17)
    for a in (Y0 + .35,):
        pot_plant(K, 107.3, a + .1, z, 1.5, .33, leaves=180)
        pot_plant(K, 102.95, a + .1, z, 1.5, .33, leaves=180)


def stacks(K, z, ys, letters):
    L = iter(letters * 6)
    for y in ys:
        shelf_run(K, 'x', y, 121.35, 5, z, plates=(next(L), None))
        shelf_run(K, 'x', y, 127.05, 4, z, plates=(next(L), None))


def red_panels(K, z):
    """Red panels with gold writing at the reading room's far end (blog2017_6); the writing is not legible."""
    for i, y in enumerate((47.6, 48.75, 49.9)):
        c = SX1 + .20
        fbox(K, K.fix, 'y', c, 1, y - .48, y + .48, 0, .02, z + .62, z + 2.30, 'mural_frame')
        TI.pic(K, 'lib_redpanel', 'y', c + .024, 1, y, .45, z + .66, z + 2.26)


def trolley(K, x, y, z):
    """The steel book trolley by the shelves (stacks_k.jpg)."""
    f, s = K.furn, K.pi('lamp_body')
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.box(x + sx * .22 - .012, y + sy * .36 - .012, z + .10, x + sx * .22 + .012, y + sy * .36 + .012, z + 1.10, s)
            f.cyl((x + sx * .22 - .015, y + sy * .36, z + .05), (x + sx * .22 + .015, y + sy * .36, z + .05), .05, mat=K.pi('blk'), seg=10)
    for h in (.16, .52, .88):
        f.box(x - .22, y - .36, z + h, x + .22, y + .36, z + h + .015, s)
        for sd in (-1, 1):
            books(K, f, 'y', x, sd, y - .34, y + .34, z + h + .016, .30, .19, .85, True)


def second(K):
    k = 1
    z, zc = ZF[k], ZC[k]
    outer(K, k)
    round_room(K, k)
    core(K, k)
    R = region(k)
    sheet(K, 'tile', R, z)
    sheet(K, 'ceil', R, zc, False)
    columns(K, k)
    # over the entrance hall: computers in the middle, reading by the fan window (GUESS)
    for y in (46.2, 51.4):
        for x in (106.9, 108.35):
            stamp(K.furn, frame_table(K, 1.4, .7), (x, y, z), 0)
            for t in (-.34, .34):
                monitor(K, x + t, y - .16, z + .75, 1)
                chair(K, x + t, y + .42, z, -math.pi / 2)
    for y in (43.4, 53.9):
        shelf_run(K, 'x', y, 105.0, 5, z, 'maple', 1.42, 3, True, full=(.4, .9))
    cube_table(K, 105.6, YC - 1.0, z, 3, 1.0)
    cube_table(K, 105.6, YC + 1.2, z, 3, 2.0)
    for y in (37.6, 40.6):
        table_set(K, 105.1, y, z, 'x', 3, 2.4)
    for y in (56.9, 59.9):
        table_set(K, 105.1, y, z, 'x', 3, 2.4)
    for x in (110.45, 112.87, 116.55, 118.97):
        for y in (57.6, 63.9):
            table_set(K, x, y, z)
    stacks(K, z, [43.9 + 1.72 * i for i in range(12) if i != 3], 'KIGFJTXPQBCD')
    red_panels(K, z)
    for x in (123.2, 129.2):
        for y in (33.4, 37.0, 40.4):
            table_set(K, x, y, z, 'x', 3, 2.4)
    trolley(K, 120.35, 55.9, z)
    G = [(x, y) for x in (110.6, 113.7, 116.8) for y in (56.2, 59.2, 62.2, 65.2)] + [(x, y) for x in (123.6, 129.3) for y in (32.8, 36.8, 40.8, 44.8, 48.0, 51.4, 54.8, 58.2, 61.6, 65.0)] + \
        [(105.0, y) for y in (37.4, 40.6, 44.0, 47.0, 50.2, 53.2, 56.6, 59.8)] + [(109.8, y) for y in (43.6, 47.0, 50.2, 53.2)]
    lamps(K, k, G)
    for i, y in enumerate((47.6, 49.8, 52.0)):
        framed(K, f'pict{i}', 'y', SX0 - .20, -1, y, z + 1.65, .85, 'black', .025)


def scroll_table(K):
    """Old-style table: top with turned-up ends under a glass sheet, waist rail, square legs (guoxue_room.jpg)."""
    def fn(mb):
        w, d = K.pi('rosewood'), K.pi('rosewood_d')
        L, W, h = 1.9, .82, .80
        mb.box(-L / 2, -W / 2, h - .045, L / 2, W / 2, h, w)
        for s in (-1, 1):
            mb.box(s * (L / 2 + .02) - .02, -W / 2, h - .06, s * (L / 2 + .02) + .02, W / 2, h + .035, w)
        for y in (-W / 2 + .07, W / 2 - .07):
            mb.box(-L / 2 + .16, y - .015, h - .16, L / 2 - .16, y + .015, h - .045, d)
            for s in (-1, 1):
                mb.box(s * (L / 2 - .12) - .035, y - .035, 0, s * (L / 2 - .12) + .035, y + .035, h - .045, w)
        for s in (-1, 1):
            mb.box(s * (L / 2 - .12) - .014, -W / 2 + .105, h - .16, s * (L / 2 - .12) + .014, W / 2 - .105, h - .045, d)
            mb.box(s * (L / 2 - .12) - .02, -W / 2 + .105, .12, s * (L / 2 - .12) + .02, W / 2 - .105, .17, w)
        mb.box(-L / 2 + .03, -W / 2 + .03, h + .001, L / 2 - .03, W / 2 - .03, h + .009, K.pi('clear'))
    return tpl(K, 'scroll', fn)


def stool(K):
    def fn(mb):
        w = K.pi('rosewood')
        mb.box(-.19, -.15, .43, .19, .15, .465, w)
        for x in (-.15, .15):
            for y in (-.115, .115):
                mb.box(x - .02, y - .02, 0, x + .02, y + .02, .43, w)
        for y in (-.115, .115):
            mb.box(-.13, y - .012, .36, .13, y + .012, .43, w)
            mb.box(-.13, y - .012, .12, .13, y + .012, .145, w)
        for x in (-.15, .15):
            mb.box(x - .012, -.095, .20, x + .012, .095, .225, w)
    return tpl(K, 'stool', fn)


def vase(K, x, y, z, h, key, r=None):
    f, m = K.furn, K.pi(key)
    r = r or h * .30
    P = [(0, .55), (.12, .72), (.42, 1.0), (.68, .80), (.82, .36), (.92, .34), (1.0, .50)]
    for (a, p), (b, q) in zip(P, P[1:]):
        f.cyl((x, y, z + a * h), (x, y, z + b * h), r * p, mat=m, seg=14, r2=r * q)


def moon_shelf(K, y, z):
    """The display shelf with the round gate in it (moon_gate_shelf.jpg): fretted shelves with vases left and right of the ring, a glazed case
    at its west end, a carved crest over the ring."""
    f, w, d = K.furn, K.pi('rosewood'), K.pi('rosewood_d')
    xc, zz, r = 123.35, z + 1.16, 1.12
    D = .19
    B = lambda x0, x1, z0, z1, m=w, q=D: f.box(x0, y - q, z + z0, x1, y + q, z + z1, m)                          # noqa: E731
    P = rounds(xc, zz, r + .035, -78, 258, 8)
    for (x0, z0), (x1, z1) in zip(P, P[1:]):                                # the ring: two rims and slats between them
        f.bar((x0, y, z0), (x1, y, z1), 2 * D, .07, w)
    P2 = rounds(xc, zz, r + .16, -60, 240, 10)
    for (x0, z0), (x1, z1) in zip(P2, P2[1:]):
        f.bar((x0, y, z0), (x1, y, z1), .05, .03, d)
    x0, x1 = xc - 2.35, xc + 2.35
    B(x0, xc - .55, 2.36, 2.42)
    B(xc + .55, x1, 2.36, 2.42)
    # crest
    for a, b, z0, z1 in ((.62, .62, 2.30, 2.42), (.50, .56, 2.42, 2.64)):
        V = [f.bm.verts.new(p) for p in [(xc - a, y - D, z + z0), (xc + a, y - D, z + z0), (xc + b, y - D, z + z1), (xc - b, y - D, z + z1),
                                         (xc - a, y + D, z + z0), (xc + a, y + D, z + z0), (xc + b, y + D, z + z1), (xc - b, y + D, z + z1)]]
        for q in ((0, 1, 2, 3), (5, 4, 7, 6), (1, 5, 6, 2), (4, 0, 3, 7), (3, 2, 6, 7), (4, 5, 1, 0)):
            g = f.bm.faces.new([V[i] for i in q])
            g.material_index = w
    for s in (-1, 1):
        f.box(xc - .38, y + s * D - .004, z + 2.46, xc + .38, y + s * D + .004, z + 2.60, d)
    for s in (-1, 1):
        a, b = sorted((xc + s * 1.42, xc + s * 2.35))
        for x in (a, b - .04):
            B(x, x + .04, .0, 2.36)
        B(a, b, 0.0, .10)
        B(a + .04, b - .04, .10, .50, d, D - .015)
        ins = [(a + .04, b - .04, .52), (a + .04, (a + b) / 2, .94), ((a + b) / 2, b - .04, 1.22), (a + .04, (a + b) / 2 + .06, 1.55), (a + .04, b - .04, 1.95)]
        for u, v, h in ins:
            B(u, v, h, h + .022)
        B((a + b) / 2 - .012, (a + b) / 2 + .012, .542, 1.95)
        # low steps towards the ring
        c = xc + s * 1.42
        for i, (q, h) in enumerate(((.62, .30), (.38, .60), (.24, .92))):
            u, v = sorted((c, c - s * q))
            if abs((u + v) / 2 - xc) > .72:
                B(u, v, h - .025, h)
                e = c - s * q
                B(min(e, e + s * .025), max(e, e + s * .025), 0 if i == 0 else (.30, .60)[i - 1], h - .025)
        for u, v, h, kk, hh in ((a, (a + b) / 2, .542, 'celadon', .30), ((a + b) / 2, b, .542, 'porcelain', .34), (a, (a + b) / 2, .962, 'indigo', .34), ((a + b) / 2, b, 1.242, 'celadon', .30),
                                (a, (a + b) / 2, 1.572, 'porcelain', .26), ((a + b) / 2, b, 1.972, 'indigo', .28), (a + .1, (a + b) / 2, 1.972, 'jar_dark', .22)):
            vase(K, (u + v) / 2, y, z + h, hh, kk)
    glazed_case(K, 'x', y - D, 1, x1 + .03, 1, z, H=2.36)


def niche(K, z):
    """Behind the round gate: oak cupboards with a basin, a celadon vase, two blue plates (moon_gate_shelf.jpg); the plates' words are not legible."""
    zc = ZC[2]
    y = 43.40
    part(K, 'x', y - .1, .20, SX1 + .20, 125.4, z, zc, [], WALL, WALL, z, ends=(False, True))
    f = K.furn
    x0, x1 = 120.9, 124.9
    f.box(x0, y + .002, z + .08, x1, y + .50, z + .82, K.pi('oak'))
    f.box(x0 + .03, y + .002, z, x1 - .03, y + .45, z + .08, K.pi('black'))
    f.box(x0 - .02, y + .002, z + .82, x1 + .02, y + .53, z + .86, K.pi('cream'))
    n = 7
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n + .008, x0 + (x1 - x0) * (i + 1) / n - .008
        f.box(a, y + .50, z + .11, b, y + .518, z + .80, K.pi('maple'))
        f.box((a + b) / 2 - .05, y + .518, z + .73, (a + b) / 2 + .05, y + .53, z + .745, K.pi('inox'))
    f.cyl((122.4, y + .27, z + .86), (122.4, y + .27, z + .98), .16, mat=K.pi('porcelain'), seg=22, r2=.22)
    f.cyl((122.4, y + .27, z + .981), (122.4, y + .27, z + .983), .19, mat=K.pi('silver'), seg=22)
    RK.tube(f, [(122.4, y + .06, z + .86), (122.4, y + .06, z + 1.16), (122.4, y + .20, z + 1.18), (122.4, y + .22, z + 1.12)], .013, K.pi('inox'), 8)
    vase(K, 123.6, y + .27, z + .86, .40, 'celadon')
    vase(K, 121.4, y + .24, z + .86, .30, 'celadon')
    for x, h in ((122.2, 1.50), (124.3, 1.95)):
        fbox(K, K.fix, 'x', y, 1, x - .16, x + .16, 0, .012, z + h, z + h + .15, 'blue')


def third(K):
    k = 2
    z, zc = ZF[k], ZC[k]
    outer(K, k)
    round_room(K, k)
    core(K, k)
    R = region(k)
    lounge = box(XM, 57.70, 119.30, MYS)
    sheet(K, 'tile', R.difference(lounge), z)
    sheet(K, 'oakfloor', lounge, z)
    hole = disc(114.0, 62.6, 1.32, 40)
    sheet(K, 'ceil', R.difference(hole), zc, False)
    columns(K, k, skip=((114.7, 60.9),))
    # lounge with three arched windows (blog2017_10, _5)
    dy = (110.0, 111.7)
    part(K, 'x', 57.60, .20, XM, 119.50, z, zc, [(*dy, z, z + 2.16)], WALL, WALL, z, ends=(False, True))
    part(K, 'y', 119.40, .20, 57.70, MYS, z, zc, [], WALL, WALL, z)
    door(K, 'x', 57.60, .20, *dy, z, TMP['glass'], 'door_lib_lounge', -88, 2.10, z + 2.16, 2, trim=.05)
    mb = K.walls                                                           # the round light, sunk
    P = rounds(114.0, 62.6, 1.32, 0, 360, 9)
    for (x0, y0), (x1, y1) in zip(P, P[1:]):
        quad(mb, [(x0, y0, zc), (x1, y1, zc), (x1, y1, zc + .14), (x0, y0, zc + .14)], Vector((114.0 - x0, 62.6 - y0, 0)), K.pi('white'))
    quad(K.fix, [Vector((x, y, zc + .10)) for x, y in P[:-1]], (0, 0, -1), K.pi('lamp'))
    K.light((114.0, 62.6, zc + .06), 2.4, 2.4, 190, disk=True)
    ring_lamp(K, 114.0, 62.6, zc, 1.32, 1.36)
    for x in LP.S_WIN[:3]:
        for s in (-1, 1):
            a, b = sorted((x + s * .82, x + s * 1.38))
            curtain(K, 'x', MYS, -1, a, b, z + .04, zc - .12, 'curtain_b', .04)
        K.fix.cyl((x - 1.5, MYS - .10, zc - .10), (x + 1.5, MYS - .10, zc - .10), .014, mat=K.pi('brass'), seg=6)
        small_plant(K, x + .1, MYS + .06, z + .902, .15)
        cube_table(K, x, MYS - 1.15, z, 3, math.pi + .5)
    for x, y in ((111.2, 60.2), (113.8, 64.0), (117.0, 61.2)):
        cube_table(K, x, y, z, 3, x)
    for y0, n in ((58.0, 3), (61.05, 3), (64.1, 3)):
        shelf_run(K, 'y', 119.28, y0, n, z, 'oak', 1.95, 5, False, -1, .30, full=(.35, .8))
    shelf_run(K, 'x', 57.72, 112.2, 7, z, 'oak', 1.95, 5, False, 1, .30, full=(.35, .8))
    for x, y in ((111.0, 59.0), (117.0, 59.0), (111.0, 66.2), (117.0, 66.2), (114.0, 59.0), (114.0, 66.2)):
        spot(K, x, y, zc, 12)
    # corridor on the east side, low cases under its high windows
    for y0 in (41.0, 46.6, 52.0):
        shelf_run(K, 'y', XM + .02, y0, 5, z, 'oak', 1.25, 3, False, 1, .30, full=(.5, .95))
    for i, y in enumerate((47.4, 49.6, 51.8)):
        framed(K, f'pict{(i + 1) % 4}', 'y', SX0 - .20, -1, y, z + 1.65, .85, 'black', .025)
    # 国学: glazed cases, scroll tables, stools (guoxue_room.jpg)
    yn = 46.45
    moon_shelf(K, yn, z)
    glazed_case(K, 'x', yn - .19, 1, 127.4, 4, z)
    glazed_case(K, 'y', SX1 + .20, 1, 47.2, 7, z)
    glazed_case(K, 'y', 119.50, 1, 57.9, 9, z)
    for a, b in zip(LP.W_WIN[5:], LP.W_WIN[6:]):
        glazed_case(K, 'y', X1, -1, (a + b) / 2 - .9, 2, z, unit=.9)
    for a, b in zip(LP.S_WIN[3:], LP.S_WIN[4:]):
        glazed_case(K, 'x', MYS, -1, (a + b) / 2 - .9, 2, z, unit=.9)
    glazed_case(K, 'x', 57.0, -1, 122.6, 3, z)
    glazed_case(K, 'x', 57.0, 1, 122.6, 3, z)
    for x, y in ((123.6, 49.7), (129.0, 49.7), (123.6, 53.2), (129.0, 53.2), (129.0, 57.4), (123.6, 60.8), (129.0, 60.8), (123.6, 64.4), (129.0, 64.4)):
        for s in (-1, 1):
            stamp(K.furn, scroll_table(K), (x + s * .975, y, z), 0)
        for t in (-1.55, -.55, .55, 1.55):
            for s in (-1, 1):
                px, py = x + t + rng.uniform(-.05, .05), y + s * .62
                stamp(K.furn, stool(K), (px, py, z), rng.uniform(-.12, .12))
                seat(K, px, py, z, -s * math.pi / 2)
    pot_plant(K, 120.6, 66.7, z, 1.7, .36, leaves=190)
    pot_plant(K, 131.4, 47.4, z, 1.7, .36, leaves=190)
    niche(K, z)
    # the K shelves (stacks_k.jpg)
    for y in (32.3, 34.0, 35.7, 37.4, 39.1, 40.8):
        shelf_run(K, 'x', y, 127.35 if abs(y - 36.6) < 1.2 else 122.0, 4 if abs(y - 36.6) < 1.2 else 9, z, plates=('K', 'K'))
    trolley(K, 121.3, 41.6, z)
    lamps(K, k, [(x, y) for x in (123.6, 129.3) for y in (32.8, 36.8, 40.8, 44.8, 48.4, 51.8, 55.2, 58.6, 62.0, 65.4)] + [(110.4, y) for y in (42.0, 46.4, 50.8, 55.2)])
    lamps(K, k, [(115.6, 55.9)])


def pavilion(K):
    """The round room on the terrace (GUESS inside: the lounge's cubes and tables on a boarded floor)."""
    z, zc = LP.ROOF, LP.CYL_TOP - .45
    sheet(K, 'oakfloor', CIRC(6.94), z + .004)
    sheet(K, 'ceil', CIRC(6.52), zc, False)
    ring_lamp(K, CCX, CCY, zc, 1.05, 1.30, power=50)
    ring_lamp(K, CCX, CCY, zc, 4.0, 4.3, power=110)
    K.walls.cyl((CCX, CCY, z), (CCX, CCY, zc), .45, mat=K.pi('white'), seg=28)
    f = K.furn
    P, Q = rounds(CCX, CCY, .47, 0, 360, 15), rounds(CCX, CCY, .98, 0, 360, 15)
    for p, q, s, t in zip(P, P[1:], Q, Q[1:]):                              # a bench round the column
        quad(f, [(*p, z + .43), (*q, z + .43), (*t, z + .43), (*s, z + .43)], Z, K.pi('cushion'))
        quad(f, [(*s, z + .02), (*t, z + .02), (*t, z + .43), (*s, z + .43)], Vector((s[0] - CCX, s[1] - CCY, 0)), K.pi('oak'))
    for i in range(6):
        a = i * 60 + 20
        p = at(.78, a)
        seat(K, p.x, p.y, z, math.radians(a))
    for i in range(6):
        a = 144 + i * 52
        p = at(4.5, a)
        cube_table(K, p.x, p.y, z, 3, i)


def build(C):
    K = Kit('library_in', C, materials(), DET)
    K.gain = .55
    TI.LAMP_RGB, keep = (1.0, .985, .955), TI.LAMP_RGB
    ground(K)
    second(K)
    third(K)
    stairs(K)
    pavilion(K)
    TI.LAMP_RGB = keep
    K.finish()
    RK.fill_lamps(C, 'lib', [('y', X0, 1, Y0, Y1, z) for z in ZF[:2]] + [(a, c, s, t0, t1, z) for z in ZF for a, c, s, t0, t1 in (
        ('x', MYS, -1, XM, X1), ('y', X1, -1, MYN, MYS), ('x', MYN, 1, 121.0, X1))] + [('y', XM, 1, 46.0, MYS, ZF[2]), ('y', XM, 1, Y1, MYS, ZF[0]), ('y', XM, 1, Y1, MYS, ZF[1])])
    CI.glass_from_inside('lib_glass')
    CI.glass_from_inside('door_lib_')
    bpy.context.scene['library_seats'] = json.dumps(K.seats)
    bpy.context.scene['library_frame'] = json.dumps({'x': [LP.FX, LP.XB, LP.MX1], 'y': [LP.YN, LP.YS, LP.MY0, LP.MY1], 'c': [CCX, CCY, 6.6], 'floors': list(ZF), 'roof': LP.ROOF,
                                                     'house': [SX0, SY0, SX1, SY1], 'top': LP.CYL_TOP, 'windows': holes_plan.library()})
    return K
