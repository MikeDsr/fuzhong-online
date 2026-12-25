"""五彩广场 (the coloured-paving garden in front of the old teaching building), the roads around it,
and the gate forecourt. Geometry from plaza.json (blender/tools/layout_plaza.py); textures from
blender/campus/tex (blender/tools/make_textures.py). Built into the campus by build_campus.py.

Surfaces that carry a repeating ground texture use materials named detail_<tex>. They get world-space
UVs in the layer 'detail'; the baker keeps that layer and bakes only the LIGHT (no albedo) into a
light map, so in the browser the paving stays sharp up close and still has the baked tree shadows.

GUESSES: lamp, board, manhole positions; the display boards are blank (their real content is unknown
and is not invented). The 科學 SCIENCE sculpture, the stone book and benches: sports.garden_pieces().
"""
import os
import json
import math
import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from cbuild import MB, mat

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, 'tex')
D = json.load(open(os.path.join(HERE, 'plaza.json')))
TEX_SIZE = {'paving_wucai': 6.784, 'asphalt': 4.0, 'grass': 3.0, 'soil': 3.0, 'granite': 2.0, 'tile_block': 1.2, 'tile_dorm': 3.2, 'tile_pink': 3.2}

Z_ROAD, Z_PAVE, Z_LAWN, Z_KERB = 0.012, 0.03, 0.13, 0.16


def detail_mat(tex, rough=0.9):
    """Principled material with a world-scale repeating texture on UV layer 'detail'."""
    name = f'detail_{tex}'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = rough
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'detail'
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.join(TEX, f'{tex}.png'), check_existing=True)
    im.extension = 'REPEAT'
    nt.links.new(uv.outputs['UV'], im.inputs['Vector'])
    nt.links.new(im.outputs['Color'], bsdf.inputs['Base Color'])
    m['detail_size'] = TEX_SIZE[tex]
    return m


def detail_uv(mb):
    """World-space planar UVs (metres / texture size) in layer 'detail', per face material."""
    bm = mb.bm
    bm.normal_update()
    uvl = bm.loops.layers.uv.get('detail') or bm.loops.layers.uv.new('detail')
    sizes = [m.get('detail_size', 1.0) for m in mb.mats]
    for f in bm.faces:
        S = sizes[f.material_index]
        n = f.normal
        for lp in f.loops:
            c = lp.vert.co
            if abs(n.z) > 0.7:
                lp[uvl].uv = (c.x / S, c.y / S)
            elif abs(n.x) > abs(n.y):
                lp[uvl].uv = (c.y / S, c.z / S)
            else:
                lp[uvl].uv = (c.x / S, c.z / S)


def slab(mb, poly, z_top, z_bot=None, mat=0, wall_bot=None):
    """Flat top face of a polygon with holes (+ vertical edge faces down to z_bot)."""
    rings = [[Vector((x, y, z_top)) for x, y in r] for r in poly['ext'] + poly['holes']]
    bm = mb.bm
    for tri in tessellate_polygon(rings):
        flat = [v for r in rings for v in r]
        vs = [flat[i] for i in tri]
        if (vs[1] - vs[0]).cross(vs[2] - vs[0]).z < 0:
            vs.reverse()
        f = bm.faces.new([bm.verts.new(v) for v in vs])
        f.material_index = mat
    if z_bot is None:
        return
    for k, r in enumerate(rings):
        zb = z_bot if (k == 0 or wall_bot is None) else wall_bot
        for a, b in zip(r, r[1:] + r[:1]):
            # rings are oriented so the outside is to the right of a->b
            pts = [Vector((a.x, a.y, zb)), Vector((b.x, b.y, zb)), Vector((b.x, b.y, z_top)), Vector((a.x, a.y, z_top))]
            n = Vector((b.y - a.y, -(b.x - a.x), 0))
            fn = (pts[1] - pts[0]).cross(pts[2] - pts[0])
            if fn.dot(n) < 0:
                pts.reverse()
            f = bm.faces.new([bm.verts.new(v) for v in pts])
            f.material_index = mat


def weld(mb, dist=1e-4):
    bmesh.ops.remove_doubles(mb.bm, verts=list(mb.bm.verts), dist=dist)


def build(M, C):
    granite = detail_mat('granite', 0.7)
    # roads
    r = MB('plaza_roads', [detail_mat('asphalt', 0.85)], C)
    # (road_surface: with the yard round the row of houses in one piece; owner 2026-12-24: a light slab stood out there)
    for p in D['road_surface']:               # one surface everywhere (owner 2026-12-24: a lighter 五城路 broke off at the main road)
        slab(r, p, Z_ROAD)
    weld(r)
    detail_uv(r)
    r.finish(recalc=False)
    # coloured paving and the grey walkway
    p = MB('plaza_paving', [detail_mat('paving_wucai', 0.75), granite], C)
    for q in D['wucai']:
        slab(p, q, Z_PAVE, 0.0, 0)
    for q in D['walk']:
        slab(p, q, Z_PAVE, 0.0, 1)
    weld(p)
    detail_uv(p)
    p.finish(recalc=False)
    # lawns + granite kerbs
    g = MB('plaza_lawn', [detail_mat('grass', 0.95), granite], C)
    for q in D['lawn']:
        slab(g, q, Z_LAWN, None, 0)
    for q in D['kerb']:
        slab(g, q, Z_KERB, 0.0, 1, wall_bot=Z_LAWN)
    # the piece of pavement under the bench by the cherry: granite inside a kerb (the lawn bed's kerb closes its north side)
    if 'bench_pad' in D:
        slab(g, D['bench_pad'], Z_LAWN, None, 1)
        ring = D['bench_pad']['ext'][0]
        for a, b in zip(ring, ring[1:] + ring[:1]):
            a, b = Vector((*a, 0)), Vector((*b, 0))
            if a.y < 107.21 and b.y < 107.21:
                continue
            q = [a.to_2d(), b.to_2d()]
            n_ = Vector((b.y - a.y, -(b.x - a.x))).normalized()
            for z0, z1, o0, o1 in ((0.0, Z_KERB, 0.0, 0.0), (Z_KERB, Z_KERB, 0.0, -0.12), (Z_KERB, Z_LAWN, -0.12, -0.12)):
                P = [(*(q[0] + n_ * o0), z0), (*(q[1] + n_ * o0), z0), (*(q[1] + n_ * o1), z1), (*(q[0] + n_ * o1), z1)]
                g.bm.faces.new([g.bm.verts.new(v) for v in P]).material_index = 1
    weld(g)
    detail_uv(g)
    g.finish(recalc=False)
    # concrete platform north of the track (owner: ~0.5 m up) and its step; terrain.apply() lifts them
    pc = MB('platform_slab', [granite], C)
    for q in D.get('platform', []) + D.get('plat_step', []):
        slab(pc, q, Z_PAVE, 0.0, 0)
    weld(pc)
    detail_uv(pc)
    pc.finish(recalc=False)
    pool(M, C, granite)
    objects(M, C, granite)


def pool(M, C, granite):
    x, y, rr = D['pool']
    w = MB('plaza_pool', [granite, mat('pool_water', (0.03, 0.04, 0.04), rough=0.08)], C)
    N = 64
    ring = [(x + rr * math.cos(2 * math.pi * i / N), y + rr * math.sin(2 * math.pi * i / N)) for i in range(N)]
    inner = [(x + (rr - 0.3) * math.cos(2 * math.pi * i / N), y + (rr - 0.3) * math.sin(2 * math.pi * i / N))
             for i in range(N)]
    slab(w, {'ext': [ring], 'holes': [inner[::-1]]}, 0.45, 0.0, 0, wall_bot=0.25)
    slab(w, {'ext': [inner], 'holes': []}, 0.25, None, 1)
    weld(w)
    detail_uv(w)
    w.finish(recalc=False)
    rk = MB('plaza_pool_rocks', mat('rock', (0.20, 0.19, 0.17), rough=0.8, var=0.4, var_scale=4, dark=0.7), C)
    for dx, dy, s in ((0.3, -0.2, 0.55), (-0.6, 0.4, 0.4), (0.7, 0.8, 0.3)):
        rk.sphere((x + dx, y + dy, 0.3), s, seg=12, scale=(1.2, 0.9, 0.7))
    rk.finish()


def objects(M, C, granite):
    iron = mat('manhole_iron', (0.06, 0.06, 0.06), rough=0.6, metal=0.5)
    green = mat('lamp_green', (0.035, 0.07, 0.05), rough=0.45, metal=0.6)
    lampglass = mat('lamp_globe', (0.85, 0.85, 0.82), rough=0.3)
    frame = mat('board_frame', (0.12, 0.12, 0.13), rough=0.5, metal=0.6)
    panel = mat('board_panel', (0.62, 0.62, 0.6), rough=0.4)
    steel = mat('bollard_steel', (0.6, 0.6, 0.62), rough=0.25, metal=1.0)
    yellow = mat('road_yellow', (0.75, 0.5, 0.04), rough=0.6)
    bronze = mat('sculpture_bronze', (0.07, 0.06, 0.05), rough=0.4, metal=0.7)
    f = MB('plaza_furniture', [iron, green, lampglass, frame, panel, steel, yellow, bronze, granite], C)
    # manholes: a flat cast-iron cover in its frame, textured (make_sports_tex.manhole; owner: not a black
    # blob). A disc 6 mm above the paving with its own 0..1 picture UVs
    TEX_SIZE.setdefault('manhole', 1.0)
    mh = MB('plaza_manholes', [detail_mat('manhole', 0.6)], C)
    uvl = mh.bm.loops.layers.uv.new('detail')
    for x, y, *zm in D['manholes']:
        ring = [mh.bm.verts.new((x + 0.42 * math.cos(a), y + 0.42 * math.sin(a), (zm[0] if zm else Z_PAVE) + 0.006))
                for a in [2 * math.pi * k / 32 for k in range(32)]]
        fc = mh.bm.faces.new(ring)
        for lp, k in zip(fc.loops, range(32)):
            a = 2 * math.pi * k / 32
            lp[uvl].uv = (0.5 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a))
    mh.finish(recalc=False)
    for x, y in D['lamps']:                                 # garden lamp: dark green pole, white globe
        f.cyl((x, y, 0.0), (x, y, 0.35), 0.11, mat=1, seg=12)
        f.cyl((x, y, 0.35), (x, y, 3.3), 0.055, mat=1, seg=12)
        f.cyl((x, y, 3.3), (x, y, 3.42), 0.13, mat=1, seg=12)
        f.sphere((x, y, 3.68), 0.24, mat=2, seg=16)
        f.cyl((x, y, 3.92), (x, y, 3.98), 0.1, mat=1, seg=12)

    def board(x, y, facing):                              # blank display board on two posts
        w, h, z0 = 1.4, 1.5, 0.6
        for s in (-1, 1):
            f.box(x - 0.04, y + s * (w / 2) - 0.04, 0, x + 0.04, y + s * (w / 2) + 0.04, z0 + h + 0.15, 3)
        f.box(x - 0.05, y - w / 2, z0, x + 0.05, y + w / 2, z0 + h, 3)
        f.box(x + facing * 0.05, y - w / 2 + 0.06, z0 + 0.06, x + facing * 0.056, y + w / 2 - 0.06, z0 + h - 0.06, 4)
        f.box(x - 0.08, y - w / 2 - 0.05, z0 + h, x + 0.08, y + w / 2 + 0.05, z0 + h + 0.06, 3)
    for x, y in D['boards']:
        board(x, y, 1)
    for x, y in D['gate_boards']:
        board(x, y, -1)
    for x, y in D['bollards']:
        f.cyl((x, y, 0.0), (x, y, 0.85), 0.085, mat=5, seg=16)
        f.cyl((x, y, 0.85), (x, y, 0.9), 0.07, mat=5, seg=16)
    if D.get('yellow_line'):                             # owner: removed from 五城路 (layout_plaza.py)
        (x0, y0), (x1, y1) = D['yellow_line']
        f.box(x0, y0 - 0.075, Z_ROAD, x1, y0 + 0.075, Z_ROAD + 0.004, 6)
    for x, y, ang, s in D['stones']:
        f.sphere((x, y, Z_LAWN + 0.02), 0.3 * s / 0.62, mat=8, seg=14, scale=(1.0, 0.7, 0.09))
    f.finish()


BACK_FONT = 'C:/Windows/Fonts/STKAITI.TTF'   # 华文楷体: has the traditional 書 (华文行楷 does not)


def gate_back(M, C, font=BACK_FONT):
    """Back (campus side) of the main gate: plaque with 教書育人 in red (refs/gate_inside/gate_back.jpg),
    read right to left like the photo. Gate dimensions from build_gate.py."""
    from cbuild import text_obj
    plq = MB('plaque_back', [M['plaque'], M['white']], C)
    pw = 2.35
    plq.box(-pw + 0.05, 0.45, 5.0, pw - 0.05, 0.47, 5.86)
    for (a, b, c, d) in ((-pw, 5.0, pw, 5.06), (-pw, 5.8, pw, 5.86), (-pw, 5.0, -pw + 0.06, 5.86),
                         (pw - 0.06, 5.0, pw, 5.86)):
        plq.box(a, 0.45, b, c, 0.5, d, mat=1)
    plq.finish(bevel=0.006, seg=1)
    # viewer on the campus side reads 人 育 書 教 from left to right (= 教書育人 right to left)
    for i, ch in enumerate('人育書教'):
        x = 1.65 - 1.1 * i                       # the viewer's left is world +X
        text_obj(f'plaque_back_txt_{i}', ch, font, 0.6, (x, 0.475, 5.43),
                 (math.radians(90), 0, math.radians(180)), M['red'], C, extrude=0.008)
