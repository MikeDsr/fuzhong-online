"""女生宿舍 (site plan dorm16, 16 floors) from the owner's photo refs/dorm/girls_dorm_from_field.jpg
(taken from the sports ground: the west end on the left, the long south face on the right).

What the photo shows: cream-white tiled walls with a fine joint grid; the long faces are a grid of wide
windows (three panes and a transom) with cream spandrels, split by thin brown fins that run the full
height; the top storey is an open frame (no glass, a roof terrace railing behind) under a cream coping;
the end wall is solid apart from a column of small windows (the upper ones in brown box surrounds) and
a narrow brown strip of stair windows next to it; the top of the end wall has two big open cut-outs.

GUESSES: the north and east faces (copied from what is seen), the ground floor and entrance (hidden by
the 餐厅 and trees in the photo), the floor height, the exact bay count on the north face.
"""
from mathutils import Vector
from cbuild import MB, mat

X0, X1 = -162.6, -119.0       # east end / west end
Y0, Y1 = 30.8, 46.3           # north face / south face
NF = 16
FH = 3.05
H = NF * FH                   # roof slab
TOPH = 3.1                    # open frame storey above the roof
BAYS = 11


def materials():
    return {
        'cream': mat('gd_cream', (0.66, 0.62, 0.55), rough=0.6, var=0.25, var_scale=2.5, dark=0.9,
                     bump=0.02, bump_scale=5),
        'brown': mat('gd_brown', (0.30, 0.15, 0.09), rough=0.6),
        'frame': mat('gd_frame', (0.70, 0.71, 0.70), rough=0.4),
        'roof': mat('gd_roof', (0.25, 0.245, 0.23), rough=0.9),
        'rail': mat('gd_rail', (0.55, 0.56, 0.57), rough=0.4),
    }


def build(M0, C, b=None):
    M = materials()
    W = MB('gdorm_walls', [M['cream'], M['brown'], M['roof']], C)
    T = MB('gdorm_trim', [M['frame'], M['brown'], M['cream'], M['rail']], C)
    G = MB('gdorm_glass', [M0['glass']], C)

    def quad(mb, pts, m):
        f = mb.bm.faces.new([mb.bm.verts.new(p) for p in pts])
        f.material_index = m

    # ---- long faces (south y=Y1 facing +y, north y=Y0 facing -y): windows between brown fins
    for y, s in ((Y1, 1), (Y0, -1)):
        L = X1 - X0
        corner = 1.6                                            # solid cream corner piers
        pitch = (L - 2 * corner) / BAYS
        # wall plane as horizontal strips between window rows (spandrels), piers at both corners
        xa, xb = (X1, X0) if s > 0 else (X0, X1)                # so the quads face outward
        for f_ in range(NF):
            z = f_ * FH
            zw0, zw1 = z + 0.95, z + FH - 0.35
            quad(W, [(xa, y, z), (xb, y, z), (xb, y, zw0), (xa, y, zw0)], 0)
            quad(W, [(xa, y, zw1), (xb, y, zw1), (xb, y, z + FH), (xa, y, z + FH)], 0)
            for xc0, xc1 in ((X0, X0 + corner), (X1 - corner, X1)):
                p, q = (xc1, xc0) if s > 0 else (xc0, xc1)
                quad(W, [(p, y, zw0), (q, y, zw0), (q, y, zw1), (p, y, zw1)], 0)
            for k in range(BAYS):
                x0 = X0 + corner + k * pitch + 0.16
                x1 = x0 + pitch - 0.32
                p, q = (x1, x0) if s > 0 else (x0, x1)
                quad(G, [(p, y - s * 0.08, zw0), (q, y - s * 0.08, zw0), (q, y - s * 0.08, zw1), (p, y - s * 0.08, zw1)], 0)
                # frame: outline, two mullions, transom (aluminium, set into the opening)
                yi, yo = (y - s * 0.1, y - s * 0.02)
                ya, yb = min(yi, yo), max(yi, yo)
                for xx in (x0, x0 + (x1 - x0) / 3, x0 + 2 * (x1 - x0) / 3, x1):
                    T.box(xx - 0.035, ya, zw0, xx + 0.035, yb, zw1, 0)
                for zz in (zw0, zw1, zw1 - 0.45):
                    T.box(x0, ya, zz - 0.035, x1, yb, zz + 0.035, 0)
                # reveals (the window is set back 8 cm)
                for xr, side in ((x0, 1), (x1, -1)):                 # side reveals face into the opening
                    pa, pb = (y, y - s * 0.08) if side * s < 0 else (y - s * 0.08, y)
                    quad(W, [(xr, pa, zw0), (xr, pb, zw0), (xr, pb, zw1), (xr, pa, zw1)], 0)
        # brown fins between the bays, full height incl. the top frame
        for k in range(BAYS + 1):
            xf = X0 + corner + k * pitch
            ya, yb = sorted((y, y + s * 0.32))
            T.box(xf - 0.16, ya, 0.0, xf + 0.16, yb, H + TOPH, 1)
        # top storey: open frame (coping band + the fins), a railing behind on the roof edge
        ya, yb = sorted((y, y - s * 0.3))
        T.box(X0, ya, H + TOPH - 0.9, X1, yb, H + TOPH, 2)
        T.box(X0, ya, H - 0.05, X1, yb, H + 0.12, 2)
        for xc0, xc1 in ((X0, X0 + corner), (X1 - corner, X1)):
            T.box(xc0, ya, H, xc1, yb, H + TOPH, 2)
        yr = y - s * 1.2
        for zz in (H + 0.55, H + 1.1):
            T.box(X0 + corner, yr - 0.025, zz - 0.025, X1 - corner, yr + 0.025, zz + 0.025, 3)
        n = int((X1 - X0) / 1.5)
        for k in range(n + 1):
            xx = X0 + corner + (X1 - X0 - 2 * corner) * k / n
            T.box(xx - 0.02, yr - 0.02, H, xx + 0.02, yr + 0.02, H + 1.1, 3)
    # ---- end walls (west x=X1 facing +x as in the photo; east the same, mirrored)
    for x, s in ((X1, 1), (X0, -1)):
        ya, yb = (Y0, Y1) if s > 0 else (Y1, Y0)
        quad(W, [(x, ya, 0.0), (x, yb, 0.0), (x, yb, H + TOPH), (x, ya, H + TOPH)], 0)
        # column of small windows near the north corner, brown box surrounds on the upper floors;
        # a brown strip of stair windows beside it (photo: left face)
        yc = Y0 + 4.2 if s > 0 else Y1 - 4.2
        ys = Y0 + 5.9 if s > 0 else Y1 - 5.9
        for f_ in range(NF):
            z = f_ * FH
            zz0, zz1 = z + 1.0, z + 2.2
            G.bm.faces.new([G.bm.verts.new(v) for v in ((x + s * 0.01, yc - 0.45 * s, zz0), (x + s * 0.01, yc + 0.45 * s, zz0),
                                                       (x + s * 0.01, yc + 0.45 * s, zz1), (x + s * 0.01, yc - 0.45 * s, zz1))])
            T.box(*sorted((x, x + s * 0.06))[:1], yc - 0.5, zz0 - 0.05, *sorted((x, x + s * 0.06))[1:], yc + 0.5, zz0, 0)
            if f_ >= NF - 4:                                    # brown box surrounds at the top
                xa_, xb_ = sorted((x, x + s * 0.35))
                T.box(xa_, yc - 0.75, zz0 - 0.25, xb_, yc + 0.75, zz0 - 0.1, 1)
                T.box(xa_, yc - 0.75, zz1 + 0.1, xb_, yc + 0.75, zz1 + 0.25, 1)
                T.box(xa_, yc - 0.75, zz0 - 0.25, xb_, yc - 0.6, zz1 + 0.25, 1)
                T.box(xa_, yc + 0.6, zz0 - 0.25, xb_, yc + 0.75, zz1 + 0.25, 1)
            # stair strip: tall window over a brown panel
            G.bm.faces.new([G.bm.verts.new(v) for v in ((x + s * 0.02, ys - 0.5 * s, z + 1.3), (x + s * 0.02, ys + 0.5 * s, z + 1.3),
                                                       (x + s * 0.02, ys + 0.5 * s, z + FH - 0.2), (x + s * 0.02, ys - 0.5 * s, z + FH - 0.2))])
            xa_, xb_ = sorted((x, x + s * 0.02))
            T.box(xa_, ys - 0.55, z - 0.2, xb_, ys + 0.55, z + 1.3, 1)
        # two big cut-outs in the top storey of the end wall (photo): dark roof-terrace openings
        for yo0, yo1 in ((Y0 + 3.0, Y0 + 7.0), (Y0 + 7.6, Y1 - 3.0)):
            xa_, xb_ = sorted((x, x - s * 0.3))
            T.box(xa_ - 0.005 * s, yo0, H + 0.3, xb_ + 0.005 * s, yo1, H + TOPH - 0.9, 1)
    # roof slab
    quad(W, [(X0, Y0, H), (X1, Y0, H), (X1, Y1, H), (X0, Y1, H)], 2)
    # ground floor entrance on the south face (GUESS: hidden in the photo)
    xm = (X0 + X1) / 2
    T.box(xm - 3.5, Y1, 3.0, xm + 3.5, Y1 + 2.4, 3.3, 2)
    T.box(xm - 0.12 - 3.3, Y1 + 2.0, 0.0, xm + 0.12 - 3.3, Y1 + 2.3, 3.0, 2)
    T.box(xm - 0.12 + 3.3, Y1 + 2.0, 0.0, xm + 0.12 + 3.3, Y1 + 2.3, 3.0, 2)
    W.finish(recalc=False)
    T.finish(recalc=False)
    G.finish(recalc=False)
