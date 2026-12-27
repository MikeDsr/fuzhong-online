"""佳賢圖書館 — the library, modelled from the owner's photos (sent in chat; to be saved in refs/library/).

What the photos show (entrance front, facing east to 五彩广场):
  - red-orange brick, running bond; a split-face grey granite base ~1.5 m high with a light cap;
  - tall round-arched windows (~2 m wide, sill ~1.75 m, head ~7.6 m) with dark frames, 2 columns x
    4 rows + a fan in the arch; a raised brick arch ring around each head; brick piers between the
    windows with white stone impost blocks at the springing line; plain brick parapet (~10.2 m);
  - the entrance: a projecting brick frame (~7 m wide, ~8.7 m high, deep soffit), inside it a thick
    brick round arch whose band runs down to the ground, a short vaulted tunnel, the dark plaque
    博學篤志 at the springing line, a glass fan above and glass doors below, granite steps (9) with
    dark side cheeks rising ~1.5 m to the doors;
  - 佳賢圖書館 in raised metal letters on the wall above the frame;
  - a tall cylinder behind the north end, clad in vertical timber slats.
Footprint from site.json (tushuguan, moved west by the owner's correction); the arc on the plan is the
cylinder (fitted: r ~7.0 m).
Since 2026-12-26 one can go in: the walls have real holes, the glass lets the view out (not in), the doors open; the plan is
library_plan.py, the inside library_in.py. Main block, side door, roof terrace and the cylinder's top follow the 2017 photo blog
(refs/library_in/blog2017_*.jpg). GUESSES: see library_plan.py; the north end face, the plaque's script (隶书 instead of the real 篆书).
"""
import math
import bmesh
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj
import plaza
import library_plan as LP

Z = Vector((0, 0, 1))
H = 10.2              # parapet top
BASE = 1.5            # granite base / floor level
WIN_W, SILL, SPRING = 2.0, 1.75, 6.6
T_WALL = 0.45
FONT_NAME = 'C:/Windows/Fonts/FZSTK.TTF'      # 方正舒体 (closest installed calligraphy)


class Face:
    """Wall plane: P(a, z, d) = origin + A*a + n*d + Z*z (d > 0 = outside). n = A x Z, so a runs to
    the right of someone looking at the wall from outside, and (A, Z, n) is right-handed."""

    def __init__(self, o, A, length):
        self.o, self.A, self.L = Vector((o[0], o[1], 0)), Vector((A[0], A[1], 0)).normalized(), length
        self.n = self.A.cross(Z)

    def P(self, a, z, d=0.0):
        return self.o + self.A * a + self.n * d + Z * z


def fbox(mb, F, a0, a1, z0, z1, d0, d1, m=0):
    if a1 - a0 < 1e-4 or z1 - z0 < 1e-4 or d1 - d0 < 1e-4:
        return
    c = F.P((a0 + a1) / 2, (z0 + z1) / 2, (d0 + d1) / 2)
    M = Matrix.Identity(4)
    for i, v in enumerate((F.A * (a1 - a0), Z * (z1 - z0), F.n * (d1 - d0))):
        for r in range(3):
            M[r][i] = v[r]
    M[0][3], M[1][3], M[2][3] = c
    mb.boxm(M, m)


def fprism(mb, F, pts, d0, d1, m=0):
    """Closed prism of a polygon given in (a, z), between depths d0 and d1."""
    bm = mb.bm
    area = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
    if area < 0:
        pts = pts[::-1]                                 # CCW in (a, z): front face = +n
    va = [bm.verts.new(F.P(a, z, d0)) for a, z in pts]
    vb = [bm.verts.new(F.P(a, z, d1)) for a, z in pts]
    fs = [bm.faces.new(va[::-1]), bm.faces.new(vb)]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        fs.append(bm.faces.new((va[i], va[j], vb[j], vb[i])))
    for f in fs:
        f.material_index = m


def face2(mb, pts, m=0):
    """Open surface piece (reveals, vaults, glass): both windings, so it is lit from either side."""
    bm = mb.bm
    for q in (pts, pts[::-1]):
        f = bm.faces.new([bm.verts.new(v) for v in q])
        f.material_index = m


def out1(mb, F, pts, m=0):
    """One sheet seen from outside only (glass: from the rooms one looks through its back)."""
    a = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    f = mb.bm.faces.new([mb.bm.verts.new(v) for v in (pts if a.dot(F.n) > 0 else pts[::-1])])
    f.material_index = m


def arc(ac, zs, r, n=16, a_from=math.pi, a_to=0.0):
    return [(ac + r * math.cos(a_from + (a_to - a_from) * k / n), zs + r * math.sin(a_from + (a_to - a_from) * k / n))
            for k in range(n + 1)]


def wall_with_windows(W, F, wins, z0, z1, d0, d1, m=0, ring=True):
    """Brick wall with round-arched holes (centres in wins, width WIN_W). Spandrels as prisms."""
    r = WIN_W / 2
    top = SPRING + r
    holes = sorted((c - r, c + r) for c in wins)
    cur = 0.0
    for h0, h1 in holes:
        fbox(W, F, cur, h0, z0, z1, d0, d1, m)
        fbox(W, F, h0, h1, z0, SILL, d0, d1, m)
        fbox(W, F, h0, h1, top, z1, d0, d1, m)
        c = (h0 + h1) / 2
        for side in (-1, 1):                           # spandrel above each half of the arch
            pts = arc(c, SPRING, r, 8, math.pi if side < 0 else 0.0, math.pi / 2)
            corner = (c + side * r, top)
            fprism(W, F, pts + [corner] if side < 0 else [corner] + pts[::-1], d0, d1, m)
        cur = h1
    fbox(W, F, cur, F.L, z0, z1, d0, d1, m)


def window(W, T, G, Fr, F, c, d_glass=-0.28, depth=T_WALL):
    """Reveals, glass, frames, sill and raised arch ring of one arched window at centre c."""
    r = WIN_W / 2
    # reveals (brick) from the wall face to the glass
    fbox(W, F, c - r, c - r + 0.001, SILL, SPRING, d_glass, 0)
    fbox(W, F, c + r - 0.001, c + r, SILL, SPRING, d_glass, 0)
    pts = arc(c, SPRING, r, 16)
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        face2(W, [F.P(a0, z0, d_glass), F.P(a1, z1, d_glass), F.P(a1, z1, 0), F.P(a0, z0, 0)])
    # glass
    out1(G, F, [F.P(c - r, SILL, d_glass), F.P(c + r, SILL, d_glass), F.P(c + r, SPRING, d_glass), F.P(c - r, SPRING, d_glass)])
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        out1(G, F, [F.P(c, SPRING, d_glass), F.P(a1, z1, d_glass), F.P(a0, z0, d_glass)])
    # frames: outer, middle mullion, transoms, arch ring + radial bars
    dg0, dg1 = d_glass + 0.005, d_glass + 0.07
    fw = 0.07
    fbox(Fr, F, c - r, c - r + fw, SILL, SPRING, dg0, dg1)
    fbox(Fr, F, c + r - fw, c + r, SILL, SPRING, dg0, dg1)
    fbox(Fr, F, c - r, c + r, SILL, SILL + fw, dg0, dg1)
    fbox(Fr, F, c - 0.03, c + 0.03, SILL, SPRING + r, dg0, dg1)
    for k in range(1, 4):
        z = SILL + (SPRING - SILL) * k / 4
        fbox(Fr, F, c - r, c + r, z - 0.03, z + 0.03, dg0, dg1)
    fbox(Fr, F, c - r, c + r, SPRING - 0.04, SPRING + 0.04, dg0, dg1)
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        Fr.bar(F.P(a0, z0, (dg0 + dg1) / 2), F.P(a1, z1, (dg0 + dg1) / 2), 0.065, 0.08)
    for ang in (math.pi * 0.25, math.pi * 0.75):
        e = (c + r * math.cos(ang), SPRING + r * math.sin(ang))
        Fr.bar(F.P(c, SPRING, (dg0 + dg1) / 2), F.P(*e, (dg0 + dg1) / 2), 0.05, 0.06)
    # stone sill
    fbox(T, F, c - r - 0.06, c + r + 0.06, SILL - 0.1, SILL, d_glass, 0.07)
    # raised brick arch ring around the head
    outer = arc(c, SPRING, r + 0.25, 16)
    inner = arc(c, SPRING, r, 16)
    fprism(W, F, outer + inner[::-1], 0.0, 0.06)


def facade(W, S, T, G, Fr, F, wins, piers, z_top=H, base=True):
    """One brick façade: stone base, wall with arched windows, piers with white imposts, cornice."""
    if base:
        fbox(S, F, 0, F.L, 0, BASE, -T_WALL, 0.08)
        fbox(T, F, -0.02, F.L + 0.02, BASE, BASE + 0.08, -T_WALL, 0.11)
    wall_with_windows(W, F, wins, BASE + 0.08 if base else 0.0, z_top, -T_WALL, 0.0)
    for c in wins:
        window(W, T, G, Fr, F, c)
    for pc in piers:
        fbox(W, F, pc - 0.35, pc + 0.35, BASE + 0.08, z_top - 0.5, 0.0, 0.16)
        fbox(T, F, pc - 0.32, pc + 0.32, SPRING - 0.18, SPRING + 0.1, 0.16, 0.27)   # white impost
        fbox(T, F, pc - 0.26, pc + 0.26, SPRING - 0.3, SPRING - 0.18, 0.16, 0.22)
    fbox(W, F, 0, F.L, z_top - 0.5, z_top - 0.3, 0.0, 0.14)                          # brick cornice band
    fbox(T, F, -0.05, F.L + 0.05, z_top, z_top + 0.07, -T_WALL - 0.05, 0.05)            # coping


def bays(a0, a1, n):
    w = (a1 - a0) / n
    return [a0 + w * (i + 0.5) for i in range(n)], [a0 + w * i for i in range(n + 1)]


def glass_leaves(name, F, a0, a1, z0, h, d, glass, frame, C, swing=88.0):
    """A pair of glazed door leaves in the plane at depth d, hinged at a0 and a1, opening outwards."""
    mid = (a0 + a1) / 2
    for i, (p, q, hinge) in enumerate(((a0, mid - 0.004, a0), (mid + 0.004, a1, a1))):
        g, w = MB(f'{name}_{i}', [frame, glass], C), 0.07
        for r in ((p, p + w, 0.01, h), (q - w, q, 0.01, h), (p + w, q - w, 0.01, 0.13), (p + w, q - w, h - w, h)):
            fbox(g, F, r[0], r[1], z0 + r[2], z0 + r[3], d - 0.025, d + 0.025)
        out1(g, F, [F.P(p + w, z0 + 0.13, d), F.P(q - w, z0 + 0.13, d), F.P(q - w, z0 + h - w, d), F.P(p + w, z0 + h - w, d)], 1)
        e = q - w - 0.05 if i == 0 else p + w + 0.05                   # long pulls on both faces
        for s0, s1 in ((0.05, 0.075), (-0.075, -0.05)):
            fbox(g, F, e - 0.014, e + 0.014, z0 + 0.75, z0 + 1.45, d + s0, d + s1)
            for zz in (0.82, 1.36):
                lo, hi = (0.0, s0) if s0 > 0 else (s1, 0.0)
                fbox(g, F, e - 0.008, e + 0.008, z0 + zz, z0 + zz + 0.02, d + lo, d + hi)
        ob = g.finish(recalc=False)
        o = F.P(hinge, z0, d)
        ob.data.transform(Matrix.Translation(-o))
        ob.location = o
        ob['door_swing'] = -swing if i == 0 else swing


def main_face(W, S, T, G, Fr, F, wins, z0):
    """One face of the main block (blog2017_4.jpg): plain brick, rows of windows with white sills, the arched ones with a white surround.
    wins: (centre, half width, sill, head or spring, arched)."""
    d_g = -0.26
    if z0 < 0.1:
        fbox(S, F, 0, F.L, 0, BASE, -T_WALL, 0.08)
        fbox(T, F, -0.02, F.L + 0.02, BASE, BASE + 0.08, -T_WALL, 0.11)
        z0 = BASE + 0.08
    cols, cur = {}, 0.0
    for w in wins:
        cols.setdefault(round(w[0], 3), []).append(w)
    for c in sorted(cols):
        ws = sorted(cols[c], key=lambda w: w[2])
        r = ws[0][1]
        fbox(W, F, cur, c - r, z0, LP.PARA, -T_WALL, 0.0)
        z = z0
        for _, _, s0, s1, arched in ws:
            fbox(W, F, c - r, c + r, z, s0, -T_WALL, 0.0)
            z = s1
            if arched:
                z = s1 + r
                for side in (-1, 1):
                    pts = arc(c, s1, r, 6, math.pi if side < 0 else 0.0, math.pi / 2)
                    corner = (c + side * r, z)
                    fprism(W, F, pts + [corner] if side < 0 else [corner] + pts[::-1], -T_WALL, 0.0)
                p = arc(c, s1, r, 12)
                for (a0, z_0), (a1, z_1) in zip(p, p[1:]):
                    out1(G, F, [F.P(c, s1, d_g), F.P(a1, z_1, d_g), F.P(a0, z_0, d_g)])
                    Fr.bar(F.P(a0, z_0, d_g + 0.04), F.P(a1, z_1, d_g + 0.04), 0.06, 0.07)
                fprism(T, F, arc(c, s1, r + 0.17, 12) + p[::-1], -0.10, 0.05)          # white surround, a block at each springing
                for sd in (-1, 1):
                    e0, e1 = sorted((c + sd * r, c + sd * (r + 0.22)))
                    fbox(T, F, e0, e1, s1 - 0.20, s1, -0.10, 0.07)
            out1(G, F, [F.P(c - r, s0, d_g), F.P(c + r, s0, d_g), F.P(c + r, s1, d_g), F.P(c - r, s1, d_g)])
            g0, g1, fw = d_g + 0.005, d_g + 0.07, 0.06
            for a0, a1, b0, b1 in ((c - r, c - r + fw, s0, s1), (c + r - fw, c + r, s0, s1), (c - r + fw, c + r - fw, s0, s0 + fw),
                                   (c - 0.03, c + 0.03, s0 + fw, s1 if arched else s1 - fw), (c - r + fw, c - 0.03, s0 + 1.12, s0 + 1.18), (c + 0.03, c + r - fw, s0 + 1.12, s0 + 1.18)):
                if b1 - b0 > 0.05 and b1 <= s1:
                    fbox(Fr, F, a0, a1, b0, b1, g0, g1)
            fbox(Fr, F, c - r + fw, c + r - fw, s1 - (0.03 if arched else fw), s1 + (0.03 if arched else 0.0), g0, g1 + 0.004)
            fbox(T, F, c - r - 0.08, c + r + 0.08, s0 - 0.10, s0, d_g, 0.08)
        fbox(W, F, c - r, c + r, z, LP.PARA, -T_WALL, 0.0)
        cur = c + r
    fbox(W, F, cur, F.L, z0, LP.PARA, -T_WALL, 0.0)
    fbox(W, F, 0, F.L, LP.PARA - 0.5, LP.PARA - 0.32, 0.0, 0.12)
    fbox(T, F, -0.05, F.L + 0.05, LP.PARA, LP.PARA + 0.07, -T_WALL - 0.05, 0.05)


def side_door(W, S, T, G, Fr, ST, DK, F, C):
    """The front block's south end (blog2017_4.jpg): blank brick, a dark door up a flight of steps, a steel canopy with glass, a downpipe."""
    a0, a1 = F.o.x - LP.SD[1], F.o.x - LP.SD[0]
    z1 = BASE + LP.SD_H
    fbox(S, F, 0, a0, 0, BASE, -T_WALL, 0.08)
    fbox(S, F, a1, F.L, 0, BASE, -T_WALL, 0.08)
    fbox(S, F, a0, a1, 0, BASE - 0.02, -T_WALL, 0.0)
    fbox(T, F, -0.02, a0, BASE, BASE + 0.08, -T_WALL, 0.11)
    fbox(T, F, a1, F.L + 0.02, BASE, BASE + 0.08, -T_WALL, 0.11)
    fbox(W, F, 0, a0, BASE + 0.08, H, -T_WALL, 0.0)
    fbox(W, F, a1, F.L, BASE + 0.08, H, -T_WALL, 0.0)
    fbox(W, F, a0, a1, z1, H, -T_WALL, 0.0)
    fbox(W, F, 0, F.L, H - 0.5, H - 0.3, 0.0, 0.14)
    fbox(T, F, -0.05, F.L + 0.05, H, H + 0.07, -T_WALL - 0.05, 0.05)
    w = 0.06
    for r in ((a0, a0 + w, BASE, z1), (a1 - w, a1, BASE, z1), (a0 + w, a1 - w, z1 - w, z1)):
        fbox(Fr, F, r[0], r[1], r[2], r[3], -0.16, -0.04)
    glass_leaves('door_lib_side', F, a0 + w, a1 - w, BASE, LP.SD_H - w - 0.005, -0.10, G.mats[0], Fr.mats[0], C)
    # steps: a landing before the door, ten risers down to the south, black granite cheeks
    m0, m1 = a0 - 0.55, a1 + 0.55
    n, t = 10, 0.30
    for k in range(n):
        fbox(ST, F, m0, m1, 0.0, BASE - k * BASE / n - (0.012 if k == 0 else 0.0), 0.08 if k == 0 else 1.5 + (k - 1) * t, 1.5 + k * t)
    for s0, s1 in ((m0 - 0.32, m0), (m1, m1 + 0.32)):
        d1 = 1.5 + (n - 1) * t
        fbox(DK, F, s0, s1, 0.0, BASE + 0.12, 0.08, 1.5)
        fprism_d(DK, F, [(1.5, 0.0), (d1, 0.0), (d1, 0.22), (1.5, BASE + 0.12)], s0, s1)
    zc = 4.55                                                            # canopy
    ca, cb = a0 - 1.0, a1 + 1.0
    for a in (ca + 0.1, (ca + cb) / 2, cb - 0.1):
        Fr.bar(F.P(a, zc - 0.10, 0.0), F.P(a, zc + 0.08, 1.75), 0.06, 0.10)
        Fr.bar(F.P(a, zc + 1.05, 0.02), F.P(a, zc + 0.10, 1.35), 0.025, 0.025)
    for d in (0.35, 1.05, 1.70):
        fbox(Fr, F, ca, cb, zc - 0.02 + d * 0.10, zc + 0.02 + d * 0.10, d - 0.02, d + 0.02)
    cg = MB('lib_canopy_glass', [clear()], C)
    face2(cg, [F.P(ca, zc + 0.06, 0.05), F.P(cb, zc + 0.06, 0.05), F.P(cb, zc + 0.24, 1.8), F.P(ca, zc + 0.24, 1.8)])
    cg.finish(recalc=False)
    p0 = F.P(0.35, 0.0, 0.12)
    Fr.cyl(p0, p0 + Z * (H - 0.6), 0.055, seg=10)


def fprism_d(mb, F, pts, a0, a1, m=0):
    """Closed prism of a polygon given in (depth, z) between a0 and a1."""
    bm = mb.bm
    va, vb = [bm.verts.new(F.P(a0, z, d)) for d, z in pts], [bm.verts.new(F.P(a1, z, d)) for d, z in pts]
    fs = [bm.faces.new(va), bm.faces.new(vb[::-1])]
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        fs.append(bm.faces.new((va[i], vb[i], vb[j], va[j])))
    c = sum((v.co for v in va + vb), Vector()) / (2 * len(pts))
    for f in fs:
        f.material_index = m
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - c) < 0:
            f.normal_flip()


def clear():
    import bpy
    return bpy.data.materials.get('clear_glass') or mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02, transmission=1.0)


def terrace(M, C, W, T, Fr, G, DK):
    """The main block's roof (blog2017_2.jpg and the like): lawn, a deer, rabbits; the stair house; a paved strip at its door."""
    import roomkit as RK
    box = RK.rect
    x0, x1, y0, y1 = LP.XM - 0.02, LP.MX1 - T_WALL, LP.MY0 + T_WALL, LP.MY1 - T_WALL
    hx0, hx1, hy0, hy1 = LP.SX0 - 0.30, LP.SX1 + 0.30, LP.SY0 - 0.22, LP.SY1 + 0.30
    area = box(x0, y0, x1, y1).difference(RK.disc(LP.CCX, LP.CCY, LP.CR - 0.08)).difference(box(hx0, hy0, hx1, hy1))
    pave = box(x0, 39.0, hx0, 50.0)
    plaza.TEX_SIZE.setdefault('granite', 2.0)
    lawn = MB('lib_terrace_lawn', [plaza.detail_mat('grass', 0.95)], C)
    slabs = MB('lib_terrace_paving', [plaza.detail_mat('granite', 0.7)], C)

    class Q:                                                             # (roomkit.sheet wants a kit)
        put = staticmethod(lambda k: (lawn if k == 'lawn' else slabs, 0))
    RK.sheet(Q, 'lawn', area.difference(pave), LP.ROOF)
    RK.sheet(Q, 'pave', area.intersection(pave), LP.ROOF)
    for mb in (lawn, slabs):
        plaza.detail_uv(mb)
        mb.finish(recalc=False)
    # stair house: brick, a flat roof with a white edge; its door looks east, straight ahead of the stairs
    E = Face((hx0, hy1), (0, -1), hy1 - hy0)
    a0, a1, zd = hy1 - DOOR_Y[1], hy1 - DOOR_Y[0], LP.ROOF + 2.2
    fbox(W, E, 0, a0, LP.ROOF - 0.02, LP.SH_TOP, -0.18, 0.0)
    fbox(W, E, a1, E.L, LP.ROOF - 0.02, LP.SH_TOP, -0.18, 0.0)
    fbox(W, E, a0, a1, zd, LP.SH_TOP, -0.18, 0.0)
    for F in (Face((hx0, hy0), (1, 0), hx1 - hx0), Face((hx1, hy0), (0, 1), hy1 - hy0), Face((hx1, hy1), (-1, 0), hx1 - hx0)):
        fbox(W, F, 0.18 if abs(F.A.x) > 0.5 else 0.0, F.L - (0.18 if abs(F.A.x) > 0.5 and F.A.x < 0 else 0.0), LP.ROOF - 0.02, LP.SH_TOP, -0.18, 0.0)
    T.box(hx0 - 0.15, hy0 - 0.02, LP.SH_TOP, hx1 + 0.15, hy1 + 0.15, LP.SH_TOP + 0.16)
    w = 0.06
    for r in ((a0, a0 + w, LP.ROOF, zd), (a1 - w, a1, LP.ROOF, zd), (a0 + w, a1 - w, zd - w, zd)):
        fbox(Fr, E, r[0], r[1], r[2], r[3], -0.14, -0.02)
    glass_leaves('door_lib_roof', E, a0 + w, a1 - w, LP.ROOF, 2.2 - w - 0.005, -0.08, G.mats[0], Fr.mats[0], C)
    animals(C)


DOOR_Y = (44.12, 45.78)                                                  # the stair hall's doors on the upper floors


def animals(C):
    """The lawn's figures (blog photo): a spotted deer with antlers, a lying fawn, three white rabbits; painted resin."""
    m = [mat('lib_deer', (0.62, 0.30, 0.07), rough=0.45), mat('lib_deer_white', (0.80, 0.76, 0.66), rough=0.5), mat('lib_deer_dark', (0.035, 0.022, 0.016), rough=0.5),
         mat('lib_deer_ear', (0.62, 0.36, 0.28), rough=0.6)]
    from gym_in import FB
    g = FB('lib_terrace_figures', m, C)
    z = LP.ROOF

    def limb(P, R, mi=0, seg=10):
        for (p, q), (r, s) in zip(zip(P, P[1:]), zip(R, R[1:])):
            g.cyl(p, q, r, mat=mi, seg=seg, r2=s)
            g.sphere(q, s, mat=mi, seg=seg)

    def deer(o, a, k, lying=False, horns=True):
        rot = Matrix.Translation(o) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Scale(k, 4)
        V = lambda x, y, zz: rot @ Vector((x, y, zz))                     # noqa: E731
        h = 0.30 if lying else 0.92
        limb([V(-.42, 0, h), V(-.20, 0, h + .02), V(.08, 0, h), V(.36, 0, h + .05)], [.15 * k, .185 * k, .175 * k, .16 * k], seg=14)
        g.sphere(V(-.46, 0, h + .01), .165 * k, seg=14)
        limb([V(.10, 0, h - .07), V(.34, 0, h - .03)], [.13 * k, .125 * k], 1, 12)
        limb([V(.40, 0, h + .10), V(.56, 0, h + .38), V(.60, 0, h + .62)], [.13 * k, .085 * k, .075 * k], seg=12)
        limb([V(.47, 0, h + .02), V(.635, 0, h + .40)], [.10 * k, .055 * k], 1, 10)
        g.sphere(V(.65, 0, h + .70), .098 * k, seg=14)
        limb([V(.67, 0, h + .69), V(.86, 0, h + .62)], [.082 * k, .045 * k], seg=12)
        g.sphere(V(.90, 0, h + .615), .030 * k, 2, 10)
        for s in (-1, 1):
            g.sphere(V(.715, s * .070, h + .735), .020 * k, 2, 10)
            e0, e1 = V(.60, s * .085, h + .765), V(.555, s * .235, h + .83)
            limb([e0, (e0 + e1) / 2, e1], [.022 * k, .044 * k, .010 * k], 3, 8)
            if horns:
                b = [V(.61, s * .045, h + .79), V(.54, s * .16, h + 1.02), V(.50, s * .30, h + 1.24), V(.56, s * .36, h + 1.46)]
                limb(b, [.022 * k, .019 * k, .015 * k, .006 * k], 2, 7)
                for p, q in ((b[1], V(.68, s * .22, h + 1.17)), (b[2], V(.36, s * .42, h + 1.40)), (b[2], V(.63, s * .33, h + 1.36))):
                    limb([p, q], [.014 * k, .005 * k], 2, 6)
            if lying:
                limb([V(.34, s * .12, .20), V(.56, s * .15, .06), V(.36, s * .16, .05)], [.055 * k, .036 * k, .028 * k], seg=8)
                limb([V(-.40, s * .15, .20), V(-.16, s * .20, .07), V(-.38, s * .21, .05)], [.09 * k, .045 * k, .028 * k], seg=8)
            else:
                for x, b2 in ((.34, .02), (-.44, -.06)):
                    limb([V(x, s * .10, h - .06), V(x + b2, s * .115, .50), V(x + b2 * .3, s * .115, .10)], [.082 * k, .045 * k, .032 * k], seg=9)
                    limb([V(x + b2 * .3, s * .115, .11), V(x + b2 * .3 + .015, s * .115, .0)], [.036 * k, .046 * k], 2, 9)
            for i in range(11):                                          # white spots
                u, t = -.46 + (i * .618 % 1) * .74, (i * .377 % 1)
                y_ = math.cos(.25 + t * .9)
                g.sphere(V(u, s * .183 * y_, h + .03 + .175 * math.sin(.25 + t * .9)), .020 * k, 1, 6, scale=(1, .6, 1))
        limb([V(-.58, 0, h + .10), V(-.66, 0, h - .04)], [.035 * k, .012 * k], 1, 8)

    def rabbit(o, a, k, up=False):
        rot = Matrix.Translation(o) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Scale(k, 4)
        V = lambda x, y, zz: rot @ Vector((x, y, zz))                     # noqa: E731
        g.sphere(V(-.05, 0, .13), .13 * k, 1, 14, scale=(1.25, .95, 1))
        g.sphere(V(.05, 0, .25 if up else .19), .10 * k, 1, 12, scale=(1, .9, 1.35 if up else 1))
        hd = V(.12, 0, .42 if up else .30)
        g.sphere(hd, .085 * k, 1, 12, scale=(1.15, .9, 1))
        for s in (-1, 1):
            b = V(.09, s * .035, (.42 if up else .30) + .06)
            limb([b, b + Vector((0, 0, .10 * k)) + (V(-.03, s * .02, 0) - V(0, 0, 0)), b + Vector((0, 0, .20 * k)) + (V(-.07, s * .03, 0) - V(0, 0, 0))], [.020 * k, .030 * k, .008 * k], 1, 8)
            g.sphere(V(.185, s * .052, .435 if up else .315), .012 * k, 2, 8)
            g.sphere(V(.12, s * .07, .035), .04 * k, 1, 8, scale=(1.5, .8, .9))
        g.sphere(V(-.22, 0, .12), .042 * k, 1, 8)
    deer(Vector((111.6, 54.4, z)), 2.4, 1.0)
    deer(Vector((115.4, 57.4, z)), 0.6, .62, lying=True, horns=False)
    rabbit(Vector((113.1, 56.2, z)), 1.9, 1.0)
    rabbit(Vector((113.7, 55.6, z)), 3.6, .92, True)
    rabbit(Vector((114.2, 56.5, z)), 5.0, 1.05)
    g.finish(recalc=False)


def cylinder(C, white, G, Fr, ccx, ccy, cr):
    """The slatted cylinder: a dark drum with six windows a storey where it stands outside, on the terrace a glazed round room (blog2017_2.jpg:
    the slats' lower ends leave arches free there)."""
    from gym_in import FB
    core = FB('lib_cyl_core', [mat('lib_cyl_core', (0.07, 0.07, 0.075), rough=0.4)], C)
    P = lambda r, a, z: Vector((ccx + r * math.cos(math.radians(a)), ccy + r * math.sin(math.radians(a)), z))       # noqa: E731
    RG = LP.RG

    def sheet(mb, a0, a1, z0, z1, r, step=5.0):
        n = max(1, math.ceil((a1 - a0) / step - 1e-6))
        for i in range(n):
            u, v = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            pts = [P(r, u, z0), P(r, v, z0), P(r, v, z1), P(r, u, z1)]
            m = P(1, (u + v) / 2, 0) - P(0, 0, 0)
            if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(m) < 0:
                pts.reverse()
            mb.bm.faces.new([mb.bm.verts.new(p) for p in pts])
    a_lo, a_hi = LP.CYL_OUT
    ZW = [(z + 0.85, z + 2.75) for z in LP.ZF]
    zz = [0.55] + [v for w in ZW for v in w] + [LP.ROOF + 0.1]
    cur = a_lo
    for a0, a1 in LP.CYL_WIN:
        sheet(core, cur, a0, zz[0], zz[-1], RG + 0.02)
        for k in range(0, len(zz), 2):
            sheet(core, a0, a1, zz[k], zz[k + 1], RG + 0.02)
        for z0, z1 in ZW:
            sheet(G, a0, a1, z0, z1, RG)
            for a in (a0, (2 * a0 + a1) / 3, (a0 + 2 * a1) / 3, a1):
                Fr.bar(P(RG + 0.03, a, z0), P(RG + 0.03, a, z1), 0.06, 0.06)
            for z in (z0, z0 + 1.25, z1):
                n = 3
                for i in range(n):
                    Fr.bar(P(RG + 0.03, a0 + (a1 - a0) * i / n, z), P(RG + 0.03, a0 + (a1 - a0) * (i + 1) / n, z), 0.06, 0.06)
        cur = a1
    sheet(core, cur, a_hi, zz[0], zz[-1], RG + 0.02)
    core.finish(recalc=False)
    # the glazed storey on the terrace
    top, z0 = LP.CYL_TOP, LP.ROOF
    p0, p1 = LP.PAV_IN
    N = 40
    for i in range(N):
        a0, a1 = 114.0 + (i - .5) * 360 / N, 114.0 + (i + .5) * 360 / N
        hole = min(abs((a0 + a1) / 2 - 114.0), 360 - abs((a0 + a1) / 2 - 114.0)) < (p1 - p0) / 2
        sheet(G, a0, a1, z0 + (2.35 if hole else 0.12), top - 0.35, 6.5, 9)
        for q in (a0, a1) if i == N - 1 else (a0,):
            Fr.bar(P(6.52, q, z0 + (2.35 if abs(q - 114.0) < 1 else 0.0)), P(6.52, q, top - 0.35), 0.05, 0.07)
        for z in (z0 + 0.06, z0 + 2.35, z0 + 3.3):
            if hole and z < z0 + 1:
                continue
            Fr.bar(P(6.52, a0, z), P(6.52, a1, z), 0.05, 0.10 if z < z0 + 1 else 0.05)
    # slats
    wood = mat('lib_timber', (0.42, 0.32, 0.21), rough=0.7, var=0.3, var_scale=6, dark=0.85)
    fin = MB('lib_cyl_lattice', [wood, white], C)
    NF = 150
    for k in range(NF):
        a = 360.0 * k / NF
        s = (a + 180) % 360 - 180
        rv = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
        c = Vector((ccx, ccy, 0)) + rv * (cr - 0.12)
        if a_lo + 0.5 < s < a_hi - 0.5:
            zb = 0.6
        else:
            if c.y + 0.12 > LP.SY0 - 0.26 and LP.SX0 - 0.4 < c.x < LP.SX1 + 0.4:
                continue                                                 # (the stair house stands there)
            u = (a - 114.0 + 18) % 36 - 18
            zb = LP.ROOF + 0.06 + (2.45 * math.sqrt(max(0.0, 1 - (u / 12.5) ** 2)) if abs(u) < 12.5 else 0.0)
        tv = Vector((-rv.y, rv.x, 0))
        M4 = Matrix.Identity(4)
        for i, v in enumerate((tv * 0.07, rv * 0.22, Z * (top - 0.2 - zb))):
            for r in range(3):
                M4[r][i] = v[r]
        q = c + Z * ((zb + top - 0.2) / 2)
        M4[0][3], M4[1][3], M4[2][3] = q
        fin.boxm(M4, 0)
    fin.cyl((ccx, ccy, top - 0.25), (ccx, ccy, top + 0.05), cr + 0.06, mat=1, seg=64)
    ring = [P(r, a_lo + (a_hi - a_lo) * i / 32, 0) for r in (cr + 0.02,) for i in range(33)]
    for p, q in zip(ring, ring[1:]):                                     # white foot along the outside part
        m = (p + q) / 2 - Vector((ccx, ccy, 0))
        for pts in ([p, q, q + Z * 0.6, p + Z * 0.6], [p + Z * 0.6, q + Z * 0.6, q - m.normalized() * 0.42 + Z * 0.6, p - m.normalized() * 0.42 + Z * 0.6]):
            f = fin.bm.faces.new([fin.bm.verts.new(v) for v in pts])
            f.material_index = 1
            f.normal_update()
            if f.normal.dot(m.normalized() + Z) < 0:
                f.normal_flip()
    fin.finish()


def build(M, C, b):
    poly = [Vector((*p, 0)) for p in b['polygon']]
    fx = min(p.x for p in poly)                                 # east face of the front block
    front = [p for p in poly if p.x < fx + 1.0]
    y_n, y_s = min(p.y for p in front), max(p.y for p in front)
    x_back = 108.3 + (fx - 101.94)                              # plan: front block is ~6.4 m deep
    mx1, my0, my1 = max(p.x for p in poly) - 0.2, 30.27, max(p.y for p in poly)
    arcpts = [p for p in poly if p.y < 31.2 and p.x < mx1 - 10]
    A = [[2 * p.x, 2 * p.y, 1] for p in arcpts]
    import numpy as np
    sol = np.linalg.lstsq(np.array(A), np.array([p.x ** 2 + p.y ** 2 for p in arcpts]), rcond=None)[0]
    ccx, ccy = sol[0], sol[1]
    cr = math.sqrt(sol[2] + ccx ** 2 + ccy ** 2)

    plaza.TEX_SIZE.update({'brick_lib': 2.0, 'stone_base': 2.4, 'granite': 2.0})
    W = MB('lib_brick', [plaza.detail_mat('brick_lib', 0.85)], C)
    S = MB('lib_stonebase', [plaza.detail_mat('stone_base', 0.9)], C)
    T = MB('lib_trim', mat('lib_stone_white', (0.62, 0.60, 0.55), rough=0.6, var=0.2, var_scale=8, dark=0.9), C)
    G = MB('lib_glass', M['glass'], C)
    Fr = MB('lib_frames', mat('lib_frame', (0.045, 0.047, 0.05), rough=0.4, metal=0.5), C)
    R = MB('lib_roof', M['roof'], C)
    ST = MB('lib_steps', [plaza.detail_mat('granite', 0.7)], C)
    DK = MB('lib_dark', mat('lib_dark_stone', (0.05, 0.05, 0.05), rough=0.5), C)

    # ---------------------------------------------------------------- front block, east façade
    Lf = y_s - y_n
    F = Face((fx, y_s), (0, -1), Lf)                 # a runs north (viewer's right), n = east
    c = Lf / 2
    PW, PO, PD = 3.5, 2.4, 0.6                       # frame half-width, opening half-width, projection
    FT = 8.7                                         # frame top (the letters sit just above it)
    wl, pl = bays(0.0, c - PW, 3)
    wr, pr = bays(c + PW, Lf, 3)
    # façade pieces left / right of the portal, and the wall above the frame
    for a0, a1, wins, piers in ((0.0, c - PW, wl, pl), (c + PW, Lf, wr, pr)):
        Fs = Face(F.P(a0, 0).xy, (0, -1), a1 - a0)
        facade(W, S, T, G, Fr, Fs, [x - a0 for x in wins], [x - a0 for x in piers])
    fbox(W, F, c - PW, c + PW, FT, H, -T_WALL, 0.0)
    fbox(W, F, c - PW, c + PW, H - 0.5, H - 0.3, 0.0, 0.14)
    fbox(T, F, c - PW - 0.05, c + PW + 0.05, H, H + 0.07, -T_WALL - 0.05, 0.05)
    # projecting frame: piers + lintel (deep soffit)
    fbox(W, F, c - PW, c - PO, 0.0, FT, -T_WALL, PD)
    fbox(W, F, c + PO, c + PW, 0.0, FT, -T_WALL, PD)
    fbox(W, F, c - PO, c + PO, 7.9, FT, -1.0, PD)
    # inner wall (1.0 m back) with the round arch, its thick band down to the ground, and the tunnel
    AR, AS, BAND = 1.8, 5.2, 0.5
    fbox(W, F, c - PO, c - AR, 0.0, 7.9, -1.4, -1.0)
    fbox(W, F, c + AR, c + PO, 0.0, 7.9, -1.4, -1.0)
    for side in (-1, 1):
        pts = arc(c, AS, AR, 12, math.pi if side < 0 else 0.0, math.pi / 2)
        corner = (c + side * PO, 7.9)
        edge = (c + side * PO, AS)
        fprism(W, F, (pts + [(c, 7.9), corner, edge]) if side < 0 else ([edge, corner, (c, 7.9)] + pts[::-1]), -1.4, -1.0)
    outer, inner = arc(c, AS, AR + BAND, 20), arc(c, AS, AR, 20)
    fprism(W, F, outer + inner[::-1], -1.0, -0.78)
    fbox(W, F, c - AR - BAND, c - AR, 0.0, AS, -1.0, -0.78)
    fbox(W, F, c + AR, c + AR + BAND, 0.0, AS, -1.0, -0.78)
    for a0, a1 in ((c - PO - 0.07, c - PO), (c + PO, c + PO + 0.07)):       # the frame's sides between its pier and that wall (open, one saw into the rooms: owner 2026-12-27)
        fbox(W, F, a0, a1, 0.0, 7.9, -1.1, -T_WALL)
    D_DOOR = -2.4
    fbox(W, F, c - AR - 0.3, c - AR, 0.0, AS, D_DOOR, -1.0)          # tunnel side walls
    fbox(W, F, c + AR, c + AR + 0.3, 0.0, AS, D_DOOR, -1.0)
    vault = arc(c, AS, AR, 20)
    for (a0, z0), (a1, z1) in zip(vault, vault[1:]):                 # barrel vault (brick)
        q = [F.P(a1, z1, D_DOOR), F.P(a0, z0, D_DOOR), F.P(a0, z0, -1.0), F.P(a1, z1, -1.0)]
        if (q[1] - q[0]).cross(q[2] - q[0]).dot(F.P(c, AS, -1.7) - q[0]) < 0:       # its face to the way in (it was seen from behind: a dark hole beside the fan)
            q.reverse()
        face2(W, q)
    fbox(W, F, c - PO, c + PO, 7.9, FT, -1.4, -1.0)
    # inside the arch: plaque, glass fan, doors
    fbox(DK, F, c - AR, c + AR, 4.62, 4.7, D_DOOR, D_DOOR + 0.12)
    for (a0, z0), (a1, z1) in zip(vault, vault[1:]):
        out1(G, F, [F.P(c, AS + 0.55, D_DOOR + 0.02), F.P(a1, z1, D_DOOR + 0.02), F.P(a0, z0, D_DOOR + 0.02)])
    for a0, z0 in ((c - AR, AS), (c + AR, AS)):                          # (between the plaque and the fan)
        out1(G, F, [F.P(a0, z0, D_DOOR + 0.02), F.P(c, AS, D_DOOR + 0.02), F.P(c, AS + 0.55, D_DOOR + 0.02)])
    out1(G, F, [F.P(c - AR, 3.74, D_DOOR + 0.02), F.P(c + AR, 3.74, D_DOOR + 0.02), F.P(c + AR, 4.62, D_DOOR + 0.02), F.P(c - AR, 4.62, D_DOOR + 0.02)])
    aa = [c - AR + 0.04 + (2 * AR - 0.08) * k / 4 for k in range(5)]
    for k in (0, 3):                                                     # fixed panes beside the doors
        out1(G, F, [F.P(aa[k], BASE, D_DOOR + 0.02), F.P(aa[k + 1], BASE, D_DOOR + 0.02), F.P(aa[k + 1], 3.74, D_DOOR + 0.02), F.P(aa[k], 3.74, D_DOOR + 0.02)])
        fbox(Fr, F, aa[k], aa[k + 1], BASE, BASE + 0.10, D_DOOR + 0.02, D_DOOR + 0.1)
    for k, a in enumerate(aa):                                           # door frames
        fbox(Fr, F, a - 0.04, a + 0.04, BASE if k != 2 else 3.7, 4.62, D_DOOR + 0.02, D_DOOR + 0.1)
    fbox(Fr, F, c - AR, c + AR, 3.7, 3.78, D_DOOR + 0.02, D_DOOR + 0.1)
    glass_leaves('door_lib_main', F, aa[1] + 0.04, aa[3] - 0.04, BASE, 2.19, D_DOOR + 0.06, G.mats[0], Fr.mats[0], C)
    for ang in (math.pi * 0.2, math.pi * 0.4, math.pi * 0.6, math.pi * 0.8):
        e = (c + AR * math.cos(ang), AS + AR * math.sin(ang))
        Fr.bar(F.P(c, AS + 0.55, D_DOOR + 0.06), F.P(*e, D_DOOR + 0.06), 0.05, 0.06)
    pts_r = arc(c, AS + 0.55, 0.6, 10)
    for (a0, z0), (a1, z1) in zip(pts_r, pts_r[1:]):
        Fr.bar(F.P(a0, z0, D_DOOR + 0.06), F.P(a1, z1, D_DOOR + 0.06), 0.05, 0.06)
    plaza.TEX_SIZE.setdefault('lib_plaque', 1.0)
    PQ = MB('lib_plaque', [plaza.detail_mat('lib_plaque', 0.5)], C)
    bm = PQ.bm
    uvl = bm.loops.layers.uv.new('detail')
    q = [F.P(c - 1.7, 4.72, D_DOOR + 0.14), F.P(c + 1.7, 4.72, D_DOOR + 0.14),
         F.P(c + 1.7, 5.18, D_DOOR + 0.14), F.P(c - 1.7, 5.18, D_DOOR + 0.14)]
    fq = bm.faces.new([bm.verts.new(v) for v in q])
    for lp, uv in zip(fq.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uvl].uv = uv
    PQ.finish(recalc=False)
    fbox(DK, F, c - 1.78, c + 1.78, 4.68, 5.22, D_DOOR + 0.02, D_DOOR + 0.13)
    # steps: 9 granite steps from the frame front to the doors, dark cheeks inside the frame
    n = 9
    for k in range(n):
        d1 = PD - (PD - D_DOOR) * k / n
        fbox(ST, F, c - AR, c + AR, 0.0, BASE * (k + 1) / n, D_DOOR, d1)
        if d1 > -1.0:
            for s0, s1 in ((c - PO, c - AR), (c + AR, c + PO)):
                fbox(DK, F, s0, s1, 0.0, BASE * (k + 1) / n + 0.06, max(D_DOOR, -1.0), d1)
    # name letters above the frame: 佳賢圖書館 (left to right for the viewer)
    rot = Matrix(((F.A.x, 0, F.n.x), (F.A.y, 0, F.n.y), (0, 1, 0))).to_euler()
    lm = mat('lib_letters', (0.50, 0.50, 0.48), rough=0.35, metal=0.7)
    for i, ch in enumerate('佳賢圖書館'):
        p = F.P(c + (i - 2) * 0.9, 9.42, 0.03)
        text_obj(f"lib_name_txt_{i}", ch, FONT_NAME, 0.9, tuple(p), tuple(rot), lm, C, extrude=0.03)

    # ---------------------------------------------------------------- front block ends + main block
    Fn = Face((fx, y_n), (1, 0), 107.5 - fx)                           # north end (faces north), up to the cylinder
    facade(W, S, T, G, Fr, Fn, [(x_back - fx) / 2], [0.0])
    Fsd = Face((x_back, y_s), (-1, 0), x_back - fx)                    # south end: blank, the side door
    side_door(W, S, T, G, Fr, ST, DK, Fsd, C)
    south = Face((mx1, my1), (-1, 0), mx1 - x_back)
    west = Face((mx1, my0), (0, 1), my1 - my0)
    north = Face((LP.CYL_X - 0.25, my0), (1, 0), mx1 - LP.CYL_X + 0.25)
    east = Face((x_back, my1), (0, -1), my1 - y_s)
    for Fm, wins in ((south, [mx1 - x for x in LP.S_WIN]), (west, [y - my0 for y in LP.W_WIN]), (north, [x - LP.CYL_X + 0.25 for x in LP.N_WIN]),
                     (east, [my1 - y for y in LP.E_WIN])):
        main_face(W, S, T, G, Fr, Fm, [(c_, LP.W2, LP.row(k)[0], LP.row(k)[1], k == 2) for c_ in wins for k in range(3)], 0.0)
    # over the front block's roof the main block goes on: a row of small arched windows
    y0 = ccy + math.sqrt((cr + 0.05) ** 2 - (ccx - x_back) ** 2)
    Fe = Face((x_back, y_s + 0.0), (0, -1), y_s - y0)
    main_face(W, S, T, G, Fr, Fe, [(y_s - y, LP.E3['r'], LP.E3['sill'], LP.E3['spring'], True) for y in LP.E3_WIN], H - 0.45)
    R.box(fx + 0.1, y_n + 0.1, H - 0.4, x_back - 0.02, y_s - 0.1, H - 0.25)
    terrace(M, C, W, T, Fr, G, DK)
    cylinder(C, T.mats[0], G, Fr, ccx, ccy, cr)

    for mb in (W, S, ST):
        plaza.weld(mb, 1e-5)
        plaza.detail_uv(mb)
    for mb in (W, S, T, G, Fr, R, ST, DK):
        mb.finish(recalc=False)
