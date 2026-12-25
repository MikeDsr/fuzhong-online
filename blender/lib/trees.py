"""Procedural trees for the campus: branch skeleton (tapered cylinders) + alpha leaf cards.

Species (what grows on the campus photos):
  broad   国槐 / 白蜡 style: short trunk, 3-5 limbs, wide rounded crown (pinnate leaf atlas)
  ginkgo  银杏: upright, narrower crown, yellow-green fan leaves
  cedar   雪松 (Cedrus deodara): straight trunk to the top, whorls of near-horizontal branches,
          tiers of drooping needle foliage, conical outline
  shrub   rounded clipped shrub (privet / boxwood), small leaves
  bamboo  竹 clump (boiler-house lane): thin green culms, sprays of narrow leaves in the upper half
  cherry  樱花 in bloom (east end of the 教学楼, owner photos 2026-12-20): lime-washed trunk splitting low into
          a few rising limbs, a wide domed crown of pink flower clusters

Leaf cards carry
  * UVs into one quarter of a 2x2 cluster atlas (blender/campus/tex/leaf_*.png),
  * per-vertex colour 'Col' = ambient occlusion (darker inside and low in the crown),
  * custom normals bent outward from the crown centre, so a crown shades like a soft volume
    instead of a pile of flat cards.
A variant is one mesh object with two materials (bark, leaves) in its own collection; the campus
places it with collection instances, and export_variants() writes one .glb per variant for the web.
"""
import os
import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campus', 'tex')

SPECIES = {
    'broad': dict(leaf='leaf_pinnate', height=(9.0, 12.5), trunk=(2.3, 3.2), crown=(3.6, 4.8), cards=950,
                  card=(1.1, 1.5), limbs=(3, 5), r0=(0.16, 0.24), tint=(1.0, 1.0, 1.0)),
    'ginkgo': dict(leaf='leaf_fan', height=(9.0, 12.0), trunk=(2.0, 2.8), crown=(2.4, 3.2), cards=700,
                   card=(0.9, 1.2), limbs=(4, 6), r0=(0.13, 0.18), tint=(1.0, 1.0, 1.0)),
    'cedar': dict(leaf='leaf_needle', height=(11.0, 16.0), crown=(3.2, 4.4), card=(1.0, 1.4),
                  r0=(0.2, 0.3)),
    'bamboo': dict(leaf='leaf_bamboo', height=(5.0, 7.0), culms=(14, 22), card=(0.7, 1.0)),
    'cherry': dict(leaf='leaf_blossom', height=(7.6, 8.4), trunk=(2.0, 2.3), crown=(3.8, 4.4), cards=2600,
                   card=(0.5, 0.78), limbs=(3, 4), r0=(0.14, 0.17), tint=(1.0, 1.0, 1.0), ao0=0.62),
    # 五城路 (owner 2026-12-23, refs/wucheng_road/east_part_*.jpg): big old 国槐 forking low into long limbs (huai()), and
    # the small round trees along the buildings, green and purple-red (strp, strpr)
    'strp': dict(leaf='leaf_huai', height=(5.8, 6.6), trunk=(1.65, 1.85), crown=(1.9, 2.2), cards=560,
                 card=(0.62, 0.9), limbs=(4, 5), r0=(0.075, 0.095), tint=(1.0, 1.0, 1.0), ao0=0.5),
    'strpr': dict(leaf='leaf_purple', height=(5.2, 5.6), trunk=(1.65, 1.8), crown=(1.8, 2.0), cards=560,
                  card=(0.6, 0.85), limbs=(4, 5), r0=(0.075, 0.09), tint=(1.0, 1.0, 1.0), ao0=0.5),
    'shrub': dict(leaf='leaf_small', height=(1.1, 1.6), crown=(0.6, 0.9), cards=170, card=(0.45, 0.6)),
}


def _mat_bark():
    m = bpy.data.materials.get('tree_bark')
    if m:
        return m
    m = bpy.data.materials.new('tree_bark')
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.085, 0.07, 0.055, 1)
    b.inputs['Roughness'].default_value = 0.9
    return m


def _mat_whitewash():
    """Lime wash on the lower trunk (campus street trees, refs/wucheng_road/road_east.jpg)."""
    m = bpy.data.materials.get('tree_whitewash')
    if m:
        return m
    m = bpy.data.materials.new('tree_whitewash')
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.78, 0.78, 0.76, 1)
    b.inputs['Roughness'].default_value = 0.95
    return m


def _mat_leaf(leaf):
    name = f'tree_{leaf}'
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.abspath(os.path.join(TEX, f'{leaf}.png')), check_existing=True)
    im.image.alpha_mode = 'STRAIGHT'
    ca = nt.nodes.new('ShaderNodeVertexColor')
    ca.layer_name = 'Col'
    mul = nt.nodes.new('ShaderNodeMix')
    mul.data_type = 'RGBA'
    mul.blend_type = 'MULTIPLY'
    mul.inputs['Factor'].default_value = 1.0
    nt.links.new(im.outputs['Color'], mul.inputs['A'])
    nt.links.new(ca.outputs['Color'], mul.inputs['B'])
    nt.links.new(mul.outputs['Result'], b.inputs['Base Color'])
    nt.links.new(im.outputs['Alpha'], b.inputs['Alpha'])
    b.inputs['Roughness'].default_value = 0.85
    if 'Specular IOR Level' in b.inputs:
        b.inputs['Specular IOR Level'].default_value = 0.25    # leaves are matte; less sky sheen
    m['leaf'] = True
    return m


class Tree:
    def __init__(self, name):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new('UVMap')
        self.col = self.bm.loops.layers.color.new('Col')
        self.normals = {}           # face index -> normal used for every corner (leaf cards)

    def limb(self, p0, p1, r0, r1, seg=6, mat=0):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-4:
            return
        q = d.to_track_quat('Z', 'Y')
        M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=False, segments=seg, radius1=r0, radius2=r1,
                                    depth=d.length, matrix=M)
        fs = set()
        for v in res['verts']:
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = mat
            f.smooth = True
            for lp in f.loops:
                lp[self.col] = (0.8, 0.8, 0.8, 1)

    def card(self, c, n, up, size, quad, ao, nrm):
        """Square leaf card centred at c, facing n, rotated so 'up' is the card's v axis."""
        n = n.normalized()
        u = up.cross(n)
        if u.length < 1e-4:
            u = Vector((1, 0, 0)).cross(n)
        u.normalize()
        v = n.cross(u)
        h = size / 2
        pts = [c - u * h - v * h, c + u * h - v * h, c + u * h + v * h, c - u * h + v * h]
        f = self.bm.faces.new([self.bm.verts.new(p) for p in pts])
        f.material_index = 1
        qx, qy = (quad % 2) * 0.5, (quad // 2) * 0.5
        uvs = [(qx, qy), (qx + 0.5, qy), (qx + 0.5, qy + 0.5), (qx, qy + 0.5)]
        for lp, t in zip(f.loops, uvs):
            lp[self.uv].uv = t
            lp[self.col] = (ao, ao, ao, 1)
        self.normals[f] = nrm.normalized()

    def finish(self, name, mats, coll):
        bm = self.bm
        per_face = [self.normals.get(f) for f in bm.faces]
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in mats:
            me.materials.append(m)
        custom = []
        for poly, nf in zip(me.polygons, per_face):
            custom += [nf] * len(poly.loop_indices)
        me.update()
        # bark corners keep their smooth normals; leaf corners get the bent normal
        base = [Vector(ln.vector) for ln in me.corner_normals] if hasattr(me, 'corner_normals') else \
            [Vector(lp.normal) for lp in me.loops]
        me.normals_split_custom_set([tuple(c if c is not None else b) for c, b in zip(custom, base)])
        ca = me.color_attributes.get('Col')
        if ca is not None:                       # the glTF exporter writes the ACTIVE colour attribute
            me.color_attributes.active_color = ca
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def _rng_unit(r):
    while True:
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        if 0.05 < v.length <= 1:
            return v


def broadleaf(name, species, seed, coll, white=False):
    S = SPECIES[species]
    r = random.Random(seed)
    t = Tree(name)
    H = r.uniform(*S['height'])
    th = r.uniform(*S['trunk'])
    R = r.uniform(*S['crown'])
    ch = H - th
    C = Vector((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), th + ch * 0.52))
    rz = ch * 0.52
    r0 = r.uniform(*S['r0'])
    lean = Vector((r.uniform(-0.25, 0.25), r.uniform(-0.25, 0.25), 0))
    top = Vector((0, 0, th)) + lean
    if white:                                  # lime-washed to 1.2 m
        mid = Vector((0, 0, 1.2)) + lean * (1.2 / th)
        rm = r0 * (1.15 - 0.3 * 1.4 / (th + 0.2))
        t.limb((0, 0, -0.2), mid, r0 * 1.17, rm + 0.01, seg=10, mat=2)
        t.limb(mid, top, rm, r0 * 0.85, seg=10)
    else:
        t.limb((0, 0, -0.2), top, r0 * 1.15, r0 * 0.85, seg=10)
    tips = []

    def grow(p, d, L, rad, depth):
        q = p + d * L
        t.limb(p, q, rad, rad * 0.62, seg=7 if depth < 2 else 5)
        if depth >= 3 or rad < 0.02:
            tips.append(q)
            return
        for k in range(r.randint(2, 3)):
            a = r.uniform(0.35, 0.75)
            side = _rng_unit(r)
            nd = (d + side * math.tan(a)).normalized()
            if nd.z < -0.1:
                nd.z = -nd.z * 0.3
                nd.normalize()
            # keep children inside the crown envelope
            rel = q + nd * L * 0.65 - C
            if (rel.x / R) ** 2 + (rel.y / R) ** 2 + (rel.z / rz) ** 2 > 1.0:
                nd = (nd - rel.normalized() * 0.5).normalized()
            grow(q, nd, L * r.uniform(0.6, 0.72), rad * 0.62, depth + 1)
        tips.append(q)

    n = r.randint(*S['limbs'])
    for i in range(n):
        az = 2 * math.pi * (i + r.uniform(-0.25, 0.25)) / n
        el = math.radians(r.uniform(38, 62) if species in ('broad', 'cherry') else r.uniform(55, 72))
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        grow(top, d, ch * r.uniform(0.32, 0.42), r0 * 0.7, 1)
    t.limb(top, top + Vector((0, 0, ch * 0.45)), r0 * 0.6, r0 * 0.25, seg=6)
    # leaf cards: mostly near the crown surface, clustered around branch tips
    zmin, zmax = C.z - rz, C.z + rz
    for i in range(S['cards']):
        if tips and r.random() < 0.45:
            p = r.choice(tips) + _rng_unit(r) * 0.9
        else:
            v = _rng_unit(r).normalized() * (r.random() ** 0.35)
            p = C + Vector((v.x * R, v.y * R, v.z * rz))
        rel = p - C
        e = math.sqrt((rel.x / R) ** 2 + (rel.y / R) ** 2 + (rel.z / rz) ** 2)
        if e > 1.08 or p.z < th + 0.3:
            continue
        out = Vector((rel.x / R ** 2, rel.y / R ** 2, rel.z / rz ** 2)).normalized()
        nrm = (out * 0.75 + _rng_unit(r) * 0.6)
        a0 = S.get('ao0', 0.38)
        ao = a0 + (1 - a0) * min(1.0, e) ** 1.6
        ao *= 0.78 + 0.22 * (p.z - zmin) / (zmax - zmin)
        t.card(p, nrm, Vector((0, 0, 1)) + _rng_unit(r) * 0.8, r.uniform(*S['card']), r.randrange(4), ao,
               out * 0.85 + Vector((0, 0, 0.25)))
    mats = [_mat_bark(), _mat_leaf(S['leaf'])] + ([_mat_whitewash()] if white else [])
    return t.finish(name, mats, coll)


def huai(name, seed, coll, open_side=0.45):
    """A big old street 国槐 (refs/wucheng_road/east_part_summer.jpg, road_east.jpg): a short thick lime-washed trunk that
    forks below head height into three to five long dark limbs; they lean out, then rise in slow curves to 10-12 m and keep
    their bare lower halves; the light, airy foliage hangs round the many thin branches above. The crown leans to +y
    (open_side), which the placing turns towards the road: the limbs arch over it."""
    r = random.Random(seed)
    t = Tree(name)
    th = r.uniform(1.75, 2.25)
    r0 = r.uniform(0.215, 0.25)
    lean = Vector((r.uniform(-0.1, 0.1), r.uniform(0.0, 0.18), 0))
    mid = Vector((0, 0, 1.2)) + lean * 0.45
    t.limb((0, 0, -0.2), (0, 0, 0.22), r0 * 1.42, r0 * 1.16, seg=12, mat=2)          # root flare
    t.limb((0, 0, 0.22), mid, r0 * 1.16, r0 * 1.03, seg=12, mat=2)
    top = Vector((0, 0, th)) + lean
    t.limb(mid, top, r0 * 1.03, r0 * 1.12, seg=12)
    res = bmesh.ops.create_uvsphere(t.bm, u_segments=12, v_segments=6, radius=1.0,       # the crotch: a knob closes the trunk
                                    matrix=Matrix.Translation(top) @ Matrix.Diagonal((r0 * 1.12, r0 * 1.12, r0 * 0.8, 1)))
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[t.col] = (0.8, 0.8, 0.8, 1)
    tips = []                                       # (point, weight)

    def branch(p, d, L, rad, depth, up):
        """A curved branch in short pieces; side shoots leave its outer part."""
        n = max(3, int(L / (0.95 if depth == 0 else 0.7)))
        step = L / n
        side = r.uniform(0, 2 * math.pi)
        for i in range(n):
            s = (i + 1) / n
            d = (d + Vector((0, 0, up * (1.2 - s))) + _rng_unit(r) * (0.10 if depth == 0 else 0.2)).normalized()
            q = p + d * step
            r1 = rad * (1 - 0.72 * s) + 0.006
            ra = rad * (1 - 0.72 * i / n) + 0.006
            # (the pieces run a little into each other: no gaps on the outside of the bends)
            t.limb(p - d * ra * 0.30, q + d * r1 * 0.30, ra, r1, seg=9 if depth == 0 else (5 if depth == 1 else 4))
            p = q
            if depth == 0 and p.z > 4.2 or depth == 1 and s > 0.3:
                for _ in range(r.randint(1, 2) if depth == 0 else 1):
                    side += r.uniform(1.7, 2.9)
                    e = d.orthogonal().normalized()
                    e = (e * math.cos(side) + d.cross(e) * math.sin(side)).normalized()
                    nd = (d * r.uniform(0.7, 1.2) + e * r.uniform(0.7, 1.1)).normalized()
                    if nd.z < -0.15:
                        nd.z *= -0.4
                        nd.normalize()
                    if depth < 2:
                        branch(p, nd, L * (r.uniform(0.28, 0.40) if depth == 0 else r.uniform(0.4, 0.55)) * (1.15 - 0.4 * s),
                               r1 * 0.55, depth + 1, 0.06 if depth == 0 else -0.05)
            if depth >= 1:
                tips.append((p.copy(), 0.55 + 0.45 * s))
        tips.append((p.copy(), 1.0))

    n = r.randint(4, 5)
    az0 = math.pi / 2 + r.uniform(-0.5, 0.5)        # the first limb goes to the open side
    for i in range(n):
        az = az0 + 2 * math.pi * i / n + r.uniform(-0.3, 0.3)
        out = max(0.0, math.sin(az))
        el = math.radians(r.uniform(56, 66) - 14 * out * open_side * 2)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        branch(top - Vector((0, 0, 0.12)), d, r.uniform(8.0, 9.6), r0 * r.uniform(0.62, 0.78), 0, 0.055)
    # foliage: cards round the thin branches, thicker towards their ends; a few sprouts low on the limbs
    zs = [p.z for p, _ in tips]
    C = Vector((sum(p.x for p, _ in tips) / len(tips), sum(p.y for p, _ in tips) / len(tips), sum(zs) / len(zs)))
    R = max((p - C).length for p, _ in tips)
    zmin, zmax = min(zs), max(zs)
    cards = 1550
    while cards > 0:
        p, w = r.choice(tips)
        if r.random() > w:
            continue
        cards -= 1
        p = p + _rng_unit(r) * 0.62 - Vector((0, 0, 0.12))
        rel = p - C
        e = min(1.0, rel.length / R)
        out = (rel.normalized() + Vector((0, 0, 0.25))).normalized()
        ao = (0.56 + 0.44 * e ** 1.3) * (0.8 + 0.2 * (p.z - zmin) / (zmax - zmin))
        t.card(p, out * 0.6 + _rng_unit(r) * 0.8, Vector((0, 0, 1)) + _rng_unit(r) * 0.9, r.uniform(0.58, 0.92),
               r.randrange(4), min(1.0, ao), out * 0.8 + Vector((0, 0, 0.35)))
    return t.finish(name, [_mat_bark(), _mat_leaf('leaf_huai'), _mat_whitewash()], coll)


def cherry(name, seed, coll, young=False):
    """樱花 in full bloom (owner photos 2026-12-20, east end of the 教学楼): a short lime-washed trunk that splits
    at about 1.5 m into four to six crooked limbs rising in a wide V; along every limb side branches grow out,
    and along those twigs, down to finger-thin ones; together they fill a broad dome about 8 m high and 9 m
    across. The flowers sit in small dense sprays along all the thin wood, so the crown is a soft pink mass with
    dark branches showing through it. young: the thin tree beside it (one stem, a few limbs, a narrow open crown).
    Branches are polylines of short crooked pieces; side shoots come off along them (not only at the ends),
    longer near the base of a branch; everything is steered back inside the dome."""
    S = SPECIES['cherry']
    r = random.Random(seed)
    t = Tree(name)
    k = 0.55 if young else 1.0
    th = (1.7 if young else r.uniform(1.35, 1.6))
    r0 = 0.05 if young else r.uniform(0.15, 0.17)
    # the dome the crown fills: centre, half width, half height
    Cz, Rh, Rv = th + 3.4 * k, 5.0 * k, 3.5 * k
    C = Vector((0, 0, Cz))
    lean = Vector((r.uniform(-0.12, 0.12), r.uniform(-0.12, 0.12), 0))
    top = Vector((0, 0, th)) + lean
    mid = Vector((0, 0, 1.15)) + lean * (1.15 / th)
    t.limb((0, 0, -0.2), mid, r0 * 1.18, r0 * 1.05, seg=12, mat=2)            # lime wash (photos)
    t.limb(mid, top, r0 * 1.05, r0 * 0.95, seg=12)
    twigs = []                                    # (p, q, depth) of the thin wood that carries flowers

    def inside(p):
        rel = p - C
        return (rel.x / Rh) ** 2 + (rel.y / Rh) ** 2 + (rel.z / Rv) ** 2

    def branch(p, d, L, rad, depth):
        seg = 0.32 * k if depth <= 2 else 0.22 * k
        n = max(2, int(L / seg))
        q = p
        dd = d.normalized()
        pts = [p]
        for i in range(n):
            # crooked: a random turn each piece; the thick wood rises, the thin wood spreads and droops a little;
            # steered back when it leaves the dome
            dd = dd + _rng_unit(r) * (0.3 if depth >= 2 else 0.26)
            if depth <= 1:
                dd += Vector((0, 0, 0.035))
            else:
                h = Vector((dd.x, dd.y, 0))
                if h.length > 1e-3:
                    dd += h.normalized() * 0.05 - Vector((0, 0, 0.025 * (depth - 1)))
            e = inside(q)
            if e > 0.8:
                dd -= (q - C).normalized() * (0.6 * (e - 0.8) + 0.1)
            if dd.z < -0.45:
                dd.z = -0.45
            dd.normalize()
            q2 = q + dd * (L / n)
            f = i / n
            ra, rb = rad * (1 - 0.55 * f), rad * (1 - 0.55 * (i + 1) / n)
            if depth <= 3 or ra > 0.007:            # (the finest twigs are inside the flowers: not built)
                t.limb(q, q2, max(ra, 0.004), max(rb, 0.0035),
                       seg=8 if depth == 0 else 6 if depth == 1 else 4 if depth == 2 else 3)
            if depth >= 2:
                twigs.append((q, q2, depth))
            pts.append(q2)
            q = q2
        if depth >= (4 if young else 5) or rad < 0.005:
            return
        # side shoots along the branch, alternating, longer near its base
        m = max(1, int(L / ((0.45 if depth <= 1 else 0.3) * k)))
        for j in range(m):
            f = (j + r.uniform(0.3, 0.9)) / (m + 0.5)
            if depth <= 1 and f < 0.35:              # the limbs are bare low down (photos)
                continue
            i = min(len(pts) - 2, int(f * (len(pts) - 1)))
            a, b = pts[i], pts[i + 1]
            base = a + (b - a) * r.random()
            bd = (b - a).normalized()
            side = bd.cross(Vector((0, 0, 1)))
            if side.length < 1e-3:
                side = Vector((1, 0, 0))
            side = (Matrix.Rotation(r.uniform(0, 2 * math.pi), 3, bd) @ side.normalized())
            ang = r.uniform(0.6, 1.1)
            nd = (bd * math.cos(ang) + side * math.sin(ang)).normalized()
            if nd.z < 0 and depth <= 1:
                nd.z = abs(nd.z) * 0.5
            Ls = L * (1.0 - 0.6 * f) * r.uniform(0.45, 0.65)
            if Ls < 0.12 * k:
                continue
            branch(base, nd, Ls, rad * (1 - 0.55 * f) * 0.6, depth + 1)
        # the end goes on as a fork
        if depth <= 3:
            for _ in range(2):
                nd = (dd + _rng_unit(r) * 0.6).normalized()
                branch(q, nd, L * r.uniform(0.35, 0.5), rad * 0.45 * 0.7, depth + 1)

    n = 3 if young else r.randint(5, 6)
    for i in range(n):
        az = 2 * math.pi * (i + r.uniform(-0.25, 0.25)) / n
        el = math.radians(r.uniform(34, 48) if i % 2 else r.uniform(48, 62))
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        base = top - Vector((0, 0, r.uniform(0.0, 0.3)))
        branch(base, d, r.uniform(4.6, 5.4) * k, r0 * 0.42, 1)
    # flowers: small cards in sprays all along the thin wood (finer and denser on the outer twigs)
    for p, q, depth in twigs:
        L = (q - p).length
        nc = max(1, int(L / ((0.055 if depth >= 4 else 0.08) * k) * (0.7 if young else 1.0)))
        for i in range(nc):
            c = p + (q - p) * r.random() + _rng_unit(r) * 0.12 * k
            if c.z < th + 0.2:
                continue
            rel = c - C
            e = math.sqrt(inside(c))
            out = Vector((rel.x / Rh ** 2, rel.y / Rh ** 2, rel.z / Rv ** 2)).normalized()
            nrm = (out * 0.55 + _rng_unit(r) * 0.8)
            ao = 0.9 + 0.1 * min(1.0, e)
            t.card(c, nrm, Vector((0, 0, 1)) + _rng_unit(r) * 0.9, r.uniform(0.19, 0.3) * (0.9 if young else 1.0),
                   r.randrange(4), ao, out * 0.8 + Vector((0, 0, 0.3)))
    return t.finish(name, [_mat_bark_cherry(), _mat_leaf(S['leaf']), _mat_whitewash()], coll)


def _mat_bark_cherry():
    """Cherry bark: grey-brown, lighter than the other trees' (photos)."""
    m = bpy.data.materials.get('tree_bark_cherry')
    if m:
        return m
    m = bpy.data.materials.new('tree_bark_cherry')
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.15, 0.115, 0.10, 1)
    b.inputs['Roughness'].default_value = 0.85
    return m


def cedar(name, seed, coll):
    S = SPECIES['cedar']
    r = random.Random(seed)
    t = Tree(name)
    H = r.uniform(*S['height'])
    Rb = r.uniform(*S['crown'])
    z0 = r.uniform(1.4, 2.4)                   # lowest whorl (lower branches pruned on campus)
    r0 = r.uniform(*S['r0'])
    t.limb((0, 0, -0.2), (0, 0, H * 0.75), r0, r0 * 0.35, seg=10)
    t.limb((0, 0, H * 0.75), (0.3, 0, H), r0 * 0.35, 0.02, seg=6)    # leader, nodding (deodar)
    z = z0
    while z < H - 0.6:
        f = (z - z0) / (H - z0)
        L = Rb * (1 - f) ** 0.95 + 0.35
        nb = r.randint(4, 6)
        a0 = r.uniform(0, 2 * math.pi)
        for k in range(nb):
            az = a0 + 2 * math.pi * k / nb + r.uniform(-0.3, 0.3)
            dr = Vector((math.cos(az), math.sin(az), 0))
            droop = math.radians(r.uniform(5, 25)) * (1 - f * 0.5)
            p0 = Vector((0, 0, z))
            mid = p0 + dr * L * 0.55 + Vector((0, 0, -math.sin(droop) * L * 0.3))
            end = p0 + dr * L + Vector((0, 0, -math.sin(droop) * L * 0.45 + 0.15 * L * f))
            rad = max(0.02, r0 * 0.45 * (1 - f) + 0.02)
            t.limb(p0, mid, rad, rad * 0.6, seg=5)
            t.limb(mid, end, rad * 0.6, rad * 0.25, seg=4)
            # foliage tier along the outer 2/3 of the branch: near-horizontal cards, drooping tips
            m = max(2, int(L * 3.2))
            for i in range(m):
                s = r.uniform(0.3, 1.0)
                p = p0 + (end - p0) * s + Vector((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(-0.1, 0.25)))
                tilt = _rng_unit(r) * 0.35
                nrm = Vector((0, 0, 1)) + dr * (0.25 + 0.6 * s * s) + tilt
                e = s
                ao = (0.40 + 0.60 * e ** 1.2) * (0.72 + 0.28 * f)
                t.card(p, nrm, dr, r.uniform(*S['card']) * (0.8 + 0.4 * (1 - f)), r.randrange(4), ao,
                       Vector((0, 0, 0.7)) + dr * 0.7)
        z += r.uniform(0.42, 0.6)
    for i in range(12):                        # top tuft
        p = Vector((r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), H - 0.8 + r.uniform(0, 0.9)))
        t.card(p, _rng_unit(r), Vector((0, 0, 1)), 0.8, r.randrange(4), 0.95, Vector((0, 0, 1)))
    return t.finish(name, [_mat_bark(), _mat_leaf(S['leaf'])], coll)


def shrub(name, seed, coll):
    S = SPECIES['shrub']
    r = random.Random(seed)
    t = Tree(name)
    R = r.uniform(*S['crown'])
    hz = r.uniform(*S['height']) - R
    C = Vector((0, 0, hz))
    for k in range(4):
        d = Vector((r.uniform(-0.4, 0.4), r.uniform(-0.4, 0.4), 1)).normalized()
        t.limb((0, 0, 0), C + d * R * 0.4, 0.03, 0.015, seg=4)
    for i in range(S['cards']):
        v = _rng_unit(r).normalized()
        if v.z < -0.5:
            v.z = -v.z * 0.5
        p = C + Vector((v.x * R, v.y * R, v.z * R * 0.85)) * r.uniform(0.75, 1.0)
        if p.z < 0.05:
            continue
        ao = (0.55 + 0.45 * max(0.0, v.z * 0.5 + 0.5))
        t.card(p, v + _rng_unit(r) * 0.4, Vector((0, 0, 1)), r.uniform(*S['card']), r.randrange(4), ao, v)
    return t.finish(name, [_mat_bark(), _mat_leaf(S['leaf'])], coll)


def _mat_hedgecore():
    """Dark inside of a clipped hedge, seen between the leaf cards (and the collider in the web)."""
    m = bpy.data.materials.get('tree_hedgecore')
    if m:
        return m
    m = bpy.data.materials.new('tree_hedgecore')
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.02, 0.045, 0.013, 1)
    b.inputs['Roughness'].default_value = 0.95
    return m


def _ccw(ring):
    a = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]))
    return ring if a > 0 else ring[::-1]


def _pip(x, y, ring):
    ins = False
    n = len(ring)
    for i in range(n):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            ins = not ins
    return ins


def hedge(name, ring, H, seed, coll, leaf='leaf_box', zfun=None, density=110.0, shoots=0.025):
    """A clipped hedge over one polygon (outer ring, campus coords): an opaque dark core (the polygon
    extruded to just under the clipped faces) dressed with small-leaf cards on the top and every side,
    the top edges rounded off, a few unclipped shoots sticking up. Built in local coords around the
    ring's centroid; zfun(x, y) = ground height, baked into the vertices relative to the centroid so a
    hedge on a slope follows it. Returns (object, (cx, cy))."""
    r = random.Random(seed)
    ring = _ccw([tuple(p) for p in ring])
    if ring[0] == ring[-1]:
        ring = ring[:-1]
    n = len(ring)
    cx = sum(p[0] for p in ring) / n
    cy = sum(p[1] for p in ring) / n
    zf = zfun or (lambda x, y: 0.0)
    z0 = zf(cx, cy)
    L = lambda x, y, z: Vector((x - cx, y - cy, z + zf(x, y) - z0))
    t = Tree(name)
    # core: walls + top (polyfill handles the concave rings)
    hc = H - 0.07
    bot = [t.bm.verts.new(L(x, y, -0.05)) for x, y in ring]
    top = [t.bm.verts.new(L(x, y, hc)) for x, y in ring]
    for i in range(n):
        j = (i + 1) % n
        f = t.bm.faces.new([bot[i], bot[j], top[j], top[i]])
        f.material_index = 0
    # triangulate the top in plan (x, y): the ring's vertices follow the terrain, and a non-planar ngon
    # made Blender fill a hedge around the pond as a sheet across the water (owner: 绿幕)
    from mathutils.geometry import tessellate_polygon
    for tri in tessellate_polygon([[Vector((x, y, 0.0)) for x, y in ring]]):
        f = t.bm.faces.new([top[i] for i in tri])
        f.material_index = 0
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    for f in t.bm.faces:
        for lp in f.loops:
            lp[t.col] = (1, 1, 1, 1)
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    seg = []                                        # (a, b, length, outward normal)
    per = 0.0
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        d = Vector((bx - ax, by - ay, 0))
        if d.length < 1e-4:
            continue
        seg.append((Vector((ax, ay, 0)), d, d.length, Vector((d.y, -d.x, 0)).normalized()))
        per += d.length

    def edge_dist(x, y):
        best = 9.0
        for a, d, l, nn in seg:
            q = Vector((x, y, 0)) - a
            u = max(0.0, min(1.0, q.dot(d) / (l * l)))
            best = min(best, (q - d * u).length)
        return best
    area = 0.0
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        area += ax * by - bx * ay
    area = abs(area) / 2
    up = Vector((0, 0, 1))
    # top: cards over the clipped surface; near the edge they roll over (rounded clipped edge)
    k, want = 0, int(area * density)
    while k < want:
        x, y = r.uniform(x0, x1), r.uniform(y0, y1)
        if not _pip(x, y, ring):
            continue
        k += 1
        e = edge_dist(x, y)
        nrm = up.copy()
        z = H + r.uniform(-0.07, 0.015)
        if e < 0.14:                                # roll toward the nearest side
            best = min(seg, key=lambda s: (Vector((x, y, 0)) - s[0] - s[1] * max(0.0, min(1.0, (Vector((x, y, 0)) - s[0]).dot(s[1]) / (s[2] ** 2)))).length)
            w = 1 - e / 0.14
            nrm = (up * (1 - 0.7 * w) + best[3] * w).normalized()
            z -= 0.06 * w
        if r.random() < shoots:                      # an unclipped shoot
            z += r.uniform(0.05, 0.16)
        t.card(L(x, y, z), nrm + _rng_unit(r) * 0.6, _rng_unit(r), r.uniform(0.17, 0.27), r.randrange(4),
               r.uniform(0.85, 1.0), nrm)
    # sides: cards stacked over every face of the ring, a bit outside the core
    for a, d, l, nn in seg:
        m = int(l * H * density + r.random())
        for _ in range(m):
            u = r.random()
            z = r.uniform(0.04, H - 0.05)
            p = a + d * u + nn * r.uniform(-0.01, 0.06)
            ao = 0.42 + 0.55 * (z / H) ** 0.8
            t.card(L(p.x, p.y, z), nn + _rng_unit(r) * 0.7, _rng_unit(r), r.uniform(0.17, 0.27), r.randrange(4), ao,
                   nn + up * 0.15)
    ob = t.finish(name, [_mat_hedgecore(), _mat_leaf(leaf)], coll)
    return ob, (cx, cy)


def topiary(name, R, H, seed, coll, leaf='leaf_box', density=110.0):
    """A clipped round shrub (owner photos of the teaching building's rear steps): an opaque dark core
    (a slightly squashed ball, also the collider in the web) dressed with small-leaf cards on its surface.
    R = radius across, H = height. Local coords, base at z = 0."""
    r = random.Random(seed)
    t = Tree(name)
    zc = H / 2
    sx, sz = R - 0.07, H / 2 - 0.07
    res = bmesh.ops.create_uvsphere(t.bm, u_segments=16, v_segments=10, radius=1.0,
                                    matrix=Matrix.Translation((0, 0, zc)) @ Matrix.Diagonal((sx, sx, sz, 1)))
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            lp[t.col] = (1, 1, 1, 1)
    area = 4 * math.pi * (((R * R) ** 1.6 + 2 * (R * H / 2) ** 1.6) / 3) ** (1 / 1.6)   # ellipsoid (Thomsen)
    for _ in range(int(area * density)):
        v = _rng_unit(r).normalized()
        if v.z < -0.75:                          # nothing on the underside that sits on the ground
            continue
        nrm = Vector((v.x / R, v.y / R, v.z / (H / 2))).normalized()
        p = Vector((v.x * R, v.y * R, zc + v.z * H / 2)) * 1.0 + nrm * r.uniform(-0.05, 0.015)
        if r.random() < 0.025:                   # an unclipped shoot
            p += nrm * r.uniform(0.05, 0.16)
        ao = 0.42 + 0.55 * max(0.0, (v.z + 1) / 2) ** 0.8
        t.card(p, nrm + _rng_unit(r) * 0.6, _rng_unit(r), r.uniform(0.17, 0.27), r.randrange(4), ao, nrm)
    ob = t.finish(name, [_mat_hedgecore(), _mat_leaf(leaf)], coll)
    return ob


def _mat_culm():
    m = bpy.data.materials.get('tree_bamboo_culm')
    if m:
        return m
    m = bpy.data.materials.new('tree_bamboo_culm')
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.11, 0.16, 0.045, 1)
    b.inputs['Roughness'].default_value = 0.5
    return m


def bamboo(name, seed, coll):
    S = SPECIES['bamboo']
    r = random.Random(seed)
    t = Tree(name)
    H0 = r.uniform(*S['height'])
    for i in range(r.randint(*S['culms'])):
        a = r.uniform(0, 2 * math.pi)
        rr = 0.45 * math.sqrt(r.random())
        b = Vector((rr * math.cos(a), rr * math.sin(a), 0.0))
        H = H0 * r.uniform(0.7, 1.05)
        lean = Vector((math.cos(a), math.sin(a), 0)) * r.uniform(0.04, 0.16) + Vector((r.uniform(-0.05, 0.05),) * 2 + (0,))
        rad = r.uniform(0.014, 0.026)
        n = 6
        pts = [b + Vector((0, 0, -0.1))]
        for k in range(1, n + 1):
            s = k / n
            pts.append(b + lean * H * s * s * 1.4 + Vector((0, 0, H * s - 0.1)))
        for k in range(n):
            t.limb(pts[k], pts[k + 1], rad * (1 - 0.6 * k / n), rad * (1 - 0.6 * (k + 1) / n), seg=5, mat=2)
        # sprays along the top half, drooping outward
        for j in range(int(H * 4.5)):
            s = r.uniform(0.45, 1.0)
            f = s * n
            k = min(n - 1, int(f))
            p = pts[k].lerp(pts[k + 1], f - k)
            out = (lean.normalized() if lean.length > 1e-3 else Vector((1, 0, 0)))
            side = _rng_unit(r)
            side.z = 0
            d = (out * 0.6 + side).normalized()
            c = p + d * r.uniform(0.2, 0.5) + Vector((0, 0, -0.15))
            nrm = d.cross(Vector((0, 0, 1))) + _rng_unit(r) * 0.4
            ao = 0.45 + 0.55 * s
            t.card(c, nrm, Vector((0, 0, 1)) + d * 0.4, r.uniform(*S['card']), r.randrange(4), ao,
                   d * 0.8 + Vector((0, 0, 0.3)))
    return t.finish(name, [_mat_bark(), _mat_leaf(S['leaf']), _mat_culm()], coll)


VARIANTS = {   # variant name: (builder, species, seed)
    'broad_0': ('broad', 11), 'broad_1': ('broad', 12), 'broad_2': ('broad', 13),
    'ginkgo_0': ('ginkgo', 21),
    'cedar_0': ('cedar', 31), 'cedar_1': ('cedar', 32),
    'shrub_0': ('shrub', 41), 'shrub_1': ('shrub', 42),
    'bamboo_0': ('bamboo', 51), 'bamboo_1': ('bamboo', 52),
    'broadw_0': ('broadw', 14), 'broadw_1': ('broadw', 15),     # street trees with lime-washed trunks
    'cherry_0': ('cherry', 61), 'cherry_1': ('cherryy', 62),    # 樱花: big, young (owner photos)
    'huai_0': ('huai', 71), 'huai_1': ('huai', 72), 'huai_2': ('huai', 73),     # 五城路 (owner photos)
    'strp_0': ('strp', 81), 'strp_1': ('strp', 82), 'strpr_0': ('strpr', 83),
}


def make_variants():
    """One collection per variant (not linked to the scene). Returns {variant: collection}."""
    out = {}
    for vname, (sp, seed) in VARIANTS.items():
        coll = bpy.data.collections.new(f'tree_{vname}')
        if sp == 'cedar':
            cedar(f'tree_{vname}', seed, coll)
        elif sp == 'shrub':
            shrub(f'tree_{vname}', seed, coll)
        elif sp == 'bamboo':
            bamboo(f'tree_{vname}', seed, coll)
        elif sp == 'broadw':
            broadleaf(f'tree_{vname}', 'broad', seed, coll, white=True)
        elif sp == 'huai':
            huai(f'tree_{vname}', seed, coll)
        elif sp in ('strp', 'strpr'):
            broadleaf(f'tree_{vname}', sp, seed, coll, white=True)
        elif sp in ('cherry', 'cherryy'):
            cherry(f'tree_{vname}', seed, coll, young=(sp == 'cherryy'))
        else:
            broadleaf(f'tree_{vname}', sp, seed, coll)
        out[vname] = coll
    return out


def place(variants, placements, coll):
    """placements: [(variant, x, y, yaw, scale)] in Blender/campus coordinates."""
    for i, (v, x, y, yaw, s) in enumerate(placements):
        e = bpy.data.objects.new(f'treeinst_{i}', None)
        e.instance_type = 'COLLECTION'
        e.instance_collection = variants[v]
        e.location = (x, y, 0.0)
        e.rotation_euler = (0, 0, yaw)
        e.scale = (s, s, s)
        coll.objects.link(e)


def export_variants(variants, outdir):
    """Write <outdir>/<variant>.glb for the web (InstancedMesh source geometry)."""
    os.makedirs(outdir, exist_ok=True)
    sc = bpy.context.scene
    for v, coll in variants.items():
        sc.collection.children.link(coll)
        bpy.ops.object.select_all(action='DESELECT')
        for o in coll.objects:
            o.select_set(True)
        bpy.context.view_layer.objects.active = coll.objects[0]
        bpy.ops.export_scene.gltf(filepath=os.path.join(outdir, f'{v}.glb'), export_format='GLB',
                                  use_selection=True, export_apply=True, export_image_format='WEBP',
                                  export_image_quality=90, export_vertex_color='ACTIVE',
                                  export_all_vertex_colors=False, export_cameras=False, export_lights=False,
                                  export_draco_mesh_compression_enable=True,
                                  export_draco_mesh_compression_level=6)
        sc.collection.children.unlink(coll)
