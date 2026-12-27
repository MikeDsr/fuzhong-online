"""Whole-campus massing model (白模) from the published site plan, with the detailed main gate placed in it.

  blender -b --factory-startup -P blender/campus/build_campus.py -- --cams air,gate,track --samples 64 --scale 50

Data: blender/campus/site.json, written by blender/tools/trace_siteplan.py from
refs/siteplan/site_plan_gov.jpg. Footprints, floor counts, the boundary and street lines come from that
plan. Every building's LOOK is a placeholder unless listed under KNOWN below (photos in refs/).
Campus frame = Blender world: origin at the north gate's roof centre, +Y into campus, +X along the street.
"""
import os
import sys
import json
import math
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
sys.path.insert(0, os.path.join(HERE, '..', 'gate'))
import importlib
import cbuild
importlib.reload(cbuild)
from cbuild import MB, mat, collection, clear_scene, frange, daylight, camera, setup_cycles
import build_gate as G
importlib.reload(G)
sys.path.insert(0, HERE)
import teach_old
import kejiguan
import wucheng
importlib.reload(kejiguan)
import girls_dorm
import canteen
importlib.reload(girls_dorm)
import boundary
importlib.reload(boundary)
importlib.reload(teach_old)
import plaza
importlib.reload(plaza)
import trees
importlib.reload(trees)
import sports
importlib.reload(sports)
import stand as stand_mod
importlib.reload(stand_mod)
import library
importlib.reload(library)
import terrain
importlib.reload(terrain)
import garden
importlib.reload(garden)
import south
importlib.reload(south)
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.geometry import tessellate_polygon

OUT = os.path.join(ROOT, 'out', 'campus')
SITE = json.load(open(os.path.join(HERE, 'site.json'), encoding='utf-8'))

# ------------------------------------------------------------------ per-building settings
# floor height (m), window spacing / width / height, wall material key
TYPES = {
    'teach': dict(fh=3.8, sp=3.6, ww=2.1, wh=1.8, wall='cream'),
    'dorm': dict(fh=3.1, sp=3.4, ww=1.5, wh=1.5, wall='cream'),
    'hall': dict(fh=4.8, sp=4.5, ww=2.4, wh=2.2, wall='cream'),
    'small': dict(fh=3.6, sp=3.4, ww=1.5, wh=1.5, wall='cream'),
}
BUILDINGS = {   # id -> type (+ overrides). Anything not listed here is skipped.
    'bangonglou': ('teach', {}), 'dierketang': ('teach', {}), 'dorm2': ('dorm', {}), 'dorm1': ('dorm', {}),
    # minzu_canting / xuesheng_canting (餐厅, 智慧餐饮文化中心) are modelled from photos: canteen.py
    # kejilou (科技馆) is modelled from photos: kejiguan.py; dorm16 (女生宿舍): girls_dorm.py
    # tushuguan (佳賢圖書館) is modelled from photos: library.py
    # old_teach6 / old_teach4 (教学楼) are modelled in detail from photos: teach_old.py
    # zonghe_jiaoxue (planned 综合教学楼) was never built: a garden (site_corrections.py, plaza)
    'yitilou': ('teach', {}),
    'wc': ('small', {}),
    # 'menfang' is the guard house: the detailed gate model already has it
}
TRACK = SITE['track']


def materials():
    M = G.materials()
    M['cream'] = mat('wall_cream', (0.56, 0.50, 0.42), rough=0.75, var=0.4, var_scale=0.6, dark=0.88,
                     bump=0.05, bump_scale=60)
    M['brick'] = mat('wall_brick', (0.30, 0.085, 0.05), rough=0.8, var=0.5, var_scale=1.5, dark=0.8,
                     bump=0.1, bump_scale=90)
    M['plinth'] = mat('plinth_stone', (0.30, 0.29, 0.27), rough=0.7, var=0.5, var_scale=4, dark=0.8)
    M['roof'] = mat('roof_concrete', (0.22, 0.215, 0.20), rough=0.9, var=0.5, var_scale=0.3, dark=0.8)
    M['paving'] = mat('paving', (0.30, 0.29, 0.27), rough=0.85, var=0.5, var_scale=0.15, dark=0.8,
                      bump=0.1, bump_scale=120)
    M['track'] = plaza.detail_mat('track_rubber', 0.9)        # sharp textures x baked light
    M['turf'] = plaza.detail_mat('grass_field', 0.95)          # natural grass (refs/track/*)
    M['line'] = mat('line_white', (0.80, 0.80, 0.78), rough=0.8)
    M['winframe'] = mat('window_frame', (0.62, 0.63, 0.62), metal=0.3, rough=0.4)
    M['sill'] = mat('sill_stone', (0.45, 0.44, 0.41), rough=0.6, var=0.4, var_scale=20, dark=0.8)
    M['membrane'] = mat('membrane_white', (0.82, 0.82, 0.80), rough=0.6)
    M['steel'] = mat('steel_white', (0.70, 0.71, 0.72), metal=0.5, rough=0.35)
    M['dome'] = mat('dome_metal', (0.75, 0.76, 0.78), metal=0.95, rough=0.22)
    M['gymwall'] = mat('gym_wall', (0.28, 0.12, 0.08), rough=0.75, var=0.4, var_scale=1, dark=0.85)
    M['salmon'] = mat('stand_salmon', (0.55, 0.25, 0.18), rough=0.8, var=0.3, var_scale=2, dark=0.85)
    return M


# ------------------------------------------------------------------ geometry helpers
def signed_area(p):
    return 0.5 * sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))


def ccw(p):
    p = [tuple(q) for q in p]
    return p if signed_area(p) > 0 else p[::-1]


def add_poly_face(mb, pts, z, mat=0, up=True):
    """Flat polygon (any shape, either winding) facing +Z (or -Z if up=False), as triangles —
    concave n-gons triangulate badly downstream, and a face pointing down bakes black."""
    pts = ccw(pts)
    if not up:
        pts = pts[::-1]
    vs = [mb.bm.verts.new((x, y, z)) for x, y in pts]
    if len(pts) <= 4 and _convex(pts):
        f = mb.bm.faces.new(vs)
        f.material_index = mat
        return
    for tri in tessellate_polygon([[Vector((x, y, 0)) for x, y in pts]]):
        a, b, c = (vs[i] for i in tri)
        cr = (b.co.x - a.co.x) * (c.co.y - a.co.y) - (b.co.y - a.co.y) * (c.co.x - a.co.x)
        f = mb.bm.faces.new((a, b, c) if (cr > 0) == up else (a, c, b))
        f.material_index = mat


def _convex(p):
    n = len(p)
    s = [(p[(i + 1) % n][0] - p[i][0]) * (p[(i + 2) % n][1] - p[i][1]) -
         (p[(i + 1) % n][1] - p[i][1]) * (p[(i + 2) % n][0] - p[i][0]) for i in range(n)]
    return all(v > 0 for v in s) or all(v < 0 for v in s)


def add_quad(mb, a, b, c, d, mat=0):
    f = mb.bm.faces.new([mb.bm.verts.new(v) for v in (a, b, c, d)])
    f.material_index = mat
    return f


def extrude_walls(mb, pts, z0, z1, mat=0):
    """Outward-facing walls of a CCW polygon."""
    n = len(pts)
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[(i + 1) % n]
        add_quad(mb, (ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1), mat)


def stadium(cx, cy, ux, uy, half, r, seg=48):
    """Closed CCW outline of a stadium (two straights + semicircles), long axis u."""
    wx, wy = -uy, ux
    pts = []
    for end, a0 in ((1, -math.pi / 2), (-1, math.pi / 2)):
        ex, ey = cx + ux * half * end, cy + uy * half * end
        for k in range(seg + 1):
            a = a0 + math.pi * k / seg
            pts.append((ex + r * (math.cos(a) * ux + math.sin(a) * wx), ey + r * (math.cos(a) * uy + math.sin(a) * wy)))
    return ccw(pts)


def ring(mb, outer, inner, z, mat=0):
    """Band between two outlines with the same vertex count (both CCW, same start)."""
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        add_quad(mb, (*inner[i], z), (*outer[i], z), (*outer[j], z), (*inner[j], z), mat)   # faces +Z


def strip(mb, line, w, z, mat=0, closed=False):
    """Flat painted line of width w along a polyline."""
    n = len(line)
    rng = range(n if closed else n - 1)
    for i in rng:
        a, b = Vector((*line[i], 0)), Vector((*line[(i + 1) % n], 0))
        d = (b - a)
        if d.length < 1e-6:
            continue
        s = Vector((-d.y, d.x, 0)).normalized() * (w / 2)
        add_quad(mb, (*(a - s).xy, z), (*(b - s).xy, z), (*(b + s).xy, z), (*(a + s).xy, z), mat)


def obox(mb, c, u, lu, ln, z0, z1, mat=0):
    """Box centred on c (xy), length lu along the unit vector u, depth ln across it, from z0 to z1."""
    w = Vector((-u.y, u.x, 0))
    M = Matrix(((u.x * lu, w.x * ln, 0, c.x), (u.y * lu, w.y * ln, 0, c.y),
                (0, 0, z1 - z0, (z0 + z1) / 2), (0, 0, 0, 1)))
    mb.boxm(M, mat)


# ------------------------------------------------------------------ buildings
def building(M, C, b, kind, over):
    t = dict(TYPES[kind])
    t.update(over)
    pts = ccw(b['polygon'])
    floors = b['floors']
    H = b.get('height') or floors * t['fh'] + 0.6
    fh = (H - 0.6) / floors
    mb = MB(f"bld_{b['id']}", [M[t['wall']], M['plinth'], M['roof']], C)
    skip = t.get('skip_face') or (lambda a, c: False)    # faces built elsewhere (wucheng.py)
    if not t.get('skip_face'):
        extrude_walls(mb, pts, 0.0, 0.6, 1)             # stone plinth
        extrude_walls(mb, pts, 0.6, H + 0.9, 0)         # walls up to the parapet top
    else:
        for a, c in zip(pts, pts[1:] + pts[:1]):
            if not skip(a, c):
                for z0, z1, m in ((0.0, 0.6, 1), (0.6, H + 0.9, 0)):
                    add_quad(mb, (*a, z0), (*c, z0), (*c, z1), (*a, z1), m)
    add_poly_face(mb, pts, H, 2)                        # roof
    # parapet: thin band inside the wall line
    n = len(pts)
    for i in range(n):
        a, c = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        d = c - a
        if d.length < 0.3:
            continue
        inward = Vector((-d.y, d.x, 0)).normalized() * 0.25
        a2, c2 = a + inward, c + inward
        add_quad(mb, (*c2.xy, H), (*a2.xy, H), (*a2.xy, H + 0.9), (*c2.xy, H + 0.9), 0)
        add_quad(mb, (*a.xy, H + 0.9), (*c.xy, H + 0.9), (*c2.xy, H + 0.9), (*a2.xy, H + 0.9), 0)
    mb.finish(recalc=False)
    # windows: dark glass panes set 6 cm behind an aluminium frame, stone sill below, a slab band
    # at every floor line. Glass is rendered live in the browser; frames/sills/bands are vertex-baked.
    win = MB(f"bld_{b['id']}_windows", [M['glass']], C)
    fr = MB(f"bld_{b['id']}_frames", [M['winframe'], M['sill'], M[t['wall']]], C)
    for i in range(n):
        a, c = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        d = c - a
        L = d.length
        if L < 0.5 or skip(pts[i], pts[(i + 1) % n]):
            continue
        u = d / L
        nrm = Vector((u.y, -u.x, 0))                    # outward
        for f in range(1, floors):                      # floor-line bands
            z = 0.6 + f * fh
            obox(fr, a + d / 2 + nrm * 0.04, u, L + 0.08, 0.08, z - 0.09, z + 0.09, 2)
        if L < t['sp'] or (t.get('skip_win') and t['skip_win'](a, c)):   # skip_win: a face built elsewhere
            continue
        k = int((L - 1.0) // t['sp'])
        ww = t['ww']
        for j in range(k):
            m = (j + 0.5 - k / 2) * t['sp'] + L / 2
            ctr = a + u * m
            p0, p1 = ctr - u * (ww / 2) + nrm * 0.03, ctr + u * (ww / 2) + nrm * 0.03
            for f in range(floors):
                z0 = 0.6 + f * fh + 0.9
                z1 = min(z0 + t['wh'], 0.6 + (f + 1) * fh - 0.35)
                add_quad(win, (*p0.xy, z0), (*p1.xy, z0), (*p1.xy, z1), (*p0.xy, z1), 0)
                fo, fw = nrm * 0.05, 0.07                 # frame: 10 cm deep, 7 cm wide
                obox(fr, ctr + fo, u, ww + fw, 0.1, z1 - fw / 2, z1 + fw / 2, 0)
                obox(fr, ctr + fo, u, ww + fw, 0.1, z0 - fw / 2, z0 + fw / 2, 0)
                for e in (-1, 1):
                    obox(fr, ctr + u * (e * ww / 2) + fo, u, fw, 0.1, z0 + fw / 2, z1 - fw / 2, 0)
                obox(fr, ctr + fo, u, 0.05, 0.08, z0, z1, 0)            # centre mullion
                obox(fr, ctr + nrm * 0.08, u, ww + 0.2, 0.16, z0 - 0.12, z0 - 0.04, 1)   # sill
    fr.finish(recalc=False)
    win.finish(recalc=False)
    return H


def gym(M, C, b):
    """体育训练馆 (2F): dark red walls, flat roof with a deep overhang on the field side (photo)."""
    pts = ccw(b['polygon'])
    H = 13.0
    mb = MB('bld_gym', [M['gymwall'], M['plinth'], M['roof'], M['steel']], C)
    extrude_walls(mb, pts, 0.0, 0.6, 1)
    extrude_walls(mb, pts, 0.6, H, 0)
    # roof slab, pushed out toward the track centre
    tc = Vector((*TRACK['centre'], 0))
    ctr = sum((Vector((*p, 0)) for p in pts), Vector()) / len(pts)
    to_t = (tc - ctr).normalized()
    roof = []
    for p in pts:
        v = Vector((*p, 0))
        rel = (v - ctr)
        push = 4.5 if rel.dot(to_t) > 0 else 0.6
        roof.append((v + rel.normalized() * 0.6 + to_t * (push if rel.dot(to_t) > 0 else 0)).xy[:])
    roof = ccw(roof)
    add_poly_face(mb, roof, H + 0.8, 2)
    add_poly_face(mb, roof, H, 3, up=False)
    extrude_walls(mb, roof, H, H + 0.8, 3)
    mb.finish(recalc=False)
    win = MB('bld_gym_windows', [M['glass']], C)
    n = len(pts)
    for i in range(n):
        a, c = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        L = (c - a).length
        if L < 8:
            continue
        u = (c - a) / L
        out = Vector((u.y, -u.x, 0)) * 0.03
        for s in frange(3.0, L - 4.0, 5.0):
            p0, p1 = a + u * s + out, a + u * (s + 3.5) + out
            add_quad(win, (*p0.xy, 8.0), (*p1.xy, 8.0), (*p1.xy, 11.0), (*p0.xy, 11.0), 0)
    win.finish(recalc=False)


def south_gate(M, C, b):
    """南大门: shape unknown (no photo) — a flat canopy on columns so the entrance stays open."""
    pts = ccw(b['polygon'])
    mb = MB('bld_nandamen', [M['cream'], M['roof']], C)
    add_poly_face(mb, pts, 5.2, 1)
    add_poly_face(mb, pts, 4.6, 0, up=False)
    extrude_walls(mb, pts, 4.6, 5.2, 0)
    mb.finish(recalc=False)
    col = MB('nandamen_posts', M['cream'], C)
    n = len(pts)
    for i in range(n):
        a, c = Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        L = (c - a).length
        if L < 10:
            continue
        u = (c - a) / L
        inn = Vector((-u.y, u.x, 0)) * 0.6
        for s in frange(0.8, L - 0.7, (L - 1.6) / max(1, round((L - 1.6) / 6.0))):
            q = a + u * s + inn
            col.box(q.x - 0.25, q.y - 0.25, 0, q.x + 0.25, q.y + 0.25, 4.6)
    col.finish()


# ------------------------------------------------------------------ ground
def ground(M, C):
    bnd = ccw(SITE['boundary'])
    g = MB('campus_ground', [M['paving'], M['asphalt'], M['concrete']], C)
    add_poly_face(g, bnd, 0.0, 0)
    # north street (十里店南街): sidewalk to the kerb, road, far sidewalk
    sy = SITE['street_y']
    X0, X1 = -260, 220
    kerb = -8.4
    # layers are kept >= 1.5 cm apart so they never z-fight: sidewalk -0.02, road -0.10, campus 0.00
    add_poly_face(g, [(X1, kerb), (X1, sy['red_line']), (X0, sy['red_line']), (X0, kerb)], -0.02, 0)
    add_poly_face(g, [(X1, sy['far_edge'] + 0.6), (X1, kerb), (X0, kerb), (X0, sy['far_edge'] + 0.6)], -0.10, 1)
    add_poly_face(g, [(X1, sy['far_edge'] - 4.0), (X1, sy['far_edge'] + 0.6),
                      (X0, sy['far_edge'] + 0.6), (X0, sy['far_edge'] - 4.0)], -0.02, 0)
    extrude_walls(g, ccw([(X0, kerb - 0.001), (X1, kerb - 0.001), (X1, kerb), (X0, kerb)]), -0.10, -0.02, 2)
    # south road (B585#)
    (a, b), (c, d) = SITE['south_road']['red_line'], SITE['south_road']['far_edge']
    add_poly_face(g, ccw([a, b, d, c]), -0.10, 1)
    g.finish(recalc=False)


def ground_far(M, C):
    """Ground under and around everything, 14 cm below the surfaces, per terrain zone (built after
    terrain.apply: a displaced box poked up through the low level and the ramps)."""
    far = MB('ground_far', M['concrete'], C)
    pieces = [(z['ext'] + z['holes'], z['plane']) for z in terrain.T['far']]
    for loops, pl in pieces:
        vl = [[Vector((x, y, 0.0)) for x, y in r] for r in loops]
        flat = [p for r in vl for p in r]
        vs = [far.bm.verts.new((p.x, p.y, pl[0] + pl[1] * p.x + pl[2] * p.y - 0.14)) for p in flat]
        if pl[1] or pl[2]:                          # beside a wall-less ramp side the ground leans down: stay under it there
            for v in vs:
                if any(-0.3 < (v.co.x - q[0]) * q[2] + (v.co.y - q[1]) * q[3] < q[4] + 0.3 and
                       abs((v.co.x - q[0]) * q[5] + (v.co.y - q[1]) * q[6]) < 0.3 for q in terrain.SOFT):
                    v.co.z -= 0.35
        for tri in tessellate_polygon(vl):
            f = far.bm.faces.new([vs[i] for i in tri])
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
    far.finish(recalc=False)


def track(M, C):
    cx, cy = TRACK['centre']
    ux, uy = TRACK['axis']
    half = TRACK['straight'] / 2
    r0, lw, nl = TRACK['r_inner'], TRACK['lane_w'], TRACK['lanes']
    r1 = r0 + lw * nl
    t = MB('track_surface', [M['track'], M['turf']], C)
    inner = stadium(cx, cy, ux, uy, half, r0)
    outer = stadium(cx, cy, ux, uy, half, r1 + 1.0)
    # rebuild with identical vertex order so ring() can pair them
    ring(t, outer, inner, 0.03, 0)
    # turf as concentric bands (a fan of long slivers leaves unbaked texels)
    prev = inner
    for f in (0.75, 0.5, 0.25, 0.0):
        nxt = stadium(cx, cy, ux, uy, half, max(r0 * f, 0.01))
        ring(t, prev, nxt, 0.03, 1)
        prev = nxt
    # weld: every quad was its own island in the light-map unwrap, and the thin ones baked black
    # (owner: black wedges / creases on the field, a black patch on the track)
    bmesh.ops.remove_doubles(t.bm, verts=t.bm.verts[:], dist=0.002)
    plaza.detail_uv(t)
    t.finish(recalc=False)
    ln = MB('track_lines', M['line'], C)
    for k in range(nl + 1):
        strip(ln, stadium(cx, cy, ux, uy, half, r0 + lw * k), 0.05, 0.045, closed=True)
    # natural-grass field: no painted pitch markings in the photos (refs/track/*), only small goals
    u, w = Vector((ux, uy)), Vector((-uy, ux))
    O = Vector((cx, cy))

    def Q(s, q):
        v = O + u * s + w * q
        return (v.x, v.y)
    hl = 50.0
    ln.finish(recalc=False)
    goals = MB('track_goals', M['line'], C)
    for sg in (1, -1):
        p0, p1 = Q(sg * hl, -1.5), Q(sg * hl, 1.5)            # 3 x 2 m goals (photos)
        b0, b1 = Q(sg * (hl + 1.0), -1.5), Q(sg * (hl + 1.0), 1.5)
        for p in (p0, p1):
            goals.cyl((*p, 0), (*p, 2.0), 0.045, seg=8)
        goals.cyl((*p0, 2.0), (*p1, 2.0), 0.045, seg=8)
        for p, q in ((p0, b0), (p1, b1)):
            goals.cyl((*p, 2.0), (*q, 0.0), 0.03, seg=6)
        goals.cyl((*b0, 0.03), (*b1, 0.03), 0.03, seg=6)
    goals.finish()


# ------------------------------------------------------------------ main
def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = {'cams': 'air', 'samples': 64, 'scale': 50, 'interior': True}
    for i, k in enumerate(a):
        if k == '--no-interior':             # without the 教学楼 interior (teach_in.py)
            o['interior'] = False
        if k == '--cams':
            o['cams'] = a[i + 1]
        elif k == '--samples':
            o['samples'] = int(a[i + 1])
        elif k == '--scale':
            o['scale'] = int(a[i + 1])
    return o


def plant_trees(C):
    """Tree variants (blender/lib/trees.py) placed by collection instances, so renders and the bake see
    them; the web gets one .glb per variant + the placements (three.js coordinates)."""
    variants = trees.make_variants()
    pl = list(plaza.D['trees'])
    # clipped hedges (owner: no more green boxes): one leaf-card mesh per hedge, drawn like a tree variant
    sh = plaza.D.get('south_hedge', [])
    hedge_list = [(h['ext'][0], 0.8, 'leaf_box') for h in plaza.D['hedges']] + \
                 [(h['ext'][0], 0.55 if i == 0 else 0.85, 'leaf_boxy' if i == 0 else 'leaf_box') for i, h in enumerate(sh)] + \
                 [(h['ext'][0], 1.3, 'leaf_box') for h in plaza.D.get('rear_hedge', [])]   # on the rear steps
    for i, (ring, H, leaf) in enumerate(hedge_list):
        coll = bpy.data.collections.new(f'tree_hedge_{i}')
        _, (cx, cy) = trees.hedge(f'tree_hedge_{i}', ring, H, 100 + i, coll, leaf, zfun=terrain.height)
        variants[f'hedge_{i}'] = coll
        pl.append((f'hedge_{i}', cx, cy, 0.0, 1.0))
    # clipped round shrubs on the teaching building's rear steps (owner photos 2026-12-16)
    for i, (x, y, R, H) in enumerate(plaza.D.get('rear_balls', [])):
        coll = bpy.data.collections.new(f'tree_hedge_ball_{i}')
        trees.topiary(f'tree_hedge_ball_{i}', R, H, 300 + i, coll)
        variants[f'hedge_ball_{i}'] = coll
        pl.append((f'hedge_ball_{i}', x, y, 0.0, 1.0))
    # 五城路 (owner 2026-12-23): the low natural hedge along the north kerb and the clipped box hedges on the lawn, one
    # module each, placed many times (level ground)
    for key, (L, W, H, dens, shoots) in {'n': (3.4, 0.5, 0.52, 120.0, 0.16), 's': (6.2, 0.95, 0.85, 110.0, 0.025)}.items():
        if any(h[0] == key for h in plaza.D.get('wu_hedge', [])):
            coll = bpy.data.collections.new(f'tree_hedge_w{key}')
            trees.hedge(f'tree_hedge_w{key}', [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)], H,
                        400 + len(key), coll, density=dens, shoots=shoots)
            variants[f'hedge_w{key}'] = coll
            pl += [(f'hedge_w{key}', x, y, math.pi if turn else 0.0, 1.0) for k, x, y, turn in plaza.D['wu_hedge'] if k == key]
    trees.place(variants, pl, C)
    web = os.environ.get('FZ_WEB') or os.path.join(ROOT, 'web', 'public', 'assets')      # (FZ_WEB: a staging folder)
    os.makedirs(os.path.join(web, 'campus'), exist_ok=True)
    trees.export_variants(variants, os.path.join(web, 'trees'))
    with open(os.path.join(web, 'campus', 'trees.json'), 'w') as f:
        json.dump({'variants': sorted(variants),
                   'instances': [[v, round(x, 2), round(terrain.height(x, y), 3), round(-y, 2), yaw, s]
                                 for v, x, y, yaw, s in pl]}, f)
    print(f'[campus] {len(pl)} trees, {len(variants)} variants')


def top_camera(name, c, width):
    """Orthographic, straight down, image up = +X and right = -Y like refs/teach_old/topdown_full.jpg."""
    cd = bpy.data.cameras.new(name)
    cd.type = 'ORTHO'
    cd.ortho_scale = width
    cd.clip_end = 1000
    ob = bpy.data.objects.new(name, cd)
    ob.location = (c[0], c[1], 300)
    ob.rotation_euler = (0, 0, -math.pi / 2)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def main():
    o = args()
    t0 = time.time()
    clear_scene()
    os.makedirs(OUT, exist_ok=True)
    M = materials()
    C_gate, C_b, C_g, C_env, C_t, C_p = (collection(n) for n in
                                         ('gate', 'campus_bldg', 'campus_ground', 'environment', 'teach',
                                          'plaza'))
    G.build_gate(M, C_gate)
    G.build_retractable_gate(M, C_gate)
    G.build_guardhouse(M, C_gate)
    G.build_side_wall(M, C_gate)
    G.build_east_wall(M, C_gate)
    G.build_ground(M, C_g, base=False)
    C_s, C_l = collection('sports'), collection('library')
    heights = {}
    for b in SITE['buildings']:
        bid = b['id']
        if bid in BUILDINGS:
            kind, over = BUILDINGS[bid]
            if bid in wucheng.FRONTS:                    # 五城路 north side: fronts from photos
                heights[bid] = wucheng.build(M, C_b, b, building, kind)
            else:
                heights[bid] = building(M, C_b, b, kind, over)
        elif bid == 'gym':
            pass                                         # south.build_low (after the terrain)
        elif bid == 'zhuxitai':
            stand_mod.build(M, C_s, b, TRACK)
        elif bid == 'tushuguan':
            library.build(M, C_l, b)
        elif bid == 'kejilou':
            kejiguan.build(M, C_b, b)
            heights['kejilou_east'] = building(M, C_b, {'id': 'kejilou_east', 'polygon': kejiguan.EAST_BLOCK,
                                                        'floors': b['floors'], 'height': kejiguan.TOP}, 'teach', kejiguan.EAST)
        elif bid == 'dorm16':
            girls_dorm.build(M, C_b, b)
        elif bid == 'xuesheng_canting':
            mz = next(x for x in SITE['buildings'] if x['id'] == 'minzu_canting')
            heights.update(canteen.build(M, C_b, building, b, mz))
        elif bid == 'nandamen':
            pass                                         # south.build_static
    teach_old.INTERIOR = o['interior']
    teach_old.build(M, C_t)
    plaza.build(M, C_p)
    plaza.gate_back(M, C_gate)
    plant_trees(collection('trees'))
    ground(M, C_g)
    track(M, C_s)
    sports.build(M, C_s)
    C_gd, C_so = collection('garden'), collection('south')
    garden.build(M, C_gd)
    south.build_static(M, C_so)
    boundary.build(C_env, SITE['boundary'], SITE['buildings'], plaza.D['roads'], plaza.D['nanmen'])   # enclosure along the red line
    # ground levels (owner): move everything to the terrain, then the retaining walls and the low-level
    # buildings that are modelled with absolute heights
    objs = [o for c in bpy.data.collections if c.name in ('gate', 'campus_bldg', 'campus_ground', 'environment',
                                                           'teach', 'plaza', 'sports', 'library', 'trees',
                                                           'garden', 'south') for o in c.objects]
    terrain.apply(objs)
    terrain.open_under_roads()
    ground_far(M, C_g)
    F = plaza.D['fence']
    terrain.walls(C_env, SITE['boundary'], [F['north'], F.get('south', F['north'])] + F['west'])
    south.build_low(M, C_so, SITE, -terrain.T['drop'])
    if o['interior']:
        teach_old.east_entry(C_t, terrain.height)        # the east door's steps (built on the ground there)
    if o['interior']:
        import teach_in
        print(f'[campus] {time.time() - t0:.0f} s: teach_in', flush=True)
        teach_in.build(M, collection('teach_in'))
        import canteen_in
        print(f'[campus] {time.time() - t0:.0f} s: canteen_in', flush=True)
        canteen_in.build(collection('canteen_in'))
        import gym_in
        print(f'[campus] {time.time() - t0:.0f} s: gym_in', flush=True)
        gym_in.build(collection('gym_in'), -terrain.T['drop'])
        import dorm_in
        print(f'[campus] {time.time() - t0:.0f} s: dorm_in', flush=True)
        dorm_in.build(M, collection('dorm_in'), collection('dorm_block'))
        import library_in
        print(f'[campus] {time.time() - t0:.0f} s: library_in', flush=True)
        library_in.build(collection('library_in'))
        import kejiguan_in
        print(f'[campus] {time.time() - t0:.0f} s: kejiguan_in', flush=True)
        kejiguan_in.build(collection('kjg_in'))
    daylight(sun_elev=48, sun_az=-35, sun_strength=9.0, sky_strength=0.25)
    setup_cycles(samples=o['samples'], exposure=-0.4)
    tc = TRACK['centre']
    cams = {
        'air': (camera('cam_air', (-210, -90, 170), (-20, 120, 0), 26), (1600, 1000)),
        'air2': (camera('cam_air2', (120, 330, 150), (-30, 100, 0), 26), (1600, 1000)),
        'gate': (camera('cam_gate', (-11.5, -15.0, 2.0), (0.6, 0, 4.6), 24), (1600, 1000)),
        'inside': (camera('cam_inside', (2.0, 6.0, 1.7), (-20, 90, 4), 22), (1600, 1000)),
        'track': (camera('cam_track', (tc[0] + 10, tc[1] + 20, 1.7), (tc[0] - 60, tc[1] - 20, 6), 22), (1600, 1000)),
        # 教学楼, matching refs/teach_old/*
        't_aerial': (camera('cam_t_aerial', (-4, 34, 31), (43, 97, 11), 32), (1557, 927)),
        't_plaza': (camera('cam_t_plaza', (49.12, 30, 1.7), (49.12, 92, 13.5), 28), (1440, 1080)),
        't_track': (camera('cam_t_track', (-60, 86, 1.7), (14, 100, 12), 46), (1620, 690)),
        't_close': (camera('cam_t_close', (40.5, 72, 1.7), (49.12, 90, 5.5), 24), (1600, 1000)),
        't_rear': (camera('cam_t_rear', (-48, 150, 1.7), (22, 104, 15), 40), (960, 1280)),
        # the rear (south) side: owner's drone still and the view up the rear steps (photos in chat, 2026-12-16)
        't_south': (camera('cam_t_south', (49.0, 162.0, 21.0), (49.12, 112.0, 10.0), 22), (1641, 829)),
        't_steps_s': (camera('cam_t_steps_s', (41.0, 129.0, 4.8), (51.0, 112.5, 4.5), 22), (1642, 928)),
        # 五彩广场 + gate forecourt, matching refs/plaza/*, refs/gate_inside/*
        'p_north': (camera('cam_p_north', (46.5, 9.0, 24.0), (49.5, 75, 6.0), 17), (1704, 1280)),
        'p_gate': (camera('cam_p_gate', (1.6, 12.5, 0.35), (0.0, 0.0, 4.2), 19), (1536, 1152)),
        'p_walk': (camera('cam_p_walk', (47.0, 33.0, 1.65), (49.12, 85.0, 6.0), 24), (1600, 1000)),
        'p_turn': (camera('cam_p_turn', (2.0, 14.0, 1.65), (40.0, 30.0, 1.5), 24), (1600, 1000)),
        't_top': (top_camera('cam_t_top', (46.75, 102.4), 182.0), (1920, 1250)),
        # sports ground, 五城路 (refs/track/*, refs/wucheng_road/*)
        's_stand': (camera('cam_s_stand', (-82.0, 141.0, 1.6), (-100.0, 133.0, 4.6), 30), (1440, 1080)),
        's_north': (camera('cam_s_north', (-38.0, 112.0, 1.6), (-70.0, 40.0, 9.0), 22), (1706, 1280)),
        's_teach': (camera('cam_s_teach', (-28.0, 128.0, 1.6), (14.0, 98.0, 9.0), 24), (1279, 1706)),
        's_road': (camera('cam_s_road', (-8.0, 21.5, 1.6), (-60.0, 24.5, 3.5), 24), (1280, 960)),
        's_sign': (camera('cam_s_sign', (-12.6, 27.0, 1.55), (-17.0, 60.0, 1.2), 22), (1279, 1706)),
        # library (photos in chat)
        'l_front': (camera('cam_l_front', (90.0, 48.6, 1.2), (101.9, 48.6, 7.5), 16), (1000, 667)),
        'l_portal': (camera('cam_l_portal', (95.5, 48.6, 1.7), (101.9, 48.6, 5.6), 20), (916, 1300)),
        'l_plaza': (camera('cam_l_plaza', (78.0, 56.0, 1.6), (102.0, 47.0, 6.0), 30), (1279, 1706)),
        'l_sculpt': (camera('cam_l_sculpt', (55.0, 61.0, 1.6), (61.5, 58.0, 1.2), 30), (1279, 1706)),
        # 锅炉房 lane, 园子, south end (owner photos in chat)
        'g_lane': (camera('cam_g_lane', (16.8, 162.5, 1.5), (16.0, 140.0, 3.6), 24), (1279, 1706)),
        'g_pond': (camera('cam_g_pond', (62.0, 178.5, 1.6), (36.0, 184.0, 1.6), 26), (1600, 1000)),
        'g_pav': (camera('cam_g_pav', (40.0, 179.0, 1.6), (29.0, 170.6, 3.0), 26), (1600, 1000)),
        'g_arch': (camera('cam_g_arch', (95.0, 192.0, 1.6), (89.2, 187.0, 2.4), 26), (1000, 1300)),
        'x_south': (camera('cam_x_south', (-30.0, 200.0, 1.6), (-20.0, 260.0, 5.0), 22), (1706, 1280)),
        'x_gym': (camera('cam_x_gym', (-22.0, 196.0, 1.6), (30.0, 228.0, 7.0), 24), (1706, 1280)),
        'x_gate': (camera('cam_x_gate', (-37.5, 274.0, -1.0), (-35.0, 256.0, 6.5), 22), (1706, 1280)),
        'x_stone': (camera('cam_x_stone', (-34.5, 252.0, -0.9), (-33.0, 241.0, -1.4), 26), (1000, 750)),
        'x_air': (camera('cam_x_air', (-80.0, 300.0, 70.0), (10.0, 190.0, 0.0), 30), (1600, 1000)),
    }
    if o['interior']:                        # 教学楼 interior, matching refs/teach_in/* (wide like the vlogs)
        z1, z2 = teach_old.zf(0), teach_old.zf(1)
        cams.update({
            'i_back': (camera('cam_i_back', (39.3, 105.3, z2 + 1.55), (31.5, 108.9, z2 + 1.6), 16), (1280, 720)),
            'i_front': (camera('cam_i_front', (34.6, 106.0, z2 + 1.25), (40.0, 108.0, z2 + 2.0), 18), (1280, 720)),
            'i_desks': (camera('cam_i_desks', (38.9, 104.8, z2 + 1.7), (33.0, 110.3, z2 + 0.5), 14), (1280, 720)),
            'i_corr': (camera('cam_i_corr', (45.0, 102.45, z2 + 1.5), (20.0, 102.45, z2 + 1.35), 16), (1280, 720)),
            'i_atrium': (camera('cam_i_atrium', (49.12, 93.2, z1 + 1.55), (49.12, 112.0, z1 + 3.4), 14), (1280, 720)),
            'i_entry': (camera('cam_i_entry', (51.0, 104.0, z1 + 1.5), (48.6, 92.0, z1 + 4.2), 14), (1280, 720)),
            'i_rear': (camera('cam_i_rear', (53.6, 103.2, z1 + 1.6), (47.0, 112.0, z1 + 1.4), 16), (1280, 720)),
            'i_stair': (camera('cam_i_stair', (41.9, 100.1, z2 + 1.6), (42.9, 93.0, z2 + 3.0), 14), (1280, 720)),
            'i_down': (camera('cam_i_down', (49.12, 100.45, teach_old.zf(4) + 1.75), (49.12, 92.5, z1), 14), (1280, 720)),
            'i_up': (camera('cam_i_up', (49.12, 100.7, 18.45 + 1.6), (49.12, 89.0, 17.0), 14), (1280, 720)),
        })
    # faces in the same plane flicker in the web (z-fighting; Blender renders them fine): pull the smaller
    # of each overlapping pair out by 3 mm (owner 2026-12-17: walls, the library portal, the gate flickered)
    sys.path.insert(0, os.path.join(ROOT, 'blender', 'tools'))
    import clear_rooms
    print(f'[campus] {time.time() - t0:.0f} s: clear_rooms', flush=True)
    clear_rooms.run()
    import zfight
    bpy.context.view_layer.update()          # objects placed by location (doors on their hinges, terrain moves)
    print(f'[campus] {time.time() - t0:.0f} s: zfight', flush=True)
    zfight.separate([ob for ob in bpy.context.scene.objects
                     if ob.type == 'MESH' and not ob.name.startswith('tree_')])
    print(f'[campus] built in {time.time() - t0:.1f}s')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'campus.blend'))
    sc = bpy.context.scene
    for name in o['cams'].split(','):
        if name not in cams:                 # '--cams none': build only
            continue
        cam, (rx, ry) = cams[name]
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.resolution_percentage = o['scale']
        sc.render.filepath = os.path.join(OUT, f'render_{name}.png')
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'[campus] rendered {name} in {time.time() - t1:.1f}s')
    print(f'[campus] total {time.time() - t0:.1f}s')


main()
