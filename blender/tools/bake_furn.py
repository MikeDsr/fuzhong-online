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
