"""科技馆 and 小会议厅, inside (plan: kejiguan_plan.py; pieces: roomkit.py). Baked on its own: bake_export --only kjg_in.

From the owner's photos (refs/kejiguan_in/): the entrance hall with the standing mirror, the pier with the red fire pipe, the stairs behind it; the
2nd floor's corridor (terrazzo, framed scrolls, dark red doors, plate 208); a chemistry laboratory (extraction arms on ceiling rails, tall grey
taps); the stepped meeting hall (big screen, wave ceiling, blue curtains, white seat covers). GUESS: what the other rooms are (physics, biology,
computers, a teachers' office), the east stairs, the hall's rear.
"""
import json
import math
import bpy
from mathutils import Vector, Matrix
from cbuild import mat
import kejiguan_plan as KP
import holes as holes_plan
import roomkit as RK
import teach_in as TI
import canteen_in as CI
from kejiguan_plan import ZF, ZC, FH, TW, XE, XW, YN, YS, XN, YNO, CY0, CY1, GF
from roomkit import (Kit, hbox, rect_h, lbox, face, part, reveal, floor, sign, framed, fbox, door, Lane, flight, flight_rail, level_rail, lamp, spot,
                     curtain, radiator, seat, stamp, tpl, tube, books, quad, P3, nrm, small_plant)

rng = RK.rng
Z = Vector((0, 0, 1))
XI0, XI1, YI0, YI1 = XE + TW, XW - TW, YN + TW, YS - TW
XNI, YNI = XN - TW, YNO - TW                                                # inner faces at the notch


def materials():
    m = lambda n, c, **k: mat('kin_' + n, c, **k)                      # noqa: E731
    T = {
        'dado': m('dado', (.42, .44, .45), rough=.5), 'dkred': m('dkred', (.105, .014, .017), rough=.35, var=.15, var_scale=4, dark=.85),
        'dkred_m': m('dkred_m', (.075, .010, .012), rough=.35), 'stair': m('stair', (.105, .070, .055), rough=.45, var=.35, var_scale=9, dark=.8),
        'nosing': m('nosing', (.045, .040, .038), rough=.4), 'pipe_red': m('pipe_red', (.46, .030, .022), rough=.35), 'boardgrey': m('boardgrey', (.20, .22, .245), rough=.6),
        'mirror': m('mirror', (.33, .37, .39), rough=.06), 'woodred': m('woodred', (.13, .022, .018), rough=.25), 'greenwin': m('greenwin', (.030, .085, .060), rough=.2),
        'bench_top': m('bench_top', (.62, .67, .72), rough=.3), 'bench_blue': m('bench_blue', (.035, .13, .33), rough=.45), 'bench_body': m('bench_body', (.52, .56, .60), rough=.5),
        'sink': m('sink', (.014, .014, .016), rough=.35), 'tap': m('tap', (.29, .30, .31), rough=.5), 'arm': m('arm', (.56, .57, .58), rough=.35), 'arm_d': m('arm_d', (.13, .15, .18), rough=.4),
        'rail_blue': m('rail_blue', (.045, .17, .40), rough=.4), 'teal': m('teal', (.010, .105, .125), rough=.95), 'boardwhite': m('boardwhite', (.78, .79, .78), rough=.18),
        'boardframe': m('boardframe', (.20, .105, .045), rough=.45), 'stoolblue': m('stoolblue', (.03, .10, .30), rough=.4), 'seatcover': m('seatcover', (.66, .66, .62), rough=.95),
        'seatblue': m('seatblue', (.022, .055, .16), rough=.9), 'armwood': m('armwood', (.33, .17, .070), rough=.4), 'curtain_h': m('curtain_h', (.012, .13, .27), rough=.95),
        'panel': m('panel', (.60, .50, .44), rough=.6), 'panel_d': m('panel_d', (.42, .34, .29), rough=.6), 'stage': m('stage', (.33, .18, .085), rough=.35, var=.15, var_scale=3, dark=.85),
        'carpet': m('carpet', (.11, .115, .13), rough=.95), 'wave': m('wave', (.72, .71, .68), rough=.7), 'label': m('label', (.82, .82, .80), rough=.7),
        'screen_on': m('screen_on', (.10, .30, .55), emit=1.2), 'brass': m('brass', (.62, .42, .14), rough=.3), 'board_g': m('board_g', (.018, .060, .040), rough=.6),
        'green_d': m('green_d', (.020, .085, .022), rough=.55),
    }
    T.update(RK.book_mats(m))
    return T


DET = {'marble': ('kjg_marble', 1.6, .10), 'tile': ('kjg_floor', 1.2, .22), 'terrazzo': ('kjg_terrazzo', 1.6, .30), 'walltile': ('kjg_walltile', 1.2, .35),
       'cgrid': ('kjg_ceil', 1.2, .95), 'skirt': ('kjg_skirt', 1.0, .5)}
WALL = [(0.0, .13, 'skirt'), (.13, 1.20, 'dado'), (1.20, 99.0, 'white')]
ROOM = [(0.0, .13, 'skirt'), (.13, 1.10, 'dado'), (1.10, 99.0, 'white')]
TILES = [(0.0, 99.0, 'walltile')]
RED = dict(kind='panel', key='dkred', mould='dkred_m', frame='dkred', panels=((.16, .86), (1.12, 1.96)))
DW, DH, DTOP = 1.02, 2.06, 2.72                                             # room doors: width of the hole, leaf, top of the light over it


# ------------------------------------------------------------------ outer walls
def wins(K, axis, c, side, W, sill='white'):
    """Holes and their sides for windows [(centre, half width, sill, head)]; sky light at each."""
    d = TW - KP.GD - .035
    for t, r, z0, z1 in W:
        reveal(K, axis, c, -side, t - r, t + r, z0, z1, d, 'white', floor=False)
        mb, mi = K.put('white')
        Q = lambda u, q, z: P3(axis, c - side * q, u, z)                    # noqa: E731
        quad(mb, [Q(t - r, 0, z0), Q(t + r, 0, z0), Q(t + r, d, z0), Q(t - r, d, z0)], Z, mi)
        fbox(K, K.fix, axis, c, side, t - r - .05, t + r + .05, -.02, .06, z0 - .035, z0 + .003, 'cream')
        p = P3(axis, c + side * .05, t, (z0 + z1) / 2)
        w, h = 2 * r, z1 - z0
        rot = (side * math.pi / 2, 0, 0) if axis == 'x' else (0, -side * math.pi / 2, 0)
        K.light(p, *((w, h) if axis == 'x' else (h, w)), 7.0 * w * h, rot=rot)


def holes(W):
    return [(t - r, t + r, z0, z1) for t, r, z0, z1 in W]


# ------------------------------------------------------------------ stairs
def stairwell(K, S, last):
    """Both stairs: two flights a storey, S from the plan (lane a first, lane b back)."""
    ax, s0, d = S['axis'], S['s0'], S['d']
    run = (KP.NR - 1) * KP.TREAD
    s1 = s0 + d * run
    x0, x1 = S['x']
    y0, y1 = S['y']
    far = x1 if ax == 'x' else y0                                           # the wall behind the half landing
    near = x0 if ax == 'x' else CY0
    A, B = sorted(S['a']), sorted(S['b'])
    inner_a, inner_b = (A[0], B[1]) if A[0] > B[0] else (A[1], B[0])      # the sides by the well
    sg = 1 if inner_a > inner_b else -1
    full = (min(A[0], B[0]), max(A[1], B[1]))
    R = lambda p, q, w0, w1: (p, w0, q, w1) if ax == 'x' else (w0, p, w1, q)             # noqa: E731
    keys = ('stair', 'stair', 'white')
    for k in range(3):
        z = ZF[k]
        zm = z + FH / 2
        LA, LB_ = Lane(ax, s0, d, *A), Lane(ax, s1, -d, *B)
        op = lambda w: (abs(w[0] - inner_a) < 1e-6 or abs(w[0] - inner_b) < 1e-6, abs(w[1] - inner_a) < 1e-6 or abs(w[1] - inner_b) < 1e-6)    # noqa: E731
        flight(K, LA, z, KP.NR, KP.RISE, KP.TREAD, keys, .15, None, 'white', 'nosing', op(A))
        flight(K, LB_, zm, KP.NR, KP.RISE, KP.TREAD, keys, .15, None, 'white', 'nosing', op(B))
        # half landing, floor landing of the storey above
        for p, q, zz, edge, n in ((s1, far, zm, s1, -d), (near, s0, z + FH, s0, d)):
            r = R(p, q, *full)
            floor(K, 'terrazzo', *r, zz)
            r2 = R(p, q, *full)
            rect_h(K.walls, min(r2[0], r2[2]), min(r2[1], r2[3]), max(r2[0], r2[2]), max(r2[1], r2[3]), zz - .15, False, K.pi('white'))
            w0, w1 = sorted((inner_a, inner_b))
            spans = [(w0, w1)]
            if k == 2 and n == d:                                          # top storey: no flight goes on from here
                spans = [(min(w0, A[0]), max(w1, A[1]))]
            for a, b in spans:
                quad(K.walls, [P3('x', a, edge, 0) + Z * 0, ] * 0 or ([(edge, a, zz - .15), (edge, b, zz - .15), (edge, b, zz), (edge, a, zz)] if ax == 'x' else
                     [(a, edge, zz - .15), (b, edge, zz - .15), (b, edge, zz), (a, edge, zz)]), (n, 0, 0) if ax == 'x' else (0, n, 0), K.pi('white'))
        wa, wb = inner_a + sg * .06, inner_b - sg * .06
        flight_rail(K, LA, wa, z, KP.NR, KP.RISE, KP.TREAD, 'stakes', tail=(0, .10))
        flight_rail(K, LB_, wb, zm, KP.NR, KP.RISE, KP.TREAD, 'stakes', tail=(0, .10))
        P = lambda s, w, zz: Vector((s, w, zz)) if ax == 'x' else Vector((w, s, zz))      # noqa: E731
        i = K.pi('inox')
        e = s1 + d * .10
        r = KP.RISE
        K.bars.cyl(P(e, wa, zm + .92), P(e, wb, zm + .92 + r), .025, mat=i, seg=8)
        K.bars.cyl(P(e, wb, zm + .92 + r), P(s1, wb, zm + .92 + r), .025, mat=i, seg=8)
        e = s0 - d * .10
        if k < 2:
            K.bars.cyl(P(e, wb, z + FH + .92), P(e, wa, z + FH + .92 + r), .025, mat=i, seg=8)
            K.bars.cyl(P(e, wa, z + FH + .92 + r), P(s0, wa, z + FH + .92 + r), .025, mat=i, seg=8)
        else:
            q = A[1] if sg > 0 else A[0]
            level_rail(K, [P(e, wb, 0).xy[:], P(e, q - sg * .04, 0).xy[:]], z + FH, .98, 'stakes')
        c = ((s1 + far) / 2, (full[0] + full[1]) / 2)
        c = c if ax == 'x' else c[::-1]
        zz = zm + FH - .15 if k < 2 else ZC[3]                              # lamp over the half landing
        K.fix.cyl((*c, zz - .06), (*c, zz), .15, mat=K.pi('lamp_body'), seg=18)
        K.fix.cyl((*c, zz - .064), (*c, zz - .06), .125, mat=K.pi('lamp'), seg=18)
        K.light((*c, zz - .08), .3, .3, 26, disk=True)
    # ceiling over the well on the top storey
    floor(K, 'cgrid', x0, y0, x1, y1, ZC[3], False)


def west_stair(K):
    S = KP.SW
    x0, x1 = S['x']
    y0, y1 = S['y']
    top = ZC[3]
    # the walls run through all storeys
    H = [h for k in range(4) for h in holes(KP.strip(k))]
    for k in range(4):
        z, zt = ZF[k], ZF[k + 1] if k < 3 else top
        B = [(0, 1.2, 'dado'), (1.2, 99, 'white')] if k == 0 else [(0, 99, 'white')]      # (grey only round the open space on the ground floor)
        face(K, 'x', y0, 1, x0 if k else 96.60, x1, z, zt, [], B, z)
        face(K, 'x', y1, -1, x0, x1, z, zt, H, [(0, 99, 'white')], z)
        face(K, 'y', x1, -1, y0, y1, z, zt, [], B, z)
        wins(K, 'x', YNI, -1, KP.strip(k))
    stairwell(K, S, 3)
    # under the second flight on the 1st storey: the two radiators along the north wall (entrance_hall.jpg)
    for a, b in ((97.55, 99.30), (99.45, 101.20)):
        radiator(K, 'x', y0, 1, a, b, ZF[0] + .10, .72, 'boardgrey', .11, .062)


def east_stair(K):
    S = KP.SE
    x0, x1 = S['x']
    y0, y1 = S['y']
    H = [h for k in range(4) for h in holes([w for w in KP.north(k) if w[0] < 54.2])]
    B = [(0, 99, 'white')]
    for k in range(4):
        z, zt = ZF[k], ZF[k + 1] if k < 3 else ZC[3]
        face(K, 'x', y0, 1, x0, x1, z, zt, H, B, z)
        wins(K, 'x', y0, 1, [w for w in KP.north(k) if w[0] < 54.2])
        face(K, 'y', x0, 1, y0, y1, z, zt, [], B, z)
        face(K, 'y', x1, -1, y0, y1, z, zt, [], B, z)
        face(K, 'x', y1, -1, x0, x1, z, zt, [(x0 - .01, 54.20, z, z + 2.60)], B, z)      # over the way in from the corridor
    floor(K, 'terrazzo', x0, y0, x1, y1, ZF[0])
    stairwell(K, S, 3)


# ------------------------------------------------------------------ corridor
def corridor(K, k, rooms):
    """rooms: the storey's list [(side, x0, x1, kind, [door x], open)]; side -1 = north."""
    z, zc = ZF[k], ZC[k]
    xw = XNI if k else KP.HALL_X0
    xs = 96.70                                                              # end of the south wall beside the stairs
    dh = {-1: [], 1: []}
    for s, a, b, kind, ds, on in rooms:
        for x in ds:
            dh[s].append((x - DW / 2, x + DW / 2, z, z + DTOP))
    es = (54.20, XI0)
    # north wall (its hole: the east stair's opening), south wall
    x_n = 96.90 if k else 96.60
    face(K, 'x', CY0, 1, XI0, x_n, z, zc, dh[-1] + [(XI0 - .01, 54.20, z, z + 2.60)], WALL, z)
    mb, mi = K.put('white')
    rect_h(mb, XI0, CY0 - WT_, 54.20, CY0, z + 2.60, False, mi)
    face(K, 'y', 54.20, -1, CY0 - WT_, CY0, z, z + 2.60, [], WALL, z)
    face(K, 'y', XI0, 1, CY0 - WT_, CY1, z, zc, [], WALL, z)
    xe = xs if k else KP.HALL_X0 - WT_
    face(K, 'x', CY1, -1, XI0, xe, z, zc, dh[1], WALL, z)
    if k:                                                                   # the corner where the stair hall widens
        face(K, 'y', xs, 1, CY1, YNI, z, zc, [], WALL, z)
        floor(K, 'terrazzo', xs, CY1, 96.90, YNI, z)
        floor(K, 'cgrid', xs, CY1, 96.90, YNI, zc, False)
        face(K, 'x', YNI, -1, xs, 96.90, z, zc, [], WALL, z)
        quad(K.walls, [(96.90, CY0, zc), (96.90, YNI, zc), (96.90, YNI, ZF[k] + FH - .15), (96.90, CY0, ZF[k] + FH - .15)], (1, 0, 0), K.pi('white')) if k < 3 else None
    x1 = 96.90 if k else KP.HALL_X0
    floor(K, 'terrazzo', XI0, CY0, x1, CY1, z)
    floor(K, 'terrazzo', XI0, CY0 - WT_, 54.20, CY0, z)
    floor(K, 'cgrid', XI0, CY0, x1, CY1, zc, False)
    n = round((x1 - XI0) / 4.2)
    for i in range(n):
        x = XI0 + (x1 - XI0) * (i + .5) / n
        lamp(K, x, (CY0 + CY1) / 2, zc, .58, .58, 30, sunk=True)
    # doors
    for s, a, b, kind, ds, on in rooms:
        c = CY0 - WT_ / 2 if s < 0 else CY1 + WT_ / 2
        for i, x in enumerate(ds):
            nm = f'door_kjg_{k + 1}_{"n" if s < 0 else "s"}{round(x)}' if on else None
            door(K, 'x', c, WT_, x - DW / 2, x + DW / 2, z, RED, nm, 86 * s, DH, z + DTOP, 1, hinge_lo=i % 2 == 0, w=.055, pane='clear' if on else 'darkglass', trim=.045)
            if not on:                                                      # (no room is built behind a shut door: the strip under it)
                floor(K, 'terrazzo', x - DW / 2, c - WT_ / 2, x + DW / 2, c + WT_ / 2, z)
    # framed scrolls, small high windows between the doors (corridor_2f.jpg)
    for s, c in ((-1, CY0), (1, CY1)):
        busy = sorted([(h[0] - .1, h[1] + .1) for h in dh[s]] + ([(XI0, 54.35)] if s < 0 else []))
        u, free = XI0 + .3, []
        for a, b in busy + [(xe if s > 0 else 96.3, 999)]:
            if a - u > .7:
                free.append((u, min(a, xe if s > 0 else 96.3)))
            u = max(u, b)
        for a, b in free:
            m = int((b - a) // 1.75)
            for i in range(m):
                x = a + (b - a) * (i + .5) / m
                if k == 1 or i % 2 == 0:
                    framed(K, 'scroll', 'x', c, -s, x, z + 1.62, .37, 'black', .028, .024)
                if i < m - 1 and i % 2 == 0 and (k or x < 85):
                    q = x + (b - a) / m / 2
                    fbox(K, K.fix, 'x', c, -s, q - .30, q + .30, 0, .018, z + 2.05, z + 2.55, 'white')
                    fbox(K, K.fix, 'x', c, -s, q - .26, q + .26, .018, .022, z + 2.09, z + 2.51, 'greenwin')
        for x in (60.0, 76.0, 92.0):
            if all(not (a - .25 < x < b + .25) for a, b in busy) and (k or x < 86) and s < 0:
                RK.exit_low(K, 'x', c, -s, x, z + .42)
    if k == 1:                                                              # the plate by the first door on the right in the photo
        x = rooms_door(rooms, 1, 79.4)
        fbox(K, K.fix, 'x', CY1, -1, x - DW / 2 - .42, x - DW / 2 - .12, 0, .016, z + 1.62, z + 1.87, 'postwood')
        sign(K, 'p208', 'x', CY1 - .018, -1, x - DW / 2 - .27, z + 1.745, .29)
    TI.exit_sign(K, 95.2 if k else 84.8, (CY0 + CY1) / 2, zc, 'x')
    TI.exit_sign(K, 56.0, (CY0 + CY1) / 2, zc, 'x')


WT_ = KP.WT


def rooms_door(rooms, s, x0):
    return next(r[4][0] for r in rooms if r[0] == s and abs(r[1] - x0) < .2)


# ------------------------------------------------------------------ rooms
def shell(K, k, s, a, b, ds, floor_='tile', ceil=True):
    """Room box between the walls: a..b along x (faces)."""
    z, zc = ZF[k], ZC[k]
    y_in = CY0 - WT_ if s < 0 else CY1 + WT_
    y_out = YI0 if s < 0 else YI1
    W = [w for w in (KP.north(k) if s < 0 else KP.south(k)) if a < w[0] < b]
    face(K, 'x', y_out, -s, a, b, z, zc, holes(W), ROOM, z)
    wins(K, 'x', y_out, -s, W)
    face(K, 'x', y_in, s, a, b, z, zc, [(x - DW / 2, x + DW / 2, z, z + DTOP) for x in ds], ROOM, z)
    for x in ds:                                                            # the wall's thickness at the doors
        reveal(K, 'x', y_in, -s, x - DW / 2, x + DW / 2, z, z + DTOP, WT_, 'white', sill='terrazzo')
    ew = [w for w in KP.west(k)] if b > 102 else ([w for w in KP.notch_w(k)] if s > 0 and b > 96 else [])
    face(K, 'y', a, 1, min(y_in, y_out), max(y_in, y_out), z, zc, [], ROOM, z)
    face(K, 'y', b, -1, min(y_in, y_out), max(y_in, y_out), z, zc, holes(ew), ROOM, z)
    if ew:
        wins(K, 'y', b, -1, ew)
    floor(K, floor_, a, y_in, b, y_out, z)
    floor(K, 'cgrid', a, y_in, b, y_out, zc, False)
    nx = max(2, round((b - a) / 2.9))
    for i in range(nx):
        for y in (y_in + (y_out - y_in) * .27, y_in + (y_out - y_in) * .75):
            lamp(K, a + (b - a) * (i + .5) / nx, y, zc, 1.18, .28, 24, sunk=True)
    for w in W:                                                             # radiators under the windows
        radiator(K, 'x', y_out, -s, w[0] - .8, w[0] + .8, z + .12, .60)
    return z, zc, y_in, y_out, W


def curtains(K, s, y_out, W, z0, z1, key='teal'):
    for t, r, _, _ in W:
        for a, b in ((t - r - .28, t - r + .20), (t + r - .20, t + r + .28)):
            curtain(K, 'x', y_out, -s, a, b, z0, z1, key, .035)
        p = P3('x', y_out - s * .10, t - r - .3, z1 + .02)
        K.bars.cyl(p, p + Vector((2 * r + .6, 0, 0)), .014, mat=K.pi('inox'), seg=6)


def board(K, c, side, y0, y1, z, zc, blue=True):
    """The front wall (axis y): a white board of four panels in a brown frame, clock, two speakers, a blue sheet (chem_lab.jpg)."""
    ym = (y0 + y1) / 2 + .0
    w, h, zb = 3.9, 1.22, z + .92
    B = lambda a, b, q0, q1, h0, h1, kk: fbox(K, K.fix, 'y', c, side, ym + a, ym + b, q0, q1, h0, h1, kk)       # noqa: E731
    B(-w / 2, w / 2, .0, .03, zb, zb + h, 'boardframe')
    for a, b, h0, h1 in ((-w / 2 - .05, w / 2 + .05, zb - .06, zb), (-w / 2 - .05, w / 2 + .05, zb + h, zb + h + .05), (-w / 2 - .05, -w / 2, zb, zb + h), (w / 2, w / 2 + .05, zb, zb + h)):
        B(a, b, .0, .085, h0, h1, 'boardframe')
    p = w / 4
    for i in range(4):
        q = .045 if i in (1, 2) else .036
        B(-w / 2 + i * p + .012, -w / 2 + (i + 1) * p - .012, .03, q, zb + .012, zb + h - .012, 'boardwhite')
    B(-.03, .03, .045, .060, zb, zb + h, 'silver')
    K.fix.cyl(P3('y', c + side * .004, ym, zc - .42), P3('y', c + side * .04, ym, zc - .42), .17, mat=K.pi('blk'), seg=24)
    TI.pic(K, 'tin_clock', 'y', c + side * .043, side, ym, .15, zc - .57, zc - .27)
    for s in (-1, 1):
        B(s * 2.28 - .09, s * 2.28 + .09, .02, .20, zc - .75, zc - .42, 'blk')
    if blue:
        sign(K, 'sheet', 'y', c + side * .004, side, ym + side * -2.42 if abs(y1 - y0) > 5.4 else ym, z + 1.72, .42)
    # teacher's bench on a low step
    return ym


def platform(K, x0, x1, y0, y1, z, h=.15):
    mb, mi = K.put('tile')
    hbox(K.walls, x0, y0, z, x1, y1, z + h - .002, K.pi('dado'))
    rect_h(mb, x0, y0, x1, y1, z + h, True, mi)


def gooseneck(mb, x, y, z, a, H=.55, r=.017, mi=0):
    """Tall grey tap: a post and a wide bow (chem_lab.jpg)."""
    c, s = math.cos(a), math.sin(a)
    pts = [(x, y, z), (x, y, z + H * .62)]
    R = .085
    for i in range(1, 7):
        t = math.pi * i / 6
        q = R - R * math.cos(t)
        pts.append((x + c * q, y + s * q, z + H * .62 + R * math.sin(t) * 1.5))
    pts.append((pts[-1][0], pts[-1][1], z + H * .50))
    tube(mb, pts, r, mi, 7)
    mb.cyl((x, y, z), (x, y, z + .03), r * 2.1, mat=mi, seg=10)
    mb.box(x - .045, y - .010, z + .10, x + .045, y + .010, z + .125, mi)


def lab_bench(K, L=2.3, W=1.05, sink=True):
    """Student bench: blue-white top with a black trough and tap in its middle."""
    def fn(mb):
        t, b, bl = K.pi('bench_top'), K.pi('bench_body'), K.pi('bench_blue')
        h = .78
        mb.box(-L / 2, -W / 2, h - .032, L / 2, W / 2, h, t)
        mb.box(-L / 2 - .003, -W / 2 - .003, h - .028, L / 2 + .003, W / 2 + .003, h - .010, bl)
        for s in (-1, 1):
            x = s * (L / 2 - .16)
            mb.box(x - .13, -.24, 0, x + .13, .24, h - .032, b)
            mb.box(x - .135, -.245, .56, x + .135, .245, .60, bl)
        mb.box(-L / 2 + .29, -.10, .10, L / 2 - .29, .10, h - .032, b)
        if sink:
            mb.box(-.27, -.20, h, .27, .20, h + .006, K.pi('sink'))
            mb.box(-.23, -.16, h + .0062, .23, .16, h + .0068, K.pi('blk'))
            for s in (-1, 1):
                gooseneck(mb, s * .20, 0, h + .006, 0 if s < 0 else math.pi, .50, .015, K.pi('tap'))
        for s in (-1, 1):                                                   # sockets
            mb.box(s * .62 - .10, -.05, h, s * .62 + .10, .05, h + .10, K.pi('silver'))
    return tpl(K, f'bench_{L}_{W}_{sink}', fn)


def lab_stool(K):
    def fn(mb):
        mb.box(-.17, -.13, .43, .17, .13, .455, K.pi('stoolblue'))
        for x in (-.14, .14):
            for y in (-.10, .10):
                mb.box(x - .013, y - .013, 0, x + .013, y + .013, .43, K.pi('tube'))
        for y in (-.10, .10):
            mb.box(-.127, y - .009, .14, .127, y + .009, .16, K.pi('tube'))
    return tpl(K, 'lab_stool', fn)


def study_chair(K):
    """Blue plastic seat and back on grey tube."""
    def fn(mb):
        b, t = K.pi('stoolblue'), K.pi('tap')
        mb.box(-.20, -.19, .425, .20, .19, .445, b)
        mb.box(-.19, .185, .60, .19, .205, .84, b)
        for x in (-.17, .17):
            tube(mb, [(x, -.17, 0), (x, -.15, .425)], .011, t, 6)
            tube(mb, [(x, .22, 0), (x, .17, .42), (x, .20, .82)], .011, t, 6)
    return tpl(K, 'study_chair', fn)


def clutter(K, x, y, z, w, d, n=5, sink=False):
    """What lies on a bench: stacks of books, an open book, bottles."""
    f = K.furn
    for i in range(n):
        px, py = x + rng.uniform(-w, w), y + rng.uniform(-d, d)
        a = rng.uniform(-.5, .5)
        r = rng.random()
        if sink and abs(px - x) < .36 and abs(py - y) < .42:                 # not into the trough
            py = y + (.46 if py > y else -.46) + (py - y) * .4
        if r < .55:
            h = 0
            for j in range(rng.choice((2, 3, 4, 6))):
                t = rng.uniform(.010, .028)
                lbox(f, (px, py, z + h), a + rng.uniform(-.12, .12), (-.092, -.13, 0), (.092, .13, t), K.pi(rng.choice(RK.BOOKS)))
                h += t + .0006
        elif r < .8:
            for s in (-1, 1):
                lbox(f, (px, py, z), a, (min(0, s * .18), -.125, .001), (max(0, s * .18), .125, .009 + .003 * (s > 0)), K.pi('paper'))
        else:
            k = K.pi(rng.choice(('green', 'milk', 'blue', 'coffee_red', 'jar_dark' if 'jar_dark' in K.idx else 'blk')))
            f.cyl((px, py, z), (px, py, z + .15), .031, mat=k, seg=10)
            f.cyl((px, py, z + .15), (px, py, z + .20), .031, mat=k, seg=10, r2=.013)
            f.cyl((px, py, z + .20), (px, py, z + .22), .015, mat=K.pi('white'), seg=8)


def extractors(K, x0, x1, y, zc):
    """Extraction arms on a rail under the ceiling (chem_lab.jpg): grey profile with a blue stripe, jointed arms folded up, small hoods."""
    f = K.fix
    zz = zc - .34
    f.box(x0, y - .07, zz, x1, y + .07, zz + .13, K.pi('arm'))
    for s in (-1, 1):
        f.box(x0 + .01, y + s * .072 - .003, zz + .035, x1 - .01, y + s * .072 + .003, zz + .085, K.pi('rail_blue'))
    n = max(2, round((x1 - x0) / 1.5))
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        f.cyl((x if 0 < i < n else x + (.05 if i == 0 else -.05), y, zz + .13), (x if 0 < i < n else x + (.05 if i == 0 else -.05), y, zc), .016, mat=K.pi('tap'), seg=6)
    m = max(2, round((x1 - x0) / 1.1))
    a_, d_ = K.pi('arm'), K.pi('arm_d')
    for i in range(m):
        x = x0 + (x1 - x0) * (i + .5) / m
        for s in (-1, 1):
            b = s * math.pi / 2 + rng.uniform(-.5, .5)
            u = Vector((math.cos(b), math.sin(b), 0))
            p0 = Vector((x + s * .12, y, zz))
            p1 = p0 + Vector((0, 0, -.10))
            p2 = p1 + u * .52 + Z * rng.uniform(.02, .16)
            p3 = p2 - u * rng.uniform(.20, .38) + Vector((-u.y, u.x, 0)) * rng.uniform(-.25, .25) - Z * rng.uniform(.10, .22)
            p4 = p3 + (p3 - p2).normalized() * .05 - Z * .10
            f.cyl(p0, p1, .045, mat=d_, seg=10)
            f.cyl(p1, p2, .030, mat=a_, seg=10)
            f.cyl(p2, p3, .030, mat=a_, seg=10)
            for p in (p1, p2, p3):
                f.sphere(p, .043, mat=d_, seg=8)
            f.cyl(p3, p4, .022, mat=a_, seg=8)
            f.cyl(p4, p4 - Z * .09, .030, mat=a_, seg=12, r2=.12)


def lab(K, k, s, a, b, ds, kind):
    """A laboratory: board at the west end for the south rooms, at the east end for the north ones (windows on the left of whoever faces it)."""
    z, zc, y_in, y_out, W = shell(K, k, s, a, b, ds)
    curtains(K, s, y_out, W, z + .75, zc - .10)
    d = 1 if s > 0 else -1                                                   # the board is at the end the students look to
    xb = b if d > 0 else a
    y0, y1 = min(y_in, y_out), max(y_in, y_out)
    ym = board(K, xb, -d, y0, y1, z, zc)
    px = sorted((xb - d * .02, xb - d * 1.95))
    platform(K, px[0], px[1], y0 + 1.25 if s > 0 else y0 + .55, y1 - .55 if s > 0 else y1 - 1.25, z)
    zt = z + .15
    stamp(K.furn, lab_bench(K, 2.2, .72), (xb - d * 1.35, ym, zt), math.pi / 2)
    clutter(K, xb - d * 1.35, ym, zt + .79, .12, .85, 3)
    L = b - a
    rows = int((L - 3.6) // 1.62)
    x_first = xb - d * 3.15
    for i in range(rows):
        x = x_first - d * i * 1.62
        for yy in (y0 + 1.62, y1 - 1.62):
            stamp(K.furn, lab_bench(K, 2.25, 1.02, kind in ('chem', 'bio')), (x, yy, z), math.pi / 2)
            clutter(K, x, yy, z + .782, .34, .95, 5 if kind == 'chem' else 2, kind in ('chem', 'bio'))
            if kind == 'phys':
                circuit(K, x, yy, z + .78)
            if kind == 'bio':
                for q in (-.62, .62):
                    microscope(K, x + rng.uniform(-.06, .06), yy + q, z + .78, d)
            for q in (-.72, 0, .72):
                for e in (-1, 1):
                    cx = x - d * e * .74
                    if e < 0 and i == 0 and kind == 'chem' and rng.random() < .5:
                        continue
                    f_ = (0 if d * e > 0 else math.pi)
                    stamp(K.furn, lab_stool(K) if kind != 'chem' else study_chair(K), (cx + rng.uniform(-.05, .05), yy + q + rng.uniform(-.05, .05), z),
                          (f_ + math.pi / 2) + rng.uniform(-.15, .15))
                    seat(K, cx, yy + q, z, f_)
    if kind == 'chem':
        xx = sorted((x_first + d * .5, x_first - d * ((rows - 1) * 1.62 + .5)))
        for yy in (y0 + 1.62, y1 - 1.62):
            extractors(K, xx[0], xx[1], yy, zc)
    # cupboards along the rear wall
    xr = a if d > 0 else b
    cupboards(K, 'y', xr, d, y0 + 1.25 if s > 0 else y0 + .5, y1 - .5 if s > 0 else y1 - 1.25, z, kind)


def cupboards(K, axis, c, side, t0, t1, z, kind):
    """Steel cupboards with glazed upper doors, bottles or books behind them."""
    n = max(1, int((t1 - t0) / .92))
    u = (t1 - t0) / n
    mb = K.furn
    D, H = .42, 1.90

    def B(a, b, q0, q1, z0, z1, k):
        p, q = sorted((c + side * q0, c + side * q1))
        (hbox(mb, a, p, z0, b, q, z1, K.pi(k)) if axis == 'x' else hbox(mb, p, a, z0, q, b, z1, K.pi(k)))
    for i in range(n):
        a, b = t0 + i * u + .004, t0 + (i + 1) * u - .004
        m = (a + b) / 2
        B(a, b, .0, .015, z, z + H, 'bench_body')
        B(a, a + .02, .015, D, z, z + H, 'bench_body')
        B(b - .02, b, .015, D, z, z + H, 'bench_body')
        B(a + .02, b - .02, .015, D, z + H - .02, z + H, 'bench_body')
        B(a + .02, b - .02, .015, D - .03, z + .05, z + .82, 'bench_body')
        for p, q in ((a + .022, m - .002), (m + .002, b - .022)):
            B(p, q, D - .03, D - .008, z + .06, z + .80, 'milk')
            for r in ((p, p + .04, z + .85, z + H - .03), (q - .04, q, z + .85, z + H - .03), (p + .04, q - .04, z + .85, z + .89), (p + .04, q - .04, z + H - .07, z + H - .03)):
                B(r[0], r[1], D - .03, D - .008, r[2], r[3], 'milk')
            quad(mb, [P3(axis, c + side * (D - .02), t, zz) for t, zz in ((p + .04, z + .89), (q - .04, z + .89), (q - .04, z + H - .07), (p + .04, z + H - .07))], nrm(axis, side), K.pi('clear'))
        for j in range(3):
            zz = z + .82 + j * .35
            if j:
                B(a + .02, b - .02, .015, D - .05, zz - .015, zz, 'bench_body')
            if kind in ('chem', 'bio'):
                for q in range(6):
                    t = a + .09 + (b - a - .18) * q / 5
                    p = P3(axis, c + side * rng.uniform(.14, .30), t, zz)
                    kk = K.pi(rng.choice(('jar', 'milk', 'green', 'blue', 'cream', 'cake2')))
                    h = rng.uniform(.11, .20)
                    mb.cyl(p, p + Z * h, .034, mat=kk, seg=9)
                    mb.cyl(p + Z * h, p + Z * (h + .035), .018, mat=K.pi('blk'), seg=7)
            else:
                books(K, mb, axis, c + side * .015, side, a + .03, b - .03, zz, .28, D - .10, rng.uniform(.6, .97), big=True)


def microscope(K, x, y, z, d):
    def fn(mb):
        w, b = K.pi('milk'), K.pi('blk')
        mb.box(-.075, -.10, 0, .075, .10, .035, w)
        mb.box(-.03, .045, .035, .03, .09, .27, w)
        mb.box(-.06, -.075, .125, .06, .05, .14, b)
        mb.box(-.028, -.055, .25, .028, .09, .29, w)
        mb.cyl((0, -.02, .25), (0, -.02, .165), .020, mat=b, seg=8, r2=.010)
        mb.cyl((0, .01, .285), (0, .085, .375), .020, mat=b, seg=8)
        for s in (-1, 1):
            mb.cyl((s * .03, .07, .10), (s * .055, .07, .10), .022, mat=b, seg=10)
    stamp(K.furn, tpl(K, 'microscope', fn), (x, y, z), (math.pi / 2 if d > 0 else -math.pi / 2) + math.pi + rng.uniform(-.2, .2))


def circuit(K, x, y, z):
    """Power supply, a meter and a slide rheostat (physics bench; GUESS)."""
    f = K.furn
    for q in (-.60, .60):
        o = (x + rng.uniform(-.05, .05), y + q, z)
        a = rng.uniform(-.2, .2)
        lbox(f, o, a, (-.13, -.10, 0), (.13, .10, .16), K.pi('milk'))
        lbox(f, o, a, (.131, -.07, .05), (.134, .07, .13), K.pi('console'))
        o2 = (o[0], o[1] + (.27 if q < 0 else -.27), z)
        lbox(f, o2, a, (-.06, -.055, 0), (.06, .055, .13), K.pi('blk'))
        lbox(f, o2, a, (-.045, -.057, .06), (.045, -.055, .12), K.pi('paper'))
        lbox(f, o2, a, (.10, -.13, .015), (.15, .13, .065), K.pi('cake2'))
        lbox(f, o2, a, (.09, -.15, 0), (.16, -.13, .085), K.pi('blk'))
        lbox(f, o2, a, (.09, .13, 0), (.16, .15, .085), K.pi('blk'))


def computers(K, k, s, a, b, ds):
    z, zc, y_in, y_out, W = shell(K, k, s, a, b, ds)
    curtains(K, s, y_out, W, z + .75, zc - .10)
    d = 1 if s > 0 else -1
    xb = b if d > 0 else a
    y0, y1 = min(y_in, y_out), max(y_in, y_out)
    ym = board(K, xb, -d, y0, y1, z, zc, False)
    f = K.furn
    rows = int((b - a - 3.0) // 1.35)
    ang = math.pi / 2 if d > 0 else -math.pi / 2                            # model: sits at -y looking +y
    M = lambda x, y: (x, y, z)                                             # noqa: E731

    def desk(mb):
        L = 2.1
        mb.box(-L / 2, -.35, .72, L / 2, .35, .75, K.pi('bench_top'))
        for x in (-L / 2, -.015, L / 2 - .03):
            mb.box(x, -.33, 0, x + .03, .33, .72, K.pi('bench_body'))
        mb.box(-L / 2 + .03, .29, .25, -.015, .31, .72, K.pi('bench_body'))
        mb.box(.015, .29, .25, L / 2 - .03, .31, .72, K.pi('bench_body'))
        for x in (-.52, .52):
            mb.box(x - .11, .06, .75, x + .11, .22, .762, K.pi('blk'))
            mb.box(x - .02, .16, .762, x + .02, .18, .95, K.pi('blk'))
            mb.box(x - .26, .12, .86, x + .26, .155, 1.18, K.pi('blk'))
            mb.box(x - .245, .117, .875, x + .245, .1195, 1.165, K.pi('screen_on'))
            mb.box(x - .21, -.17, .75, x + .21, -.04, .768, K.pi('blk'))
            mb.box(x + .27, -.14, .75, x + .33, -.05, .775, K.pi('blk'))
            mb.box(x - .10, -.05, .10, x + .08, .28, .50, K.pi('console'))
    T = tpl(K, 'pcdesk', desk)
    for i in range(rows):
        x = xb - d * (3.0 + i * 1.35)
        for yy in (y0 + 1.55, y1 - 1.55):
            stamp(f, T, M(x, yy), -ang)
            for q in (-.52, .52):
                cx = x - d * .55
                fc = 0 if d > 0 else math.pi
                stamp(f, study_chair(K), (cx + rng.uniform(-.05, .05), yy + q, z), fc + math.pi / 2 + rng.uniform(-.2, .2))
                seat(K, cx, yy + q, z, fc)
    stamp(f, T, (xb - d * 1.35, ym, z), ang)
    stamp(f, study_chair(K), (xb - d * .78, ym + .5, z), (math.pi if d > 0 else 0) + math.pi / 2)


def office(K, k, s, a, b, ds):
    """Teachers' room (GUESS): desks in pairs, bookcases, plants."""
    z, zc, y_in, y_out, W = shell(K, k, s, a, b, ds, 'tile')
    curtains(K, s, y_out, W, z + .75, zc - .10)
    y0, y1 = min(y_in, y_out), max(y_in, y_out)
    ym = (y0 + y1) / 2
    n = int((b - a - 2.2) // 2.0)
    f = K.furn
    for i in range(n):
        x = a + 1.6 + i * 2.0
        for sg in (-1, 1):
            yy = ym + s * .55 + sg * .40
            f.box(x - .70, yy - .37, z + .72, x + .70, yy + .37, z + .75, K.pi('boardframe'))
            for e in (-1, 1):
                f.box(x + e * .68 - .018, yy - .35, z, x + e * .68 + .018, yy + .35, z + .72, K.pi('boardframe'))
            f.box(x + .28, yy - .33, z + .15, x + .66, yy + .33, z + .72, K.pi('boardframe'))
            clutter(K, x, yy + sg * .02, z + .751, .5, .22, 4)
            fc = -sg * math.pi / 2
            stamp(f, study_chair(K), (x - .1, yy + sg * .62, z), fc + math.pi / 2 + rng.uniform(-.3, .3))
            seat(K, x - .1, yy + sg * .62, z, fc)
        f.box(x - .70, ym + s * .55 - .012, z + .75, x + .70, ym + s * .55 + .012, z + 1.12, K.pi('bench_blue'))
    cupboards(K, 'y', a, 1, y0 + 1.2 if s > 0 else y0 + .5, y1 - .5 if s > 0 else y1 - 1.2, z, 'books')
    small_plant(K, b - .5, y_out - s * .45, z, .24)


def storey(K, k):
    N, S = KP.NORTH, KP.SOUTH
    h = WT_ / 2
    f_n = [(x0 + h, (x1 - h) if x1 else XI1) for x0, x1 in N]
    f_n[0] = (N[0][0] + .10, f_n[0][1])
    f_s = [((x0 + h) if x0 else XI0, (x1 - h) if x1 else XNI) for x0, x1 in S]
    plan = {
        0: {'n': ['phys', None, 'office', 'bio', None, None], 's': ['bio', 'phys', None, 'office', '-']},
        1: {'n': ['chem', None, None, 'chem', None, 'office'], 's': ['chem', 'chem', None, 'chem', None]},
        2: {'n': ['bio', None, 'office', 'phys', None, None], 's': ['phys', 'bio', None, 'bio', 'office']},
        3: {'n': ['pc', None, None, 'pc', None, 'office'], 's': ['pc', 'pc', None, 'office', None]},
    }[k]
    rooms = []
    for s, sp, kinds in ((-1, f_n, plan['n']), (1, f_s, plan['s'])):
        for (a, b), kind in zip(sp, kinds):
            if kind == '-':
                continue
            if s > 0 and k == 0 and a < KP.HALL_X0 < b + 2.4:                 # beside the entrance hall
                b = KP.HALL_X0 - WT_
            if s < 0 and (b > 97 or k == 0 and a > 88):                        # (no door behind the mirror; none at the stairs)
                ds = []
            elif kind in ('chem', 'phys', 'bio', 'pc'):
                e = .85
                ds = [b - e if s > 0 else a + e, a + e if s > 0 else b - e]
            else:
                ds = [(a + b) / 2]
            rooms.append((s, a, b, kind, ds, kind is not None))
    corridor(K, k, [r for r in rooms if r[4]])
    for s, a, b, kind, ds, on in rooms:
        if kind in ('chem', 'phys', 'bio'):
            lab(K, k, s, a, b, ds, kind)
        elif kind == 'pc':
            computers(K, k, s, a, b, ds)
        elif kind == 'office' and ds:
            office(K, k, s, a, b, ds)
    # shut rooms: only the wall round their windows is missing, dark behind the panes
    for s, a, b, kind, ds, on in rooms:
        if kind is None or not ds:
            y = YI0 if s < 0 else YI1
            quad(K.walls, [(a, y - s * .02, ZF[k]), (b, y - s * .02, ZF[k]), (b, y - s * .02, ZC[k]), (a, y - s * .02, ZC[k])], (0, s, 0), K.pi('dado'))
    if k >= 2:                                                              # the west room's end windows
        quad(K.walls, [(XI1 - .02, YI0, ZF[k]), (XI1 - .02, CY0 - WT_, ZF[k]), (XI1 - .02, CY0 - WT_, ZC[k]), (XI1 - .02, YI0, ZC[k])], (1, 0, 0), K.pi('dado'))


# ------------------------------------------------------------------ entrance hall
def entrance(K):
    z, zc = ZF[0], ZC[0]
    x0, x1, y0, y1 = KP.HALL_X0, XNI, CY0, YI1
    dh = [(x - 1.0, x + 1.0, z, z + 3.10) for x in KP.DOORS]
    face(K, 'x', y1, -1, x0, x1, z, zc, dh, TILES, z)
    for h in dh:
        reveal(K, 'x', y1, 1, *h, TW, 'walltile', sill='marble')
        K.light(((h[0] + h[1]) / 2, y1 - .05, z + 1.5), 1.9, 2.9, 38, rot=(-math.pi / 2, 0, 0))
    nd = (KP.NOTCH_DOOR[0], KP.NOTCH_DOOR[1], z, z + KP.NOTCH_DOOR[2])
    face(K, 'y', x1, -1, YNI, y1, z, zc, [nd], TILES, z)                     # the west wall: large grey tiles, the dark glass door at its south end
    reveal(K, 'y', x1, 1, *nd, TW, 'walltile', sill='marble')
    K.light((x1 - .05, (nd[0] + nd[1]) / 2, z + 1.35), 2.6, 1.3, 26, rot=(0, math.pi / 2, 0))
    # the opening to the corridor in the east wall
    ch = (CY0 + .0, CY1, z, z + 2.70)
    face(K, 'y', x0, 1, y0, y1, z, zc, [ch], WALL, z)
    face(K, 'y', x0 - WT_, -1, CY0, CY1, z + 2.70, zc, [], [(0, 99, 'white')], z)
    rect_h(K.walls, x0 - WT_, CY0, x0, CY1, z + 2.70, False, K.pi('white'))
    face(K, 'x', CY0, 1, x0 - WT_, x0, z, z + 2.70, [], WALL, z)
    face(K, 'x', CY1, -1, x0 - WT_, x0, z, z + 2.70, [], WALL, z)
    # floor and ceiling run on to the stairs
    floor(K, 'marble', x0, y0, x1, y1, z)
    floor(K, 'marble', x1, y0, XI1, YNI, z)
    floor(K, 'cgrid', x0, y0, x1, y1, zc, False)
    floor(K, 'cgrid', x1, y0, 96.90, YNI, zc, False)
    quad(K.walls, [(96.90, CY0, zc), (96.90, YNI, zc), (96.90, YNI, ZF[1] - .15), (96.90, CY0, ZF[1] - .15)], (1, 0, 0), K.pi('white'))
    # the tiled pier before the stairs, the red fire pipe on it
    px0, px1, py0, py1 = x1 - .42, 97.00, 7.95, YNI
    for axis, c, s, a, b in (('x', py0, -1, px0, px1), ('y', px0, -1, py0, py1 + .30), ('y', px1, 1, py0, py1), ('x', py1 + .30, 1, px0, x1)):
        face(K, axis, c, s, a, b, z, zc, [], TILES, z)
    f, r = K.fix, K.pi('pipe_red')
    q = (px0 - .10, py1 + .12)
    f.cyl((*q, z), (*q, zc), .055, mat=r, seg=14)
    for h in (.50, 1.05, 2.4):
        f.cyl((*q, z + h), (*q, z + h + .07), .075, mat=r, seg=14)
    f.cyl((q[0], q[1], z + .56), (q[0] + .0, q[1] + .34, z + .56), .03, mat=r, seg=10)
    # west wall: standing board, poster, plan, radiator (entrance_hall.jpg)
    sign(K, 'poster', 'y', x1 - .006, -1, 10.62, z + 1.62, .95)
    radiator(K, 'y', x1, -1, 9.15, 10.85, z + .10, .80, 'radiator', .13, .065)
    sign(K, 'escape', 'y', x1 - .006, -1, 9.72, z + 1.62, .62)
    # grey standing board beside the glass door
    lbox(K.furn, (x1 - .62, 11.30, z), .22, (-.03, -.42, .05), (.03, .42, 1.92), K.pi('boardgrey'))
    for e in (-.36, .36):
        lbox(K.furn, (x1 - .62, 11.30, z), .22, (-.20, e - .02, 0), (.20, e + .02, .05), K.pi('boardgrey'))
    # the mirror on its carved stand, straight ahead of the middle door
    mirror(K, 91.1, y0 + .42, z)
    radiator(K, 'x', y0, 1, 93.7, 95.3, z + .10, .72, 'boardgrey', .11, .062)
    radiator(K, 'x', y0, 1, 89.2, 90.3, z + .10, .72, 'boardgrey', .11, .062)
    # two benches of the guard's table and notice frames on the east wall
    f = K.furn
    f.box(x0 + .45, 9.3, z + .72, x0 + 1.15, 10.7, z + .76, K.pi('boardframe'))
    f.box(x0 + .50, 9.35, z, x0 + 1.10, 9.40, z + .72, K.pi('boardframe'))
    f.box(x0 + .50, 10.60, z, x0 + 1.10, 10.65, z + .72, K.pi('boardframe'))
    f.box(x0 + 1.06, 9.40, z + .25, x0 + 1.08, 10.60, z + .72, K.pi('boardframe'))
    stamp(f, study_chair(K), (x0 + .32, 10.0, z), math.pi / 2)
    seat(K, x0 + .32, 10.0, z, 0.0)
    clutter(K, x0 + .8, 9.9, z + .761, .18, .45, 3)
    for i, y in enumerate((8.3, 11.6)):
        framed(K, 'scroll', 'y', x0, 1, y, z + 1.62, .42, 'black', .028, .024)
    # lamps
    for x in (88.6, 91.4, 94.2):
        for y in (6.2, 10.9):
            lamp(K, x, y, zc, .58, .58, 44, sunk=True)
    for x, y in ((90.0, 8.6), (93.0, 8.6)):
        f = K.fix
        f.cyl((x, y, zc - .055), (x, y, zc), .10, mat=K.pi('lamp_body'), seg=20)
    TI.exit_sign(K, 95.3, 7.2, zc, 'x')
    K.light((99.2, 6.3, z + 2.6), .5, 2.2, 20)


def mirror(K, x, y, z):
    """正衣镜: dark red carved frame on two feet (its glass is a pale plane: the web draws no reflection in it). Faces the door (+y)."""
    f, w = K.furn, K.pi('woodred')
    W, H = .98, 1.95
    for s in (-1, 1):
        f.box(x + s * W / 2 - .04, y - .035, z + .06, x + s * W / 2 + .04, y + .035, z + H, w)
        f.box(x + s * W / 2 - .045, y - .30, z, x + s * W / 2 + .045, y + .30, z + .07, w)
        for e in (-1, 1):
            f.bar((x + s * W / 2, y + e * .25, z + .07), (x + s * W / 2, y + e * .04, z + .42), .05, .035, w)
            f.sphere((x + s * W / 2, y + e * .29, z + .06), .05, mat=w, seg=8)
        f.sphere((x + s * W / 2, y, z + H + .03), .05, mat=w, seg=10)
    f.box(x - W / 2 + .04, y - .03, z + .30, x + W / 2 - .04, y + .03, z + .40, w)
    f.box(x - W / 2 + .04, y - .03, z + H - .13, x + W / 2 - .04, y + .03, z + H - .03, w)
    f.box(x - .28, y - .025, z + H - .03, x + .28, y + .025, z + H + .07, w)
    f.box(x - W / 2 + .04, y - .012, z + .40, x + W / 2 - .04, y + .004, z + H - .13, K.pi('woodred'))
    quad(f, [(x - W / 2 + .05, y + .006, z + .41), (x + W / 2 - .05, y + .006, z + .41), (x + W / 2 - .05, y + .006, z + H - .14), (x - W / 2 + .05, y + .006, z + H - .14)], (0, 1, 0), K.pi('mirror'))


# ------------------------------------------------------------------ 小会议厅
def theatre_seat(K):
    """Folding seat with a white cover over its back and wooden armrests; the sitter looks to -y."""
    def fn(mb):
        c, b, w, t = K.pi('seatcover'), K.pi('seatblue'), K.pi('armwood'), K.pi('blk')
        prof = [(.14, .40, .235, .10), (.185, .66, .24, .085), (.225, .86, .235, .075), (.245, .97, .20, .06), (.250, 1.01, .13, .04)]
        for (y0, z0, w0, d0), (y1, z1, w1, d1) in zip(prof, prof[1:]):
            V = [mb.bm.verts.new(p) for p in ((-w0, y0, z0), (w0, y0, z0), (w1, y1, z1), (-w1, y1, z1), (-w0, y0 + d0, z0), (w0, y0 + d0, z0), (w1, y1 + d1, z1), (-w1, y1 + d1, z1))]
            for q in ((0, 1, 2, 3), (5, 4, 7, 6), (1, 5, 6, 2), (4, 0, 3, 7)):
                g = mb.bm.faces.new([V[i] for i in q])
                g.material_index, g.smooth = c, False
        a, z1, w1, d1 = prof[-1]
        mb.box(-w1, a, z1 - .001, w1, a + d1, z1 + .004, c)
        mb.box(-.235, -.24, .36, .235, .14, .45, b)
        mb.box(-.235, .145, .22, .235, .20, .40, b)
        for s in (-1, 1):
            mb.box(s * .27 - .025, -.20, .0, s * .27 + .025, .22, .60, t)
            mb.box(s * .27 - .034, -.25, .60, s * .27 + .034, .20, .635, w)
    return tpl(K, 'theatre', fn)


def meeting(K):
    x0, y0, x1, y1 = KP.MI
    zr, zf, zs, zc = KP.M_REAR, KP.M_FRONT, KP.M_STAGE, KP.M_ZC
    # floors: rear aisle, the rows' steps, the flat front, the stage
    lv = [(KP.M_Y, y1, zr)] + [(KP.M_Y - (i + 1) * KP.M_DEEP, KP.M_Y - i * KP.M_DEEP, zr - i * KP.M_DROP) for i in range(KP.M_ROWS)]
    yf = lv[-1][0]
    lv[-1] = (KP.M_STAGE_Y, lv[-1][1], lv[-1][2])
    lv[1:2] = [lv[1]]
    seen = None
    for a, b, z in lv:
        floor(K, 'tile', x0, a, x1, b, z)
        if seen is not None and seen - z > .001:
            quad(K.walls, [(x0, b, z), (x1, b, z), (x1, b, seen), (x0, b, seen)], (0, -1, 0), K.pi('carpet'))
            hbox(K.walls, x0 + .7 + 2.9, b + .012, seen - .002, x0 + 4.75, b + .045, seen + .004, K.pi('brass'))
            hbox(K.walls, x1 - 4.75, b + .012, seen - .002, x1 - 3.6, b + .045, seen + .004, K.pi('brass'))
        seen = z
    rect_h(K.walls, x0, y0, x1, KP.M_STAGE_Y, zs, True, K.pi('stage'))
    quad(K.walls, [(x0, KP.M_STAGE_Y, zf), (x1, KP.M_STAGE_Y, zf), (x1, KP.M_STAGE_Y, zs), (x0, KP.M_STAGE_Y, zs)], (0, 1, 0), K.pi('panel_d'))
    fbox(K, K.walls, 'x', KP.M_STAGE_Y, 1, x0, x1, .0, .03, zs - .04, zs + .001, 'stage')
    for xa in (x0 + 1.05, x1 - 2.25):                                         # steps up to it
        for i in range(2):
            hbox(K.walls, xa, KP.M_STAGE_Y, zf, xa + 1.2, KP.M_STAGE_Y + .60 - i * .30, zf + (zs - zf) * (i + 1) / 3, K.pi('stage'))
    # walls
    SIDE = [(0, .12, 'skirt'), (.12, 1.05, 'panel_d'), (1.05, 99, 'panel')]
    W = [(y, .85, *KP.M_WZ) for y in KP.M_WIN]
    zones = [(y0, KP.M_STAGE_Y, zs)] + [(a, b, z) for a, b, z in lv]
    d0, d1, dh = KP.M_DOOR
    for a, b, z in zones:
        face(K, 'y', x1, -1, a, b, z, zc, holes(W), [(0, .12, 'skirt'), (.12, 99, 'white')], z)
        ex = [(d0, d1, zr, zr + dh)]
        face(K, 'y', x0, 1, a, b, z, zc, ex, [(0, .12, 'skirt'), (.12, 1.05, 'panel_d'), (1.05, 99, 'white')], z)
    reveal(K, 'y', x0, -1, d0, d1, zr, zr + dh, .15, 'white', sill='tile')
    K.light((x0 + .05, (d0 + d1) / 2, zr + 1.2), 2.2, 1.4, 30, rot=(0, -math.pi / 2, 0))
    wins(K, 'y', x1, -1, W)
    face(K, 'x', y1, -1, x0, x1, zr, zc, [], [(0, .12, 'skirt'), (.12, 1.05, 'panel_d'), (1.05, 99, 'white')], zr)
    face(K, 'x', y0, 1, x0, x1, zs, zc, [], [(0, .12, 'skirt'), (.12, 99, 'panel')], zs)
    # front wall: panel joints, the big screen in its frame
    xc = (x0 + x1) / 2
    for i in range(1, 8):
        x = x0 + (x1 - x0) * i / 8
        fbox(K, K.fix, 'x', y0, 1, x - .008, x + .008, 0, .004, zs + .13, zc - .01, 'panel_d')
    for h in (1.25, 2.55, 3.85):
        fbox(K, K.fix, 'x', y0, 1, x0 + .01, x1 - .01, 0, .003, zs + h, zs + h + .014, 'panel_d')
    sw, sh, sb = 7.4, 3.6, zs + .78
    fbox(K, K.fix, 'x', y0, 1, xc - sw / 2 - .09, xc + sw / 2 + .09, .006, .10, sb - .09, sb + sh + .09, 'blk')
    TI.screen_quad(K, 'led_kjg', 'kjg_led', 1.6, 'x', y0 + .103, 1, xc, sw / 2, sb, sb + sh)
    K.light((xc, y0 + .35, sb + sh / 2), sw, sh, 70, rot=(math.pi / 2, 0, 0))
    f = K.furn
    for s in (-1, 1):                                                       # hung and standing loudspeakers
        x = xc + s * 5.35
        K.fix.box(x - .20, y0 + .12, zs + 3.05, x + .20, y0 + .52, zs + 3.75, K.pi('blk'))
        K.fix.box(x - .03, y0 + .0, zs + 3.35, x + .03, y0 + .12, zs + 3.45, K.pi('blk'))
        K.fix.box(x - .17, y0 + .52, zs + 3.08, x + .17, y0 + .528, zs + 3.72, K.pi('console'))
        x = xc + s * 4.75
        f.box(x - .24, y0 + .35, zs, x + .24, y0 + .85, zs + 1.05, K.pi('blk'))
        f.box(x - .21, y0 + .85, zs + .03, x + .21, y0 + .858, zs + 1.02, K.pi('console'))
    # podium (left of the screen as one looks at it), a table with a cloth to the right
    px, py = xc + 4.2, y0 + 2.6
    f.box(px - .36, py - .25, zs, px + .36, py + .25, zs + 1.02, K.pi('woodred'))
    f.box(px - .42, py - .30, zs + 1.02, px + .42, py + .30, zs + 1.07, K.pi('woodred'))
    f.box(px - .28, py + .25, zs + .20, px + .28, py + .258, zs + .85, K.pi('dkred_m'))
    f.cyl((px, py - .1, zs + 1.07), (px, py + .05, zs + 1.38), .007, mat=K.pi('blk'), seg=6)
    f.sphere((px, py + .055, zs + 1.39), .02, mat=K.pi('blk'), seg=6)
    f.box(px - .16, py - .20, zs + 1.07, px + .16, py + .02, zs + 1.085, K.pi('console'))
    # dark upright piano at the front left (hall_front.jpg: a dark cabinet stands there; GUESS that it is a piano)
    qx, qy = x1 - .55, 3.95
    f.box(qx - .30, qy - .74, zf, qx + .32, qy + .74, zf + 1.20, K.pi('blk'))
    f.box(qx - .62, qy - .70, zf + .60, qx - .30, qy + .70, zf + .74, K.pi('blk'))
    f.box(qx - .60, qy - .64, zf + .74, qx - .42, qy + .64, zf + .752, K.pi('paper'))
    for e in (-.66, .66):
        f.box(qx - .60, qy + e - .03, zf, qx - .54, qy + e + .03, zf + .60, K.pi('blk'))
    # seats: 5 + 10 + 5 a row
    T = theatre_seat(K)
    pitch = .58
    for i in range(KP.M_ROWS):
        z = zr - i * KP.M_DROP
        y = KP.M_Y - i * KP.M_DEEP - KP.M_DEEP + .52
        for j in range(20):
            x = xc + (j - 9.5) * pitch + (-1.12 if j < 5 else 1.12 if j > 14 else 0)
            stamp(K.furn, T, (x, y, z), 0)
            seat(K, x, y, z, -math.pi / 2)
    # curtains
    for w in W:
        for a, b in ((w[0] - 1.35, w[0] - .55), (w[0] + .55, w[0] + 1.35)):
            curtain(K, 'y', x1, -1, a, b, KP.M_WZ[0] - .33, KP.M_WZ[1] + .40, 'curtain_h', .05)
    fbox(K, K.fix, 'y', x1, -1, KP.M_WIN[0] - 1.45, KP.M_WIN[-1] + 1.45, .0, .22, KP.M_WZ[1] + .40, KP.M_WZ[1] + .53, 'white')
    # two shut doorways near the front in the right-hand wall
    for y in KP.M_SIDE:
        z = zf + max(0, round((y - 6.75) / KP.M_DEEP + .45)) * KP.M_DROP if y > 6.7 else zf
        z = next(q for a, b, q in lv[::-1] if a <= y - .6 < b)
        z = max(z, next(q for a, b, q in lv[::-1] if a <= y + .6 < b))
        fbox(K, K.fix, 'y', x0, 1, y - .62, y + .62, .0, .05, z - .06, z + 2.22, 'dkred')
        fbox(K, K.fix, 'y', x0, 1, y - .54, y - .006, .05, .066, z + .02, z + 2.12, 'dkred_m')
        fbox(K, K.fix, 'y', x0, 1, y + .006, y + .54, .05, .066, z + .02, z + 2.12, 'dkred_m')
        for e in (-.07, .07):
            fbox(K, K.fix, 'y', x0, 1, y + e - .012, y + e + .012, .066, .10, z + .95, z + 1.15, 'inox')
        fbox(K, K.fix, 'y', x0, 1, y - .18, y + .18, 0, .03, z + 2.34, z + 2.48, 'exit_emit')
        TI.pic(K, 'tin_exit', 'y', x0 + .034, 1, y, .17, z + 2.348, z + 2.472)
    ceiling(K, x0, y0, x1, y1, zc)
    for y in (6.4, 9.6, 12.6):                                              # loudspeakers and air conditioner on the right wall
        fbox(K, K.fix, 'y', x0, 1, y - .13, y + .13, .04, .24, 3.9 + KP.M_UP, 4.32 + KP.M_UP, 'blk')


def ceiling(K, x0, y0, x1, y1, zc):
    """Three files of bent panels hanging in waves, each with a row of small lamps; a dropped box with a grid of lamps before the stage, seven
    spotlights on its edge; slim lamps along the sides (hall_front.jpg, hall_seats.jpg)."""
    floor(K, 'white', x0, y0, x1, y1, zc, False)
    f = K.fix
    xc = (x0 + x1) / 2
    # box over the stage's edge
    bx0, bx1, by0, by1, zb = xc - 5.6, xc + 5.6, 1.4, 4.7, zc - .52
    B = K.walls
    rect_h(B, bx0, by0, bx1, by1, zb, False, K.pi('white'))
    for axis, c, s, a, b in (('x', by0, -1, bx0, bx1), ('x', by1, 1, bx0, bx1), ('y', bx0, -1, by0, by1), ('y', bx1, 1, by0, by1)):
        face(K, axis, c, s, a, b, zb, zc, [], [(0, 99, 'white')], zb)
    for i in range(14):
        for j in range(5):
            spot(K, bx0 + .5 + (bx1 - bx0 - 1.0) * i / 13, by0 + .4 + (by1 - by0 - .8) * j / 4, zb, 0, .05)
    for i in range(4):
        K.light((bx0 + (bx1 - bx0) * (i + .5) / 4, (by0 + by1) / 2, zb - .03), 2.4, 2.4, 95)
    f.cyl((bx0 + .3, by1 + .35, zb + .10), (bx1 - .3, by1 + .35, zb + .10), .022, mat=K.pi('blk'), seg=8)
    for i in range(7):
        x = xc + (i - 3) * 1.25
        f.cyl((x, by1 + .35, zb + .10), (x, by1 + .35, zc), .010, mat=K.pi('blk'), seg=6)
        p = Vector((x, by1 + .35, zb - .02))
        d = Vector((0, -.75, -.55)).normalized()
        f.cyl(p - d * .13, p + d * .15, .075, mat=K.pi('blk'), seg=12, r2=.09)
        f.cyl(p + d * .15, p + d * .155, .075, mat=K.pi('glow'), seg=12)
        f.bar((x - .10, p.y, p.z), (x + .10, p.y, p.z), .02, .05, K.pi('blk'))
    # waves
    n, w, D, t = 9, 3.55, .92, .045
    for c in range(3):
        cx = xc + (c - 1) * 3.95
        for r in range(6):
            cy = 6.45 + r * 1.62
            P = []
            for i in range(n + 1):
                u = i / n
                P.append((cx - w / 2 + w * u, zc - .30 - .34 * math.sin(math.pi * u) ** 1.0 + (.10 * u if c == 0 else -.10 * u + .10 if c == 2 else 0)))
            for (xa, za), (xb, zb_) in zip(P, P[1:]):
                lo = [(xa, cy - D / 2, za), (xb, cy - D / 2, zb_), (xb, cy + D / 2, zb_), (xa, cy + D / 2, za)]
                quad(f, lo, (0, 0, -1), K.pi('wave'))
                quad(f, [(a, b, z + t) for a, b, z in lo], (0, 0, 1), K.pi('wave'))
                for y, s in ((cy - D / 2, -1), (cy + D / 2, 1)):
                    quad(f, [(xa, y, za), (xb, y, zb_), (xb, y, zb_ + t), (xa, y, za + t)], (0, s, 0), K.pi('wave'))
            for (x, zz), s in ((P[0], -1), (P[-1], 1)):
                quad(f, [(x, cy - D / 2, zz), (x, cy + D / 2, zz), (x, cy + D / 2, zz + t), (x, cy - D / 2, zz + t)], (s, 0, 0), K.pi('wave'))
            for x, zz in (P[1], P[-2]):
                for y in (cy - .3, cy + .3):
                    f.cyl((x, y, zz + t), (x, y, zc), .006, mat=K.pi('inox'), seg=5)
            for i in (1, 3, 5, 6, 8):
                x, zz = P[i]
                f.cyl((x, cy, zz - .010), (x, cy, zz + .012), .058, mat=K.pi('lamp'), seg=12)
            K.light((cx, cy, zc - .72), 2.6, .7, 40)
    for s in (-1, 1):
        for r in range(5):
            lamp(K, xc + s * 6.65, 6.6 + r * 2.0, zc, 1.5, .16, 22, 'y')


def build(C):
    K = Kit('kjg_in', C, materials(), DET)
    K.gain = .62
    TI.LAMP_RGB, keep = (1.0, .99, .97), TI.LAMP_RGB
    entrance(K)
    for k in range(4):
        storey(K, k)
    west_stair(K)
    east_stair(K)
    meeting(K)
    TI.LAMP_RGB = keep
    K.finish()
    RK.fill_lamps(C, 'kjg', [('x', c, s, a, b, z) for z in ZF for c, s, a, b in ((YI0, 1, 54.3, XI1), (YI1, -1, XI0, XNI))] +
                  [('y', XI1, -1, YI0, CY0, z) for z in ZF[2:]] + [('y', XNI, -1, YNI, YI1, z) for z in ZF] + [('x', YNI, -1, 97.0, XI1, z) for z in ZF] +
                  [('y', KP.MI[2], -1, 3.6, 14.6, KP.M_REAR + .3), ('y', KP.MI[0], 1, 13.6, 15.9, KP.M_REAR), ('x', KP.FI[1], 1, 96.0, 102.2, KP.M_REAR - .3), ('x', YI0, 1, XI0, 54.2, ZF[0] + FH / 2), ('x', YI0, 1, XI0, 54.2, ZF[2])])
    CI.glass_from_inside('kjg_glass')
    CI.glass_from_inside('door_kjg_')
    bpy.context.scene['kjg_seats'] = json.dumps(K.seats)
    bpy.context.scene['kjg_frame'] = json.dumps({'x': [XE, XW], 'y': [YN, YS], 'notch': [XN, YNO], 'floors': list(ZF), 'top': KP.TOP,
                                                 'hall': [KP.MX0, KP.MY0, KP.MX1, KP.MY1, KP.MH], 'windows': holes_plan.kjg()})
    return K
