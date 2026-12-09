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
GUESSES: the height of the main block behind (same parapet as the front block), its windows (same
pattern), the cylinder's height (14 m) and core, the north/south end faces, the roof, the plaque's
script (隶书 instead of the real 篆书).
"""
import math
import bmesh
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj
import plaza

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
    face2(G, [F.P(c - r, SILL, d_glass), F.P(c + r, SILL, d_glass), F.P(c + r, SPRING, d_glass), F.P(c - r, SPRING, d_glass)])
    for (a0, z0), (a1, z1) in zip(pts, pts[1:]):
        face2(G, [F.P(c, SPRING, d_glass), F.P(a1, z1, d_glass), F.P(a0, z0, d_glass)])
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
    D_DOOR = -2.4
    fbox(W, F, c - AR - 0.3, c - AR, 0.0, AS, D_DOOR, -1.0)          # tunnel side walls
    fbox(W, F, c + AR, c + AR + 0.3, 0.0, AS, D_DOOR, -1.0)
    vault = arc(c, AS, AR, 20)
    for (a0, z0), (a1, z1) in zip(vault, vault[1:]):                 # barrel vault (brick)
        face2(W, [F.P(a1, z1, D_DOOR), F.P(a0, z0, D_DOOR), F.P(a0, z0, -1.0), F.P(a1, z1, -1.0)])
    fbox(W, F, c - PO, c + PO, 7.9, FT, -1.4, -1.0)
    # inside the arch: plaque, glass fan, doors
    fbox(DK, F, c - AR, c + AR, 4.62, 4.7, D_DOOR, D_DOOR + 0.12)
    for (a0, z0), (a1, z1) in zip(vault, vault[1:]):
        face2(G, [F.P(c, AS + 0.55, D_DOOR + 0.02), F.P(a1, z1, D_DOOR + 0.02), F.P(a0, z0, D_DOOR + 0.02)])
    face2(G, [F.P(c - AR, BASE, D_DOOR + 0.02), F.P(c + AR, BASE, D_DOOR + 0.02),
              F.P(c + AR, 4.62, D_DOOR + 0.02), F.P(c - AR, 4.62, D_DOOR + 0.02)])
    for k in range(5):                                                   # door frames
        a = c - AR + 0.04 + (2 * AR - 0.08) * k / 4
        fbox(Fr, F, a - 0.04, a + 0.04, BASE, 4.62, D_DOOR + 0.02, D_DOOR + 0.1)
    fbox(Fr, F, c - AR, c + AR, 3.7, 3.78, D_DOOR + 0.02, D_DOOR + 0.1)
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
    Fn = Face((fx, y_n), (1, 0), x_back - fx)                          # north end (faces north)
    facade(W, S, T, G, Fr, Fn, [Fn.L / 2], [0.0, Fn.L])
    Fsd = Face((x_back, y_s), (-1, 0), x_back - fx)                    # south end (faces south)
    facade(W, S, T, G, Fr, Fsd, [Fsd.L / 2], [0.0, Fsd.L])
    # main block: south, west, north faces + the bit of east face south of the front block
    sides = [Face((mx1, my1), (-1, 0), mx1 - x_back),                     # south
             Face((mx1, my0), (0, 1), my1 - my0),                         # west
             Face((ccx + cr, my0), (1, 0), mx1 - (ccx + cr)),             # north (west of the cylinder)
             Face((x_back, my1), (0, -1), my1 - y_s)]                     # east, south of the front block
    for Fm in sides:
        nb = max(1, round(Fm.L / 3.3))
        wins, piers = bays(0.0, Fm.L, nb)
        facade(W, S, T, G, Fr, Fm, wins, piers)
    # roofs
    for x0, x1, y0, y1 in ((fx, x_back, y_n, y_s), (x_back, mx1, my0, my1)):
        R.box(x0 + 0.1, y0 + 0.1, H - 0.4, x1 - 0.1, y1 - 0.1, H - 0.25)

    # ---------------------------------------------------------------- timber-slat cylinder
    HC = 14.0
    core = MB('lib_cyl_core', mat('lib_cyl_core', (0.07, 0.07, 0.075), rough=0.4), C)
    core.cyl((ccx, ccy, 0.0), (ccx, ccy, HC - 0.1), cr - 0.35, seg=64, smooth=True)
    core.finish()
    wood = mat('lib_timber', (0.42, 0.32, 0.21), rough=0.7, var=0.3, var_scale=6, dark=0.85)
    fin = MB('lib_cyl_lattice', [wood, T.mats[0]], C)
    NF = 150
    for k in range(NF):
        a = 2 * math.pi * k / NF
        rv = Vector((math.cos(a), math.sin(a), 0))
        tv = Vector((-rv.y, rv.x, 0))
        p0 = Vector((ccx, ccy, 0)) + rv * (cr - 0.12)
        M4 = Matrix.Identity(4)
        for i, v in enumerate((tv * 0.07, rv * 0.22, Z * (HC - 0.8))):
            for r in range(3):
                M4[r][i] = v[r]
        cpos = p0 + Z * (0.6 + (HC - 0.8) / 2)
        M4[0][3], M4[1][3], M4[2][3] = cpos
        fin.boxm(M4, 0)
    fin.cyl((ccx, ccy, HC - 0.25), (ccx, ccy, HC + 0.05), cr + 0.06, mat=1, seg=64)
    fin.cyl((ccx, ccy, 0.0), (ccx, ccy, 0.6), cr + 0.02, mat=1, seg=64)
    fin.finish()

    for mb in (W, S, ST):
        plaza.weld(mb, 1e-5)
        plaza.detail_uv(mb)
    for mb in (W, S, T, G, Fr, R, ST, DK):
        mb.finish(recalc=False)
