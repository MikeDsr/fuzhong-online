"""Furniture for the interior bakes (bake_export.py --only dorm_in): what is flat and large goes into a texture atlas, the rest
(tubes, cloth, small things) keeps one baked colour per vertex. Sampled at its corners only, a flat face took the dark of
whatever touches a corner, and the triangles showed (owner: nothing may look like folded paper)."""
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

FLAT = 0.015            # m2: a connected piece with a flat (not smooth-shaded) face this large is a panel
STEP = 0.18             # m: vertex-baked edges are split to this


def split_panels(o, src):
    """Moves o's panel pieces into a new object with the custom prop src = src; returns it (or None)."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    seen, pick = set(), []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        seen.add(f0)
        st, comp = [f0], []
        while st:
            f = st.pop()
            comp.append(f)
            for v in f.verts:
                for g in v.link_faces:
                    if g not in seen:
                        seen.add(g)
                        st.append(g)
        if any(not f.smooth and f.calc_area() > FLAT for f in comp):
            pick += comp
    if not pick:
        bm.free()
        return None
    ids = {f.index for f in pick}
    a, b = bm, bm.copy()
    b.faces.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.index not in ids], context='FACES')
    n = o.copy()
    n.data = o.data.copy()
    b.to_mesh(n.data)
    for c in o.users_collection:
        c.objects.link(n)
    n.name, n['src'], n['src_coll'] = src, src, o['src_coll']
    bmesh.ops.delete(a, geom=pick, context='FACES')
    a.to_mesh(o.data)
    a.free()
    b.free()
    return n


def split_edges(objs, step=STEP):
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for _ in range(6):
            long = [e for e in bm.edges if e.calc_length() > step]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
        bm.to_mesh(o.data)
        bm.free()


def tree(objs):
    """Search tree of the objects' faces (world space), for buried()."""
    V, F = [], []
    for o in objs:
        k = len(V)
        V += [o.matrix_world @ v.co for v in o.data.vertices]
        F += [[k + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(V, F)


DIRS = [Vector(d).normalized() for d in ((1, 0.31, 0.17), (-1, 0.23, -0.29), (0.19, 1, 0.37), (-0.27, -1, 0.13), (0.33, -0.21, 1))]


def buried(o, t):
    """The vertices of o that sit inside another piece (most rays from them meet a back face first)."""
    out, rot = set(), o.matrix_world.to_3x3()          # (the south rooms' objects are turned by 180 degrees)
    for v in o.data.vertices:
        p = o.matrix_world @ v.co + (rot @ v.normal) * 0.0008
        n = 0
        for d in DIRS:
            h = t.ray_cast(p, d, 0.6)
            n += h[0] is not None and h[1].dot(d) > 0
        if n >= 3:
            out.add(v.index)
    return out


def fill(o, bad, layer='bake'):
    """The baked colours at the buried vertices, from their neighbours in the light (rounds of averaging outwards)."""
    me, a = o.data, o.data.color_attributes[layer]
    acc = [[0.0, 0.0, 0.0, 0] for _ in me.vertices]
    for l in me.loops:
        c, s = a.data[l.index].color, acc[l.vertex_index]
        s[0] += c[0]; s[1] += c[1]; s[2] += c[2]; s[3] += 1
    col = {i: [s[k] / s[3] for k in range(3)] for i, s in enumerate(acc) if s[3] and i not in bad}
    nb = {i: [] for i in bad}
    for e in me.edges:
        i, j = e.vertices
        if i in nb:
            nb[i].append(j)
        if j in nb:
            nb[j].append(i)
    left = set(bad)
    while left:
        new = {}
        for i in left:
            q = [col[j] for j in nb[i] if j in col]
            if q:
                new[i] = [sum(c[k] for c in q) / len(q) for k in range(3)]
        if not new:
            break
        col.update(new)
        left -= new.keys()
    for l in me.loops:
        if l.vertex_index in bad and l.vertex_index in col:
            a.data[l.index].color = (*col[l.vertex_index], 1.0)
    return len(left)


def smooth(o, name='bake', rounds=2):
    """Baked corner colours: every corner is sampled for itself, so the cells of one flat face came out in slightly different tones (a
    chequered table top). Corners at one point of one plane get their mean, then each point leans towards its neighbours along the edges."""
    import numpy as np
    me = o.data
    n = len(me.loops)
    if not n:
        return
    a = me.color_attributes[name]
    col = np.empty(n * 4, 'f4'); a.data.foreach_get('color', col); col = col.reshape(-1, 4)
    vi = np.empty(n, 'i4'); me.loops.foreach_get('vertex_index', vi)
    co = np.empty(len(me.vertices) * 3, 'f4'); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    m = len(me.polygons)
    st, ct = np.empty(m, 'i4'), np.empty(m, 'i4')
    me.polygons.foreach_get('loop_start', st); me.polygons.foreach_get('loop_total', ct)
    nor = np.empty(m * 3, 'f4'); me.polygons.foreach_get('normal', nor); nor = nor.reshape(-1, 3)
    order = np.argsort(st); st, ct, nor = st[order], ct[order], nor[order]
    key = np.concatenate([np.round(co[vi] * 1000), np.round(np.repeat(nor, ct, 0) * 20)], 1).astype('i4')
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.ravel()
    k = inv.max() + 1
    num = np.bincount(inv, minlength=k)
    val = np.stack([np.bincount(inv, col[:, c], k) / num for c in range(3)], 1)
    nxt = np.arange(n) + 1
    nxt[st + ct - 1] = st
    p, q = inv, inv[nxt]
    deg = np.bincount(p, minlength=k) + np.bincount(q, minlength=k)
    for _ in range(rounds):
        near = np.stack([(np.bincount(p, val[q, c], k) + np.bincount(q, val[p, c], k)) / np.maximum(deg, 1) for c in range(3)], 1)
        val = val * .5 + near * .5
    col[:, :3] = val[inv]
    a.data.foreach_set('color', col.ravel())


def stitch(o, d=.0005):
    """Joins the pieces of flat walls, floors and ceilings: corners in one place, and corners that lie on a neighbour's edge. Else every
    piece is an island of its own in the bake and its rim shows (streaks along the triangles of a round ceiling, seams beside doors)."""
    from mathutils.kdtree import KDTree
    bm = bmesh.new()
    bm.from_mesh(o.data)

    def weld():
        seen, twin = {}, set()                     # two faces back to back on the same corners must stay two
        for f in bm.faces:
            k = tuple(sorted((round(v.co.x, 3), round(v.co.y, 3), round(v.co.z, 3)) for v in f.verts))
            if k in seen:
                twin.update(f.verts)
                twin.update(seen[k].verts)
            seen[k] = f
        bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v not in twin], dist=d)
    n0 = len(bm.verts)
    weld()
    bm.verts.ensure_lookup_table()
    t = KDTree(len(bm.verts))
    for i, v in enumerate(bm.verts):
        t.insert(v.co, i)
    t.balance()
    cuts = 0
    pts = [v.co.copy() for v in bm.verts]
    for e in [e for e in bm.edges if e.is_boundary and e.calc_length() > .01]:
        a, b = e.verts
        A, B = a.co.copy(), b.co.copy()
        u = B - A
        L = u.length
        on = []
        for p, i, _ in t.find_range((A + B) / 2, L / 2):
            s = (pts[i] - A).dot(u) / L
            if .002 < s < L - .002 and (pts[i] - A - u * (s / L)).length < d:
                on.append(s)
        last, s0 = a, 0.0
        for s in sorted(set(round(s, 4) for s in on)):
            if s - s0 < .002:
                continue
            e, v = bmesh.utils.edge_split(e, last, (s - s0) / (L - s0))
            e = next(g for g in v.link_edges if b in g.verts)
            last, s0 = v, s
            cuts += 1
    weld()
    print('[stitch]', o.name, n0, '->', len(bm.verts), 'corners,', cuts, 'edges cut', flush=True)
    bm.to_mesh(o.data)
    bm.free()
