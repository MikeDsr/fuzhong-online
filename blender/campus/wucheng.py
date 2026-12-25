"""五城路, the buildings along its north side: 国际教育中心 (dierketang), 2号 and 1号学生公寓 (dorm2, dorm1), from the owner's
photos of the road (refs/wucheng_road/east_part_summer.jpg, east_part_winter_video.jpg, road_east.jpg) and of the
dormitories (refs/dorm/story_dorm2_front.jpg, story_wucheng_colonnade.jpg; 2026-12-23).

What the photos show: all of them are clad in big rough light tiles (warm, slightly pink grey, dark joints: tex tile_dorm);
plain rectangular windows set back in the wall, dark frames, no bands between the storeys.
  1号: no colonnade; twelve big windows a storey; at its west end two narrow columns, the stair's windows (half a storey
    lower than the others) and a slim one level with the floors, a door under it; rain pipes, loose cables, a wall box.
  2号: two window columns at the east end, then a part that stands 1.6 m further out with three wider ones, thin pipes
    between them and a parapet 1 m higher; west of it the long wall over a colonnade. The way in is beside the
    projecting part, up steps, under a flat ledge.
  国际教育中心: light tiles at both ends, the middle set back, in pink tiles with light piers, over a ground floor with
    pillars and a dark door up five steps.
The dormitories' plan (window columns, storeys) is dorm_plan.py, shared with their inside (dorm_in.py). The strip in front
(kerb, hedge, trees) is in layout_plaza.py (WU_*), the trees in trees.py (huai, strp, strpr).

GUESSES: the 2号 west of its projecting part above the colonnade, the 国际教育中心's window sizes and spacing (by eye), the
ends of the buildings, everything on the side of 十里店南街.
"""
import math
import random
from mathutils import Vector
from cbuild import MB, mat
import plaza
import dorm_plan as DP
from teach_old import face_n, surface, weld

Z = Vector((0, 0, 1))
# id: storey height, window spacing / width / height / sill over the floor, colonnade depth, door (x), the pink middle (from, to,
# how far set back); the dormitories: dorm_plan.py
FRONTS = {
    'dierketang': dict(fh=3.8, sp=3.3, ww=1.7, wh=2.1, sill=0.95, depth=1.4, door=-29.31, pink=(7.92, 17.82, 1.1)),
    'dorm2': DP.D2, 'dorm1': DP.D1,
}
PIL = 0.48                  # pillars
FLOOR = 0.15                # the colonnade's floor
SET = 0.17                  # windows set back


class Face:
    """Wall plane from p to q, seen from outside with p on the left: P(a, z, d) with d > 0 = outside."""

    def __init__(self, p, q):
        self.o = Vector((*p, 0.0))
        self.u = (Vector((*q, 0.0)) - self.o)
        self.L = self.u.length
        self.u.normalize()
        self.n = self.u.cross(Z)

    def P(self, a, z, d=0.0):
        return self.o + self.u * a + self.n * d + Z * z

    def a_x(self, x):
        return (x - self.o.x) / self.u.x


def materials():
    return {
        'tile': plaza.detail_mat('tile_dorm', 0.75),
        'pink': plaza.detail_mat('tile_pink', 0.75),
        'granite': plaza.detail_mat('granite', 0.7),
        'plain': mat('wuc_tile_plain', (0.49, 0.465, 0.445), rough=0.75),       # reveals: the tile's mean colour
        'frame': mat('wuc_frame', (0.055, 0.062, 0.062), rough=0.45),
        'ledge': mat('wuc_ledge', (0.60, 0.575, 0.53), rough=0.7, var=0.3, var_scale=2.0, dark=0.88),
        'pipe': mat('wuc_pipe', (0.60, 0.60, 0.58), rough=0.5),
        'plain_p': mat('wuc_tile_plain_pink', (0.45, 0.30, 0.30), rough=0.75),
        'panel': mat('wuc_panel', (0.10, 0.135, 0.18), rough=0.5),                 # the blue-grey panel low on the 1号
        'door': mat('wuc_door', (0.035, 0.036, 0.040), rough=0.35),
        'inox': mat('wuc_inox', (0.55, 0.56, 0.57), rough=0.3, metal=0.8),
        'cable': mat('wuc_wire', (0.35, 0.34, 0.33), rough=0.6),
        'pane_l': mat('wuc_pane_light', (0.23, 0.265, 0.27), rough=0.25, var=0.5, var_scale=3.0, dark=0.7),   # a light curtain behind the glass
        'pane_b': mat('wuc_pane_blue', (0.055, 0.10, 0.19), rough=0.25, var=0.5, var_scale=5.0, dark=0.6),    # the dark blue ones
    }


def is_front(a, c):
    """An edge of the (CCW) outline that this module builds: the road side and the two ends."""
    d = Vector((c[0] - a[0], c[1] - a[1]))
    n = Vector((d.y, -d.x)).normalized()
    return n.y > 0.5 and min(a[1], c[1]) > 10 or abs(n.x) > 0.5 and max(a[1], c[1]) > 12


def _box(mb, F, a0, a1, z0, z1, d0, d1, m, skip=''):
    """Box in the wall's frame. skip: faces left out (u top, d bottom, l, r, b back = towards the wall, f front)."""
    P = F.P
    for k, pts, n in (('f', [(a0, z0, d1), (a1, z0, d1), (a1, z1, d1), (a0, z1, d1)], F.n),
                      ('b', [(a0, z0, d0), (a1, z0, d0), (a1, z1, d0), (a0, z1, d0)], -F.n),
                      ('l', [(a0, z0, d0), (a0, z0, d1), (a0, z1, d1), (a0, z1, d0)], -F.u),
                      ('r', [(a1, z0, d0), (a1, z0, d1), (a1, z1, d1), (a1, z1, d0)], F.u),
                      ('u', [(a0, z1, d0), (a1, z1, d0), (a1, z1, d1), (a0, z1, d1)], Z),
                      ('d', [(a0, z0, d0), (a1, z0, d0), (a1, z0, d1), (a0, z0, d1)], -Z)):
        if k not in skip:
            face_n(mb, [P(*p) for p in pts], n, m)


PANES = None                                                # the MB of the building being made: [light curtain, blue curtain]


def _behind(F, h, g):
    """What shows behind the glass, no two windows alike (refs/dorm/story_dorm2_front.jpg): a curtain drawn over a sash or part
    of it, a light transom, or nothing. Single-sided, a hair before the glass: from the room one looks out through it."""
    r = random.Random(f"{F.P(h['a0'], h['z0'], 0)[0]:.1f}|{h['z0']:.1f}|{h['a0']:.1f}")
    a0, a1, z0, z1 = h['a0'] + 0.05, h['a1'] - 0.05, h['z0'] + 0.05, h['z1'] - 0.05
    m, zt = h['a0'] + (h['a1'] - h['a0']) * h.get('ms', 0.5), h['z1'] - 0.5
    q = r.random()
    if q < 0.34:
        return
    k = 0 if r.random() < 0.68 else 1

    def pane(b0, b1, y0, y1, kind):                          # gathered cloth: narrow strips, turned a little to and fro
        n = max(2, round((b1 - b0) / 0.06))
        for i in range(n):
            c0, c1 = b0 + (b1 - b0) * i / n, b0 + (b1 - b0) * (i + 1) / n
            d0, d1 = (0.003, 0.016) if i % 2 else (0.016, 0.003)
            face_n(PANES, [F.P(c0, y0, g + d0), F.P(c1, y0, g + d1), F.P(c1, y1, g + d1), F.P(c0, y1, g + d0)], F.n, kind)
    if q < 0.80:
        s0, s1 = (a0, m) if r.random() < 0.5 else (m, a1)
        w = (s1 - s0) * r.choice((0.45, 0.7, 1.0))
        s0, s1 = (s0, s0 + w) if s0 == a0 else (s1 - w, s1)
        pane(s0, s1, z0, zt, k)
        if r.random() < 0.6:
            pane(s0, s1, zt, z1, k)
    else:                                                    # both drawn to the sides
        for s0, s1 in ((a0, a0 + r.uniform(0.18, 0.4)), (a1 - r.uniform(0.18, 0.4), a1)):
            pane(s0, s1, z0, z1, k)


def _window(fr, gl, F, h, door=False, mats=(0, 1)):
    """Reveals (plain), glass, a dark frame. d0 = the wall's own plane."""
    a0, a1, z0, z1, d0 = h['a0'], h['a1'], h['z0'], h['z1'], h.get('d', 0.0)
    g = d0 - SET
    P = F.P
    for p, q, n in (((a0, z0), (a0, z1), F.u), ((a1, z0), (a1, z1), -F.u), ((a0, z1), (a1, z1), -Z), ((a0, z0), (a1, z0), Z)):
        face_n(fr, [P(*p, d0), P(*q, d0), P(*q, g), P(*p, g)], n, 3 if h.get('pink') else mats[0])
    face_n(gl, [P(a0, z0, g), P(a1, z0, g), P(a1, z1, g), P(a0, z1, g)], F.n, 0)
    w = 0.055

    def bar(b0, b1, y0, y1, t=0.05):
        _box(fr, F, b0, b1, y0, y1, g, g + t, mats[1], 'b')
    bar(a0, a0 + w, z0, z1)
    bar(a1 - w, a1, z0, z1)
    bar(a0 + w, a1 - w, z1 - w, z1)
    if not door:
        bar(a0 + w, a1 - w, z0, z0 + w)
    m = a0 + (a1 - a0) * h.get('ms', 0.5)                    # (dormitories: in line with the inner window's mullion)
    zt = z1 - (0.5 if not door else 0.55)
    if not door:
        _behind(F, h, g)
        s0, s1 = (a0 + w, m + 0.02) if h.get('ms', 0.5) >= 0.5 else (m - 0.02, a1 - w)     # the sliding sash, in the outer track
        y0, y1, e = z0 + w, z1 - 0.525, 0.042
        for q in ((s0, s0 + e, y0, y1), (s1 - e, s1, y0, y1), (s0 + e, s1 - e, y0, y0 + e), (s0 + e, s1 - e, y1 - e, y1)):
            _box(fr, F, *q, g + 0.03, g + 0.075, mats[1], 'b')
    bar(a0 + w, a1 - w, zt - 0.025, zt + 0.025, 0.045)
    bar(m - 0.028, m + 0.028, z0 + (0 if door else w), zt - 0.025, 0.045)
    if door:                                                # two leaves with their stiles, foot rails and pulls
        for s0, s1 in ((a0 + w, m - 0.028), (m + 0.028, a1 - w)):
            bar(s0, s0 + 0.07, z0, zt - 0.025, 0.04)
            bar(s1 - 0.07, s1, z0, zt - 0.025, 0.04)
            bar(s0 + 0.07, s1 - 0.07, z0, z0 + 0.14, 0.04)
        for s in (-0.13, 0.13):
            _box(fr, F, m + s - 0.012, m + s + 0.012, z0 + 0.85, z0 + 1.25, g + 0.06, g + 0.085, 2)


def pillar_run(W, tr, F, e0, e1, ztop, D, step, clear=(), floor=True):
    """Colonnade e0..e1: paved floor, square pillars, beam, light ledge. clear: [(a0, a1)] kept free of pillars."""
    zb = ztop - 0.62
    if floor:
        _box(W, F, e0, e1, 0.0, FLOOR, 0.0, D + 0.12, 1, 'bd')
    k = max(1, round((e1 - e0 - PIL) / step))
    for i in range(k + 1):
        c = e0 + PIL / 2 + (e1 - e0 - PIL) * i / k
        if any(a - PIL / 2 < c < b + PIL / 2 for a, b in clear):
            continue
        _box(W, F, c - PIL / 2, c + PIL / 2, FLOOR if floor else 0.0, zb, D - PIL, D, 0, 'ud')
    _box(W, F, e0, e1, zb, ztop, D - PIL, D, 0, 'ud')
    _box(tr, F, e0 - 0.07, e1 + 0.07, ztop, ztop + 0.12, 0.0, D + 0.09, 0, 'b')
    face_n(tr, [F.P(e0, zb, D - PIL), F.P(e1, zb, D - PIL), F.P(e1, zb, D), F.P(e0, zb, D)], -Z, 0)


def steps(W, F, a0, a1, z, d0, land, n, tread=0.30):
    """Granite steps: a landing `land` deep at height z before the door, then n risers down to the ground, outwards."""
    for i in range(n):
        zt = z * (n - i) / n
        _box(W, F, a0 - 0.0, a1 + 0.0, 0.0, zt, d0 if i == 0 else d0 + land + tread * (i - 1), d0 + land + tread * i, 1,
             'bd' if i == 0 else 'bd')


def front(T, M, W, fr, gl, tr, F, H, floors, t):
    """国际教育中心."""
    fh, D = t['fh'], t['depth']
    top = H + 0.9
    door = F.a_x(t['door'])
    p0, p1, back = t['pink']
    zf = [0.0 if k == 0 else 0.6 + k * fh for k in range(floors)]
    ztop = 0.6 + fh - 0.02
    n = int((F.L - 1.2) // t['sp'])
    cols = [F.L / 2 + (i - (n - 1) / 2) * t['sp'] for i in range(n)]
    ZD = 0.75                                               # the door's floor, five steps up
    for a0, a1, pink in ((0.0, p0, False), (p0, p1, True), (p1, F.L, False)):
        cs = [c for c in cols if a0 < c < a1]
        low = [dict(a0=c - t['ww'] / 2, a1=c + t['ww'] / 2, z0=FLOOR + t['sill'], z1=FLOOR + t['sill'] + t['wh'])
               for c in cs if not (pink and abs(c - door) < 1.0 + t['ww'] / 2 + 0.2)]
        if pink:
            low.append(dict(a0=door - 0.95, a1=door + 0.95, z0=ZD, z1=3.15, door=True))
        up = [dict(a0=c - t['ww'] / 2, a1=c + t['ww'] / 2, z0=zf[k] + t['sill'], z1=zf[k] + t['sill'] + t['wh'],
                   d=-back if pink else 0.0, pink=pink) for c in cs for k in range(1, floors)]
        surface(W, F, a0, a1, FLOOR, ztop, low, 0, d=0.0, nrm=F.n)
        surface(W, F, a0, a1, ztop, top, up, 2 if pink else 0, d=-back if pink else 0.0, nrm=F.n)
        for h in low + up:
            _window(fr, gl, F, h, h.get('door', False))
        if pink:                                            # light piers between the window columns, its two cheeks
            for a in [(x + y) / 2 for x, y in zip(cs, cs[1:])]:
                _box(W, F, a - 0.42, a + 0.42, ztop, top, -back, -back + 0.12, 0, 'bud')
            for a, n_ in ((a0, F.u), (a1, -F.u)):
                face_n(W, [F.P(a, ztop, -back), F.P(a, ztop, 0.0), F.P(a, top, 0.0), F.P(a, top, -back)], n_, 0)
            face_n(tr, [F.P(a0, ztop + 0.01, -back), F.P(a1, ztop + 0.01, -back), F.P(a1, ztop + 0.01, 0.0), F.P(a0, ztop + 0.01, 0.0)], Z, 0)
            _box(tr, F, a0, a1, top, top + 0.1, -back - 0.3, -back + 0.06, 0)
        else:
            _box(tr, F, a0, a1, top, top + 0.1, -0.3, 0.06, 0)
    pillar_run(W, tr, F, 0.25, F.L - 0.25, ztop, D, t['sp'], clear=[(door - 1.0, door + 1.0)])
    steps(W, F, door - 1.35, door + 1.35, ZD, 0.0, 1.0, 5)


def end(T, W, fr, gl, F, H, floors, t, k0, windows):
    """An end wall: tiles, a column of corridor windows in the middle (GUESS)."""
    hs = []
    if windows:
        for k in range(k0, floors):
            z0 = 0.6 + k * t['fh'] + 0.95
            hs.append(dict(a0=F.L / 2 - 0.75, a1=F.L / 2 + 0.75, z0=z0, z1=z0 + 1.5))
    surface(W, F, 0.0, F.L, 0.0, H + 0.9, hs, 0, d=0.0, nrm=F.n)
    for h in hs:
        _window(fr, gl, F, h)


# ------------------------------------------------------------------ the two dormitories (dorm_plan.py)
def _hole(c, w, z0, z1, **k):
    return dict(a0=c - w / 2, a1=c + w / 2, z0=z0, z1=z1, **{'ms': 0.62, **k})


def dorm(M, C, S):
    """A whole dormitory block: hollow (the inside is dorm_in.py), openings where the plan has them."""
    global PANES
    T, B, zs, i_ = materials(), S['fr'], S['z'], S['id']
    two = i_ == 'dorm2'
    nf, top, L, D = S['floors'], S['top'], B.L, DP.D
    W = MB(f'wuc_{i_}_front', [T['tile'], T['granite']], C)
    fr = MB(f'wuc_{i_}_frames', [T['plain'], T['frame'], T['pipe'], T['panel'], T['door'], T['inox'], T['cable'],
                                 M['cream'], M['winframe'], M['sill']], C)
    gl = MB(f'wuc_{i_}_glass', [M['glass']], C)
    tr = MB(f'wuc_{i_}_ledges', [T['ledge'], M['roof'], M['cream'], M['plinth']], C)
    PANES = MB(f'wuc_{i_}_panes', [T['pane_l'], T['pane_b']], C)
    F = Face(B.P(0, 0), B.P(L, 0))
    ww, zs0, zs1 = DP.WIN
    # ---- the front (五城路)
    bay = S.get('bay')
    hs, deep = [], []
    for c, kind in S['south']:
        for k in range(nf):
            z = zs[k]
            if kind == 'b':
                deep.append(_hole(c, DP.WIN_B[0], z + DP.WIN_B[1], z + DP.WIN_B[2], d=bay[2]))
            elif kind == 's':                               # stair: windows on the half landings, the top one raised
                if k:
                    a, b = DP.STW[1:] if k < nf - 1 else (1.06, 2.36)
                    hs.append(_hole(c, DP.STW[0], z + a, z + b))
            elif kind == 'w':
                hs.append(_hole(c, S['win_w'], z + zs0, z + zs1))
            elif kind == 'e' and k == 0:
                hs.append(_hole(c, 1.80, z, z + 2.45, open=True))
            else:
                hs.append(_hole(c, ww, z + zs0, z + zs1))
    if not two:                                              # column B: slim windows, the door below them
        c, w, a, b = S['hall_win']
        hs += [_hole(c, w, zs[k] + a, zs[k] + b) for k in range(1, nf)] + [_hole(c, 1.06, zs[0], zs[0] + 2.2, open=True)]
    pieces = [(0.0, bay[0]), (bay[1], L)] if two else [(0.0, L)]
    for a0, a1 in pieces:
        surface(W, F, a0, a1, 0.0, top, [h for h in hs if a0 < (h['a0'] + h['a1']) / 2 < a1], 0, d=0.0, nrm=F.n)
        _box(tr, F, a0, a1, top, top + 0.1, -0.3, 0.06, 0)
    for h in hs:
        if h.get('open'):                                    # a doorway: its reveals (the leaves: doors())
            for p, q, n in (((h['a0'], h['z0']), (h['a0'], h['z1']), F.u), ((h['a1'], h['z0']), (h['a1'], h['z1']), -F.u),
                            ((h['a0'], h['z1']), (h['a1'], h['z1']), -Z)):
                face_n(fr, [F.P(*p, 0.0), F.P(*q, 0.0), F.P(*q, -DP.WO), F.P(*p, -DP.WO)], n, 0)
            _box(W, F, h['a0'], h['a1'], h['z0'] - 0.2, h['z0'], -DP.WO, 0.0, 1, 'dblr')
        else:
            _window(fr, gl, F, h)
    if two:
        b0, b1, out = bay
        t2 = top + 1.0
        surface(W, F, b0, b1, 0.0, t2, deep, 0, d=out, nrm=F.n)
        for h in deep:
            _window(fr, gl, F, h)
        for a, n_ in ((b0, -F.u), (b1, F.u)):
            face_n(W, [F.P(a, 0.0, 0.0), F.P(a, 0.0, out), F.P(a, t2, out), F.P(a, t2, 0.0)], n_, 0)
            face_n(W, [F.P(a, top, -1.4), F.P(a, top, 0.0), F.P(a, t2, 0.0), F.P(a, t2, -1.4)], n_, 0)
        face_n(W, [F.P(b0, top, -1.4), F.P(b1, top, -1.4), F.P(b1, t2, -1.4), F.P(b0, t2, -1.4)], -F.n, 0)
        _box(tr, F, b0 - 0.04, b1 + 0.04, t2, t2 + 0.1, -1.44, out + 0.05, 0)
        cb = [c for c, k in S['south'] if k == 'b']
        for a, d, zt in ([((x + y) / 2, out, t2 - 0.5) for x, y in zip(cb, cb[1:])] + [(b0 - 0.16, 0.0, top - 0.3), (b1 + 0.16, 0.0, top - 0.3)]):
            _pipe(fr, F, a, d, 0.3 if d else 4.4, zt)
        ztop = zs[1] - 0.12
        ec = next(c for c, k in S['south'] if k == 'e')
        pillar_run(W, tr, F, 0.25, b0 - 0.02, ztop, 1.6, 3.6)
        # the way in: beside the projecting part, up steps, under the flat ledge on square pillars
        pillar_run(W, tr, F, b1 + 0.02, L - 0.15, ztop, 1.6, 3.6, clear=[(ec - 1.0, ec + 1.0)])
        steps(W, F, ec - 1.5, ec + 1.5, zs[0], 0.0, 1.35, 7)
        for a in (ec - 1.42, ec + 1.42):                     # handrails
            _rail(fr, F, a, zs[0], 1.35, 7)
    else:
        # the west end's lowest stair window is a blue-grey panel; two rain pipes, one at the joint; a grey box, a loose cable
        c = S['stair'][0] / 2 + S['stair'][1] / 2
        _box(fr, F, c - 0.71, c + 0.71, zs[0] + 0.03, zs[0] + 1.11, 0.0, 0.03, 3, 'b')
        for a in (0.10, 5.98, 6.16):
            _pipe(fr, F, a, 0.0, 0.25, top - 0.25)
        steps(W, F, S['hall_win'][0] - 0.85, S['hall_win'][0] + 0.85, zs[0], 0.0, 1.0, 3)
        _box(fr, F, 13.05, 13.45, 4.45, 5.15, 0.0, 0.20, 2, 'b')
        _box(fr, F, 12.05, 12.5, 4.30, 4.44, 0.0, 0.02, 2, 'b')
        fr.cyl(F.P(11.7, 3.55, 0.0), F.P(11.7, 3.50, 0.22), 0.045, mat=2, seg=8)              # camera
        pts = [(5.0, 3.35), (6.3, 3.28), (9.0, 3.20), (11.7, 3.30), (12.9, 3.42), (13.2, 4.45)]
        _wire(fr, F, pts)
    # ---- the ends: a corridor window on every floor (the 2号's east end: above the 1号's roof only)
    tc = (DP.TC0 + DP.TC1) / 2
    for a, b, k0 in ((B.P(L, 0), B.P(L, D), 5 if two else 0), (B.P(0, D), B.P(0, 0), 0 if two else nf)):
        E = Face(a, b)
        c = tc if a == B.P(L, 0) else D - tc
        es = [_hole(c, 1.5, zs[k] + 0.9, zs[k] + 2.35, ms=0.62 if a == B.P(L, 0) else 0.38) for k in range(k0, nf)]
        surface(W, E, 0.0, D, 0.0, top, es, 0, d=0.0, nrm=E.n)
        for h in es:
            _window(fr, gl, E, h)
        _box(tr, E, 0.0, D, top, top + 0.1, -0.3, 0.06, 0)
        if two and k0:
            _wire(fr, E, [(0.4, top - 1.0), (2.6, top - 4.4), (4.8, top - 6.2), (6.2, top - 6.6)])
    # ---- towards 十里店南街: plain (GUESS), as before: cream plaster, storey bands, light frames
    N = Face(B.P(L, D), B.P(0, D))
    ns = []
    for c, kind in S['north']:
        for k in range(nf):
            a, b, w = zs0, zs1, ww
            if kind == 's':
                if not k:
                    continue
                w, a, b = DP.STW if k < nf - 1 else (DP.STW[0], 1.06, 2.36)
            ns.append(_hole(L - c, w, zs[k] + a, zs[k] + b))
    surface(tr, N, 0.0, L, 0.0, 0.6, [], 3, d=0.0, nrm=N.n)
    surface(tr, N, 0.0, L, 0.6, top, ns, 2, d=0.0, nrm=N.n)
    for k in range(1, nf + 1):
        z = zs[k] - 0.16
        cuts = [h for h in ns if h['z0'] < z + 0.09 and h['z1'] > z - 0.09]
        a = 0.0
        for h in sorted(cuts, key=lambda q: q['a0']) + [None]:
            e = h['a0'] - 0.05 if h else L
            _box(tr, N, a, e, z - 0.09, z + 0.09, 0.0, 0.07, 2, 'b')
            a = h['a1'] + 0.05 if h else L
    for h in ns:
        _window(fr, gl, N, h, mats=(7, 8))
        _box(fr, N, h['a0'] - 0.1, h['a1'] + 0.1, h['z0'] - 0.10, h['z0'] - 0.02, 0.0, 0.12, 9, 'b')
    _box(tr, N, 0.0, L, top, top + 0.1, -0.3, 0.06, 0)
    # ---- roof and the parapet's inner faces
    zr = zs[-1] + 0.02
    face_n(tr, [F.P(0, zr, 0), F.P(L, zr, 0), F.P(L, zr, -D), F.P(0, zr, -D)], Z, 1)
    for a, b, n_ in ((F.P(0, zr, -0.25), F.P(L, zr, -0.25), -F.n), (F.P(0, zr, -D + 0.25), F.P(L, zr, -D + 0.25), F.n),
                     (F.P(0.25, zr, 0), F.P(0.25, zr, -D), F.u), (F.P(L - 0.25, zr, 0), F.P(L - 0.25, zr, -D), -F.u)):
        up = Z * (top - zr)
        face_n(tr, [a, b, b + up, a + up], n_, 2)
    weld(W)
    plaza.detail_uv(W)
    for mb in (W, fr, gl, tr, PANES):
        mb.finish(recalc=False)
    # ---- the front doors (live, so campus and inside share them)
    if two:
        ec = next(c for c, k in S['south'] if k == 'e')
        _leaf(T, M, C, F, f'door_{i_}_in_0', ec - 0.896, ec, zs[0], 2.44, -0.20, -88.0)
        _leaf(T, M, C, F, f'door_{i_}_in_1', ec + 0.896, ec, zs[0], 2.44, -0.20, 88.0)
    else:
        c = S['hall_win'][0]
        _leaf(T, M, C, F, f'door_{i_}_in_0', c + 0.526, c - 0.526, zs[0], 2.19, -0.20, 88.0)
    return top


def _pipe(fr, F, a, d, z0, z1):
    """Rain pipe with its clips on the wall's plane d."""
    fr.cyl(F.P(a, z0, d + 0.09), F.P(a, z1, d + 0.09), 0.055, mat=2, seg=10)
    z = z0 + 1.2
    while z < z1 - 0.4:
        fr.cyl(F.P(a, z, d + 0.09), F.P(a, z + 0.06, d + 0.09), 0.07, mat=2, seg=10)
        z += 3.1


def _wire(fr, F, pts):
    """A loose cable on the wall, sagging between its fixings."""
    q = []
    for (a, z), (b, y) in zip(pts, pts[1:]):
        sag = 0.05 * abs(b - a) ** 0.8
        q += [(a + (b - a) * i / 6, z + (y - z) * i / 6 - sag * 4 * (i / 6) * (1 - i / 6)) for i in range(6)]
    q.append(pts[-1])
    for (a, z), (b, y) in zip(q, q[1:]):
        fr.cyl(F.P(a, z, 0.03), F.P(b, y, 0.03), 0.012, mat=6, seg=5)


def _rail(fr, F, a, z, land, n, tread=0.30):
    d1 = land + tread * (n - 1)
    P = [(0.12, z), (land, z), (d1, z / n)]
    for d, y in P:
        fr.cyl(F.P(a, y - 0.05, d), F.P(a, y + 0.9, d), 0.022, mat=5, seg=8)
    for (d, y), (e, x) in zip(P, P[1:]):
        for h in (0.45, 0.9):
            fr.cyl(F.P(a, y + h, d), F.P(a, x + h, e), 0.022 if h > 0.5 else 0.014, mat=5, seg=8)


def _leaf(T, M, C, F, name, hinge, edge, z0, h, d, swing):
    """A dark door leaf from its hinge to its edge: steel frame, a tall pane, pull handle, both faces."""
    s = 1 if edge > hinge else -1
    mb = MB(name, [T['door'], M['glass'], T['inox']], C)

    def bx(a0, a1, y0, y1, e0, e1, m):
        a0, a1 = hinge + s * a0, hinge + s * a1
        _box(mb, F, min(a0, a1), max(a0, a1), z0 + y0, z0 + y1, d + e0, d + e1, m)
    w = abs(edge - hinge) - 0.004
    bx(0.004, 0.11, 0.012, h, -0.022, 0.022, 0)
    bx(w - 0.11, w, 0.012, h, -0.022, 0.022, 0)
    bx(0.11, w - 0.11, 0.012, 0.72, -0.022, 0.022, 0)
    bx(0.11, w - 0.11, h - 0.13, h, -0.022, 0.022, 0)
    for e in (-0.006, 0.006):
        P = [F.P(hinge + s * a, z0 + y, d + e) for a, y in ((0.11, 0.72), (w - 0.11, 0.72), (w - 0.11, h - 0.13), (0.11, h - 0.13))]
        face_n(mb, P, F.n if e > 0 else -F.n, 1)
    for e in (-0.075, 0.055):
        bx(w - 0.075, w - 0.045, 0.92, 1.32, e, e + 0.02, 2)
        for y in (0.94, 1.28):
            bx(w - 0.07, w - 0.05, y, y + 0.02, min(e, 0) if e < 0 else 0.02, max(e, 0) if e > 0 else -0.02, 2)
    ob = mb.finish(recalc=False)
    from mathutils import Matrix
    hp = F.P(hinge, z0, d)
    ob.data.transform(Matrix.Translation(-hp))
    ob.location = hp
    ob['door_swing'] = swing


def build(M, C, b, building, kind):
    """The whole block: build_campus.building() for the roof and the street side, the rest here."""
    t = FRONTS[b['id']]
    if b['id'] != 'dierketang':
        return dorm(M, C, t)
    H = building(M, C, b, kind, {'fh': t['fh'], 'skip_face': is_front})
    T = materials()
    i_ = b['id']
    global PANES
    PANES = MB(f'wuc_{i_}_panes', [T['pane_l'], T['pane_b']], C)
    W = MB(f'wuc_{i_}_front', [T['tile'], T['granite'], T['pink']], C)
    fr = MB(f'wuc_{i_}_frames', [T['plain'], T['frame'], T['pipe'], T['plain_p']], C)
    gl = MB(f'wuc_{i_}_glass', [M['glass']], C)
    tr = MB(f'wuc_{i_}_ledges', [T['ledge']], C)
    P = b['polygon']
    if sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(P, P[1:] + P[:1])) < 0:
        P = P[::-1]
    for a, c in zip(P, P[1:] + P[:1]):
        if not is_front(a, c):
            continue
        F = Face(a, c)                       # CCW: the outside is to the right of a -> c = the left end first seen from outside
        if F.n.y > 0.7 and F.L > 10:
            front(T, M, W, fr, gl, tr, F, H, b['floors'], t)
        elif abs(F.n.x) > 0.7 and F.L > 8:
            end(T, W, fr, gl, F, H, b['floors'], t, 0, True)
        else:
            surface(W, F, 0.0, F.L, 0.0, H + 0.9, [], 0, d=0.0, nrm=F.n)
    weld(W)
    plaza.detail_uv(W)
    for mb in (W, fr, gl, tr, PANES):
        mb.finish(recalc=False)
    return H
