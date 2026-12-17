"""Find faces that lie in the same plane, facing the same way, and overlap. They flicker in the web
(z-fighting: the depth test cannot decide which one is in front). Blender renders them fine, so they slip
through every preview. separate() moves the smaller face of each pair (usually the detail laid on a bigger
surface: a trim, a cheek, a pier) out along its normal by a few millimetres; a face that is wholly covered
by a bigger face of the same material (the ends of nested step boxes, a box inside a wall) is simply
removed. Called at the end of build_campus.py, after the terrain move.

Pure Python + numpy: Blender's own Python has no shapely."""
import math
from collections import defaultdict

import bmesh
import bpy
import numpy as np


def _clip(poly, a, b):
    """Part of convex polygon poly on the left of the line a->b (Sutherland-Hodgman)."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        sq = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _area(poly):
    return 0.5 * sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))


def _ccw(t):
    return t if _area(t) >= 0 else t[::-1]


def _overlap(ta, tb):
    """Overlap area of two sets of triangles (each set: one face, its triangles do not overlap)."""
    s = 0.0
    for a in ta:
        ax0, ax1 = min(p[0] for p in a), max(p[0] for p in a)
        ay0, ay1 = min(p[1] for p in a), max(p[1] for p in a)
        for b in tb:
            if max(p[0] for p in b) <= ax0 or min(p[0] for p in b) >= ax1 or \
               max(p[1] for p in b) <= ay0 or min(p[1] for p in b) >= ay1:
                continue
            poly = list(a)
            for i in range(3):
                poly = _clip(poly, b[i], b[(i + 1) % 3])
                if len(poly) < 3:
                    break
            if len(poly) >= 3:
                s += abs(_area(poly))
    return s


def _faces(ob):
    """World-space data of an object's faces: normals, plane offsets, areas, triangles."""
    me = ob.data
    me.calc_loop_triangles()
    M = np.array(ob.matrix_world)
    nv = len(me.vertices)
    co = np.empty(nv * 3)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    npoly = len(me.polygons)
    nrm = np.empty(npoly * 3)
    me.polygons.foreach_get('normal', nrm)
    R = np.linalg.inv(M[:3, :3]).T                  # normals transform by the inverse transpose
    nrm = nrm.reshape(-1, 3) @ R.T
    ln = np.linalg.norm(nrm, axis=1)
    ok = ln > 1e-9
    nrm[ok] /= ln[ok, None]
    tri = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tri)
    tri = tri.reshape(-1, 3)
    tp = np.empty(len(me.loop_triangles), dtype=np.int64)
    me.loop_triangles.foreach_get('polygon_index', tp)
    return co, nrm, ok, tri, tp


def find(objs, min_area=0.004, tol=0.0015):
    """Pairs of coplanar, same-facing, overlapping faces: [(area, (ob, poly), (ob, poly))]."""
    buckets = defaultdict(list)
    data = {}
    for ob in objs:
        if ob.type != 'MESH' or not len(ob.data.polygons):
            continue
        co, nrm, ok, tri, tp = _faces(ob)
        tris = defaultdict(list)
        for t, p in zip(tri, tp):
            tris[int(p)].append(t)
        data[ob.name] = (co, tris)
        first = {p: ts[0][0] for p, ts in tris.items()}
        for p, v0 in first.items():
            if not ok[p] or nrm[p][2] < -0.7:          # (faces looking down: bottoms on the ground)
                continue
            n = nrm[p]
            d = float(n @ co[v0])
            key = (round(n[0], 2), round(n[1], 2), round(n[2], 2))
            buckets[(key, math.floor(d / tol))].append((ob, p, n, d))
    hits = []
    seen = set()
    for (key, k), fs in list(buckets.items()):
        more = buckets.get((key, k + 1), [])       # a plane on a bucket border
        cand = fs + [f for f in more if abs(f[3] - fs[0][3]) < tol]
        if len(cand) < 2:
            continue
        n = np.array(cand[0][2])
        a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
        e1 = np.cross(n, a)
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(n, e1)
        flat = []
        for ob, p, _, d in cand:
            co, tris = data[ob.name]
            ts = [_ccw([(float(co[i] @ e1), float(co[i] @ e2)) for i in t]) for t in tris[p]]
            xs = [q[0] for t in ts for q in t]
            ys = [q[1] for t in ts for q in t]
            flat.append((ob, p, d, ts, (min(xs), min(ys), max(xs), max(ys)), sum(abs(_area(t)) for t in ts)))
        flat.sort(key=lambda f: f[4][0])
        for i in range(len(flat)):
            oa, pa, da, ta, ba, aa = flat[i]
            for j in range(i + 1, len(flat)):
                ob_, pb, db, tb, bb, ab = flat[j]
                if bb[0] >= ba[2]:
                    break
                if abs(da - db) > tol or bb[1] >= ba[3] or bb[3] <= ba[1]:
                    continue
                key2 = tuple(sorted(((oa.name, pa), (ob_.name, pb))))
                if key2 in seen:
                    continue
                seen.add(key2)
                ar = _overlap(ta, tb)
                if ar > min_area:
                    small, big = ((oa, pa, aa), (ob_, pb, ab)) if aa <= ab else ((ob_, pb, ab), (oa, pa, aa))
                    hits.append((ar, small, big))
    return hits


def separate(objs, gap=0.003, rounds=4, log=True):
    """Move the smaller face of every flickering pair out by `gap` along its normal (its vertices, so a
    box simply grows a little: no cracks). Stacks of three or more faces (the ends of nested step boxes)
    take several rounds: each round moves the smaller face of every pair still overlapping."""
    total = 0
    for r in range(rounds):
        n = _separate_once(objs, gap, log and r == 0)
        total += n
        if log:
            print(f'[zfight] round {r + 1}: {n} pairs')
        if not n:
            break
    return total


def _mat(ob, p):
    ms = ob.data.materials
    i = ob.data.polygons[p].material_index
    return ms[i].name if ms and i < len(ms) and ms[i] else ''


def _separate_once(objs, gap, log):
    hits = find(objs)
    move = defaultdict(lambda: defaultdict(dict))  # object -> vertex -> {rounded normal: normal}
    drop = defaultdict(set)                         # object -> faces wholly covered by the same material
    for ar, (ob, p, a_small), (ob2, p2, _) in hits:
        if ar >= 0.98 * a_small and _mat(ob, p) == _mat(ob2, p2):
            drop[ob.name].add(p)
    moved, refs = set(), set()                      # a face is moved or held still in a round, not both,
    for ar, (ob, p, _), (ob2, p2, _) in sorted(hits, key=lambda h: -h[0]):   # so each pair really parts
        if p in drop[ob.name]:
            continue
        if (ob.name, p) in refs or (ob2.name, p2) in moved:
            continue
        moved.add((ob.name, p))
        refs.add((ob2.name, p2))
        poly = ob.data.polygons[p]
        M3 = np.array(ob.matrix_world)[:3, :3]
        n = np.linalg.inv(M3).T @ np.array(poly.normal)
        n /= np.linalg.norm(n)
        for v in poly.vertices:                      # each direction once per vertex (no double moves)
            move[ob.name][v][tuple(np.round(n, 2))] = n
    for name, vs in move.items():
        ob = bpy.data.objects[name]
        Minv = np.linalg.inv(np.array(ob.matrix_world)[:3, :3])
        for v, ns in vs.items():
            off = sum(ns.values()) * gap
            co = ob.data.vertices[v].co
            ob.data.vertices[v].co = co + type(co)(Minv @ off)
        ob.data.update()
    for name, ps in drop.items():
        if not ps:
            continue
        me = bpy.data.objects[name].data
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in ps], context='FACES_ONLY')
        bm.to_mesh(me)
        bm.free()
        me.update()
    if log:
        print(f'[zfight] {len(hits)} overlapping coplanar pairs: {sum(len(v) for v in drop.values())} covered '
              f'faces removed, {sum(len(v) for v in move.values())} vertices moved out by {gap * 1000:.0f} mm')
        for ar, (oa, pa, _), (ob_, pb, _) in sorted(hits, key=lambda h: -h[0])[:12]:
            c = oa.matrix_world @ oa.data.polygons[pa].center
            print(f'  {ar:7.3f} m2  {oa.name}[{pa}] over {ob_.name}[{pb}]  at ({c.x:.1f}, {c.y:.1f}, {c.z:.1f})')
    return len(hits)
