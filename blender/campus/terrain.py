"""Ground levels of the campus (owner): the south part is ~2.5 m below the sports ground, joined by ramps
and retaining walls; the platform north of the track is 0.5 m up. Zones, planes and the walls come from
plaza.json 'terrain' (blender/tools/layout_plaza.py).

The whole campus is first built flat (z = 0 = the sports ground). Then apply() moves every object to the
ground height of where it stands:
  - an object that does not cross any zone edge is moved up/down as a whole;
  - otherwise each vertex takes the height under it. Ground-like (horizontal) faces that straddle a zone
    edge are cut along it first, and torn apart where the edge is a retaining wall, so each side of the
    wall gets its own level.
walls() builds the retaining walls along every height jump (no railings: owner).
"""
import math
import bmesh
import bpy
import numpy as np
from mathutils import Vector, Matrix
import plaza
from cbuild import MB, mat

T = plaza.D['terrain']
ZONES = [(z['name'], np.array(z['ext'][0], float), z['plane'], [np.array(h, float) for h in z['holes']])
         for z in T['zones']]
SEGS = []                     # (ax, ay, bx, by) of every zone edge
for _, ring, _, holes in ZONES:
    for r in [ring] + holes:
        for i in range(len(r)):
            a, b = r[i], r[(i + 1) % len(r)]
            if math.hypot(*(b - a)) > 1e-4:
                SEGS.append((float(a[0]), float(a[1]), float(b[0]), float(b[1])))
CLIFFS = T['cliffs']

# ramp sides without a wall (layout_plaza SOFT): the neighbour's ground leans into the ramp over SOFT_W
# metres, from the ramp's own plane at the edge to the neighbour's level. Ground meshes are also cut at
# W/2 and W from the edge so the bank has vertices to bend at.
SOFT_W = float(T.get('soft_w', 2.5))
_PLANES = {z['name']: z['plane'] for z in T['zones']}
SOFT = []                     # (ax, ay, ux, uy, L, nx, ny, ramp plane), collinear pieces joined
for c in T.get('soft', []):
    (ax, ay), (bx, by) = c['a'], c['b']
    L = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / L, (by - ay) / L
    if SOFT:
        p = SOFT[-1]
        ex, ey = p[0] + p[2] * p[4], p[1] + p[3] * p[4]
        if (abs(ex - ax) < 1e-3 and abs(ey - ay) < 1e-3 and abs(p[2] * uy - p[3] * ux) < 1e-4
                and abs(p[5] - c['n'][0]) < 1e-3 and abs(p[6] - c['n'][1]) < 1e-3 and p[7] == _PLANES[c['ramp']]):
            SOFT[-1] = (p[0], p[1], p[2], p[3], p[4] + L, p[5], p[6], p[7])
            continue
    SOFT.append((ax, ay, ux, uy, L, c['n'][0], c['n'][1], _PLANES[c['ramp']]))
for ax, ay, ux, uy, L, nx, ny, _ in SOFT:
    for k in (0.5, 1.0):
        ox, oy = ax + nx * SOFT_W * k, ay + ny * SOFT_W * k
        SEGS.append((ox, oy, ox + ux * L, oy + uy * L))
RAILINGS = False    # owner (2026-12-06): no steel railings along the drops (ramp, courts, garden)


def _pip(px, py, ring):
    """Even-odd point-in-polygon for numpy point arrays."""
    inside = np.zeros(px.shape, bool)
    x0, y0 = ring[:, 0], ring[:, 1]
    x1, y1 = np.roll(x0, -1), np.roll(y0, -1)
    for a, b, c, d in zip(x0, y0, x1, y1):
        if b == d:
            continue
        cond = (b > py) != (d > py)
        xint = a + (py - b) * (c - a) / (d - b)
        inside ^= cond & (px < xint)
    return inside


def heights(px, py):
    px, py = np.asarray(px, float), np.asarray(py, float)
    h = np.zeros(px.shape)
    done = np.zeros(px.shape, bool)
    for _, ring, pl, holes in ZONES:
        (bx0, by0), (bx1, by1) = ring.min(0), ring.max(0)
        idx = np.nonzero(~done & (px >= bx0) & (px <= bx1) & (py >= by0) & (py <= by1))[0]
        if not len(idx):
            continue
        ins = _pip(px[idx], py[idx], ring)
        for hr in holes:
            ins &= ~_pip(px[idx], py[idx], hr)
        sel = idx[ins]
        h[sel] = pl[0] + pl[1] * px[sel] + pl[2] * py[sel]
        done[sel] = True
    if SOFT:                  # banks beside the wall-less ramp sides (the nearest edge wins)
        best = np.full(px.shape, np.inf)
        bank = h.copy()
        for ax, ay, ux, uy, L, nx, ny, pl in SOFT:
            t = (px - ax) * ux + (py - ay) * uy
            d = (px - ax) * nx + (py - ay) * ny
            m = (t >= -1e-3) & (t <= L + 1e-3) & (d >= -1e-3) & (d < SOFT_W) & (d < best)
            if not m.any():
                continue
            s = np.clip(d[m] / SOFT_W, 0.0, 1.0)
            ramp = pl[0] + pl[1] * px[m] + pl[2] * py[m]
            bank[m] = ramp + (h[m] - ramp) * s
            best[m] = d[m]
        h = bank
    return h


def height(x, y):
    return float(heights(np.array([x]), np.array([y]))[0])


def _seg_hits_box(s, x0, y0, x1, y1):
    ax, ay, bx, by = s
    if max(ax, bx) < x0 or min(ax, bx) > x1 or max(ay, by) < y0 or min(ay, by) > y1:
        return False
    # does the box straddle the segment's line?
    nx, ny = by - ay, -(bx - ax)
    d = [(cx - ax) * nx + (cy - ay) * ny for cx, cy in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return min(d) <= 0 <= max(d)


def _cut(bm, segs, cliffs, sides=False):
    """sides: the upright faces too (kerbs: uncut, a kerb's side ran straight on where its top bends down a bank, and a black gap
    stood open between them)"""
    for ax, ay, bx, by in segs:
        L = math.hypot(bx - ax, by - ay)
        nx, ny = (by - ay) / L, -(bx - ax) / L
        sx0, sx1, sy0, sy1 = min(ax, bx) - 0.05, max(ax, bx) + 0.05, min(ay, by) - 0.05, max(ay, by) + 0.05
        faces = []
        for f in bm.faces:
            if abs(f.normal.z) < 0.5 and not sides:
                continue
            xs = [v.co.x for v in f.verts]
            ys = [v.co.y for v in f.verts]
            if max(xs) < sx0 or min(xs) > sx1 or max(ys) < sy0 or min(ys) > sy1:
                continue
            d = [(v.co.x - ax) * nx + (v.co.y - ay) * ny for v in f.verts]
            if min(d) < -1e-4 and max(d) > 1e-4:
                faces.append(f)
        if faces:
            edges = list({e for f in faces for e in f.edges})
            verts = list({v for f in faces for v in f.verts})
            bmesh.ops.bisect_plane(bm, geom=faces + edges + verts, plane_co=(ax, ay, 0.0), plane_no=(nx, ny, 0.0),
                                   dist=1e-5)
    # tear the ground apart along the retaining walls. The walls come in <= 2 m pieces (layout_plaza judges
    # the neighbour every 2 m); join collinear touching pieces first, or a long ground edge lying on the
    # line is in no single piece and stays joined (owner: a sheet rising south of the volleyball courts)
    lines = []
    for c in cliffs:
        a, b = list(c['a']), list(c['b'])
        if lines:
            pa, pb = lines[-1]
            ux, uy = pb[0] - pa[0], pb[1] - pa[1]
            if (abs(pb[0] - a[0]) < 1e-3 and abs(pb[1] - a[1]) < 1e-3 and
                    abs(ux * (b[1] - a[1]) - uy * (b[0] - a[0])) < 1e-3 * math.hypot(ux, uy) * math.hypot(b[0] - a[0], b[1] - a[1]) + 1e-9):
                lines[-1] = (pa, b)
                continue
        lines.append((a, b))
    for (ax, ay), (bx, by) in lines:
        L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L
        on = []
        for e in bm.edges:
            ok = True
            for v in e.verts:
                t = (v.co.x - ax) * ux + (v.co.y - ay) * uy
                d = (v.co.x - ax) * uy - (v.co.y - ay) * ux
                if abs(d) > 2e-4 or t < -2e-3 or t > L + 2e-3:
                    ok = False
                    break
            if ok and e.link_faces:
                on.append(e)
        if on:
            bmesh.ops.split_edges(bm, edges=on)


def _drop_slivers(bm, cliffs):
    """Remove flat ground faces that lie along a wall line with no width. Two outlines that share an edge
    leave such faces between them; flat they are invisible, but their corners then take the heights of
    both sides (or of neither) and stand up as a thin sheet above the wall (owner 2026-12-12: a pale
    sliver along the 玄风桥路 ramp wall). Only faces whose every corner is on one wall line go."""
    joined = []                       # the <= 2 m wall pieces joined into straight runs, as in _cut
    for c in cliffs:
        a, b = list(c['a']), list(c['b'])
        if joined:
            pa, pb = joined[-1]
            ux, uy = pb[0] - pa[0], pb[1] - pa[1]
            if (abs(pb[0] - a[0]) < 1e-3 and abs(pb[1] - a[1]) < 1e-3 and
                    abs(ux * (b[1] - a[1]) - uy * (b[0] - a[0])) < 1e-3 * math.hypot(ux, uy) * math.hypot(b[0] - a[0], b[1] - a[1]) + 1e-9):
                joined[-1] = (pa, b)
                continue
        joined.append((a, b))
    lines = []
    for (ax, ay), (bx, by) in joined:
        L = math.hypot(bx - ax, by - ay)
        if L > 1e-9:
            lines.append((ax, ay, (bx - ax) / L, (by - ay) / L, L))
    dead = []
    for f in bm.faces:
        zs = [v.co.z for v in f.verts]
        if max(zs) - min(zs) > 0.01:
            continue
        for ax, ay, ux, uy, L in lines:
            if all(abs((v.co.x - ax) * uy - (v.co.y - ay) * ux) < 3e-3 and
                   -0.01 < (v.co.x - ax) * ux + (v.co.y - ay) * uy < L + 0.01 for v in f.verts):
                dead.append(f)
                break
    if dead:
        bmesh.ops.delete(bm, geom=dead, context='FACES')
    return len(dead)


def _probe_points(bm, cliffs):
    """Vertex positions to look the height up at; vertices on a wall line look a little into their faces."""
    bm.verts.ensure_lookup_table()
    co = np.array([v.co[:] for v in bm.verts]) if len(bm.verts) else np.zeros((0, 3))
    px, py = co[:, 0].copy(), co[:, 1].copy()
    near = np.zeros(len(co), bool)
    for c in cliffs:
        (ax, ay), (bx, by) = c['a'], c['b']
        L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L
        t = (px - ax) * ux + (py - ay) * uy
        d = (px - ax) * uy - (py - ay) * ux
        near |= (np.abs(d) < 3e-3) & (t > -0.01) & (t < L + 0.01)
    for i in np.nonzero(near)[0]:
        v = bm.verts[int(i)]
        fs = [f for f in v.link_faces if abs(f.normal.z) >= 0.5]       # ground faces: look into them
        if not fs:
            # fences, posts, walls standing on a wall line: they belong to the TOP of the wall (a fence on
            # the edge of a drop must not be stretched down to the low side)
            for c in cliffs:
                (ax, ay), (bx, by) = c['a'], c['b']
                L = math.hypot(bx - ax, by - ay)
                ux, uy = (bx - ax) / L, (by - ay) / L
                t = (v.co.x - ax) * ux + (v.co.y - ay) * uy
                d = (v.co.x - ax) * uy - (v.co.y - ay) * ux
                if abs(d) < 3e-3 and -0.01 < t < L + 0.01:
                    px[i] -= c['n'][0] * 0.05
                    py[i] -= c['n'][1] * 0.05
                    break
            continue
        cx = sum(f.calc_center_median().x for f in fs) / len(fs) - v.co.x
        cy = sum(f.calc_center_median().y for f in fs) / len(fs) - v.co.y
        m = math.hypot(cx, cy)
        if m > 1e-6:
            px[i] += cx / m * 0.02
            py[i] += cy / m * 0.02
    return co, px, py


def _bbox(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts)


def _island_probes(me, px, py):
    """Probe points made consistent per connected piece, so a piece is never stretched or twisted: a
    long piece (rail, wall run) samples on its own centre line (all vertices of one cross-section get the
    same height); a short one (bar, post, ball) moves as one at its centre. Without this, a rail along a
    platform edge took the high level on one face and the low one on the other (owner: rails too wide)."""
    n = len(me.vertices)
    par = np.arange(n)

    def find(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    ev = np.empty(len(me.edges) * 2, dtype=np.int64)
    me.edges.foreach_get('vertices', ev)
    for a, b in ev.reshape(-1, 2):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    root = np.array([find(i) for i in range(n)])
    qx, qy = px.copy(), py.copy()
    for r in np.unique(root):
        idx = np.nonzero(root == r)[0]
        P = np.stack([px[idx], py[idx]], 1)
        c = P.mean(0)
        if len(idx) < 3:
            continue
        d = P - c
        w, v = np.linalg.eigh(d.T @ d)
        ax = v[:, 1]
        t = d @ ax
        if t.max() - t.min() > 0.6 and (w[1] > 25 * max(w[0], 1e-12)):   # long and thin: its centre line
            qx[idx], qy[idx] = c[0] + t * ax[0], c[1] + t * ax[1]
        else:                                                              # short: rigid
            qx[idx], qy[idx] = c[0], c[1]
    return qx, qy


def apply(objects):
    moved = cut = slivers = 0
    for o in objects:
        if o.type == 'EMPTY':
            if o.instance_type == 'COLLECTION':
                o.location.z += height(o.location.x, o.location.y)
            continue
        if o.type not in ('MESH', 'FONT', 'CURVE'):
            continue
        if o.type != 'MESH':                          # text/curves: bounds (and matrix_world) are not valid
            h = height(o.location.x, o.location.y)    # before the depsgraph runs; they have no parents
            if abs(h) > 1e-6:
                o.location.z += h
                moved += 1
            continue
        if 'stand_at' in o:                           # built on known ground (court_edges.south_fence): rigid
            o.location.z += height(*o['stand_at'])
            moved += 1
            continue
        x0, y0, x1, y1 = _bbox(o)
        segs = [s for s in SEGS if _seg_hits_box(s, x0, y0, x1, y1)]
        zmin = min((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        if zmin > 0.5:                                 # up in the air (roofs, canopies, copings): rigid
            segs = []
        if not segs:
            h = height((x0 + x1) / 2, (y0 + y1) / 2)
            if abs(h) > 1e-6:
                o.location.z += h
                moved += 1
            continue
        if o.matrix_world != Matrix.Identity(4):
            o.data.transform(o.matrix_world)
            o.matrix_world = Matrix.Identity(4)
        cl = [c for c in CLIFFS if _seg_hits_box((*c['a'], *c['b']), x0, y0, x1, y1)]
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bm.normal_update()
        _cut(bm, segs, cl, o.name.startswith('plaza_lawn'))
        area = sum(f.calc_area() for f in bm.faces) or 1.0
        flat = sum(f.calc_area() for f in bm.faces if abs(f.normal.z) >= 0.5) / area
        if flat > 0.6:                                 # ground only (never fences, nets, posts)
            slivers += _drop_slivers(bm, cl)
        co, px, py = _probe_points(bm, cl)
        bm.to_mesh(o.data)
        bm.free()
        if len(co):
            if flat > 0.6:                             # ground-like: every vertex takes the level under it
                co[:, 2] += heights(px, py)
            else:                                      # fences, nets, posts: the highest ground nearby, so
                px, py = _island_probes(o.data, px, py)   # (one height per cross-section: no stretched rails)
                hs = [heights(px + dx, py + dy)        # they stay on top of a wall instead of hanging down it
                      for dx, dy in ((0, 0), (0.35, 0), (-0.35, 0), (0, 0.35), (0, -0.35))]
                co[:, 2] += np.max(hs, axis=0)
            o.data.vertices.foreach_set('co', co.ravel())
            o.data.update()
        cut += 1
    print(f'[terrain] {moved} objects moved, {cut} cut/displaced per vertex, {slivers} zero-width faces on wall lines removed')


def open_under_roads():
    """Beside a wall-less ramp side the ground is a curved bank; paving and asphalt are triangulated differently there, and the paving showed
    through the asphalt (up to 13 cm). It is cut small in the bank and taken away wherever the road covers it."""
    from mathutils.bvhtree import BVHTree
    o, road = bpy.data.objects.get('campus_ground'), bpy.data.objects.get('plaza_roads')
    if not (SOFT and o and road):
        return
    M = road.matrix_world
    tree = BVHTree.FromPolygons([M @ v.co for v in road.data.vertices], [tuple(p.vertices) for p in road.data.polygons])
    Mo, up = o.matrix_world, Vector((0, 0, 1))

    def bank(p):
        for ax, ay, ux, uy, L, nx, ny, _ in SOFT:
            t, d = (p.x - ax) * ux + (p.y - ay) * uy, (p.x - ax) * nx + (p.y - ay) * ny
            if -0.3 < t < L + 0.3 and -0.3 < d < SOFT_W + 0.3:
                return True
        return False

    def covered(p):
        h = tree.ray_cast(Vector((p.x, p.y, p.z + 0.6)), -up, 1.2)
        return h[0] is not None
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for ax, ay, ux, uy, L, nx, ny, _ in SOFT:                          # a fence of cuts round the bank, then a grid in it
        n, a = Vector((nx, ny, 0)), Vector((ax, ay, 0))
        u = Vector((ux, uy, 0))
        cuts = [(a + n * d, n) for d in np.arange(0.0, SOFT_W + 0.26, 0.25)] + [(a + u * t, u) for t in np.arange(0.0, L + 0.01, 0.5)]
        for co, no in cuts:
            fs = [f for f in bm.faces if abs(f.normal.z) > 0.5 and _near_bank(f, Mo, (ax, ay, ux, uy, L, nx, ny))]
            ge = list({e for f in fs for e in f.edges} | {v for f in fs for v in f.verts}) + fs
            bmesh.ops.bisect_plane(bm, geom=ge, plane_co=Mo.inverted() @ co, plane_no=no, dist=1e-4)
    gone = [f for f in bm.faces if abs(f.normal.z) > 0.5 and bank(Mo @ f.calc_center_median())
            and covered(Mo @ f.calc_center_median()) and all(covered((Mo @ v.co).lerp(Mo @ f.calc_center_median(), 0.05)) for v in f.verts)]
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    for v in bm.verts:                                                # pieces across the road's edge: their covered corners go below it
        p = Mo @ v.co
        if v.link_faces and bank(p):
            h = tree.ray_cast(Vector((p.x, p.y, p.z + 0.6)), -up, 1.2)
            if h[0] is not None and p.z > h[0].z - 0.015 and all(abs(f.normal.z) > 0.5 for f in v.link_faces):
                v.co.z -= p.z - h[0].z + 0.015
    bm.to_mesh(o.data)
    bm.free()
    print(f'[terrain] bank: {len(gone)} pieces of paving under the asphalt taken away')


def _near_bank(f, M, s):
    ax, ay, ux, uy, L, nx, ny = s
    P = [M @ v.co for v in f.verts]
    t, d = [(p.x - ax) * ux + (p.y - ay) * uy for p in P], [(p.x - ax) * nx + (p.y - ay) * ny for p in P]
    return max(t) > 0 and min(t) < L and max(d) > 0 and min(d) < SOFT_W


def walls(C, boundary, fence_lines):
    """Retaining walls along every height jump; a railing where it drops more than 1 m (inside the campus,
    not where the sports-ground fence already stands)."""
    stone = mat('retaining_wall', (0.30, 0.29, 0.27), rough=0.85, var=0.5, var_scale=1.2, dark=0.8,
                bump=0.08, bump_scale=40)
    conc = mat('platform_concrete', (0.36, 0.355, 0.34), rough=0.9, var=0.4, var_scale=0.8, dark=0.85)
    steel = mat('rail_steel', (0.55, 0.56, 0.57), rough=0.35, metal=0.8)
    w = MB('terrain_walls', [stone, conc], C)
    r = MB('terrain_rails', steel, C)
    bnd = np.array(boundary, float)
    fences = [(Vector(a), Vector(b)) for a, b in fence_lines]
    # one wall per straight run: join the <= 2 m pieces back while the neighbours and the side stay the same
    # (both sides are planes, so the ends carry the heights). As 2 m boxes the walls baked into a patchwork
    # of tiny atlas islands with odd tints (owner: the concrete walls and steps looked strange)
    runs = []
    for c in CLIFFS:
        if runs:
            p = runs[-1]
            ux, uy = p['b'][0] - p['a'][0], p['b'][1] - p['a'][1]
            vx, vy = c['b'][0] - c['a'][0], c['b'][1] - c['a'][1]
            if (abs(p['b'][0] - c['a'][0]) < 1e-3 and abs(p['b'][1] - c['a'][1]) < 1e-3 and p['zones'] == c['zones']
                    and abs(p['n'][0] - c['n'][0]) < 1e-3 and abs(p['n'][1] - c['n'][1]) < 1e-3
                    and abs(ux * vy - uy * vx) < 1e-3 * math.hypot(ux, uy) * math.hypot(vx, vy)):
                runs[-1] = dict(p, b=c['b'], top=[p['top'][0], c['top'][1]], bot=[p['bot'][0], c['bot'][1]])
                continue
        runs.append(dict(c))
    for c in runs:
        a, b, n = Vector(c['a']), Vector(c['b']), Vector(c['n'])
        drop = max(c['top'][0] - c['bot'][0], c['top'][1] - c['bot'][1])
        small = drop < 0.4
        th = 0.25 if small else 0.32
        cap = 0.03 if small else 0.14
        m = 1 if small else 0
        za_t, zb_t = c['top'][0] + cap, c['top'][1] + cap
        za_b, zb_b = c['bot'][0] - 0.3, c['bot'][1] - 0.3
        a2, b2 = a + n * th, b + n * th
        V = [Vector((a.x, a.y, za_b)), Vector((b.x, b.y, zb_b)), Vector((b2.x, b2.y, zb_b)), Vector((a2.x, a2.y, za_b)),
             Vector((a.x, a.y, za_t)), Vector((b.x, b.y, zb_t)), Vector((b2.x, b2.y, zb_t)), Vector((a2.x, a2.y, za_t))]
        for q in ((4, 5, 6, 7), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2), (0, 1, 5, 4)):
            vs = [V[i] for i in q]
            ctr = sum(vs, Vector()) / 4
            nn = (vs[1] - vs[0]).cross(vs[2] - vs[0])
            mid = sum(V, Vector()) / 8
            if nn.dot(ctr - mid) < 0:
                vs.reverse()
            f = w.bm.faces.new([w.bm.verts.new(v) for v in vs])
            f.material_index = m
        # railing
        mid = (a + b) / 2 - n * 0.3
        inside = bool(_pip(np.array([mid.x]), np.array([mid.y]), bnd)[0])
        near_fence = False
        for fa, fb in fences:
            u = fb - fa
            for q in (a, b, (a + b) / 2):
                t = max(0.0, min(1.0, (q - fa).dot(u) / u.length_squared))
                near_fence |= (fa + u * t - q).length < 1.5
        if RAILINGS and drop > 1.0 and inside and not near_fence:
            L = (b - a).length
            k = max(1, round(L / 2.0))
            for i in range(k + 1):
                q = a + (b - a) * (i / k) + n * (th * 0.5)
                z = za_t + (zb_t - za_t) * (i / k)
                r.cyl((q.x, q.y, z), (q.x, q.y, z + 1.05), 0.022, seg=6)
            for dz in (0.5, 1.05):
                p0, p1 = a + n * (th * 0.5), b + n * (th * 0.5)
                r.cyl((p0.x, p0.y, za_t + dz), (p1.x, p1.y, zb_t + dz), 0.022 if dz < 1 else 0.028, seg=6)
    w.finish(recalc=False)
    r.finish(recalc=False)
