"""Pieces shared by the insides of the library (library_in.py) and the 科技馆 (kejiguan_in.py): the kit of meshes, walls with holes, doors,
stairs, windows, lamps, tables, chairs, shelves with books. Same rules as canteen_in.py: atlas for walls ('walls'), vertex bake for
fittings ('fixtures': the web lets nobody step onto them, so whatever one walks on is in 'walls'), detail textures for floors.

Wall coordinates: axis 'x' = the wall runs along x at y = c, 'y' = along y at x = c; side +-1 = the way it faces.
"""
import json
import math
import os
import random
import bpy
from mathutils import Vector, Matrix
from cbuild import mat
import plaza
import sports
import teach_in as TI
import canteen_in as CI
from gym_in import FB
from teach_in import hbox, rect_h, lbox

UV = json.load(open(os.path.join(plaza.TEX, 'rooms_uv.json')))
rng = random.Random(29)
Z = Vector((0, 0, 1))


def quad(mb, pts, n, mi=0):
    TI.face_n(mb, [Vector(p) for p in pts], Vector(n), mi)


class Kit:
    def __init__(self, prefix, C, T, det):
        """T: materials by name (the canteen's basic ones are there too); det: {key: (texture, metres, roughness)}."""
        self.prefix, self.C, self.gain = prefix, C, 1.0
        self.T = dict(CI.materials())
        self.T.update(T)
        self.names = [k for k in self.T if not k.startswith('d_')]
        self.idx = {k: i for i, k in enumerate(self.names)}
        S = [self.T[k] for k in self.names]
        self.mats = S
        self.walls = FB(f'{prefix}_walls', S, C)
        self.fix = FB(f'{prefix}_fixtures', S, C)
        self.bars = FB(f'{prefix}_fixtures_wall_bars', S, C)              # ('_wall_': the baker leaves long edges whole)
        self.furn = FB(f'{prefix}_furniture', S, C)
        self.det = {}
        for k, (tex, size, rough) in det.items():
            plaza.TEX_SIZE[tex] = size
            self.det[k] = FB(f'{prefix}_{k}', [plaza.detail_mat(tex, rough)], C)
        self.pics, self.seats = {}, []

    def pi(self, k):
        return self.idx[k]

    def put(self, k):
        return (self.det[k], 0) if k in self.det else (self.walls, self.idx[k])

    def pic(self, tex):
        if tex not in self.pics:
            self.pics[tex] = FB(f'{self.prefix}_pic_{tex}', [sports.panel_mat(tex)], self.C)
        return self.pics[tex]

    def finish(self):
        for mb in self.det.values():
            plaza.detail_uv(mb)
        for mb in [self.walls, self.fix, self.bars, self.furn, *self.det.values(), *self.pics.values()]:
            if len(mb.bm.faces):
                mb.finish(recalc=False)
            else:
                mb.bm.free()

    def light(self, loc, sx, sy, power, rot=(0.0, 0.0, 0.0), disk=False):
        return TI.area_light(self.C, self.prefix, loc, sx, sy, power * self.gain, disk, rot)


def fill_lamps(C, name, spans, h=2.4, watt=2.0):
    """Lamps for the campus bake only (doorlamp_*): the window frames' and doors' inner sides, else dark from the rooms.
    spans: (axis, c, side a room lies on, t0, t1, z). The light shines from .9 m inside towards the wall."""
    for axis, c, s, t0, t1, z in spans:
        L = t1 - t0
        p = P3(axis, c + s * .9, (t0 + t1) / 2, z + 1.55)
        if axis == 'x':
            TI.area_light(C, 'doorlamp_' + name, p, L, h, watt * L * h, False, (-s * math.pi / 2, 0, 0))
        else:
            TI.area_light(C, 'doorlamp_' + name, p, h, L, watt * L * h, False, (0, s * math.pi / 2, 0))


def P3(axis, c, t, z):
    return Vector((t, c, z)) if axis == 'x' else Vector((c, t, z))


def nrm(axis, side):
    return Vector((0, side, 0)) if axis == 'x' else Vector((side, 0, 0))


# ------------------------------------------------------------------ walls
def face(K, axis, c, side, t0, t1, z0, z1, holes=(), bands=((0.0, 99.0, 'white'),), zb=None, cuts=()):
    """One face of a wall, cut into a grid along the holes (no T-joints: they sparkle). bands: [(h0, h1, key)] above zb."""
    zb = z0 if zb is None else zb
    holes = [h for h in holes if h[1] > t0 + 1e-4 and h[0] < t1 - 1e-4 and h[3] > z0 + 1e-4 and h[2] < z1 - 1e-4]
    cl = lambda v, a, b: min(max(v, a), b)                                 # noqa: E731
    ts = sorted({round(v, 4) for v in [t0, t1, *[cl(h[k], t0, t1) for h in holes for k in (0, 1)], *[q for q in cuts if t0 < q < t1]]})
    zs = sorted({round(v, 4) for v in [z0, z1, *[cl(h[k], z0, z1) for h in holes for k in (2, 3)],
                                       *[cl(zb + b[k], z0, z1) for b in bands for k in (0, 1)]]})
    n = nrm(axis, side)
    for za, zc in zip(zs, zs[1:]):
        if zc - za < 1e-3:
            continue
        zm = (za + zc) / 2
        key = next((b[2] for b in bands if zb + b[0] <= zm < zb + b[1]), None)
        if key is None:
            continue
        mb, mi = K.put(key)
        for a, b in zip(ts, ts[1:]):
            tm = (a + b) / 2
            if b - a < 1e-3 or any(h[0] < tm < h[1] and h[2] < zm < h[3] for h in holes):
                continue
            quad(mb, [P3(axis, c, a, za), P3(axis, c, b, za), P3(axis, c, b, zc), P3(axis, c, a, zc)], n, mi)


def reveal(K, axis, c, out, a, b, z0, z1, d, key, sill=None, floor=True):
    """The sides, head and foot of a hole, from the wall's face at c a depth d the way `out`."""
    mb, mi = K.put(key)
    e = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0))
    Q = lambda t, q, z: P3(axis, c + out * q, t, z)                        # noqa: E731
    quad(mb, [Q(a, 0, z0), Q(a, d, z0), Q(a, d, z1), Q(a, 0, z1)], e, mi)
    quad(mb, [Q(b, 0, z0), Q(b, d, z0), Q(b, d, z1), Q(b, 0, z1)], -e, mi)
    quad(mb, [Q(a, 0, z1), Q(b, 0, z1), Q(b, d, z1), Q(a, d, z1)], (0, 0, -1), mi)
    if floor:
        mb, mi = K.put(sill or key)
        quad(mb, [Q(a, 0, z0), Q(b, 0, z0), Q(b, d, z0), Q(a, d, z0)], (0, 0, 1), mi)


def part(K, axis, c, th, t0, t1, z0, z1, holes=(), neg=None, pos=None, zb=None, jamb='white', ends=(False, False), top=False):
    """A partition: both faces, the holes' reveals, its ends where they stand free. holes: (t0, t1, z0, z1[, bare])."""
    W = [(0.0, 99.0, 'white')]
    zb = z0 if zb is None else zb
    face(K, axis, c - th / 2, -1, t0, t1, z0, z1, holes, neg or W, zb)
    face(K, axis, c + th / 2, 1, t0, t1, z0, z1, holes, pos or W, zb)
    for h in holes:
        if len(h) < 5:                                                     # (a hole on the floor: its foot is the floor's own)
            reveal(K, axis, c - th / 2, 1, h[0], h[1], h[2], h[3], th, jamb, floor=h[2] > zb + .02)
    e = Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0))
    for t, s, on in ((t0, -1, ends[0]), (t1, 1, ends[1])):
        if on:
            for h0, h1, key in (pos or W):
                a, b = max(z0, zb + h0), min(z1, zb + h1)
                if b - a > 1e-3:
                    mb, mi = K.put(key)
                    quad(mb, [P3(axis, c - th / 2, t, a), P3(axis, c + th / 2, t, a), P3(axis, c + th / 2, t, b), P3(axis, c - th / 2, t, b)], e * s, mi)
    if top:
        mb, mi = K.put((pos or W)[-1][2])
        quad(mb, [P3(axis, c - th / 2, t0, z1), P3(axis, c + th / 2, t0, z1), P3(axis, c + th / 2, t1, z1), P3(axis, c - th / 2, t1, z1)], Z, mi)


def arch_in(K, axis, c, out, tc, r, zs, d, key='white', n=14):
    """Round head of a window seen from the room: the hole in the wall face is square up to zs + r; the corners are filled in the
    face's plane, the arch's underside goes a depth d outwards."""
    mb, mi = K.put(key)
    fn = nrm(axis, -out)
    p = [(tc - r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
    top = zs + r
    for (a0, z0), (a1, z1) in zip(p, p[1:]):
        quad(mb, [P3(axis, c, a0, z0), P3(axis, c, a1, z1), P3(axis, c, a1, top), P3(axis, c, a0, top)] if abs(z0 - top) > 1e-6 and abs(z1 - top) > 1e-6 else
             [P3(axis, c, a0, z0), P3(axis, c, a1, z1), P3(axis, c, a0 if abs(z1 - top) < 1e-6 else a1, top)], fn, mi)
        m = P3(axis, c + out * d / 2, (a0 + a1) / 2, (z0 + z1) / 2)
        quad(mb, [P3(axis, c, a0, z0), P3(axis, c, a1, z1), P3(axis, c + out * d, a1, z1), P3(axis, c + out * d, a0, z0)],
             P3(axis, c + out * d / 2, tc, zs - .2) - m, mi)


def rounds(cx, cy, r, a0, a1, step=6.0):
    n = max(1, math.ceil((a1 - a0) / step - 1e-6))
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def curved(K, cx, cy, r, a0, a1, z0, z1, inward, bands, zb, step=6.0, holes=()):
    """Cylindrical wall between two angles (degrees). holes: (a0, a1, z0, z1)."""
    cuts = sorted({round(v, 3) for v in [a0, a1, *[h[k] for h in holes for k in (0, 1) if a0 < h[k] < a1]]})
    for u0, u1 in zip(cuts, cuts[1:]):
        hs = [h for h in holes if h[0] < (u0 + u1) / 2 < h[1]]
        zz = sorted({round(min(max(v, z0), z1), 4) for v in [z0, z1, *[h[k] for h in holes for k in (2, 3)], *[zb + b[k] for b in bands for k in (0, 1)]]})
        P = rounds(cx, cy, r, u0, u1, step)
        for za, zc in zip(zz, zz[1:]):
            zm = (za + zc) / 2
            if zc - za < 1e-3 or any(h[2] < zm < h[3] for h in hs):
                continue
            key = next((b[2] for b in bands if zb + b[0] <= zm < zb + b[1]), None)
            if key is None:
                continue
            mb, mi = K.put(key)
            for (xa, ya), (xb, yb) in zip(P, P[1:]):
                n = Vector((cx - (xa + xb) / 2, cy - (ya + yb) / 2, 0)) * (1 if inward else -1)
                quad(mb, [(xa, ya, za), (xb, yb, za), (xb, yb, zc), (xa, ya, zc)], n, mi)


def jambs(K, cx, cy, r0, r1, a, z0, z1, toward, key='white'):
    """The side of an opening in a curved wall: a plane through the axis. toward: +1 = facing growing angles."""
    mb, mi = K.put(key)
    d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
    n = Vector((-d.y, d.x, 0)) * toward
    o = Vector((cx, cy, 0))
    quad(mb, [o + d * r0 + Z * z0, o + d * r1 + Z * z0, o + d * r1 + Z * z1, o + d * r0 + Z * z1], n, mi)


def floor(K, key, x0, y0, x1, y1, z, up=True):
    mb, mi = K.put(key)
    rect_h(mb, min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), z, up, mi)


class Shape:
    """Flat region: outlines and a test for a point (Blender's Python has no shapely); joined, cut and triangulated in cut()."""

    def __init__(self, loops, inside):
        self.loops, self.inside = loops, inside

    def union(self, o):
        return Shape(self.loops + o.loops, lambda x, y: self.inside(x, y) or o.inside(x, y))

    def difference(self, o):
        return Shape(self.loops + o.loops, lambda x, y: self.inside(x, y) and not o.inside(x, y))

    def intersection(self, o):
        return Shape(self.loops + o.loops, lambda x, y: self.inside(x, y) and o.inside(x, y))

    def triangles(self):
        from mathutils.geometry import delaunay_2d_cdt
        P, E = [], []
        for lp in self.loops:
            n = len(P)
            P += [Vector(p) for p in lp]
            E += [(n + i, n + (i + 1) % len(lp)) for i in range(len(lp))]
        V, _, F, *_ = delaunay_2d_cdt(P, E, [], 0, 1e-5)
        out = []
        for f in F:
            p = [V[i] for i in f]
            if abs((p[1] - p[0]).cross(p[2] - p[0])) > 1e-7 and self.inside(sum(q.x for q in p) / 3, sum(q.y for q in p) / 3):
                out.append(p)
        return out


def rect(x0, y0, x1, y1):
    x0, x1, y0, y1 = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return Shape([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], lambda x, y: x0 < x < x1 and y0 < y < y1)


def disc(cx, cy, r, n=72):
    """Regular polygon round a circle's points at multiples of 360 / n degrees."""
    P = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]

    def inside(x, y):
        a, d = math.atan2(y - cy, x - cx) % (2 * math.pi / n) - math.pi / n, math.hypot(x - cx, y - cy)
        return d * math.cos(a) < r * math.cos(math.pi / n)
    return Shape([P], inside)


def sheet(K, key, shape, z, up=True):
    """Level sheet of a Shape."""
    mb, mi = K.put(key)
    for t in shape.triangles():
        quad(mb, [(p.x, p.y, z) for p in t], Z if up else -Z, mi)


# ------------------------------------------------------------------ pictures
def sign(K, key, axis, c, side, tc, zc, w, h=None):
    """A cell of rooms_uv.json on a wall plane, the right way round for whoever looks at that side."""
    tex, u0, v0, u1, v1, asp = UV[key]
    h = h or w / asp
    tl = tc + side * w / 2 if axis == 'x' else tc - side * w / 2
    tr = 2 * tc - tl
    TI._pic_quad(K, tex, axis, c, [(tl, zc - h / 2), (tr, zc - h / 2), (tr, zc + h / 2), (tl, zc + h / 2)], side, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    return h


def fbox(K, mb, axis, c, side, a, b, q0, q1, z0, z1, key):
    """Box on a wall: a..b along it, q0..q1 out of it."""
    p, q = sorted((c + side * q0, c + side * q1))
    if axis == 'x':
        hbox(mb, a, p, z0, b, q, z1, K.pi(key))
    else:
        hbox(mb, p, a, z0, q, b, z1, K.pi(key))


def framed(K, key, axis, c, side, tc, zc, w, frame='black', e=.03, d=.03, h=None):
    h = h or w / UV[key][5]
    fbox(K, K.fix, axis, c, side, tc - w / 2 - e, tc + w / 2 + e, .002, d - .006, zc - h / 2 - e, zc + h / 2 + e, frame)
    for a, b, z0, z1 in ((tc - w / 2 - e, tc + w / 2 + e, zc + h / 2, zc + h / 2 + e), (tc - w / 2 - e, tc + w / 2 + e, zc - h / 2 - e, zc - h / 2),
                         (tc - w / 2 - e, tc - w / 2, zc - h / 2, zc + h / 2), (tc + w / 2, tc + w / 2 + e, zc - h / 2, zc + h / 2)):
        fbox(K, K.fix, axis, c, side, a, b, d - .006, d + .008, z0, z1, frame)
    sign(K, key, axis, c + side * d, side, tc, zc, w, h)


def exit_low(K, axis, c, side, t, z):
    """The small green sign low on a wall."""
    fbox(K, K.fix, axis, c, side, t - .18, t + .18, 0, .03, z - .07, z + .07, 'exit_emit')
    TI.pic(K, 'tin_exit', axis, c + side * .034, side, t, .17, z - .062, z + .062)


# ------------------------------------------------------------------ doors
def leaf_ob(K, name, axis, c, th, a, b, zb, h, lo, style, swing):
    """One door leaf as an object of its own, turning about its hinge (name None: shut for good, part of the fittings)."""
    mb = FB(name, K.mats, K.C) if name else K.fix
    p0, p1 = a + .003, b - .003

    def B(u0, u1, q0, q1, z0, z1, k):
        if axis == 'x':
            hbox(mb, u0, c + q0, z0, u1, c + q1, z1, K.pi(k))
        else:
            hbox(mb, c + q0, u0, z0, c + q1, u1, z1, K.pi(k))
    z0, z1 = zb + .008, zb + h - .004
    grip = p1 - .07 if lo else p0 + .07
    if style['kind'] == 'glass':                                            # frame and one pane
        w = style.get('rail', .055)
        k = style['key']
        B(p0, p0 + w, -.022, .022, z0, z1, k)
        B(p1 - w, p1, -.022, .022, z0, z1, k)
        B(p0 + w, p1 - w, -.022, .022, z0, z0 + w * 1.6, k)
        B(p0 + w, p1 - w, -.022, .022, z1 - w, z1, k)
        G = style.get('pane', 'clear')
        q = .006
        for s in (-1, 1):
            pts = [P3(axis, c + s * q, p0 + w, z0 + w * 1.6), P3(axis, c + s * q, p1 - w, z0 + w * 1.6), P3(axis, c + s * q, p1 - w, z1 - w), P3(axis, c + s * q, p0 + w, z1 - w)]
            quad(mb, pts, nrm(axis, s), K.pi(G))
        if style.get('strip'):                                              # the coloured strip across the pane
            for s in (-1, 1):
                pts = [P3(axis, c + s * (q + .003), p0 + w, zb + 1.02), P3(axis, c + s * (q + .003), p1 - w, zb + 1.02),
                       P3(axis, c + s * (q + .003), p1 - w, zb + 1.18), P3(axis, c + s * (q + .003), p0 + w, zb + 1.18)]
                quad(mb, pts, nrm(axis, s), K.pi(style['strip']))
        for s in (-1, 1):                                                   # long pull
            g = p1 - w - .05 if lo else p0 + w + .05
            q0, q1 = sorted((s * .05, s * .07))
            B(g - .012, g + .012, q0, q1, zb + .85, zb + 1.35, 'inox')
            for zz in (.92, 1.26):
                q0, q1 = sorted((s * .009, s * .05))
                B(g - .008, g + .008, q0, q1, zb + zz, zb + zz + .02, 'inox')
    else:                                                                   # a boarded or steel leaf with raised mouldings
        k, m = style['key'], style.get('mould', style['key'])
        gl = style.get('light')                                             # narrow glass: (width, foot, head) as parts of the leaf
        W = p1 - p0
        if gl:
            m0 = p0 + (W - gl[0]) * (.32 if lo else .68)
            g0, g1, gz0, gz1 = m0, m0 + gl[0], zb + gl[1], zb + gl[2]
            B(p0, g0, -.022, .022, z0, z1, k)
            B(g1, p1, -.022, .022, z0, z1, k)
            B(g0, g1, -.022, .022, z0, gz0, k)
            B(g0, g1, -.022, .022, gz1, z1, k)
            for s in (-1, 1):
                quad(mb, [P3(axis, c + s * .006, g0, gz0), P3(axis, c + s * .006, g1, gz0), P3(axis, c + s * .006, g1, gz1), P3(axis, c + s * .006, g0, gz1)],
                     nrm(axis, s), K.pi(style.get('pane', 'clear')))
        else:
            B(p0, p1, -.022, .022, z0, z1, k)
        for s in (-1, 1):
            q0, q1 = sorted((s * .022, s * .030))
            for za, zc in style.get('panels', ()):
                za, zc, u0, u1, e = zb + za, zb + zc, p0 + .10, p1 - .10, .028
                for r in ((u0, u1, za, za + e), (u0, u1, zc - e, zc), (u0, u0 + e, za + e, zc - e), (u1 - e, u1, za + e, zc - e)):
                    B(r[0], r[1], q0, q1, r[2], r[3], m)
            q0, q1 = sorted((s * .022, s * .055))
            B(grip - .012, grip + .012, q0, q1, zb + .99, zb + 1.03, 'inox')
            g2 = grip - .11 if lo else grip + .11
            q0, q1 = sorted((s * .045, s * .062))
            B(min(grip, g2), max(grip, g2), q0, q1, zb + .995, zb + 1.02, 'inox')
    if name:
        ob = mb.finish(recalc=False)
        h_ = P3(axis, c, a if lo else b, zb)
        ob.data.transform(Matrix.Translation(-h_))
        ob.location = h_
        ob['door_swing'] = swing if lo else -swing


def door(K, axis, c, th, t0, t1, zb, style, name=None, swing=90.0, h=2.1, top=None, leaves=1, hinge_lo=True, frame=None, w=.06, pane='clear', trim=.0):
    """Frame, leaves and the light over them in the hole t0..t1, zb..top. swing > 0: opens toward +y in a wall along x, toward -x in one along y."""
    fk = frame or style.get('frame', style['key'])
    top = top or zb + h + w
    e = th / 2 + .012

    def B(p0, p1, q0, q1, z0, z1, k):
        if axis == 'x':
            hbox(K.fix, p0, c + q0, z0, p1, c + q1, z1, K.pi(k))
        else:
            hbox(K.fix, c + q0, p0, z0, c + q1, p1, z1, K.pi(k))
    B(t0, t0 + w, -e, e, zb, top, fk)
    B(t1 - w, t1, -e, e, zb, top, fk)
    B(t0 + w, t1 - w, -e, e, top - w, top, fk)
    if trim:                                                                # broad architrave on both faces
        for s in (-1, 1):
            q0, q1 = sorted((s * (th / 2 + .001), s * (th / 2 + .025)))
            B(t0 - trim, t0, q0, q1, zb, top + trim, fk)
            B(t1, t1 + trim, q0, q1, zb, top + trim, fk)
            B(t0, t1, q0, q1, top, top + trim, fk)
    if top - w > zb + h + .08:                                             # the light over the door
        B(t0 + w, t1 - w, -e, e, zb + h, zb + h + w, fk)
        for s in (-1, 1):
            quad(K.fix, [P3(axis, c + s * .006, t0 + w, zb + h + w), P3(axis, c + s * .006, t1 - w, zb + h + w), P3(axis, c + s * .006, t1 - w, top - w),
                         P3(axis, c + s * .006, t0 + w, top - w)], nrm(axis, s), K.pi(pane))
    mid = (t0 + t1) / 2
    L = [(t0 + w, t1 - w, hinge_lo)] if leaves == 1 else [(t0 + w, mid, True), (mid, t1 - w, False)]
    for i, (a, b, lo) in enumerate(L):
        leaf_ob(K, f'{name}_{i}' if name else None, axis, c, th, a, b, zb, h, lo, style, swing)


# ------------------------------------------------------------------ stairs
class Lane:
    """A flight's own frame: s along the way up, w across it (x-aligned or y-aligned)."""

    def __init__(self, axis, s0, d, w0, w1):
        self.axis, self.s0, self.d, self.w0, self.w1 = axis, s0, d, min(w0, w1), max(w0, w1)

    def P(self, s, w, z):
        t = self.s0 + self.d * s
        return Vector((t, w, z)) if self.axis == 'x' else Vector((w, t, z))

    def n(self, s=0, w=0, z=0):
        return Vector((s * self.d, w, z)) if self.axis == 'x' else Vector((w, s * self.d, z))

    def box(self, mb, s0, s1, w0, w1, z0, z1, mi):
        a, b = self.P(s0, w0, z0), self.P(s1, w1, z1)
        hbox(mb, a.x, a.y, a.z, b.x, b.y, b.z, mi)


def flight(K, L, z0, nr, rise, tread, keys, slab=.15, ends=None, soffit='white', nose=None, open_sides=(True, True)):
    """nr risers from z0; keys = (tread, riser, side). ends: (width, key): blocks of a darker stone at both ends of every step.
    The top riser is the landing's edge. nose: strip along each tread's edge."""
    tk, rk, sk = keys
    w0, w1 = L.w0, L.w1
    run = (nr - 1) * tread
    zt = z0 + nr * rise
    lanes = [(w0, w1, tk, rk)] if not ends else [(w0, w0 + ends[0], ends[1], ends[1]), (w0 + ends[0], w1 - ends[0], tk, rk), (w1 - ends[0], w1, ends[1], ends[1])]
    for i in range(nr):
        s, za, zb = i * tread, z0 + i * rise, z0 + (i + 1) * rise
        for a, b, t_, r_ in lanes:
            mb, mi = K.put(r_)
            quad(mb, [L.P(s, a, za), L.P(s, b, za), L.P(s, b, zb), L.P(s, a, zb)], L.n(s=-1), mi)
            if i < nr - 1:
                mb, mi = K.put(t_)
                quad(mb, [L.P(s, a, zb), L.P(s, b, zb), L.P(s + tread, b, zb), L.P(s + tread, a, zb)], Z, mi)
        if nose and i < nr - 1:
            L.box(K.walls, s + .03, s + .065, w0 + (ends[0] if ends else .04), w1 - (ends[0] if ends else .04), zb - .002, zb + .004, K.pi(nose))
    lo = lambda s: z0 - slab + (zt - z0 - rise) * s / run                   # noqa: E731
    mb, mi = K.put(soffit)
    quad(mb, [L.P(0, w0, lo(0)), L.P(0, w1, lo(0)), L.P(run, w1, lo(run)), L.P(run, w0, lo(run))], L.n(s=1, z=-2), mi)
    quad(mb, [L.P(run, w0, lo(run)), L.P(run, w1, lo(run)), L.P(run, w1, zt - .149), L.P(run, w0, zt - .149)], L.n(s=1), mi)     # up to the landing's underside
    mb, mi = K.put(sk)
    quad(mb, [L.P(0, w0, lo(0)), L.P(0, w1, lo(0)), L.P(0, w1, z0), L.P(0, w0, z0)], L.n(s=-1), mi)
    for w, sg, on in ((w0, -1, open_sides[0]), (w1, 1, open_sides[1])):
        if not on:
            continue
        for i in range(nr - 1):
            a, b, z = i * tread, (i + 1) * tread, z0 + (i + 1) * rise
            quad(mb, [L.P(a, w, lo(a)), L.P(b, w, lo(b)), L.P(b, w, z), L.P(a, w, z)], L.n(w=sg), mi)


def flight_rail(K, L, w, z0, nr, rise, tread, kind='bars5', key='inox', h=.92, tail=(0.0, 0.0)):
    """Rail beside a flight at w. bars5: posts with five pipes along the slope; stakes: upright bars between two pipes."""
    fx, mi = K.bars, K.pi(key)
    run = (nr - 1) * tread
    f = lambda s: z0 + rise + (nr - 1) * rise * s / run                     # noqa: E731  (the noses' line)
    a, b = -tail[0], run + tail[1]
    zz = lambda s: f(min(max(s, 0), run))                                   # noqa: E731
    fx.cyl(L.P(0, w, f(0) + h), L.P(run, w, f(run) + h), .025, mat=mi, seg=10)
    for s0, s1 in ((a, 0), (run, b)):
        if s1 - s0 > .02:
            fx.cyl(L.P(s0, w, zz(s0) + h), L.P(s1, w, zz(s1) + h), .025, mat=mi, seg=10)
    posts = [0.06, run * .5, run - .02] if kind == 'bars5' else [0.06, run - .02]
    for s in posts:
        k = min(int(s / tread), nr - 2)
        fx.cyl(L.P(s, w, z0 + (k + 1) * rise), L.P(s, w, f(s) + h), .021, mat=mi, seg=10)
    if kind == 'bars5':
        for q in range(1, 6):
            fx.cyl(L.P(.06, w, f(.06) + h * q / 6 - .02), L.P(run - .02, w, f(run - .02) + h * q / 6 - .02), .010, mat=mi, seg=6)
    else:
        for q in (.16, h - .14):
            fx.cyl(L.P(.06, w, f(.06) + q), L.P(run - .02, w, f(run - .02) + q), .012, mat=mi, seg=6)
        n = round(run / .14)
        for i in range(1, n):
            s = .06 + (run - .08) * i / n
            fx.cyl(L.P(s, w, f(s) + .16), L.P(s, w, f(s) + h - .14), .008, mat=mi, seg=6)


def level_rail(K, pts, z, h=1.05, kind='bars5', key='inox'):
    """Rail along level edges, points (x, y)."""
    fx, mi = K.bars, K.pi(key)
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        a, b = Vector((*a, z)), Vector((*b, z))
        L = (b - a).length
        fx.cyl(a + Z * h, b + Z * h, .025, mat=mi, seg=10)
        n = max(1, round(L / 1.3))
        for k in range(0 if i == 0 else 1, n + 1):
            p = a + (b - a) * k / n
            fx.cyl(p, p + Z * h, .021, mat=mi, seg=10)
        if kind == 'bars5':
            for q in range(1, 6):
                fx.cyl(a + Z * h * q / 6, b + Z * h * q / 6, .010, mat=mi, seg=6)
        else:
            for q in (.12, h - .14):
                fx.cyl(a + Z * q, b + Z * q, .012, mat=mi, seg=6)
            m = round(L / .14)
            for k in range(1, m):
                p = a + (b - a) * k / m
                fx.cyl(p + Z * .12, p + Z * (h - .14), .008, mat=mi, seg=6)


# ------------------------------------------------------------------ lamps
def lamp(K, x, y, zc, L=1.2, W=.3, power=20.0, along='x', body='lamp_body', sunk=False):
    """Flat LED panel at the ceiling with its light."""
    a, b = (L / 2, W / 2) if along == 'x' else (W / 2, L / 2)
    d = .012 if sunk else .045
    e = .015
    fx = K.fix
    fx.box(x - a - e, y - b - e, zc - d, x + a + e, y - b, zc, K.pi(body))
    fx.box(x - a - e, y + b, zc - d, x + a + e, y + b + e, zc, K.pi(body))
    fx.box(x - a - e, y - b, zc - d, x - a, y + b, zc, K.pi(body))
    fx.box(x + a, y - b, zc - d, x + a + e, y + b, zc, K.pi(body))
    rect_h(fx, x - a, y - b, x + a, y + b, zc - d * .6, False, K.pi('lamp'))
    if power:
        K.light((x, y, zc - d - .012), 2 * a, 2 * b, power)


def pair(K, x, y, zc, L=1.4, power=26.0, along='x', gap=.34):
    """Two slim lamps side by side with one light (the library's reading rooms)."""
    for s in (-1, 1):
        lamp(K, x + (0 if along == 'x' else s * gap / 2), y + (s * gap / 2 if along == 'x' else 0), zc, L, .13, 0, along, sunk=True)
    K.light((x, y, zc - .025), *((L, gap + .13) if along == 'x' else (gap + .13, L)), power)


def spot(K, x, y, zc, power=0.0, r=.06):
    K.fix.cyl((x, y, zc - .012), (x, y, zc), r + .012, mat=K.pi('lamp_body'), seg=14)
    K.fix.cyl((x, y, zc - .014), (x, y, zc - .010), r, mat=K.pi('lamp'), seg=14)
    if power:
        K.light((x, y, zc - .02), 2 * r, 2 * r, power, disk=True)


def ring_lamp(K, cx, cy, zc, r0, r1, a0=0.0, a1=360.0, step=6.0, power=0.0):
    """Curved light slot: glowing strip between two radii, a small upstand on both sides."""
    A, B = rounds(cx, cy, r0, a0, a1, step), rounds(cx, cy, r1, a0, a1, step)
    fx, mi = K.fix, K.pi('lamp')
    for (p, q), (s, t) in zip(zip(A, A[1:]), zip(B, B[1:])):
        quad(fx, [(*p, zc - .012), (*q, zc - .012), (*t, zc - .012), (*s, zc - .012)], (0, 0, -1), mi)
        for (u, v), sg in (((p, q), -1), ((s, t), 1)):
            n = Vector(((u[0] + v[0]) / 2 - cx, (u[1] + v[1]) / 2 - cy, 0)) * sg
            quad(fx, [(*u, zc - .012), (*v, zc - .012), (*v, zc), (*u, zc)], n, K.pi('lamp_body'))
    if power:
        n = max(1, round((a1 - a0) / 30))
        for i in range(n):
            a = math.radians(a0 + (a1 - a0) * (i + .5) / n)
            r = (r0 + r1) / 2
            K.light((cx + r * math.cos(a), cy + r * math.sin(a), zc - .03), r1 - r0, math.radians((a1 - a0) / n) * r * .9, power / n, rot=(0, 0, a))


# ------------------------------------------------------------------ windows
def curtain(K, axis, c, side, a, b, z0, z1, key, amp=.045, step=.055, rail=None):
    """Cloth in folds, both faces (its two sheets 6 mm apart)."""
    n = max(4, round((b - a) / step))
    P = []
    for i in range(n + 1):
        t = a + (b - a) * i / n
        q = .10 + amp * math.sin(i * math.pi / 2 + .4 * math.sin(i * 1.7)) * (1 + .3 * math.sin(i * 2.3))
        P.append((t, q))
    mb, mi = K.bars, K.pi(key)
    for s in (1, -1):
        for (t0, q0), (t1, q1) in zip(P, P[1:]):
            o = .003 * s
            f = mb.bm.faces.new([mb.bm.verts.new(P3(axis, c + side * (q + o), t, z)) for t, q, z in ((t0, q0, z0), (t1, q1, z0), (t1, q1, z1), (t0, q0, z1))])
            f.material_index, f.smooth = mi, False
            f.normal_update()
            if f.normal.dot(nrm(axis, side)) * s < 0:
                f.normal_flip()
    if rail:
        p, q = P3(axis, c + side * .10, rail[0], z1 + .02), P3(axis, c + side * .10, rail[1], z1 + .02)
        K.bars.cyl(p, q, .014, mat=K.pi('inox'), seg=6)


def radiator(K, axis, c, side, a, b, z0, h=.62, key='radiator', d=.10, step=.075):
    """Column radiator before a wall."""
    n = max(3, round((b - a) / step))
    s = (b - a) / n
    for i in range(n):
        t = a + s * i
        fbox(K, K.fix, axis, c, side, t + s * .12, t + s * .88, .05, .05 + d, z0 + .05, z0 + h - .05, key)
        fbox(K, K.fix, axis, c, side, t, t + s, .07, .03 + d, z0, z0 + .05, key)
        fbox(K, K.fix, axis, c, side, t, t + s, .07, .03 + d, z0 + h - .05, z0 + h, key)


# ------------------------------------------------------------------ furniture (templates round the origin, on the floor)
def tpl(K, name, fn):
    key = (K.prefix, name)
    if key not in _T:
        mb = FB('_t', [], None)
        fn(mb)
        import bmesh
        bmesh.ops.recalc_face_normals(mb.bm, faces=list(mb.bm.faces))
        mb.bm.verts.index_update()
        _T[key] = ([v.co.copy() for v in mb.bm.verts], [([v.index for v in f.verts], f.material_index, f.smooth) for f in mb.bm.faces])
        mb.bm.free()
    return _T[key]


_T = {}
stamp = CI.stamp


def tube(mb, pts, r, mi, seg=6):
    for a, b in zip(pts, pts[1:]):
        mb.cyl(a, b, r, mat=mi, seg=seg)


def ply_chair(K, wood='maple', leg='tube'):
    """Bent maple seat with a handle hole in the back, black tube legs (reading_area.jpg). Faces -y (the sitter looks that way)."""
    def fn(mb):
        m, t = K.pi(wood), K.pi(leg)
        prof = [(-.22, .425, .195), (-.20, .445, .20), (-.05, .435, .205), (.10, .43, .205), (.165, .445, .20), (.20, .50, .195), (.215, .60, .195),
                (.235, .72, .195), (.250, .79, .19)]
        th = .012
        for (y0, z0, w0), (y1, z1, w1) in zip(prof, prof[1:]):
            d = Vector((0, y1 - y0, z1 - z0)).normalized()
            n = Vector((0, -d.z, d.y)) * th
            hole = z0 > .70                                                 # the handle hole: two cheeks and a rim over it
            for a, b in (((-1, -.32), (.32, 1)) if hole else ((-1, 1),)):
                v = [Vector((w0 * a, y0, z0)), Vector((w0 * b, y0, z0)), Vector((w1 * b, y1, z1)), Vector((w1 * a, y1, z1))]
                w = [p + n for p in v]
                V = [mb.bm.verts.new(p) for p in v + w]
                for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                    f = mb.bm.faces.new([V[i] for i in q])
                    f.material_index = m
        mb.bar((-.185, .256, .806), (.185, .256, .806), .013, .034, m)
        for s in (-1, 1):
            x = s * .165
            tube(mb, [(s * .20, -.20, 0), (x, -.15, .425), (x, .13, .425), (s * .20, .24, 0)], .010, t, 6)
        mb.cyl((-.165, -.12, .418), (.165, -.12, .418), .009, mat=t, seg=6)
        mb.cyl((-.165, .10, .418), (.165, .10, .418), .009, mat=t, seg=6)
    return tpl(K, 'ply_' + wood, fn)


def frame_table(K, L=1.4, W=.8, h=.75, top='maple', leg='tube'):
    """Maple top on two black steel frames (reading_area.jpg, blog)."""
    def fn(mb):
        t = K.pi(leg)
        mb.box(-L / 2, -W / 2, h - .028, L / 2, W / 2, h, K.pi(top))
        for s in (-1, 1):
            x = s * (L / 2 - .10)
            for y in (-W / 2 + .06, W / 2 - .06):
                mb.box(x - .022, y - .022, 0, x + .022, y + .022, h - .028, t)
            mb.box(x - .022, -W / 2 + .082, 0, x + .022, W / 2 - .082, .03, t)
            mb.box(x - .022, -W / 2 + .082, h - .068, x + .022, W / 2 - .082, h - .028, t)
        for y in (-W / 2 + .06, W / 2 - .06):
            mb.box(-L / 2 + .122, y - .015, h - .068, L / 2 - .122, y + .015, h - .028, t)
    return tpl(K, f'ft_{L}_{W}_{h}_{top}', fn)


def seat(K, x, y, z, face):
    """A place to sit: face = the way one looks (radians from +x)."""
    K.seats.append([round(x, 3), round(y, 3), round(z, 3), round(face, 4)])


def chair(K, x, y, z, face, wood='maple', jitter=True):
    a = face + math.pi / 2                                                  # the model looks along -y
    if jitter:
        a += rng.uniform(-.09, .09)
    stamp(K.furn, ply_chair(K, wood), (x, y, z), a)
    seat(K, x, y, z, face)


def table_set(K, x, y, z, along='x', n=3, L=2.4, W=1.2, both=True, out=.30):
    """A reading table with chairs on both long sides."""
    a = 0 if along == 'x' else math.pi / 2
    stamp(K.furn, frame_table(K, L, W), (x, y, z), a)
    for s in ((-1, 1) if both else (1,)):
        for i in range(n):
            t = (i + .5 - n / 2) * L / n * .94
            q = s * (W / 2 + out - .10)
            px, py = (x + t, y + q) if along == 'x' else (x + q, y + t)
            f = -s * math.pi / 2 if along == 'x' else (math.pi if s > 0 else 0.0)
            chair(K, px + rng.uniform(-.02, .02), py + rng.uniform(-.03, .03), z, f)


BOOKS = [f'bk{i}' for i in range(12)]
BOOK_COL = [(.62, .60, .55), (.50, .47, .40), (.10, .16, .30), (.33, .06, .05), (.07, .20, .17), (.70, .67, .60), (.22, .22, .24), (.05, .24, .42),
            (.52, .30, .08), (.30, .34, .40), (.62, .14, .08), (.12, .10, .10)]


def book_mats(m):
    return {f'bk{i}': m(f'bk{i}', c, rough=.7) for i, c in enumerate(BOOK_COL)}


def books(K, mb, axis, c, side, t0, t1, z, h, depth=.20, full=.92, label=False, big=False):
    """A row of books as a skyline: every spine, its top and the step to its neighbour (nothing that cannot be seen)."""
    t = t0 + .012
    end = t0 + (t1 - t0) * (full if full < 1 else 1) - .012
    n, e = nrm(axis, side), (Vector((1, 0, 0)) if axis == 'x' else Vector((0, 1, 0)))
    run, hh, q = 0, 0, 0
    prev = 0.0
    while t < end - .02:
        if run <= 0:                                                        # a set: a few volumes alike
            run = rng.choice((1, 1, 1, 2, 3, 3, 5, 8))
            k = K.pi(rng.choice(BOOKS))
            hh = h * rng.uniform(.62, .90)
            w = rng.uniform(.030, .062) if big else rng.uniform(.018, .048)
            q = depth - rng.uniform(.0, .035)
        run -= 1
        t2 = min(t + w, end)
        Q = lambda u, d, zz: P3(axis, c + side * d, u, zz)                 # noqa: E731,B023
        quad(mb, [Q(t, q, z), Q(t2, q, z), Q(t2, q, z + hh), Q(t, q, z + hh)], n, k)
        quad(mb, [Q(t, .02, z + hh), Q(t2, .02, z + hh), Q(t2, q, z + hh), Q(t, q, z + hh)], Z, K.pi('paper'))
        if hh > prev + .002:
            quad(mb, [Q(t, .02, z + prev), Q(t, q, z + prev), Q(t, q, z + hh), Q(t, .02, z + hh)], -e, k)
        elif hh < prev - .002:
            quad(mb, [Q(t, .02, z + hh), Q(t, q, z + hh), Q(t, q, z + prev), Q(t, .02, z + prev)], e, last)       # noqa: F821
        if label and t2 - t > .02:                                          # the white shelf mark at the spine's foot
            quad(mb, [Q(t + .003, q + .0015, z + .03), Q(t2 - .003, q + .0015, z + .03), Q(t2 - .003, q + .0015, z + .065), Q(t + .003, q + .0015, z + .065)], n, K.pi('label'))
        prev, last = hh, k                                                  # noqa: F841
        t = t2
        if rng.random() < .035:
            quad(mb, [Q(t2, .02, z), Q(t2, q, z), Q(t2, q, z + hh), Q(t2, .02, z + hh)], e, k)
            prev = 0.0
            t += rng.uniform(.04, .14)
    if prev:
        quad(mb, [Q(t, .02, z), Q(t, q, z), Q(t, q, z + prev), Q(t, .02, z + prev)], e, last)                      # noqa: F821


def shelf_run(K, axis, c, t0, n, z, wood='maple', H=2.05, levels=6, both=True, side=1, depth=.24, unit=.90, plates=(), full=(.55, .97), end_key=None):
    """Library shelving, n units along the axis from t0: boards 2 cm, books on both sides. plates: letters for the plates at its ends."""
    mb = K.furn
    mi = K.pi(wood)
    e = .022
    D0, D1 = (-depth, depth) if both else ((0.0, depth) if side > 0 else (-depth, 0.0))

    def B(a, b, q0, q1, z0, z1, k=mi):
        (hbox(mb, a, c + q0, z0, b, c + q1, z1, k) if axis == 'x' else hbox(mb, c + q0, a, z0, c + q1, b, z1, k))
    L = n * unit
    for i in range(n + 1):
        t = t0 + i * unit
        B(t - e / 2, t + e / 2, D0, D1, z, z + H)
    step = (H - .10) / levels
    for i in range(n):
        a, b = t0 + i * unit + e / 2, t0 + (i + 1) * unit - e / 2
        B(a, b, D0 + .02, D1 - .02, z, z + .078)
        for k in range(levels + 1):
            zz = z + .08 + k * step
            B(a, b, D0 + .004, D1 - .004, zz, zz + .02)
        if both:
            B(a, b, -.006, .006, z + .10, z + H - .03)
        else:
            q = 0.0
            B(a, b, *sorted((q + side * .002, q + side * .012)), z + .10, z + H - .03)
        for s in ((-1, 1) if both else (side,)):
            for k in range(levels):
                if rng.random() < .03:
                    continue
                zz = z + .08 + k * step + .021
                books(K, mb, axis, c + s * (0 if both else .0), s, a, b, zz, step - .035, depth - .03, rng.uniform(*full), label=True)
    ax2 = 'y' if axis == 'x' else 'x'
    for t, s, key in ((t0 - e / 2, -1, plates[0] if plates else None), (t0 + L + e / 2, 1, plates[1] if len(plates) > 1 else None)):
        if key:                                                            # blue plate standing out over the end
            q = c + (D0 + D1) / 2
            fbox(K, K.fix, ax2, t, s, q - .115, q + .115, .002, .016, z + H - .34, z + H - .11, 'white')
            sign(K, f'cls_{key}', ax2, t + s * .018, s, q, z + H - .225, .21)


def glazed_case(K, axis, c, side, t0, n, z, wood='rosewood', unit=1.0, H=2.2, D=.38, dress=True):
    """Bookcase in the old style: glazed doors above, boarded ones below, a moulded top (guoxue_room.jpg). Its back stands at c."""
    mb, mi, dk = K.furn, K.pi(wood), K.pi('rosewood_d')

    def B(a, b, q0, q1, z0, z1, k=mi):
        p, q = sorted((c + side * q0, c + side * q1))
        (hbox(mb, a, p, z0, b, q, z1, k) if axis == 'x' else hbox(mb, p, a, z0, q, b, z1, k))
    L = n * unit
    B(t0 - .03, t0 + L + .03, 0, D + .04, z + H - .07, z + H)
    B(t0 - .015, t0 + L + .015, 0, D + .02, z + H - .12, z + H - .07)
    B(t0, t0 + L, .0, D, z, z + .10)
    zc = z + .72                                                            # the lower cupboard's top
    B(t0, t0 + L, 0, .015, z + .10, z + H - .12, dk)
    for i in range(n + 1):
        t = t0 + i * unit
        B(max(t - .025, t0), min(t + .025, t0 + L), .015, D, z + .10, z + H - .12)
    for i in range(n):
        a, b = t0 + i * unit + .025, t0 + (i + 1) * unit - .025
        m = (a + b) / 2
        B(a, b, .015, D, zc - .03, zc)
        for u0, u1 in ((a, m), (m, b)):
            u0, u1 = u0 + .003, u1 - .003
            B(u0, u1, D - .03, D - .006, z + .105, zc - .034)                # boarded door, a raised panel
            B(u0 + .07, u1 - .07, D - .006, D + .004, z + .20, zc - .12, dk)
            for r in ((u0, u0 + .045, zc + .004, z + H - .124), (u1 - .045, u1, zc + .004, z + H - .124), (u0 + .045, u1 - .045, zc + .004, zc + .05),
                      (u0 + .045, u1 - .045, z + H - .17, z + H - .124)):
                B(r[0], r[1], D - .03, D - .006, r[2], r[3])
            ps = [P3(axis, c + side * (D - .018), t, zz) for t, zz in ((u0 + .045, zc + .05), (u1 - .045, zc + .05), (u1 - .045, z + H - .17), (u0 + .045, z + H - .17))]
            quad(mb, ps, nrm(axis, side), K.pi('clear'))
        for s in (-1, 1):                                                   # brass pulls
            B(m + s * .03 - .006, m + s * .03 + .006, D - .006, D + .012, z + 1.30, z + 1.42, K.pi('brass'))
            B(m + s * .03 - .006, m + s * .03 + .006, D - .006, D + .012, z + .42, z + .50, K.pi('brass'))
        for k in range(4):
            zz = zc + (H - .12 - .72) * k / 4
            if k:
                B(a, b, .015, D - .035, zz, zz + .018)
            if dress:
                books(K, mb, axis, c + side * .015, side, a, b, zz + .019, .30, D - .10, rng.uniform(.8, .99), big=True)


def pot_plant(K, x, y, z, H=1.5, r=.34, pot='jar_dark', saucer='brick_red', leaves=230, bow=False):
    """The entrance hall's tall schefflera: a glazed jar on a red saucer, hand-shaped leaves in a cone (blog2017_11.jpg)."""
    f = K.furn
    f.cyl((x, y, z), (x, y, z + .025), r * .72, mat=K.pi(saucer), seg=20, r2=r * .80)
    f.cyl((x, y, z + .025), (x, y, z + .16), r * .42, mat=K.pi(pot), seg=16, r2=r * .66)
    f.cyl((x, y, z + .16), (x, y, z + .32), r * .66, mat=K.pi(pot), seg=16, r2=r * .52)
    f.cyl((x, y, z + .32), (x, y, z + .345), r * .56, mat=K.pi(pot), seg=16)
    f.cyl((x, y, z + .345), (x, y, z + .35), r * .48, mat=K.pi('soil'), seg=12)
    f.cyl((x, y, z + .34), (x, y, z + H - .15), .018, mat=K.pi('bark'), seg=6)
    for i in range(leaves):
        q = (i + .5) / leaves
        zz = z + .42 + (H - .5) * q ** 1.1
        R = r * (1.12 - .80 * q) * rng.uniform(.55, 1.05)
        a = i * 2.39996 + rng.uniform(-.3, .3)
        p = Vector((x + R * math.cos(a), y + R * math.sin(a), zz))
        for k in range(5):                                                  # one hand of five leaflets
            b = a + (k - 2) * .62
            d = Vector((math.cos(b), math.sin(b), -.55 - .12 * abs(k - 2) + rng.uniform(-.15, .15))).normalized()
            L = .078 * rng.uniform(.8, 1.15) * (1 - .10 * abs(k - 2))
            s = Vector((-math.sin(b), math.cos(b), 0)) * L * .20
            m = p + d * L * .5 + Vector((0, 0, L * .10))
            CI.leaf4(f, p, m - s, p + d * L, m + s, K.pi('green_d' if (i + k) % 3 else 'green'))
    if bow:
        c = Vector((x, y, z + H * .80))
        for s in (-1, 1):
            for dx, dz in ((.10, .03), (.05, -.16)):
                f.box(c.x - .012, c.y + s * dx - .035, c.z + dz - .03, c.x + .012, c.y + s * dx + .035, c.z + dz + .03, K.pi('red'))


def small_plant(K, x, y, z, r=.16):
    CI.plant(K, x, y, z, r, 'pot', 22)
