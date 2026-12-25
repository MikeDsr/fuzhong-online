"""体育馆 inside (outside: gym.py, south.py; the plan and how it was measured: gym_plan.py). Baked on its own like the other
interiors:  bake_export.py -- --only gym_in --out web/public/assets/gym_in

Photos refs/gym_in/ (owner, 2026-12-24): stand_wide (the far stand and its windows, an older floor), east_stand_full, stage_side_b
(stand, wood and green floor, stage), north_wall_wide, north_screen_close, north_screen_curtains (the wall with the big screen: windows
in timber frames, curtains, the open red doors, the corner platform), stage_side, from_seats (stage, screen, light trusses),
entrance_steps. (The photos' file names carry the directions first taken for right; they are the other way round: gym_plan.py.)
Built in the hall's frame, x from the west wall (the "far" stand of the photos) to the east, y from the south wall (the "led" one with
the big screen) to the north, where the stage is, z from the hall's floor; turned into campus coordinates at the end (P.world_in).

GUESSES: the east wall and that the near (east) stand mirrors the far one; the entrance hall and the corridor behind the near stand (the
owner's door A in the east wall leads there); everything under the stands; how the badminton nets stand. Left out: cloth banners and
boards of single events, the small print of the hanging banners.
"""
import json
import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector
from cbuild import MB, mat
import plaza
import sports
import court_edges
import teach_in as TI
import canteen_in as CI
from teach_in import hbox, rect_h
import gym_plan as P
from gym_plan import W, L, CX, CY, WT, BAY, XB, YB, YBAY, F2, zc, ZDECK

rng = random.Random(47)
NAMES = ['tread', 'riser', 'step', 'white', 'grey', 'beige', 'pil', 'frame', 'seat_b', 'seat_o', 'tag', 'iron', 'curtain', 'steel', 'teal', 'tan',
         'deck', 'sky', 'lampcap', 'lamp', 'lampoff', 'black', 'dado', 'sill', 'door', 'doorframe', 'doorgrey', 'skirt', 'carpet', 'alu', 'ltblue', 'navy',
         'rim', 'cord', 'cloth', 'wood_r', 'green', 'pot', 'soil', 'matgreen', 'exit_emit', 'inox', 'glow', 'speaker', 'grille', 'ceil', 'shelfwood', 'clear']
DET = ['wood', 'green', 'acou', 'board', 'tile']
# the stand (the far one; the near one is its mirror): v = distance from its middle line, x from the wall
X0, T1, H1, R1, N1 = 19.4, 0.90, 0.42, 0.345, 12           # lower rows: front edge, tread, first floor, riser, how many
XW = X0 - T1 * N1                                           # behind the last lower row: a walk along the whole stand (stand_wide.jpg)
XU, T2, H2, R2, N2 = XW - 0.58, 0.73, 4.60, 0.434, 9       # upper rows
V_C, V_A1, V_VOM, V_A2, V_OUT, V_ST = 5.45, 6.65, 8.65, 9.75, 16.85, 18.35
U_A, U_B, U_K = 0.80, 11.3, 13.1                           # upper: half the middle aisle, block's end, corner block's start
XV = X0 - T1 * 8                                           # face of the board over the vomitories
BX, BZ0, BZ1 = 3.78, 8.1, 11.7                              # control rooms in the upper corners
PX0, PX1 = 5.5, 11.0                                       # corner platforms


def zl(i):
    return H1 + R1 * i


def zu(j):
    return H2 + R2 * j


def materials():
    m = lambda n, c, **k: mat('gin_' + n, c, **k)                      # noqa: E731
    T = {
        'tread': m('tread', (0.050, 0.195, 0.110), rough=0.55, var=0.25, var_scale=1.3, dark=0.82),
        'riser': m('riser', (0.085, 0.290, 0.530), rough=0.5, var=0.15, var_scale=1.0, dark=0.88),
        'step': m('step', (0.040, 0.210, 0.110), rough=0.5, var=0.25, var_scale=1.5, dark=0.82),
        'white': m('white', (0.74, 0.74, 0.71), rough=0.85, var=0.05, var_scale=2, dark=0.95),
        'grey': m('grey', (0.40, 0.41, 0.41), rough=0.85, var=0.12, var_scale=1.2, dark=0.9),
        'beige': m('beige', (0.62, 0.60, 0.54), rough=0.85, var=0.06, var_scale=1.2, dark=0.94),
        'pil': m('pil', (0.60, 0.485, 0.300), rough=0.75, var=0.08, var_scale=0.8, dark=0.93),
        'frame': m('frame', (0.62, 0.455, 0.240), rough=0.55, var=0.10, var_scale=2.5, dark=0.9),
        'seat_b': m('seat_b', (0.017, 0.150, 0.480), rough=0.30), 'seat_o': m('seat_o', (0.640, 0.075, 0.020), rough=0.30),
        'tag': m('tag', (0.78, 0.78, 0.76), rough=0.5), 'iron': m('iron', (0.016, 0.017, 0.018), rough=0.4),
        'curtain': m('curtain', (0.46, 0.365, 0.320), rough=0.95), 'steel': m('steel', (0.60, 0.51, 0.41), rough=0.5),
        'teal': m('teal', (0.017, 0.066, 0.082), rough=0.95), 'tan': m('tan', (0.50, 0.335, 0.200), rough=0.95),
        'deck': m('deck', (0.36, 0.305, 0.245), rough=0.8), 'sky': m('sky', (0.86, 0.93, 1.0), emit=5.0),
        'lampcap': m('lampcap', (0.030, 0.030, 0.032), rough=0.4), 'lamp': m('lamp', (1.0, 0.97, 0.90), emit=14.0),
        'lampoff': m('lampoff', (0.55, 0.55, 0.53), rough=0.4), 'black': m('black', (0.014, 0.014, 0.016), rough=0.5),
        'dado': m('dado', (0.26, 0.27, 0.27), rough=0.6, var=0.15, var_scale=2.0, dark=0.88),
        'sill': m('sill', (0.030, 0.030, 0.032), rough=0.25), 'door': m('door', (0.165, 0.012, 0.022), rough=0.4),
        'doorframe': m('doorframe', (0.110, 0.010, 0.016), rough=0.4), 'doorgrey': m('doorgrey', (0.30, 0.31, 0.32), rough=0.45),
        'skirt': m('skirt', (0.150, 0.006, 0.014), rough=0.95), 'carpet': m('carpet', (0.290, 0.320, 0.400), rough=0.95, var=0.12, var_scale=1.5, dark=0.88),
        'alu': m('alu', (0.56, 0.57, 0.58), rough=0.4), 'ltblue': m('ltblue', (0.30, 0.46, 0.60), rough=0.4), 'navy': m('navy', (0.010, 0.016, 0.055), rough=0.55),
        'rim': m('rim', (0.85, 0.14, 0.02), rough=0.4), 'cord': m('cord', (0.78, 0.78, 0.76), rough=0.8),
        'cloth': m('cloth', (0.140, 0.007, 0.013), rough=0.95), 'wood_r': m('wood_r', (0.150, 0.026, 0.018), rough=0.25),
        'green': m('leaf', (0.060, 0.210, 0.035), rough=0.6), 'pot': m('pot', (0.030, 0.030, 0.030), rough=0.5),
        'soil': m('soil', (0.05, 0.035, 0.02), rough=0.95), 'matgreen': m('matgreen', (0.060, 0.110, 0.060), rough=0.9),
        'exit_emit': m('exit', (0.15, 0.8, 0.35), emit=2.0), 'inox': m('inox', (0.55, 0.56, 0.57), rough=0.3),
        'glow': m('glow', (1.0, 0.96, 0.86), emit=5.0), 'speaker': m('speaker', (0.022, 0.022, 0.024), rough=0.6),
        'grille': m('grille', (0.050, 0.050, 0.052), rough=0.8), 'ceil': m('ceil', (0.74, 0.74, 0.72), rough=0.95),
        'shelfwood': m('shelfwood', (0.45, 0.30, 0.15), rough=0.6),
        'clear': bpy.data.materials.get('clear_glass') or mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02, transmission=1.0),
    }
    for k, size, rough in (('wood', 2.4, 0.25), ('green', 2.0, 0.45), ('acou', 1.2, 0.8), ('board', 2.4, 0.85), ('tile', 1.6, 0.2)):
        plaza.TEX_SIZE[f'gym_{k}'] = size
        T['d_' + k] = plaza.detail_mat(f'gym_{k}', rough)
    return T


class FB(MB):
    """MB whose boxes, cones and balls are put together directly (bmesh.ops walk the whole mesh at every call: minutes here)."""

    def _put(self, vs, faces, mat, smooth=False):
        V = [self.bm.verts.new(v) for v in vs]
        for q, sm in faces:
            f = self.bm.faces.new([V[i] for i in q])
            f.material_index, f.smooth = mat, sm and smooth

    def boxm(self, M, mat=0):
        vs = [M @ Vector((x, y, z)) for z in (-.5, .5) for y in (-.5, .5) for x in (-.5, .5)]
        self._put(vs, [(q, False) for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))], mat)

    def cyl(self, p0, p1, r, mat=0, seg=12, smooth=True, r2=None):
        p0, p1 = Vector(p0), Vector(p1)
        q = (p1 - p0).to_track_quat('Z', 'Y')
        c = [Vector((math.cos(2 * math.pi * i / seg), math.sin(2 * math.pi * i / seg), 0)) for i in range(seg)]
        vs = [p0 + q @ (v * r) for v in c] + [p1 + q @ (v * (r if r2 is None else r2)) for v in c]
        fs = [((i, (i + 1) % seg, seg + (i + 1) % seg, seg + i), True) for i in range(seg)]
        self._put(vs, fs + [(tuple(range(seg))[::-1], False), (tuple(range(seg, 2 * seg)), False)], mat, smooth)

    def sphere(self, c, r, mat=0, seg=24, scale=(1, 1, 1)):
        n, c = seg // 2, Vector(c)
        vs = [c + Vector((0, 0, r * scale[2])), c - Vector((0, 0, r * scale[2]))]
        for j in range(1, n):
            a = math.pi * j / n
            vs += [c + Vector((r * math.sin(a) * math.cos(2 * math.pi * i / seg) * scale[0], r * math.sin(a) * math.sin(2 * math.pi * i / seg) * scale[1],
                               r * math.cos(a) * scale[2])) for i in range(seg)]
        k = lambda j, i: 2 + (j - 1) * seg + i % seg                    # noqa: E731
        fs = [((0, k(1, i), k(1, i + 1)), True) for i in range(seg)] + [((1, k(n - 1, i + 1), k(n - 1, i)), True) for i in range(seg)]
        fs += [((k(j, i), k(j + 1, i), k(j + 1, i + 1), k(j, i + 1)), True) for j in range(1, n - 1) for i in range(seg)]
        self._put(vs, fs, mat, True)


class Kit:
    def __init__(self, C):
        self.T, self.C, self.prefix = materials(), C, 'gym_in'
        S = [self.T[k] for k in NAMES]
        self.walls = FB('gym_in_walls', S, C)                          # atlas: steps, booths, plain walls, stage
        self.fix = FB('gym_in_fixtures', S, C)                         # vertex bake, long edges split
        self.bars = FB('gym_in_fixtures_wall_bars', S, C)              # ('_wall_': the baker leaves long edges whole: thin bars)
        self.furn = FB('gym_in_furniture', S, C)
        self.det = {k: FB(f'gym_in_{k}', [self.T['d_' + k]], C) for k in DET}
        self.lines = FB('gym_in_lines', [mat('gin_line', (0.80, 0.80, 0.77), rough=0.4)], C)
        self.pics, self.seats, self.obs = {}, [], []

    def pi(self, k):
        return NAMES.index(k)

    def put(self, k):
        return (self.det[k], 0) if k in self.det else (self.walls, NAMES.index(k))

    def pic(self, tex):
        if tex not in self.pics:
            self.pics[tex] = FB(f'gym_in_pic_{tex}', [sports.panel_mat(tex)], self.C)
        return self.pics[tex]

    def finish(self, M):
        for mb in self.det.values():
            plaza.detail_uv(mb)
        for mb in [self.walls, self.fix, self.bars, self.furn, self.lines, *self.det.values(), *self.pics.values()]:
            mb.bm.transform(M)
            mb.finish(recalc=False)
        for ob in self.C.objects:                                      # lamps, door leaves
            if ob.type == 'LIGHT' or ob.name.startswith('door_'):
                ob.matrix_world = M @ ob.matrix_basis
        a = math.atan2(M[1][0], M[0][0])
        out = []
        for x, y, z, f in self.seats:
            p = M @ Vector((x, y, z))
            out.append([round(p.x, 3), round(p.y, 3), round(p.z, 3), round(f + a, 4)])
        return out


def quad(mb, pts, n, mi=0):
    TI.face_n(mb, [Vector(p) for p in pts], Vector(n), mi)


def wall(K, key, axis, c, side, t0, t1, z0, ztop, holes=(), cuts=()):
    mb, mi = K.put(key)
    n = (0, side, 0) if axis == 'x' else (side, 0, 0)
    zt = ztop if callable(ztop) else (lambda t: ztop)
    P.wall(lambda q: quad(mb, [(t, c, z) if axis == 'x' else (c, t, z) for t, z in q], n, mi), t0, t1, z0, zt, holes, cuts)
    if z0 == 0.0:                                                      # a foot below the floor (else the sky glints along it in the floor's mirror)
        P.wall(lambda q: quad(mb, [(t, c, z) if axis == 'x' else (c, t, z) for t, z in q], n, mi), t0, t1, -.06, lambda t: 0.0,
               [(h[0], h[1], -.06, 0.0) for h in holes if h[2] < .01])


def bar(mb, a, b, r, mi, seg=6):
    """An open tube (no caps: its ends sit in something)."""
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    s = d.cross(Vector((0, 0, 1)) if abs(d.z) < .9 else Vector((1, 0, 0))).normalized()
    u = d.cross(s)
    ring = [[mb.bm.verts.new(p + (s * math.cos(2 * math.pi * i / seg) + u * math.sin(2 * math.pi * i / seg)) * r) for i in range(seg)] for p in (a, b)]
    for i in range(seg):
        j = (i + 1) % seg
        f = mb.bm.faces.new((ring[0][i], ring[1][i], ring[1][j], ring[0][j]))
        f.material_index, f.smooth = mi, True
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - (a + b) / 2) < 0:
            f.normal_flip()


# ------------------------------------------------------------------ shell
def shell(K):
    cuts = [2.0 * i for i in range(1, 31)]
    top = lambda t: zc(t) + ZDECK                                      # noqa: E731
    for led in (True, False):
        c, side = (WT, 1) if led else (L - WT, -1)
        holes = [w[:4] for w in P.windows_ns(led)] + [d[1:5] for d in P.doors_ns(led)]
        wall(K, 'acou', 'x', c, side, WT, W - WT, 0.0, top, holes, cuts)
        for x0, x1, z0, z1, nc, nr in P.windows_ns(led):
            ground = z0 < 1
            reveal(K, 'x', c, -side, x0, x1, z0, z1, WT - .12, 'white' if ground else 'frame')
            if not ground:                                             # the broad timber frame, proud of the wall
                e, d = P.FR, .10
                for a, b, za, zb in ((x0 - e, x1 + e, z1, z1 + e), (x0 - e, x1 + e, z0 - e, z0), (x0 - e, x0, z0, z1), (x1, x1 + e, z0, z1)):
                    hbox(K.fix, a, c - side * .01, za, b, c + side * d, zb, K.pi('frame'))
                if x1 - x0 > 1.5:                                      # and the outer moulding
                    for a, b, za, zb in ((x0 - e - .05, x1 + e + .05, z1 + e, z1 + e + .05), (x0 - e - .05, x1 + e + .05, z0 - e - .05, z0 - e)):
                        hbox(K.fix, a, c - side * .01, za, b, c + side * (d + .03), zb, K.pi('frame'))
        for nm, x0, x1, z0, z1, zd in P.doors_ns(led):
            reveal(K, 'x', c, -side, x0, x1, z0, z1, WT, 'doorframe', floor=False)
            floor_rect(K, 'green' if z0 < 1 else 'step', x0, *sorted((c, c - side * WT)), x1, z0)
            e = .09
            for a, b, za, zb in ((x0 - e, x0, z0, z1 + e), (x1, x1 + e, z0, z1 + e), (x0, x1, z1, z1 + e)):
                hbox(K.fix, a, c - side * .01, za, b, c + side * .03, zb, K.pi('doorframe'))
            exit_plate(K, 'x', c, side, (x0 + x1) / 2, z1 + .30)
        # pilasters, the grey plinth with a dark stone sill along the ground-floor windows
        for x in XB:
            zt = zc(x) + ZDECK - .02
            hbox(K.walls, x - .42, c, 0, x + .42, c + side * .40, zt, K.pi('pil'))
            hbox(K.fix, x - .045, c + side * .40, 2.35, x + .045, c + side * .455, 2.95, K.pi('glow'))      # wall lamps on the pilasters
            hbox(K.fix, x - .06, c + side * .40, 2.33, x + .06, c + side * .43, 2.97, K.pi('iron'))
        for k in (1, 3, 4, 6):
            a, b = BAY[k] - 3.25 + .42, BAY[k] + 3.25 - .42
            hbox(K.walls, a, c, 0, b, c + side * .30, .66, K.pi('dado'))
            hbox(K.fix, a, c - side * .02, .66, b, c + side * .34, .70, K.pi('sill'))
    for far in (True, False):
        c, side = (WT, 1) if far else (W - WT, -1)
        wins = P.windows_ew(far)
        holes = [tuple(w) for w in wins]
        if not far:
            holes.append((L - P.DOOR_A[1], L - P.DOOR_A[0], 0.0, P.DOOR_H))
        zt = zc(0 if far else W) + ZDECK
        wall(K, 'board', 'y', c, side, WT, L - WT, 0.0, zt, holes)
        for y0, y1, z0, z1 in wins:
            reveal(K, 'y', c, -side, y0, y1, z0, z1, WT - .12, 'beige')
            hbox(K.fix, c - side * .02, y0 - .06, z0 - .05, c + side * .06, y1 + .06, z0, K.pi('pil'))
        for y in YB:
            hbox(K.walls, c, y - .40, zu(8) if 0 < YB.index(y) < 6 else BZ1, c + side * .42, y + .40, zt - .02, K.pi('pil'))


def floor_rect(K, key, x0, y0, y1, x1, z):
    mb, mi = K.put(key)
    rect_h(mb, x0, y0, x1, y1, z, True, mi)


def reveal(K, axis, c, out, a, b, z0, z1, d, key, floor=True):
    mb, mi = K.walls, K.pi(key)

    def Q(t, q, z):
        return (t, c + out * q, z) if axis == 'x' else (c + out * q, t, z)
    e = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0))
    quad(mb, [Q(a, 0, z0), Q(a, d, z0), Q(a, d, z1), Q(a, 0, z1)], e, mi)
    quad(mb, [Q(b, 0, z0), Q(b, d, z0), Q(b, d, z1), Q(b, 0, z1)], -e, mi)
    quad(mb, [Q(a, 0, z1), Q(b, 0, z1), Q(b, d, z1), Q(a, d, z1)], (0, 0, -1), mi)
    if floor:
        quad(mb, [Q(a, 0, z0), Q(b, 0, z0), Q(b, d, z0), Q(a, d, z0)], (0, 0, 1), mi)


def exit_plate(K, axis, c, side, t, z):
    a, b = sorted((c, c + side * .05))
    if axis == 'x':
        K.fix.box(t - .19, a, z - .075, t + .19, b, z + .075, K.pi('exit_emit'))
    else:
        K.fix.box(a, t - .19, z - .075, b, t + .19, z + .075, K.pi('exit_emit'))
    TI.pic(K, 'tin_exit', axis, c + side * .055, side, t, .18, z - .065, z + .065)


# ------------------------------------------------------------------ roof
def roof(K):
    b = K.bars
    st, NX, NY = K.pi('steel'), 18, 9                         # (counted in the photos: the cells' panels fall on this grid)
    xs, ys = [.7 + (W - 1.4) * i / NX for i in range(NX + 1)], [.68 + 39.0 / NY * j for j in range(NY + 1)]
    B = {(i, j): Vector((x, y, zc(x))) for i, x in enumerate(xs) for j, y in enumerate(ys)}
    U = {(i, j): Vector(((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2, zc((xs[i] + xs[i + 1]) / 2) + 1.75)) for i in range(NX) for j in range(NY)}

    def rod(p, q, r):
        d = (q - p).normalized() * .07
        bar(b, p + d, q - d, r, st)
    for (i, j), p in B.items():
        if i < NX:
            rod(p, B[i + 1, j], .038)
        if j < NY:
            rod(p, B[i, j + 1], .034)
        b.sphere(p, .085, mat=st, seg=8)
    for (i, j), p in U.items():
        for a, c in ((0, 0), (1, 0), (0, 1), (1, 1)):
            rod(p, B[i + a, j + c], .028)
        if i < NX - 1:
            rod(p, U[i + 1, j], .034)
        if j < NY - 1:
            rod(p, U[i, j + 1], .034)
        b.sphere(p, .075, mat=st, seg=8)
    # the close webbing over the lower chords, both ways (east_stand_full.jpg)
    def web(p, q, m):
        for k in range(m):
            t0, t1, t2 = k / m, (k + .5) / m, (k + 1) / m
            hi = p.lerp(q, t1) + Vector((0, 0, .36))
            bar(b, p.lerp(q, t0), hi, .013, st, 4)
            bar(b, hi, p.lerp(q, t2), .013, st, 4)
        bar(b, p + Vector((0, 0, .36)), q + Vector((0, 0, .36)), .022, st, 5)
    for j in range(NY + 1):
        for i in range(NX):
            web(B[i, j], B[i + 1, j], 5)
    for i in range(0, NX + 1, 2):
        for j in range(NY):
            web(B[i, j], B[i, j + 1], 6)
    # acoustic cloth panels in the cells, read off the photos cell by cell through the solved cameras: teal along the edges and in the near
    # half, tan in the middle; none over the top of the near stand
    for i in range(NX - 3):
        for j in range(NY):
            teal = i < 2 or i in (10, 12, 13, 14) or (i == 11 and j not in (3, 4)) or (7 <= i <= 9 and (j < 2 or j == 8))
            key = 'teal' if teal else 'tan'
            x0, x1, y0, y1 = xs[i] + .78, xs[i + 1] - .78, ys[j] + .55, ys[j + 1] - .55
            sag = rng.uniform(.02, .06)
            n = 4
            G = [[Vector((x0 + (x1 - x0) * u / n, y0 + (y1 - y0) * v / n,
                          zc(x0 + (x1 - x0) * u / n) + .50 - sag * (1 - (2 * v / n - 1) ** 2))) for v in range(n + 1)] for u in range(n + 1)]
            for s, off in ((-1, 0), (1, .035)):
                V = [[K.fix.bm.verts.new(p + Vector((0, 0, off))) for p in r] for r in G]
                for u in range(n):
                    for v in range(n):
                        q = [V[u][v], V[u + 1][v], V[u + 1][v + 1], V[u][v + 1]]
                        f = K.fix.bm.faces.new(q if s > 0 else q[::-1])
                        f.material_index, f.smooth = K.pi(key), True
            for y in (y0 + .4, y1 - .4):                               # their hangers
                for x in (x0 + .2, x1 - .2):
                    bar(b, (x, y, zc(x) + .5), (x, y, zc(x) + ZDECK), .006, st, 4)
    # deck: troughs along x, purlins, four roof lights
    sk = [P.CY + d for d in (-13.0, -6.5, 6.5, 13.0)]
    cx = [WT + (W - 2 * WT) * i / 24 for i in range(25)]
    dk = K.pi('deck')
    for a, c in zip(cx, cx[1:]):
        lit = 12 < (a + c) / 2 < 26 or 34 < (a + c) / 2 < 48
        y = WT
        for s in sk + [None]:
            e = s - .65 if s else L - WT
            quad(K.walls, [(a, y, zc(a) + ZDECK), (c, y, zc(c) + ZDECK), (c, e, zc(c) + ZDECK), (a, e, zc(a) + ZDECK)], (0, 0, -1), dk)
            if s:
                quad(K.walls, [(a, e, zc(a) + ZDECK), (c, e, zc(c) + ZDECK), (c, s + .65, zc(c) + ZDECK), (a, s + .65, zc(a) + ZDECK)], (0, 0, -1), K.pi('sky') if lit else dk)
                y = s + .65
        if lit:
            for s in sk:
                TI.area_light(K.C, 'gym_in', ((a + c) / 2, s, zc((a + c) / 2) + ZDECK - .1), 2.3, 1.2, 28)
    for i in range(1, 40):
        x = i * 1.5
        hbox(b, x - .03, WT, zc(x) + ZDECK - .13, x + .03, L - WT, zc(x) + ZDECK - .01, st)
    # high-bay lamps under the truss lines
    for i in range(1, NX, 2):
        for j in range(1, NY):
            on = (i // 2 + 2 * j) % 5 != 4 and not (i in (1, NX - 1) and j % 2)
            lamp(K, xs[i], ys[j], zc(xs[i]) - (.95 if on else .55), on)


def lamp(K, x, y, z, on):
    f = K.fix
    bar(K.bars, (x, y, z + .40), (x, y, zc(x) + .3), .008, K.pi('iron'), 4)
    f.cyl((x, y, z + .20), (x, y, z + .42), .13, mat=K.pi('lampcap'), seg=10, r2=.075)
    f.cyl((x, y, z), (x, y, z + .20), .27, mat=K.pi('lampcap'), seg=16, r2=.13)
    f.cyl((x, y, z - .035), (x, y, z - .001), .235, mat=K.pi('lamp' if on else 'lampoff'), seg=16, r2=.26)
    if on:
        TI.area_light(K.C, 'gym_in', (x, y, z - .06), .5, .5, 62, disk=True)


# ------------------------------------------------------------------ floor
def court(K):
    wd, gr = K.det['wood'], K.det['green']
    # hall floor between the stands (they stand on x < X0 and mirrored), wood fields let into the green
    S0, S1, SM = 6.1, 34.3, 20.8                                       # the wood's ends, the badminton fields' end
    wide, strip = 8.2, 2.75
    XA, XE = X0 - .6, W - (X0 - .6)
    fields = [(CX - strip, S0, CX + strip, SM), (CX - wide, SM, CX + wide, S1)]
    for r in fields:
        rect_h(wd, *r, 0.0, True)
    for r in ((XA, 1.0 * WT, XE, S0), (XA, S0, CX - strip, SM), (CX + strip, S0, XE, SM), (XA, SM, CX - wide, S1), (CX + wide, SM, XE, S1), (XA, S1, XE, L - WT)):
        rect_h(gr, *r, 0.0, True)
    # the dark seam where the two floors meet
    ln, zz, w = K.lines, .004, .05

    def seg(a, b, w=w):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        d = (b - a).normalized()
        n = Vector((-d.y, d.x, 0)) * w / 2
        quad(ln, [p + Vector((0, 0, zz)) for p in (a - n - d * w / 2, b - n + d * w / 2, b + n + d * w / 2, a + n - d * w / 2)], (0, 0, 1))

    def arc(cx, cy, r, a0, a1, n=48, clip=None):
        for i in range(n):
            t0, t1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            q = [Vector((cx + rr * math.cos(t), cy + rr * math.sin(t), zz)) for rr, t in ((r - w / 2, t0), (r + w / 2, t0), (r + w / 2, t1), (r - w / 2, t1))]
            if clip and not all(clip(p.x, p.y) for p in q):
                continue
            quad(ln, q, (0, 0, 1))
    inw = lambda x, y: (abs(x - CX) < strip - .03 and S0 < y < SM + .03) or (abs(x - CX) < wide - .03 and SM <= y < S1)      # noqa: E731
    cy, hl = CY, 14.0
    arc(CX, cy, 1.8, 0, 2 * math.pi, clip=inw)
    seg((CX - strip + .05, cy), (CX + strip - .05, cy))
    for e in (-1, 1):
        yb = cy + e * (hl - .025)
        ry = cy + e * (hl - 1.575)
        for s in (-1, 1):
            seg((CX + s * 2.45, yb), (CX + s * 2.45, yb - e * 5.8))
        seg((CX - 2.45, yb - e * 5.8), (CX + 2.45, yb - e * 5.8))
        arc(CX, yb - e * 5.8, 1.8, 0 if e < 0 else math.pi, math.pi if e < 0 else 2 * math.pi, 24, inw)
        arc(CX, ry, 1.25, 0 if e < 0 else math.pi, math.pi if e < 0 else 2 * math.pi, 20, inw)
        h = strip - .03 if e < 0 else 7.5
        seg((CX - h, yb), (CX + h, yb))
        if e > 0:
            arc(CX, ry, 6.75, math.pi, 2 * math.pi, 72, inw)
            for s in (-1, 1):
                seg((CX + s * 6.6, yb), (CX + s * 6.6, ry))
                seg((CX + s * 7.5, yb), (CX + s * 7.5, SM + .02))
    # two badminton courts, 13.40 x 6.10
    w = .04
    for s in (-1, 1):
        bx, by = CX + s * 6.10, 13.42
        x0, x1, y0, y1 = bx - 3.03, bx + 3.03, by - 6.68, by + 6.68
        for a, b in (((x0, y0), (x1, y0)), ((x0, y1), (x1, y1)), ((x0, y0), (x0, y1)), ((x1, y0), (x1, y1)), ((x0 + .46, y0), (x0 + .46, y1)), ((x1 - .46, y0), (x1 - .46, y1)),
                     ((x0, y0 + .76), (x1, y0 + .76)), ((x0, y1 - .76), (x1, y1 - .76)), ((x0, by - 1.98), (x1, by - 1.98)), ((x0, by + 1.98), (x1, by + 1.98)),
                     ((bx, y0), (bx, by - 1.98)), ((bx, by + 1.98), (bx, y1))):
            seg(a, b, w)
        net(K, bx, by)
    dedupe(K.lines)


def dedupe(mb):
    """Lines crossing in one plane flicker: every following face a hair (0.3 mm) higher, twelve levels."""
    for i, f in enumerate(mb.bm.faces):
        for v in f.verts:
            v.co.z += .0003 * (i % 12)


def net(K, x, y):
    f, b = K.fix, K.bars
    ir, cd = K.pi('iron'), K.pi('cord')
    x0, x1 = x - 3.05, x + 3.05
    for xx, s in ((x0, -1), (x1, 1)):
        f.cyl((xx, y, .05), (xx, y, 1.55), .020, mat=ir, seg=8)
        f.box(xx - .06, y - .32, 0, xx + .06, y + .32, .05, ir)                     # weighted foot on wheels
        f.box(xx - s * .02, y - .16, .05, xx + s * .30, y + .16, .19, ir)
    n, m = 61, 8
    for i in range(1, n):
        xx = x0 + (x1 - x0) * i / n
        b.box(xx - .0018, y - .0018, .80, xx + .0018, y + .0018, 1.52, ir)
    for j in range(m):
        z = .80 + .72 * j / m
        b.box(x0, y - .0018, z - .0018, x1, y + .0018, z + .0018, ir)
    f.box(x0 + .02, y - .006, 1.49, x1 - .02, y + .006, 1.55, cd)


# ------------------------------------------------------------------ stands
def _seat(mb):
    """One-piece plastic shell on a steel beam (from_seats.jpg): faces +x, origin on the tread under its middle, back towards -x."""
    I = NAMES.index
    prof = [(.215, .405, .185), (.19, .43, .205), (.05, .418, .222), (-.10, .410, .222), (-.175, .435, .218), (-.215, .53, .222), (-.246, .70, .220), (-.262, .768, .200)]
    side = (-1, -.45, .45, 1)
    G = []
    for i, (x, z, w) in enumerate(prof):
        up = .030 if 2 <= i <= 6 else .012                              # the edges curl up round the seat, forward along the back
        G.append([Vector((x + (up * 1.3 if abs(s) == 1 and i > 4 else 0), s * w, z + (up if abs(s) == 1 and i <= 4 else 0))) for s in side])
    A = [[mb.bm.verts.new(p) for p in r] for r in G]
    off = [Vector((.012, 0, -.022)), Vector((.0, 0, -.022)), Vector((0, 0, -.018)), Vector((-.004, 0, -.018)), Vector((-.016, 0, -.012)), Vector((-.02, 0, -.004)), Vector((-.02, 0, 0)), Vector((-.016, 0, .004))]
    B = [[mb.bm.verts.new(p + off[i]) for p in r] for i, r in enumerate(G)]
    q = I('seat_b')
    for i in range(len(prof) - 1):
        for j in range(3):
            f = mb.bm.faces.new([A[i][j], A[i][j + 1], A[i + 1][j + 1], A[i + 1][j]])
            f.material_index, f.smooth = q, True
            f = mb.bm.faces.new([B[i][j], B[i + 1][j], B[i + 1][j + 1], B[i][j + 1]])
            f.material_index, f.smooth = q, True
        for j in (0, 3):
            f = mb.bm.faces.new([A[i][j], A[i + 1][j], B[i + 1][j], B[i][j]])
            f.material_index = q
    for i in (0, len(prof) - 1):
        for j in range(3):
            f = mb.bm.faces.new([A[i][j], A[i][j + 1], B[i][j + 1], B[i][j]])
            f.material_index = q
    mb.box(-.267, -.040, .700, -.2635, .040, .735, I('tag'))
    mb.box(-.045, -.03, .0, .015, .03, .395, I('iron'))


def seat_tpl():
    t = CI.tpl('gym_seat', _seat)
    return t


def rows(K, m):
    """One stand. m(x): the hall's x for the far (west) stand -> x of this one (identity or mirrored about the hall's middle)."""
    w = K.walls
    st, ri, sp = K.pi('tread'), K.pi('riser'), K.pi('step')
    far = m(0) < m(1)
    fc = 1 if far else -1                                             # the way the seats look
    tpl_ = seat_tpl()
    sb, so = K.pi('seat_b'), K.pi('seat_o')

    def B(x0, y0, z0, x1, y1, z1, mi):
        hbox(w, m(x0), y0, z0, m(x1), y1, z1, mi)

    def tread(x0, x1, y0, y1, zlo, z, zlow=None):
        """A step: its top, its front face down to the step before, its two ends."""
        a, b = m(x0), m(x1)
        rect_h(w, min(a, b), y0, max(a, b), y1, z, True, st)
        quad(w, [(b, y0, zlo), (b, y1, zlo), (b, y1, z), (b, y0, z)], (fc, 0, 0), ri)

    def ends(x0, x1, y0, y1, zb, z, key=ri):
        """Side faces of a block's step (seen over the aisle's half steps)."""
        a, b = m(x0), m(x1)
        for y, s in ((y0, -1), (y1, 1)):
            quad(w, [(a, y, zb), (b, y, zb), (b, y, z), (a, y, z)], (0, s, 0), key)

    def seats(xc, y0, y1, z, key, pad=.16):
        n = int((y1 - y0 - 2 * pad + .03) / .48)
        for i in range(n):
            y = (y0 + y1) / 2 + (i - (n - 1) / 2) * .48
            CI.stamp(K.furn, tpl_, (m(xc), y, z), 0.0 if far else math.pi, {sb: K.pi(key)})
            K.seats.append([m(xc), y, z, 0.0 if far else math.pi])

    def stairs(y0, y1, i0, i1, first=None):
        """Aisle through the lower rows i0..i1: two half steps a row."""
        for i in range(i0, i1 + 1):
            xf = X0 - T1 * i
            zp = 0.0 if i == 0 else zl(i - 1)
            zt = zl(i)
            for k in range(2):
                a, b = xf - T1 / 2 * (k + 1), xf - T1 / 2 * k
                za, zb = zp + (zt - zp) * k / 2, zp + (zt - zp) * (k + 1) / 2
                p, q = m(a), m(b)
                rect_h(w, min(p, q), y0, max(p, q), y1, zb, True, sp)
                quad(w, [(q, y0, za), (q, y1, za), (q, y1, zb), (q, y0, zb)], (fc, 0, 0), sp)
                nosing(K, q, y0, y1, zb, fc)

    def stairs_u(y0, y1, j1):
        for j in range(0, j1 + 1):
            xf = XU - T2 * j
            zp = zl(N1 - 1) if j == 0 else zu(j - 1)
            zt = zu(j)
            for k in range(2):
                a, b = xf - T2 / 2 * (k + 1), xf - T2 / 2 * k
                if j == N2 - 1 and k == 1:
                    a = WT
                za, zb = zp + (zt - zp) * k / 2, zp + (zt - zp) * (k + 1) / 2
                p, q = m(a), m(b)
                rect_h(w, min(p, q), y0, max(p, q), y1, zb, True, sp)
                quad(w, [(q, y0, za), (q, y1, za), (q, y1, zb), (q, y0, zb)], (fc, 0, 0), sp)
                nosing(K, q, y0, y1, zb, fc)

    # lower rows
    def lower(y0, y1, i0, key, i1=N1 - 1):
        for i in range(i0, i1 + 1):
            xb, xf = X0 - T1 * (i + 1), X0 - T1 * i
            zp = 0.0 if i == 0 else zl(i - 1)
            tread(xb, xf, y0, y1, zp, zl(i))
            ends(xb, xf, y0, y1, zp - (.35 if i else 0), zl(i))
            seats(xb + .37, y0, y1, zl(i), key(i) if callable(key) else key)

    def upper(y0, y1, j1, key):
        for j in range(j1 + 1):
            xb, xf = XU - T2 * (j + 1), XU - T2 * j
            zp = zl(N1 - 1) if j == 0 else zu(j - 1)
            tread(xb if j < N2 - 1 else WT, xf, y0, y1, zp, zu(j))
            ends(xb if j < N2 - 1 else WT, xf, y0, y1, zp - .44, zu(j))
            seats(xb + .37, y0, y1, zu(j), key(j) if callable(key) else key)
    lower(CY - V_C, CY + V_C, 5, 'seat_o')
    for s in (-1, 1):
        o = lambda a, b: tuple(sorted((CY + s * a, CY + s * b)))       # noqa: E731
        stairs(*o(V_C, V_A1), 0, N1 - 1)
        stairs(*o(V_VOM, V_A2), 0, N1 - 1)
        lower(*o(V_A1, V_VOM), 8, 'seat_o')
        lower(*o(V_A2, V_OUT), 0, 'seat_b')
        stairs(*o(V_OUT, V_ST), 0, N1 - 1)
        upper(*o(U_A, U_B), N2 - 1, 'seat_b')
        stairs_u(*o(U_B, U_K), N2 - 1)
        upper(*o(U_K, V_ST), 5, lambda j: 'seat_o' if j else 'seat_b')
        vomitory(K, m, fc, *o(V_A1, V_VOM), s, far)
        corner(K, m, fc, s, far)
        # railings: down both sides of the way in, along the outer stair
        for v in (V_A1, V_VOM):
            slope_rail(K, m, CY + s * v, XV, X0 - .1)
        slope_rail(K, m, CY + s * (V_ST - .04), XW + .1, X0 - .1)
        # the block's outer side wall down to the floor, over the passage
        y = CY + s * V_ST
        for i in range(N1):
            a, b = m(X0 - T1 * (i + 1)), m(X0 - T1 * i)
            quad(w, [(a, y, 0), (b, y, 0), (b, y, zl(i)), (a, y, zl(i))], (0, s, 0), K.pi('white'))
    stairs_u(CY - U_A, CY + U_A, N2 - 1)
    p, q = sorted((m(XU), m(XW)))
    rect_h(w, p, CY - V_ST, q, CY + V_ST, zl(N1 - 1), True, sp)
    for s in (-1, 1):                                                  # the aisles' sides over the low platform
        y = CY + s * V_C
        for i in range(5):
            for k in range(2):
                a, b = m(X0 - T1 * i - T1 / 2 * (k + 1)), m(X0 - T1 * i - T1 / 2 * k)
                zp = 0.0 if i == 0 else zl(i - 1)
                quad(w, [(a, y, 0), (b, y, 0), (b, y, zp + (zl(i) - zp) * (k + 1) / 2), (a, y, zp + (zl(i) - zp) * (k + 1) / 2)], (0, -s, 0), ri)
    # wall foot behind the top row: grey plinth
    hbox(w, m(WT), CY - U_K, zu(8), m(WT + .05), CY + U_K, zu(8) + .42, K.pi('grey'))
    front(K, m, fc, B, seats)


def nosing(K, x, y0, y1, z, fc):
    """The worn light edge of a step."""
    K.bars.box(min(x, x + fc * .004), y0 + .01, z - .035, max(x, x + fc * .004), y1 - .01, z - .003, K.pi('step'))


def front(K, m, fc, B, seats):
    """The low blue platform before the middle block: a row of seats behind a table with a dark red cloth."""
    ri = K.pi('riser')
    x0, x1, z, v = X0 - 5 * T1, X0, .52, 4.6
    y0, y1 = CY - v, CY + v
    w = K.walls
    a, b = m(x0), m(x1)
    rect_h(w, min(a, b), y0, max(a, b), y1, z, True, ri)
    quad(w, [(b, y0, 0), (b, y1, 0), (b, y1, z), (b, y0, z)], (fc, 0, 0), ri)
    quad(w, [(a, CY - V_C, z), (a, CY + V_C, z), (a, CY + V_C, zl(5) + .0), (a, CY - V_C, zl(5) + .0)], (fc, 0, 0), ri)
    for s in (-1, 1):
        for k in range(3):                                             # three steps at either end
            p, q = CY + s * (v + .2833 * k), CY + s * (v + .2833 * (k + 1))
            zz = z * (3 - k) / 4
            rect_h(w, min(a, b), min(p, q), max(a, b), max(p, q), zz, True, ri)
            quad(w, [(b, p, 0), (b, q, 0), (b, q, zz), (b, p, zz)], (fc, 0, 0), ri)
        for k in range(4):
            p = CY + s * (v + .2833 * k)
            zz, zb = z * (4 - k) / 4, z * (3 - k) / 4
            if k < 3:
                quad(w, [(a, p, zb), (b, p, zb), (b, p, zz), (a, p, zz)], (0, s, 0), ri)
        hbox(w, a, CY + s * (v + .02), z, m(x0 + 1.5), CY + s * V_C, 1.50, ri)                  # wing walls beside the seats
    B(x1 - .001, CY - .42, .20, x1 + .012, CY + .42, .34, K.pi('beige'))          # the small plate on the front (not legible)
    seats(x0 + 2.35, CY - 4.3, CY + 4.3, z, 'seat_o')
    cloth_table(K, m(x1 - .62), CY, z, 8.4, fc)


def cloth_table(K, x, y, z, ln, fc):
    f = K.fix
    c = K.pi('cloth')
    w, h = .30, .76
    n = int(ln / .09)
    for s in (-1, 1):                                                  # the cloth falls in soft folds
        for i in range(n):
            ya, yb = y - ln / 2 + ln * i / n, y - ln / 2 + ln * (i + 1) / n
            da, db = (.012 * math.sin(i * 1.9) + .010 * math.sin(i * .83)), (.012 * math.sin((i + 1) * 1.9) + .010 * math.sin((i + 1) * .83))
            q = [(x + s * w, ya, z + h), (x + s * w, yb, z + h), (x + s * (w + .02 + db), yb, z + .02), (x + s * (w + .02 + da), ya, z + .02)]
            quad(f, q, (s, 0, 0), c)
        quad(f, [(x - w, y + s * ln / 2, z + .02), (x + w, y + s * ln / 2, z + .02), (x + w, y + s * ln / 2, z + h), (x - w, y + s * ln / 2, z + h)], (0, s, 0), c)
    m = int(ln / 1.4)
    for i in range(m):
        rect_h(f, x - w, y - ln / 2 + ln * i / m, x + w, y - ln / 2 + ln * (i + 1) / m, z + h, True, c)


def slope_rail(K, m, y, xa, xb):
    """Black steel rail down the lower rows' slope from x = xa (top) to xb."""
    ir, b, f = K.pi('iron'), K.bars, K.fix
    zs = lambda x: zl(0) + (X0 - T1 / 2 - x) / T1 * R1                 # noqa: E731
    n = max(2, round((xb - xa) / 1.15))
    P0 = [Vector((m(xa + (xb - xa) * i / n), y, max(0, zs(xa + (xb - xa) * i / n) - .1))) for i in range(n + 1)]
    for p in P0:
        f.box(p.x - .02, p.y - .02, p.z - .1, p.x + .02, p.y + .02, p.z + 1.06, ir)
    for h, r in ((1.06, .026), (.80, .013), (.56, .013), (.32, .013)):
        bar(b, P0[0] + Vector((0, 0, h)), P0[-1] + Vector((0, 0, h)), r, ir, 8)


def level_rail(K, pts, z, h=1.08):
    ir, b, f = K.pi('iron'), K.bars, K.fix
    for p, q in zip(pts, pts[1:]):
        p, q = Vector((*p, z)), Vector((*q, z))
        n = max(1, round((q - p).length / 1.2))
        for i in range(n + 1):
            r = p.lerp(q, i / n)
            f.box(r.x - .02, r.y - .02, z, r.x + .02, r.y + .02, z + h, ir)
        for hh, r in ((h, .026), (.86, .013), (.66, .013), (.46, .013), (.26, .013)):
            bar(b, p + Vector((0, 0, hh)), q + Vector((0, 0, hh)), r, ir, 8)


def vomitory(K, m, fc, y0, y1, s, far):
    """The way in under the small seat block: white sides under the aisles' slope, a grey double door, the blue board over it."""
    w = K.walls
    wh, bl = K.pi('white'), K.pi('riser')
    zr = zl(8)
    n = int((X0 - XV) / (T1 / 2) + .5)
    for y, sg in ((y0, 1), (y1, -1)):                                  # sides, their tops following the aisle's half steps
        for k in range(n):
            a, b = X0 - T1 / 2 * (k + 1), X0 - T1 / 2 * k
            zz = zl(0) / 2 * (k + 1) if k < 2 else zl(0) + R1 / 2 * (k - 1)
            quad(w, [(m(a), y, 0), (m(b), y, 0), (m(b), y, zz), (m(a), y, zz)], (0, sg, 0), wh)
            hbox(K.bars, m(a), y, zz - .16, m(b), y + sg * .012, zz, K.pi('step'))
    x = m(XV)
    a, b, h = y0 + .16, y1 - .16, 2.08
    for za, zb, k in ((0.0, 2.5, wh), (2.5, zr + 1.0, bl)):
        P.wall(lambda q: quad(w, [(x, t, z) for t, z in q], (fc, 0, 0), k), y0, y1, za, lambda t: zb, [(a, b, 0.0, h)])
    hbox(w, x - fc * .10, y0, zr, x, y1, zr + 1.0, bl)                   # the board is the parapet of the seats above
    f = K.fix
    hbox(f, x - fc * .12, y0, zr + 1.0, x + fc * .02, y1, zr + 1.04, K.pi('iron'))
    exit_plate(K, 'y', x, fc, (y0 + y1) / 2, 2.30)
    d = .14
    for yy, sg in ((a, 1), (b, -1)):
        quad(w, [(x, yy, 0), (x - fc * d, yy, 0), (x - fc * d, yy, h), (x, yy, h)], (0, sg, 0), wh)
    quad(w, [(x, a, h), (x, b, h), (x - fc * d, b, h), (x - fc * d, a, h)], (0, 0, -1), wh)
    p, q = sorted((x, x - fc * d))
    rect_h(K.det['green'], p, a, q, b, 0.0, True)
    p, q = sorted((x, m(X0 - .6)))
    rect_h(K.det['green'], p, y0, q, y1, 0.0, True)
    leaves(K, f'door_gym_v{"w" if far else "e"}{0 if s < 0 else 1}', 'y', x - fc * (d - .03), a, b, 0.0, h, K.C, 'doorgrey', 'doorgrey', 90 * fc, not far)


def leaves(K, name, axis, c, t0, t1, z0, z1, C, key, fkey, swing, opens=True):
    """A double door; shut ones (rooms not built) are part of the fittings."""
    mid = (t0 + t1) / 2
    for i, (a, b) in enumerate(((t0, mid), (mid, t1))):
        mb = FB(f'{name}_{i}', [K.T[k] for k in NAMES], C) if opens else K.fix
        leaf(mb, NAMES.index, axis, c, a + .006, b - .004, z0 + .008, z1 - .006, i == 0, key, fkey)
        if opens:
            ob = mb.finish(recalc=False)
            h = Vector((a, c, z0)) if axis == 'x' else Vector((c, a, z0))
            if i:
                h = Vector((b, c, z0)) if axis == 'x' else Vector((c, b, z0))
            ob.data.transform(Matrix.Translation(-h))
            ob.location = h
            ob['door_swing'] = swing if i == 0 else -swing


def leaf(mb, I, axis, c, a, b, z0, z1, lo, key, fkey):
    """Steel door leaf: sunk panels with raised mouldings on both faces, a bar handle (north_screen_curtains.jpg, stand_wide.jpg)."""
    def Q(p0, p1, q0, q1, za, zb, k):
        if axis == 'x':
            hbox(mb, p0, c + q0, za, p1, c + q1, zb, I(k))
        else:
            hbox(mb, c + q0, p0, za, c + q1, p1, zb, I(k))
    Q(a, b, -.022, .022, z0, z1, key)
    h = z1 - z0
    for s in (-1, 1):
        q0, q1 = sorted((s * .022, s * .031))
        for za, zb in ((z0 + .14, z0 + h * .40), (z0 + h * .50, z1 - .14)):
            p0, p1, e = a + .11, b - .11, .035
            for r in ((p0, p1, za, za + e), (p0, p1, zb - e, zb), (p0, p0 + e, za + e, zb - e), (p1 - e, p1, za + e, zb - e)):
                Q(r[0], r[1], q0, q1, r[2], r[3], fkey)
        t = b - .07 if lo else a + .07
        q0, q1 = sorted((s * .055, s * .075))
        Q(t - .012, t + .012, q0, q1, z0 + .86, z0 + 1.26, 'inox')
        for zz in (.90, 1.20):
            q0, q1 = sorted((s * .022, s * .056))
            Q(t - .009, t + .009, q0, q1, z0 + zz, z0 + zz + .02, 'inox')


def corner(K, m, fc, s, far):
    """Upper corner: the control room over the orange seats; the platform at the 2nd floor by the end stair, its red door outside
    (gym.py), a passage under it."""
    w = K.walls
    yw = WT if s < 0 else L - WT
    y1 = CY + s * U_K
    lo, hi = sorted((y1, yw))
    X = m(BX)
    gr, be = K.pi('grey'), K.pi('beige')
    z5 = zu(5)
    for za, zb, k in ((z5, BZ0, 'grey'), (BZ0, BZ1, 'board')):
        mb, mi = K.put(k)
        quad(mb, [(X, lo, za), (X, hi, za), (X, hi, zb), (X, lo, zb)], (fc, 0, 0), mi)
    d0, d1 = 1.25, 2.10                                                  # its door off the top of the corner aisle
    a, b = sorted((m(WT), m(BX)))
    da, db = sorted((m(d0), m(d1)))
    zf_ = zu(8)
    mb, mi = K.put('board')
    P.wall(lambda q: quad(mb, [(t, y1, z) for t, z in q], (0, -s, 0), mi), a, b, z5 - .5, lambda t: BZ1, [(da, db, zf_, zf_ + 2.05)])
    fx = K.fix
    hbox(fx, da, y1, zf_, db, y1 + s * .05, zf_ + 2.05, K.pi('doorgrey'))
    for p0, p1, za, zb in ((da - .05, da, zf_, zf_ + 2.1), (db, db + .05, zf_, zf_ + 2.1), (da, db, zf_ + 2.05, zf_ + 2.1)):
        hbox(fx, p0, y1 - s * .02, za, p1, y1 + s * .06, zb, K.pi('grey'))
    rect_h(w, a, lo, b, hi, BZ1, True, gr)
    hbox(fx, m(BX - .14), lo, BZ1, m(BX + .03), hi, BZ1 + .07, be)
    hbox(fx, m(WT), y1 - s * .03, BZ1, m(BX + .03), y1 + s * .14, BZ1 + .07, be)
    # the ledges between the orange block and the end wall, stepping up beside the seats
    ya, yb = sorted((CY + s * V_ST, yw))
    for j in range(2, 6):
        xb, xf = XU - T2 * (j + 1), XU - T2 * j
        p, q = sorted((m(xb), m(min(xf, PX0))))
        if xf <= PX0 + .01 or xb < PX0:
            rect_h(w, p, ya, q, yb, zu(j) + .30, True, gr)
            quad(w, [(m(min(xf, PX0)), ya, F2), (m(min(xf, PX0)), yb, F2), (m(min(xf, PX0)), yb, zu(j) + .30), (m(min(xf, PX0)), ya, zu(j) + .30)], (fc, 0, 0), gr)
        # ... and their sides over the seat rows (they were missing: one looked into a black hole between the rows and the ledges)
        x0 = min(xf, PX0)
        if x0 > xb:
            quad(w, [(m(xb), CY + s * V_ST, zu(j)), (m(x0), CY + s * V_ST, zu(j)), (m(x0), CY + s * V_ST, zu(j) + .30), (m(xb), CY + s * V_ST, zu(j) + .30)], (0, -s, 0), gr)
    quad(w, [(m(XU - T2), CY + s * V_ST, zu(0)), (m(XU), CY + s * V_ST, zu(0)), (m(XU), CY + s * V_ST, F2), (m(XU - T2), CY + s * V_ST, F2)], (0, -s, 0), K.pi('step'))
    for j in range(N2):                                                # (blocks' inner sides over the platform)
        xb, xf = XU - T2 * (j + 1), XU - T2 * j
        if j < 6:
            quad(w, [(m(xb), CY + s * V_ST, F2 - .5), (m(xf), CY + s * V_ST, F2 - .5), (m(xf), CY + s * V_ST, zu(j) + (.30 if xb < PX0 else 0)),
                     (m(xb), CY + s * V_ST, zu(j) + (.30 if xb < PX0 else 0))], (0, s, 0), gr)
    # platform
    p, q = sorted((m(PX0), m(PX1)))
    rect_h(w, p, ya, q, yb, F2, True, K.pi('step'))
    rect_h(w, p, ya, q, yb, F2 - .30, False, K.pi('white'))
    ye = CY + s * V_ST
    quad(w, [(m(PX1), ya, F2 - .85), (m(PX1), yb, F2 - .85), (m(PX1), yb, F2), (m(PX1), ya, F2)], (fc, 0, 0), K.pi('step'))
    quad(w, [(m(PX1 - .12), ya, F2 - .85), (m(PX1 - .12), yb, F2 - .85), (m(PX1 - .12), yb, F2 - .3), (m(PX1 - .12), ya, F2 - .3)], (-fc, 0, 0), K.pi('white'))
    p, q = sorted((m(PX1 - .12), m(PX1)))
    rect_h(w, p, ya, q, yb, F2 - .85, False, K.pi('step'))
    p, q = sorted((m(XU), m(PX1)))
    quad(w, [(p, ye, zl(8)), (q, ye, zl(8)), (q, ye, F2), (p, ye, F2)], (0, -s, 0), K.pi('step'))
    p, q = sorted((m(XU), m(XW)))                                       # a step from the walk behind the lower rows
    hbox(w, p, min(ye, ye - s * .32), zl(N1 - 1), q, max(ye, ye - s * .32), (zl(N1 - 1) + F2) / 2, K.pi('step'))
    level_rail(K, [(m(XW + .1), ye), (m(PX1 - .05), ye), (m(PX1 - .05), yw - s * .02)], F2)
    # the passage below: open to the entrance hall in the near corner by the stage, else ended by a red door
    if far or s < 0:
        x = m(9.2)
        mb, mi = K.put('white')
        quad(mb, [(x, ya, 0), (x, yb, 0), (x, yb, F2 - .3), (x, ya, F2 - .3)], (fc, 0, 0), mi)
        yc = (ya + yb) / 2
        leaves(K, 'x', 'y', x + fc * .035, yc - .62, yc + .62, 0.0, 2.1, K.C, 'door', 'doorframe', 0, False)
    p, q = sorted((m(9.2), m(X0 - .6)))
    rect_h(K.det['green'], p, ya, q, yb, 0.0, True)
    TI.area_light(K.C, 'gym_in', (m(12.5), (ya + yb) / 2, 3.6), .3, .3, 30)


def turned(K, build):
    """What build(K) adds, turned by 180 degrees about the hall's middle (into the opposite corner)."""
    M = Matrix.Translation((W, L, 0)) @ Matrix.Rotation(math.pi, 4, 'Z')
    mbs = lambda: [K.walls, K.fix, K.bars, K.furn, K.lines, *K.det.values(), *K.pics.values()]      # noqa: E731
    n0 = {id(mb): len(mb.bm.verts) for mb in mbs()}
    old = set(K.C.objects)
    build(K)
    for mb in mbs():
        for v in list(mb.bm.verts)[n0.get(id(mb), 0):]:
            v.co = M @ v.co
    for ob in set(K.C.objects) - old:
        ob.matrix_world = M @ ob.matrix_basis
        ob.matrix_basis = ob.matrix_world.copy()


def entrance(K):
    """The corner behind the near stand, on the side of the stage (GUESS; brown polished tiles from entrance_steps.jpg): the hall the
    owner's door A opens into, its way out to the court under the platform, and the corridor to the two ways in under the stand.
    Written for the opposite corner (x, y from 0) and put in its place by turned()."""
    w, wh = K.walls, K.pi('white')
    x0, x1, y0, y1, zt = WT, 9.2, WT, 6.4, 3.3
    ys = CY - V_ST                                                     # north side of the stand
    tl = K.det['tile']
    rect_h(tl, x0, y0, x1, y1, 0.0, True)
    rect_h(w, x0, y0, x1, y1, zt, False, K.pi('ceil'))
    rect_h(tl, 0.0, P.DOOR_A[0], WT, P.DOOR_A[1], 0.0, True)
    reveal(K, 'y', WT, -1, *P.DOOR_A, 0.0, P.DOOR_H, WT, 'doorframe', floor=False)
    c0, c1, ce = 9.45, 11.95, CY + V_VOM + .4                             # corridor
    zk = 2.62
    wall(K, 'white', 'y', x1, -1, y0, y1, 0.0, zt, [(y0, ys, 0.0, 2.9), (2.6, 5.4, 0.0, 2.4)])
    wall(K, 'white', 'x', y1, -1, x0, x1, 0.0, zt)
    rect_h(tl, x1, 2.6, c0, 5.4, 0.0, True)
    rect_h(tl, x1, y0, x1 + .02, ys, 0.0, True)
    for y, s in ((2.6, 1), (5.4, -1)):
        quad(w, [(x1, y, 0), (c0, y, 0), (c0, y, 2.4), (x1, y, 2.4)], (0, s, 0), wh)
    quad(w, [(x1, 2.6, 2.4), (c0, 2.6, 2.4), (c0, 5.4, 2.4), (x1, 5.4, 2.4)], (0, 0, -1), wh)
    # passage under the platform: ceiling of its east end, the wall's thickness
    quad(w, [(x1, ys, 0), (c0, ys, 0), (c0, ys, 2.9), (x1, ys, 2.9)], (0, -1, 0), wh)
    wall(K, 'white', 'y', x1 + .01, 1, y0, ys, 2.9, F2 - .3)
    # the corridor
    rect_h(tl, c0, ys + .25, c1, ce, 0.0, True)
    rect_h(w, c0, ys + .25, c1, ce, zk, False, K.pi('ceil'))
    wall(K, 'white', 'y', c0, 1, ys + .25, ce, 0.0, zk, [(2.6, 5.4, 0.0, 2.4)])
    holes = []
    for s in (-1, 1):
        a, b = sorted((CY + s * V_A1, CY + s * V_VOM))
        holes.append((a + .16, b - .16, 0.0, 2.08))
        rect_h(tl, c1, a + .16, XV - .14, b - .16, 0.0, True)
        for y, sg in ((a + .16, 1), (b - .16, -1)):
            quad(w, [(c1, y, 0), (XV - .14, y, 0), (XV - .14, y, 2.08), (c1, y, 2.08)], (0, sg, 0), wh)
        quad(w, [(c1, a + .16, 2.08), (XV - .14, a + .16, 2.08), (XV - .14, b - .16, 2.08), (c1, b - .16, 2.08)], (0, 0, -1), wh)
    wall(K, 'white', 'y', c1, -1, ys + .25, ce, 0.0, zk, holes)
    wall(K, 'white', 'x', ys + .25, 1, c0, c1, 0.0, zk)
    wall(K, 'white', 'x', ce, -1, c0, c1, 0.0, zk)
    f = K.fix
    for x, y, z in [(2.8, 3.4, zt), (6.6, 3.4, zt)] + [(10.7, y, zk) for y in (4.0, 9.0, 14.0, 19.0, 24.0, 28.0)]:
        f.box(x - .62, y - .16, z - .05, x + .62, y + .16, z - .004, K.pi('glow'))
        TI.area_light(K.C, 'gym_in', (x, y, z - .08), 1.1, .28, 42)
    e = .10                                                            # skirting
    for a, b, y, s in ((x0, x1, y1, -1), (x0, x1, y0, 1)):
        hbox(f, a, y, 0, b, y + s * .012, e, K.pi('dado'))
    for a, b, x, s in ((P.DOOR_A[1] + .1, y1, x0, 1), (5.4, y1, x1, -1), (5.5, ce, c0, 1)):
        hbox(f, x, a, 0, x + s * .012, b, e, K.pi('dado'))
    exit_plate(K, 'y', WT, 1, sum(P.DOOR_A) / 2, 2.55)


# ------------------------------------------------------------------ curtains
def drape(K, axis, c, side, t0, t1, z0, z1, amp=.075, key='curtain', step=.052, z1b=None):
    """A hanging cloth in folds from t0 to t1; the folds deepen and wander a little towards the hem. z1b: its top at t1."""
    f = K.fix_cloth
    z1b = z1 if z1b is None else z1b
    n = max(4, int((t1 - t0) / step))
    lv = [0, .03, .18, .36, .54, .72, .88, 1] if z1 - z0 > 3 else [0, .05, .35, .7, 1]
    ph, k1 = rng.uniform(0, 6), rng.uniform(1.35, 1.65)
    off = [math.sin(i * k1 + ph) * .7 + math.sin(i * .61 + ph * 2) * .5 for i in range(n + 1)]
    V = []
    for q in lv:
        r = []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n + .02 * q * math.sin(i * .45 + ph)
            zt = z1 + (z1b - z1) * i / n
            d = amp * (.55 + .5 * q) * off[i]
            z = zt + (z0 - zt) * q
            r.append(f.bm.verts.new((t, c + side * (.16 + d), z) if axis == 'x' else (c + side * (.16 + d), t, z)))
        V.append(r)
    nrm = Vector((0, side, 0)) if axis == 'x' else Vector((side, 0, 0))
    for a, b in zip(V, V[1:]):
        for i in range(n):
            q = [a[i], b[i], b[i + 1], a[i + 1]]
            fc = f.bm.faces.new(q)
            fc.normal_update()
            if fc.normal.dot(nrm) < 0:
                fc.normal_flip()
            fc.material_index, fc.smooth = K.pi(key), True


def curtains(K):
    for led in (True, False):
        c, side = (WT + .02, 1) if led else (L - WT - .02, -1)
        for k, x in enumerate(BAY):
            zb = 5.35 if not (led and k in (3, 4)) else 11.25
            if k in (0, 7):
                zb = 7.75
            for s in (-1, 1):
                a, b = sorted((x + s * 1.62, x + s * 2.72))
                drape(K, 'x', c, side, a, b, zb, zc(a) - .15, z1b=zc(b) - .15)
            if k in (1, 6) or (k == 4 and led) or (k in (3, 4) and not led):     # the ground-floor windows: drawn
                drape(K, 'x', c, side, x - 2.70, x - .08, .74, 3.95, .05)
                drape(K, 'x', c, side, x + .10, x + 2.70, .74, 3.95, .05)
            elif k == 3:
                drape(K, 'x', c, side, x - 2.72, x - 1.85, .74, 3.95, .06)
                drape(K, 'x', c, side, x + 1.75, x + 2.72, .74, 3.95, .06)
        n = 24
        pts = [Vector((WT + .3 + (W - 2 * WT - .6) * i / n, c + side * .17, zc(WT + .3 + (W - 2 * WT - .6) * i / n) - .13)) for i in range(n + 1)]
        for p, q in zip(pts, pts[1:]):
            bar(K.bars, p, q, .022, K.pi('steel'), 6)
    for far in (True, False):
        c, side = (WT + .02, 1) if far else (W - WT - .02, -1)
        zt = zc(0 if far else W) - .1
        for k, y in enumerate(YBAY):
            for s in (-1, 1):
                a, b = sorted((y + s * 1.92, y + s * 2.80))
                drape(K, 'y', c, side, a, b, (BZ1 + .15) if k in (0, 5) else zu(8) + .5, zt)
        bar(K.bars, (c + side * .17, WT + .3, zt + .02), (c + side * .17, L - WT - .3, zt + .02), .022, K.pi('steel'), 6)


# ------------------------------------------------------------------ the wall with the big screen, banners; things standing there
def screen_wall(K):
    f, bk = K.fix, K.pi('black')
    a, b, z0, z1 = CX - 6.95, CX + 6.95, 4.15, 11.10
    c = WT + .42                                                       # hung before the pilasters
    hbox(f, a, c, z0, b, c + .16, z1, bk)
    TI.screen_quad(K, 'led_gym_n', 'gym_led_north', 1.3, 'x', c + .165, 1, CX, (b - a) / 2 - .10, z0 + .10, z1 - .10)
    e = .10
    for r in ((a, b, z0, z0 + e), (a, b, z1 - e, z1), (a, a + e, z0 + e, z1 - e), (b - e, b, z0 + e, z1 - e)):
        hbox(f, r[0], c + .16, r[2], r[1], c + .20, r[3], bk)
    hbox(f, CX - .5, WT, 7.2, CX + .5, c, 7.8, bk)
    TI.area_light(K.C, 'gym_in', (CX, c + .4, 7.6), 12.5, 6.0, 60, rot=(-math.pi / 2, 0, 0))
    # the guard net over it (north_screen_close.jpg): a light frame with a mesh, a hand's breadth before the wall
    y, nz0, nz1 = c + .10, z1 + .05, zc(CX) - .45
    g = K.bars
    al = K.pi('alu')
    n = 6
    for i in range(n + 1):
        x = a + .7 + (b - a - 1.4) * i / n
        bar(g, (x, y, nz0), (x, y, nz1), .018, al)
    for z in (nz0, (nz0 + nz1) / 2, nz1):
        bar(g, (a + .7, y, z), (b - .7, y, z), .018, al)
    # the mesh itself: one see-through sheet, as on the courts' fence (as single wires it broke into dots from the hall and shimmered)
    K.pics['net'] = FB('gym_in_net', [court_edges.chain_mat()], K.C)
    court_edges.mesh_sheet(K.pics['net'], (a + .7, y), (b - .7, y), nz0, nz1)
    # the wire with the little cloth banners, from the first door bay to the near end
    yw = 1.25
    xa, xb = 18.2, W - PX1 - .2
    bar(g, (xa, yw, 3.95), (xb, yw, 3.95), .014, K.pi('inox'))
    for x in (xa, (xa + xb) / 2, xb):
        bar(g, (x, WT, 3.95), (x, yw, 3.95), .012, K.pi('inox'))
    mb = K.pic('gym_banners')
    n = int((xb - xa) / 1.32)
    for i in range(n):
        x, k = xa + .7 + i * 1.32, i % 5
        h, w = 1.45, .27
        dx = rng.uniform(-.02, .02)
        for s in (1, -1):
            yy = yw + s * .004
            q = [Vector((x + s * w, yy, 3.93 - h)), Vector((x - s * w, yy, 3.93 - h)), Vector((x - s * w, yy, 3.93)), Vector((x + s * w, yy, 3.93))]
            m = 4                                                      # hanging slightly bowed
            for r in range(m):
                za, zb = r / m, (r + 1) / m
                P0 = [q[0].lerp(q[3], za), q[1].lerp(q[2], za), q[1].lerp(q[2], zb), q[0].lerp(q[3], zb)]
                for v, zz in zip(P0, (za, za, zb, zb)):
                    v.y += .05 * math.sin(math.pi * (1 - zz)) * (1 - zz) + dx * (1 - zz)
                nrm = (P0[1] - P0[0]).cross(P0[2] - P0[0])
                uv = [(k / 5 + .004, za), ((k + 1) / 5 - .004, za), ((k + 1) / 5 - .004, zb), (k / 5 + .004, zb)]
                if nrm.y * s < 0:
                    P0, uv = P0[::-1], uv[::-1]
                sports.quad_uv(mb, P0, uv)
        hbox(f, x - w - .02, yw - .012, 3.92, x + w + .02, yw + .012, 3.945, K.pi('iron'))
    # a stack of exercise mats, a dark blue partition and poles beside the stand (north_wall_wide.jpg, north_screen_curtains.jpg)
    for i in range(7):
        t = rng.uniform(-.05, .05)
        hbox(K.furn, 44.0 + t, 1.2 + rng.uniform(-.04, .04), .10 * i + .003, 46.6 + t, 2.7, .10 * (i + 1) - .004, K.pi('matgreen' if i % 3 else 'beige'))
    for i in range(3):
        x = 12.6 + i * 1.25
        hbox(K.furn, x, .98, .06, x + 1.2, 1.03, 1.42, K.pi('navy'))
        hbox(K.furn, x + .1, .84, 0, x + .16, 1.17, .06, K.pi('iron'))
        hbox(K.furn, x + 1.04, .84, 0, x + 1.10, 1.17, .06, K.pi('iron'))


def hoop(K, x, y, d):
    """Mobile basketball stand; the board's face at (x, y), looking along d (+1 = to the stage). Base behind it (north_screen_close.jpg)."""
    f = K.fix
    nv, lb, bk = K.pi('navy'), K.pi('ltblue'), K.pi('black')
    Y = lambda t: y - d * t                                            # noqa: E731  (t metres behind the board)
    hbox(f, x - .55, Y(4.35), .06, x + .55, Y(2.25), .42, nv)
    hbox(f, x - .50, Y(4.25), .42, x + .50, Y(2.70), .45, bk)
    for a in (-.45, .45):
        for t in (2.5, 4.1):
            f.cyl((x + a - .03, Y(t), .06), (x + a + .03, Y(t), .06), .06, mat=bk, seg=10)
    # padded front, the column leaning in
    v = [(x - .28, 2.05), (x + .28, 2.05), (x + .28, 2.62), (x - .28, 2.62)]
    z0, z1, z2 = .06, .95, 2.35
    ring = [[(v[0][0] - .10, 2.02), (v[1][0] + .10, 2.02), (v[2][0] + .10, 2.72), (v[3][0] - .10, 2.72)], v, [(x - .19, 2.28), (x + .19, 2.28), (x + .19, 2.62), (x - .19, 2.62)]]
    for (ra, za), (rb, zb) in (((ring[0], z0), (ring[1], z1)), ((ring[1], z1), (ring[2], z2))):
        cc = Vector((x, Y(2.35), (za + zb) / 2))
        for i in range(4):
            j = (i + 1) % 4
            q = [Vector((ra[i][0], Y(ra[i][1]), za)), Vector((ra[j][0], Y(ra[j][1]), za)), Vector((rb[j][0], Y(rb[j][1]), zb)), Vector((rb[i][0], Y(rb[i][1]), zb))]
            cen = sum(q, Vector()) / 4
            quad(f, q, cen - cc, nv)
    quad(f, [(p[0], Y(p[1]), z2) for p in ring[2]], (0, 0, 1), nv)
    TI._pic_quad(K, 'gym_hoop', 'x', Y(2.035) + d * .012, [(x + d * .24, .30), (x - d * .24, .30), (x - d * .24, .78), (x + d * .24, .78)], d)
    # arms: a parallelogram of tubes up to the board
    top = 3.05 + .38
    for a in (-.17, .17):
        f.bar((x + a, Y(2.45), 2.25), (x + a, Y(2.55), 2.78), .06, .06, lb)
        f.bar((x + a, Y(2.55), 2.75), (x + a, Y(.50), top + .10), .075, .055, lb)
        f.bar((x + a, Y(3.55), .45), (x + a, Y(3.35), 2.30), .07, .07, lb)
        f.bar((x + a, Y(3.35), 2.28), (x + a, Y(2.55), 2.70), .07, .06, lb)
        f.bar((x + a, Y(3.35), 2.20), (x + a, Y(2.40), 1.95), .05, .05, lb)
        f.bar((x + a, Y(.50), top + .10), (x + a * 2.6, Y(.07), top + .52), .045, .045, lb)
        f.bar((x + a, Y(.50), top + .06), (x + a * 2.6, Y(.07), top - .30), .045, .045, lb)
    f.box(x - .20, min(Y(.44), Y(.56)), top + .0, x + .20, max(Y(.44), Y(.56)), top + .16, lb)
    # tempered-glass board 1.80 x 1.05, aluminium edge, white lines
    zb0, zb1 = 2.90, 3.95
    al, wh = K.pi('alu'), K.pi('cord')
    for r in ((x - .92, x + .92, zb0 - .02, zb0 + .02), (x - .92, x + .92, zb1 - .02, zb1 + .02), (x - .92, x - .88, zb0 + .02, zb1 - .02), (x + .88, x + .92, zb0 + .02, zb1 - .02)):
        hbox(f, r[0], Y(.05), r[2], r[1], Y(-.005), r[3], al)
    hbox(f, x - .88, Y(.030), zb0 + .02, x + .88, Y(.012), zb1 - .02, K.pi('clear'))
    for r in ((x - .295, x + .295, 3.05, 3.10), (x - .295, x + .295, 3.45, 3.50), (x - .295, x - .245, 3.10, 3.45), (x + .245, x + .295, 3.10, 3.45)):
        hbox(f, r[0], Y(.012), r[2], r[1], Y(.006), r[3], wh)
    hbox(f, x - .90, Y(.07), zb0 - .07, x + .90, Y(-.02), zb0 - .021, nv)                          # padding under the board
    # rim, net
    ry, rr, n = Y(-.375), .2286, 20
    pts = [Vector((x + rr * math.cos(2 * math.pi * i / n), ry + rr * math.sin(2 * math.pi * i / n), 3.05)) for i in range(n + 1)]
    for p, q in zip(pts, pts[1:]):
        bar(f, p, q, .010, K.pi('rim'), 6)
    hbox(f, x - .06, Y(.0), 2.98, x + .06, Y(-.15), 3.07, K.pi('rim'))
    k, rows_ = 12, 5
    R = []
    for i in range(rows_ + 1):
        t = i / rows_
        r, off = .222 + (.150 - .222) * t, (i % 2) * math.pi / k
        R.append([Vector((x + r * math.cos(2 * math.pi * j / k + off), ry + r * math.sin(2 * math.pi * j / k + off), 3.04 - .42 * t)) for j in range(k)])
    for i in range(rows_):
        for j in range(k):
            for q in (R[i + 1][j], R[i + 1][(j - 1) % k] if i % 2 == 0 else R[i + 1][(j + 1) % k]):
                bar(K.bars, R[i][j], q, .0035, K.pi('cord'), 3)


# ------------------------------------------------------------------ stage
SX0, SX1, SY0, SY1, SZ = 23.6, 37.2, 33.0, 38.45, 1.0


def lattice(K, x0, y0, x1, y1, z0, z1, step, r=.022, key='alu'):
    """A square lattice tower / beam between two corners (z up)."""
    b, mi = K.bars, K.pi(key)
    C4 = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for c in C4:
        bar(b, (*c, z0), (*c, z1), r, mi, 8)
    n = max(1, round((z1 - z0) / step))
    for i in range(n + 1):
        z = z0 + (z1 - z0) * i / n
        for p, q in zip(C4, C4[1:] + C4[:1]):
            bar(b, (*p, z), (*q, z), r * .6, mi, 5)
            if i < n:
                z2 = z0 + (z1 - z0) * (i + 1) / n
                p_, q_ = (p, q) if i % 2 else (q, p)
                bar(b, (*p_, z), (*q_, z2), r * .5, mi, 5)


def moving_head(K, x, y, z, up=False, yaw=0.0, tilt=.9):
    """Moving-head lamp hanging under (or standing on) a bar at z."""
    s = 1 if up else -1
    f, bk = K.fix, K.pi('black')
    f.box(x - .14, y - .12, min(z, z + s * .12), x + .14, y + .12, max(z, z + s * .12), bk)
    for a in (-.15, .15):
        f.box(x + a - .02, y - .05, min(z + s * .12, z + s * .40), x + a + .02, y + .05, max(z + s * .12, z + s * .40), bk)
    c = Vector((x, y, z + s * .36))
    d = Vector((math.cos(yaw) * math.sin(tilt), math.sin(yaw) * math.sin(tilt), s * math.cos(tilt)))
    f.cyl(c - d * .16, c + d * .20, .115, mat=bk, seg=12, r2=.10)
    f.cyl(c + d * .20, c + d * .215, .088, mat=K.pi('grille'), seg=12)


def par(K, x, y, z, d):
    f, bk = K.fix, K.pi('black')
    f.box(x - .015, y - .09, z - .14, x + .015, y + .09, z, bk)
    c = Vector((x, y, z - .20))
    d = Vector(d).normalized()
    f.cyl(c - d * .13, c + d * .13, .085, mat=bk, seg=12, r2=.105)
    f.cyl(c + d * .13, c + d * .137, .085, mat=K.pi('lampoff'), seg=12)


def line_array(K, x, y, z, yaw, n=6, hang=True, sc=1.0):
    """Curved column of loudspeakers, top at z."""
    f = K.fix
    c = Vector((x, y, z))
    ang = -.04
    fw = Vector((math.cos(yaw), math.sin(yaw), 0))
    sd = Vector((-fw.y, fw.x, 0))
    for i in range(n):
        up = Vector((0, 0, 1)) * math.cos(ang) + fw * math.sin(ang)
        out = fw * math.cos(ang) - Vector((0, 0, 1)) * math.sin(ang)
        h, w, d = .27 * sc, .62 * sc, .40 * sc
        o = c - up * h / 2
        M = Matrix(((out.x, sd.x, up.x, o.x), (out.y, sd.y, up.y, o.y), (out.z, sd.z, up.z, o.z), (0, 0, 0, 1)))
        f.boxm(M @ Matrix.Diagonal((d, w, h * .94, 1)), K.pi('speaker'))
        f.boxm(M @ Matrix.Translation((d / 2 + .004, 0, 0)) @ Matrix.Diagonal((.008, w * .9, h * .78, 1)), K.pi('grille'))
        c = c - up * h
        ang += .11 if hang else .0
    if hang:
        for a in (-.22, .22):
            bar(K.bars, Vector((x, y, z)) + sd * a * sc, (x, y, zc(x) + .05), .006, K.pi('iron'), 4)


def stage(K):
    w, f = K.walls, K.fix
    cp, sk = K.pi('carpet'), K.pi('skirt')
    rect_h(w, SX0, SY0, SX1, SY1, SZ, True, cp)
    n = 7                                                              # (the platform is made of modules: fine seams)
    for i in range(1, n):
        x = SX0 + (SX1 - SX0) * i / n
        hbox(K.bars, x - .004, SY0 + .02, SZ, x + .004, SY1 - .02, SZ + .003, K.pi('black'))
    hbox(f, SX0 - .01, SY0 - .015, SZ - .06, SX1 + .01, SY0, SZ + .004, K.pi('alu'))
    for x in (SX0, SX1):
        hbox(f, x - .008, SY0, SZ - .06, x + .008, SY1, SZ + .004, K.pi('alu'))
        s = -1 if x == SX0 else 1
        quad(w, [(x + s * .0, SY0, 0), (x + s * .0, SY1, 0), (x + s * .0, SY1, SZ - .06), (x + s * .0, SY0, SZ - .06)], (s, 0, 0), K.pi('black'))
        for i in range(5):
            y = SY0 + (SY1 - SY0) * i / 4
            bar(K.bars, (x + s * .02, min(max(y, SY0 + .05), SY1 - .05), 0), (x + s * .02, min(max(y, SY0 + .05), SY1 - .05), SZ - .06), .022, K.pi('alu'))
    n = int((SX1 - SX0) / .085)                                          # the red skirt in small pleats
    for i in range(n):
        xa, xb = SX0 + (SX1 - SX0) * i / n, SX0 + (SX1 - SX0) * (i + 1) / n
        da, db = .012 * math.sin(i * 2.1) + .012, .012 * math.sin((i + 1) * 2.1) + .012
        quad(f, [(xa, SY0 - .02 - da, .012), (xb, SY0 - .02 - db, .012), (xb, SY0 - .02, SZ - .02), (xa, SY0 - .02, SZ - .02)], (0, -1, 0), sk)
    quad(w, [(SX0, SY1, 0), (SX1, SY1, 0), (SX1, SY1, SZ), (SX0, SY1, SZ)], (0, 1, 0), K.pi('black'))
    # aluminium steps at both ends
    for x, s in ((SX1, 1), (SX0, -1)):
        ya, yb = 34.6, 35.9
        for k in range(4):
            z = SZ * (4 - k) / 5
            a, b = sorted((x + s * (.04 + .30 * k), x + s * (.04 + .30 * (k + 1))))
            hbox(w, a, ya, z - .04, b, yb, z, cp)
            hbox(f, a, ya - .03, z - .06, b, ya, z + .01, K.pi('alu'))
            hbox(f, a, yb, z - .06, b, yb + .03, z + .01, K.pi('alu'))
        for y in (ya - .015, yb + .015):
            f.bar((x + s * .02, y, SZ - .10), (x + s * 1.24, y, .10), .035, .06, K.pi('alu'))
            f.bar((x + s * 1.22, y, 0), (x + s * 1.22, y, .16), .035, .035, K.pi('alu'))
            f.bar((x + s * .62, y, 0), (x + s * .62, y, .56), .03, .03, K.pi('alu'))
    # plants along the front edge
    for i in range(9):
        x = SX0 + 1.0 + (SX1 - SX0 - 2.0) * i / 8
        plant(K, x + rng.uniform(-.06, .06), SY0 + .34, SZ, .30)
    lectern(K, SX1 - 1.55, SY0 + 1.25)
    # screen in its lattice frame
    ys, za, zb = 38.62, SZ + .15, 7.75
    a, b = SX0 + .02, SX1 - .02
    hbox(f, a, ys, za - .08, b, ys + .22, zb + .08, K.pi('black'))
    TI.screen_quad(K, 'led_gym_s', 'gym_led_stage', 1.3, 'x', ys - .005, -1, (a + b) / 2, (b - a) / 2 - .06, za, zb)
    hbox(f, a - .02, ys - .03, zb, b + .02, ys, zb + .09, K.pi('alu'))
    hbox(f, a - .02, ys - .03, za - .09, b + .02, ys, za, K.pi('alu'))
    TI.area_light(K.C, 'gym_in', ((a + b) / 2, ys - .35, (za + zb) / 2), 12.5, 5.8, 65, rot=(math.pi / 2, 0, 0))
    for x in (a - .72, b + .02):
        lattice(K, x, ys - .30, x + .70, ys + .40, 0.0, zb + .1, .70)
    bar(K.bars, (a - .72, ys + .1, zb + .30), (b + .72, ys + .1, zb + .30), .024, K.pi('alu'), 8)
    bar(K.bars, (a - .72, ys + .1, zb + .12), (b + .72, ys + .1, zb + .12), .024, K.pi('alu'), 8)
    for i in range(14):
        moving_head(K, a + .5 + (b - a - 1.0) * i / 13, ys + .1, zb + .30, True, -math.pi / 2 + rng.uniform(-.3, .3), rng.uniform(.5, 1.2))
    # loudspeakers standing at both corners
    for x, yw in ((SX0 - .62, -math.pi / 2 - .15), (SX1 + .62, -math.pi / 2 + .15)):
        hbox(K.furn, x - .36, SY0 + .05, .02, x + .36, SY0 + .85, .92, K.pi('speaker'))
        hbox(K.furn, x - .32, SY0 + .038, .07, x + .32, SY0 + .05, .87, K.pi('grille'))
        line_array(K, x, SY0 + .42, .94 + 4 * .27, yw, 4, False)


def plant(K, x, y, z, r):
    """Pot plant with arching leaves."""
    f = K.fix
    f.cyl((x, y, z), (x, y, z + .20), .10, mat=K.pi('pot'), seg=12, r2=.14)
    f.cyl((x, y, z + .185), (x, y, z + .20), .125, mat=K.pi('soil'), seg=10)
    for i in range(46):
        a, e = i * 2.39996 + rng.uniform(-.2, .2), rng.uniform(.30, 1.35)
        ln = r * rng.uniform(.85, 1.35)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        p = Vector((x, y, z + .20)) + d * .03
        q = p + d * ln + Vector((0, 0, -.22 * ln * math.cos(e)))
        m = p + d * ln * .55
        s = Vector((-d.y, d.x, 0)).normalized() * ln * .13
        CI.leaf4(f, p, m - s, q, m + s, K.pi('green'))


def lectern(K, x, y):
    """Dark red lectern with the school badge, facing the hall."""
    f, r = K.fix, K.pi('wood_r')
    z = SZ
    f.box(x - .30, y - .22, z, x + .30, y + .24, z + .07, r)
    f.box(x - .24, y - .16, z + .07, x + .24, y + .18, z + .98, r)
    f.box(x - .34, y - .26, z + .98, x + .34, y + .28, z + 1.05, r)
    f.bar((x, y - .20, z + 1.18), (x, y + .24, z + 1.07), .62, .03, r)
    bar(f, (x + .12, y, z + 1.1), (x + .06, y + .12, z + 1.42), .006, K.pi('iron'))
    mb = K.pics.get('badge')
    if mb is None:
        m = bpy.data.materials.get('school_badge')
        if m is None:                                                  # (the campus build has it from the gate)
            m = bpy.data.materials['detail_school_badge'].copy() if 'detail_school_badge' in bpy.data.materials else sports.panel_mat('school_badge').copy()
            m.name = 'school_badge'
        mb = K.pics['badge'] = FB('gym_in_badge', [m], K.C)
    c, s = Vector((x, y - .166, z + .62)), .155
    n = 28
    uvl = mb.bm.loops.layers.uv.get('detail') or mb.bm.loops.layers.uv.new('detail')
    vs = [mb.bm.verts.new(c + Vector((s * math.cos(2 * math.pi * i / n), 0, s * math.sin(2 * math.pi * i / n)))) for i in range(n)]
    fc = mb.bm.faces.new(vs)
    fc.normal_update()
    if fc.normal.y > 0:
        fc.normal_flip()
    for lp in fc.loops:
        d = lp.vert.co - c
        lp[uvl].uv = (.5 - d.x / s * .5, .5 + d.z / s * .5)


def truss(K, a, b, z, n, head, step=1.0):
    """Ladder truss between two points with its lamps, hung on cables; the cable basket at one end (stage_side_b.jpg)."""
    a, b = Vector((*a, z)), Vector((*b, z))
    ir = K.pi('black')
    up = Vector((0, 0, .36))
    d = (b - a)
    ln = d.length
    d.normalize()
    for o in (Vector(), up):
        bar(K.bars, a + o, b + o, .024, ir, 8)
    m = round(ln / step)
    for i in range(m + 1):
        p = a.lerp(b, i / m)
        bar(K.bars, p, p + up, .016, ir, 6)
    for i in range(n):
        p = a.lerp(b, (i + .5) / n)
        if head:
            moving_head(K, p.x, p.y, z - .02, False, math.atan2(CY - p.y, CX - p.x) + rng.uniform(-.3, .3), rng.uniform(.5, 1.0))
        else:
            par(K, p.x, p.y, z - .02, (rng.uniform(-.15, .15), .55, -.75))
    for t in (.10, .5, .90):
        p = a.lerp(b, t)
        bar(K.bars, p + up, Vector((p.x, p.y, zc(p.x))), .006, ir, 4)
    p = a.lerp(b, .93)                                                 # basket and the coil of cable
    for h, r in ((-.15, .16), (.12, .20), (.40, .24)):
        pts = [p + Vector((r * math.cos(t), r * math.sin(t), h)) for t in [math.pi / 4 + math.pi / 2 * i for i in range(5)]]
        for q0, q1 in zip(pts, pts[1:]):
            bar(K.bars, q0, q1, .008, ir, 4)
    for i in range(4):
        t = math.pi / 4 + math.pi / 2 * i
        bar(K.bars, p + Vector((.16 * math.cos(t), .16 * math.sin(t), -.15)), p + Vector((.24 * math.cos(t), .24 * math.sin(t), .40)), .008, ir, 4)
    for i in range(7):
        t0 = rng.uniform(0, 6.28)
        r, h = rng.uniform(.13, .30), rng.uniform(.35, .75)
        pts = [p + Vector((r * math.cos(t0) * math.sin(q), r * math.sin(t0) * math.sin(q), .2 + h * math.sin(q * .5 + .4) * (1 if q < 3.1 else .9))) for q in [math.pi * 2 * k / 10 for k in range(11)]]
        for q0, q1 in zip(pts, pts[1:]):
            bar(K.bars, q0, q1, .011, ir, 5)
    bar(K.bars, p + Vector((0, 0, .5)), Vector((p.x + .2, p.y, zc(p.x) + .4)), .014, ir, 5)


def rigging(K):
    for y in (26.6, 29.0, 31.4, 33.8):
        truss(K, (18.0, y), (35.8, y), 9.8, 9, False)
    for x in (17.0, W - 17.0):
        truss(K, (x, 14.6), (x, 6.6), 9.9, 6, True)
    for x, y in ((21.5, 8.2), (W - 21.5, 8.2), (21.5, 31.0), (W - 21.5, 31.0)):
        line_array(K, x, y, zc(x) - .9, math.atan2(CY - y, (4 if x < CX else W - 4) - x))
    for x, y in ((9.5, 13.4), (9.5, 27.0), (W - 9.5, 13.4), (W - 9.5, 27.0)):
        line_array(K, x, y, zc(x) - 1.6, 0 if x > CX else math.pi, 5, True, .72)


# ------------------------------------------------------------------ daylight
def daylight(K):
    """Soft sky light at the windows (helps the sampling; the sun itself comes in through the real openings)."""
    g = 9.0                                                           # watts per square metre of glass
    for led in (True, False):
        for x0, x1, z0, z1, *_ in P.windows_ns(led):
            y, r = (WT - .06, math.pi / 2) if led else (L - WT + .06, -math.pi / 2)
            k = .55 if z0 < 1 else 1.0
            TI.area_light(K.C, 'gym_in', ((x0 + x1) / 2, y, (z0 + z1) / 2), x1 - x0, z1 - z0, g * k * (x1 - x0) * (z1 - z0), rot=(r, 0, 0))
    for far in (True, False):
        for y0, y1, z0, z1 in P.windows_ew(far):
            x, r = (WT - .06, -math.pi / 2) if far else (W - WT + .06, math.pi / 2)
            TI.area_light(K.C, 'gym_in', (x, (y0 + y1) / 2, (z0 + z1) / 2), z1 - z0, y1 - y0, g * (y1 - y0) * (z1 - z0), rot=(0, r, 0))


def build(C, zb):
    K = Kit(C)
    K.fix_cloth = K.bars                                               # (curtains: their folds are fine enough already)
    TI.LAMP_RGB, keep = (1.0, .97, .92), TI.LAMP_RGB
    shell(K)
    roof(K)
    court(K)
    rows(K, lambda x: x)
    rows(K, lambda x: W - x)
    turned(K, entrance)
    curtains(K)
    screen_wall(K)
    hoop(K, CX, CY - 14.0 + 1.2, 1)
    hoop(K, 21.4, 32.4, -1)
    stage(K)
    rigging(K)
    daylight(K)
    TI.LAMP_RGB = keep
    seats = K.finish(P.world_in(plaza.D['gym_bridge'], zb))
    bpy.context.scene['gym_seats'] = json.dumps(seats)
    Mw = P.world_in(plaza.D['gym_bridge'], zb)                            # the web's inside test: origin, the way of x, size
    bpy.context.scene['gym_frame'] = json.dumps({'o': list(Mw.translation), 'x': [Mw[0][0], Mw[1][0]], 'w': W, 'l': L, 'holes': P.openings()})
    CI.glass_from_inside('gym_window_glass')
