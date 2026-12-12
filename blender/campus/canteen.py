"""餐厅 — 智慧餐饮文化中心 (site plan xuesheng_canting + minzu_canting, one canteen: owner) from the owner's
photos refs/canteen/ (2026-12-11): from the low courts south of it, and from the track (west).

What the photos show:
  - beige tiled walls; a dark red (maroon) band along the top of the walls (track photo);
  - the south front of the main block (3 floors): across the top floor the characters 智慧餐饮文化中心
    (owner: that is the text) with the round school badge on their left; three wide windows on the
    2nd floor; on the ground floor a glass front with a maroon portal round the middle door;
  - left of it (west) a block with smaller windows (more floors) and air-conditioner units;
  - the west face towards the track: rows of windows, the maroon top band, a small round badge high
    up at its south end.

GUESSES: every size (proportions from the photos), that the block with small windows is the west part of
the site plan (minzu_canting), 4 lower floors under the same roof line as the main block (the photos cut
off both roofs), which stretch of the south face carries the sign (the straight one
next to the taller block), the font (黑体), the north and east faces (plain windows).
"""
import math
from mathutils import Vector
from cbuild import MB, mat, text_obj
import sports

F_HEI = r'C:\Windows\Fonts\simhei.ttf'
SIGN = '智慧餐饮文化中心'
# the straight stretch of the main block's south face that carries the sign (west end first)
FRONT_A, FRONT_B = (-125.31, 82.16), (-142.71, 82.5)
FH_MAIN, FH_WEST = 4.0, 3.0          # main block 3 floors, west block 4: the same roof line (GUESS)


def materials():
    return {
        'tile': mat('canteen_tile', (0.70, 0.63, 0.50), rough=0.7, var=0.25, var_scale=2.0, dark=0.9),
        'maroon': mat('canteen_maroon', (0.28, 0.06, 0.05), rough=0.55),
        'frame': mat('canteen_frame', (0.17, 0.17, 0.18), rough=0.4, metal=0.5),
        'letters': mat('canteen_letters', (0.83, 0.81, 0.77), rough=0.5),
        'ac': mat('ac_unit', (0.80, 0.80, 0.78), rough=0.5),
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


def build(M, C, building, b_main, b_west):
    T = materials()
    M['canteen_tile'] = T['tile']
    fa, fb = Vector((*FRONT_A, 0)), Vector((*FRONT_B, 0))

    def skip_front(a, c):
        return (_near(a, fa) and _near(c, fb)) or (_near(a, fb) and _near(c, fa))
    main = dict(b_main, floors=3)
    west = dict(b_west, floors=4)
    Hm = building(M, C, main, 'hall', {'wall': 'canteen_tile', 'fh': FH_MAIN, 'skip_win': skip_front})
    Hw = building(M, C, west, 'hall', {'wall': 'canteen_tile', 'fh': FH_WEST, 'sp': 3.4, 'ww': 1.6,
                                       'wh': 1.6})
    d = MB('canteen_detail', [T['maroon'], T['frame'], M['glass'], T['ac'], T['tile']], C)
    _cornice(d, main['polygon'], Hm, 0)
    _cornice(d, west['polygon'], Hw, 0)

    # ---- the sign front (main block, south): s from the west end (left in the photo), t out, z up
    L = (fb - fa).length
    u = (fb - fa) / L
    n = _outward(fa, fb, main['polygon'])

    def P(s, t, z):
        return fa + u * s + n * t + Vector((0, 0, z))

    def box(s0, s1, t0, t1, z0, z1, mi):
        c = P((s0 + s1) / 2, (t0 + t1) / 2, 0)
        d.bar(Vector((*c.xy, (z0 + z1) / 2)) - u * (s1 - s0) / 2, Vector((*c.xy, (z0 + z1) / 2)) + u * (s1 - s0) / 2,
              t1 - t0, z1 - z0, mi)
    mid = L / 2
    z1f, z2f, z3f = 0.6, 0.6 + FH_MAIN, 0.6 + 2 * FH_MAIN
    # ground floor: glass front either side, maroon portal round the middle door
    for s0, s1 in ((mid - 6.6, mid - 2.4), (mid + 2.4, mid + 6.6)):
        box(s0, s1, 0.02, 0.05, z1f + 0.3, z2f - 0.5, 2)
        k = 4
        for i in range(k + 1):
            s_ = s0 + (s1 - s0) * i / k
            box(s_ - 0.05, s_ + 0.05, 0.02, 0.14, z1f + 0.3, z2f - 0.5, 1)
        for z_ in (z1f + 0.3, z1f + 2.4, z2f - 0.5):
            box(s0, s1, 0.02, 0.14, z_ - 0.05, z_ + 0.05, 1)
    box(mid - 2.1, mid + 2.1, 0.0, 0.6, z2f - 0.55, z2f + 0.1, 0)          # portal lintel
    for e in (-1, 1):
        box(mid + e * 2.1 - 0.45 * (e > 0), mid + e * 2.1 + 0.45 * (e < 0), 0.0, 0.6, 0.0, z2f - 0.55, 0)
    box(mid - 1.65, mid + 1.65, 0.02, 0.05, z1f, z2f - 0.55, 2)             # door glass
    box(mid - 0.04, mid + 0.04, 0.02, 0.12, z1f, z2f - 0.55, 1)
    box(mid - 1.65, mid + 1.65, 0.02, 0.12, z1f + 2.5, z1f + 2.6, 1)
    # 2nd floor: three wide windows
    for c_ in (mid - 5.2, mid, mid + 5.2):
        s0, s1 = c_ - 1.9, c_ + 1.9
        za, zb = z2f + 0.9, z2f + 3.2
        box(s0, s1, 0.02, 0.05, za, zb, 2)
        for s_ in (s0, c_, s1):
            box(s_ - 0.06, s_ + 0.06, 0.02, 0.14, za, zb, 1)
        for z_ in (za, zb):
            box(s0 - 0.06, s1 + 0.06, 0.02, 0.14, z_ - 0.06, z_ + 0.06, 1)
    # top floor: the characters, the badge on their left
    size = 1.7
    zc = z3f + FH_MAIN / 2 - 0.1
    tc = P(mid + 0.9, 0.06, zc)
    yaw = math.atan2(u.y, u.x)
    text_obj('canteen_sign', SIGN, F_HEI, size, tc, (math.pi / 2, 0, yaw), T['letters'], C, extrude=0.06)
    _badge(C, P(mid + 0.9 - len(SIGN) * size / 2 - 1.2, 0.04, zc), n, 0.95, 'canteen_badge')

    # ---- the taller west block: air-conditioner units beside its south windows (photo), badge on the
    # west face high up at the south end (track photo)
    wp = west['polygon']
    m = len(wp)
    for i in range(m):
        a, c = Vector((*wp[i], 0)), Vector((*wp[(i + 1) % m], 0))
        Le = (c - a).length
        if Le < 3.4:
            continue
        o = _outward(a, c, wp)
        ue = (c - a) / Le
        if o.y > 0.9:                                   # south face: AC units
            k = int((Le - 1.0) // 3.4)
            for j in range(k):
                ctr = a + ue * ((j + 0.5 - k / 2) * 3.4 + Le / 2)
                for f in range(1, 4):
                    z0 = 0.6 + f * FH_WEST + 0.35
                    p = ctr + ue * 1.25 + o * 0.25
                    d.bar(Vector((*p.xy, z0 + 0.28)) - ue * 0.4, Vector((*p.xy, z0 + 0.28)) + ue * 0.4, 0.45, 0.56, 3)
        if o.x > 0.9:                                   # west face (to the track): badge at the south end
            se, ne = (a, c) if a.y > c.y else (c, a)
            _badge(C, se + (ne - se).normalized() * 1.6 + o * 0.05 + Vector((0, 0, Hw - 1.0)), o,
                   0.7, 'canteen_badge_w')
    d.finish(recalc=False)
    return {'xuesheng_canting': Hm, 'minzu_canting': Hw}
