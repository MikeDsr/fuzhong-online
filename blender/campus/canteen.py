"""餐厅 — 智慧餐饮文化中心 (site plan xuesheng_canting + minzu_canting, one canteen: owner). Exterior; the inside is
canteen_in.py. Owner photos: refs/canteen_in/front_day.webp (the front: owner 2026-12-22, "食堂是有3楼的") and
refs/canteen/ (the west block, from the courts).

The main front follows front_day.webp, measured in the rectified photo (rows: u = photo metres, storeys 4.0):
  - its west part has three storeys flush with the front, two window bays wide, under a wide eave with a sloped
    band of small pink tiles; the east part has two storeys with the roof terrace on top behind a thin pipe rail
    (owner: one gets there from the 3rd floor by a small door, tables stand on it);
  - badge + 智慧餐饮文化中心 run between the 2nd floor windows and the 3rd floor's sills, on over the terrace part;
  - two groups of glass doors with a tiled pier between them, red strips across the leaves, a canopy with the same
    pink tiles, five wide steps, a yellow gas pipe that comes down at the east end;
  - beige split tiles in running bond.
West of it (refs/canteen/): a block of three storeys with a maroon band on top, single windows, on the ground floor a
dark door, a canopy and three AC units; on its west face rows of windows and a round badge high at the south end.

GUESSES: the photo's bays are 1.15 x as wide here (site plan: 29 m up to the jog in the south side), the window
bay east of the photo's last one, the part of the 3rd floor set back behind the terrace (stairs, counter), the terrace's
paving and tables, the font (黑体), the north and east faces (plain windows). The gold plate on the pier has small
print that is not legible: blank.
"""
import math
import bmesh
import bpy
from mathutils import Vector
from cbuild import MB, mat, text_obj
import plaza
import sports
from teach_old import Face, face_n, surface, weld

F_HEI = r'C:\Windows\Fonts\msyhbd.ttc'
SIGN = '智慧餐饮文化中心'
F0, FH = 0.6, 4.0                    # ground floor level, storey height


def zf(k):
    return F0 + k * FH


XJ = -125.31                         # junction with the west block (the front's west end)
YS, XS_E = 82.3, -159.0              # main block's south front (straightened: the plan's trace wobbles), its east end
WT = 0.35                            # outer wall


def su(u):
    """Metres east of the junction from the rectified photo's u."""
    return 1.2 + 1.15 * u


ENTR = [(su(9.7), su(12.7)), (su(13.45), su(16.45))]    # the two glass door groups (from, to east of the junction)
ENTR_H, DOOR_H, LEAF = 2.62, 2.20, 1.02                 # opening height, leaf height and width
_A = [(1.15, 1.75), (2.85,), (4.05, 4.62)]              # window patterns: mullions; pairs = a narrow light with transom
_B = [(6.5, 7.0), (9.25, 9.8), (12.05, 12.6)]
# windows of the main front: (floor, from, to, pattern) in photo u; the last one on each floor is a GUESS
_W = [(0, 0, 5.75, _A), (0, 6.5, 9.4, [(6.5, 7.0), (8.85, 9.4)]), (0, 16.9, 19.6, [(16.9, 17.35), (19.05, 19.6)]),
      (0, 20.45, 22.85, [(20.45, 20.9), (22.25, 22.85)]), (0, 24.35, 27.2, [(24.35, 24.8), (26.6, 27.2)]),
      (1, 0, 5.75, _A), (1, 6.5, 12.6, _B), (1, 13.4, 19.6, [(13.4, 13.85), (16.1, 16.65), (19.0, 19.6)]),
      (1, 20.45, 22.85, [(20.45, 20.9), (22.25, 22.85)]), (1, 24.35, 27.2, [(24.35, 24.8), (26.6, 27.2)]),
      (2, 0, 5.75, _A), (2, 6.5, 12.6, _B)]
WINS = [(k, su(a), su(b)) for k, a, b, _ in _W]
WIN_Z = (0.9, 3.2)                   # sill and head above the floor
TOP3 = (-150.9, -125.0, 59.0, 68.8)  # the 3rd floor's strip behind the terrace: x0, x1, y0, y1
XA = XJ - su(13.35)                  # ... and east end of its part that reaches the front (y1 .. YS)
T_DOOR = (-144.1, -143.1)            # the small door onto the terrace
T_WINS = [(-149.9, -147.1)]


def materials():
    return {
        'tile': mat('canteen_tile', (0.70, 0.63, 0.50), rough=0.7, var=0.25, var_scale=2.0, dark=0.9),
        'maroon': mat('canteen_maroon', (0.28, 0.06, 0.05), rough=0.55),
        'frame': mat('canteen_frame', (0.050, 0.040, 0.038), rough=0.4, metal=0.2),
        'dframe': mat('canteen_door_frame', (0.075, 0.030, 0.024), rough=0.4),
        'soffit': mat('canteen_soffit', (0.50, 0.475, 0.43), rough=0.85),
        'plate': mat('canteen_gold_plate', (0.62, 0.40, 0.08), rough=0.4),
        'letters': mat('canteen_letters', (0.86, 0.86, 0.90), rough=0.5),
        'ac': mat('ac_unit', (0.80, 0.80, 0.78), rough=0.5),
        'joint': mat('canteen_joint', (0.42, 0.37, 0.29), rough=0.9),
        'step': mat('canteen_step', (0.34, 0.325, 0.30), rough=0.75, var=0.4, var_scale=6, dark=0.85),
        'pave': mat('canteen_terrace_tile', (0.40, 0.375, 0.34), rough=0.8, var=0.3, var_scale=1.0, dark=0.88),
        'rail': mat('canteen_rail_grey', (0.42, 0.42, 0.42), rough=0.5),
        'red': mat('canteen_door_strip', (0.50, 0.03, 0.03), rough=0.4),
        'inox': mat('canteen_inox', (0.60, 0.61, 0.62), rough=0.3, metal=0.9),
        'dark': mat('canteen_dark_door', (0.05, 0.045, 0.045), rough=0.4),
        'pipe': mat('canteen_gas_pipe', (0.72, 0.46, 0.02), rough=0.45),
        'canopy': mat('canteen_canopy_green', (0.16, 0.20, 0.18), rough=0.5),
    }


def _near(p, q, tol=0.05):
    return abs(p[0] - q[0]) < tol and abs(p[1] - q[1]) < tol


def _outward(a, c, pts):
    """Unit outward normal of edge a->c of polygon pts."""
    d = c - a
    n = Vector((d.y, -d.x, 0)).normalized()
    ctr = sum((Vector((x, y, 0)) for x, y in pts), Vector()) / len(pts)
    return n if n.dot((a + c) / 2 - ctr) > 0 else -n


def _cornice(mb, pts, H, mi):
    """Maroon band round the top of the walls (track photo)."""
    n = len(pts)
    for i in range(n):
        a, c = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        if (c - a).length < 0.3:
            continue
        o = _outward(a, c, pts) * 0.05
        u = (c - a).normalized() * 0.06
        mb.bar(a - u + o + Vector((0, 0, H + 0.55)), c + u + o + Vector((0, 0, H + 0.55)), 0.12, 0.7, mi)


def _badge(C, centre, normal, r, name):
    b = MB(name, [sports.panel_mat('school_badge')], C)
    bm = b.bm
    uvl = bm.loops.layers.uv.new('detail')
    side = Vector((-normal.y, normal.x, 0)).normalized()     # left -> right seen from the front
    ring = [bm.verts.new(centre + side * (r * math.cos(a)) + Vector((0, 0, r * math.sin(a))))
            for a in [2 * math.pi * k / 32 for k in range(32)]]
    f = bm.faces.new(ring)
    for lp, k in zip(f.loops, range(32)):
        a = 2 * math.pi * k / 32
        lp[uvl].uv = (0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a))
    f.normal_update()
    if f.normal.dot(normal) < 0:
        f.normal_flip()
    b.finish(recalc=False)


def _cut(ob, box):
    """Remove the part of ob's faces inside box (x0, x1, y0, y1, z0, z1), cut clean along its planes."""
    x0, x1, y0, y1, z0, z1 = box
    bm = bmesh.new()
    bm.from_mesh(ob.data)

    def touching():
        out = []
        for f in bm.faces:
            lo = [min(v.co[i] for v in f.verts) for i in range(3)]
            hi = [max(v.co[i] for v in f.verts) for i in range(3)]
            if lo[0] < x1 and hi[0] > x0 and lo[1] < y1 and hi[1] > y0 and lo[2] < z1 and hi[2] > z0:
                out.append(f)
        return out
    for co, no in (((x0, 0, 0), (1, 0, 0)), ((x1, 0, 0), (1, 0, 0)), ((0, y0, 0), (0, 1, 0)), ((0, y1, 0), (0, 1, 0)),
                   ((0, 0, z0), (0, 0, 1)), ((0, 0, z1), (0, 0, 1))):
        fs = touching()
        geo = list({e for f in fs for e in f.edges}) + list({v for f in fs for v in f.verts}) + fs
        bmesh.ops.bisect_plane(bm, geom=geo, plane_co=co, plane_no=no, dist=1e-5)
    dead = [f for f in bm.faces if x0 < f.calc_center_median().x < x1 and y0 < f.calc_center_median().y < y1
            and z0 < f.calc_center_median().z < z1]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.to_mesh(ob.data)
    bm.free()


def _opening(mb, glass, fr, axis_x0, axis_x1, z0, z1, y, mi_wall, panes, depth=0.14, side=1, transom=None):
    """A window in a wall along x whose outer face is y (facing side * +y): reveals, glass set back, dark frame."""
    yg = y - side * depth
    q = [(axis_x0, z0), (axis_x1, z0), (axis_x1, z1), (axis_x0, z1)]
    for (xa, za), (xb, zb) in zip(q, q[1:] + q[:1]):                    # reveals, facing into the opening
        P = [Vector((xa, y, za)), Vector((xb, y, zb)), Vector((xb, y - side * WT, zb)), Vector((xa, y - side * WT, za))]
        c = Vector(((axis_x0 + axis_x1) / 2, y - side * WT / 2, (z0 + z1) / 2))
        n = (P[1] - P[0]).cross(P[2] - P[0])
        if n.dot(c - (P[0] + P[1]) / 2) < 0:
            P.reverse()
        f = mb.bm.faces.new([mb.bm.verts.new(p) for p in P])
        f.material_index = mi_wall
    P = [Vector((axis_x0, yg, z0)), Vector((axis_x1, yg, z0)), Vector((axis_x1, yg, z1)), Vector((axis_x0, yg, z1))]
    if (P[1] - P[0]).cross(P[2] - P[0]).y * side < 0:
        P.reverse()
    glass.bm.faces.new([glass.bm.verts.new(p) for p in P])
    w = 0.035

    def B(xa, xb, za, zb, d=0.045):
        fr.box(min(xa, xb), yg - d, za, max(xa, xb), yg + d, zb, 0)
    B(axis_x0, axis_x0 + 2 * w, z0, z1)
    B(axis_x1 - 2 * w, axis_x1, z0, z1)
    B(axis_x0 + 2 * w, axis_x1 - 2 * w, z0, z0 + 2 * w)
    B(axis_x0 + 2 * w, axis_x1 - 2 * w, z1 - 2 * w, z1)
    W = axis_x1 - axis_x0
    for p in panes:                                                    # mullions; narrow lights have a transom
        x = axis_x0 + W * p[0]
        B(x - w, x + w, z0 + 2 * w, z1 - 2 * w, 0.04)
        if len(p) > 1:
            x2 = axis_x0 + W * p[1]
            zt = z0 + (z1 - z0) * 0.66
            B(min(x, x2) + w, max(x, x2) - w, zt - w, zt + w, 0.038)


def _panes(w):
    """Side windows: narrow opening lights with a transom beside a wide fixed pane."""
    return [(0.17, 0.0), (0.83, 1.0)] if w > 2.6 else [(0.5, 1.0)]


def _pattern(a, b, pat):
    """A window's mullions as fractions from its east end (x grows westwards), for _opening."""
    f = [1 - (p - a) / (b - a) for m in pat for p in m]
    out, i = [], 0
    for m in pat:
        q = f[i:i + len(m)]
        i += len(m)
        if len(q) == 1:
            out.append((q[0],))
        elif q[1] < 1e-6:                                  # narrow light at the window's end: one mullion
            out.append((q[0], 0.0))
        elif q[0] > 1 - 1e-6:
            out.append((q[1], 1.0))
        else:
            out += [(q[0],), (q[1], q[0])]
    return out


def _eave(tile, plain, path, prof, tile_seg, ends):
    """Sweeps the profile [(out, z), ..] along path [(point, outward, mitre)]; face tile_seg gets the tile material's
    MB, the rest the plain one; the ends are closed where asked."""
    rows = [[Vector((p[0] + m[0] * o, p[1] + m[1] * o, z)) for o, z in prof] for p, m in path]
    mid = sum((q for r in rows for q in r), Vector()) / (len(rows) * len(prof))
    n = len(prof)
    for r0, r1 in zip(rows, rows[1:]):
        c = sum(r0 + r1, Vector()) / (2 * n)
        for i in range(n):
            j = (i + 1) % n
            q = [r0[i], r1[i], r1[j], r0[j]]
            face_n(tile if i == tile_seg else plain, q, sum(q, Vector()) / 4 - c, 0)
    for r, on in ((rows[0], ends[0]), (rows[-1], ends[1])):
        if on:
            face_n(plain, r, sum(r, Vector()) / n - mid, 0)


def _leaf(C, T, M, name, x_h, x_e, y, swing):
    """One glass door leaf (front_day.webp): dark frame, clear glass, red strip, long steel pull."""
    d = MB(name, [T['dframe'], bpy.data.materials['clear_glass'], T['red'], T['inox']], C)
    a, b = sorted((x_h, x_e))
    a, b = a + 0.004, b - 0.004
    z0, z1, w = F0 + 0.012, F0 + DOOR_H - 0.004, 0.075
    d.box(a, y - .022, z0, a + w, y + .022, z1, 0)
    d.box(b - w, y - .022, z0, b, y + .022, z1, 0)
    d.box(a + w, y - .022, z0, b - w, y + .022, z0 + 0.16, 0)
    d.box(a + w, y - .022, z1 - w, b - w, y + .022, z1, 0)
    d.box(a + w, y - .005, z0 + 0.16, b - w, y + .005, z1 - w, 1)
    d.box(a + w, y - .008, z0 + 0.92, b - w, y + .008, z0 + 1.04, 2)
    xp = x_e + (0.11 if x_h > x_e else -0.11)
    for s in (-1, 1):
        d.cyl((xp, y + s * .06, z0 + .72), (xp, y + s * .06, z0 + 1.42), 0.013, mat=3, seg=8)
        for z in (.80, 1.34):
            d.cyl((xp, y + s * .02, z0 + z), (xp, y + s * .06, z0 + z), 0.009, mat=3, seg=6)
    ob = d.finish(recalc=False)
    from mathutils import Matrix
    hinge = Vector((x_h, y, F0))
    ob.data.transform(Matrix.Translation(-hinge))
    ob.location = hinge
    ob['door_swing'] = swing


def build(M, C, building, b_main, b_west):
    T = materials()
    M['canteen_tile'] = T['tile']
    if 'clear_glass' not in bpy.data.materials:
        mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02, transmission=1.0)
    # the main block's outline with its south side straightened
    north = [tuple(p) for p in b_main['polygon'] if p[1] < 60]
    poly = [(-125.46, 56.66), (XJ, YS), (XS_E, YS), (-161.11, 80.75), (-161.76, 78.77)] + \
        [p for p in north if p != (-125.46, 56.66)]
    south = lambda a, c: abs(a.y - c.y) < 0.02 and a.y > 80                       # noqa: E731
    west_side = lambda a, c: a.x > -126 and c.x > -126                            # noqa: E731
    main = dict(b_main, floors=2, polygon=poly)
    west = dict(b_west, floors=3)
    wp = [tuple(p) for p in b_west['polygon']]
    Hm = building(M, C, main, 'hall', {'wall': 'canteen_tile', 'fh': FH, 'skip_win': lambda a, c: south(a, c) or west_side(a, c)})
    Hw = building(M, C, west, 'hall', {'wall': 'canteen_tile', 'fh': FH, 'sp': 3.7, 'ww': 1.9, 'wh': 2.3,
                                       'skip_win': lambda a, c: min(a.y, c.y) > 81})
    ob = bpy.data.objects
    bm_, bw_ = ob['bld_xuesheng_canting'], ob['bld_minzu_canting']
    X0, X1, Y0, Y1 = TOP3
    _cut(bm_, (XS_E + .01, XJ + .5, YS - .02, YS + .02, -1, Hm + .95))            # south wall: rebuilt with openings
    _cut(bm_, (-126.2, -124.7, 50, YS - 0.26, Hm - .02 + .03, Hm + 1))             # parapet along the west block
    _cut(bm_, (X0, X1 + .3, Y0, Y1, Hm - .02, Hm + 1))                             # roof under the 3rd floor
    _cut(bm_, (XA, X1 + .3, Y1 - .01, YS - .005, Hm - .02, Hm + 1))                 # ... and under its front part
    _cut(ob['bld_xuesheng_canting_frames'], (XS_E - .1, XJ + .2, YS - .06, YS + .2, 4.3, 4.9))   # no floor band (photo)
    for n in ('bld_minzu_canting', 'bld_minzu_canting_windows', 'bld_minzu_canting_frames'):
        _cut(ob[n], (-125.7, -124.3, Y0 + .3, Y1 - .3, Hm + .02, Hm + FH - .25))   # the 3rd floor runs through
    d = MB('canteen_detail', [T['maroon'], T['frame'], M['glass'], T['ac'], T['tile'], T['joint'], T['dark'], T['canopy'],
                              T['pipe'], T['plate']], C)
    _cornice(d, wp, Hw, 0)

    # ---- the front (faces south, +y): x = XJ - s, s = metres east of the junction
    # its tiles with their joints are a detail texture (light map: thin joint strips and loose wall pieces baked patchy)
    plaza.TEX_SIZE['canteen_tile'] = 1.92
    plaza.TEX_SIZE['canteen_eave'] = 1.0
    wall = MB('canteen_front', [plaza.detail_mat('canteen_tile', 0.7)], C)
    base = MB('canteen_front_base', [M['plinth']], C)
    glass = MB('canteen_front_glass', [M['glass']], C)
    fr = MB('canteen_front_frames', [T['frame']], C)
    F = Face(Vector((0, 1, 0)), YS)
    holes = []
    for k, s0, s1 in WINS:
        holes.append((XJ - s1, XJ - s0, zf(k) + WIN_Z[0], zf(k) + WIN_Z[1]))
    doors = [(XJ - s1, XJ - s0, F0, F0 + ENTR_H) for s0, s1 in ENTR]
    z3 = zf(3)                                            # top of the 3rd floor's walls

    def A(x):
        return F.a_of(x, YS)
    hs = []
    for h in holes + doors:
        a, b = sorted((A(h[0]), A(h[1])))
        hs.append(dict(a0=a, a1=b, z0=h[2], z1=h[3]))
    a0, a1 = sorted((A(XS_E), A(XJ)))
    surface(base, F, a0, a1, 0.0, F0, [], 0, d=0.0, nrm=F.n)
    base.finish(recalc=False)
    surface(wall, F, a0, a1, F0, Hm + 0.9, hs, 0, d=0.0, nrm=F.n)
    a2 = sorted((A(XA), A(XJ)))
    surface(wall, F, a2[0], a2[1], Hm + 0.9, z3, hs, 0, d=0.0, nrm=F.n)
    face_n(wall, [(XJ, 81.6, Hm + .9), (XJ, YS, Hm + .9), (XJ, YS, z3), (XJ, 81.6, z3)], Vector((1, 0, 0)), 0)
    Y1_ = TOP3[3]
    face_n(wall, [(XA, Y1_, Hm), (XA, YS, Hm), (XA, YS, z3), (XA, Y1_, z3)], Vector((-1, 0, 0)), 0)
    for h, (k, ua, ub, pat) in zip(holes, _W):
        _opening(wall, glass, fr, h[0], h[1], h[2], h[3], YS, 0, _pattern(ua, ub, pat))
    # entrance: two openings; in each a pair of glass leaves between fixed lights, a glazed transom over them
    tg = MB('canteen_door_transom', [bpy.data.materials['clear_glass'], T['red']], C)
    df = MB('canteen_door_frames', [T['dframe']], C)
    yd = YS - 0.16
    for (xa, xb, _, zt), tag in zip(doors, 'ab'):
        for x, n in ((xa, 1), (xb, -1)):
            face_n(wall, [(x, YS, F0), (x, YS - WT, F0), (x, YS - WT, zt), (x, YS, zt)], Vector((n, 0, 0)), 0)
        face_n(wall, [(xa, YS, zt), (xb, YS, zt), (xb, YS - WT, zt), (xa, YS - WT, zt)], Vector((0, 0, -1)), 0)
        m = (xa + xb) / 2
        l0, l1, w = m - LEAF, m + LEAF, .035
        zd = F0 + DOOR_H
        for x0, x1 in ((xa, xa + 2 * w), (l0 - 2 * w, l0), (l1, l1 + 2 * w), (xb - 2 * w, xb)):
            df.box(x0, yd - .05, F0, x1, yd + .05, zt - .07, 0)
        df.box(xa, yd - .05, zt - .07, xb, yd + .05, zt, 0)
        for x0, x1 in ((xa + 2 * w, l0 - 2 * w), (l0, l1), (l1 + 2 * w, xb - 2 * w)):
            df.box(x0, yd - .05, zd, x1, yd + .05, zd + .08, 0)
            tg.box(x0, yd - .005, zd + .08, x1, yd + .005, zt - .07, 0)
            if x0 != l0:                                      # fixed light: foot rail, glass, red strip
                df.box(x0, yd - .05, F0, x1, yd + .05, F0 + .10, 0)
                tg.box(x0, yd - .005, F0 + .10, x1, yd + .005, zd, 0)
                tg.box(x0, yd - .008, F0 + 0.93, x1, yd + .008, F0 + 1.05, 1)
        _leaf(C, T, M, f'door_canteen_{tag}_0', l0, m, yd, -88.0)
        _leaf(C, T, M, f'door_canteen_{tag}_1', l1, m, yd, 88.0)
    tg.finish(recalc=False)
    df.finish(recalc=False)
    xp = (doors[0][0] + doors[1][1]) / 2                      # gold plate on the pier (its print is not legible)
    d.box(xp - .33, YS + .004, F0 + 1.98, xp + .33, YS + .035, F0 + 2.46, 9)
    # canopy: tiled band leaning in at the top, plain soffit
    ev = MB('canteen_eaves', [plaza.detail_mat('canteen_eave', 0.6)], C)
    sf = MB('canteen_eave_soffit', [T['soffit']], C)
    cx0, cx1, zc0 = doors[1][0] - .55, doors[0][1] + .55, F0 + ENTR_H + .06
    out = 1.35
    _eave(ev, sf, [((cx1, YS), (1, 0)), ((cx1, YS + out), (1, 1)), ((cx0, YS + out), (-1, 1)), ((cx0, YS), (-1, 0))],
          [(-.30, zc0), (.12, zc0), (0.0, zc0 + .34), (-.30, zc0 + .34)], 1, (0, 0))
    sf.box(cx0 + .29, YS, zc0 + .05, cx1 - .29, YS + out - .29, zc0 + .30, 0)
    # eave of the 3rd floor's front part, returning along its east side
    _eave(ev, sf, [((XJ, YS), (0, 1)), ((XA, YS), (-1, 1)), ((XA, Y1_), (-1, 0))],
          [(-.25, z3 - .14), (.72, z3 - .14), (.34, z3 + .92), (-.25, z3 + .92)], 1, (1, 1))
    _eave(sf, sf, [((XJ, YS), (0, 1)), ((XA, YS), (-1, 1)), ((XA, Y1_), (-1, 0))],
          [(-.28, z3 + .92), (.42, z3 + .92), (.42, z3 + 1.0), (-.28, z3 + 1.0)], 1, (1, 1))
    plaza.detail_uv(ev)
    ev.finish(recalc=False)
    sf.finish(recalc=False)
    # landing and steps (front_day.webp: five wide ones, longer towards the east)
    st = MB('canteen_steps', [T['step']], C)
    xw, xe = doors[0][1] + .75, doors[1][0] - 1.5
    for i in range(5):
        o = 0.32 * i
        st.box(xe - o * 1.6, YS + 0.004, 0.0, xw + o, YS + 1.7 + o, F0 - 0.12 * i, 0)
    for xa, xb, _, _ in doors:
        st.box(xa, YS - WT, 0.0, xb, YS + 0.002, F0, 0)
    st.finish(bevel=0.008)
    import canteen_in
    # the yellow gas pipe: along the wall over the ground floor at the east end, an elbow, down to the ground
    pipe = MB('canteen_pipe_rails', [T['pipe'], T['dark']], C)       # (vertex bake with split edges: bake_export SPLIT_KEYS)
    px, pz, py, r_ = XJ - su(20.0), F0 + 3.78, YS + .24, .055
    pipe.cyl((px, py, .0), (px, py, .30), r_ + .012, mat=1, seg=12)
    arc = [Vector((px - .16 + .16 * math.cos(t), py, pz - .16 + .16 * math.sin(t))) for t in [math.pi / 2 * k / 6 for k in range(7)]]
    xw_ = XS_E + .3
    arc2 = [Vector((xw_ + .16 - .16 * math.sin(t), py - .16 + .16 * math.cos(t), pz)) for t in [math.pi / 2 * k / 6 for k in range(7)]]
    canteen_in.tube(pipe, [Vector((px, py, .28))] + arc + arc2 + [Vector((xw_, YS - .02, pz))], r_, 0, seg=12)
    for x in (px - 1.2, px - 3.4, px - 5.6):
        pipe.box(x - .025, YS + .01, pz - .09, x + .025, py, pz - .05, 1)
    for z in (1.2, 2.9):
        pipe.box(px - .025, YS + .01, z - .02, px + .025, py, z + .02, 1)
    pipe.finish(recalc=False)

    # ---- sign: badge and the characters between the 2nd floor windows and the wall top (photo spacing)
    zc = zf(1) + WIN_Z[1] + 0.86
    _badge(C, Vector((XJ - su(1.32), YS + .05, zc)), Vector((0, 1, 0)), 0.58, 'canteen_badge')
    at = (3.8, 6.23, 8.7, 11.25, 13.8, 16.15, 18.5, 21.05)
    for i, ch in enumerate(SIGN):
        text_obj(f'canteen_sign_{i}', ch, F_HEI, 1.12, Vector((XJ - su(at[i]), YS + .10, zc)), (math.pi / 2, 0, math.pi),
                 T['letters'], C, extrude=0.04)       # 6 cm off the wall: touching it their sides baked black

    # ---- the terrace: paving, balustrade on the parapet, the 3rd floor over the north part
    t = MB('canteen_terrace', [T['pave']], C)
    zt_ = Hm + 0.004
    t.box(XS_E - .9, Y1, Hm - .05, XA, YS - 0.27, zt_, 0)
    t.finish(recalc=False)
    r = MB('canteen_terrace_rails', [T['rail']], C)
    zr = Hm + 0.9
    path = [(XA, YS - .19), (XS_E + .1, YS - .19), (-160.85, 80.62), (-161.52, 78.75), (-161.58, 56.6)]
    for (ax, ay), (bx, by) in zip(path, path[1:]):              # thin pipe rail (photo): posts, three bars
        a, b = Vector((ax, ay, 0)), Vector((bx, by, 0))
        for z in (.14, .33, .52):
            r.cyl(a + Vector((0, 0, zr + z)), b + Vector((0, 0, zr + z)), .024 if z > .5 else .013, seg=8)
        n = max(1, round((b - a).length / 2.3))
        for i in range(n + 1):
            p = a + (b - a) * i / n
            r.cyl((p.x, p.y, zr), (p.x, p.y, zr + .52), .022, seg=8)
    r.finish(recalc=False)
    top = MB('canteen_top', [T['tile'], M['roof'], T['maroon']], C)
    z0, z1 = Hm, Hm + FH
    FS = Face(Vector((0, 1, 0)), Y1)
    th = [(T_DOOR[0], T_DOOR[1], z0, z0 + 2.15)] + [(a, b, z0 + WIN_Z[0], z0 + 2.9) for a, b in T_WINS]
    hs = []
    for h in th:
        a, b = sorted((FS.a_of(h[0], Y1), FS.a_of(h[1], Y1)))
        hs.append(dict(a0=a, a1=b, z0=h[2], z1=h[3]))
    a0, a1 = sorted((FS.a_of(X0, Y1), FS.a_of(XA, Y1)))
    surface(top, FS, a0, a1, z0, z1 + .4, hs, 0, d=0.0, nrm=FS.n)
    for n, c, p, q in ((Vector((0, -1, 0)), (X0, Y0), X0, X1), (Vector((-1, 0, 0)), (X0, Y0), Y0, Y1)):
        G = Face(n, n.dot(Vector((*c, 0))))
        ea = sorted((G.a_of(p, Y0), G.a_of(q, Y0)) if n.y else (G.a_of(X0, p), G.a_of(X0, q)))
        surface(top, G, ea[0], ea[1], z0, z1 + .4, [], 0, d=0.0, nrm=G.n)
    top.box(X0 + .01, Y0 + .01, z1, X1, Y1 - .01, z1 + .38, 1)
    top.box(XA + .02, Y1 - .01, z1 - .01, XJ - .01, YS - .02, z1 + .3, 1)
    for a, b in (((X0, Y1), (XA, Y1)), ((X0, Y0), (X0, Y1)), ((X0, Y0), (X1, Y0))):
        top.bar(Vector((*a, z1 + .32)), Vector((*b, z1 + .32)), 0.30, 0.42, 2)
    for a, b in T_WINS:
        _opening(top, glass, fr, a, b, z0 + WIN_Z[0], z0 + 2.9, Y1, 0, _panes(b - a))
    x0, x1 = T_DOOR
    for xa_, xb_ in ((x0, x0 + .05), (x1 - .05, x1)):
        fr.box(xa_, Y1 - .30, z0, xb_, Y1 + .01, z0 + 2.15, 0)
    fr.box(x0 + .05, Y1 - .30, z0 + 2.10, x1 - .05, Y1 + .01, z0 + 2.15, 0)
    weld(top)
    top.finish(recalc=False)
    dm = MB('door_canteen_t_0', [T['frame'], bpy.data.materials['clear_glass'], T['inox']], C)     # the small door (GUESS)
    a_, b_, y_ = x0 + .055, x1 - .055, Y1 - .12
    for q in ((a_, b_, .02, .95), (a_, b_, 1.98, 2.09), (a_, a_ + .1, .95, 1.98), (b_ - .1, b_, .95, 1.98)):
        dm.box(q[0], y_ - .022, z0 + q[2], q[1], y_ + .022, z0 + q[3], 0)
    dm.box(a_ + .1, y_ - .005, z0 + .95, b_ - .1, y_ + .005, z0 + 1.98, 1)
    for s in (-1, 1):
        dm.box(a_ + .03, y_ + s * .045 - .008, z0 + 1.0, a_ + .15, y_ + s * .045 + .008, z0 + 1.03, 2)
        dm.box(a_ + .03, min(y_, y_ + s * .045), z0 + 1.005, a_ + .05, max(y_, y_ + s * .045), z0 + 1.025, 2)
    o_ = dm.finish(recalc=False)
    from mathutils import Matrix
    hinge = Vector((b_, y_, z0))
    o_.data.transform(Matrix.Translation(-hinge))
    o_.location = hinge
    o_['door_swing'] = -90.0                             # out onto the terrace

    # ---- the west block's south face (photo canteen_front_courts.png), s = metres east of its west corner
    c0, c1 = Vector((-112.58, 81.87, 0)), Vector((-124.84, 81.94, 0))
    u = (c1 - c0).normalized()

    def W(s0, s1, t0, t1, za, zb, mi, mb=d):
        m = c0 + u * ((s0 + s1) / 2) + Vector((0, (t0 + t1) / 2, (za + zb) / 2))
        mb.bar(m - u * (s1 - s0) / 2, m + u * (s1 - s0) / 2, t1 - t0, zb - za, mi)
    wins = [(k, s) for k in (1, 2) for s in (2.0, 7.85, 10.6)] + [(0, 10.6)]
    for k, s in wins:
        za, zb = zf(k) + .85, zf(k) + 3.2
        p0, p1 = c0 + u * (s - .85), c0 + u * (s + .85)
        P = [Vector((p0.x, p0.y + .03, za)), Vector((p1.x, p1.y + .03, za)), Vector((p1.x, p1.y + .03, zb)), Vector((p0.x, p0.y + .03, zb))]
        if (P[1] - P[0]).cross(P[2] - P[0]).y < 0:
            P.reverse()
        glass.bm.faces.new([glass.bm.verts.new(v) for v in P])
        for q in ((s - .92, s - .82, za, zb), (s + .82, s + .92, za, zb), (s - .82, s + .82, za - .03, za + .07),
                  (s - .82, s + .82, zb - .07, zb + .03), (s - .82, s + .82, za + 1.15, za + 1.23), (s - .035, s + .035, za + .07, za + 1.15)):
            W(q[0], q[1], .01, .09, q[2], q[3], 1)
    W(1.25, 2.75, .0, .05, 0.12, 2.75, 6)                                        # dark door
    W(1.05, 3.6, .0, .06, 3.15, 3.55, 6)                                         # dark board over it (blank)
    W(0.05, 9.3, .0, 1.1, 4.02, 4.10, 7)                                          # canopy
    for s, w, h in ((4.95, .85, .62), (6.45, .85, .62), (8.7, .85, 1.25)):
        W(s - w / 2, s + w / 2, .12, .46, 3.35 - h, 3.35, 3)
        for j in range(1 if h < 1 else 2):
            c = c0 + u * (s - .1) + Vector((0, .465, 3.35 - .31 - j * .62))
            d.cyl(c, c + Vector((0, .015, 0)), .24, mat=1, seg=20)
        for sg in (-1, 1):
            W(s + sg * .3 - .02, s + sg * .3 + .02, .0, .44, 3.35 - h - .05, 3.35 - h, 1)
    # badge on the west face, high up at the south end (track photo)
    _badge(C, Vector((-112.53, 80.3, Hw - 1.0)), Vector((1, 0, 0)), 0.7, 'canteen_badge_w')
    d.finish(recalc=False)
    weld(wall)
    plaza.detail_uv(wall)
    wall.finish(recalc=False)
    glass.finish(recalc=False)
    fr.finish(recalc=False)
    canteen_in.terrace(C, Hm + .004)
    return {'xuesheng_canting': Hm, 'minzu_canting': Hw}
