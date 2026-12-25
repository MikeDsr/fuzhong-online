"""South end of the campus (owner photos, in chat): 南门, the name stone inside it, and the 体育馆 with the
bridge from its 2nd floor to the sports ground.

南门 (from the street): a tall portal clad in pinkish-beige stone slabs. Two massive pillars with dark
granite plinths and bronze lanterns frame the main opening; across it a white lintel with a row of
stepped white fins above, downlights in its soffit. On the attic, gold characters 西北師範大學附屬中學 and
the round school badge (copied from the photo). Side passages under white flat canopies; lower guard
rooms at both ends (seen from the track). A brown retractable gate with two control posts.
Inside, facing the gate: a long sandy boulder with the gold name 西北师范大学附属中学 on a paved plaza.

体育馆 (from the track): dark red walls with rows of windows, tall white round columns on the field
side under a curved roof that overhangs a lot (white fascia panels, a steel space frame under it),
leaning brick volumes pierced by small square holes at the east corners, red stairs up along the north
face to the 2nd floor, and (owner) a bridge from the 2nd floor across
玄风桥路 to the sports ground that you can walk over. Owner (2026-12-16): at the 2nd floor an open terrace
runs right round the gym (walk a full loop); the stair comes up beside it (terrace()). B站 video
附中·浮光掠影 (2017), 2:01-2:04 (owner: use it): the north face and its red stairs (gym_stair). The building itself: gym.py
(outside), gym_in.py (inside), gym_plan.py (the plan both use); here its terrace, stairs and bridge.

GUESSES: every size (the photos give proportions only), the guard rooms, what the gate's back looks
like up close, the bridge's position/width (photo from 玄风桥路, 2026-12-11: arch, balustrade, no roof), the 2nd-floor level (+5.3 m over the
gym's ground; owner: the bridge is higher than first built), the gym's other three sides. Fonts: 华文楷体 for the gate (华文行楷 has no traditional
characters), 华文行楷 for the stone. The gym and the bridge stand on the low level, so they are built
after terrain.apply() with absolute heights.
"""
import math
import bpy
from mathutils import Vector
import gym
import gym_plan
import plaza
import sports
from cbuild import MB, mat, text_obj

D = plaza.D
plaza.TEX_SIZE.update({'gate_stone': 2.4, 'gym_tower': 3.0, 'school_badge': 1.0})
F_KAI = r'C:\Windows\Fonts\STKAITI.TTF'
F_XK = r'C:\Windows\Fonts\STXINGKA.TTF'


def _m(name, *a, **k):
    return bpy.data.materials.get(name) or mat(name, *a, **k)


def materials():
    return {
        'stone': plaza.detail_mat('gate_stone', 0.6),
        'white': _m('gate_white_stone', (0.70, 0.69, 0.66), rough=0.5, var=0.3, var_scale=3, dark=0.9),
        'granite': _m('black_granite', (0.012, 0.012, 0.014), rough=0.22, spec=0.35, var=0.7, var_scale=45,
                      dark=2.6, rough_var=0.06),
        'gold': _m('gold_leaf', (0.80, 0.55, 0.18), rough=0.25, metal=1.0),   # lit live in the web (a baked metal is black)
        'bronze': _m('lantern_bronze', (0.35, 0.22, 0.08), rough=0.35, metal=0.9),
        'glow': _m('lantern_glass', (0.85, 0.65, 0.30), rough=0.4),
        'dark': _m('downlight_dark', (0.05, 0.05, 0.05), rough=0.4),
        'brown': _m('retract_gate_brown', (0.10, 0.06, 0.04), rough=0.4, metal=0.6),
        'grey': _m('metal_gray', (0.35, 0.36, 0.37), metal=0.6, rough=0.4),
        'glass': _m('glass_dark', (0.02, 0.03, 0.035), rough=0.05, spec=0.9),
        'boulder': _m('name_boulder', (0.30, 0.235, 0.165), rough=0.9, var=0.7, var_scale=1.2, dark=0.7,
                      bump=0.5, bump_scale=5),
        'gymwall': _m('gym_wall', (0.28, 0.12, 0.08), rough=0.75, var=0.4, var_scale=1, dark=0.85),
        'tower': plaza.detail_mat('gym_tower', 0.8),
        'col': _m('gym_column', (0.72, 0.72, 0.70), rough=0.5, var=0.2, var_scale=2, dark=0.9),
        'fascia': _m('gym_fascia', (0.75, 0.76, 0.76), rough=0.35, metal=0.4),
        'frame': _m('space_frame', (0.62, 0.63, 0.64), rough=0.4, metal=0.6),
        'roof': _m('roof_concrete', (0.22, 0.215, 0.20), rough=0.9, var=0.5, var_scale=0.3, dark=0.8),
        'winframe': _m('window_frame', (0.62, 0.63, 0.62), metal=0.3, rough=0.4),
        'conc': _m('bridge_concrete', (0.42, 0.41, 0.39), rough=0.85, var=0.4, var_scale=1, dark=0.85),
        'steel': _m('rail_steel', (0.55, 0.56, 0.57), rough=0.35, metal=0.8),
        'plinth': _m('plinth_stone', (0.30, 0.29, 0.27), rough=0.7, var=0.5, var_scale=4, dark=0.8),
        'balu': _m('balustrade_stone', (0.56, 0.47, 0.44), rough=0.75, var=0.3, var_scale=3, dark=0.9),
        'arch': _m('bridge_arch', (0.66, 0.66, 0.64), rough=0.8, var=0.3, var_scale=1.5, dark=0.9),
        'tedge': _m('gym_terrace_edge', (0.40, 0.15, 0.09), rough=0.7, var=0.3, var_scale=2, dark=0.9),
    }


class Frame:
    """Local frame: s along u, t along n (horizontal), z up."""

    def __init__(self, c, u, n, z0=0.0):
        self.c = Vector((c[0], c[1], z0))
        self.u = Vector((u[0], u[1], 0)).normalized()
        self.n = Vector((n[0], n[1], 0)).normalized()
        self.flip = self.u.cross(self.n).z < 0         # left-handed frame: reverse windings

    def __call__(self, s, t, z):
        return self.c + self.u * s + self.n * t + Vector((0, 0, z))

    def box(self, mb, s0, t0, z0, s1, t1, z1, m=0):
        """Oriented box (6 quads, outward normals)."""
        s0, s1 = sorted((s0, s1))
        t0, t1 = sorted((t0, t1))
        z0, z1 = sorted((z0, z1))
        P = [self(s, t, z) for z in (z0, z1) for t in (t0, t1) for s in (s0, s1)]
        bm = mb.bm
        vs = [bm.verts.new(p) for p in P]
        for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
            f = bm.faces.new([vs[i] for i in (q[::-1] if self.flip else q)])
            f.material_index = m
        return vs

    def yaw(self):
        return math.atan2(self.u.y, self.u.x)


# ---------------------------------------------------------------- 南门
def south_gate(C, M):
    g = D['nanmen']
    F = Frame(g['c'], g['u'], g['n'])
    d = g['d'] / 2
    mb = MB('nanmen', [M['stone'], M['white'], M['granite'], M['dark'], M['glass']], C)
    H, LZ = 11.6, 6.8                                   # attic top, lintel underside
    # pillars and wings, s ranges
    F.box(mb, -12.5, -d, 0.0, -9.7, d, H)              # left block (side passage cut below)
    F.box(mb, 9.7, -d, 0.0, 12.5, d, H)
    F.box(mb, -9.7, -d, 0.0, -6.5, d, H)               # inner pillars
    F.box(mb, 6.5, -d, 0.0, 9.7, d, H)
    F.box(mb, -6.5, -d, LZ + 0.8, 6.5, d, H)           # attic over the opening
    F.box(mb, -17.0, -d + 0.4, 0.0, -12.5, d - 0.4, 5.6)   # guard rooms (lower wings)
    F.box(mb, 12.5, -d + 0.4, 0.0, 17.0, d - 0.4, 5.6)
    for sg in (-1, 1):
        # pilasters on both faces of the inner pillars, granite plinths
        for tt in (d, -d):
            o = 0.45 if tt > 0 else -0.45
            F.box(mb, sg * 9.3 if sg < 0 else 6.9, tt, 0.0, sg * 6.9 if sg < 0 else 9.3, tt + o, LZ + 1.9)
            F.box(mb, sg * 9.4 if sg < 0 else 6.8, tt, 0.0, sg * 6.8 if sg < 0 else 9.4, tt + o * 1.15, 1.6, 2)
        # side passage: dark opening, white canopy
        s0, s1 = (-11.6, -9.7) if sg < 0 else (9.7, 11.6)
        for tt in (d + 0.01, -d - 0.01):
            F.box(mb, s0, tt - 0.02, 0.0, s1, tt + 0.02, 5.5, 4)
        F.box(mb, -17.3 if sg < 0 else 9.7, -d - 1.4, 5.6, -9.7 if sg < 0 else 17.3, d + 1.4, 6.0, 1)
        # guard-room door + windows (street side; GUESS)
        F.box(mb, sg * 15.6 - 0.6, d - 0.38, 0.0, sg * 15.6 + 0.6, d - 0.36, 2.4, 4)
    # lintel + fins + soffit downlights
    F.box(mb, -6.5, -d - 0.25, LZ, 6.5, d + 0.25, LZ + 0.8, 1)
    for i in range(12):
        s = -6.05 + i * 1.1
        hgt = 1.0 + 0.45 * (i % 2)
        for tt in (d + 0.25, -d - 0.25):
            o = 0.3 if tt > 0 else -0.3
            F.box(mb, s - 0.18, tt - o, LZ + 0.8, s + 0.18, tt, LZ + 0.8 + hgt, 1)
            F.box(mb, s - 0.18, tt - o * 0.5, LZ + 0.8 + hgt, s + 0.18, tt, LZ + 1.05 + hgt, 1)
    for i in range(4):
        for tt in (-1.4, 1.4):
            p = F(-4.5 + i * 3.0, tt, LZ - 0.01)
            mb.cyl(p, p + Vector((0, 0, 0.02)), 0.22, 3, seg=12)
    plaza.detail_uv(mb)
    mb.finish(recalc=False)
    # lanterns on the street faces of the pilasters
    ln = MB('nanmen_lanterns', [M['bronze'], M['glow']], C)
    for s in (-9.45, 9.45):
        p = F(s, d + 0.7, 5.3)
        ln.cyl(p, p + Vector((0, 0, 1.0)), 0.17, 1, seg=12)
        ln.cyl(p - Vector((0, 0, 0.06)), p, 0.2, 0, seg=12)
        ln.cyl(p + Vector((0, 0, 1.0)), p + Vector((0, 0, 1.12)), 0.21, 0, seg=12)
        ln.bar(p + Vector((0, 0, 0.5)) - F.n * 0.25, p + Vector((0, 0, 0.5)), 0.04, 0.04, 0)
    ln.finish(recalc=False)
    # name + badge on the attic (street side), copied from the photo
    yaw = F.yaw()
    # seen from the street +s is on the left: badge left, name to its right (photo)
    p = F(-1.0, d + 0.03, 9.7)
    text_obj('nanmen_name', '西北師範大學附屬中學', F_KAI, 1.7, p, (math.pi / 2, 0, yaw + math.pi),
             M['gold'], C, extrude=0.04)
    b = MB('nanmen_badge', [sports.panel_mat('school_badge')], C)
    bc = F(9.0, d + 0.05, 9.75)
    bm = b.bm
    uvl = bm.loops.layers.uv.new('detail')
    ring = [bm.verts.new(bc + F.u * (0.85 * math.cos(a)) + Vector((0, 0, 0.85 * math.sin(a))))
            for a in [2 * math.pi * k / 32 for k in range(32)]]
    f = bm.faces.new(ring)
    for lp, k in zip(f.loops, range(32)):
        a = 2 * math.pi * k / 32
        lp[uvl].uv = (0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a))
    f.normal_update()                       # (faces.new leaves the normal at zero)
    if f.normal.dot(F.n) < 0:
        f.normal_flip()
    b.finish(recalc=False)
    # retractable gate: left half drawn across, right half folded at the pillar; control posts
    rg = MB('nanmen_retract', [M['brown'], M['grey']], C)
    tt = d - 1.0
    s = -6.3
    while s < -0.3:
        rg.bar(F(s, tt, 0.12), F(s + 0.35, tt, 1.55), 0.04, 0.04, 0)
        rg.bar(F(s + 0.35, tt, 0.12), F(s, tt, 1.55), 0.04, 0.04, 0)
        s += 0.35
    F.box(rg, -6.4, tt - 0.05, 1.5, -0.3, tt + 0.05, 1.6, 0)
    F.box(rg, -6.4, tt - 0.05, 0.08, -0.3, tt + 0.05, 0.16, 0)
    F.box(rg, 5.0, tt - 0.25, 0.08, 6.4, tt + 0.25, 1.6, 0)
    for s in (-0.25, 0.6):
        F.box(rg, s - 0.2, tt - 0.15, 0.0, s + 0.2, tt + 0.15, 1.25, 1)
    rg.finish(recalc=False)


def name_stone(C, M):
    """Long boulder facing the gate, gold 西北师范大学附属中学 on its flattened face (photo)."""
    import random
    from mathutils import noise
    import bmesh
    g, st = D['nanmen'], D['name_stone']
    F = Frame(st['c'], g['u'], g['n'])
    L, Hs = st['len'], st['h']
    mb = MB('name_stone', [M['boulder']], C)
    res = bmesh.ops.create_icosphere(mb.bm, subdivisions=4, radius=1.0)
    for v in res['verts']:
        p = v.co.copy()
        k = 1.0 + 0.2 * noise.noise(p * 1.7 + Vector((3, 1, 7))) + 0.07 * noise.noise(p * 5.0)
        s, t, z = p.x * k * L / 2, p.y * k * 0.85, max(0.0, p.z * k + 0.35) * Hs / 1.35
        z *= 1.0 - 0.35 * max(0.0, abs(p.x)) ** 2                    # lower at the ends, ridge in the middle
        if t > 0.42:                                                 # flattened face toward the gate
            t = 0.42 + (t - 0.42) * 0.15
        v.co = F(s, t, z - 0.05)
    for f in mb.bm.faces:
        f.smooth = True
    mb.finish()
    p = F(0.0, 0.53, Hs * 0.5)
    text_obj('name_stone_text', '西北师范大学附属中学', F_XK, 0.78, p, (math.pi / 2, 0, F.yaw() + math.pi),
             M['gold'], C, extrude=0.015)


# ---------------------------------------------------------------- 体育馆 + bridge (after terrain.apply)
def _north_frame(pts, ctr, f0, z0, north=True):
    """Frame on the gym's north (or south) face: s from the field-side corner f0 to the west, t out."""
    n = len(pts)
    i = min(range(n), key=lambda k: (pts[k] - f0).length)
    a, c = pts[i], pts[(i + (1 if north else -1)) % n]
    u = (c - a).normalized()
    o = Vector((u.y, -u.x, 0))
    if o.dot((a + c) / 2 - ctr) < 0:
        o = -o
    return Frame(a, u, o, z0), (c - a).length


def _sheared(F, mb, s0, s1, t0, t1, a0, b0, a1, b1, m):
    """Solid from s0 to s1, t0 to t1: z from a0 to b0 at s0, from a1 to b1 at s1 (sloping foot and top)."""
    P = [F(s0, t0, a0), F(s1, t0, a1), F(s1, t1, a1), F(s0, t1, a0),
         F(s0, t0, b0), F(s1, t0, b1), F(s1, t1, b1), F(s0, t1, b0)]
    cen = sum(P, Vector()) / 8
    bm = mb.bm
    pv = [bm.verts.new(p) for p in P]
    for q in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (3, 2, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5)):
        f = bm.faces.new([pv[i] for i in q])
        f.material_index = m
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - cen) < 0:
            f.normal_flip()


def gym_stair(C, M, b, sT, sE, north, name):
    """Red stair along the gym's north (south) face up to the 2nd floor, rising to the west (B_2m01.jpg, gym_corner_web.jpg): two flights
    with a landing between them, solid red parapets under a white coping, a landing from sT to sE at the top. The parapets reach down to
    the ground outside; the steps lie between them (nothing in one plane with their outer faces: that flickered).
    GUESSES: the width, the step count."""
    import terrain
    z = D['gym_bridge']['z']
    pts = [Vector((x, y, 0)) for x, y in b['polygon']]
    ctr = sum(pts, Vector()) / len(pts)
    N, _ = _north_frame(pts, ctr, Vector((*D['gym_bridge']['face'][0 if north else 1], 0)), 0.0, north)
    t0, t1 = GSTAIR_T
    w, ph, run, nst, mid = 0.2, 1.0, 0.3, 15, 1.4
    g = terrain.height(*N(sT - 10.0, (t0 + t1) / 2, 0)[:2])
    rr = (z - g) / (2 * nst)
    zm = z - nst * rr
    mb = MB(name, [M['arch'], M['tedge'], M['col']], C)
    i0, i1 = t0 + w, t1 - w                                                         # between the parapets
    foot = g - 0.3
    for zt, s in ((z, sT), (zm, sT - nst * run - mid)):                             # flights
        for k in range(nst):
            top = zt - (k + 1) * rr
            if top - g > 0.02:
                N.box(mb, s - (k + 1) * run, i0, max(foot, top - 1.2), s - k * run, i1, top, 0)
    sm = sT - nst * run
    N.box(mb, sm - mid, i0, zm - 0.35, sm, i1, zm, 0)                               # the landing halfway
    N.box(mb, sT, GT0, z - 0.35, sE - w, i1, z, 0)                                 # top landing, from the terrace's edge
    sB = sm - mid - nst * run
    cap = lambda s0, s1, z0, z1, ta, tb: _sheared(N, mb, s0, s1, ta - 0.03, tb + 0.03, z0, z0 + 0.06, z1, z1 + 0.06, 2)     # noqa: E731
    h = lambda q: q + ph                                                            # noqa: E731
    for ta, tb, outer in ((t0, i0, False), (i1, t1, True)):
        _sheared(N, mb, sB, sm - mid, ta, tb, foot, h(g + rr), foot, h(zm), 1)
        cap(sB - 0.03, sm - mid, h(g + rr), h(zm), ta, tb)
        _sheared(N, mb, sm - mid, sm, ta, tb, foot, h(zm), foot, h(zm), 1)
        cap(sm - mid, sm, h(zm), h(zm), ta, tb)
        _sheared(N, mb, sm, sT, ta, tb, zm - 0.75, h(zm), z - 0.75, h(z), 1)        # the upper flight hangs free, a thick slab
        cap(sm, sT, h(zm), h(z), ta, tb)
    _sheared(N, mb, sT, sE, i1, t1, z - 0.75, h(z), z - 0.75, h(z), 1)              # round the top landing
    cap(sT, sE + 0.03, h(z), h(z), i1, t1)
    N.box(mb, sE - w, GT0, z - 0.75, sE, i1, h(z), 1)
    N.box(mb, sE - w - 0.03, GT0, h(z), sE + 0.03, i1 - 0.03, h(z) + 0.06, 2)
    for a, b_, za, zb in ((sm, sT, zm - 0.75, z - 0.75), (sT, sE - w, z - 0.75, z - 0.75)):   # closed underneath
        f = mb.bm.faces.new([mb.bm.verts.new(p) for p in (N(a, i0, za), N(b_, i0, zb), N(b_, i1, zb), N(a, i1, za))])
        f.material_index = 1
        f.normal_update()
        if f.normal.z > 0:
            f.normal_flip()
    f = mb.bm.faces.new([mb.bm.verts.new(p) for p in (N(sT, GT0, z - 0.75), N(sE - w, GT0, z - 0.75), N(sE - w, i0, z - 0.75), N(sT, i0, z - 0.75))])
    f.material_index = 1
    f.normal_update()
    if f.normal.z > 0:
        f.normal_flip()
    N.box(mb, sT, t0, z - 0.75, sT + 0.001, i0, z - 0.35, 1)
    p = N((sT + sE) / 2, (t0 + t1) / 2, 0)                                         # a pier under the landing
    mb.cyl(Vector((p.x, p.y, foot)), Vector((p.x, p.y, z - 0.75)), 0.22, 2, seg=16)
    mb.finish(recalc=False)


# 2nd-floor terrace (owner 2026-12-16): from the stair you come out on an open platform that runs right round
# the gym at the 2nd floor, so you can walk a full loop. On the field (east) side it is wide enough to take
# the colonnade (the columns stand in it, near its edge), in the west likewise; along the north and south
# faces it passes behind the brick screen (gym.skin), then lies open between columns. Edge: a terracotta
# band, a light steel railing (web photo).
# GUESSES: the widths, the post spacing, the railing pattern, the band colour.
T_W, T_WE = 3.6, 4.3                                   # terrace width north and south; on the two ends
T_SLAB = 0.35
# the road stair: its top landing (s) and its strip (t), just outside the east terrace, between the cedars;
# the landing is as long as the stair is wide: that is the opening in the terrace railing (owner: the first
# one was far too small)
STAIR_S, STAIR_T, STAIR_L = 10.2, (4.35, 6.2), 1.7
# the red stairs along the north face (s from the field-side corner to the west): one lands in the screen's recess, one on the open
# part of the terrace; the south face has the same (GUESS; its western one is seen through the window under the big screen)
GSTAIRS = ((gym.LAND1[0], gym.LAND1[1] - 0.01), (53.2, 55.7))      # top landing: from, to
GSTAIR_T, GT0 = (gym.Q1 + 0.09, gym.Q1 + 1.88), T_W - 0.01         # its strip before the wall; where the landings begin


def _terrace_ring(pts, ctr, widths):
    """Outer corners of the terrace: each edge pushed out by its width, neighbours meeting in a mitre."""
    n = len(pts)
    lines = []
    for i in range(n):
        a, c = pts[i], pts[(i + 1) % n]
        u = (c - a).normalized()
        o = Vector((u.y, -u.x, 0))
        if o.dot((a + c) / 2 - ctr) < 0:
            o = -o
        lines.append((a + o * widths[i], u, o))
    out = []
    for i in range(n):
        (p0, u0, _), (p1, u1, _) = lines[i - 1], lines[i]
        den = u0.x * u1.y - u0.y * u1.x                # p0 + u0 a = p1 + u1 b
        d = p1 - p0
        a_ = (d.x * u1.y - d.y * u1.x) / den
        out.append(p0 + u0 * a_)
    return out, [l[2] for l in lines]


def terrace(C, M, b, zb, F):
    import terrain
    br = D['gym_bridge']
    z = br['z'] - 0.008                                # (just under the bridge deck where they overlap)
    pts = [Vector((x, y, 0)) for x, y in b['polygon']]
    n = len(pts)
    ctr = sum(pts, Vector()) / n
    f0, v = Vector((*br['face'][0], 0)), Vector((*br['v'], 0))
    east = [i for i in range(n)
            if abs((pts[i] - f0).dot(Vector((*br['u'], 0)))) < 0.5 and abs((pts[(i + 1) % n] - f0).dot(Vector((*br['u'], 0)))) < 0.5]
    long_ = [(pts[(i + 1) % n] - pts[i]).length > 50 for i in range(n)]              # the north and south edges
    widths = [T_W if long_[i] else T_WE for i in range(n)]
    outer, outs = _terrace_ring(pts, ctr, widths)
    rail_ring, _ = _terrace_ring(pts, ctr, [w - 0.08 for w in widths])
    mb = MB('gym_terrace', [M['arch'], M['tedge'], M['col'], M['steel']], C)
    bm = mb.bm

    def face(ps, m, up=None, away=None):
        f = bm.faces.new([bm.verts.new(p) for p in ps])
        f.material_index = m
        f.normal_update()
        if (up is not None and f.normal.z * up < 0) or (away is not None and f.normal.dot(away) < 0):
            f.normal_flip()
    for i in range(n):
        j = (i + 1) % n
        a, c, qa, qc = pts[i], pts[j], outer[i], outer[j]
        Z = lambda p, h: Vector((p.x, p.y, h))
        face([Z(a, z), Z(c, z), Z(qc, z), Z(qa, z)], 0, up=1)                                   # walking surface
        face([Z(a, z - T_SLAB), Z(c, z - T_SLAB), Z(qc, z - T_SLAB), Z(qa, z - T_SLAB)], 2, up=-1)   # soffit
        face([Z(qa, z - T_SLAB), Z(qc, z - T_SLAB), Z(qc, z + 0.06), Z(qa, z + 0.06)], 1, away=outs[i])   # band
        ia, ic = rail_ring[i], rail_ring[j]                                                    # low kerb
        face([Z(qa, z + 0.06), Z(qc, z + 0.06), Z(ic, z + 0.06), Z(ia, z + 0.06)], 1, up=1)
        face([Z(ia, z), Z(ic, z), Z(ic, z + 0.06), Z(ia, z + 0.06)], 1, away=-outs[i])
    # railing round the outer edge; gaps where the bridge and the road stair's landing meet it (east face)
    # (and on the north face where the north stair lands). Per edge: a reference point and direction for s
    hw = br['w'] / 2
    s_br = (Vector((*br['s0'], 0)) - f0).dot(v)
    end = abs((Vector((*br['face'][1], 0)) - f0).dot(v))
    # (no railing within the leaning volumes at the corners and behind the brick screen)
    gapd = {i: (f0, v, [(-9, -0.3), (end + 0.3, end + 9), (s_br - hw + 0.05, s_br + hw - 0.05), (STAIR_S + 0.05, STAIR_S + STAIR_L - 0.05)]) for i in east}
    for i in range(n):
        if long_[i]:
            a, c = sorted((pts[i], pts[(i + 1) % n]), key=lambda p: min((p - f0).length, (p - Vector((*br['face'][1], 0))).length))
            gapd[i] = (a, (c - a).normalized(), [(-9, gym.X1), (GSTAIRS[1][0] + 0.02, GSTAIRS[1][1] - 0.18)])

    def rail(p0, p1):
        L = (p1 - p0).length
        if L < 0.2:
            return
        k = max(1, math.ceil(L / 1.5))
        for i in range(k + 1):
            q = p0.lerp(p1, i / k)
            mb.cyl(Vector((q.x, q.y, z)), Vector((q.x, q.y, z + 1.1)), 0.03, 3, seg=8)
        for h, r in ((1.1, 0.035), (0.6, 0.02), (0.15, 0.02)):
            mb.cyl(Vector((p0.x, p0.y, z + h)), Vector((p1.x, p1.y, z + h)), r, 3, seg=8)
    for i in range(n):
        a, c = rail_ring[i], rail_ring[(i + 1) % n]
        if i not in gapd:
            rail(a, c)
            continue
        ref, dirn, gaps = gapd[i]
        sa, sc = (a - ref).dot(dirn), (c - ref).dot(dirn)
        d = (c - a) / (sc - sa)                          # along the edge per metre of s
        lo, hi = min(sa, sc), max(sa, sc)
        runs, cur = [], lo
        for g0, g1 in sorted(gaps):
            if g0 > cur:
                runs.append((cur, min(g0, hi)))
            cur = max(cur, g1)
        if cur < hi:
            runs.append((cur, hi))
        for r0, r1 in runs:
            rail(a + d * (r0 - sa), a + d * (r1 - sa))
    # (it rests on the columns and the screen: gym.py)
    plaza.detail_uv(mb)
    mb.finish(recalc=False)                         # (normals set face by face above)


def bridge(C, M, F, zb):
    """Bridge from the gym's 2nd floor (zb + 5.3) across 玄风桥路 to the sports ground; field-side steps; the
    long stair from the road up along the facade. Owner photo from 玄风桥路 (2026-12-11): a light concrete
    arch spans the road under the deck, a stone balustrade (posts and panels) on both sides, no roof.
    GUESS: the arch's exact span and rise, the balustrade's spacing."""
    br = D['gym_bridge']
    z = br['z']                                        # deck top (absolute) = 2nd floor
    w, L, run = br['w'], br['len'], br['run']
    B = Frame(br['s0'], br['u'], br['v'])              # s out to the field, t along the facade (south +)
    F = Frame(F.c, F.u, F.n, 0.0)                      # the gym's facade frame, absolute heights
    mb = MB('gym_bridge', [M['arch'], M['steel'], M['glass'], M['balu'], M['tedge']], C)
    hw = w / 2
    B.box(mb, -0.3, -hw, z - 0.7, L, hw, z, 0)         # deck + girder
    nf = br['field_steps']
    rise = z / nf                                      # down to the field (z = 0)
    for k in range(nf):
        B.box(mb, L + k * run, -hw, -0.1, L + (k + 1) * run, hw, z - (k + 1) * rise, 0)
    # the arch over 玄风桥路: a solid spandrel under the deck with an elliptic opening, a pier at each end
    sa, sb = 6.4, L                                    # springings (the road runs between them)
    zr0, zc = zb, z - 0.75                             # road level, crown of the opening
    sc, hs = (sa + sb) / 2, (sb - sa) / 2
    prof = [(sa - 0.8, zr0 - 0.3), (sa, zr0 - 0.3)]
    for k in range(25):
        a = math.pi * k / 24
        prof.append((sc - hs * math.cos(a), zr0 + (zc - zr0) * math.sin(a)))
    prof += [(sb, zr0 - 0.3), (sb + 0.6, zr0 - 0.3), (sb + 0.6, z - 0.7), (sa - 0.8, z - 0.7)]
    bm = mb.bm
    for t0, t1 in ((-hw, hw),):
        va = [bm.verts.new(B(s_, t0, z_)) for s_, z_ in prof]
        vb = [bm.verts.new(B(s_, t1, z_)) for s_, z_ in prof]
        fs = [bm.faces.new(va), bm.faces.new(list(reversed(vb)))]
        for i in range(len(prof)):
            j = (i + 1) % len(prof)
            fs.append(bm.faces.new((va[i], vb[i], vb[j], va[j])))
        for f_ in fs:
            f_.material_index = 0
    # the long stair down to the road (south, along the facade): just outside the 2nd-floor terrace (which
    # now takes the old landing in front of the door), from a small landing off the terrace's edge
    zr = zb
    nr = br['road_steps']
    rr = (z - zr) / nr
    t0, t1 = STAIR_T
    S0, S1 = STAIR_S + STAIR_L, STAIR_S + STAIR_L + nr * run
    F.box(mb, STAIR_S, T_WE - 0.02, z - 0.35, S0, t1, z, 0)                      # landing slab
    for k in range(nr):                                                         # treads on an inclined slab
        s_ = S0 + k * run
        F.box(mb, s_, t0, z - (k + 1) * rr - rr - 0.12, s_ + run, t1, z - (k + 1) * rr, 0)
    bm = mb.bm                                                                  # the slab (terracotta sides)
    th = 0.32
    top0, top1 = z - 2 * rr - 0.05, zr - 0.05                                   # under the treads' nosings
    P = [F(S0, t0, top0), F(S1, t0, top1), F(S1, t1, top1), F(S0, t1, top0),
         F(S0, t0, top0 - th), F(S1, t0, top1 - th), F(S1, t1, top1 - th), F(S0, t1, top0 - th)]
    cen = sum(P, Vector()) / 8
    pv = [bm.verts.new(p) for p in P]                                           # one closed solid
    for q in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (3, 2, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5)):
        f_ = bm.faces.new([pv[i] for i in q])
        f_.material_index = 4
        f_.normal_update()
        if f_.normal.dot(f_.calc_center_median() - cen) < 0:
            f_.normal_flip()
    for sp in (STAIR_S + STAIR_L / 2, (S0 + S1) / 2 - 1.5):                            # two slim piers under it
        zt_ = z - 0.35 if sp < S0 else top0 + (top1 - top0) * (sp - S0) / (S1 - S0) - th
        F.box(mb, sp - 0.2, (t0 + t1) / 2 - 0.2, zr - 0.3, sp + 0.2, (t0 + t1) / 2 + 0.2, zt_ + 0.02, 0)
    F.box(mb, 1.8, -0.06, z, 3.4, 0.02, z + 2.6, 2)    # 2nd-floor door (dark glass)
    # railings
    def rail(p0, p1, z0, z1):
        n = max(1, round((p1 - p0).length / 1.5))
        for i in range(n + 1):
            q = p0.lerp(p1, i / n)
            zz = z0 + (z1 - z0) * i / n
            mb.cyl(Vector((q.x, q.y, zz)), Vector((q.x, q.y, zz + 1.1)), 0.025, 1, seg=6)
        for h in (0.5, 1.1):
            mb.cyl(Vector((p0.x, p0.y, z0 + h)), Vector((p1.x, p1.y, z1 + h)), 0.025 if h < 1 else 0.032, 1, seg=6)

    def balustrade(s0, s1, t):
        """Stone posts with caps, a panel and a top rail between them."""
        n = max(1, round((s1 - s0) / 1.8))
        for i in range(n + 1):
            s_ = s0 + (s1 - s0) * i / n
            B.box(mb, s_ - 0.12, t - 0.12, z, s_ + 0.12, t + 0.12, z + 1.12, 3)
            B.box(mb, s_ - 0.16, t - 0.16, z + 1.12, s_ + 0.16, t + 0.16, z + 1.2, 3)
            if i < n:
                e = s0 + (s1 - s0) * (i + 1) / n
                B.box(mb, s_ + 0.12, t - 0.05, z + 0.12, e - 0.12, t + 0.05, z + 0.86, 3)
                B.box(mb, s_ + 0.12, t - 0.09, z + 0.94, e - 0.12, t + 0.09, z + 1.04, 3)
    for side in (-1, 1):                               # from the 2nd-floor terrace's edge out (the terrace
        balustrade(T_WE, L, side * (hw - 0.12))        # runs on past the bridge both ways)
        rail(B(L, side * (hw - 0.05), 0), B(L + nf * run, side * (hw - 0.05), 0), z, 0.0)
    rail(F(S0, t1 - 0.05, 0), F(S1, t1 - 0.05, 0), z, zr)
    rail(F(S0, t0 + 0.05, 0), F(S1, t0 + 0.05, 0), z, zr)                      # inner side (gap to the terrace)
    rail(F(STAIR_S, t1 - 0.05, 0), F(S0, t1 - 0.05, 0), z, z)                   # landing: outer side
    rail(F(STAIR_S + 0.05, t1 - 0.05, 0), F(STAIR_S + 0.05, T_WE + 0.05, 0), z, z)   # landing: north side
    mb.finish()


def build_static(M0, C):
    """Gate + stone: built on z = 0 like everything else; terrain.apply() lowers them."""
    M = materials()
    south_gate(C, M)
    name_stone(C, M)


def build_low(M0, C, site, zb):
    """Gym + bridge, absolute heights (after terrain.apply)."""
    M = materials()
    b = next(b for b in site['buildings'] if b['id'] == 'gym')
    br = D['gym_bridge']
    b = dict(b, polygon=gym_plan.rect(br))             # (exactly rectangular: gym.py's shell and the hall inside stand on it)
    gym.build(C, M, br, zb)
    F = Frame(br['face'][0], br['v'], br['u'], zb)     # s along the east face (N -> S), t out to the field
    terrace(C, M, b, zb, F)
    for north, k in ((True, 'n'), (False, 's')):
        for i, (s0, s1) in enumerate(GSTAIRS):
            gym_stair(C, M, b, s0, s1, north, f'gym_stair_{k}{i}')
    bridge(C, M, F, zb)
