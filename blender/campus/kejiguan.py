"""科技馆 (science building) on the street side, west of 行政楼 (site plan: kejilou), from the owner's
photos (refs/kejiguan/front_recent.jpg; front_old.jpg is the earlier white-tiled look, same porch).

What the photos show (south face, the entrance): maroon-red wall tiles with thin light joints, white
bands along every window row, windows with blue glass in white/grey frames, a raised ground floor on a
grey split-stone plinth; the entrance porch near the west end: a beige granite canopy with a tall fascia
carrying gold characters 科技館, granite side wall and pillars, three glazed double doors in dark frames,
two bronze wall lanterns, a dark plaque over the middle door (its gold text is not legible: left blank),
and a wide flight of 8 granite steps running past the porch on both sides with a cheek block at the
west end. West of the porch the building steps back (the site plan notch) with a tall glazed stair strip.

GUESSES (no photo): every dimension (scaled from the photo with the seated person and the doors), the
porch position along the facade, the window rhythm on the other three sides, the roof, the stair strip.
"""
import math
import bpy
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj
import plaza
import library as LB
import roomkit as RK
import kejiguan_plan as KP

F_SHU = 'C:/Windows/Fonts/FZSTK.TTF'      # 方正舒体 brush script (华文行楷 has no traditional 館)

# footprint (site plan, squared off): main block + the south wing; the notch is at the west end
# owner (2026-12-08): only the entrance part (where 科技館 is written) looks like the photo; the rest of
# the site-plan block east of it stays the plain campus building (build_campus.building, kejilou_east),
# flush with its neighbours: no wing sticking out. So the 科技馆 part is pulled back to their line.
X0, X1 = 80.0, 102.6          # east end of the 科技馆 part (the plain block continues east) / west end
Y0, Y1 = -2.0, 8.6            # north face (street) / south face west of the notch
XN, YS = 96.7, 13.3           # notch corner x, south face (in line with 行政楼)
EAST_BLOCK = [[50.2, -2.0], [X0, -2.0], [X0, YS], [50.2, YS]]   # the plain part, same floors
EAST = {'skip_face': lambda a, c: not (abs(a[0] - 50.2) < .01 and abs(c[0] - 50.2) < .01)}   # (its long faces: plain_block)
GF = 1.12                     # ground-floor level (8 risers of 0.14)
FH = 3.7                      # floor height
NF = 4
TOP = GF + NF * FH            # roof slab top
PAR = 0.85                    # parapet
# porch (near the west end of the south face)
PX0, PX1 = 85.0, 95.6         # canopy east / west ends
PD = 3.2                      # canopy depth from the facade
ST_X0, ST_X1 = 80.6, 96.6     # steps: wider than the porch
ST_N, ST_R, ST_T = 8, GF / 8, 0.31


def materials():
    gold = bpy.data.materials.get('gold_leaf') or mat('gold_leaf', (0.80, 0.55, 0.18), rough=0.25, metal=1.0)
    return {
        'tile': mat('kjg_tile', (0.24, 0.055, 0.048), rough=0.55, var=0.35, var_scale=1.8, dark=0.85,
                    bump=0.03, bump_scale=6),
        'white': mat('kjg_white', (0.74, 0.74, 0.72), rough=0.6),
        'granite': mat('kjg_granite', (0.52, 0.42, 0.33), rough=0.5, var=0.6, var_scale=12, dark=0.8,
                       bump=0.02, bump_scale=60),
        'stone': mat('kjg_splitstone', (0.33, 0.33, 0.31), rough=0.9, var=0.6, var_scale=3, dark=0.7,
                     bump=0.25, bump_scale=8),
        'frame': mat('kjg_frame', (0.62, 0.64, 0.65), rough=0.4),
        'door': mat('kjg_doorframe', (0.06, 0.06, 0.065), rough=0.4),
        'bronze': mat('kjg_lantern', (0.45, 0.30, 0.12), rough=0.4, emit=1.5, emit_color=(1.0, 0.8, 0.45)),
        'plaque': mat('kjg_plaque', (0.03, 0.04, 0.06), rough=0.4),
        'roof': mat('kjg_roof', (0.24, 0.235, 0.22), rough=0.9, var=0.4, var_scale=0.4, dark=0.85),
        'pipe': mat('kjg_pipe', (0.80, 0.80, 0.78), rough=0.5),
        'gold': gold,
    }


TILE = []            # the mesh of the panelled walls while build() runs


def _face(W, axis, c, side, t0, t1, bands, holes, panels=True):
    """Outer wall face with holes [(t0, t1, z0, z1)] cut as a grid. bands: [(z0, z1, material index)]."""
    for z0, z1, mi in bands:
        mb, mi = (TILE[0], 0) if mi == 0 and TILE and panels else (W, mi)
        hs = [h for h in holes if h[1] > t0 + 1e-4 and h[0] < t1 - 1e-4 and h[3] > z0 + 1e-4 and h[2] < z1 - 1e-4]
        ts = sorted({round(v, 4) for v in [t0, t1, *[min(max(h[k], t0), t1) for h in hs for k in (0, 1)]]})
        zs = sorted({round(v, 4) for v in [z0, z1, *[min(max(h[k], z0), z1) for h in hs for k in (2, 3)]]})
        for za, zc in zip(zs, zs[1:]):
            for a, b in zip(ts, ts[1:]):
                if not any(h[0] < (a + b) / 2 < h[1] and h[2] < (za + zc) / 2 < h[3] for h in hs):
                    RK.quad(mb, [RK.P3(axis, c, a, za), RK.P3(axis, c, b, za), RK.P3(axis, c, b, zc), RK.P3(axis, c, a, zc)], RK.nrm(axis, side), mi)


def _bx(mb, axis, c, side, a, b, q0, q1, z0, z1, m):
    """Box on a face: a..b along it, q0..q1 out of it."""
    p, q = sorted((c + side * q0, c + side * q1))
    if axis == 'x':
        mb.box(a, p, z0, b, q, z1, m)
    else:
        mb.box(p, a, z0, q, b, z1, m)


def _window(W, T, G, axis, c, side, w, kind, mi, fi):
    """A window set KP.GD back from the face: the hole's sides, one pane (seen from outside; kejiguan_in lets the light through from the
    room), frame. w: (centre, half width, sill, head). mi: material of the sides, fi: of the frame."""
    t, r, z0, z1 = w
    P = lambda u, q, z: RK.P3(axis, c + side * q, u, z)                    # noqa: E731
    e = RK.P3(axis, 0, 1, 0)
    d = -KP.GD
    for u, s in ((t - r, 1), (t + r, -1)):
        RK.quad(W, [P(u, 0, z0), P(u, d, z0), P(u, d, z1), P(u, 0, z1)], e * s, mi)
    RK.quad(W, [P(t - r, 0, z1), P(t + r, 0, z1), P(t + r, d, z1), P(t - r, d, z1)], (0, 0, -1), mi)
    RK.quad(W, [P(t - r, 0, z0), P(t + r, 0, z0), P(t + r, d, z0), P(t - r, d, z0)], (0, 0, 1), mi)
    RK.quad(G, [P(t - r, d, z0), P(t + r, d, z0), P(t + r, d, z1), P(t - r, d, z1)], RK.nrm(axis, side), 0)
    f = .05
    b0, b1 = d - .03, d + .035
    B = lambda a, b, q0, q1, h0, h1: _bx(T, axis, c, side, a, b, q0, q1, h0, h1, fi)           # noqa: E731
    B(t - r, t + r, b0, b1, z0, z0 + f)
    B(t - r, t + r, b0, b1, z1 - f, z1)
    B(t - r, t - r + f, b0, b1, z0 + f, z1 - f)
    B(t + r - f, t + r, b0, b1, z0 + f, z1 - f)
    zm = z0 + (z1 - z0) * .68
    if kind == 'k':                                                        # two leaves, lights over them
        B(t - r + f, t + r - f, b0 + .004, b1 - .004, zm - f / 2, zm + f / 2)
        for h0, h1 in ((z0 + f, zm - f / 2), (zm + f / 2, z1 - f)):
            B(t - f / 2, t + f / 2, b0 + .004, b1 - .004, h0, h1)
    elif kind == 't':                                                      # plain block: sliding panes
        for u in (t, t - r / 2, t + r / 2) if r > 1.2 else (t,):
            B(u - .025, u + .025, b0 + .004, b1 - .004, z0 + f, z1 - f)
    elif kind == 's':
        for h in range(1, max(1, round((z1 - z0) / 1.1))):
            zz = z0 + (z1 - z0) * h / max(1, round((z1 - z0) / 1.1))
            B(t - r + f, t + r - f, b0 + .004, b1 - .004, zz - f / 2, zz + f / 2)


def _hole(w):
    return (w[0] - w[1], w[0] + w[1], w[2], w[3])


FACES = lambda: [                                                          # noqa: E731  (axis, c, side, from, to, windows by storey, other holes)
    ('x', Y0, -1, X0, X1, lambda k: [w for w in KP.north(k) if w[0] > X0], []),
    ('x', YS, 1, X0, XN, lambda k: [w for w in KP.south(k) if w[0] > X0], [(x - 1.0, x + 1.0, GF, GF + 3.1) for x in KP.DOORS]),
    ('y', XN, 1, Y1, YS, KP.notch_w, [(KP.NOTCH_DOOR[0], KP.NOTCH_DOOR[1], GF, GF + KP.NOTCH_DOOR[2])]),
    ('x', Y1, 1, XN, X1, KP.strip, []),
    ('y', X1, 1, Y0, Y1, KP.west, [(KP.MY0, Y1 + .01, 0.0, KP.MP)]),          # (the meeting hall stands against it)
]


def build(M0, C, b=None):
    M = materials()
    gl = M0['glass']
    W = MB('kjg_walls', [M['tile'], M['white'], M['stone'], M['roof'], M['granite']], C)
    T = MB('kjg_trim', [M['white'], M['frame'], M['granite'], M['pipe'], M['door']], C)
    G = MB('kjg_glass', [gl], C)
    P = MB('kjg_porch', [M['granite'], M['door'], M['plaque'], M['bronze']], C)
    plaza.TEX_SIZE['kjg_facade'] = 2.4
    TILE[:] = [MB('kjg_tile', [plaza.detail_mat('kjg_facade', 0.45)], C)]
    # ---- shell: split-stone plinth up to the ground floor, tiles above, flat roof, parapet
    for axis, c, side, t0, t1, wins, extra in FACES():
        W_ = [w for k in range(NF) for w in wins(k)]
        holes = [_hole(w) for w in W_] + extra
        _face(W, axis, c, side, t0, t1, [(0.0, GF, 2), (GF, GF + 0.25, 2), (GF + 0.25, TOP + PAR, 0)], holes)
        lo_ = KP.MP if axis == 'y' and c == X1 else 0.0

        def band(z0, z1, out, mb=T, m=0):
            """A string course; it stops at doors and windows."""
            if z0 < lo_:
                return
            e = out
            cut = sorted((h[0], h[1]) for h in extra if h[2] < z1 and h[3] > z0)
            if axis == 'x' and c == YS and z0 < GF + 3.6 and z1 > GF:            # the porch covers it there
                cut.append((PX0 + .85, PX1 - 1.0))
            if axis == 'x' and c == Y1:
                cut += [(h[0] - .05, h[1] + .05) for h in holes]
            cut.sort()
            u = t0 - (e if (axis, c) not in (('x', Y1), ('y', XN)) and not (axis == 'x' and abs(t0 - X0) < .01) else 0)
            end = t1 + (e if (axis, c) not in (('y', X1),) else 0)
            for h0, h1 in cut:
                if h0 > u:
                    _bx(mb, axis, c, side, u, h0, -.02, out, z0, z1, m)
                u = max(u, h1)
            if end > u:
                _bx(mb, axis, c, side, u, end, -.02, out, z0, z1, m)
        band(GF + 0.18, GF + 0.3, 0.07)
        band(TOP + PAR - 0.08, TOP + PAR + 0.04, 0.06)
        band(TOP - 0.25, TOP - 0.05, 0.05)
        sty = 's' if axis == 'x' and c == Y1 else 'k'
        if sty == 'k' and W_:
            for k in range(NF):
                _, z0, z1 = KP.win_k(k)
                band(z0 - 0.17, z0 - 0.02, 0.08)                                # sill band
                band(z1 + 0.08, z1 + 0.16, 0.05)                                # head band
        for w in W_:
            _window(W, T, G, axis, c, side, w, sty, 1, 1)
        # the parapet's inner side
        q = c - side * .25
        RK.quad(W, [RK.P3(axis, q, t0, TOP), RK.P3(axis, q, t1, TOP), RK.P3(axis, q, t1, TOP + PAR), RK.P3(axis, q, t0, TOP + PAR)], RK.nrm(axis, -side), 1)
        RK.quad(W, [RK.P3(axis, c, t0, TOP + PAR - .01), RK.P3(axis, c, t1, TOP + PAR - .01), RK.P3(axis, q, t1, TOP + PAR - .01), RK.P3(axis, q, t0, TOP + PAR - .01)], (0, 0, 1), 1)
    ring = [(X0, Y0), (X1, Y0), (X1, Y1), (XN, Y1), (XN, YS), (X0, YS)]
    f = W.bm.faces.new([W.bm.verts.new((x, y, TOP)) for x, y in ring])
    f.material_index = 3
    # the stair strip in the notch: white uprights, blank panels between the windows
    sx = KP.STRIP
    for e in (-.5, .5):
        T.box(sx + e - .05, Y1, GF + .55, sx + e + .05, Y1 + .1, TOP - .45, 0)
    zs = [GF + .6] + [v for k in range(NF) for v in KP.strip(k)[0][2:]] + [TOP - .5]
    for a, c_ in zip(zs[::2], zs[1::2]):
        if c_ - a > .05:
            T.box(sx - .45, Y1 + .002, a, sx + .45, Y1 + .05, c_, 0)
    # downpipes
    for x in (XN - 0.35, X0 + 0.35):
        T.cyl((x, YS + 0.12, 0.0 if x < 90 else GF), (x, YS + 0.12, TOP + 0.2), 0.055, 3, seg=8)
    for x in (X1 - 0.35, X0 + 0.35):
        T.cyl((x, Y0 - 0.12, 0.0), (x, Y0 - 0.12, TOP + 0.2), 0.055, 3, seg=8)
    porch(P, G, M, C)
    notch(P, T, G, M, C, gl)
    hall(W, T, G, M, C)
    plain_block(M0, C, gl)
    plaza.detail_uv(TILE[0])
    TILE.pop().finish(recalc=False)
    W.finish(recalc=False)
    T.finish(recalc=False)
    G.finish(recalc=False)
    P.finish(recalc=False)


def plain_block(M0, C, gl):
    """Long faces of the plain block east of the entrance part, with real window holes in line with the storeys inside (build_campus.building
    makes its roof and east end)."""
    H = TOP
    W = MB('bld_kejilou_east_faces', [M0['cream'], M0['plinth'], M0['winframe'], M0['sill']], C)
    T = MB('bld_kejilou_east_faces_frames', [M0['winframe'], M0['sill'], M0['cream']], C)
    G = MB('kjg_glass_east', [gl], C)
    for c, side, wins in ((Y0, -1, KP.north), (YS, 1, KP.south)):
        W_ = [w for k in range(NF) for w in wins(k) if w[0] < X0]
        _face(W, 'x', c, side, KP.XE, X0, [(0.0, 0.6, 1), (0.6, H + 0.9, 0)], [_hole(w) for w in W_], False)
        for k in range(1, NF):                                              # floor lines
            z = GF + k * FH - .30
            cut = sorted(w[0] for w in W_ if w[2] < z + .09 and w[3] > z - .09)
            u = KP.XE
            for x in cut:
                _bx(T, 'x', c, side, u, x - 1.1, -.02, .08, z - .09, z + .09, 2)
                u = x + 1.1
            _bx(T, 'x', c, side, u, X0, -.02, .08, z - .09, z + .09, 2)
        for w in W_:
            _window(W, T, G, 'x', c, side, w, 't', 0, 0)
            _bx(T, 'x', c, side, w[0] - w[1] - .1, w[0] + w[1] + .1, -.02, .10, w[2] - .09, w[2] - .005, 1)
    RK.quad(W, [(X0, Y0, H), (X0, YS, H), (X0, YS, H + .9), (X0, Y0, H + .9)], (1, 0, 0), 0)     # its parapet over the entrance part's roof
    for mb in (W, T, G):
        mb.finish(recalc=False)


def notch(P, T, G, M, C, gl):
    """The corner west of the porch: a small paved court at the ground floor's level behind the way up to the meeting hall, reached through the
    entrance hall's glass door. GUESS."""
    x0, y0, x1, y1 = KP.PLAT
    P.box(x0, y0, 0.0, x1, y1, GF, 0)
    # glass door of the entrance hall: a leaf, a fixed pane beside it, lights over them
    y0, y1, h = KP.NOTCH_DOOR
    F = LB.Face((XN, y0), (0, 1), y1 - y0)
    L = F.L
    d = -.10
    for a, b, z0, z1 in ((0, .06, 0, h), (L - .06, L, 0, h), (.06, L - .06, h - .06, h), (.06, L - .06, 2.10, 2.16), (.44, .50, 0, 2.10), (.06, .44, 0, .10)):
        LB.fbox(T, F, a, b, GF + z0, GF + z1, d - .03, d + .03, 4)
    for a, b, z0, z1 in ((.06, .44, .10, 2.10), (.06, L - .06, 2.16, h - .06)):
        LB.out1(G, F, [F.P(a, GF + z0, d), F.P(b, GF + z0, d), F.P(b, GF + z1, d), F.P(a, GF + z1, d)])
    leaf('door_kjg_side_0', F, .51, L - .065, GF, 2.09, d, gl, M['door'], C, True)
    for a, sg in ((0.0, 1), (L, -1)):
        RK.quad(T, [F.P(a, GF, 0), F.P(a, GF, d), F.P(a, GF + h, d), F.P(a, GF + h, 0)], F.A * sg, 0)
    RK.quad(T, [F.P(0, GF + h, 0), F.P(L, GF + h, 0), F.P(L, GF + h, d), F.P(0, GF + h, d)], (0, 0, -1), 0)


def leaf(name, F, a0, a1, z0, h, d, glass, frame, C, hinge_far, swing=88.0):
    """One glazed leaf, hinged at a1 (hinge_far) or a0, opening outwards."""
    g, w = MB(name, [frame, glass], C), .065
    for r in ((a0, a0 + w, .01, h), (a1 - w, a1, .01, h), (a0 + w, a1 - w, .01, .12), (a0 + w, a1 - w, h - w, h)):
        LB.fbox(g, F, r[0], r[1], z0 + r[2], z0 + r[3], d - .022, d + .022)
    LB.out1(g, F, [F.P(a0 + w, z0 + .12, d), F.P(a1 - w, z0 + .12, d), F.P(a1 - w, z0 + h - w, d), F.P(a0 + w, z0 + h - w, d)], 1)
    e = a0 + w + .05 if hinge_far else a1 - w - .05
    for s0, s1 in ((.045, .065), (-.065, -.045)):
        LB.fbox(g, F, e - .012, e + .012, z0 + .80, z0 + 1.30, d + s0, d + s1)
        for zz in (.86, 1.22):
            lo, hi = (0.0, s0) if s0 > 0 else (s1, 0.0)
            LB.fbox(g, F, e - .007, e + .007, z0 + zz, z0 + zz + .02, d + lo, d + hi)
    ob = g.finish(recalc=False)
    o = F.P(a1 if hinge_far else a0, z0, d)
    ob.data.transform(Matrix.Translation(-o))
    ob.location = o
    ob['door_swing'] = swing if hinge_far else -swing


def hall(W, T, G, M, C):
    """小会议厅: a low hall against the 科技馆's west end on the site plan's 报告厅 outline, in the 科技馆's tiles. GUESS: all of its outside."""
    x0, x1, y0, y1 = KP.MX0, KP.MX1, KP.MY0, KP.MY1
    H, Pz = KP.MH, KP.MP
    wins = [(y, .85, *KP.M_WZ) for y in KP.M_WIN]
    door = (KP.M_DOOR[0], KP.M_DOOR[1], KP.M_REAR, KP.M_REAR + KP.M_DOOR[2])
    bands = [(0.0, GF + .25, 2), (GF + .25, Pz, 0)]
    for axis, c, side, a, b, ws, ex in (('x', y0, -1, x0, x1, [], []), ('y', x1, 1, y0, y1, wins, []), ('x', y1, 1, x0, x1, [], []), ('y', x0, -1, Y1, y1, [], [door])):
        _face(W, axis, c, side, a, b, bands, [_hole(w) for w in ws] + ex)
        for z0, z1, out in ((GF + .18, GF + .3, .07), (Pz - .08, Pz + .04, .06), (KP.M_WZ[1] + .20, KP.M_WZ[1] + .30, .05)) + (((KP.M_WZ[0] - .17, KP.M_WZ[0] - .02, .06),) if ws else ()):
            e0 = out if not (axis == 'y' and side < 0) else 0.0
            u = a - (0 if axis == 'x' else -.02 if side > 0 else 0)
            segs = [(u - (0 if axis == 'y' else (0 if side < 0 else out)), b + (e0 if axis == 'x' else 0))]
            if ex and door[2] < z1 and z0 < door[3]:
                segs = [(u, door[0]), (door[1], b)]
            for s0, s1 in segs:
                _bx(T, axis, c, side, s0, s1, -.02, out, z0, z1, 0)
        for w in ws:
            _window(W, T, G, axis, c, side, w, 'k', 1, 1)
        q = c - side * .25
        RK.quad(W, [RK.P3(axis, q, a, H), RK.P3(axis, q, b, H), RK.P3(axis, q, b, Pz), RK.P3(axis, q, a, Pz)], RK.nrm(axis, -side), 1)
        RK.quad(W, [RK.P3(axis, c, a, Pz - .01), RK.P3(axis, c, b, Pz - .01), RK.P3(axis, q, b, Pz - .01), RK.P3(axis, q, a, Pz - .01)], (0, 0, 1), 1)
    RK.quad(W, [(x0, y0, H), (x1, y0, H), (x1, y1, H), (x0, y1, H)], (0, 0, 1), 3)
    T.cyl((x0 - .10, y1 - .12, 0.0), (x0 - .10, y1 - .12, Pz - .2), .05, 3, seg=8)      # a downpipe in the corner
    # the glass door at the top of the steps: a pair of leaves
    F = LB.Face((x0, door[1]), (0, -1), door[1] - door[0])
    L, h, d, z = F.L, KP.M_DOOR[2], -.12, KP.M_REAR
    for a, b, z0, z1 in ((0, .06, 0, h), (L - .06, L, 0, h), (.06, L - .06, h - .08, h)):
        LB.fbox(T, F, a, b, z + z0, z + z1, d - .035, d + .035, 4)
    LB.glass_leaves('door_kjg_meet', F, .065, L - .065, z, h - .09, d, G.mats[0], M['door'], C)
    for a, sg in ((0.0, 1), (L, -1)):
        RK.quad(W, [F.P(a, z, 0), F.P(a, z, d), F.P(a, z + h, d), F.P(a, z + h, 0)], F.A * sg, 1)
    RK.quad(W, [F.P(0, z + h, 0), F.P(L, z + h, 0), F.P(L, z + h, d), F.P(0, z + h, d)], (0, 0, -1), 1)
    way_up(W, T)


def way_up(W, T):
    """The covered steps between the porch and the hall: tiles outside, plain light walls inside, two openings on the south, a handrail on the
    north wall (front_old.jpg). The steps themselves are in porch()."""
    x0, x1, y0, y1, R, Pz = KP.FX0, KP.MX0, KP.FY0, KP.FY1, KP.F_ROOF, KP.F_PAR
    ix0, iy0, ix1, iy1 = KP.FI
    zc, zt = KP.F_ZC, KP.M_REAR
    wins = [(x, .80, *KP.F_WZ) for x in KP.F_WIN]
    hs = [_hole(w) for w in wins]
    bands = [(0.0, GF + .25, 2), (GF + .25, Pz, 0)]
    for c, side, a, ws in ((y1, 1, x0, wins), (y0, -1, XN, [])):
        _face(W, 'x', c, side, a, x1, bands, [_hole(w) for w in ws])
        for z0, z1, out in ((GF + .18, GF + .3, .07), (Pz - .08, Pz + .04, .06)):
            _bx(T, 'x', c, side, a, x1, -.02, out, z0, z1, 0)
        q = c - side * .25
        RK.quad(W, [(a, q, R), (x1, q, R), (x1, q, Pz), (a, q, Pz)], (0, -side, 0), 1)
        RK.quad(W, [(a, c, Pz - .01), (x1, c, Pz - .01), (x1, q, Pz - .01), (a, q, Pz - .01)], (0, 0, 1), 1)
    RK.quad(W, [(x0, y0, R), (x1, y0, R), (x1, y1, R), (x0, y1, R)], (0, 0, 1), 3)
    # inside: both walls, the ceiling, the openings' sides with a white sill
    _face(W, 'x', iy0, 1, x0, x1, [(GF, zc, 1)], [], False)
    _face(W, 'x', iy1, -1, x0, x1, [(GF, zc, 1)], hs, False)
    RK.quad(W, [(x0, iy0, zc), (x1, iy0, zc), (x1, iy1, zc), (x0, iy1, zc)], (0, 0, -1), 1)
    for a, b, z0, z1 in hs:
        for x, sg in ((a, 1), (b, -1)):
            RK.quad(W, [(x, iy1, z0), (x, y1, z0), (x, y1, z1), (x, iy1, z1)], (sg, 0, 0), 1)
        RK.quad(W, [(a, iy1, z1), (b, iy1, z1), (b, y1, z1), (a, y1, z1)], (0, 0, -1), 1)
        T.box(a, iy1 - .04, z0 - .06, b, y1 + .06, z0 + .02, 0)
    # handrail on the north wall
    s0, s1, k = KP.F_S0, KP.F_S0 + (KP.M_SN - 1) * KP.M_ST, KP.M_SR
    y = iy0 + .08
    P = [Vector((s0 - .05, y, GF + k + .86)), Vector((s1 + .02, y, zt + .88)), Vector((s1 + .75, y, zt + .88))]
    for a, b in zip(P, P[1:]):
        T.cyl(a, b, .022, 1, seg=8)
    for q in (P[0].lerp(P[1], .08), P[0].lerp(P[1], .5), P[0].lerp(P[1], .92), P[1].lerp(P[2], .85)):
        T.cyl(q, q - Vector((0, .085, 0)), .012, 1, seg=6)


def porch(P, G, M, C):
    y = YS
    # steps (granite) and the landing in front of the doors
    for k in range(ST_N):
        y0 = y + PD - 0.2 + (ST_N - k) * ST_T          # bottom step is the furthest out
        P.box(ST_X0, y0 - ST_T, 0.0, ST_X1, y0, (k + 1) * ST_R, 0)
    P.box(ST_X0, y, 0.0, PX1, y + PD - 0.2, GF, 0)
    P.box(PX1, KP.FY1, 0.0, ST_X1, y + PD - 0.2, GF, 0)                       # (in front of the covered steps)
    y_end = y + PD - 0.2 + ST_N * ST_T
    P.box(ST_X0 - 0.8, y, 0.0, ST_X0, y_end - 0.8, GF + 0.3, 0)             # low end block at the east end
    # west side wall of the porch, east pillar, recess cladding, canopy + fascia
    zc0, zc1 = GF + 3.5, GF + 5.1                                             # soffit, fascia top
    a, b, zt = KP.F_BAY                                                       # in it the open bay with the steps up to the meeting hall
    P.box(PX1 - 1.0, y, GF, PX1, a, zc0, 0)
    P.box(PX1 - 1.0, b, GF, PX1, y + PD, zc0, 0)
    P.box(PX1 - 1.0, a, zt, PX1, b, zc0, 0)
    ix0, iy0, ix1, iy1 = KP.FI
    P.box(ix0, iy0, 0.0, KP.F_S0, iy1, GF, 0)
    for k in range(KP.M_SN):
        x = KP.F_S0 + k * KP.M_ST
        P.box(x, iy0, GF - .05, x + KP.M_ST if k < KP.M_SN - 1 else ix1, iy1, GF + (k + 1) * KP.M_SR, 0)
    P.box(PX0 + 0.25, y + PD - 0.75, GF, PX0 + 0.85, y + PD - 0.15, zc0, 0)
    P.box(PX0, y, zc0, PX1, y + PD, zc1, 0)                                   # canopy slab with a tall fascia
    P.box(PX0 + 0.85, y, GF, KP.DOORS[2] - 1.6, y + 0.05, zc0, 0)             # granite on the recess wall, over the doors
    P.box(KP.DOORS[2] - 1.6, y, GF + 3.1, PX1 - 1.0, y + 0.05, zc0, 0)
    # three glazed double doors (2.0 x 2.6) between 0.6 m granite pillars, transom lights above
    xs = [PX1 - 1.9 - i * 2.6 for i in range(3)]                              # door centres, west to east
    for i, xc in enumerate(xs):
        for e in (-1.3, 1.3):
            if i < 2 or e < 0:
                P.box(xc + e - 0.3, y, GF, xc + e + 0.3, y + 0.3, zc0, 0)          # pillar
        F = LB.Face((xc + 1.0, y), (-1, 0), 2.0)
        LB.out1(G, F, [F.P(.04, GF + 2.64, .02), F.P(1.96, GF + 2.64, .02), F.P(1.96, GF + 3.06, .02), F.P(.04, GF + 3.06, .02)])
        for a0, a1, z0, z1 in ((0, .05, 0, 3.1), (1.95, 2.0, 0, 3.1), (.05, 1.95, 2.58, 2.66), (.05, 1.95, 3.04, 3.1)):
            LB.fbox(P, F, a0, a1, GF + z0, GF + z1, -.06, .06, 1)
        LB.glass_leaves(f'door_kjg_main{i}', F, .055, 1.945, GF, 2.575, 0.0, G.mats[0], M['door'], C)
    # bronze wall lanterns on the two middle pillars, the dark plaque over the middle door
    for xc in (xs[0] - 1.3, xs[1] - 1.3):
        P.box(xc - 0.1, y + 0.3, GF + 1.85, xc + 0.1, y + 0.45, GF + 2.25, 3)
    # (owner's hall photos and the porch photo read together: 啟迪有方)
    P.box(xs[1] - 0.95, y + 0.05, GF + 3.12, xs[1] + 0.95, y + 0.12, GF + 3.48, 2)
    plaza.TEX_SIZE.setdefault('kjg_plaque', 1.0)
    PQ = MB('kjg_plaque_pic', [plaza.detail_mat('kjg_plaque', 0.4)], C)
    uvl = PQ.bm.loops.layers.uv.new('detail')
    w, zz = .72, GF + 3.30
    fq = PQ.bm.faces.new([PQ.bm.verts.new(v) for v in ((xs[1] + w, y + .124, zz - .165), (xs[1] - w, y + .124, zz - .165), (xs[1] - w, y + .124, zz + .165), (xs[1] + w, y + .124, zz + .165))])
    for lp, uv in zip(fq.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uvl].uv = uv
    PQ.finish(recalc=False)
    # gold characters on the fascia (owner photo: 科技館)
    text_obj('kjg_name', '科技館', F_SHU, 1.15, (( PX0 + PX1) / 2, y + PD + 0.03, (zc0 + zc1) / 2),
             (math.pi / 2, 0, math.pi), M['gold'], C, extrude=0.03, spacing=1.6)
