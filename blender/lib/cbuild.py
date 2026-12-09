"""Shared procedural-building helpers for the campus project (Blender 5.x, run headless).

Units are meters. Axes: +X = right, +Y = depth (into campus), +Z = up.
A building's front faces -Y.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix


# ---------------------------------------------------------------- scene utils
def clear_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights,
                 bpy.data.cameras, bpy.data.textures, bpy.data.worlds):
        for d in list(coll):
            coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)


def collection(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def frange(a, b, step):
    out, x = [], a
    while x <= b + 1e-9:
        out.append(x)
        x += step
    return out


def centered(half, sp):
    """Evenly spaced positions in [-half, half] centred on 0."""
    n = int(2 * half / sp) + 1
    s = -(n - 1) * sp / 2
    return [s + i * sp for i in range(n)]


# ---------------------------------------------------------------- materials
def _tree(m):
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
    if out is None:
        out = nt.nodes.new('ShaderNodeOutputMaterial')
    if bsdf is None:
        bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(bsdf.outputs[0], out.inputs[0])
    return nt, bsdf


def mat(name, color, rough=0.5, metal=0.0, var=0.0, var_scale=3.0, dark=0.75,
        rough_var=0.0, bump=0.0, bump_scale=40.0, coat=0.0, spec=None, emit=0.0, emit_color=None,
        transmission=0.0):
    """Principled material with optional noise colour/roughness variation and bump."""
    m = bpy.data.materials.new(name)
    nt, b = _tree(m)
    N, L = nt.nodes, nt.links
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if coat:
        b.inputs['Coat Weight'].default_value = coat
    if spec is not None:
        b.inputs['Specular IOR Level'].default_value = spec
    if emit:
        b.inputs['Emission Color'].default_value = (*(emit_color or color), 1)
        b.inputs['Emission Strength'].default_value = emit
    if transmission:
        b.inputs['Transmission Weight'].default_value = transmission
    m.diffuse_color = (*color, 1)
    tc = N.new('ShaderNodeTexCoord') if (var or rough_var or bump) else None
    if var or rough_var:
        nz = N.new('ShaderNodeTexNoise')
        nz.inputs['Scale'].default_value = var_scale
        nz.inputs['Detail'].default_value = 6
        L.new(tc.outputs['Object'], nz.inputs['Vector'])
        if var:
            mr = N.new('ShaderNodeMapRange')
            mr.inputs['From Min'].default_value = 0.3
            mr.inputs['From Max'].default_value = 0.7
            L.new(nz.outputs['Fac'], mr.inputs['Value'])
            mul = N.new('ShaderNodeMath')
            mul.operation = 'MULTIPLY'
            mul.inputs[1].default_value = var
            L.new(mr.outputs['Result'], mul.inputs[0])
            mix = N.new('ShaderNodeMixRGB')
            mix.inputs['Color1'].default_value = (*color, 1)
            mix.inputs['Color2'].default_value = (*[min(1.0, c * dark) for c in color], 1)
            L.new(mul.outputs[0], mix.inputs['Fac'])
            L.new(mix.outputs['Color'], b.inputs['Base Color'])
        if rough_var:
            mr2 = N.new('ShaderNodeMapRange')
            mr2.inputs['From Min'].default_value = 0.3
            mr2.inputs['From Max'].default_value = 0.7
            mr2.inputs['To Min'].default_value = max(0.0, rough - rough_var)
            mr2.inputs['To Max'].default_value = min(1.0, rough + rough_var)
            L.new(nz.outputs['Fac'], mr2.inputs['Value'])
            L.new(mr2.outputs['Result'], b.inputs['Roughness'])
    if bump:
        nz2 = N.new('ShaderNodeTexNoise')
        nz2.inputs['Scale'].default_value = bump_scale
        nz2.inputs['Detail'].default_value = 8
        L.new(tc.outputs['Object'], nz2.inputs['Vector'])
        bp = N.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        try:
            bp.inputs['Distance'].default_value = 0.01
        except KeyError:
            pass
        L.new(nz2.outputs['Fac'], bp.inputs['Height'])
        L.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


# ---------------------------------------------------------------- mesh builder
class MB:
    """Accumulates primitives into one bmesh, then makes a single object."""

    def __init__(self, name, mats, coll=None):
        self.name = name
        self.mats = list(mats) if isinstance(mats, (list, tuple)) else [mats]
        self.coll = coll
        self.bm = bmesh.new()

    def _tag(self, verts, mat, smooth=False):
        fs = set()
        for v in verts:
            fs.update(v.link_faces)
        for f in fs:
            f.material_index = mat
            f.smooth = smooth

    def boxm(self, M, mat=0):
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M)
        self._tag(r['verts'], mat)

    def box(self, x0, y0, z0, x1, y1, z1, mat=0):
        M = Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ \
            Matrix.Diagonal((abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 1))
        self.boxm(M, mat)

    def bar(self, p0, p1, w, h, mat=0):
        """Box from p0 to p1, cross-section w (side) x h (up)."""
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        q = d.to_track_quat('X', 'Z')
        M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4() @ \
            Matrix.Diagonal((d.length, w, h, 1))
        self.boxm(M, mat)

    def cyl(self, p0, p1, r, mat=0, seg=12, smooth=True, r2=None):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        q = d.to_track_quat('Z', 'Y')
        M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=seg, radius1=r,
                                    radius2=r if r2 is None else r2, depth=d.length, matrix=M)
        self._tag(res['verts'], mat, smooth)

    def sphere(self, c, r, mat=0, seg=24, scale=(1, 1, 1)):
        M = Matrix.Translation(c) @ Matrix.Diagonal((*scale, 1))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=seg // 2,
                                        radius=r, matrix=M)
        self._tag(res['verts'], mat, True)

    def prism(self, pts2d, a0, a1, axis='y', mat=0):
        """Polygon extruded along an axis. axis='y': pts are (x,z); axis='x': pts are (y,z)."""
        def P(u, v, a):
            return Vector((u, a, v)) if axis == 'y' else Vector((a, u, v))
        va = [self.bm.verts.new(P(u, v, a0)) for u, v in pts2d]
        vb = [self.bm.verts.new(P(u, v, a1)) for u, v in pts2d]
        fs = [self.bm.faces.new(va), self.bm.faces.new(list(reversed(vb)))]
        n = len(pts2d)
        for i in range(n):
            j = (i + 1) % n
            fs.append(self.bm.faces.new((va[i], vb[i], vb[j], va[j])))
        for f in fs:
            f.material_index = mat

    def finish(self, bevel=0.0, seg=2, recalc=True):
        if recalc:
            bmesh.ops.recalc_face_normals(self.bm, faces=list(self.bm.faces))
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        (self.coll or bpy.context.scene.collection).objects.link(ob)
        if bevel > 0:
            md = ob.modifiers.new('bevel', 'BEVEL')
            md.width = bevel
            md.segments = seg
            md.limit_method = 'ANGLE'
            md.angle_limit = math.radians(40)
        return ob


def wall(mb, axis, t0, t1, a0, a1, z0, z1, holes=(), mat=0):
    """Wall slab with rectangular holes (doors/windows).
    axis='x': wall runs along X, thickness spans y in [t0,t1]; axis='y': runs along Y.
    holes: iterable of (a0, a1, z0, z1) in the wall's run/height coords."""
    def B(p0, p1, q0, q1):
        if p1 - p0 < 1e-4 or q1 - q0 < 1e-4:
            return
        if axis == 'x':
            mb.box(p0, t0, q0, p1, t1, q1, mat)
        else:
            mb.box(t0, p0, q0, t1, p1, q1, mat)
    cur = a0
    for h0, h1, hz0, hz1 in sorted(holes):
        B(cur, h0, z0, z1)
        B(h0, h1, z0, hz0)
        B(h0, h1, hz1, z1)
        cur = h1
    B(cur, a1, z0, z1)


def tube_curve(name, lines, radius, material, coll, res=2, caps=True):
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = radius
    cu.bevel_resolution = res
    cu.use_fill_caps = caps
    for pts in lines:
        sp = cu.splines.new('POLY')
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp.points[i].co = (p[0], p[1], p[2], 1)
        sp.use_smooth = True
    cu.materials.append(material)
    ob = bpy.data.objects.new(name, cu)
    coll.objects.link(ob)
    return ob


def text_obj(name, body, font_path, size, loc, rot, material, coll, extrude=0.01, spacing=1.0):
    fnt = bpy.data.fonts.load(font_path, check_existing=True)
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.font = fnt
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    cu.extrude = extrude
    cu.space_character = spacing
    cu.materials.append(material)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    coll.objects.link(ob)
    return ob


# ---------------------------------------------------------------- Chinese hip roof
# Silhouette of a ridge-end ornament (正吻), unit height, u>0 = outward.
CHIWEN = [(-0.32, 0.0), (0.34, 0.0), (0.40, 0.22), (0.36, 0.5), (0.28, 0.76), (0.14, 0.95),
          (-0.04, 1.04), (-0.22, 1.0), (-0.36, 0.88), (-0.30, 0.80), (-0.14, 0.84),
          (0.0, 0.76), (0.04, 0.6), (-0.08, 0.48), (-0.26, 0.44), (-0.34, 0.26)]


class HipRoof:
    """Curved hip roof (庑殿-style) with upturned flying corners, tube tiles,
    ridges, ornaments and rafters. All parts share one deformation so they line up."""

    def __init__(self, name, coll, mats, cx, cy, hx, hy, ze, rise, lift=0.5, ext=0.3, rc=3.0,
                 k1=0.4, tile_sp=0.28, tile_r=0.065, slab=0.18, ridge_h=0.5, ridge_w=0.32,
                 wall_hx=None, wall_hy=None, rafter_sp=0.24, rafter_w=0.11,
                 chiwen_h=1.0, beasts=True):
        self.__dict__.update(locals())
        del self.__dict__['self']
        self.D = hy

    # geometry functions (local coords)
    def h(self, u):
        s = min(max(u / self.D, 0.0), 1.0)
        return self.rise * (self.k1 * s + (1 - self.k1) * s * s)

    def zsurf(self, lx, ly):
        return self.ze + self.h(min(self.hx - abs(lx), self.hy - abs(ly)))

    def deform(self, lx, ly, z):
        sx = 1 if lx >= 0 else -1
        sy = 1 if ly >= 0 else -1
        d = math.hypot(sx * self.hx - lx, sy * self.hy - ly)
        w = max(0.0, 1 - d / self.rc) ** 2
        return Vector((self.cx + lx + sx * self.ext * w * 0.75,
                       self.cy + ly + sy * self.ext * w * 0.75,
                       z + self.lift * w))

    def P(self, lx, ly, dz=0.0, z=None):
        return self.deform(lx, ly, (self.zsurf(lx, ly) if z is None else z) + dz)

    # -- parts
    def build(self):
        self.surface()
        self.tiles()
        self.ridges()
        if self.wall_hy is not None or self.wall_hx is not None:
            self.rafters()

    def surface(self):
        bm = bmesh.new()
        hx, hy, D = self.hx, self.hy, self.D

        def grid(fn, na, nt):
            rows = []
            for i in range(na + 1):
                rows.append([bm.verts.new(self.P(*fn(i / na, j / nt))) for j in range(nt + 1)])
            for i in range(na):
                for j in range(nt):
                    bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))

        na, ns, nt = max(8, int(2 * hx / 0.12)), max(4, int(2 * hy / 0.12)), 14
        for sg in (-1, 1):
            grid(lambda a, t, sg=sg: (-hx + 2 * hx * a,
                                      sg * (hy - min(D, hx - abs(-hx + 2 * hx * a)) * t)), na, nt)
            grid(lambda a, t, sg=sg: (sg * (hx - (hy - abs(-hy + 2 * hy * a)) * t),
                                      -hy + 2 * hy * a), ns, nt)
        bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)
        bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-5)
        for f in bm.faces:
            f.normal_update()
            if f.normal.z < 0:
                f.normal_flip()
        me = bpy.data.meshes.new(self.name + '_slab')
        bm.to_mesh(me)
        bm.free()
        me.materials.append(self.mats['tile_dark'])
        me.materials.append(self.mats['soffit'])
        ob = bpy.data.objects.new(self.name + '_slab', me)
        self.coll.objects.link(ob)
        sd = ob.modifiers.new('solid', 'SOLIDIFY')
        sd.thickness = self.slab
        sd.offset = -1
        sd.use_even_offset = True
        sd.material_offset = 1
        sd.material_offset_rim = 0
        return ob

    def tiles(self):
        hx, hy, D, sp, r = self.hx, self.hy, self.D, self.tile_sp, self.tile_r
        lines = []
        for lx in centered(hx - sp * 0.5, sp):
            ue = min(D, hx - abs(lx)) - 0.04
            if ue < 0.12:
                continue
            us = frange(-0.05, ue, 0.08)
            if us[-1] < ue - 1e-6:
                us.append(ue)
            for sg in (-1, 1):
                lines.append([self.P(lx, sg * (hy - u), dz=r * 0.55, z=self.ze + self.h(u)) for u in us])
        for ly in centered(hy - sp * 0.5, sp):
            ue = hy - abs(ly) - 0.04
            if ue < 0.12:
                continue
            us = frange(-0.05, ue, 0.08)
            if us[-1] < ue - 1e-6:
                us.append(ue)
            for sg in (-1, 1):
                lines.append([self.P(sg * (hx - u), ly, dz=r * 0.55, z=self.ze + self.h(u)) for u in us])
        tube_curve(self.name + '_tiles', lines, r, self.mats['tile'], self.coll, res=2)
        # 瓦当 end caps
        mb = MB(self.name + '_wadang', self.mats['tile'], self.coll)
        for pts in lines:
            d = (pts[0] - pts[1]).normalized()
            mb.cyl(pts[0] - d * 0.005, pts[0] + d * 0.03, r * 1.3, seg=12)
        mb.finish()

    def ridges(self):
        hx, hy, D = self.hx, self.hy, self.D
        a = hx - D
        z0 = self.ze + self.rise
        w, H = self.ridge_w, self.ridge_h
        mb = MB(self.name + '_ridge', [self.mats['tile'], self.mats['tile_dark']], self.coll)
        if a > 0.05:
            cx, cy = self.cx, self.cy
            mb.box(cx - a - 0.05, cy - w / 2, z0 - 0.15, cx + a + 0.05, cy + w / 2, z0 + H)
            mb.box(cx - a - 0.05, cy - w / 2 - 0.035, z0 + H * 0.3, cx + a + 0.05, cy + w / 2 + 0.035,
                   z0 + H * 0.45, mat=1)
            mb.box(cx - a - 0.05, cy - w / 2 - 0.02, z0 + H * 0.85, cx + a + 0.05, cy + w / 2 + 0.02,
                   z0 + H)
            mb.cyl((cx - a - 0.05, cy, z0 + H), (cx + a + 0.05, cy, z0 + H), w * 0.32, seg=10)
            if self.chiwen_h:
                for e in (-1, 1):
                    xe = cx + e * (a + 0.02)
                    pts = [(xe + e * u * self.chiwen_h, z0 - 0.1 + v * self.chiwen_h) for u, v in CHIWEN]
                    mb.prism(pts, cy - w * 0.55, cy + w * 0.55, axis='y')
        # hip ridges
        lines = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                pts = []
                for t in frange(-0.07, 1.0, 0.04):
                    lx = sx * hx + t * (sx * a - sx * hx)
                    ly = sy * hy + t * (0 - sy * hy)
                    pts.append(self.deform(lx, ly, self.ze + self.h(t * D) + self.tile_r + w * 0.22))
                lines.append(pts)
                if self.beasts:
                    for k, t in enumerate((0.12, 0.2, 0.28)):
                        lx = sx * hx + t * (sx * a - sx * hx)
                        ly = sy * hy * (1 - t)
                        p = self.deform(lx, ly, self.ze + self.h(t * D) + self.tile_r + w * 0.55)
                        s = w * (0.55 - 0.08 * k)
                        mb.sphere(p + Vector((0, 0, s * 0.4)), s * 0.5, seg=10, scale=(0.8, 0.8, 1.4))
                    # 套兽 at the corner tip
                    p = self.deform(sx * hx * 1.01, sy * hy * 1.01, self.ze + w * 0.1)
                    mb.sphere(p, w * 0.35, seg=10)
        tube_curve(self.name + '_hips', lines, w * 0.42, self.mats['tile'], self.coll, res=2)
        mb.finish()

    def rafters(self):
        mb = MB(self.name + '_rafters', self.mats['soffit'], self.coll)
        rw = self.rafter_w

        def run(pt_fn, u1):
            us = [0.03, u1 * 0.35, u1 * 0.7, u1]
            pts = [pt_fn(u) for u in us]
            for p0, p1 in zip(pts, pts[1:]):
                mb.bar(p0, p1, rw, rw)

        if self.wall_hy is not None:
            u1 = self.hy - self.wall_hy
            for lx in centered(self.hx - 0.5, self.rafter_sp):
                for sg in (-1, 1):
                    def f(u, lx=lx, sg=sg):
                        ly = sg * (self.hy - u)
                        return self.deform(lx, ly, self.zsurf(lx, ly) - self.slab - rw * 0.75)
                    run(f, u1)
        if self.wall_hx is not None:
            u1 = self.hx - self.wall_hx
            for ly in centered(self.hy - 0.5, self.rafter_sp):
                for sg in (-1, 1):
                    def f(u, ly=ly, sg=sg):
                        lx = sg * (self.hx - u)
                        return self.deform(lx, ly, self.zsurf(lx, ly) - self.slab - rw * 0.75)
                    run(f, u1)
        mb.finish(bevel=0.01, seg=1)

    def fill_prism(self, mb, x0, x1, y0, y1, zb, mat=0, n=16):
        """Wall body under the roof (extruded along X) whose top hugs the roof underside."""
        ys = [y0 + (y1 - y0) * i / n for i in range(n + 1)]
        tops = []
        for y in ys:
            ly = y - self.cy
            zmin = min(self.zsurf(x - self.cx, ly) for x in (x0, (x0 + x1) / 2, x1))
            tops.append(zmin - self.slab - 0.04)
        poly = [(y0, zb), (y1, zb)] + [(ys[i], tops[i]) for i in range(n, -1, -1)]
        mb.prism(poly, x0, x1, axis='x', mat=mat)


# ---------------------------------------------------------------- vegetation
def cedar(name, coll, base, height, mats, seed=0):
    """Layered cedar (雪松-like) tree: trunk + displaced tiers."""
    import random
    rnd = random.Random(seed)
    x, y = base
    trunk = MB(name + '_trunk', mats['bark'], coll)
    trunk.cyl((x, y, 0), (x, y, height * 0.75), height * 0.03, r2=height * 0.012, seg=10)
    trunk.finish()
    fol = MB(name + '_leaves', mats['foliage'], coll)
    n = 16
    for k in range(n):
        f = k / (n - 1)
        r = height * (0.25 * (1 - f) ** 0.9 + 0.025) * rnd.uniform(0.85, 1.15)
        z = height * (0.3 + f * 0.66)
        ox, oy = rnd.uniform(-0.15, 0.15) * r, rnd.uniform(-0.15, 0.15) * r
        res = bmesh.ops.create_cone(fol.bm, cap_ends=True, segments=16, radius1=r, radius2=r * 0.08,
                                    depth=height * 0.07,
                                    matrix=Matrix.Translation((x + ox, y + oy, z)))
        fol._tag(res['verts'], 0, True)
        # clumps around the tier rim break up the silhouette
        m = max(5, int(r * 4))
        for i in range(m):
            a = 2 * math.pi * (i + rnd.random() * 0.6) / m
            rr = r * rnd.uniform(0.7, 0.95)
            fol.sphere((x + ox + math.cos(a) * rr, y + oy + math.sin(a) * rr,
                        z - height * 0.03 - rr * 0.06), r * rnd.uniform(0.14, 0.22), seg=8,
                       scale=(1.0, 1.0, 0.45))
    ob = fol.finish()
    sub = ob.modifiers.new('sub', 'SUBSURF')
    sub.subdivision_type = 'SIMPLE'
    sub.levels = sub.render_levels = 2
    tex = bpy.data.textures.new(name + '_tex', 'CLOUDS')
    tex.noise_scale = 0.18
    dp = ob.modifiers.new('disp', 'DISPLACE')
    dp.texture = tex
    dp.strength = height * 0.04
    dp.texture_coords = 'GLOBAL'
    return ob


def bush_tree(name, coll, base, height, mats, seed=0):
    import random
    rnd = random.Random(seed)
    x, y = base
    t = MB(name + '_trunk', mats['bark'], coll)
    t.cyl((x, y, 0), (x, y, height * 0.5), height * 0.03, seg=8)
    t.finish()
    fol = MB(name + '_leaves', mats['foliage'], coll)
    for i in range(7):
        r = height * rnd.uniform(0.16, 0.24)
        fol.sphere((x + rnd.uniform(-0.18, 0.18) * height, y + rnd.uniform(-0.18, 0.18) * height,
                    height * rnd.uniform(0.5, 0.8)), r, seg=16)
    ob = fol.finish()
    sub = ob.modifiers.new('sub', 'SUBSURF')
    sub.levels = sub.render_levels = 1
    tex = bpy.data.textures.new(name + '_tex', 'CLOUDS')
    tex.noise_scale = 0.4
    dp = ob.modifiers.new('disp', 'DISPLACE')
    dp.texture = tex
    dp.strength = height * 0.08
    dp.texture_coords = 'GLOBAL'
    return ob


# ---------------------------------------------------------------- lighting / render
def daylight(sun_elev=45, sun_az=-30, sun_strength=4.0, sky_strength=1.0):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('sky')
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    for n in list(N):
        N.remove(n)
    sky = N.new('ShaderNodeTexSky')
    for t in ('MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'NISHITA'):
        try:
            sky.sky_type = t
            break
        except TypeError:
            continue
    sky.sun_disc = False
    sky.sun_elevation = math.radians(sun_elev)
    sky.sun_rotation = math.radians(sun_az)
    bg = N.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = sky_strength
    out = N.new('ShaderNodeOutputWorld')
    L.new(sky.outputs[0], bg.inputs[0])
    L.new(bg.outputs[0], out.inputs[0])
    # sun lamp: direction toward the sun
    el, az = math.radians(sun_elev), math.radians(sun_az)
    to_sun = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = sun_strength
    ld.angle = math.radians(0.6)
    ob = bpy.data.objects.new('sun', ld)
    ob.rotation_euler = to_sun.to_track_quat('Z', 'Y').to_euler()
    sc.collection.objects.link(ob)
    return ob


def camera(name, loc, target, lens=24.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36
    cd.clip_end = 1000
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def setup_cycles(samples=128, exposure=0.0):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU'
    except Exception as e:  # fall back to CPU
        print('GPU setup failed:', e)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except TypeError:
        pass
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    sc.view_settings.exposure = exposure
    sc.render.image_settings.file_format = 'PNG'
