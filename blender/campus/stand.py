"""主席台 — the stand on the east side of the sports ground, facing the field.

Sources: refs/track/stand_closeup.jpg (= refs/stand/stand_banner.jpg), refs/track/field_to_stand_north.jpg.
  - red podium: three deep steps from the track up to a platform (~1.2 m), white railing on top;
  - a straight stair at the south end, rising southwards to a landing, white handrails;
  - the mural wall (teal, wave bands, 勤 慎 | badge 西北師範大學附屬中學 | 誠 勇) on the platform;
  - a cream tensile membrane roof: conical peaks along the stand, a scalloped front edge, carried by
    white steel space trusses on columns behind the mural; floodlights and a speaker on the truss.
Footprint and orientation from site.json (zhuxitai), the front faces the track.
Owner: you must be able to walk up it, and the platform must be wider (DECK, BACK).
GUESSES: all depths/heights (from the photos, +-0.3 m), the number of peaks (4), the truss layout,
the back of the stand (no photo), the painted end wall (plain orange).
"""
import math
from mathutils import Vector
from cbuild import MB, mat, frange
import plaza

Z_TOP = 1.2            # platform level
BACK = 1.3             # platform behind the mural wall, for the canopy columns (owner 2026-12-08: it does
                       # not reach far back; it was 1.8 m behind the drawing's back edge before)
DECK = 5.0             # platform depth between the front railing and the mural (owner: wider)
WALL_H = 3.2           # mural wall above the platform


def build(M, C, b, track):
    p = [Vector((*q, 0)) for q in b['polygon']]
    c = sum(p, Vector()) / len(p)
    u = Vector((*track['axis'], 0))                    # along the stand, +s = north
    w = Vector((-u.y, u.x, 0))
    if (Vector((*track['centre'], 0)) - c).dot(w) < 0:
        w = -w                                         # +t = towards the field
    L = max((q - c).dot(u) for q in p) * 2
    D = max((q - c).dot(w) for q in p) * 2
    hl, hd = L / 2, D / 2
    t_back = (hd - 2.4 - DECK) - BACK                  # = mural wall line - BACK

    def P(s, t, z):
        q = c + u * s + w * t
        return (q.x, q.y, z)

    red = mat('stand_red', (0.40, 0.07, 0.04), rough=0.75, var=0.3, var_scale=2, dark=0.85)
    tread = mat('stand_tread', (0.34, 0.075, 0.05), rough=0.85, var=0.4, var_scale=3, dark=0.85)
    teal = mat('stand_wall_back', (0.05, 0.13, 0.15), rough=0.7)
    orange = mat('stand_endwall', (0.65, 0.22, 0.04), rough=0.7)
    steel = mat('stand_steel', (0.72, 0.72, 0.70), metal=0.4, rough=0.35)
    body = MB('stand_body', [red, tread, teal, orange], C)

    def blk(s0, s1, t0, t1, z0, z1, side=0, top=1):
        q = [P(s0, t0, 0), P(s1, t0, 0), P(s1, t1, 0), P(s0, t1, 0)]
        lo, hi = [Vector((x, y, z0)) for x, y, _ in q], [Vector((x, y, z1)) for x, y, _ in q]
        bm = body.bm
        V = [bm.verts.new(v) for v in lo + hi]
        faces = [(4, 5, 6, 7, top), (3, 2, 1, 0, side)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i, side) for i in range(4)]
        for *ix, m in faces:
            f = bm.faces.new([V[i] for i in ix])
            f.material_index = m
        return
    t_front = hd                     # track side
    t_tiers = hd - 2.4               # back of the tiers = front of the platform top
    t_wall = t_tiers - DECK          # mural face
    s_st0, s_st1 = -hl + 1.4, -hl + 4.4                # south stair (rises towards -s)
    # platform behind the tiers
    blk(-hl, hl, t_back, t_tiers, 0, Z_TOP)
    # three deep steps (north of the stair)
    for k in range(3):
        blk(s_st1, hl, t_front - 0.8 * (k + 1), t_front - 0.8 * k, 0, 0.4 * (k + 1))
    # south landing (full height) and the stair
    blk(-hl, s_st0, t_tiers, t_front, 0, Z_TOP)
    blk(s_st0, s_st1, t_tiers, t_front - 1.8, 0, Z_TOP)           # cheek wall behind the stair
    n = 7
    for k in range(n):
        s1 = s_st1 - (s_st1 - s_st0) * k / n
        s0 = s_st1 - (s_st1 - s_st0) * (k + 1) / n
        blk(s0, s1, t_front - 1.8, t_front, 0, Z_TOP * (k + 1) / n)
    # mural wall: teal back, plain ends
    blk(-hl + 0.2, hl - 0.2, t_wall - 0.3, t_wall, Z_TOP, Z_TOP + WALL_H, side=2, top=2)
    # south end wall (painted, simplified to plain orange) behind the landing
    blk(-hl, -hl + 0.25, t_wall - 0.3, t_tiers, Z_TOP, Z_TOP + 2.2, side=3, top=3)
    body.finish(recalc=False)

    # mural face (sharp texture x baked light)
    plaza.TEX_SIZE.setdefault('stand_mural', 1.0)
    mf = MB('stand_mural', [plaza.detail_mat('stand_mural', 0.7)], C)
    bm = mf.bm
    uvl = bm.loops.layers.uv.new('detail')
    sA, sB, z0, z1, tt = hl - 0.2, -hl + 0.2, Z_TOP + 0.05, Z_TOP + WALL_H - 0.05, t_wall + 0.004
    pts = [P(sA, tt, z0), P(sB, tt, z0), P(sB, tt, z1), P(sA, tt, z1)]
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    nrm = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0]))
    if nrm.dot(w) < 0:
        pts, uvs = pts[::-1], uvs[::-1]
    f = bm.faces.new([bm.verts.new(q) for q in pts])
    for lp, uv in zip(f.loops, uvs):
        lp[uvl].uv = uv
    mf.finish(recalc=False)

    # display boards either side of the stand, in line with the mural wall (owner: flush with it, set back
    # from the track, no gaps; the south run carries on to the end of the straight and past the bend).
    # Owner photo from the west side of the field, refs/stand/boards_from_field_west.jpg: printed panels on
    # a steel frame; the panels beyond what the photo shows are plain blue waves (GUESS), slogans not
    # legible -> left out. GUESS: height 2.4 m, lengths.
    frame = mat('board_frame', (0.42, 0.43, 0.44), rough=0.5)
    bb = MB('stand_boards', [frame], C)
    tb = t_wall + 0.03
    # (texture, s where the panel starts, signed length; +s = north). Image left = north end.
    panels = [('stand_board_n', hl - 0.2, 20.0), ('stand_board_plain', hl + 19.8, 14.6),
              ('stand_board_s', -hl, -22.0), ('stand_board_plain', -hl - 22.0, -20.0),
              ('stand_board_plain', -hl - 42.0, -19.5)]
    for tex, s_near, length in panels:
        s_far = s_near + length
        sN, sS = max(s_near, s_far), min(s_near, s_far)          # image left = north end
        za, zb = 0.25, 0.25 + 2.4
        plaza.TEX_SIZE.setdefault(tex, 1.0)
        pf = MB(tex, [plaza.detail_mat(tex, 0.7)], C)
        uvl = pf.bm.loops.layers.uv.new('detail')
        ue = min(1.0, abs(length) / 20.0) if tex == 'stand_board_plain' else 1.0
        pts = [P(sN, tb + 0.035, za), P(sS, tb + 0.035, za), P(sS, tb + 0.035, zb), P(sN, tb + 0.035, zb)]
        uvs = [(0, 0), (ue, 0), (ue, 1), (0, 1)]
        nrm = (Vector(pts[1]) - Vector(pts[0])).cross(Vector(pts[3]) - Vector(pts[0]))
        if nrm.dot(w) < 0:
            pts, uvs = pts[::-1], uvs[::-1]
        f = pf.bm.faces.new([pf.bm.verts.new(q) for q in pts])
        for lp, uv in zip(f.loops, uvs):
            lp[uvl].uv = uv
        pf.finish(recalc=False)
        # panel body, edge trim, posts and rails behind
        def bbox(s0, s1, t0, t1, z0, z1):
            q = [P(s0, t0, 0), P(s1, t0, 0), P(s1, t1, 0), P(s0, t1, 0)]
            lo, hi = [Vector((x, y, z0)) for x, y, _ in q], [Vector((x, y, z1)) for x, y, _ in q]
            V = [bb.bm.verts.new(v) for v in lo + hi]
            for ix in ((4, 5, 6, 7), (3, 2, 1, 0), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                fc = bb.bm.faces.new([V[i] for i in ix])
                fc.normal_update()
                ctr = sum((V[i].co for i in ix), Vector()) / 4
                mid = sum((v.co for v in V), Vector()) / 8
                if fc.normal.dot(ctr - mid) < 0:
                    fc.normal_flip()
        bbox(sS, sN, tb - 0.03, tb + 0.03, za, zb)
        for zz in (za, zb):
            bbox(sS - 0.03, sN + 0.03, tb - 0.04, tb + 0.045, zz - 0.035, zz + 0.035)
        for e in (sS, sN):
            bbox(e - 0.035, e + 0.035, tb - 0.04, tb + 0.045, za, zb)
        n = max(2, round((sN - sS) / 2.5))
        for k in range(n + 1):
            sp = sS + (sN - sS) * k / n
            bbox(sp - 0.05, sp + 0.05, tb - 0.15, tb - 0.05, 0.0, zb - 0.05)
        for zz in (0.7, 1.9):
            bbox(sS, sN, tb - 0.13, tb - 0.07, zz - 0.03, zz + 0.03)
    bb.finish(recalc=False)

    # white railings: platform front edge, the stair, the landing
    rail = MB('stand_rails', steel, C)

    def railing(a, b2, za, zb, post=1.5):
        a, b2 = Vector(a), Vector(b2)
        Ln = (b2 - a).length
        k = max(1, round(Ln / post))
        for i in range(k + 1):
            q = a + (b2 - a) * (i / k)
            z = za + (zb - za) * (i / k)
            rail.cyl((q.x, q.y, z), (q.x, q.y, z + 1.05), 0.025, seg=8)
        for dz in (0.5, 1.05):
            rail.cyl((a.x, a.y, za + dz), (b2.x, b2.y, zb + dz), 0.025 if dz < 1 else 0.032, seg=8)
    railing(P(s_st1, t_tiers + 0.05, 0)[:2], P(hl - 0.2, t_tiers + 0.05, 0)[:2], Z_TOP, Z_TOP)
    s_r = s_st1 - (s_st1 - s_st0) * 2 / n          # the outer handrail starts at the 3rd step: walk on from the track
    railing(P(s_r, t_front - 0.05, 0)[:2], P(s_st0, t_front - 0.05, 0)[:2], Z_TOP * 2 / n, Z_TOP, post=1.0)
    railing(P(s_st0, t_front - 0.05, 0)[:2], P(-hl + 0.1, t_front - 0.05, 0)[:2], Z_TOP, Z_TOP, post=0.7)
    railing(P(s_st1, t_front - 1.75, 0)[:2], P(s_st0, t_front - 1.75, 0)[:2], 0.0, Z_TOP, post=1.0)
    rail.finish(recalc=False)

    # ---------------------------------------------------------------- membrane roof
    t_cf, t_cb = t_tiers + 1.2, t_back - 0.3           # canopy front / back edge
    s_c0, s_c1 = -hl - 0.8, hl + 0.8
    NPK = 4
    bay = (s_c1 - s_c0) / NPK
    peaks = [s_c0 + bay * (k + 0.5) for k in range(NPK)]
    t_pk = (t_cf + t_cb) / 2 + 0.4
    HP = 10.4

    def z_edge(s):                                     # scalloped front edge: two arches per bay
        f = ((s - s_c0) / (bay / 2)) % 1.0
        return 6.1 + 0.55 * math.sin(math.pi * f)

    def z_base(s, t):
        a = (t_cf - t) / (t_cf - t_cb)
        return z_edge(s) * (1 - a) + 7.2 * a

    def z_at(s, t):
        z = z_base(s, t)
        for sk in peaks:
            d = math.hypot((s - sk) / (bay * 0.5), (t - t_pk) / ((t_cf - t_cb) * 0.55))
            if d < 1.0:
                z = max(z, z_base(s, t) + (HP - z_base(sk, t_pk)) * (1 - d) ** 1.9)
        return z
    cream = mat('membrane_cream', (0.74, 0.70, 0.60), rough=0.6)
    cm = MB('stand_canopy', cream, C)
    ns, nt = 160, 28
    S = [s_c0 + (s_c1 - s_c0) * i / ns for i in range(ns + 1)]
    T = [t_cb + (t_cf - t_cb) * j / nt for j in range(nt + 1)]
    for off, flip in ((0.0, False), (-0.03, True)):
        for i in range(ns):
            for j in range(nt):
                q = [(S[i], T[j]), (S[i + 1], T[j]), (S[i + 1], T[j + 1]), (S[i], T[j + 1])]
                vs = [P(s, t, z_at(s, t) + off) for s, t in q]
                nn = (Vector(vs[1]) - Vector(vs[0])).cross(Vector(vs[3]) - Vector(vs[0]))
                up = nn.z > 0
                if up == flip:
                    vs = vs[::-1]
                bm = cm.bm
                bm.faces.new([bm.verts.new(v) for v in vs])
    cm.finish(recalc=False)

    # ---------------------------------------------------------------- steel: columns + trusses
    tr = MB('stand_truss', [steel, mat('stand_lamp', (0.10, 0.10, 0.11), rough=0.5, metal=0.4),
                            mat('stand_speaker', (0.02, 0.02, 0.02), rough=0.6)], C)
    cols_s = [s_c0 + 0.8 + (s_c1 - s_c0 - 1.6) * k / 8 for k in range(9)]
    t_col_f = t_wall - 0.65                            # one row of columns just behind the mural wall
    for s in cols_s:
        for tc in (t_col_f,):
            zt = z_base(s, tc) - 0.45
            tr.cyl(P(s, tc, Z_TOP), P(s, tc, zt), 0.11, seg=12)
        # transverse truss: top chord under the membrane, bottom chord, zigzag
        nz = 10
        top = [P(s, t_cb + (t_cf - t_cb) * k / nz, z_base(s, t_cb + (t_cf - t_cb) * k / nz) - 0.08) for k in range(nz + 1)]
        bot = [P(s, t_cb + (t_cf - t_cb) * k / nz, z_base(s, t_cb + (t_cf - t_cb) * k / nz) - 0.08 - 0.7 * (1 - abs(k / nz - 0.45)))
               for k in range(nz + 1)]
        for k in range(nz):
            tr.cyl(top[k], top[k + 1], 0.045, seg=8)
            tr.cyl(bot[k], bot[k + 1], 0.045, seg=8)
            tr.cyl(top[k], bot[k + 1], 0.025, seg=6)
            tr.cyl(bot[k], top[k], 0.025, seg=6)
    # longitudinal trusses: front edge, middle, back
    for tl, depth in ((t_cf - 0.15, 0.65), ((t_cf + t_cb) / 2, 0.5), (t_cb + 0.3, 0.5)):
        nk = 72
        top = [P(s, tl, z_base(s, tl) - 0.08) for s in [s_c0 + (s_c1 - s_c0) * k / nk for k in range(nk + 1)]]
        bot = [(x, y, z - depth) for x, y, z in top]
        for k in range(nk):
            tr.cyl(top[k], top[k + 1], 0.04, seg=8)
            tr.cyl(bot[k], bot[k + 1], 0.04, seg=8)
            tr.cyl(top[k] if k % 2 == 0 else bot[k], bot[k + 1] if k % 2 == 0 else top[k + 1], 0.022, seg=6)
    # floodlights + speaker hanging from the front truss
    for s in (-11.0, -5.5, 4.0, 9.5, 13.0):
        x, y, z = P(s, t_cf - 0.25, z_base(s, t_cf - 0.25) - 0.95)
        tr.box(x - 0.17, y - 0.17, z - 0.14, x + 0.17, y + 0.17, z + 0.1, 1)
    x, y, z = P(-1.0, t_cf - 0.6, z_base(-1.0, t_cf - 0.6) - 1.4)
    tr.box(x - 0.2, y - 0.2, z - 0.35, x + 0.2, y + 0.2, z + 0.35, 2)
    for sk in peaks:                                    # steel ring cap on every peak
        x, y, _ = P(sk, t_pk, 0)
        tr.cyl((x, y, HP - 0.05), (x, y, HP + 0.25), 0.28, seg=16)
    tr.finish(recalc=False)
