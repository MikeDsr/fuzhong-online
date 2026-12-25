"""体育馆, the outside: a hollow shell with real doors and windows round gym_in.py's hall (gym_plan.py; here the building's frame: x to the
west from the east wall, y to the south from the north wall, z from the hall's floor). south.py keeps the terrace, the stairs, the bridge.

The north face, east to west (refs/video_2017/B_2m01.jpg, C_2m04.jpg from the air, gym/gym_corner_web.jpg from the north-west,
gym_bridge_nw.png from 玄风桥路): before the hall's white wall, at the edge of the terrace, stands a screen of brick: a leaning volume with
little square holes at the corner, two glass strips, four glass strips over an open recess (the 2nd-floor door and the red stair's
landing), a brick field with rows of square holes; under it, up three steps, the two red doors beside the stage (the owner's door).
Further west the white wall lies open behind the terrace, with round columns and a second red stair. Both ends: a colonnade under a wide
overhang with a glazed strip in its soffit; the roof hangs between them. entrance_steps.jpg: granite steps, split tiles, dark red doors.
The owner's other door A: east face, by the north-east corner.
The roof's height and curve come from the photos taken inside, the curve's rise in the east from the two photos of the north face.
GUESSES: the south face (a mirror of the north: through the window under the big screen, north_screen_close.jpg, one sees the second
stair's twin there), the west face's windows, the overhangs' depth (satellite picture: about 10 m at the ends), the screen's inner side.
"""
import math
import bpy
from mathutils import Matrix, Vector
from cbuild import MB, mat
import plaza
import gym_plan as P
from gym_plan import W, L, F2

KEYS = ['brick', 'pierced', 'plinth', 'roof', 'glass', 'winframe', 'fascia', 'col', 'split', 'recess', 'beam', 'seam', 'rooflight', 'frame', 'granite', 'doorframe', 'steel', 'hole']
OE, ON, OW = 10.0, 5.1, 10.0              # overhangs: field side, north and south, west
FH_, SOF = 3.1, 2.5                       # fascia height; soffit over the ceiling line zc
ZT = 4.50                                 # top of the split tiles / underside of the terrace
Q0, Q1 = P.SKIN                           # the brick screen: its inner and outer face (before the hall's wall)
X0, X1 = P.SKIN_X
STRIPS = [(c, 6.6) for c in (-.65, 2.6)] + [(c, 8.35) for c in (5.8, 9.05)] + [(c, 6.6) for c in (12.35, 15.6)]      # centre, foot
LAND1 = (8.0, 10.65)                     # the recess's part where the first stair lands (south.py)
COLS = [36.75 + 6.5 * k for k in range(5)]                                                                # the open part's columns
QC = 3.10                                # their axis before the wall
SW_ = 2.1


DOORLAMP = 22.0                          # W, see door()


def zc(x):
    """Underside of the roof's frame, building frame."""
    return P.zc(W - x)


def zs(x):
    return zc(x) + SOF


class Shell:
    def __init__(self, C, M):
        plaza.TEX_SIZE['gym_split'] = plaza.TEX_SIZE['gym_brick'] = 1.2
        m = lambda n, *a, **k: bpy.data.materials.get(n) or mat(n, *a, **k)       # noqa: E731
        T = {**{k: M[k] for k in ('plinth', 'roof', 'glass', 'winframe', 'fascia', 'col', 'frame', 'steel')}, 'brick': plaza.detail_mat('gym_brick', 0.75), 'pierced': M['tower'],
             'split': plaza.detail_mat('gym_split', 0.6), 'recess': m('gym_recess', (0.045, 0.050, 0.060), rough=0.6),
             'beam': m('gym_beam', (0.52, 0.50, 0.48), rough=0.8, var=0.2, var_scale=1.5, dark=0.9), 'seam': m('gym_seam', (0.25, 0.26, 0.27), rough=0.6),
             'rooflight': m('gym_rooflight', (0.62, 0.74, 0.74), rough=0.4, emit=0.35), 'granite': m('gym_steps', (0.33, 0.325, 0.31), rough=0.65, var=0.35, var_scale=9, dark=0.85),
             'doorframe': m('gym_doorframe', (0.110, 0.010, 0.016), rough=0.4), 'hole': m('gym_hole', (0.012, 0.012, 0.014), rough=0.9)}
        self.C, self.mats = C, [T[k] for k in KEYS]
        self.mb = MB('gym', self.mats, C)
        self.gl = MB('gym_window_glass', [M['glass']], C)
        self.sg = MB('gym_skin_glass', [M['glass']], C)

    def i(self, k):
        return KEYS.index(k)

    def quad(self, pts, n, k, mb=None):
        v = [Vector(p) for p in pts]
        fn = (v[1] - v[0]).cross(v[2] - v[0])
        if fn.length < 1e-9:
            fn = (v[2] - v[0]).cross(v[3] - v[0])
        if fn.dot(Vector(n)) < 0:
            v.reverse()
        mb = mb or self.mb
        f = mb.bm.faces.new([mb.bm.verts.new(p) for p in v])
        f.material_index = self.i(k) if mb is self.mb else 0

    def solid(self, pts, faces, k):
        """Closed solid from its corners; every face turned outwards."""
        v = [Vector(p) for p in pts]
        c = sum(v, Vector()) / len(v)
        for q in faces:
            m = sum((v[i] for i in q), Vector()) / len(q)
            self.quad([v[i] for i in q], m - c, k)

    def box(self, x0, y0, z0, x1, y1, z1, k):
        self.mb.box(min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), self.i(k))


class Side:
    """One wall: t along it, q out from its face (negative = into the wall)."""

    def __init__(self, S, axis, c, out):
        self.S, self.axis, self.c, self.out = S, axis, c, out
        self.n = Vector((0, out, 0)) if axis == 'x' else Vector((out, 0, 0))

    def p(self, t, q, z):
        return (t, self.c + self.out * q, z) if self.axis == 'x' else (self.c + self.out * q, t, z)

    def box(self, t0, t1, q0, q1, z0, z1, k):
        self.S.box(*self.p(t0, q0, z0), *self.p(t1, q1, z1), k)

    def wall(self, k, t0, t1, z0, ztop, holes=(), cuts=(), q=0.0):
        self.S_face = None
        P.wall(lambda pts: self.S.quad([self.p(t, q, z) for t, z in pts], self.n, k), t0, t1, z0, ztop if callable(ztop) else (lambda t: ztop), holes, cuts)

    def glass(self, t0, t1, z0, z1, q):
        self.S.quad([self.p(t0, q, z0), self.p(t1, q, z0), self.p(t1, q, z1), self.p(t0, q, z1)], self.n, 'glass', self.S.gl)

    def window(self, t0, t1, z0, z1, bars, q=-.10, ring=True, w=.045):
        """A real window in its hole: frame closing the wall's thickness, a pane, bars on both sides of it."""
        e = .055
        if ring:
            a, b = -(P.WT - .11), .012
            self.box(t0, t0 + e, a, b, z0, z1, 'winframe')
            self.box(t1 - e, t1, a, b, z0, z1, 'winframe')
            self.box(t0 + e, t1 - e, a, b, z0, z0 + e, 'winframe')
            self.box(t0 + e, t1 - e, a, b, z1 - e, z1, 'winframe')
            self.glass(t0 + e, t1 - e, z0 + e, z1 - e, q)
        for a0, b0, a1, b1 in bars:
            if abs(a1 - a0) < 1e-6:
                self.box(a0 - w / 2, a0 + w / 2, q - .035, q + .035, b0 + (e if abs(b0 - z0) < 1e-6 else 0), b1 - (e if abs(b1 - z1) < 1e-6 else 0), 'winframe')
            else:
                self.box(a0 + e, a1 - e, q - .042, q + .042, b0 - w / 2, b0 + w / 2, 'winframe')

    def blind(self, t0, t1, z0, z1, nc, nr):
        """Dark panes before a solid wall."""
        self.glass(t0, t1, z0, z1, .025)
        for a, b, za, zb in ((t0 - .05, t0, z0 - .05, z1 + .05), (t1, t1 + .05, z0 - .05, z1 + .05), (t0, t1, z0 - .05, z0), (t0, t1, z1, z1 + .05)):
            self.box(a, b, 0, .07, za, zb, 'winframe')
        for a0, b0, a1, b1 in P.grid_bars(t0, t1, z0, z1, nc, nr):
            if abs(a1 - a0) < 1e-6:
                self.box(a0 - .025, a0 + .025, .02, .06, b0, b1, 'winframe')
            else:
                self.box(a0, a1, .02, .055, b0 - .025, b0 + .025, 'winframe')


def skin(S, F):
    """The screen of brick and glass before the north / south wall, a slab from Q0 to Q1 with real openings; its end walls."""
    top = lambda x: zc(x) - .35                                          # noqa: E731  (the beam's foot)
    cuts = [2.0 * i for i in range(0, 15)]
    hw = SW_ / 2
    st = [(c - hw, c + hw, z0, zc(c) - .62) for c, z0 in STRIPS]
    # openings: the ground floor behind the stair, the recess over it (a parapet beside the landing), the way to the doors by the stage
    rec = [(.4, 3.95, -.80, 3.75), (4.55, 10.65, -.80, 3.75), (4.55, LAND1[0], F2 + 1.0, 8.20), (*LAND1, F2, 8.20), (17.55, 23.45, -.80, 3.90)]
    small = [(x - .30, x + .30, .85, 2.75) for x in (12.4, 13.95, 15.5, 24.6, 26.2, 27.8, 29.3)]
    sq = [(18.6 + 1.76 * i - .17, 18.6 + 1.76 * i + .17, z - .17, z + .17) for i in range(7) for z in (6.4, 8.45, 10.5, 12.55)]
    holes = st + rec + small + sq
    F.wall('brick', X0, X1, -.80, top, holes, cuts, q=Q1)
    P.wall(lambda pts: S.quad([F.p(t, Q0, z) for t, z in pts], -F.n, 'col'), X0, X1, -.80, top, holes, cuts)
    for a, b, z0, z1 in holes:                                          # the slab's thickness round them
        k = 'brick' if z1 - z0 > .5 else 'hole'
        q = lambda t, d, z: F.p(t, d, z)                                 # noqa: E731
        # (at the landing only the parapet's end. The strip over it begins at the same x: without z0 its jamb hung down as a paper pillar)
        zl = F2 + 1.0 if (a, z0) == (LAND1[0], F2) else z1
        S.quad([q(a, Q0, z0), q(a, Q1, z0), q(a, Q1, zl), q(a, Q0, zl)], Vector((1, 0, 0)), k)
        if (a, b) != (4.55, LAND1[0]):
            S.quad([q(b, Q0, z0), q(b, Q1, z0), q(b, Q1, z1), q(b, Q0, z1)], Vector((-1, 0, 0)), k)
        S.quad([q(a, Q0, z1), q(b, Q0, z1), q(b, Q1, z1), q(a, Q1, z1)], Vector((0, 0, -1)), k)
        if z0 > 0:
            S.quad([q(a, Q0, z0), q(b, Q0, z0), q(b, Q1, z0), q(a, Q1, z0)], Vector((0, 0, 1)), 'col' if z1 - z0 > .5 else k)
    F.box(4.55, LAND1[0], Q0 - .03, Q1 + .04, F2 + 1.0, F2 + 1.06, 'col')        # the parapet's white coping, like the stair's
    e = .055
    for (a, b, z0, z1), (c, _) in zip(st, STRIPS):                       # glass strips: frame, mullion, transoms, pane
        for t0, t1, p, r in ((a, a + e, z0, z1), (b - e, b, z0, z1), (a + e, b - e, z0, z0 + e), (a + e, b - e, z1 - e, z1)):
            F.box(t0, t1, Q0 + .06, Q1 + .03, p, r, 'seam')
        F.box(c - .03, c + .03, Q0 + .12, Q1 + .02, z0 + e, z1 - e, 'seam')
        n = round((z1 - z0) / .82)
        for i in range(1, n):
            z = z0 + (z1 - z0) * i / n
            for t0, t1 in ((a + e, c - .03), (c + .03, b - e)):
                F.box(t0, t1, Q0 + .13, Q1 + .01, z - .025, z + .025, 'seam')
        for t0, t1 in ((a + e, c - .03), (c + .03, b - e)):
            S.quad([F.p(t0, Q1 - .08, z0 + e), F.p(t1, Q1 - .08, z0 + e), F.p(t1, Q1 - .08, z1 - e), F.p(t0, Q1 - .08, z1 - e)], F.n, 'glass', S.sg)
    for a, b, z0, z1 in small:                                           # narrow windows of the ground floor
        F.box(a, b, Q0 + .10, Q1 - .06, 1.78, 1.84, 'winframe')
        for za, zb in ((z0, 1.78), (1.84, z1)):
            S.quad([F.p(a, Q1 - .12, za), F.p(b, Q1 - .12, za), F.p(b, Q1 - .12, zb), F.p(a, Q1 - .12, zb)], F.n, 'glass', S.sg)
    for x in (4.25, 17.25, X1 - .12):                                    # rainwater pipes on the pilasters' lines
        S.mb.cyl(F.p(x, Q1 + .08, -.45), F.p(x, Q1 + .08, top(x) - .02), .055, mat=S.i('col'), seg=10)
    # the west end: a wall back to the hall, open where the terrace and the walk under it pass
    zt = top(X1)
    a, b = X1 - .30, X1
    F.box(a, b, 3.10, Q0, -.80, zt, 'brick')
    F.box(a, b, .004, .50, -.80, zt, 'brick')
    F.box(a, b, .50, 3.10, 2.75, F2 - .37, 'brick')
    F.box(a, b, .50, 3.10, F2 + 2.75, zt, 'brick')
    for z0, z1 in ((8.6, 10.4), (11.2, 13.0)):                            # its slots (gym_corner_web.jpg)
        F.box(b, b + .008, 1.35, 1.75, z0, z1, 'hole')
    S.quad([F.p(b, Q0, -.80), F.p(b, Q1, -.80), F.p(b, Q1, zt), F.p(b, Q0, zt)], Vector((1, 0, 0)), 'brick')
    # floor and steps before the doors by the stage
    F.box(17.27, 23.73, .012, Q1, -.75, -.045, 'granite')
    F.box(17.27, 23.73, .012, Q1 + .02, -.045, 0, 'granite')
    for k in (1, 2):
        z, d, o = -k * P.FL / 3, Q1 + .36 * k, .30 * k
        F.box(17.27 - o, 23.73 + o, Q1 + .36 * (k - 1), d - .02, -P.FL - .3, z - .045, 'granite')
        F.box(17.27 - o - .02, 23.73 + o + .02, Q1 + .36 * (k - 1), d, z - .045, z, 'granite')


def leaning(S, F):
    """The brick volume at the field side's corners: its end leans out over the terrace, open towards the bridge, a pier on it under the
    beam (gym_bridge_nw.png); one walks through it from the bridge to the gallery behind the screen."""
    z0, z1, t = -.80, 12.4, .30
    g = lambda z: -3.9 - 3.6 * (z - z0) / (z1 - z0)                      # noqa: E731  (the leaning end's outer face)
    y = lambda q: F.p(0, q, 0)[1]                                        # noqa: E731
    six = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))

    def slab(xa, xb, q0, q1, za, zb, k='brick'):
        """From x = xa(z) to xb(z)."""
        S.solid([(xa(za), y(q0), za), (xb(za), y(q0), za), (xb(zb), y(q0), zb), (xa(zb), y(q0), zb),
                 (xa(za), y(q1), za), (xb(za), y(q1), za), (xb(zb), y(q1), zb), (xa(zb), y(q1), zb)], six, k)
    e = lambda z: X0                                                     # noqa: E731
    gi = lambda z: g(z) + t                                              # noqa: E731
    slab(g, e, Q0, Q1, z0, z1)                                           # the face in line with the screen
    slab(g, gi, .60, Q0, z0, z1 - t)                                     # the leaning end
    slab(g, lambda z: -.004, .30, .60, 7.75, z1)                         # over the way in from the terrace
    slab(g, lambda z: -4.32, .30, .60, z0 + .43 / 3.6 * (z1 - z0), 7.75)    # (from where the leaning face is past the way in: lower down it was turned inside out)
    slab(g, e, .60, Q0, z1 - t, z1, 'col')                               # lid
    slab(gi, lambda z: -4.31, .60, Q0 - .004, F2 - .30, F2 - .008, 'col')    # floor between the terrace's edge and the leaning end
    zt = zc(-7.0) - .35
    F.box(-7.35, -6.55, Q0 - .50, Q1, z1, zt, 'brick')                   # pier under the beam's end
    for i, x in enumerate((-2.9, -4.5, -6.1)):                           # square holes
        for z in (4.4, 6.6, 8.75, 10.85):
            if x > g(z) + .6:
                F.box(x - .17, x + .17, Q1, Q1 + .008, z - .17, z + .17, 'hole')


def door(S, F, name, t0, t1, z0, z1, zd, swing=95.0):
    """Dark red steel double door set back in the opening; the leaves open outwards. A fanlight over the 2nd-floor ones."""
    import gym_in
    e, q = .05, -.09
    F.box(t0, t0 + e, -.20, .012, z0, z1, 'doorframe')
    F.box(t1 - e, t1, -.20, .012, z0, z1, 'doorframe')
    F.box(t0 + e, t1 - e, -.20, .012, z1 - e, z1, 'doorframe')
    if zd < z1 - .1:
        F.box(t0 + e, t1 - e, -.20, .012, zd, zd + e, 'doorframe')
        F.glass(t0 + e, t1 - e, zd + e, z1 - e, q)
        F.box((t0 + t1) / 2 - .02, (t0 + t1) / 2 + .02, q - .03, q + .03, zd + e, z1 - e, 'doorframe')
        head = zd
    else:
        head = z1 - e
    m = lambda n, *a, **k: bpy.data.materials.get(n) or mat(n, *a, **k)            # noqa: E731
    ml = [m('gym_door_red', (0.165, 0.012, 0.022), rough=0.4), m('gym_doorframe', (0.110, 0.010, 0.016), rough=0.4), m('gym_door_bar', (0.55, 0.56, 0.57), rough=0.3)]
    I = {'door': 0, 'doorframe': 1, 'inox': 2}.get
    mid = (t0 + t1) / 2
    c = F.c + F.out * q
    # (door_swing turns about +z: which sense is outwards depends on the wall; from the hinge at the low end of t)
    s = -1 if (F.axis == 'x') == (F.out < 0) else 1
    for i, (a, b) in enumerate(((t0 + e, mid), (mid, t1 - e))):
        mb = MB(f'door_gym_{name}_{i}', ml, S.C)
        gym_in.leaf(mb, I, F.axis, c, a + .004, b - .003, z0 + .01, head - .005, i == 0, 'door', 'doorframe')
        ob = mb.finish(recalc=False)
        h = b if i else a
        h = Vector((h, c, z0)) if F.axis == 'x' else Vector((c, h, z0))
        ob.data.transform(Matrix.Translation(-h))
        ob.location = h
        ob['door_swing'] = swing * (s if i == 0 else -s)
    # lights the leaves' inner side in the campus bake (the hall's own lamps are off there: it came out black)
    ld = bpy.data.lights.new(f'doorlamp_gym_{name}', 'AREA')
    ld.shape, ld.size, ld.size_y, ld.energy = 'RECTANGLE', 1.8, 1.6, DOORLAMP
    lo = bpy.data.objects.new(ld.name, ld)
    lo.location = F.p(mid, -2.2, z0 + 1.5)
    lo.rotation_euler = Vector(F.n).to_track_quat('-Z', 'Z').to_euler()
    S.C.objects.link(lo)


def steps(F, t0, t1, depth=1.05, run=.36):
    """Three granite steps (entrance_steps.jpg): thick slabs with a slightly proud nosing."""
    for k in range(3):
        z = -k * P.FL / 3
        d = depth + run * k
        o = .30 * k
        F.box(t0 - .35 - o, t1 + .35 + o, 0, d - .02, -P.FL - .3, z - .045, 'granite')
        F.box(t0 - .35 - o - .02, t1 + .35 + o + .02, 0, d, z - .045, z, 'granite')


def build(C, M, br, zb):
    S = Shell(C, M)
    N, So = Side(S, 'x', 0.0, -1), Side(S, 'x', L, 1)
    E, We = Side(S, 'y', 0.0, -1), Side(S, 'y', W, 1)
    zw = lambda x: zc(min(max(x, 0), W)) - .35                          # noqa: E731  (wall top = the beam's foot)
    cuts = [2.0 * i for i in range(1, 31)]
    # ---- walls
    for F, north in ((N, True), (So, False)):
        wins, doors = P.to_out(P.windows_ns(not north)), [(d[0], W - d[2], W - d[1], *d[3:]) for d in P.doors_ns(not north)]
        holes = [w[:4] for w in wins] + [d[1:5] for d in doors]
        # the hall's wall: white; split tiles round the doors by the stage (entrance_steps.jpg)
        F.wall('col', 0, 17.25, 0.0, zw, [h for h in holes if h[0] < 17.25], cuts)
        F.wall('split', 17.25, 23.75, 0.0, ZT, [h for h in holes if 17 < h[0] < 24 and h[2] < ZT])
        F.wall('col', 17.25, 23.75, ZT, zw, [h for h in holes if 17 < h[0] < 24 and h[3] > ZT], cuts)
        F.wall('col', 23.75, W, 0.0, zw, [h for h in holes if h[0] > 23.7], cuts)
        F.wall('plinth', 0, W, -.80, 0.0)
        for x0, x1, z0, z1, nc, nr in wins:
            F.window(x0, x1, z0, z1, P.grid_bars(x0, x1, z0, z1, nc, nr))
        for nm, x0, x1, z0, z1, zd in doors:
            door(S, F, nm, x0, x1, z0, z1, zd)
        steps(F, P.BAY[5] - 2.10, P.BAY[5] + 2.10)
        skin(S, F)
        leaning(S, F)
        for x in COLS:                                                   # the open part: columns through the terrace, beams back to the wall
            zt = zc(x) - .35
            S.mb.cyl(F.p(x, QC, -.75), F.p(x, QC, zt), .38, mat=S.i('col'), seg=20)
            for z in (F2 + 5.0, F2 + 5.35, F2 + 5.7):
                S.mb.cyl(F.p(x, QC, z), F.p(x, QC, z + .08), .405, mat=S.i('beam'), seg=20)
            if x < W:
                F.box(x - .2, x + .2, .17, QC - .45, zt + .02, zt + .74, 'col')
    for F, east in ((E, True), (We, False)):
        zt = zw(0 if east else W)
        wins = P.to_out(P.windows_ew(not east), L)
        holes = [tuple(w) for w in wins]
        if east:
            holes.append((*P.DOOR_A, 0.0, P.DOOR_H))
            F.wall('split', 0, 6.0, 0.0, ZT, holes)
            F.wall('brick', 0, 6.0, ZT, zt, [h for h in holes if h[3] > ZT])
            F.wall('brick', 6.0, L, 0.0, zt, holes)
        else:
            F.wall('brick', 0, L, 0.0, zt, holes)
        F.wall('plinth', 0, L, -.80, 0.0)
        for y0, y1, z0, z1 in wins:
            F.window(y0, y1, z0, z1, P.grid_bars(y0, y1, z0, z1, 4, 3) if east else P.big_bars(y0, y1, z0, z1), w=.055)
        for k in range(1, 5):
            c = P.YBAY[k]
            F.blind(c - 2.0, c + 2.0, .85, 3.25, 4, 2)
            F.blind(c - 2.0, c + 2.0, 5.95, 9.60, 4, 4)
    door(S, E, 'a', *P.DOOR_A, 0.0, P.DOOR_H, P.DOOR_H)
    steps(E, *P.DOOR_A)
    # ---- the beam along the wall heads, the dark recess over it up to the soffit
    n = 30
    X = [W * i / n for i in range(n + 1)]
    for y0, y1, o in ((-.16, .30, -1), (L - .30, L + .16, 1)):
        for a, b in zip(X, X[1:]):
            za, zb_ = zc(a), zc(b)
            for q, nn in (([(a, y0, za - .35), (b, y0, zb_ - .35), (b, y0, zb_ + .45), (a, y0, za + .45)], (0, -1, 0)),
                          ([(a, y1, za - .35), (b, y1, zb_ - .35), (b, y1, zb_ + .45), (a, y1, za + .45)], (0, 1, 0)),
                          ([(a, y0, za - .35), (b, y0, zb_ - .35), (b, y1, zb_ - .35), (a, y1, za - .35)], (0, 0, -1)),
                          ([(a, y0, za + .45), (b, y0, zb_ + .45), (b, y1, zb_ + .45), (a, y1, za + .45)], (0, 0, 1))):
                if (nn[1] == -o):
                    continue                                              # (inside the wall)
                S.quad(q, nn, 'beam')
            yr = .28 if o < 0 else L - .28
            S.quad([(a, yr, za + .45), (b, yr, zb_ + .45), (b, yr, zs(b) + .02), (a, yr, zs(a) + .02)], (0, o, 0), 'recess')
    for x0, x1, o, x in ((-.16, .30, -1, 0), (W - .30, W + .16, 1, W)):
        S.box(x0, -.16, zc(x) - .35, x1, L + .16, zc(x) + .45, 'beam')
        S.quad([(.28 if o < 0 else W - .28, .28, zc(x) + .45), (.28 if o < 0 else W - .28, L - .28, zc(x) + .45), (.28 if o < 0 else W - .28, L - .28, zs(x) + .02),
                (.28 if o < 0 else W - .28, .28, zs(x) + .02)], (o, 0, 0), 'recess')
    m = 32                                                                # the beam over the screen and the columns, on into the overhangs
    X = [-7.35 + (W + 4.0 + 7.35) * i / m for i in range(m + 1)]
    for s0, s1 in ((-Q1 - .05, -QC + .42), (L + QC - .42, L + Q1 + .05)):
        for a, b in zip(X, X[1:]):
            za, zb_ = zc(a) - .35, zc(b) - .35
            for k, nn in ((s0, (0, -1, 0)), (s1, (0, 1, 0))):
                S.quad([(a, k, za), (b, k, zb_), (b, k, zb_ + .80), (a, k, za + .80)], nn, 'beam')
            S.quad([(a, s0, za), (b, s0, zb_), (b, s1, zb_), (a, s1, za)], (0, 0, -1), 'beam')
            S.quad([(a, s0, za + .80), (b, s0, zb_ + .80), (b, s1, zb_ + .80), (a, s1, za + .80)], (0, 0, 1), 'beam')
        for x, o in ((X[0], -1), (X[-1], 1)):
            z = zc(x) - .35
            S.quad([(x, s0, z), (x, s1, z), (x, s1, z + .80), (x, s0, z + .80)], (o, 0, 0), 'beam')
    roof(S)
    colonnade(S)
    space_frame(S)
    Mw = P.world(br, zb)
    plaza.detail_uv(S.mb)
    for mb in (S.mb, S.gl, S.sg, S.sf):
        mb.bm.transform(Mw)
        ob = mb.finish(recalc=False)
        if mb is S.sg:                       # the strips' glass lets the daylight through to the gallery behind (the bake too)
            ob.visible_shadow = ob.visible_diffuse = False
    for ob in C.objects:
        if ob.name.startswith(('door_gym', 'doorlamp_gym')):
            ob.matrix_world = Mw @ ob.matrix_basis
    fill_lamps(C, Mw)


FILL_DOOR, FILL_GAL, FILL_COR = 70, 8, 30                 # watts; watts per metre


def fill_lamps(C, Mw):
    """Soft light for the campus bake (hidden in the interior bakes by its name) where the daylight comes in by many bounces only: the
    porch of the red doors, whose white walls and dark red doors are plain to see on the drone still (B_2m01.jpg) but baked black, and
    the gallery behind the brick field."""
    def lamp(name, at, to, sx, sy, w):
        ld = bpy.data.lights.new(f'doorlamp_gym_fill_{name}', 'AREA')
        ld.shape, ld.size, ld.size_y, ld.energy = 'RECTANGLE', sx, sy, w
        ob = bpy.data.objects.new(ld.name, ld)
        d = Vector(to)
        ob.matrix_world = Mw @ (Matrix.Translation(at) @ d.to_track_quat('-Z', 'Z' if abs(d.z) < .5 else 'Y').to_matrix().to_4x4())
        C.objects.link(ob)
    for n, o, y0 in (('n', -1, 0.0), ('s', 1, L)):
        lamp(f'{n}_door', (20.5, y0 + o * 3.45, 1.7), (0, -o, 0), 5.4, 2.4, FILL_DOOR)
        for k, (a, b) in enumerate(((-1.5, 7.4), (11.2, 20.6), (20.6, 30.0))):
            lamp(f'{n}_gal{k}', ((a + b) / 2, y0 + o * 1.8, P.F2 + 8.0), (0, 0, -1), b - a, 1.6, FILL_GAL * (b - a))
        lamp(f'{n}_cor', (-3.0, y0 + o * 2.1, 11.9), (0, 0, -1), 3.0, 2.2, FILL_COR)      # inside the leaning corner (its top baked black)


def roof(S):
    y0, y1 = -ON, L + ON
    n = 28
    X = [-OE + (OE + W + OW) * i / n for i in range(n + 1)]
    for a, b in zip(X, X[1:]):
        za, zb = zs(a), zs(b)
        S.quad([(a, y0, za + FH_), (b, y0, zb + FH_), (b, y1, zb + FH_), (a, y1, za + FH_)], (0, 0, 1), 'roof')
        for y, o in ((y0, -1), (y1, 1)):
            S.quad([(a, y, za), (b, y, zb), (b, y, zb + FH_), (a, y, za + FH_)], (0, o, 0), 'fascia')
    for x, o in ((-OE, -1), (W + OW, 1)):
        S.quad([(x, y0, zs(x)), (x, y1, zs(x)), (x, y1, zs(x) + FH_), (x, y0, zs(x) + FH_)], (o, 0, 0), 'fascia')
    # soffit: white panels; along both end walls a glazed strip lets the light down on the terrace
    for o, w0 in ((-1, 0.0), (1, W)):
        n = 5
        A = [w0 + o * v for v in (-.3, 1.6, 4.2, 6.1, 8.0, OE)]
        for i, (a, b) in enumerate(zip(A, A[1:])):
            S.quad([(a, y0, zs(a)), (b, y0, zs(b)), (b, y1, zs(b)), (a, y1, zs(a))], (0, 0, -1), 'rooflight' if i == 1 else 'fascia')
        for i in range(1, 30):                                            # the strip's glazing bars
            y = y0 + (y1 - y0) * i / 30
            S.quad([(A[1], y - .04, zs(A[1]) - .012), (A[2], y - .04, zs(A[2]) - .012), (A[2], y + .04, zs(A[2]) - .012), (A[1], y + .04, zs(A[1]) - .012)], (0, 0, -1), 'frame')
    X = [.3 + (W - .6) * i / 26 for i in range(27)]
    for a, b in zip(X, X[1:]):
        for p, q in ((y0, .3), (L - .3, y1)):
            S.quad([(a, p, zs(a)), (b, p, zs(b)), (b, q, zs(b)), (a, q, zs(a))], (0, 0, -1), 'fascia')
    # the fascia's panel joints, 1.2 m apart
    m = round((OE + W + OW) / 1.2)
    for i in range(1, m):
        x = -OE + (OE + W + OW) * i / m
        for y, o in ((y0, -1), (y1, 1)):
            S.box(x - .010, y, zs(x) + .01, x + .010, y + o * .006, zs(x) + FH_ - .01, 'seam')
    m = round((y1 - y0) / 1.2)
    for i in range(1, m):
        y = y0 + (y1 - y0) * i / m
        for x, o in ((-OE, -1), (W + OW, 1)):
            S.box(x, y - .010, zs(x) + .01, x + o * .006, y + .010, zs(x) + FH_ - .01, 'seam')


def colonnade(S):
    """Round white columns before both ends, ringed over the 2nd floor, a beam on their heads, cross beams back to the wall."""
    c = S.i('col')
    for o, w0, ys in ((-1, 0.0, (6.0, 12.5, 19.0, 25.5, 32.0)), (1, W, [.68 + 6.5 * k for k in range(7)])):
        x, xw = w0 + o * 3.6, w0 + o * .16
        zt, z0 = zc(x) - .15, zc(w0)
        for y in ys:
            S.mb.cyl((x, y, -.75), (x, y, zt), .42, mat=c, seg=20)
            for z in (F2 + 1.9, F2 + 4.1, F2 + 6.3):
                S.mb.cyl((x, y, z), (x, y, z + .10), .445, mat=S.i('beam'), seg=20)
            S.quad([(x, y - .2, zt - .02), (xw, y - .2, z0 - .33), (xw, y - .2, z0 + .40), (x, y - .2, zt + .62)], (0, -1, 0), 'col')
            S.quad([(x, y + .2, zt - .02), (xw, y + .2, z0 - .33), (xw, y + .2, z0 + .40), (x, y + .2, zt + .62)], (0, 1, 0), 'col')
            S.quad([(x, y - .2, zt - .02), (xw, y - .2, z0 - .33), (xw, y + .2, z0 - .33), (x, y + .2, zt - .02)], (0, 0, -1), 'col')
            S.quad([(x, y - .2, zt + .62), (xw, y - .2, z0 + .40), (xw, y + .2, z0 + .40), (x, y + .2, zt + .62)], (0, 0, 1), 'col')
        S.box(x - .27, -QC + .43, zt, x + .27, L + QC - .43, zt + .72, 'col')


def space_frame(S):
    """The hall's steel frame going on outside under the overhangs, thinning out towards the edge."""
    sf = S.sf = MB('gym_space_frame', [S.mats[S.i('frame')]], S.C)

    def bay(xs, ys, dz):
        B = {(i, j): Vector((x, y, zs(x) - .12 - dz(x, y))) for i, x in enumerate(xs) for j, y in enumerate(ys)}
        T = {(i, j): Vector((x, y, zs(x) - .10)) for i, x in enumerate((a + b) / 2 for a, b in zip(xs, xs[1:])) for j, y in enumerate((a + b) / 2 for a, b in zip(ys, ys[1:]))}
        nx, ny = len(xs) - 1, len(ys) - 1
        for (i, j), p in B.items():
            if i < nx:
                sf.bar(p, B[i + 1, j], .065, .065)
            if j < ny:
                sf.bar(p, B[i, j + 1], .065, .065)
        for (i, j), p in T.items():
            for a, b in ((0, 0), (1, 0), (0, 1), (1, 1)):
                sf.bar(p, B[i + a, j + b], .05, .05)
            if i < nx - 1:
                sf.bar(p, T[i + 1, j], .05, .05)
            if j < ny - 1:
                sf.bar(p, T[i, j + 1], .05, .05)
    n = 21
    A = (.1, 2.05, 4.05, 6.05, 8.0, OE - .3)
    y0, y1 = -ON + .3, L + ON - .3
    for o, w0 in ((-1, 0.0), (1, W)):
        xs = sorted(w0 + o * v for v in A)
        bay(xs, [y0 + (y1 - y0) * i / n for i in range(n + 1)], lambda x, y: .15 + 1.45 * (OE - .3 - abs(x - w0)) / (OE - .4))
    m = 27
    for ys in ([y0, -2.45, -.1], [L + .1, L + 2.45, y1]):
        bay([.1 + (W - .2) * i / m for i in range(m + 1)], ys, lambda x, y: 1.5 if -3 < y < L + 3 else .5)
