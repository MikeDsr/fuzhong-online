"""科技馆 (science building) on the street side, west of 国际学生公寓 (site plan: kejilou), from the owner's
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
from mathutils import Vector
from cbuild import MB, mat, text_obj

F_SHU = 'C:/Windows/Fonts/FZSTK.TTF'      # 方正舒体 brush script (华文行楷 has no traditional 館)

# footprint (site plan, squared off): main block + the south wing; the notch is at the west end
# owner (2026-12-08): only the entrance part (where 科技館 is written) looks like the photo; the rest of
# the site-plan block east of it stays the plain campus building (build_campus.building, kejilou_east),
# flush with its neighbours: no wing sticking out. So the 科技馆 part is pulled back to their line.
X0, X1 = 80.0, 102.6          # east end of the 科技馆 part (the plain block continues east) / west end
Y0, Y1 = -2.0, 8.6            # north face (street) / south face west of the notch
XN, YS = 96.7, 13.3           # notch corner x, south face (in line with 国际学生公寓)
EAST_BLOCK = [[50.2, -2.0], [X0, -2.0], [X0, YS], [50.2, YS]]   # the plain part, same floors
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


def _ring():
    """Footprint, counter-clockwise (z up)."""
    return [(X0, Y0), (X1, Y0), (X1, Y1), (XN, Y1), (XN, YS), (X0, YS)]


def build(M0, C, b=None):
    M = materials()
    gl = M0['glass']
    W = MB('kjg_walls', [M['tile'], M['white'], M['stone'], M['roof']], C)
    T = MB('kjg_trim', [M['white'], M['frame'], M['granite'], M['pipe']], C)
    G = MB('kjg_glass', [gl], C)
    P = MB('kjg_porch', [M['granite'], M['door'], M['plaque'], M['bronze']], C)
    ring = _ring()
    n = len(ring)
    # ---- shell: split-stone plinth up to the ground floor, tiles above, flat roof, parapet
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        u = Vector((bx - ax, by - ay, 0))
        L = u.length
        u.normalize()
        nrm = Vector((u.y, -u.x, 0))                       # outward (ring is CCW)
        a, c = Vector((ax, ay, 0)), Vector((bx, by, 0))
        for z0, z1, m in ((0.0, GF + 0.25, 2), (GF + 0.25, TOP + PAR, 0)):
            q = [a + Vector((0, 0, z0)), c + Vector((0, 0, z0)), c + Vector((0, 0, z1)), a + Vector((0, 0, z1))]
            f = W.bm.faces.new([W.bm.verts.new(v) for v in q])
            f.material_index = m
        # plinth cap + parapet coping (white)
        def band(z0, z1, out, m=0, mb=T, e0=0.0, e1=0.0):
            lo = a + u * (-e0) - nrm * 0.02
            hi = c + u * e1 + nrm * out
            p0 = Vector((min(lo.x, hi.x), min(lo.y, hi.y), z0))
            p1 = Vector((max(lo.x, hi.x), max(lo.y, hi.y), z1))
            mb.box(p0.x, p0.y, p0.z, p1.x, p1.y, p1.z, m)
        band(GF + 0.18, GF + 0.3, 0.07, e0=0.07, e1=0.07)
        band(TOP + PAR - 0.08, TOP + PAR + 0.04, 0.06, e0=0.06, e1=0.06)
        band(TOP - 0.25, TOP - 0.05, 0.05, e0=0.05, e1=0.05)
        # windows: a single window per 2.4 m bay; a white sill band under each row and a thin head band
        if L < 3.0 or (abs(ax - X0) < 0.01 and abs(bx - X0) < 0.01):
            continue                                   # (the east wall is the party wall with the plain block)
        k = int((L - 1.6) // 2.4)
        off = (L - k * 2.4) / 2
        on_porch = (abs(ay - YS) < 0.01 and abs(by - YS) < 0.01)
        for f_ in range(NF):
            zf = GF + f_ * FH
            ww, wh = (1.35, 1.95) if f_ == 0 else (1.2, 1.6)
            z0 = zf + (0.95 if f_ == 0 else 0.9)
            z1 = z0 + wh
            band(z0 - 0.17, z0 - 0.02, 0.08, e0=0.04, e1=0.04)                 # sill band
            band(z1 + 0.08, z1 + 0.16, 0.05, e0=0.04, e1=0.04)                 # head band
            for j in range(k):
                m = off + (j + 0.5) * 2.4
                ctr = a + u * m
                if on_porch and f_ == 0 and PX0 - 0.5 < ctr.x < PX1 + 0.3:
                    continue                                                   # behind the porch: doors
                if abs(ctr.x - 99.5) < 0.9 and abs(ctr.y - Y1) < 0.01:
                    continue                                                   # stair strip (below)
                p0, p1 = ctr - u * ww / 2 + nrm * 0.015, ctr + u * ww / 2 + nrm * 0.015
                f = G.bm.faces.new([G.bm.verts.new(v) for v in (p0 + Vector((0, 0, z0)), p1 + Vector((0, 0, z0)),
                                                                p1 + Vector((0, 0, z1)), p0 + Vector((0, 0, z1)))])
                fw = 0.06
                for zz in (z0, z1, z0 + wh * 0.68):
                    lo, hi = ctr - u * (ww / 2 + fw) + nrm * 0.0, ctr + u * (ww / 2 + fw) + nrm * 0.07
                    T.box(min(lo.x, hi.x), min(lo.y, hi.y), zz - fw / 2, max(lo.x, hi.x), max(lo.y, hi.y), zz + fw / 2, 1)
                for e in (-ww / 2, 0.0, ww / 2):
                    lo, hi = ctr + u * (e - fw / 2), ctr + u * (e + fw / 2) + nrm * 0.07
                    T.box(min(lo.x, hi.x), min(lo.y, hi.y), z0, max(lo.x, hi.x), max(lo.y, hi.y), z1, 1)
    # roof slab
    f = W.bm.faces.new([W.bm.verts.new((x, y, TOP)) for x, y in ring])
    f.material_index = 3
    # tall glazed stair strip on the stepped-back south face west of the notch (photo: left edge)
    sx = 99.5
    G.bm.faces.new([G.bm.verts.new(v) for v in ((sx + 0.45, Y1 + 0.02, GF + 0.6), (sx - 0.45, Y1 + 0.02, GF + 0.6),
                                                (sx - 0.45, Y1 + 0.02, TOP - 0.5), (sx + 0.45, Y1 + 0.02, TOP - 0.5))])
    for e in (-0.5, 0.5):
        T.box(sx + e - 0.05, Y1, GF + 0.55, sx + e + 0.05, Y1 + 0.1, TOP - 0.45, 0)
    # downpipes
    for x in (XN - 0.35, X0 + 0.35):
        T.cyl((x, YS + 0.12, 0.0), (x, YS + 0.12, TOP + 0.2), 0.055, 3, seg=8)
    for x in (X1 - 0.35, X0 + 0.35):
        T.cyl((x, Y0 - 0.12, 0.0), (x, Y0 - 0.12, TOP + 0.2), 0.055, 3, seg=8)
    porch(P, G, M, C)
    W.finish(recalc=False)
    T.finish(recalc=False)
    G.finish(recalc=False)
    P.finish(recalc=False)


def porch(P, G, M, C):
    y = YS
    # steps (granite) and the landing in front of the doors
    for k in range(ST_N):
        y0 = y + PD - 0.2 + (ST_N - k) * ST_T          # bottom step is the furthest out
        P.box(ST_X0, y, 0.0, ST_X1, y0, (k + 1) * ST_R, 0)
    P.box(ST_X0, y, 0.0, ST_X1, y + PD - 0.2, GF, 0)
    y_end = y + PD - 0.2 + ST_N * ST_T
    P.box(ST_X1, y, 0.0, ST_X1 + 1.0, y_end, GF + 0.45, 0)                 # cheek block at the west end
    P.box(ST_X0 - 0.8, y, 0.0, ST_X0, y_end - 0.8, GF + 0.3, 0)             # low end block at the east end
    # west side wall of the porch, east pillar, recess cladding, canopy + fascia
    zc0, zc1 = GF + 3.5, GF + 5.1                                             # soffit, fascia top
    P.box(PX1 - 1.0, y, GF, PX1, y + PD, zc0, 0)
    P.box(PX0 + 0.25, y + PD - 0.75, GF, PX0 + 0.85, y + PD - 0.15, zc0, 0)
    P.box(PX0, y, zc0, PX1, y + PD, zc1, 0)                                   # canopy slab with a tall fascia
    P.box(PX0 + 0.85, y, GF, PX1 - 1.0, y + 0.05, zc0, 0)                     # granite on the recess wall
    # three glazed double doors (2.0 x 2.6) between 0.6 m granite pillars, transom lights above
    xs = [PX1 - 1.9 - i * 2.6 for i in range(3)]                              # door centres, west to east
    for i, xc in enumerate(xs):
        for e in (-1.3, 1.3):
            if i < 2 or e < 0:
                P.box(xc + e - 0.3, y, GF, xc + e + 0.3, y + 0.3, zc0, 0)          # pillar
        x0, x1 = xc - 1.0, xc + 1.0
        G.bm.faces.new([G.bm.verts.new(v) for v in ((x1, y + 0.07, GF), (x0, y + 0.07, GF),
                                                    (x0, y + 0.07, GF + 3.1), (x1, y + 0.07, GF + 3.1))])
        for xx in (x0, xc, x1):
            P.box(xx - 0.04, y + 0.05, GF, xx + 0.04, y + 0.13, GF + 3.1, 1)
        for zz in (GF, GF + 2.6, GF + 3.1):
            P.box(x0, y + 0.05, zz - 0.04, x1, y + 0.13, zz + 0.04, 1)
        for s in (-1, 1):                                                     # door pulls
            P.box(xc + s * 0.12 - 0.015, y + 0.13, GF + 0.9, xc + s * 0.12 + 0.015, y + 0.17, GF + 1.5, 1)
    # tall dark side light in the west side wall's face (photo: left of the first door)
    G.bm.faces.new([G.bm.verts.new(v) for v in ((PX1 - 1.02, y + 2.4, GF + 0.1), (PX1 - 1.02, y + 0.6, GF + 0.1),
                                                (PX1 - 1.02, y + 0.6, GF + 3.0), (PX1 - 1.02, y + 2.4, GF + 3.0))])
    # bronze wall lanterns on the two middle pillars, the dark plaque over the middle door (text not legible)
    for xc in (xs[0] - 1.3, xs[1] - 1.3):
        P.box(xc - 0.1, y + 0.3, GF + 1.85, xc + 0.1, y + 0.45, GF + 2.25, 3)
    P.box(xs[1] - 0.9, y + 0.05, GF + 3.15, xs[1] + 0.9, y + 0.12, GF + 3.45, 2)
    # gold characters on the fascia (owner photo: 科技館)
    text_obj('kjg_name', '科技館', F_SHU, 1.15, (( PX0 + PX1) / 2, y + PD + 0.03, (zc0 + zc1) / 2),
             (math.pi / 2, 0, math.pi), M['gold'], C, extrude=0.03, spacing=1.6)
