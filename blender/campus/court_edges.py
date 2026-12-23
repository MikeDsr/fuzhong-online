"""What closes the ball courts off (owner photos, refs/courts/):

  basketball_south_fence.jpg  the chain-link fence on the drop south of the basketball courts: a low concrete
      kerb, slim dark green posts, a top and a bottom rail, fine wire mesh; the bays at the east end stand a
      little higher; at the west end an open frame with a low black gate at the head of the ramp behind the
      主席台 (the gate stands open here, so the ramp stays walkable). The photo's utility pole: owner, left out.
      Also refs/canteen/canteen_courts_wide.png: the same fence from below (posts dark green, on the wall).
      The fence stands on the TOP of the drop, at the courts' level.
  volleyball_east_boards.jpg  printed sports boards along the whole east side of the volleyball / badminton
      area: one closed row, raised on short grey steel posts, a dark gap below. Pictures: tools/make_board_tex.py.

GUESSES: sizes (from the photos' proportions: mesh ~2.6 m, bays ~2.8 m, boards ~2.6 m high and 2.5-3.2 m wide);
the row is ~98 m long and the photo shows its first nine boards, so further south the same nine return in
other orders; the same boards along the basketball courts' east wall (owner 2026-12-22); the little yellow sign on the gate is not legible and is left out.
"""
import json
import math
import os
import bpy
from mathutils import Vector
from cbuild import MB, mat
import plaza
import sports

SITE = json.load(open(os.path.join(plaza.HERE, 'site.json'), encoding='utf8'))
CHAIN_TILE = 0.24                      # make_board_tex.CHAIN_TILE
EDGE_Y, X_W, X_E = 118.0, -108.85, -140.80      # the drop; west end (ramp), east end (neighbour wall)
KERB, MESH_H, BAY = 0.32, 2.6, 2.8
# one cell of tex/court_boards.png per board, in the photo's order (north first), and the boards' widths
WIDTH = [3.25, 2.65, 2.5, 2.6, 2.45, 2.6, 2.45, 2.7, 2.7]
ORDER = [[0, 1, 2, 3, 4, 5, 6, 7, 8], [4, 2, 6, 0, 8, 3, 5, 1, 7], [5, 3, 0, 7, 1, 6, 2, 8, 4], [2, 6, 4, 1, 5, 0, 7, 3, 8], [6, 8, 3, 5]]
ORDER_N = [3, 6, 1, 4, 8, 0, 5, 2, 7, 3, 6, 1]          # along the basketball courts, north to south (GUESS)
Z0, HB = 0.38, 2.6


def chain_mat():
    """Woven wire as one see-through sheet, lit live in the web (world.ts 'chainlink')."""
    m = bpy.data.materials.get('chainlink')
    if m:
        return m
    m = bpy.data.materials.new('chainlink')
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 0.6
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'detail'
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.join(plaza.TEX, 'chainlink.png'), check_existing=True)
    nt.links.new(uv.outputs['UV'], im.inputs['Vector'])
    nt.links.new(im.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(im.outputs['Alpha'], bsdf.inputs['Alpha'])
    return m


def mesh_sheet(mb, a, b, z0, z1, mi=0):
    """Chain-link sheet between two plan points; UVs in tiles, so the diamonds keep their size."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    s0 = a[0] / CHAIN_TILE                               # phase follows x: neighbouring bays line up
    sports.quad_uv(mb, [(*a, z0), (*b, z0), (*b, z1), (*a, z1)],
                   [(s0, z0 / CHAIN_TILE), (s0 + L / CHAIN_TILE, z0 / CHAIN_TILE), (s0 + L / CHAIN_TILE, z1 / CHAIN_TILE), (s0, z1 / CHAIN_TILE)], mi)


def south_fence(C):
    green = mat('court_fence_paint', (0.018, 0.050, 0.034), rough=0.45)
    conc = mat('court_kerb', (0.33, 0.325, 0.31), rough=0.9, var=0.5, var_scale=1.5, dark=0.8)
    y = EDGE_Y + 0.16
    # kerb / coping over the retaining wall's top (3 cm proud of it: no faces in one plane)
    k = MB('court_kerb', [conc], C)
    k.box(X_E, EDGE_Y - 0.03, -0.06, X_W, EDGE_Y + 0.35, KERB)
    k.finish(bevel=0.012)
    # wire and posts are one object (the baker takes the materials apart). It stands 16 cm south of the zone line and
    # nowhere touches it, so terrain.apply would take it for a thing on the low ground, 2.5 m down (owner 2026-12-22:
    # the fence was gone): 'stand_at' names the ground it stands on
    f = MB('fence_court_posts', [green, chain_mat()], C)
    n = round((X_W - 0.12 - X_E) / BAY)
    xs = [X_W - 0.12 - (X_W - 0.12 - X_E - 0.05) * i / n for i in range(n + 1)]      # west -> east
    high = n - 3                                         # the last bays (east) stand 9 cm higher (photo)
    tops = [KERB + MESH_H + (0.09 if i >= high else 0.0) for i in range(n)]
    for i, x in enumerate(xs):
        t = max(tops[max(0, i - 1)], tops[min(i, n - 1)]) + 0.05
        f.cyl((x, y, KERB), (x, y, t), 0.030, seg=10)
        f.sphere((x, y, t), 0.034, seg=8, scale=(1, 1, .6))
        f.box(x - 0.075, y - 0.075, KERB, x + 0.075, y + 0.075, KERB + 0.012)        # foot plate
        for s in (-1, 1):
            for q in (-1, 1):
                f.cyl((x + s * .055, y + q * .055, KERB + .012), (x + s * .055, y + q * .055, KERB + .028), 0.008, seg=6)
    for i in range(n):
        a, b, t = xs[i + 1], xs[i], tops[i]
        f.cyl((a, y, t), (b, y, t), 0.021, seg=8)
        f.cyl((a, y, KERB + 0.07), (b, y, KERB + 0.07), 0.015, seg=6)
        # the sheet hangs on the court side of the rails, tied to the posts with wire
        ys = y - 0.026
        mesh_sheet(f, (a, ys), (b, ys), KERB + 0.055, t + 0.012, 1)
        for x in (a, b):
            for j in range(5):
                z = KERB + 0.25 + j * (t - KERB - 0.4) / 4
                f.box(x - 0.036, ys - 0.006, z - 0.004, x + 0.036, y + 0.034, z + 0.004)
    # the head of the ramp stays open: no frame and no gate there (owner 2026-12-22)
    o = f.finish(recalc=False)
    o['stand_at'] = ((X_W + X_E) / 2, EDGE_Y - 0.5)


def _east_line(low=True):
    """The neighbour wall's line, 0.75 m in: along the low courts (from the bend at the drop to the south end) or
    along the basketball courts (from the corner by the 餐厅 to the bend)."""
    b = [Vector(q) for q in SITE['boundary']]
    pts = sorted((q for q in b if q.x < -130 and 85 < q.y < 245), key=lambda q: q.y)
    bend = next(i for i, q in enumerate(pts) if abs(q.y - 118.56) < 0.01)            # site_corrections COURT_BEND
    pts = pts[bend:] if low else [q for q in pts[:bend + 1] if q.y > 88]
    out = []
    for a, c in zip(pts, pts[1:]):
        u = (c - a).normalized()
        nin = Vector((-u.y, u.x)) if Vector((-u.y, u.x)).x > 0 else Vector((u.y, -u.x))
        out.append((a + nin * 0.75, c + nin * 0.75, nin))
    if low:                                              # straight on over the bend: the row starts at the drop
        a, c, n = out[0]
        out[0] = (a - (c - a).normalized() * 3, c, n)
    line = [out[0][0]]
    for (a, c, n), (a2, c2, n2) in zip(out, out[1:]):   # mitre
        u, v = c - a, c2 - a2
        t = ((a2.x - a.x) * v.y - (a2.y - a.y) * v.x) / (u.x * v.y - u.y * v.x)
        line.append(a + u * t)
    line.append(out[-1][1])
    return line


def east_boards(C, y0=118.75, y1=214.0, order=None, tag='', low=True, wide=1.0):
    line = _east_line(low)

    def at_y(y):
        for a, c in zip(line, line[1:]):
            if a.y <= y <= c.y:
                return a + (c - a) * ((y - a.y) / (c.y - a.y))
    steel = mat('board_post_steel', (0.40, 0.41, 0.42), rough=0.5)
    cloth = mat('board_cloth_edge', (0.60, 0.60, 0.62), rough=0.7)
    fr = MB(f'court_board_frame_posts{tag}', [steel, cloth], C)
    pic = MB(f'court_board_pics{tag}', [sports.panel_mat('court_boards')], C)
    seq = order or [i for o in ORDER for i in o]
    y, k = y0, 0
    p = at_y(y)
    e = 5 / (896 * 3)                                    # keep clear of the neighbouring cell
    joints = []
    while k < len(seq):
        w = WIDTH[seq[k]] * wide
        # the next joint: w further along the line (chord across a bend)
        lo, hi = y, y + w + 0.2
        for _ in range(40):
            m = (lo + hi) / 2
            q = at_y(m)
            if q is None or (q - p).length > w:
                hi = m
            else:
                lo = m
        if lo > y1:
            break
        q = at_y(lo)
        u = (q - p).normalized()
        nin = Vector((u.y, -u.x)) if u.y > 0 else Vector((-u.y, u.x))       # towards the courts (+x)
        P = lambda s, t, z: (p.x + u.x * s + nin.x * t, p.y + u.y * s + nin.y * t, z)
        dz = 0.010 * math.sin(k * 2.7)                   # boards never hang to the millimetre
        gap, L = 0.006, (q - p).length
        za, zb = Z0 + dz, Z0 + HB + dz
        # seen from the courts north is on the left: image left = north = p
        c, r = seq[k] % 3, seq[k] // 3
        ua, ub, va, vb = c / 3 + e, (c + 1) / 3 - e, 1 - (r + 1) / 3 + e, 1 - r / 3 - e
        sports.quad_uv(pic, [P(gap, .046, za), P(L - gap, .046, za), P(L - gap, .046, zb), P(gap, .046, zb)],
                       [(ua, va), (ub, va), (ub, vb), (ua, vb)])
        # (its front 3 cm behind the picture: with 1 mm tools/zfight.py took the two for one plane and pushed the cloth
        # out by 3 mm, over 15 of the 36 pictures: white boards)
        fr.bar(Vector(P(gap, .003, (za + zb) / 2)), Vector(P(L - gap, .003, (za + zb) / 2)), 0.026, HB, 1)
        for z in (za + 0.05, (za + zb) / 2, zb - 0.06):  # angle-iron rails behind
            fr.bar(Vector(P(0, -.034, z)), Vector(P(L, -.034, z)), 0.04, 0.04, 0)
        joints.append((p.copy(), nin.copy()))
        y, p, k = lo, q, k + 1
    joints.append((p.copy(), nin.copy()))
    for j, nn in joints:                                 # a short square post under every joint
        b = Vector((j.x, j.y, 0)) - Vector((nn.x, nn.y, 0)) * 0.082
        fr.bar(b, b + Vector((0, 0, Z0 + HB - 0.05)), 0.05, 0.05, 0)
        fr.bar(b, b + Vector((0, 0, 0.012)), 0.14, 0.14, 0)
        s = b - Vector((nn.x, nn.y, 0)) * 0.42           # raking stay behind
        fr.bar(s, b + Vector((0, 0, 1.9)), 0.03, 0.03, 0)
    fr.finish(recalc=False)
    pic.finish(recalc=False)
    print(f'[courts] {k} boards along {sum((c - a).length for a, c in zip(line, line[1:])):.0f} m of the east side, y {y0:.1f}..{p.y:.1f}')


def build(C):
    south_fence(C)
    east_boards(C)
    east_boards(C, 89.75, 117.6, ORDER_N, '_north', low=False, wide=1.045)      # (the 11 close the wall up to the fence)
