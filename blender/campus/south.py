"""South end of the campus (owner photos, in chat): 南门, the name stone inside it, and the 体育馆 with the
bridge from its 2nd floor to the sports ground.

南门 (from the street): a tall portal clad in pinkish-beige stone slabs. Two massive pillars with dark
granite plinths and bronze lanterns frame the main opening; across it a white lintel with a row of
stepped white fins above, downlights in its soffit. On the attic, gold characters 西北師範大學附屬中學 and
the round school badge (copied from the photo). Side passages under white flat canopies; lower guard
rooms at both ends (seen from the track). A brown retractable gate with two control posts.
Inside, facing the gate: a long sandy boulder with the gold name 西北师范大学附属中学 on a paved plaza.

体育馆 (from the track): dark red walls with rows of windows, tall white round columns on the field
side under a thin flat roof that overhangs a lot (white fascia panels, a steel space frame under it), a
red stair tower pierced by small square holes at the south-east corner, a long stair up along the
facade (right of the colonnade) to the 2nd floor, and (owner) a bridge from the 2nd floor across
玄风桥路 to the sports ground that you can walk over. Owner (2026-12-16): at the 2nd floor an open terrace
runs right round the gym (walk a full loop); the stair comes up beside it (terrace()). B站 video
附中·浮光掠影 (2017), 2:01-2:04 (owner: use it): the north face (north_face) and its red stair (north_stair).

GUESSES: every size (the photos give proportions only), the guard rooms, what the gate's back looks
like up close, the bridge's position/width (photo from 玄风桥路, 2026-12-11: arch, balustrade, no roof), the 2nd-floor level (+5.3 m over the
gym's ground; owner: the bridge is higher than first built), the gym's other three sides. Fonts: 华文楷体 for the gate (华文行楷 has no traditional
characters), 华文行楷 for the stone. The gym and the bridge stand on the low level, so they are built
after terrain.apply() with absolute heights.
"""
import math
import bpy
from mathutils import Vector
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
def _north_frame(pts, ctr, f0, z0):
    """Frame on the gym's north face: s from the NE corner towards the NW corner, t out (north)."""
    n = len(pts)
    i = next(k for k in range(n) if (pts[k] - f0).length < 0.5)
    a, c = pts[i], pts[(i + 1) % n]
    u = (c - a).normalized()
    o = Vector((u.y, -u.x, 0))
    if o.dot((a + c) / 2 - ctr) < 0:
        o = -o
    return Frame(a, u, o, z0), (c - a).length


def north_face(mb, pts, ctr, f0, zb):
    """North face (B站 video 2017, 2:01-2:04): from the NE corner (its pierced brick wedge is the one built on
    the east face) tall window strips with brick piers between (also the owner's photo from 玄风桥路), over
    the stair; a full-height panel of the pierced red brick (as the stair tower); a white-clad west part with
    small windows and pilasters. GUESSES: every size and position; the video shows proportions only."""
    N, Ln = _north_frame(pts, ctr, f0, zb)
    N.box(mb, 30.4, -0.02, -0.3, 38.6, 0.3, 11.85, 7)                 # pierced brick panel, ground to roof
    N.box(mb, 32.0, 0.3, 0.0, 34.6, 0.33, 2.8, 3)                    # a door in the west panel (dark glass)
    for s_ in (32.0, 34.6):
        N.box(mb, s_ - 0.06, 0.3, 0.0, s_ + 0.06, 0.36, 2.86, 4)
    N.box(mb, 31.94, 0.3, 2.8, 34.66, 0.36, 2.92, 4)

    def strip(c, w, z0, z1, t, rows):
        N.box(mb, c - w / 2, t, z0, c + w / 2, t + 0.02, z1, 3)
        for s_ in (c - w / 2, c, c + w / 2):
            N.box(mb, s_ - 0.04, t, z0, s_ + 0.04, t + 0.06, z1, 4)
        for zz in [z0, z1] + [z0 + (z1 - z0) * r / rows for r in range(1, rows)]:
            N.box(mb, c - w / 2, t, zz - 0.04, c + w / 2, t + 0.06, zz + 0.04, 4)
    k, a0, a1 = 8, 1.2, 29.6                                           # tall window strips, both floors
    for j in range(k):
        c = a0 + (a1 - a0) * (j + 0.5) / k
        strip(c, 1.8, 1.2, 3.8, 0.03, 2)
        strip(c, 1.8, 6.0, 11.3, 0.03, 4)
    N.box(mb, 39.4, -0.02, 0.6, Ln, 0.06, 11.85, 6)                  # white cladding, west part
    for c in (41.5, 45.0, 48.5, 52.0, 55.5, 59.0):
        strip(c, 1.5, 1.6, 3.2, 0.06, 1)
        strip(c, 1.5, 7.2, 8.8, 0.06, 1)
    for c in (39.82, 46.6, 53.6, Ln - 0.25):
        N.box(mb, c - 0.22, 0.06, 0.6, c + 0.22, 0.26, 11.85, 6)
    return Ln


def _prism(F, mb, s0, s1, t0, t1, zb0, zt0, zt1, m):
    """Box from s0 to s1, t0 to t1, flat bottom zb0, top sloping from zt0 (at s0) to zt1 (at s1)."""
    P = [F(s0, t0, zb0), F(s1, t0, zb0), F(s1, t1, zb0), F(s0, t1, zb0),
         F(s0, t0, zt0), F(s1, t0, zt1), F(s1, t1, zt1), F(s0, t1, zt0)]
    cen = sum(P, Vector()) / 8
    bm = mb.bm
    pv = [bm.verts.new(p) for p in P]
    for q in ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (3, 2, 6, 7), (0, 3, 7, 4), (1, 2, 6, 5)):
        f = bm.faces.new([pv[i] for i in q])
        f.material_index = m
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - cen) < 0:
            f.normal_flip()


def north_stair(C, M, b, zb):
    """Red stair against the north face up to the 2nd-floor terrace (B站 video 2017, 2:01): solid red, a
    solid parapet on each side with a white coping, rising to the west to a landing on the terrace edge.
    GUESSES: its position along the face, the width, the step count."""
    import terrain
    br = D['gym_bridge']
    z = br['z']
    pts = [Vector((x, y, 0)) for x, y in b['polygon']]
    ctr = sum(pts, Vector()) / len(pts)
    N, _ = _north_frame(pts, ctr, Vector((*br['face'][0], 0)), 0.0)
    t0, t1 = NSTAIR_T
    sT = NSTAIR_S
    g = terrain.height(*N(sT - 5.0, (t0 + t1) / 2, 0)[:2])
    nst = round((z - g) / 0.175)
    rr, run = (z - g) / nst, 0.3
    sB = sT - nst * run
    mb = MB('gym_stair_n', [M['arch'], M['tedge'], M['col']], C)
    N.box(mb, sT, T_W - 0.02, g - 0.3, sT + NSTAIR_L, t1, z - 0.03, 1)              # landing
    N.box(mb, sT, T_W - 0.02, z - 0.03, sT + NSTAIR_L, t1, z, 0)
    for k in range(nst):
        s0, s1 = sT - (k + 1) * run, sT - k * run
        top = z - (k + 1) * rr
        N.box(mb, s0, t0, g - 0.3, s1, t1, top - 0.03, 1)
        N.box(mb, s0, t0 + 0.2, top - 0.03, s1, t1 - 0.2, top, 0)
    ph = 1.0                                                                        # parapets: walls
    for pa, pb in ((t0, t0 + 0.2), (t1 - 0.2, t1)):
        _prism(N, mb, sB, sT, pa, pb, g - 0.3, g + rr + ph, z + ph, 1)
        _prism(N, mb, sB - 0.03, sT, pa - 0.03, pb + 0.03, g + rr + ph, g + rr + ph + 0.06, z + ph + 0.06, 2)
    N.box(mb, sT, t1 - 0.2, z, sT + NSTAIR_L, t1, z + ph, 1)                         # landing: outer side
    N.box(mb, sT - 0.03, t1 - 0.23, z + ph, sT + NSTAIR_L, t1 + 0.03, z + ph + 0.06, 2)
    N.box(mb, sT + NSTAIR_L - 0.2, T_W, z, sT + NSTAIR_L, t1, z + ph, 1)              # landing: west end
    N.box(mb, sT + NSTAIR_L - 0.23, T_W - 0.03, z + ph, sT + NSTAIR_L + 0.03, t1, z + ph + 0.06, 2)
    mb.finish(recalc=False)                         # (Frame boxes and prisms are wound outward)


def gym(C, M, b, zb):
    pts = [Vector((x, y, 0)) for x, y in b['polygon']]
    br = D['gym_bridge']
    f0, f1 = Vector((*br['face'][0], 0)), Vector((*br['face'][1], 0))
    v = (f1 - f0).normalized()
    out = Vector((br['u'][0], br['u'][1], 0))
    F = Frame(f0, v, out, zb)                          # s along the east face (N -> S), t out to the field
    Lf = (f1 - f0).length
    H, ZR = 13.0, 12.2                                 # roof top, underside of the overhang
    mb = MB('gym', [M['gymwall'], M['plinth'], M['roof'], M['glass'], M['winframe'], M['fascia'], M['col'],
                    M['tower']], C)
    n = len(pts)
    ctr = sum(pts, Vector()) / n
    bm = mb.bm

    def wall(a, c, z0, z1, m):
        q = [Vector((a.x, a.y, zb + z0)), Vector((c.x, c.y, zb + z0)), Vector((c.x, c.y, zb + z1)),
             Vector((a.x, a.y, zb + z1))]
        f = bm.faces.new([bm.verts.new(p) for p in q])
        f.material_index = m
        mid = (a + c) / 2
        f.normal_update()                       # (faces.new leaves the normal at zero)
        if f.normal.dot(mid - ctr) < 0:
            f.normal_flip()

    for i in range(n):
        a, c = pts[i], pts[(i + 1) % n]
        wall(a, c, -0.3, 0.6, 1)
        wall(a, c, 0.6, H, 0)
        L = (c - a).length
        if L < 6:
            continue
        u = (c - a) / L
        o = Vector((u.y, -u.x, 0))
        if o.dot(a - ctr) < 0:
            o = -o
        if (a - f0).length < 0.5 and (c - f0).length > 30:   # the north face: its own pattern (north_face)
            continue
        k = int((L - 3) // 4.2)
        for j in range(k):                             # two rows of windows: 1F, 2F (owner: the gym has 2 floors)
            s = (L - k * 4.2) / 2 + j * 4.2 + 0.4
            for z0, z1 in ((1.3, 3.7), (6.4, 10.9)):   # owner: two storeys (a tall hall upstairs)
                p0, p1 = a + u * s + o * 0.03, a + u * (s + 3.4) + o * 0.03
                q = [Vector((p0.x, p0.y, zb + z0)), Vector((p1.x, p1.y, zb + z0)), Vector((p1.x, p1.y, zb + z1)),
                     Vector((p0.x, p0.y, zb + z1))]
                f = bm.faces.new([bm.verts.new(p) for p in q])
                f.material_index = 3
                f.normal_update()                       # (faces.new leaves the normal at zero)
                if f.normal.dot(o) < 0:
                    f.normal_flip()
                for m_ in range(4):                    # mullions
                    pm = a + u * (s + m_ * 3.4 / 3) + o * 0.06
                    mb.box(pm.x - 0.04, pm.y - 0.04, zb + z0, pm.x + 0.04, pm.y + 0.04, zb + z1, 4)
                mb.bar(a + u * s + o * 0.06 + Vector((0, 0, zb + (z0 + z1) / 2)),
                       a + u * (s + 3.4) + o * 0.06 + Vector((0, 0, zb + (z0 + z1) / 2)), 0.06, 0.06, 4)
    # roof (owner photo from 玄风桥路, 2026-12-11): flat top behind a white fascia band; under the overhang a
    # white soffit rises from the walls out to the fascia, with the steel space frame under it (deep on the
    # field side, 1 m elsewhere). GUESS: the slope and the depths (the photo shows proportions only)
    SLOPE = 0.25                                       # soffit rise per metre out from the wall (stays above
                                                       # the 2nd-floor windows; the roof keeps its height)
    roof, zin = [], []
    for p in pts:
        rel = p - ctr
        q = p + rel.normalized() * 1.0
        if (p - f0).dot(out) > -1.0:                   # the two east corners
            q = q + out * 4.0
        roof.append(q)
        zin.append(ZR - (q - p).length * SLOPE)
    rb = [bm.verts.new(Vector((q.x, q.y, zb + H + 0.4))) for q in roof]
    f = bm.faces.new(rb)
    f.material_index = 2
    f.normal_update()                       # (faces.new leaves the normal at zero)
    if f.normal.z < 0:
        f.normal_flip()
    for i in range(n):                                 # sloped soffit, facing down/out
        j = (i + 1) % n
        for tri in ((roof[i], roof[j], pts[j]), (roof[i], pts[j], pts[i])):
            zz = [ZR if v in (roof[i], roof[j]) else (zin[j] if v is pts[j] else zin[i]) for v in tri]
            f = bm.faces.new([bm.verts.new(Vector((v.x, v.y, zb + z_))) for v, z_ in zip(tri, zz)])
            f.material_index = 5
            f.normal_update()
            if f.normal.z > 0:
                f.normal_flip()
    for i in range(n):                                 # white fascia band, vertical seams
        a, c = roof[i], roof[(i + 1) % n]
        q = [Vector((a.x, a.y, zb + ZR)), Vector((c.x, c.y, zb + ZR)), Vector((c.x, c.y, zb + H + 0.4)),
             Vector((a.x, a.y, zb + H + 0.4))]
        f = bm.faces.new([bm.verts.new(p) for p in q])
        f.material_index = 5
        f.normal_update()                       # (faces.new leaves the normal at zero)
        if f.normal.dot((a + c) / 2 - ctr) < 0:
            f.normal_flip()
        L = (c - a).length
        u = (c - a) / L
        o = Vector((u.y, -u.x, 0))
        if o.dot(a - ctr) < 0:
            o = -o
        for k in range(1, int(L / 1.2)):
            p = a + u * (k * L / int(L / 1.2)) + o * 0.02
            mb.box(p.x - 0.03, p.y - 0.03, zb + ZR, p.x + 0.03, p.y + 0.03, zb + H + 0.4, 5)
    # east overhang as a plane in the facade frame: soffit height at t metres out
    east = [i for i, p in enumerate(pts) if (p - f0).dot(out) > -1.0]
    De = sum((roof[i] - pts[i]).dot(out) for i in east) / len(east)
    zW = sum(zin[i] for i in east) / len(east)

    def soffit(t):
        return zW + (ZR - zW) * min(max(t, 0.0), De) / De
    # colonnade on the field side (white round columns up to the soffit)
    for s_ in (6.0, 12.5, 19.0, 25.5, 32.0):
        p = F(s_, 3.6, 0.0)
        mb.cyl(p - Vector((0, 0, 0.3)), p + Vector((0, 0, soffit(3.6) + 0.05)), 0.42, 6, seg=16)
    # red stair tower, south-east corner, slanted top, pierced pattern
    F.box(mb, Lf - 6.2, -0.1, -0.3, Lf - 0.2, 3.0, 9.6, 7)
    top = [F(Lf - 6.2, -0.1, 12.0), F(Lf - 0.2, -0.1, 12.0), F(Lf - 0.2, 3.0, 9.6), F(Lf - 6.2, 3.0, 9.6)]
    tc = F(Lf - 3.2, 1.4, 10.0)
    for poly in ([F(Lf - 6.2, -0.1, 9.6), F(Lf - 6.2, 3.0, 9.6), F(Lf - 6.2, -0.1, 12.0)],
                 [F(Lf - 0.2, -0.1, 9.6), F(Lf - 0.2, 3.0, 9.6), F(Lf - 0.2, -0.1, 12.0)],
                 top, [F(Lf - 6.2, -0.1, 9.6), F(Lf - 0.2, -0.1, 9.6), F(Lf - 0.2, -0.1, 12.0), F(Lf - 6.2, -0.1, 12.0)]):
        f = bm.faces.new([bm.verts.new(p) for p in poly])
        f.material_index = 7
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - tc) < 0:
            f.normal_flip()
    # the same brick wedge at the north end (owner photo), upper floors only: it hangs above the bridge
    # landing and runs up into the soffit. GUESS: its size and how low it comes
    zw0, zo, zi, sw = 7.9, 10.6, 13.0, 7.0             # bottom (= top of the 2nd-floor door), top out / in, width
    F.box(mb, 0.0, -0.1, zw0, sw, 2.6, zo, 7)
    top = [F(0.0, -0.1, zi), F(sw, -0.1, zi), F(sw, 2.6, zo), F(0.0, 2.6, zo)]
    tc = F(sw / 2, 1.2, 11.0)
    for poly in ([F(0.0, -0.1, zo), F(0.0, 2.6, zo), F(0.0, -0.1, zi)],
                 [F(sw, -0.1, zo), F(sw, 2.6, zo), F(sw, -0.1, zi)], top):
        f = bm.faces.new([bm.verts.new(p) for p in poly])
        f.material_index = 7
        f.normal_update()
        if f.normal.dot(f.calc_center_median() - tc) < 0:
            f.normal_flip()
    north_face(mb, pts, ctr, f0, zb)
    plaza.detail_uv(mb)
    mb.finish(recalc=False)
    # space frame under the east overhang, following the sloped soffit
    sf = MB('gym_space_frame', [M['frame']], C)
    g = 2.0
    ns = int(Lf / g)
    nt = max(1, int(De / g))
    gt = De / nt

    def zt(t, d=0.05):
        return soffit(t) - d
    for i in range(ns + 1):
        for j in range(nt + 1):
            a = F(i * g, j * gt, zt(j * gt))
            if i < ns:
                sf.bar(a, F((i + 1) * g, j * gt, zt(j * gt)), 0.06, 0.06)
            if j < nt:
                sf.bar(a, F(i * g, (j + 1) * gt, zt((j + 1) * gt)), 0.06, 0.06)
    for i in range(ns):
        for j in range(nt):
            c = F((i + 0.5) * g, (j + 0.5) * gt, zt((j + 0.5) * gt, 1.1))
            for di, dj in ((0, 0), (1, 0), (0, 1), (1, 1)):
                sf.bar(c, F((i + di) * g, (j + dj) * gt, zt((j + dj) * gt)), 0.05, 0.05)
            if i < ns - 1:
                sf.bar(c, F((i + 1.5) * g, (j + 0.5) * gt, zt((j + 0.5) * gt, 1.1)), 0.05, 0.05)
            if j < nt - 1:
                sf.bar(c, F((i + 0.5) * g, (j + 1.5) * gt, zt((j + 1.5) * gt, 1.1)), 0.05, 0.05)
            sf.sphere(c, 0.08, 0, seg=6)
    sf.finish(recalc=False)
    return F


# 2nd-floor terrace (owner 2026-12-16): from the stair you come out on an open platform that runs right round
# the gym at the 2nd floor, so you can walk a full loop. On the field (east) side it is wide enough to take
# the colonnade (the columns stand in it, near its edge) and to pass outside the red stair tower; elsewhere
# it is 3 m, on slim white posts. Edge: a terracotta band, a light steel railing (web photo, reference only).
# GUESSES: the widths, the post spacing, the railing pattern, the band colour.
T_W, T_WE = 3.0, 4.3                                   # terrace width; on the east (field) face
T_SLAB = 0.35
# the road stair: its top landing (s) and its strip (t), just outside the east terrace, between the cedars;
# the landing is as long as the stair is wide: that is the opening in the terrace railing (owner: the first
# one was far too small)
STAIR_S, STAIR_T, STAIR_L = 10.2, (4.35, 6.2), 1.7
# north face (B站 video 2017, 2:01: a red stair against the north wall from the ground up to the 2nd floor,
# solid red parapets with a white coping, rising to the west). s from the NE corner along the north face.
NSTAIR_S, NSTAIR_L, NSTAIR_T = 18.2, 1.8, (3.05, 4.75)      # top landing start, its length; strip (t)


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
    widths = [T_WE if i in east else T_W for i in range(n)]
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
    north = next(i for i in range(n) if (pts[i] - f0).length < 0.5)            # the edge from the NE corner
    un = (pts[(north + 1) % n] - pts[north]).normalized()
    gapd = {i: (f0, v, [(s_br - hw + 0.05, s_br + hw - 0.05), (STAIR_S + 0.05, STAIR_S + STAIR_L - 0.05)]) for i in east}
    gapd[north] = (pts[north], un, [(NSTAIR_S + 0.05, NSTAIR_S + NSTAIR_L - 0.05)])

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
    # slim posts under the 3 m terrace (the east one rests on the colonnade)
    for i in range(n):
        if i in east:
            continue
        a, c = outer[i] - outs[i] * 0.4, outer[(i + 1) % n] - outs[i] * 0.4
        L = (c - a).length
        k = max(1, round(L / 6.5))
        for m_ in range(k + 1):
            p = a.lerp(c, m_ / k)
            g = terrain.height(p.x, p.y)
            mb.cyl(Vector((p.x, p.y, g - 0.3)), Vector((p.x, p.y, z - T_SLAB + 0.01)), 0.22, 2, seg=16)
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
    F = gym(C, M, b, zb)
    terrace(C, M, b, zb, F)
    north_stair(C, M, b, zb)
    bridge(C, M, F, zb)
