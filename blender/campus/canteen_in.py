"""餐厅 inside: three floors and the roof terrace (exterior: canteen.py). Baked on its own like the 教学楼 interior:
  bake_export.py -- --only canteen_in --out web/public/assets/canteen_in

Owner (2026-12-22): "食堂进门，前面是个西点吧台，过吧台右前方就是楼梯，右边是取餐的地方，还有结账的那个机器。上楼后二楼也类似
(但没有西点吧台了)，东边是取餐的，中间也有结账的机子。上到三楼，其他差不多，但被压缩了一部分，从一个小门能出去到外面露台，露台也有一些餐桌".

Photos refs/canteen_in/: f1_* (1F: bakery bar, stairs, hall, serving counter, checkout consoles, ginkgo + lime table),
douyin_sheet_* (1F video), wx_* (a hall with grey-brown dado, wall fans, the dark notice wall: taken as the 2F).
How the plan follows from them (looking from the bar to the east: stairs on the left = north, wood wall with the white
letters along the north side, counters at the far right = east; from the lime table to the north: orange wall on the
left, wood wall in the middle, counters on the right):

      north   orange wall | ........ | stairs | wood wall |  kitchen
              tables                              tables  | c
              ........   | BAR  |  checkout   belts       | o  (east = -X)
      south   ........   entrance   lime table            | u nter

GUESSES: all sizes, column grid, how many tables, the 2F/3F details beyond the photos, the kitchen's fittings, that
the 3F lies over the west block and the main block's north part (its south is the terrace), the terrace furniture.
Frame: Blender / campus: -X = east, +Y = south.
"""
import json
import math
import os
import random
import bmesh
import bpy
from mathutils import Matrix, Vector
from cbuild import MB, mat, text_obj
import plaza
import sports
import teach_in as TI
from teach_in import hbox, lbox, rect_h, wall_face
import canteen as CT
from canteen import F0, FH, zf, YS, XJ

UV = json.load(open(os.path.join(plaza.TEX, 'cin_uv.json'), encoding='utf-8'))
SLAB = 0.12
XW, XE = -125.75, -151.6              # hall: west wall, front of the serving counters (east)
YN, YSI = 59.3, YS - CT.WT            # north and south inner faces
KX = -156.0                           # kitchen's back wall
SX = (-139.35, -141.35, -141.55, -143.55)      # stairs: up-lane (west), return lane (east)
SY0, SY1 = 61.0, 64.3                 # flights between the half landing (north) and the floor edge
NR, TREAD = 12, 0.30
RISE = FH / 2 / NR
COLX, COLY = (-130.9, -138.1, -145.3), (66.4, 74.2)
CW = 0.65
# 3rd floor: the west block and the strip over the main block's north part
WX0, WX1, WY0, WY1 = -124.45, -113.1, 56.95, 81.5
TX0, TY1 = CT.TOP3[0] + 0.35, CT.TOP3[3] - 0.30
X3 = -146.6                           # 3F counter front
rng = random.Random(22)
NAMES = ['white', 'ceil', 'dado1', 'strip1', 'dado2', 'orange', 'mural', 'seat', 'top', 'tube', 'inox', 'black', 'lamp',
         'lamp_body', 'red', 'yellow', 'blue', 'blk', 'lime', 'leaf_y', 'bark', 'green', 'shelfwood', 'riser', 'tread',
         'steelrail', 'console', 'silver', 'redline', 'postwood', 'doorwood', 'darkglass', 'tray', 'cream', 'cake1', 'cake2',
         'glow', 'pot', 'orange_p', 'fan', 'exit_emit', 'tape_y', 'coffee_red', 'gold', 'blueled', 'binblue', 'radiator',
         'book0', 'book1', 'book2', 'book3', 'book4', 'book5', 'milk', 'cactus', 'clear', 'jar', 'paper', 'curtain', 'soil']


def materials():
    m = lambda n, c, **k: mat('cin_' + n, c, **k)                      # noqa: E731
    T = {
        'white': m('white', (0.70, 0.70, 0.68), rough=0.9, var=0.05, var_scale=2, dark=0.96),
        'ceil': m('ceil', (0.76, 0.76, 0.75), rough=0.95),
        'dado1': m('dado1', (0.42, 0.46, 0.50), rough=0.5), 'strip1': m('strip1', (0.10, 0.10, 0.11), rough=0.5),
        'dado2': m('dado2', (0.175, 0.145, 0.125), rough=0.45),
        'orange': m('orange', (0.72, 0.19, 0.05), rough=0.8), 'mural': m('mural', (0.045, 0.060, 0.090), rough=0.6),
        'seat': m('seat', (0.66, 0.50, 0.30), rough=0.4), 'top': m('top', (0.74, 0.69, 0.57), rough=0.3),
        'tube': m('tube', (0.012, 0.012, 0.013), rough=0.35), 'inox': m('inox', (0.60, 0.61, 0.62), rough=0.25, metal=0.9),
        'black': m('black', (0.030, 0.031, 0.036), rough=0.45), 'lamp': m('lamp', (0.95, 0.97, 1.0), emit=6.0),
        'lamp_body': m('lamp_body', (0.75, 0.75, 0.74), rough=0.5), 'red': m('red', (0.50, 0.022, 0.026), rough=0.3),
        'yellow': m('yellow', (0.80, 0.56, 0.018), rough=0.3), 'blue': m('blue', (0.016, 0.16, 0.48), rough=0.3),
        'blk': m('blk', (0.012, 0.012, 0.013), rough=0.3), 'lime': m('lime', (0.46, 0.55, 0.012), rough=0.15),
        'leaf_y': m('leaf_y', (0.90, 0.68, 0.008), rough=0.7, emit=0.06), 'bark': m('bark', (0.030, 0.020, 0.013), rough=0.95),
        'green': m('green', (0.075, 0.23, 0.035), rough=0.7), 'shelfwood': m('shelfwood', (0.60, 0.40, 0.19), rough=0.5),
        'riser': m('riser', (0.30, 0.040, 0.022), rough=0.5), 'tread': m('tread', (0.115, 0.055, 0.045), rough=0.5),
        'steelrail': m('steelrail', (0.62, 0.63, 0.65), rough=0.3, metal=0.8),
        'console': m('console', (0.026, 0.027, 0.031), rough=0.35), 'silver': m('silver', (0.52, 0.53, 0.55), rough=0.3),
        'redline': m('redline', (0.95, 0.05, 0.03), emit=2.5), 'postwood': m('postwood', (0.62, 0.36, 0.10), rough=0.45),
        'doorwood': m('doorwood', (0.20, 0.095, 0.040), rough=0.45), 'darkglass': m('darkglass', (0.030, 0.038, 0.045), rough=0.1),
        'tray': m('tray', (0.028, 0.025, 0.025), rough=0.6), 'cream': m('cream', (0.80, 0.76, 0.66), rough=0.35),
        'cake1': m('cake1', (0.70, 0.42, 0.14), rough=0.7), 'cake2': m('cake2', (0.36, 0.13, 0.04), rough=0.7),
        'glow': m('glow', (1.0, 0.72, 0.36), emit=3.0), 'pot': m('pot', (0.78, 0.76, 0.72), rough=0.4),
        'orange_p': m('orange_p', (0.80, 0.24, 0.05), rough=0.6), 'fan': m('fan', (0.74, 0.74, 0.72), rough=0.4),
        'exit_emit': m('exit', (0.15, 0.8, 0.35), emit=2.0), 'tape_y': m('tape_y', (0.80, 0.55, 0.02), rough=0.6),
        'coffee_red': m('coffee_red', (0.46, 0.012, 0.016), rough=0.12), 'gold': m('gold', (0.74, 0.50, 0.13), rough=0.12),
        'blueled': m('blueled', (0.35, 0.45, 1.0), emit=3.0), 'binblue': m('binblue', (0.020, 0.12, 0.42), rough=0.5),
        'radiator': m('radiator', (0.70, 0.70, 0.69), rough=0.45), 'milk': m('milk', (0.76, 0.78, 0.80), rough=0.5),
        'cactus': m('cactus', (0.085, 0.20, 0.07), rough=0.8), 'jar': m('jar', (0.24, 0.20, 0.13), rough=0.25),
        'paper': m('paper', (0.76, 0.75, 0.71), rough=0.8), 'curtain': m('curtain', (0.22, 0.145, 0.080), rough=0.95),
        'soil': m('soil', (0.10, 0.075, 0.05), rough=0.95),
        'clear': bpy.data.materials.get('clear_glass') or mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02, transmission=1.0),
    }
    for i, c in enumerate(((0.70, 0.68, 0.63), (0.30, 0.31, 0.33), (0.50, 0.44, 0.36), (0.13, 0.20, 0.30), (0.36, 0.09, 0.07),
                           (0.10, 0.17, 0.12))):
        T[f'book{i}'] = m(f'book{i}', c, rough=0.75)
    for k, size, rough in (('floor', 1.6, 0.18), ('planks', 2.4, 0.5), ('terrazzo', 0.8, 0.3), ('chevron', 1.2, 0.45),
                           ('reed', 0.6, 0.5), ('ktile', 0.9, 0.25)):
        plaza.TEX_SIZE[f'cin_{k}'] = size
        T['d_' + k] = plaza.detail_mat(f'cin_{k}', rough)
    return T


DET = ['floor', 'planks', 'terrazzo', 'chevron', 'reed', 'ktile']


class Kit:
    """As teach_in.Kit (its helpers take either): plain walls (atlas), detail textures (light map), fixtures and
    furniture (vertex bake), pictures."""

    def __init__(self, T, C):
        self.T, self.C, self.prefix = T, C, 'canteen_in'
        P = [T[k] for k in NAMES]
        self.walls = MB('canteen_in_walls', P, C)
        self.fix = MB('canteen_in_fixtures', P, C)
        self.furn = MB('canteen_in_furniture', P, C)
        self.det = {k: MB(f'canteen_in_{k}', [T['d_' + k]], C) for k in DET}
        self.pics = {}
        self.seats = []

    def pi(self, k):
        return NAMES.index(k)

    def put(self, k):
        return (self.det[k], 0) if k in self.det else (self.walls, NAMES.index(k))

    def pic(self, tex):
        if tex not in self.pics:
            self.pics[tex] = MB(f'canteen_in_pic_{tex}', [sports.panel_mat(tex)], self.C)
        return self.pics[tex]

    def finish(self):
        for mb in self.det.values():
            plaza.detail_uv(mb)
        for mb in [self.walls, self.fix, self.furn, *self.det.values(), *self.pics.values()]:
            mb.finish(recalc=False)


# ------------------------------------------------------------------ repeated pieces: built once, stamped
def template(build):
    """build(mb) draws the piece round the origin; returns (verts, faces) with normals made consistent."""
    mb = MB('_tpl', [], None)
    build(mb)
    bmesh.ops.recalc_face_normals(mb.bm, faces=list(mb.bm.faces))
    mb.bm.verts.index_update()
    t = ([v.co.copy() for v in mb.bm.verts], [([v.index for v in f.verts], f.material_index, f.smooth) for f in mb.bm.faces])
    mb.bm.free()
    return t


def stamp(mb, tpl, loc, ang=0.0, remap=None, scale=1.0):
    M = Matrix.Translation(loc) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Scale(scale, 4)
    vs = [mb.bm.verts.new(M @ v) for v in tpl[0]]
    for idx, mi, sm in tpl[1]:
        f = mb.bm.faces.new([vs[i] for i in idx])
        f.material_index = remap.get(mi, mi) if remap else mi
        f.smooth = sm


def tube(mb, pts, r, mi, seg=6):
    for a, b in zip(pts, pts[1:]):
        mb.cyl(a, b, r, mat=mi, seg=seg)


_T = {}


def tpl(name, fn):
    if name not in _T:
        _T[name] = template(fn)
    return _T[name]


# bent plywood seat: (distance from the table's middle line, height, half width) from the front edge up the back
SEAT = [(.415, .452, .13), (.45, .446, .175), (.53, .438, .195), (.62, .436, .18), (.70, .446, .135), (.745, .475, .115),
        (.768, .53, .125), (.782, .62, .155), (.798, .73, .172), (.815, .83, .170), (.822, .86, .145)]


def _table(mb, dz=0.0):
    """Four-seat canteen table (wx_hall_bar_east): cream top with a dark edge, bent-wood seats on black tubes."""
    I = NAMES.index
    mb.box(-.60, -.30, .735, .60, .30, .757, I('top'))
    mb.box(-.606, -.306, .728, .606, .306, .7345, I('tube'))
    for sx in (-1, 1):
        x = sx * .31
        for sy in (-1, 1):
            # leg: an upside-down hook from the middle out under the seat and down to the floor
            tube(mb, [(x, 0, .335), (x, sy * .40, .335), (x, sy * .53, .315), (x, sy * .615, .25), (x, sy * .655, .14), (x, sy * .665, .0)],
                 .022, I('tube'))
            mb.cyl((x, sy * .56, .30), (x, sy * .56, .43 + dz), .018, mat=I('tube'), seg=6)
            tube(mb, [(x, sy * .03, .335), (x - sx * .04, sy * .10, .52), (x - sx * .03, sy * .20, .728)], .017, I('tube'))
            rows = []
            for y, z, w in SEAT:
                rows.append([Vector((x + k * w, sy * y, z + dz + (0.012 if abs(k) == 1 and z < .47 else 0))) for k in (-1, -.5, .5, 1)])
            up = []
            for i, r in enumerate(rows):                               # sheet's normal, for its thickness
                a, b = rows[max(i - 1, 0)][1], rows[min(i + 1, len(rows) - 1)][1]
                d = (b - a).normalized()
                n = Vector((0, -d.z * sy, abs(d.y)))
                up.append(n.normalized() * .013)
            A = [[mb.bm.verts.new(p) for p in r] for r in rows]
            B = [[mb.bm.verts.new(p - up[i]) for p in r] for i, r in enumerate(rows)]
            for i in range(len(rows) - 1):
                for j in range(3):
                    for S, q in ((A, 1), (B, -1)):
                        f = mb.bm.faces.new([S[i][j], S[i][j + 1], S[i + 1][j + 1], S[i + 1][j]][::q])
                        f.material_index, f.smooth = I('seat'), True
                for j in (0, 3):
                    f = mb.bm.faces.new([A[i][j], A[i + 1][j], B[i + 1][j], B[i][j]])
                    f.material_index = I('seat')
            for i in (0, len(rows) - 1):
                for j in range(3):
                    f = mb.bm.faces.new([A[i][j], A[i][j + 1], B[i][j + 1], B[i][j]])
                    f.material_index = I('seat')
    mb.cyl((-.31, 0, .335), (.31, 0, .335), .02, mat=I('tube'), seg=6)


def table(K, x, y, zb, ang=0.0):
    """ang 0: the two seats on each side stand north and south of the table."""
    stamp(K.furn, tpl('table', _table), (x, y, zb), ang)
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = Matrix.Rotation(ang, 3, 'Z') @ Vector((sx * .31, sy * .58, 0))
            K.seats.append([round(x + p.x, 3), round(y + p.y, 3), round(zb, 3), round(ang + (-sy) * math.pi / 2, 4)])


def _stool(mb):
    """Metal bar stool with a low back (f1_tree_long_table); material 0 is replaced by the stool's colour."""
    I = NAMES.index('blue')
    mb.box(-.155, -.155, .735, .155, .155, .765, I)
    mb.box(-.165, -.165, .70, .165, .165, .737, I)
    feet = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            a, b = Vector((sx * .135, sy * .135, .72)), Vector((sx * .215, sy * .215, .0))
            mb.bar(a, b, .042, .030, I)
            feet[sx, sy] = a.lerp(b, .66)
            mb.box(b.x - .022, b.y - .022, 0, b.x + .022, b.y + .022, .012, NAMES.index('blk'))
    for a, b in (((-1, -1), (1, -1)), ((-1, 1), (1, 1)), ((-1, -1), (-1, 1)), ((1, -1), (1, 1))):
        mb.bar(feet[a], feet[b], .022, .022, I)
    tube(mb, [(-.15, .15, .75), (-.17, .19, .90), (-.13, .215, .99), (.13, .215, .99), (.17, .19, .90), (.15, .15, .75)], .012, I)
    mb.box(-.055, .180, .765, .055, .192, .985, I)


def stool(K, x, y, zb, ang, col):
    b = NAMES.index('blue')
    stamp(K.furn, tpl('stool', _stool), (x, y, zb), ang + rng.uniform(-.12, .12), {b: NAMES.index(col)})


# ------------------------------------------------------------------ pictures
def sign(K, key, axis, c, side, tc, zc, w, h=None):
    """A cell of the sign atlas on a wall plane (teach_in.pic's rules); h from the picture's shape if left out."""
    tex, u0, v0, u1, v1 = UV[key]
    size = {'cin_signs': (2560, 2048), 'cin_lit': (1536, 1024)}[tex]
    h = h or w * (v1 - v0) * size[1] / ((u1 - u0) * size[0])
    tl = tc + side * w / 2 if axis == 'x' else tc - side * w / 2
    tr = 2 * tc - tl
    uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    if tex == 'cin_lit':
        TI.screen_quad(K, 'led_canteen', 'cin_lit', 2.2, axis, c, side, tc, w / 2, zc - h / 2, zc + h / 2, uvs)
    else:
        TI._pic_quad(K, tex, axis, c, [(tl, zc - h / 2), (tr, zc - h / 2), (tr, zc + h / 2), (tl, zc + h / 2)], side, uvs)
    return h


def framed(K, key, axis, c, side, tc, zc, w, frame='silver'):
    """Picture in a slim metal frame standing 2 cm off the wall."""
    h = sign(K, key, axis, c + side * .026, side, tc, zc, w)
    a, b = sorted((c, c + side * .022))
    e = .022
    if axis == 'x':
        K.fix.box(tc - w / 2 - e, a, zc - h / 2 - e, tc + w / 2 + e, b, zc + h / 2 + e, K.pi(frame))
    else:
        K.fix.box(a, tc - w / 2 - e, zc - h / 2 - e, b, tc + w / 2 + e, zc + h / 2 + e, K.pi(frame))
    return h


def chalk(K, i, axis, c, side, t0, t1, z0, z1):
    """Chalk picture i filling a panel (the picture is cropped to the panel's shape)."""
    col, row = i % 3, i // 3
    u0, v0 = col / 3, 1 - (row + 1) / 3
    W, H = abs(t1 - t0), z1 - z0
    r = (W / H) / (4 / 3)
    fu, fv = (1, 1 / r) if r > 1 else (r, 1)
    du, dv = (1 - fu) / 6 + .002, (1 - fv) / 6 + .002
    tc = (t0 + t1) / 2
    tl = tc + side * W / 2 if axis == 'x' else tc - side * W / 2
    tr = 2 * tc - tl
    TI._pic_quad(K, 'cin_chalk', axis, c, [(tl, z0), (tr, z0), (tr, z1), (tl, z1)], side,
                 [(u0 + du, v0 + dv), (u0 + 1 / 3 - du, v0 + dv), (u0 + 1 / 3 - du, v0 + 1 / 3 - dv), (u0 + du, v0 + 1 / 3 - dv)])


def shelf_dressing(K, axis, c, t0, t1, z, h):
    """Books, jars and pots standing on a shelf (c: depth centre line)."""
    def B(p0, p1, q0, q1, za, zb, k):
        (K.fix.box(p0, c + q0, za, p1, c + q1, zb, K.pi(k)) if axis == 'x' else K.fix.box(c + q0, p0, za, c + q1, p1, zb, K.pi(k)))
    t = t0 + .03
    kind = rng.random()
    while t < t1 - .06:
        if kind < .7:
            w = rng.uniform(.018, .045)
            B(t, t + w, -.09, .07, z, z + h * rng.uniform(.62, .92), f'book{rng.choice((0, 0, 0, 1, 2, 3, 4, 5))}')
            t += w + .002
            if rng.random() < .08:
                t += rng.uniform(.05, .16)
        else:
            p = (t + .05, c, z) if axis == 'x' else (c, t + .05, z)
            K.fix.cyl(p, (p[0], p[1], z + h * .62), .042, mat=K.pi(rng.choice(('jar', 'jar', 'book2', 'book1'))), seg=10)
            K.fix.cyl((p[0], p[1], z + h * .62), (p[0], p[1], z + h * .72), .03, mat=K.pi('shelfwood'), seg=8)
            t += .13


def plant(K, x, y, z, r, col='pot', leaves=26, leaf='green'):
    """A pot with a bush of small leaves."""
    fx = K.fix
    fx.cyl((x, y, z), (x, y, z + r * .9), r * .5, mat=K.pi(col), seg=12, r2=r * .68)
    for _ in range(leaves):
        a, e = rng.uniform(0, 6.283), rng.uniform(.25, 1.45)
        L = r * rng.uniform(.8, 1.35)
        d = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
        p = Vector((x, y, z + r * .88)) + d * L * .45
        q = p + d * L * .62 + Vector((0, 0, -.12 * L))
        s = Vector((-d.y, d.x, 0)).normalized() * L * .17
        mid = (p + q) / 2 + Vector((0, 0, L * .07))
        leaf4(fx, p, mid - s, q, mid + s, K.pi(leaf))


def leaf4(mb, a, b, c, d, mi):
    """Two-sided leaf (the web draws front faces only); the sheets 3 mm apart, or they shade each other black."""
    a, b, c, d = (Vector(p) for p in (a, b, c, d))
    n = (c - a).cross(d - b).normalized() * .0015
    for q in ([p + n for p in (a, b, c, d)], [p - n for p in (d, c, b, a)]):
        f = mb.bm.faces.new([mb.bm.verts.new(p) for p in q])
        f.material_index = mi


# ------------------------------------------------------------------ the building's shell
def columns(K, k, cols, ztop, dado):
    zb = zf(k)
    h = CW / 2
    for x, y in cols:
        for axis, c, side, a, b in (('x', y - h, -1, x - h, x + h), ('x', y + h, 1, x - h, x + h),
                                    ('y', x - h, -1, y - h, y + h), ('y', x + h, 1, y - h, y + h)):
            wall_face(K, axis, c, side, a, b, zb, ztop, [], dado, zb)
        if len(dado) > 2:                                          # a thin line over the dado
            K.fix.box(x - h - .006, y - h - .006, zb + dado[0][1] - .025, x + h + .006, y + h + .006, zb + dado[0][1] + .012, K.pi(dado[1][2]))


def beams(K, xs, ys, x0, x1, y0, y1, zc, hole=None):
    """Down-stand beams along the column lines; hole (x0, x1, y0, y1): the stair well, kept clear."""
    b, d = .18, .42
    for x in xs:
        segs = [(y0, y1)]
        if hole and hole[0] - b < x < hole[1] + b:
            segs = [(hole[3], y1)]
        for a, c in segs:
            K.walls.box(x - b, a, zc - d, x + b, c, zc + .02, K.pi('ceil'))
    for y in ys:
        segs = [(x0, x1)]
        if hole and hole[2] < y < hole[3]:
            segs = [(x0, hole[0]), (hole[1], x1)]
        for a, c in segs:
            K.walls.box(a, y - b, zc - d + .03, c, y + b, zc + .02, K.pi('ceil'))


def panel_lamp(K, x, y, zc, power, L=1.2, W=.3, along='x'):
    """LED panel under the ceiling (wx_*: long white panels) with its light."""
    a, b = (L / 2, W / 2) if along == 'x' else (W / 2, L / 2)
    K.fix.box(x - a - .02, y - b - .02, zc - .05, x + a + .02, y + b + .02, zc, K.pi('lamp_body'))
    rect_h(K.fix, x - a, y - b, x + a, y + b, zc - .052, False, K.pi('lamp'))
    TI.area_light(K.C, 'canteen_in', (x, y, zc - .06), 2 * a, 2 * b, power)


def pendant(K, x, y, zc, zl):
    """Dome pendant lamp, white outside, warm light (f1_checkout)."""
    fx = K.fix
    fx.cyl((x, y, zl + .16), (x, y, zc), .004, mat=K.pi('black'), seg=5)
    N = 20
    # shared vertices (even light in the vertex bake); the inside 8 mm in, or the two sheets shade each other
    for pr, m, q in (([(.20, 0), (.19, .05), (.15, .10), (.08, .14), (.03, .16)], 'fan', 1),
                     ([(.192, 0), (.182, .046), (.143, .093), (.075, .131), (.0, .145)], 'cream', -1)):
        R = [[fx.bm.verts.new((x + r * math.cos(2 * math.pi * i / N), y + r * math.sin(2 * math.pi * i / N), zl + z)) for i in range(N)]
             for r, z in pr if r > 0]
        for a, b in zip(R, R[1:]):
            for i in range(N):
                f = fx.bm.faces.new([a[i], a[(i + 1) % N], b[(i + 1) % N], b[i]][::q])
                f.material_index, f.smooth = K.pi(m), True
        if pr[-1][0] == 0:
            f = fx.bm.faces.new(R[-1][::q])
            f.material_index = K.pi(m)
    fx.sphere((x, y, zl + .06), .055, mat=K.pi('glow'), seg=10)
    TI.area_light(K.C, 'canteen_in', (x, y, zl + .03), .06, .06, 14, point=True)


def ceiling_fan(K, x, y, zc):
    fx = K.fix
    fx.cyl((x, y, zc - .34), (x, y, zc), .012, mat=K.pi('fan'), seg=8)
    fx.cyl((x, y, zc - .43), (x, y, zc - .33), .10, mat=K.pi('fan'), seg=16)
    a0 = rng.uniform(0, 2)
    for i in range(3):
        lbox(fx, Vector((x, y, zc - .385)), a0 + i * 2.0944, (.10, -.055, -.004), (.62, .055, .004), K.pi('fan'))


def wall_fan(K, x, y, z, nx, ny):
    """Round wall fan in a wire cage on a column (wx_window_fans); (nx, ny): the way it blows."""
    fx = K.fix
    n = Vector((nx, ny, -.18)).normalized()
    p = Vector((x, y, z))
    c = p + Vector((nx, ny, 0)) * .30
    fx.box(x - .06, y - .06, z - .14, x + .06, y + .06, z + .10, K.pi('fan'))
    fx.cyl(p, c, .02, mat=K.pi('fan'), seg=8)
    fx.cyl(c - n * .10, c + n * .02, .065, mat=K.pi('fan'), seg=12)
    s = Vector((-n.y, n.x, 0)).normalized()
    u = n.cross(s)
    for off, r in ((.0, .21), (.05, .20), (.09, .12)):
        pts = [c + n * off + (s * math.cos(t) + u * math.sin(t)) * r for t in [2 * math.pi * i / 16 for i in range(17)]]
        tube(fx, pts, .005, K.pi('fan'), 4)
    for i in range(12):
        t = 2 * math.pi * i / 12
        d = s * math.cos(t) + u * math.sin(t)
        tube(fx, [c + n * .0 + d * .21, c + n * .05 + d * .20, c + n * .095 + d * .06], .0025, K.pi('fan'), 3)
    for i in range(3):
        t = 2.0944 * i
        d, e = s * math.cos(t) + u * math.sin(t), s * math.cos(t + .9) + u * math.sin(t + .9)
        leaf4(fx, c + n * .03, c + n * .02 + d * .17, c + n * .045 + (d + e).normalized() * .18, c + n * .04 + e * .10, K.pi('milk'))


def window_dressing(K, x0, x1, z0, z1, curtain=False):
    """Inside a window of the south front: sill, reveal (canteen._opening has it), radiator below, curtains."""
    fx = K.fix
    fx.box(x0 - .05, YSI - .10, z0 - .035, x1 + .05, YS - .19, z0, K.pi('dado2'))
    n = int((x1 - x0 - .8) / .07)
    zr = z0 - .75
    for i in range(n):
        x = (x0 + x1) / 2 + (i - n / 2) * .07
        fx.box(x, YSI - .11, zr, x + .055, YSI - .03, zr + .60, K.pi('radiator'))
    if curtain:
        for a, b in ((x0 - .12, x0 + .32), (x1 - .32, x1 + .12)):
            m = 9
            for i in range(m):
                xa = a + (b - a) * i / m
                fx.cyl((xa + .02, YSI - .10, z0 - .35), (xa + .02, YSI - .10, z1 + .22), .03, mat=K.pi('curtain'), seg=6)
        fx.cyl((x0 - .3, YSI - .10, z1 + .24), (x1 + .3, YSI - .10, z1 + .24), .014, mat=K.pi('inox'), seg=6)


DADO1 = [(0.0, 0.95, 'dado1'), (0.95, 0.98, 'strip1'), (0.98, 99, 'white')]
DADO2 = [(0.0, 0.95, 'dado2'), (0.95, 0.951, 'dado2'), (0.951, 99, 'white')]


def hall(K, k):
    """1F / 2F: floor, ceiling, walls, columns, beams, windows."""
    zb, zc = zf(k), zf(k + 1) - SLAB
    dado = DADO1 if k == 0 else DADO2
    well = (SX[3] - .10, SX[0] + .10, YN, SY1)
    fl = K.det['floor']
    KE = -151.6
    if k == 0:
        rect_h(fl, KX, YN, XW, YSI, zb, True)
    else:                                                       # the stair well stays open
        for x0, y0, x1, y1 in ((KX, YN, well[0], YSI), (well[1], YN, XW, YSI), (well[0], SY1, well[1], YSI)):
            rect_h(fl, x0, y0, x1, y1, zb, True)
    for x0, y0, x1, y1 in ((KX, YN, well[0], YSI), (well[1], YN, XW, YSI), (well[0], SY1, well[1], YSI)):
        rect_h(K.walls, x0, y0, x1, y1, zc, False, K.pi('ceil'))
    holes = [(XJ - s1, XJ - s0, zb + CT.WIN_Z[0], zb + CT.WIN_Z[1]) for f, s0, s1 in CT.WINS if f == k]
    for h in holes:
        if h[1] > KX:
            window_dressing(K, *h, curtain=(k == 0))
    if k == 0:                                                  # the entrance: two door groups
        for s0, s1 in CT.ENTR:
            a, b, h = XJ - s1, XJ - s0, CT.ENTR_H
            holes.append((a, b, zb - .01, zb + h))
            rect_h(fl, a, YSI, b, YS - .16, zb, True)
            TI.exit_sign(K, (a + b) / 2, YSI - .25, zb + h + .62, along='y')
            K.fix.box(a + .5, YSI - 1.5, zb, b - .5, YSI - .25, zb + .012, K.pi('book1'))      # door mat
    wall_face(K, 'x', YSI, -1, KX, XW, zb, zc, holes, dado, zb)
    wall_face(K, 'y', XW, -1, YN, YSI, zb, zc, [], dado, zb)
    wall_face(K, 'x', YN, 1, SX[0] + .20, XW, zb, zc, [], dado, zb)
    wall_face(K, 'x', YN, 1, KX, SX[3] - .20, zb, zc, [], dado, zb)
    columns(K, k, [(x, y) for x in COLX for y in COLY], zc, dado)
    beams(K, (*COLX, -152.3), (*COLY,), KX, XW, YN, YSI, zc, well)
    for i, x in enumerate((-127.9, -132.6, -136.4, -140.0, -143.6, -148.4)):
        for j, y in enumerate((61.6, 64.7, 69.0, 71.9, 76.6, 79.8)):
            if well[0] - .7 < x < well[1] + .7 and y < SY1 + .3:
                continue
            panel_lamp(K, x, y, zc, 26, along='x')
    for x, y in ((-134.4, 63.0), (-134.4, 70.3), (-141.7, 70.3), (-148.6, 70.3), (-148.6, 63.0), (-141.7 if k else -134.4, 78.2), (-148.6, 78.2), (-128.3, 78.2)):
        ceiling_fan(K, x, y, zc)
    for x, y in ((-137.4, 68.3), (-134.4 if k else -141.5, 79.9), (-146.6, 72.6)):
        TI.exit_sign(K, x, y, zc, along='y')


# ------------------------------------------------------------------ stairs
def flight(K, x0, x1, y0, y1, z0):
    """12 risers from (y0, z0) to y1: red risers (the photo's slogans on them are not legible: plain), dark treads."""
    d = 1 if y1 > y0 else -1
    W = K.walls
    xa, xb = min(x0, x1), max(x0, x1)
    for i in range(NR):
        ya, yb = y0 + d * i * TREAD, y0 + d * (i + 1) * TREAD
        za, zt = z0 + i * RISE, z0 + (i + 1) * RISE
        n = Vector((0, -d, 0))
        TI.face_n(W, [(xa, ya, za), (xb, ya, za), (xb, ya, zt), (xa, ya, zt)], n, K.pi('riser'))
        if i < NR - 1:
            rect_h(W, xa, min(ya, yb), xb, max(ya, yb), zt, True, K.pi('tread'))
            # (nosing strip: in the walls, not the fixtures: the web lets nobody step onto fixtures)
            W.box(xa + .01, min(ya, ya + d * .045), zt - .002, xb - .01, max(ya, ya + d * .045), zt + .004, K.pi('strip1'))
    ye = y0 + d * (NR - 1) * TREAD
    lo, hi = z0 - .16, z0 + NR * RISE - .30
    n = Vector((0, d * (hi - lo), -abs(ye - y0))).normalized()                     # sloping soffit
    TI.face_n(W, [(xa, y0, lo), (xb, y0, lo), (xb, ye, hi), (xa, ye, hi)], n, K.pi('white'))
    TI.face_n(W, [(xa, y0, lo), (xb, y0, lo), (xb, y0, z0), (xa, y0, z0)], Vector((0, -d, 0)), K.pi('riser'))
    TI.face_n(W, [(xa, ye, hi), (xb, ye, hi), (xb, ye, hi + .30), (xa, ye, hi + .30)], Vector((0, d, 0)), K.pi('white'))
    for x, nx in ((xa, -1), (xb, 1)):                                              # maroon stringers
        for i in range(NR - 1):
            ya, yb = y0 + d * i * TREAD, y0 + d * (i + 1) * TREAD
            f = lambda y: lo + (hi - lo) * abs(y - y0) / abs(ye - y0)               # noqa: E731
            zt = z0 + (i + 1) * RISE
            TI.face_n(W, [(x, ya, f(ya)), (x, yb, f(yb)), (x, yb, zt), (x, ya, zt)], Vector((nx, 0, 0)), K.pi('riser'))


def stair_rail(K, x, y0, y1, z0):
    """White steel balusters, a round handrail (f1_coffee_stairs)."""
    d = 1 if y1 > y0 else -1
    fx, m = K.fix, K.pi('steelrail')
    ye, ze = y0 + d * (NR - 1) * TREAD, z0 + NR * RISE
    fx.cyl((x, y0, z0 + RISE + .92), (x, ye, ze + .92), .024, mat=m, seg=10)
    fx.cyl((x, y0, z0 + RISE + .10), (x, ye, ze + .10), .012, mat=m, seg=6)
    for y, z in ((y0, z0), (ye, ze)):
        fx.cyl((x, y, z), (x, y, z + (1.02 if y == ye else 1.10)), .022, mat=m, seg=10)
    for i in range((NR - 1) * 2):
        y = y0 + d * (i + .5) * TREAD / 2
        s = z0 + RISE + (ze - z0 - RISE) * abs(y - y0) / abs(ye - y0)
        fx.cyl((x, y, s - .10), (x, y, s + .92), .009, mat=m, seg=6)


def stairs(K):
    xm = (SX[1] + SX[2]) / 2
    for k in (0, 1):
        z = zf(k)
        flight(K, SX[0] + .10, SX[1], SY1, SY0, z)
        flight(K, SX[2], SX[3] - .10, SY0, SY1, z + FH / 2)
        stair_rail(K, SX[1] - .04, SY1, SY0, z)
        stair_rail(K, SX[2] + .04, SY0, SY1, z + FH / 2)
        zl = z + FH / 2
        rect_h(K.walls, SX[3] - .10, YN, SX[0] + .10, SY0, zl, True, K.pi('tread'))
        rect_h(K.walls, SX[3] - .10, YN, SX[0] + .10, SY0, zl - .16, False, K.pi('white'))
        for x0, x1, k_ in ((SX[1], SX[2], 'riser'),):
            TI.face_n(K.walls, [(x0, SY0, zl - .16), (x1, SY0, zl - .16), (x1, SY0, zl), (x0, SY0, zl)], Vector((0, 1, 0)), K.pi(k_))
        K.fix.cyl((SX[1] - .04, SY0 - .03, zl + .98), (SX[2] + .04, SY0 - .03, zl + .98), .024, mat=K.pi('steelrail'), seg=10)
        TI.area_light(K.C, 'canteen_in', ((SX[0] + SX[3]) / 2, YN + .9, z + FH + 1.3), .8, .4, 22)
    # the well's side walls, all floors, both faces; the landing's north wall
    z0, z1 = zf(0), zf(3) - SLAB
    for xa, side_in in ((SX[0] + .10, -1), (SX[3] - .10, 1)):
        xo = xa - side_in * .10
        wall_face(K, 'y', xa, side_in, YN, SY1, z0, z1, [], [(0, 99, 'white')], z0)
        for k in range(3):
            wall_face(K, 'y', xo, -side_in, YN, SY1, zf(k), zf(k + 1) - SLAB, [], DADO1 if k == 0 else DADO2, zf(k))
        for k in range(3):
            a, b = sorted((xa, xo))
            wall_face(K, 'x', SY1, 1, a, b, zf(k), zf(k + 1) - SLAB, [], [(0, 99, 'white')], zf(k))
    wall_face(K, 'x', YN, 1, SX[3] - .10, SX[0] + .10, z0, z1, [], [(0, 99, 'white')], z0)
    for k in (1, 2):                                                               # floor edges at the well
        for x0, x1 in ((SX[3] - .10, SX[0] + .10),):
            wall_face(K, 'x', SY1, -1, x0, x1, zf(k) - SLAB - .001, zf(k), [], [(0, 99, 'riser')], zf(k) - SLAB)
    # 1F: the store under the second flight, notice boards on its front beside the stairs (f1_coffee_stairs)
    a, b = SX[3] - .10, SX[2]
    wall_face(K, 'x', SY1, 1, a, b, zf(0), zf(1) - SLAB, [], DADO1, zf(0))
    wall_face(K, 'y', b, 1, SY0, SY1, zf(0), zf(0) + FH / 2 + .2, [], [(0, 99, 'white')], zf(0))
    framed(K, 'bluenotice', 'x', SY1, 1, -142.15, zf(0) + 1.75, .95, 'silver')
    framed(K, 'p_wenming', 'x', SY1, 1, -143.10, zf(0) + 1.78, .56, 'black')
    TI.exit_sign(K, (SX[0] + SX[1]) / 2, SY1 + .15, zf(1) - SLAB, along='y')
    # 3F: rail along the open well
    z = zf(2)
    fx, m = K.fix, K.pi('steelrail')
    x0, x1 = SX[1] - .10, SX[0] + .10
    for zz, r in ((1.05, .024), (.10, .012)):
        fx.cyl((x0, SY1 + .05, z + zz), (x1, SY1 + .05, z + zz), r, mat=m, seg=8)
    n = 14
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        fx.cyl((x, SY1 + .05, z), (x, SY1 + .05, z + 1.05), .02 if i in (0, n) else .009, mat=m, seg=6)


# ------------------------------------------------------------------ serving counters (east)
def serving(K, k, xf, y0, y1, xk, lits):
    """The long serving counter (f1_serving_counter): reeded front with a warm light line, red band, white top, steel
    trays, overhead black frame with chalk pictures and light-box signs, tiled kitchen behind."""
    zb, zc = zf(k), zf(k + 1) - SLAB
    fx, D = K.fix, K.det
    L = y1 - y0
    wall_face(K, 'y', xf, 1, y0, y1, zb + .10, zb + .84, [], [(0, 99, 'reed')], zb)
    hbox(K.walls, xf - .10, y0, zb, xf - .05, y1, zb + .10, K.pi('black'))
    fx.box(xf - .045, y0 + .02, zb + .085, xf - .02, y1 - .02, zb + .098, K.pi('glow'))
    n = max(1, round(L / 2.4))                                    # red band: the picture repeats every 2.4 m
    for i in range(n):
        a, b = y0 + L * i / n, y0 + L * (i + 1) / n
        TI._pic_quad(K, 'cin_band', 'y', xf + .012, [(b, zb + .84), (a, zb + .84), (a, zb + .955), (b, zb + .955)][::1], 1)
    hbox(K.walls, xf, y0, zb + .955, xf + .012, y1, zb + .96, K.pi('cream'))
    hbox(K.walls, xf - .34, y0, zb + .955, xf + .03, y1, zb + .995, K.pi('cream'))
    hbox(K.walls, xf - .34, y0, zb + .84, xf - .001, y1, zb + .953, K.pi('cream'))
    hbox(fx, xf - 1.05, y0, zb + .10, xf - .345, y1, zb + .88, K.pi('inox'))
    m = int((L - .4) / .62)
    for i in range(m):                                             # steam pans with food
        y = y0 + .2 + (L - .4) * (i + .5) / m
        hbox(fx, xf - .98, y - .28, zb + .88, xf - .42, y + .28, zb + .915, K.pi('silver'))
        if rng.random() < .8:
            c = rng.choice(('cake1', 'cake2', 'green', 'red', 'orange_p', 'cream'))
            hbox(fx, xf - .93, y - .23, zb + .915, xf - .47, y + .23, zb + .925, K.pi(c))
            for _ in range(9):
                p = Vector((xf - .70 + rng.uniform(-.19, .19), y + rng.uniform(-.19, .19), zb + .925))
                fx.sphere(p, rng.uniform(.025, .05), mat=K.pi(rng.choice((c, c, 'cake1', 'green'))), seg=6, scale=(1, 1, .6))
        else:
            hbox(fx, xf - .93, y - .23, zb + .915, xf - .47, y + .23, zb + .917, K.pi('radiator'))
    hbox(fx, xf - .72, y0 + .05, zb + 1.36, xf - .42, y1 - .05, zb + 1.375, K.pi('clear'))     # glass shelf on steel posts
    for i in range(int(L / 1.6) + 1):
        y = y0 + .06 + (L - .12) * i / int(L / 1.6)
        fx.cyl((xf - .57, y, zb + .88), (xf - .57, y, zb + 1.36), .012, mat=K.pi('inox'), seg=8)
    # overhead frame
    z0, z1, z2 = zb + 2.22, zb + 2.60, zb + 3.26
    xa, xb = xf - .42, xf - .06
    pitch = 1.55
    c = max(2, round(L / pitch))
    for z in (z0, z1, z2):
        for x in (xa, xb):
            fx.box(x - .025, y0, z - .025, x + .025, y1, z + .025, K.pi('black'))
    fx.box(xa + .025, y0, z0 - .035, xb - .025, y1, z0 - .026, K.pi('shelfwood'))
    fx.box(xb - .05, y0 + .05, z0 - .05, xb - .035, y1 - .05, z0 - .036, K.pi('glow'))
    TI.area_light(K.C, 'canteen_in', ((xa + xb) / 2 + .1, (y0 + y1) / 2, z0 - .06), .10, L - .4, 7 * L)
    li = 0
    for i in range(c):
        a, b = y0 + L * i / c, y0 + L * (i + 1) / c
        m_ = b - .36                                               # picture, then a narrow open cell with a shelf
        for y in (a, m_, b):
            for x in (xa, xb):
                fx.box(x - .02, y - .02, z0, x + .02, y + .02, z2, K.pi('black'))
        for y in (a, m_, b):
            fx.box(xa, y - .012, z1, xb, y + .012, z2, K.pi('black'))
        fx.box(xb - .03, a + .02, z1 + .025, xb - .012, m_ - .02, z2 - .025, K.pi('blk'))
        chalk(K, (i * 5 + k * 2) % 6, 'y', xb - .008, 1, a + .03, m_ - .03, z1 + .03, z2 - .03)
        zs = z1 + .33
        fx.box(xa + .02, m_ + .02, zs, xb - .02, b - .02, zs + .018, K.pi('shelfwood'))
        fx.box(xa + .02, m_ + .02, z1 + .025, xb - .02, b - .02, z1 + .04, K.pi('shelfwood'))
        q = rng.random()
        if q < .5:
            plant(K, xb - .16, (m_ + b) / 2, z1 + .04, .085, rng.choice(('lime', 'pot', 'red')), 16)
        else:
            shelf_dressing(K, 'y', xb - .15, m_ + .02, b - .02, z1 + .04, .27)
        if i % 3 == 1 and li < len(lits):                         # light-box sign in the lower row
            fx.box(xb - .035, a + .02, z0 + .025, xb - .012, m_ - .02, z1 - .025, K.pi('blk'))
            sign(K, f'lit{lits[li]}', 'y', xb - .006, 1, (a + m_) / 2, (z0 + z1) / 2, min(1.12, m_ - a - .05))
            li += 1
        elif i % 3 == 2:
            plant(K, xb - .16, a + .5, z0 + .025, .09, rng.choice(('red', 'yellow', 'pot')), 18)
    for i in range(c + 1):                                         # hung from the ceiling
        y = y0 + L * i / c
        if i % 2 == 0:
            fx.box((xa + xb) / 2 - .02, y - .02, z2, (xa + xb) / 2 + .02, y + .02, zc, K.pi('black'))
    for i in range(c):                                             # orange price sheets on strings
        if i % 2 == 0:
            y = y0 + L * (i + .55) / c
            sign(K, 'price', 'y', xa - .02, 1, y, z0 - .24, .56, .34)
            sign(K, 'price', 'y', xa - .024, -1, y, z0 - .24, .56, .34)
    # wooden posts at both ends (f1_eating_wall_sign)
    for y in (y0 - .09, y1 + .09):
        hbox(K.walls, xf - .45, y - .09, zb, xf + .04, y + .09, zc, K.pi('postwood'))
    # kitchen: tiled walls, window, door, steel cabinets, fridge
    T = [(0, 99, 'ktile')]
    ya, yb = y0 - .18, y1 + .18
    wall_face(K, 'y', xk + .02, 1, ya, yb, zb, zc, [], T, zb)
    for y, s in ((ya, 1), (yb, -1)):
        wall_face(K, 'x', y, s, xk + .02, xf - .45, zb, zc, [], T, zb)
        wall_face(K, 'x', y - s * .12, -s, xk + .02, xf - .45, zb, zc, [], DADO1 if k == 0 else DADO2, zb)
    y = y0 + L * .30
    fx.box(xk + .02, y - .95, zb + 1.0, xk + .07, y + .95, zb + 2.1, K.pi('silver'))
    fx.box(xk + .07, y - .88, zb + 1.07, xk + .075, y + .88, zb + 2.03, K.pi('darkglass'))
    y = y0 + L * .52
    fx.box(xk + .02, y - .52, zb, xk + .08, y + .52, zb + 2.15, K.pi('postwood'))
    fx.box(xk + .08, y - .45, zb + .02, xk + .09, y + .45, zb + 2.08, K.pi('silver'))
    fx.box(xk + .09, y - .15, zb + 1.1, xk + .095, y + .15, zb + 1.9, K.pi('darkglass'))
    y = y0 + L * .66
    fx.box(xk + .05, y - .33, zb, xk + .70, y + .33, zb + 1.95, K.pi('red'))
    sign(K, 'fridge', 'y', xk + .706, 1, y, zb + 1.02, .62, 1.75)
    for q in (.10, .80, .92):
        y = y0 + L * q
        w = min(.8, L * .06)
        fx.box(xk + .05, y - w, zb + .1, xk + .72, y + w, zb + .88, K.pi('inox'))
        for i in range(3):
            fx.cyl((xk + .38, y - w * .7 + i * w * .7, zb + .88), (xk + .38, y - w * .7 + i * w * .7, zb + 1.12), .14, mat=K.pi('silver'), seg=14)
    for i in range(max(1, round(L / 5))):
        panel_lamp(K, (xk + xf) / 2 - .4, y0 + L * (i + .5) / max(1, round(L / 5)), zc, 22, along='y')
    for i in range(int(L / 2.2)):                                  # black track spots in front of the counter
        y = y0 + 1.1 + i * 2.2
        fx.cyl((xf + .9, y, zc - .22), (xf + .78, y, zc - .06), .035, mat=K.pi('blk'), seg=10)
    fx.box(xf + .86, y0 + .5, zc - .05, xf + .90, y1 - .5, zc - .02, K.pi('blk'))


def belts(K, zb, pts):
    """Steel posts with red belts (queue in front of the counter, f1_tree_long_table)."""
    fx = K.fix
    for x, y in pts:
        fx.cyl((x, y, zb), (x, y, zb + .02), .15, mat=K.pi('inox'), seg=16)
        fx.cyl((x, y, zb + .02), (x, y, zb + .95), .028, mat=K.pi('inox'), seg=10)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        fx.bar(Vector((x0, y0, zb + .88)), Vector((x1, y1, zb + .88)), .004, .048, K.pi('red'))


# ------------------------------------------------------------------ checkout consoles
def checkout(K, x, y, zb, face):
    """结算区 (f1_checkout): dark console on castors, stainless top with the tray field, a tall curved arch with a lamp,
    touch screen, orange sign on the end, logo and a red light line on the long side. face: +1 = the logo side is
    south (+y), -1 = north."""
    fx = K.fix
    f = face
    L, W = 1.25, .62

    def B(a0, a1, b0, b1, z0, z1, k):
        fx.box(x + a0, y + min(f * b0, f * b1), zb + z0, x + a1, y + max(f * b0, f * b1), zb + z1, K.pi(k))
    B(-L / 2, L / 2, -W / 2, W / 2, .13, .56, 'console')
    B(-L / 2 + .03, L / 2 - .03, -W / 2 + .03, W / 2 - .03, .56, .575, 'redline')
    B(-L / 2, L / 2, -W / 2, W / 2, .575, .80, 'console')
    B(-L / 2 - .02, L / 2 + .02, -W / 2 - .02, W / 2 + .02, .80, .875, 'silver')
    B(-L / 2 + .06, L / 2 - .22, -W / 2 + .05, W / 2 - .05, .875, .880, 'console')
    for a in (-1, 1):
        for b in (-1, 1):
            c = Vector((x + a * (L / 2 - .1), y + b * (W / 2 - .09), zb + .05))
            fx.cyl(c - Vector((.02, 0, 0)), c + Vector((.02, 0, 0)), .05, mat=K.pi('blk'), seg=12)
            fx.cyl(c, c + Vector((0, 0, .09)), .015, mat=K.pi('inox'), seg=6)
    # arch: rises at the east end, bends west over the tray
    r, zs, xc = .34, 1.80, x - L / 2 + .10
    pts = [(xc, .87), (xc, zs)] + [(xc + r - r * math.cos(t), zs + r * math.sin(t)) for t in [math.pi / 2 * i / 7 for i in range(1, 8)]] + \
        [(xc + r + .34, zs + r)]
    hw, th = .19, .035
    for (xa, za), (xb, zb_) in zip(pts, pts[1:]):
        a, b = Vector((xa, y, zb + za)), Vector((xb, y, zb + zb_))
        d = (b - a).normalized()
        fx.bar(a - d * .01, b + d * .01, 2 * hw, 2 * th, K.pi('console'))
    xl = xc + r + .14
    fx.box(xl - .15, y - .13, zb + zs + r - th - .012, xl + .15, y + .13, zb + zs + r - th - .001, K.pi('lamp'))
    TI.area_light(K.C, 'canteen_in', (xl, y, zb + zs + r - th - .03), .3, .26, 9)
    # touch screen on a tilted stand at the other end
    c = Vector((x + L / 2 - .12, y, zb + 1.0))
    M = Matrix.Translation(c) @ Matrix.Rotation(.45, 4, 'Y')
    fx.boxm(M @ Matrix.Diagonal((.26, .36, .03, 1)), K.pi('blk'))
    fx.boxm(M @ Matrix.Translation((0, 0, .016)) @ Matrix.Diagonal((.21, .30, .004, 1)), K.pi('darkglass'))
    fx.cyl((c.x, y, zb + .87), (c.x, y, zb + 1.0), .025, mat=K.pi('blk'), seg=8)
    sign(K, 'checkout', 'y', x + L / 2 + .008, 1, y, zb + .36, .48)
    sign(K, 'brand', 'x', y + f * (W / 2 + .006), f, x + .12, zb + .36, .82)
    sign(K, 'brand', 'x', y - f * (W / 2 + .006), -f, x + .12, zb + .36, .82)


def tape(K, pts, zb):
    """Yellow and black floor tape."""
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        a, b = Vector((x0, y0, zb + .003)), Vector((x1, y1, zb + .003))
        n = int((b - a).length / .16)
        for i in range(n):
            p, q = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            K.fix.bar(p, q, .06, .004, K.pi('tape_y' if i % 2 else 'blk'))


# ------------------------------------------------------------------ 1F: the bakery bar
BX0, BX1, BY0, BY1 = -145.15, -138.6, 73.95, 77.75       # its outline (east, west, north, south): ahead of the doors


def frame_run(K, axis, c, t0, t1, z0, z1, depth, side, cells, zc, hang):
    """Hanging black steel shelf frame: cells = 'b' shelf with books, integers = chalk picture, 'n' blank board, 'o' open."""
    fx = K.fix
    n = len(cells)

    def B(p0, p1, q0, q1, za, zb, k):
        a, b = sorted((c + side * q0, c + side * q1))
        (fx.box(p0, a, za, p1, b, zb, K.pi(k)) if axis == 'x' else fx.box(a, p0, za, b, p1, zb, K.pi(k)))
    e = .022
    for q in (0, -depth):
        for z in (z0, z1):
            B(t0, t1, q - e, q + e, z - e, z + e, 'black')
    B(t0, t1, -depth + e, -e, z0 - e, z0 - e + .008, 'shelfwood')
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        for q in (0, -depth):
            B(t - e, t + e, q - e, q + e, z0, z1, 'black')
        for z in (z0, z1):
            B(t - e, t + e, -depth, 0, z - e, z + e, 'black')
    for i, cell in enumerate(cells):
        a, b = t0 + (t1 - t0) * i / n + e, t0 + (t1 - t0) * (i + 1) / n - e
        zm = (z0 + z1) / 2
        if cell == 'b':
            B(a, b, -depth + .02, -.02, zm - .01, zm + .012, 'shelfwood')
            for z in (z0 + e, zm + .012):
                shelf_dressing(K, axis, c - side * depth / 2, a, b, z, (z1 - z0) / 2 - .05)
        elif cell == 'n' or isinstance(cell, int):
            B(a, b, -.03, -.012, z0 + e, z1 - e, 'blk')
            B(a, b, -depth + .012, -depth + .03, z0 + e, z1 - e, 'blk')
            if cell != 'n':
                chalk(K, cell, axis, c - side * .008, side, a, b, z0 + e, z1 - e)
    for t in hang:                                               # two flat bars up to the ceiling
        for q in (-.06, -depth + .06):
            B(t - .03, t + .03, q - .02, q + .02, z1, zc, 'black')


def bar(K):
    zb, zc = zf(0), zf(1) - SLAB
    fx, D = K.fix, K.det
    H, dp = 1.08, .62
    x0, x1, y0, y1 = BX0, BX1, BY0, BY1
    # counters: south (front), east, north (display cases); the west side is the staff's way in
    parts = [(x0, y1 - dp, x1, y1), (x0, y0 + .72, x0 + dp, y1 - dp), (x0 + .5, y0, x1 - .9, y0 + dp)]
    P = [(0, 99, 'chevron')]
    for i, (a, b, c, d) in enumerate(parts):
        for axis, cc, s, t0, t1 in (('x', b, -1, a, c), ('x', d, 1, a, c), ('y', a, -1, b, d), ('y', c, 1, b, d)):
            wall_face(K, axis, cc, s, t0, t1, zb + .08, zb + H - .06, [], P, zb)
        hbox(K.walls, a + .04, b + .04, zb, c - .04, d - .04, zb + .08, K.pi('black'))
        o = .05
        T = D['terrazzo']
        q = (a - o, b - (o if i != 1 else 0), c + o, d + (o if i != 1 else 0))
        T.box(q[0], q[1], zb + H - .06, q[2], q[3], zb + H, 0)
    # animal pictures low on the front are too small to make out in the photo: left out
    sign(K, 'way_in', 'x', y1 + .008, 1, x0 + .55, zb + .56, .78)
    # leaning green chalkboard and the A-frame (east side, f1_bakery_bar)
    def lean(key, xb, yc, w, tilt, frame, z0=.06):
        tex, u0, v0, u1, v1 = UV[key]
        h = w * (v1 - v0) * 2048 / ((u1 - u0) * 2560)
        n = Vector((-math.cos(tilt), 0, math.sin(tilt)))                          # faces east, a little up
        up = Vector((math.sin(tilt), 0, math.cos(tilt)))
        s = Vector((0, -1, 0))                                                    # left -> right seen from the east
        o = Vector((xb, yc, zb + z0))
        q = [o - s * w / 2, o + s * w / 2, o + s * w / 2 + up * h, o - s * w / 2 + up * h]
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(n) < 0:
            s = -s
            q = [o - s * w / 2, o + s * w / 2, o + s * w / 2 + up * h, o - s * w / 2 + up * h]
        sports.quad_uv(K.pic(tex), [p + n * .013 for p in q], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        m = Matrix((( up.x, n.x, 0, o.x + up.x * h / 2), (up.y, n.y, 1, o.y + up.y * h / 2), (up.z, n.z, 0, o.z + up.z * h / 2), (0, 0, 0, 1)))
        fx.boxm(m @ Matrix.Diagonal((h + .07, .022, w + .07, 1)), K.pi(frame))
        return h
    lean('greenboard', x0 - .42, 76.2, 1.0, .30, 'silver')
    h = lean('drinks', x0 - .62, 74.95, .52, .22, 'shelfwood', .16)
    for s in (-1, 1):
        y = 74.95 + s * .27
        fx.bar(Vector((x0 - .66, y, zb)), Vector((x0 - .42, y, zb + 1.16)), .035, .022, K.pi('shelfwood'))
        fx.bar(Vector((x0 - .12, y, zb)), Vector((x0 - .42, y, zb + 1.16)), .035, .022, K.pi('shelfwood'))
    # overhead shelves: outer frame over the south and east counters, inner one over the north side
    z0, z1 = zb + 2.42, zb + 3.18
    frame_run(K, 'x', y1 - .02, x0 + .02, x1, z0, z1, .40, 1, ['b', 7, 'b', 6, 'b', 5, 'b'], zc, (x0 + 1.3, x1 - 1.3))
    frame_run(K, 'y', x0 + .02, y0 + .75, y1 - .44, z0, z1, .40, -1, ['b', 8, 'b'], zc, (y0 + 1.6,))
    frame_run(K, 'x', y0 + .20, x0 + .5, x1 - .3, zb + 2.0, zb + 2.56, .34, -1, ['b', 'n', 'b', 'n', 'b'], zc, (x0 + 1.4, x1 - 1.3))
    for x in (x0 + 1.3, (x0 + x1) / 2, x1 - 1.3):
        TI.area_light(K.C, 'canteen_in', (x, y1 - .25, z0 - .05), 1.2, .2, 12)
    # on the front counter
    zt = zb + H
    drum(K, x1 - 3.7, y1 - .34, zt)
    x = x1 - 2.85                                                # grinder, small till, blender
    fx.box(x - .12, y1 - .50, zt, x + .12, y1 - .22, zt + .40, K.pi('blk'))
    fx.cyl((x, y1 - .36, zt + .40), (x, y1 - .36, zt + .43), .11, mat=K.pi('inox'), seg=16)
    fx.box(x + .20, y1 - .48, zt, x + .42, y1 - .24, zt + .24, K.pi('blk'))
    fx.box(x + .23, y1 - .485, zt + .10, x + .39, y1 - .48, zt + .20, K.pi('radiator'))
    fx.cyl((x + .62, y1 - .36, zt), (x + .62, y1 - .36, zt + .12), .10, mat=K.pi('inox'), seg=14)
    fx.cyl((x + .62, y1 - .36, zt + .12), (x + .62, y1 - .36, zt + .40), .085, mat=K.pi('radiator'), seg=12, r2=.105)
    for i in range(3):                                           # cactus pots, milk cartons, bamboo
        cx = x1 - 5.2 + i * .24
        fx.cyl((cx, y1 - .20, zt), (cx, y1 - .20, zt + .13), .055, mat=K.pi('pot'), seg=12, r2=.075)
        fx.sphere((cx, y1 - .20, zt + .19), .085 if i else .06, mat=K.pi('cactus'), seg=12, scale=(1, 1, 1.15))
    for i in range(5):
        fx.box(x1 - 1.5 + i * .085, y1 - .24, zt, x1 - 1.43 + i * .085, y1 - .17, zt + .20, K.pi('milk'))
        fx.box(x1 - 1.5 + i * .085, y1 - .241, zt + .05, x1 - 1.43 + i * .085, y1 - .169, zt + .12, K.pi('blue'))
    fx.cyl((x1 - 1.65, y1 - .42, zt), (x1 - 1.65, y1 - .42, zt + .30), .055, mat=K.pi('radiator'), seg=12)
    for i in range(7):
        a = i * .9
        p = Vector((x1 - 1.65 + .02 * math.cos(a), y1 - .42 + .02 * math.sin(a), zt + .02))
        q = Vector((x1 - 1.65 + .09 * math.cos(a), y1 - .42 + .09 * math.sin(a), zt + rng.uniform(.65, .95)))
        fx.cyl(p, q, .008, mat=K.pi('green'), seg=5)
        for j in range(4):
            b = p.lerp(q, .55 + .13 * j)
            d = Vector((math.cos(a + j * 2), math.sin(a + j * 2), .5)) * .13
            s = Vector((-d.y, d.x, 0)) * .16
            leaf4(fx, b, b + d * .5 - s, b + d, b + d * .5 + s, K.pi('green'))
    m = Matrix.Translation((x1 - .5, y1 - .30, zt + .17)) @ Matrix.Rotation(-.25, 4, 'X')
    fx.boxm(m @ Matrix.Diagonal((.24, .014, .33, 1)), K.pi('gold'))                     # menu stand
    # east counter: red urn, plant, dark display
    fx.cyl((x0 + .32, 75.2, zt), (x0 + .32, 75.2, zt + .42), .14, mat=K.pi('red'), seg=16)
    fx.cyl((x0 + .32, 75.2, zt + .42), (x0 + .32, 75.2, zt + .46), .145, mat=K.pi('blk'), seg=16)
    plant(K, x0 + .30, 74.88, zt, .20, 'pot', 40)
    fx.box(x0 + .16, 75.75, zt, x0 + .30, 76.15, zt + .34, K.pi('blk'))
    # pastry cases with lit shelves on the north counter
    a, b = parts[2][0] + .1, parts[2][2] - .1
    n = 3
    for i in range(n):
        u, v = a + (b - a) * i / n + .01, a + (b - a) * (i + 1) / n - .01
        ya, yb = y0 + .06, y0 + dp - .06
        fx.box(u, ya, zt, v, yb, zt + .05, K.pi('inox'))
        fx.box(u, ya, zt + .56, v, yb, zt + .60, K.pi('inox'))
        for z in (zt + .05, zt + .30):
            if z > zt + .1:
                fx.box(u + .01, ya + .02, z - .008, v - .01, yb - .02, z, K.pi('milk'))
            for r in range(2):
                for q in range(int((v - u - .1) / .13)):
                    px, py = u + .09 + q * .13, ya + .13 + r * .20
                    k = rng.choice(('cake1', 'cake1', 'cake2', 'cream', 'red'))
                    if rng.random() < .5:
                        fx.sphere((px, py, z + .025), .05, mat=K.pi(k), seg=8, scale=(1, 1.25, .6))
                    else:
                        fx.box(px - .04, py - .05, z, px + .04, py + .05, z + .06, K.pi(k))
                        fx.box(px - .04, py - .05, z + .06, px + .04, py + .05, z + .07, K.pi('cream'))
        fx.box(u + .03, yb - .05, zt + .545, v - .03, yb - .02, zt + .559, K.pi('glow'))
        for q in ((u, ya, u + .004, yb), (v - .004, ya, v, yb), (u, ya, v, ya + .004), (u, yb - .004, v, yb)):
            fx.box(q[0], q[1], zt + .05, q[2], q[3], zt + .56, K.pi('clear'))
        TI.area_light(K.C, 'canteen_in', ((u + v) / 2, (ya + yb) / 2, zt + .54), .8, .3, 2.5)
    # plaques, lost-property note and exit arrow on the column at the bar's corner
    cx, cy, h = -145.3, 74.2, CW / 2
    for i, key in enumerate(('plaque', 'plaque_blank', 'plaque_blank')):
        framed(K, key, 'y', cx - h, -1, cy, zb + 2.55 - i * .50, .42, 'black' if i else 'silver')
    sign(K, 'lost', 'x', cy + h + .004, 1, cx, zb + 1.95, .36)
    sign(K, 'nosmoke', 'y', cx - h - .004, -1, cy, zb + 1.12, .30)
    # stools: seven at the front, colours as in the photo
    for i, c in enumerate(('red', 'yellow', 'blk', 'yellow', 'blue', 'blue', 'red')):
        stool(K, x0 + 1.35 + i * .72, y1 + .42, zb, 0, c)
    # way into the bakery kitchen behind (brown frame, dark, a red 入口 over it)
    y, X = 70.2, XW
    fx.box(X - .10, y - .85, zb, X, y + .85, zb + 2.25, K.pi('doorwood'))
    fx.box(X - .112, y - .75, zb + .02, X - .10, y - .02, zb + 2.13, K.pi('darkglass'))
    fx.box(X - .112, y + .02, zb + .02, X - .10, y + .75, zb + 2.13, K.pi('darkglass'))
    sign(K, 'entry', 'y', X - .006, -1, y, zb + 2.48, .42)


def drum(K, x, y, z):
    """The coffee machine: a red barrel with rounded sides, gold faces with a blue light ring (f1_coffee_stairs)."""
    fx = K.fix
    n = 28
    def ring(yy, s=1.0):
        out = []
        for i in range(n):
            t = 2 * math.pi * i / n
            c, d = math.cos(t), math.sin(t)
            e = .62                                                # superellipse: a rounded box
            out.append(Vector((x + s * .33 * math.copysign(abs(c) ** e, c), yy, z + .30 + s * .20 * math.copysign(abs(d) ** e, d))))
        return out
    a, b = ring(y - .24), ring(y + .24)
    for i in range(n):
        j = (i + 1) % n
        TI.face_n(fx, [a[i], a[j], b[j], b[i]], ((a[i] + a[j]) / 2 - Vector((x, y - .24, z + .30))).normalized(), K.pi('coffee_red'))
    for yy, s in ((y - .24, -1), (y + .24, 1)):
        o, q = ring(yy), ring(yy + s * .004, .93)
        for i in range(n):
            j = (i + 1) % n
            TI.face_n(fx, [o[i], o[j], q[j], q[i]], Vector((0, s, 0)), K.pi('blueled'))
        cen = Vector((x, yy + s * .004, z + .30))
        for i in range(n):
            TI.face_n(fx, [q[i], q[(i + 1) % n], cen], Vector((0, s, 0)), K.pi('gold'))
    fx.box(x - .09, y - .34, z + .16, x + .09, y - .245, z + .44, K.pi('blk'))
    fx.box(x - .05, y - .345, z + .27, x + .05, y - .34, z + .39, K.pi('radiator'))
    for s in (-1, 1):
        fx.cyl((x + s * .21, y - .245, z + .36), (x + s * .21, y - .33, z + .36), .028, mat=K.pi('blk'), seg=12)
        fx.cyl((x + s * .20, y - .30, z + .30), (x + s * .20, y - .30, z + .17), .010, mat=K.pi('inox'), seg=8)
        fx.box(x + s * .22 - .03, y - .16, z, x + s * .22 + .03, y + .16, z + .11, K.pi('inox'))
    fx.cyl((x, y, z + .50), (x, y, z + .60), .09, mat=K.pi('blk'), seg=16)
    tube(fx, [(x - .15, y - .1, z + .49), (x - .13, y - .1, z + .62), (x + .13, y - .1, z + .62), (x + .15, y - .1, z + .49)], .011, K.pi('inox'))


# ------------------------------------------------------------------ 1F: the rest
def ginkgo(K, x, y, zb, z0):
    """The artificial ginkgo growing out of the lime planter (f1_tree_long_table)."""
    fx = K.fix
    r = random.Random(5)
    tr = [Vector((x, y, z0)), Vector((x + .05, y - .02, z0 + .6)), Vector((x - .02, y - .06, z0 + 1.15)), Vector((x + .04, y - .10, z0 + 1.6))]
    for i, (a, b) in enumerate(zip(tr, tr[1:])):
        fx.cyl(a, b, .068 - i * .012, mat=K.pi('bark'), seg=9, r2=.056 - i * .012)
    tips = []
    zmax = zf(1) - SLAB - .25
    for i in range(11):                                          # spreading flat, longest along the table (north)
        a = i * 2.399
        d = Vector((math.cos(a), math.sin(a) - .45, 0))
        L = r.uniform(.8, 1.35) * (1.35 if d.y < -.4 else .85)
        p = tr[2].lerp(tr[3], r.random())
        m = p + d.normalized() * L * .5 + Vector((0, 0, r.uniform(.25, .45)))
        q = p + d.normalized() * L + Vector((0, 0, r.uniform(.15, .55)))
        for v in (m, q):
            v.z = min(v.z, zmax)
        fx.cyl(p, m, .028, mat=K.pi('bark'), seg=6, r2=.018)
        fx.cyl(m, q, .018, mat=K.pi('bark'), seg=5, r2=.008)
        for t in range(8):
            tips.append(p.lerp(m, .5 + .5 * t / 7))
            tips.append(m.lerp(q, t / 7))
    for t in tips:
        for _ in range(32):
            c = t + Vector((r.gauss(0, .12), r.gauss(0, .12), r.gauss(.02, .085)))
            c.z = min(c.z, zmax + .1)
            n = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(.4, .8))).normalized()
            u = n.orthogonal().normalized()
            u = Matrix.Rotation(r.uniform(0, 6.28), 3, n) @ u
            v = n.cross(u)
            s = r.uniform(.050, .080)
            pts = [c, c + (u * .75 + v * .8) * s, c + v * s * 1.15, c + (-u * .75 + v * .8) * s]       # a little fan
            leaf4(fx, *pts, K.pi('leaf_y'))


def lime_table(K):
    """Lime-green planter with the ginkgo, joined to a high table that runs north to a column; stools both sides."""
    zb = zf(0)
    x, y1, y0 = -130.9, 80.75, 74.62
    f = K.furn
    I = K.pi('lime')
    f.box(x - .42, y1 - .85, zb, x + .42, y1, zb + 1.10, I)
    f.box(x - .36, y1 - .79, zb + 1.10, x + .36, y1 - .06, zb + 1.105, K.pi('soil'))
    f.box(x - .30, y0, zb + 1.02, x + .30, y1 - .85, zb + 1.10, I)
    for i in range(1000):                                         # juniper-like green at the tree's foot
        a, r = rng.uniform(0, 6.283), .36 * math.sqrt(rng.random())
        p = Vector((x + r * math.cos(a), y1 - .42 + r * math.sin(a), zb + 1.10))
        d = Vector((math.cos(a) * r * 1.0, math.sin(a) * r * 1.0, rng.uniform(.06, .22))) + Vector((rng.gauss(0, .04), rng.gauss(0, .04), 0))
        s = Vector((-math.sin(a), math.cos(a), 0)) * .009
        leaf4(K.fix, p, p + d * .6 - s, p + d, p + d * .6 + s, K.pi('green'))
    ginkgo(K, x, y1 - .42, zb, zb + 1.08)
    plant(K, x, y0 + .35, zb + 1.10, .15, 'pot', 40)
    cols = ['blue', 'yellow', 'red', 'blk', 'yellow', 'blue', 'red']
    for i in range(6):
        stool(K, x + .62, y1 - 1.35 - i * .72, zb, -math.pi / 2, cols[i])
        stool(K, x - .62, y1 - 1.35 - i * .72, zb, math.pi / 2, cols[(i + 3) % 7])


def tray_stack(K, x, y, zb, along='y'):
    """Steel table with stacks of dark trays (f1_eating_wall_sign)."""
    f = K.furn
    f.box(x - .32, y - .85, zb + .82, x + .32, y + .85, zb + .86, K.pi('inox'))
    for a in (-1, 1):
        for b in (-1, 1):
            f.cyl((x + a * .28, y + b * .80, zb), (x + a * .28, y + b * .80, zb + .82), .018, mat=K.pi('inox'), seg=8)
    for i, n in enumerate((34, 30, 36, 22)):
        yy = y - .60 + i * .40
        for j in range(n // 2):
            e = rng.uniform(-.004, .004)
            f.box(x - .24 + e, yy - .17, zb + .862 + j * .022, x + .24 + e, yy + .17, zb + .862 + j * .022 + .016, K.pi('tray'))


def bins(K, x, y, zb):
    f = K.furn
    for i in range(2):
        xx = x + i * .62
        f.box(xx - .26, y - .28, zb + .06, xx + .26, y + .28, zb + .86, K.pi('binblue'))
        f.box(xx - .29, y - .31, zb + .86, xx + .29, y + .31, zb + .92, K.pi('binblue'))
        f.cyl((xx - .2, y - .30, zb + .06), (xx + .2, y - .30, zb + .06), .06, mat=K.pi('blk'), seg=10)


def ground(K):
    zb, zc = zf(0), zf(1) - SLAB
    hall(K, 0)
    bar(K)
    serving(K, 0, XE, 61.0, 80.6, KX, (0, 1, 2, 0))
    belts(K, zb, [(XE + 1.25, y) for y in (62.2, 64.6, 67.0, 69.4)])
    belts(K, zb, [(XE + 1.25, y) for y in (72.4, 74.8, 77.2, 79.6)])
    checkout(K, -141.9, 70.9, zb, 1)
    checkout(K, -141.9, 68.5, zb, 1)
    tape(K, [(-140.4, 67.5), (-140.4, 71.9), (-143.4, 71.9)], zb)
    lime_table(K)
    # wood wall with the white letters (north, east of the stairs)
    a, b = XE + .02, SX[3] - .20 - .02
    wall_face(K, 'x', YN + .06, 1, a, b, zb, zc - .42, [], [(0, 99, 'planks')], zb)
    K.walls.box(a, YN, zc - .43, b, YN + .10, zc - .40, K.pi('postwood'))
    text_obj('canteen_in_slogan', 'The High School Attached to Northwest Normal University', r'C:\Windows\Fonts\timesbd.ttf',
             .285, Vector(((a + b) / 2, YN + .10, zb + 2.62)), (math.pi / 2, 0, math.pi), mat('cin_letters', (0.80, 0.80, 0.78), rough=0.5, emit=0.55), K.C, extrude=.022)
    for i in range(6):
        x = a + (b - a) * (i + .5) / 6
        K.fix.cyl((x, YN + .42, zc - .20), (x, YN + .36, zc - .05), .035, mat=K.pi('blk'), seg=10)
        TI.area_light(K.C, 'canteen_in', (x, YN + .50, zc - .22), .5, .1, 9, rot=(-.35, 0, 0))
    # orange / white diagonal wall (north-west corner)
    P = [(XW - .01, zb + .98), (XW - 5.6, zb + .98), (XW - 5.6, zc - .01), (XW - .01, zc - .01)]
    y = YN + .012
    TI.face_n(K.walls, [(P[0][0], y, P[0][1]), (P[1][0], y, P[1][1]), (P[0][0], y, P[3][1])], Vector((0, 1, 0)), K.pi('orange'))
    TI.face_n(K.walls, [(XW - .012, YN + .01, zb + .98), (XW - .012, YN + 4.4, zb + .98), (XW - .012, YN + 4.4, zc - .01), (XW - .012, YN + .01, zc - .01)],
              Vector((-1, 0, 0)), K.pi('orange'))
    # tables: north hall, west strip, east block
    for x in (-127.6, -130.0, -132.4, -134.8, -137.2):
        for y in (60.9, 63.0, 65.1):
            if abs(x + 130.9) < 1.1 and y > 64.5:
                continue
            table(K, x, y, zb)
    for x in (-127.7, -134.4, -136.3):
        for y in (68.2, 70.4) if x < -130 else (72.9, 75.1, 77.3, 79.5):
            table(K, x, y, zb)
    for x in (-146.6, -148.7):
        for y in (60.9, 63.0, 65.1, 68.4, 70.5):
            if abs(x + 145.3) < 1.4 and 64.6 < y < 67.8:
                continue
            table(K, x, y, zb)
    for y in (76.9, 79.0):
        table(K, -148.6, y, zb)
    for x in (-133.9, -136.2):
        for y in (73.2, 75.4, 77.6):
            table(K, x, y, zb)
    tray_stack(K, -144.4, 71.0, zb)
    bins(K, -145.6, 65.6, zb)
    # what hangs on the columns: posters, orange notices, screen, no-smoking
    h = CW / 2
    for (x, y), faces in {
        (-145.3, 66.4): (('y', 1, 'p_xinde', 'return'), ('x', 1, 'p_xiliang', 'nosmoke')),
        (-138.1, 66.4): (('y', 1, 'p_xiliang', 'nosmoke'), ('x', 1, 'p_wenming', None), ('y', -1, 'p_xinde', None)),
        (-138.1, 74.2): (('x', 1, 'p_xinde', 'nosmoke'), ('y', 1, 'p_wenming', None)),
        (-130.9, 66.4): (('y', -1, 'p_wenming', 'nosmoke'), ('x', 1, 'p_xinde', None)),
        (-130.9, 74.2): (('y', 1, 'p_xiliang', None),),
    }.items():
        for axis, s, p, q in faces:
            c = (y if axis == 'x' else x) + s * h
            t = x if axis == 'x' else y
            framed(K, p, axis, c, s, t, zb + 1.98, .46)
            if q:
                sign(K, q, axis, c + s * .005, s, t, zb + 1.36, .52 if q == 'return' else .30)
    screen(K, -145.3, 74.2 - 1.2, zc, 'cctv')
    # red ticker over the way from the bar into the hall (f1_coffee_stairs)
    x = -147.4
    K.fix.box(x - .05, 72.6, zc - .92, x + .05, 78.0, zc - .28, K.pi('blk'))
    for s in (-1, 1):
        sign(K, 'ticker', 'y', x + s * .056, s, 75.3, zc - .60, 5.2, .55)
    for y in (73.2, 77.4):
        K.fix.cyl((x, y, zc - .28), (x, y, zc), .012, mat=K.pi('black'), seg=6)
    for x, y in ((-130.9, 75.4), (-129.2, 77.6), (-132.6, 77.6), (-137.4, 79.4), (-141.8, 66.9), (-134.4, 66.8)):
        pendant(K, x, y, zc, zb + 2.75)
    # opposite the bar: steel food counter and the drinks machines by the entrance (video)
    x = -127.0
    K.furn.box(-129.3, YSI - .62, zb + .1, -126.5, YSI - .13, zb + .86, K.pi('inox'))
    for i in range(2):
        K.furn.box(-133.2 - i * .75, YSI - .72, zb, -132.55 - i * .75, YSI - .06, zb + 1.9, K.pi('red'))
        sign(K, 'fridge', 'x', YSI - .726, -1, -132.875 - i * .75, zb + 1.0, .60, 1.72)
    plant(K, -141.9, SY1 + .35, zb, .28, 'red', 60)


def screen(K, x, y, zc, key):
    """TV hung from the ceiling, facing west and east."""
    fx = K.fix
    z = zc - .75
    fx.box(x - .03, y - .55, z - .31, x + .03, y + .55, z + .31, K.pi('blk'))
    for s in (-1, 1):
        sign(K, key, 'y', x + s * .034, s, y, z, 1.04, .58)
    fx.cyl((x, y, z + .31), (x, y, zc), .015, mat=K.pi('black'), seg=8)


def second(K):
    """2F as in the wx_* photos: long rows of tables, grey-brown dado, wall fans, the dark wall with notices."""
    zb, zc = zf(1), zf(2) - SLAB
    hall(K, 1)
    serving(K, 1, XE, 61.0, 80.6, KX, (1, 0, 2, 1))
    belts(K, zb, [(XE + 1.25, y) for y in (62.2, 64.6, 67.0, 69.4)])
    belts(K, zb, [(XE + 1.25, y) for y in (72.4, 74.8, 77.2, 79.6)])
    checkout(K, -140.6, 71.6, zb, 1)
    checkout(K, -140.6, 69.2, zb, 1)
    tape(K, [(-139.0, 68.2), (-139.0, 72.6), (-142.0, 72.6)], zb)
    # the dark wall with an orange top (north-west), an air conditioner over it
    a, b = XW - 6.6, XW - .5
    K.walls.box(a, YN, zb, b, YN + .05, zb + 2.35, K.pi('mural'))
    K.walls.box(a, YN, zb + 2.35, b, YN + .055, zb + 2.72, K.pi('orange'))
    for i in range(1, 9):
        x = a + (b - a) * i / 9
        K.fix.box(x - .006, YN + .05, zb, x + .006, YN + .054, zb + 2.35, K.pi('blk'))
    sign(K, 'notices', 'x', YN + .058, 1, (a + b) / 2 - 1.2, zb + 1.45, 2.4)
    sign(K, 'notices', 'x', YN + .058, 1, (a + b) / 2 + 1.5, zb + 1.45, 2.4)
    for x in ((a + b) / 2 - 1.3, (a + b) / 2 + 1.3):
        K.fix.box(x - .85, YN + .03, zb + 2.95, x + .85, YN + .27, zb + 3.25, K.pi('radiator'))
        K.fix.box(x - .80, YN + .271, zb + 2.98, x + .80, YN + .274, zb + 3.02, K.pi('book1'))
    ys = (61.3, 63.4, 68.6, 70.7, 72.8, 76.0, 78.1, 80.2)
    for x in (-127.6, -129.5, -132.7, -134.6, -136.5):
        for y in ys:
            table(K, x, y, zb)
    for y in (66.0,):
        for x in (-127.6, -133.6, -135.6):
            table(K, x, y, zb)
    for x in (-143.4, -146.9, -148.8):
        for y in ys:
            if x > -146 and y < 72:
                continue
            if x == -143.4 and 72 < y < 75.8:
                continue
            table(K, x, y, zb)
    for y in (76.0, 78.1, 80.2):
        table(K, -140.2, y, zb)
    for x in COLX:                                               # fans on the columns, posters
        for y in COLY:
            for s in (-1, 1):
                wall_fan(K, x + s * CW / 2, y, zb + 2.35, s, .45 * s)
            framed(K, 'p_wenming' if (x + y) % 2 > 1 else 'p_xiliang', 'x', y + CW / 2, 1, x, zb + 1.85, .42)
    for y in (63.0, 70.3, 78.0):
        wall_fan(K, XW, y, zb + 2.45, -1, 0)
    # planter rail with pothos (wx_window_fans)
    K.furn.box(-138.0, 74.55, zb, -132.0, 74.85, zb + .75, K.pi('cream'))
    for i in range(12):
        plant(K, -137.7 + i * .5, 74.7, zb + .62, .22, 'pot', 26)
    # snack counter with a yellow and a red front at the far end (wx_hall_bar_east; what is printed is not legible)
    f = K.furn
    x, y = -145.6, 80.7
    for i, c in enumerate(('yellow', 'red')):
        f.box(x + i * 1.0 - 1.0, y - .35, zb, x + i * 1.0 - .02, y + .35, zb + .98, K.pi(c))
    f.box(x - 1.04, y - .39, zb + .98, x + 1.0, y + .39, zb + 1.02, K.pi('cream'))
    for i in range(5):
        f.box(x - .85 + i * .33, y - .2, zb + 1.02, x - .62 + i * .33, y + .12, zb + 1.12, K.pi(rng.choice(('cake1', 'orange_p', 'cream'))))
    tray_stack(K, -144.8, 71.0, zb)
    bins(K, -146.2, 65.6, zb)
    sign(K, 'return', 'y', -145.3 + CW / 2 + .005, 1, 66.4, zb + 1.5, .52)
    screen(K, -145.3, 74.2 - 1.2, zc, 'cctv')


def third(K):
    """3F: the hall lies in the west block, the strip over the main block has the stairs and a short counter in the
    east, a hall reaches the front over the entrance side; a small door on the south side leads out onto the roof
    terrace (owner)."""
    zb, zc = zf(2), zf(3) - SLAB
    fl = K.det['floor']
    well = (SX[3] - .10, SX[0] + .10, YN, SY1)
    XM = WX0 - .75                                              # the opening between the two blocks (their walls)
    rect_h(fl, WX0, WY0, WX1, WY1, zb, True)
    rect_h(K.walls, WX0, WY0, WX1, WY1, zc, False, K.pi('ceil'))
    X0 = TX0
    OY0, OY1 = YN + .15, TY1 - .15
    for x0, y0, x1, y1 in ((X0, YN, well[0], TY1), (well[1], YN, XM, TY1), (well[0], SY1, well[1], TY1)):
        rect_h(fl, x0, y0, x1, y1, zb, True)
        rect_h(K.walls, x0, y0, x1, y1, zc, False, K.pi('ceil'))
    rect_h(K.walls, well[0], YN, well[1], SY1, zc, False, K.pi('ceil'))
    XI = CT.XA + .35                                            # the front hall (flush with the front: front_day.webp)
    rect_h(fl, XI, TY1, XM, YSI, zb, True)
    rect_h(K.walls, XI, TY1, XM, YSI, zc, False, K.pi('ceil'))
    fw = [(XJ - s1, XJ - s0, zb + CT.WIN_Z[0], zb + CT.WIN_Z[1]) for f, s0, s1 in CT.WINS if f == 2]
    wall_face(K, 'x', YSI, -1, XI, XM, zb, zc, fw, DADO2, zb)
    wall_face(K, 'y', XI, 1, TY1, YSI, zb, zc, [], DADO2, zb)
    for h in fw:
        window_dressing(K, *h)
    rect_h(fl, XM, OY0, WX0, OY1, zb, True)
    rect_h(K.walls, XM, OY0, WX0, OY1, zc - .42, False, K.pi('ceil'))
    # walls: strip
    wins = [(a, b, zb + CT.WIN_Z[0], zb + 2.9) for a, b in CT.T_WINS]
    door = (CT.T_DOOR[0], CT.T_DOOR[1], zb - .01, zb + 2.15)
    wall_face(K, 'x', TY1, -1, X0, XI, zb, zc, wins + [door], DADO2, zb)
    rect_h(fl, door[0], TY1, door[1], CT.TOP3[3] - .01, zb, True)
    for a, b, z0, z1 in wins:
        K.fix.box(a - .05, TY1 - .08, z0 - .035, b + .05, CT.TOP3[3] - .20, z0, K.pi('dado2'))
    wall_face(K, 'x', YN, 1, well[1] + .10, XM, zb, zc, [], DADO2, zb)
    wall_face(K, 'x', YN, 1, X0, well[0] - .10, zb, zc, [], DADO2, zb)
    # the opening
    H = [(OY0, OY1, zb - .01, zc - .42)]
    wall_face(K, 'y', XM, -1, YN, YSI, zb, zc, H, DADO2, zb)
    wall_face(K, 'y', WX0, 1, WY0, WY1, zb, zc, H + [], DADO2, zb)
    for y, s in ((OY0, 1), (OY1, -1)):
        wall_face(K, 'x', y, s, XM, WX0, zb, zc - .42, [], DADO2, zb)
    # west block's outer walls: windows where canteen.py / building() has them
    south = [(-112.58 - s - .85, -112.58 - s + .85, zb + .85, zb + 3.2) for s in (2.0, 7.85, 10.6)]
    wall_face(K, 'x', WY1, -1, WX0, WX1, zb, zc, south, DADO2, zb)
    L = 25.49
    n = int((L - 1.0) // 3.7)
    west = [(56.38 + L / 2 + (j + .5 - n / 2) * 3.7 - .95, 56.38 + L / 2 + (j + .5 - n / 2) * 3.7 + .95, zb + .9, zb + 3.2) for j in range(n)]
    wall_face(K, 'y', WX1, -1, WY0, WY1, zb, zc, west, DADO2, zb)
    wall_face(K, 'x', WY0, 1, WX0, WX1, zb, zc, [], DADO2, zb)
    for a, b, z0, z1 in south:
        rect_reveal(K, 'x', WY1, a, b, z0, z1, .34)
    for a, b, z0, z1 in west:
        rect_reveal(K, 'y', WX1, a, b, z0, z1, .34)
        TI.area_light(K.C, 'canteen_in', (WX1 + .1, (a + b) / 2, (z0 + z1) / 2), 1.7, 2.1, 38, rot=(0, math.pi / 2, 0))
        m = int(1.7 / .07)
        for i in range(m):
            K.fix.box(WX1 - .11, a + .1 + i * .07, zb + .15, WX1 - .03, a + .155 + i * .07, zb + .75, K.pi('radiator'))
    for a, b, z0, z1 in south:
        TI.area_light(K.C, 'canteen_in', ((a + b) / 2, WY1 + .1, (z0 + z1) / 2), 1.5, 2.1, 38, rot=(-math.pi / 2, 0, 0))
    cols = [(-118.8, y) for y in (62.9, 69.3, 75.7)]
    columns(K, 2, cols, zc, DADO2)
    beams(K, (-118.8,), (62.9, 69.3, 75.7), WX0, WX1, WY0, WY1, zc)
    columns(K, 2, [(x, 66.4) for x in COLX if x > X3 + .8], zc, DADO2)
    beams(K, COLX, (66.4,), X0, XM, YN, TY1, zc, well)
    columns(K, 2, [(x, 74.2) for x in COLX if x > XI], zc, DADO2)
    beams(K, [x for x in COLX if x > XI], (74.2,), XI, XM, TY1, YSI, zc)
    for x in (-127.9, -132.6, -136.4, -140.0):
        for y in (71.9, 76.6, 79.8):
            panel_lamp(K, x, y, zc, 24)
    for x, y in ((-134.4, 71.4), (-134.4, 78.2), (-127.8, 78.2)):
        ceiling_fan(K, x, y, zc)
    for x in (-127.7, -132.9, -135.0, -139.9):
        for y in (70.6, 72.7, 76.1, 78.2, 80.2):
            table(K, x, y, zb)
    for x in (-115.9, -121.7):
        for y in (58.6, 61.2, 64.6, 67.6, 71.0, 74.0, 77.4, 80.0):
            panel_lamp(K, x, y, zc, 24)
    for x in (-127.9, -132.6, -136.4, -140.6, -143.9):
        for y in (61.6, 64.6, 67.7):
            if well[0] - .7 < x < well[1] + .7 and y < SY1 + .4:
                continue
            panel_lamp(K, x, y, zc, 24)
    for x, y in ((-121.6, 66.0), (-115.9, 66.0), (-121.6, 72.4), (-115.9, 72.4), (-134.4, 63.0)):
        ceiling_fan(K, x, y, zc)
    for x, y in cols:
        for s in (-1, 1):
            wall_fan(K, x + s * CW / 2, y, zb + 2.35, s, .4 * s)
        framed(K, 'p_xinde', 'x', y + CW / 2, 1, x, zb + 1.85, .42)
    serving(K, 2, X3, YN + .3, TY1 - .3, X0 + .02, (2,))
    checkout(K, -137.4, 61.6, zb, 1)
    checkout(K, -137.4, 63.6, zb, 1)
    for y in (58.4, 60.5, 65.0, 67.1, 71.4, 73.5, 77.8, 79.9):
        for x in (-114.6, -116.7, -121.1, -123.0):
            if x < -122 and 64 < y < 68 or x < -122 and y < 62 and y > 60:
                continue
            table(K, x, y, zb)
    for x in (-127.3, -129.2, -131.1, -133.0):
        for y in (60.6, 62.7):
            table(K, x, y, zb)
    TI.exit_sign(K, (door[0] + door[1]) / 2, TY1 - .15, zb + 2.95, along='y')
    TI.exit_sign(K, -139.2, 66.9, zc, along='x')


def rect_reveal(K, axis, c, a, b, z0, z1, d):
    """Reveals of a window hole in a wall (outward = +axis side)."""
    w = K.walls
    i, j = K.pi('white'), K.pi('dado2')

    def P(t, q, z):
        return (t, c + q, z) if axis == 'x' else (c + q, t, z)
    e = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0))
    TI.face_n(w, [P(a, 0, z0), P(a, d, z0), P(a, d, z1), P(a, 0, z1)], e, i)
    TI.face_n(w, [P(b, 0, z0), P(b, d, z0), P(b, d, z1), P(b, 0, z1)], -e, i)
    TI.face_n(w, [P(a, 0, z0), P(b, 0, z0), P(b, d, z0), P(a, d, z0)], Vector((0, 0, 1)), j)
    TI.face_n(w, [P(a, 0, z1), P(b, 0, z1), P(b, d, z1), P(a, d, z1)], Vector((0, 0, -1)), i)


# ------------------------------------------------------------------ roof terrace (in the campus bake: daylight)
TERRACE_SEATS = []


def terrace(C, z):
    """Tables on the terrace (owner: "露台也有一些餐桌"; the same four-seat sets: GUESS). Called by canteen.py. The
    seats are 3 cm higher than inside: one cannot step onto them (player step 0.45 m)."""
    T = materials()
    mb = MB('canteen_terrace_furniture', [T[k] for k in NAMES], C)
    t = tpl('table_out', lambda m: _table(m, .035))
    for x in (-144.6, -147.8, -151.0, -154.2, -157.4):
        for y in (72.4, 75.6, 78.8):
            if y == 72.4 and x > -146:
                continue                                       # the way from the door
            stamp(mb, t, (x, y, z))
            for sx in (-1, 1):
                for sy in (-1, 1):
                    TERRACE_SEATS.append([round(x + sx * .31, 3), round(y + sy * .58, 3), round(z + .03, 3), round(-sy * math.pi / 2, 4)])
    mb.finish(recalc=False)


def glass_from_inside(prefix='canteen_front_glass'):
    """The front's dark glass lets light and the view through from the room side only (teach_in.glass_from_inside)."""
    base = bpy.data.materials.get('glass_dark')
    if base is None:
        return
    m2 = bpy.data.materials.get('glass_dark.in')
    if m2 is None:
        m2 = base.copy()
        m2.name = 'glass_dark.in'
        nt = m2.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        src = out.inputs['Surface'].links[0].from_socket
        geo, tr, mix = (nt.nodes.new(t) for t in ('ShaderNodeNewGeometry', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader'))
        nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(tr.outputs['BSDF'], mix.inputs[2])
        nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    for ob in bpy.data.objects:
        if ob.type == 'MESH' and ob.name.startswith(prefix):
            for i, s in enumerate(ob.data.materials):
                if s is base:
                    ob.data.materials[i] = m2


def build(C):
    K = Kit(materials(), C)
    ground(K)
    second(K)
    third(K)
    stairs(K)
    K.finish()
    glass_from_inside()
    bpy.context.scene['canteen_seats'] = json.dumps(K.seats + TERRACE_SEATS)
