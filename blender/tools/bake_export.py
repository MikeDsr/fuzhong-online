"""Bake Cycles lighting for the web and export a .glb.

  blender -b out/gate/gate.blend -P blender/tools/bake_export.py -- \
      --out web/public/assets/gate --res 4096 --samples 256

Two kinds of bake, chosen per part:
  * texture bake: large surfaces (walls, ground, roof slabs) are smart-UV unwrapped into one atlas
    per group. The atlas is a WebP image.
  * vertex bake: dense, small parts (roof tiles, lattice, railings, furniture...) get their lighting
    in a per-corner colour attribute. Packing thousands of tiny UV islands wastes an atlas, so
    these parts do not go into one.
Both store the scene radiance scaled by 1/HDR_SCALE (textures sRGB-encoded). The browser
multiplies it back and applies AgX tone mapping, so both kinds look the same.

Naming conventions the web loader relies on
  tbaked_*    material  -> MeshBasicMaterial(map) * HDR_SCALE
  vbaked      material  -> MeshBasicMaterial(vertexColors) * HDR_SCALE
  clear_glass material  -> transparent glass, lit live
  door_*      object    -> interactive door; custom prop "door_swing" = opening angle (deg)
"""
import os
import sys
import time
import json
import bpy

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


OUT = os.path.abspath(arg('--out', 'web/public/assets/gate'))
RES = int(arg('--res', '4096'))
SAMPLES = int(arg('--samples', '256'))
HDR_SCALE = 8.0                                   # radiance range stored in [0,1]
DROP_PREFIX = ('cedar_', 'bush_')                 # old placeholder trees (gate scene); campus trees are
                                                  # collection instances: they shade the bake, and the
                                                  # web draws them from assets/trees (instanced)
LIVE_MATS = {'clear_glass', 'cable', 'glass_dark', 'glass_navy', 'water_bottle',
             'dome_metal', 'gold_leaf', 'school_badge'}   # shiny/metal or image-textured: lit live
DENSE_KEYS = ('_tiles', '_wadang', '_hips', '_ridge', '_rafters', 'lattice', 'door_', 'ped_gate',
              'retract_gate', 'stone_balls', 'cone_', 'furniture', 'details', 'house_number',
              'plaque_text', '_txt', 'guard_glass', 'guard_door',
              '_lines', '_goals', '_canopy', '_posts', '_dome', '_frames',
              'fence_', '_truss', '_rails', 'street_lamps', 'flagpoles', 'pingpong', 'garden_benches',
              'balustrade', 'court_gear', 'court_lines', 'garden_fence', 'tap_', 'space_frame', 'lanterns', 'nanmen_retract',
              'pavilion_roof', '_ribs', 'lane_furniture', 'pavilion_couplets', 'pond_lotus')
# (court_pads are large flat quads: a per-vertex bake leaves them black, so they go into the atlas;
#  ground_far gets its own atlas, see GROUPS)
GROUPS = [   # texture-bake groups: (name, predicate) — one atlas each
    ('far', lambda o: o['src'].startswith('ground_far')),     # ground under/around it all (big triangles:
                                                             # a per-vertex bake smeared the wall bases black)
    ('gate', lambda o: o['src_coll'] == 'gate'),
    ('teach', lambda o: o['src_coll'] == 'teach'),           # 教学楼: its own atlas (detail)
    ('library', lambda o: o['src_coll'] == 'library'),       # 佳賢圖書馆 trims, roof, cylinder
    ('sports', lambda o: o['src_coll'] == 'sports'),         # 主席台 body, signpost posts, ...
    ('bldg', lambda o: o['src_coll'] == 'campus_bldg'),
    ('garden', lambda o: o['src_coll'] == 'garden'),         # 园子, 锅炉房 lane (garden.py)
    ('south', lambda o: o['src_coll'] == 'south'),           # 南门, name stone, 体育馆, bridge (south.py)
    ('ground', lambda o: o['src_coll'] == 'campus_ground'),
    ('env', lambda o: True),
]

sc = bpy.context.scene
t0 = time.time()
os.makedirs(OUT, exist_ok=True)


def log(*a):
    print('[bake]', *a, flush=True)


def select_only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


# ---------------------------------------------------------------- 1. clean + apply
for o in list(sc.objects):
    if o.name.startswith(DROP_PREFIX):
        bpy.data.objects.remove(o, do_unlink=True)
for o in sc.objects:
    o['src'] = o.name
    o['src_coll'] = o.users_collection[0].name if o.users_collection else ''
geo = [o for o in sc.objects if o.type in ('MESH', 'CURVE', 'FONT')]
select_only(geo)
bpy.ops.object.convert(target='MESH')          # applies modifiers, curves/text -> mesh

# ---------------------------------------------------------------- 2. split by material
for o in [o for o in sc.objects if o.type == 'MESH' and len(o.data.materials) > 1]:
    select_only([o])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='MATERIAL')
    bpy.ops.object.mode_set(mode='OBJECT')
for o in [o for o in sc.objects if o.type == 'MESH' and not len(o.data.polygons)]:
    bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in sc.objects if o.type == 'MESH']


def mat_name(o):
    m = o.active_material
    return m.name.split('.')[0] if m else ''


live = [o for o in meshes if mat_name(o) in LIVE_MATS]
lparts = [o for o in meshes if o not in live and mat_name(o).startswith('detail_')]
vparts = [o for o in meshes if o not in live and o not in lparts and any(k in o['src'] for k in DENSE_KEYS)]
tparts = [o for o in meshes if o not in live and o not in vparts and o not in lparts]
groups = {}
for o in tparts:
    for gname, pred in GROUPS:
        if pred(o):
            groups.setdefault(gname, []).append(o)
            break
log(f'live {len(live)}, vertex {len(vparts)} ({sum(len(o.data.polygons) for o in vparts)} faces), '
    f'light-mapped {len(lparts)}')
for g, objs in groups.items():
    log(f'texture group {g}: {len(objs)} parts, {sum(len(o.data.polygons) for o in objs)} faces')

# metals: the bake leaves the glossy pass out, so a metallic surface would come out black. Baked parts
# get their metal turned into a diffuse colour (a little darker); live parts keep theirs.
_seen = set()
for o in vparts + tparts:
    for m in o.data.materials:
        if m is None or m.name in _seen or not m.node_tree:
            continue
        _seen.add(m.name)
        if m.name.startswith('fence_'):   # owner: the iron fences stay as they were (dark, near black)
            continue
        for n in m.node_tree.nodes:
            if n.type == 'BSDF_PRINCIPLED' and n.inputs['Metallic'].default_value > 0.3 \
                    and not n.inputs['Metallic'].is_linked:
                n.inputs['Metallic'].default_value = 0.0
                bc = n.inputs['Base Color']
                if not bc.is_linked:
                    bc.default_value = [c * 0.75 for c in bc.default_value[:3]] + [1.0]
                log(f'metal -> diffuse for the bake: {m.name}')

# ---------------------------------------------------------------- 3. bake setup
sc.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e:
    log('GPU setup failed', e)
sc.cycles.samples = SAMPLES
bs = sc.render.bake
bs.use_pass_direct = bs.use_pass_indirect = True
bs.use_pass_diffuse = bs.use_pass_transmission = bs.use_pass_emit = True
bs.use_pass_glossy = False
bs.margin = 6
bs.use_clear = True
# atlas encoding: radiance / HDR_SCALE, sRGB transfer, no tone curve
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.view_settings.exposure = -3.0          # 2^-3 = 1/8 = 1/HDR_SCALE
sc.view_settings.gamma = 1.0
sc.render.image_settings.file_format = 'WEBP'
sc.render.image_settings.quality = 92


def baked_material(name, image=None):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    if image is not None:
        tex = nt.nodes.new('ShaderNodeTexImage')
        tex.image = image
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    else:
        ca = nt.nodes.new('ShaderNodeVertexColor')
        ca.layer_name = 'bake'
        nt.links.new(ca.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 1.0
    return m


def bake_texture_group(gname, objs):
    t = time.time()
    doors = [o for o in objs if o.name.startswith('door_')]
    rest = [o for o in objs if o not in doors]
    if len(rest) > 1:
        select_only(rest)
        bpy.ops.object.join()
        rest = [bpy.context.view_layer.objects.active]
    rest[0].name = f'tbaked_{gname}'
    parts = rest + doors
    for o in parts:
        while len(o.data.uv_layers):
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='bake')
    img = bpy.data.images.new(f'bake_{gname}', RES, RES, alpha=False, float_buffer=True)
    for o in parts:                       # square target active before unwrapping (see bake_light_group)
        for m in o.data.materials:
            nt = m.node_tree
            n = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage')
            n.name = 'BAKE_TARGET'
            n.image = img
            nt.nodes.active = n
    select_only(parts)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003, area_weight=0.0,
                             scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    select_only(parts)
    bs.target = 'IMAGE_TEXTURES'
    bpy.ops.object.bake(type='COMBINED')
    path = os.path.join(OUT, f'{gname}.webp')
    img.save_render(path, scene=sc)
    baked = bpy.data.images.load(path)
    m = baked_material(f'tbaked_{gname}', baked)
    for o in parts:
        o.data.materials.clear()
        o.data.materials.append(m)
    log(f'texture group {gname} baked in {time.time() - t:.1f}s')


def bake_vertex(objs):
    t = time.time()
    for o in objs:
        me = o.data
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        a = me.color_attributes.new('bake', 'FLOAT_COLOR', 'CORNER')
        me.color_attributes.active_color = a
        me.color_attributes.render_color_index = me.color_attributes.active_color_index
    select_only(objs)
    bs.target = 'VERTEX_COLORS'
    bpy.ops.object.bake(type='COMBINED')
    m = baked_material('vbaked')
    for o in objs:
        a = o.data.color_attributes['bake']
        vals = [0.0] * (len(a.data) * 4)
        a.data.foreach_get('color', vals)
        for i in range(0, len(vals), 4):
            vals[i] /= HDR_SCALE
            vals[i + 1] /= HDR_SCALE
            vals[i + 2] /= HDR_SCALE
            vals[i + 3] = 1.0
        a.data.foreach_set('color', vals)
        o.data.materials.clear()
        o.data.materials.append(m)
    # fewer draw calls: join everything static
    static = [o for o in objs if not o.name.startswith('door_')]
    if len(static) > 1:
        select_only(static)
        bpy.ops.object.join()
        bpy.context.view_layer.objects.active.name = 'vbaked_static'
    log(f'vertex bake ({len(objs)} parts) in {time.time() - t:.1f}s')


def bake_light_group(objs, name='light'):
    """Ground surfaces with a repeating detail texture (materials detail_<tex>, UV layer 'detail'):
    bake only the light falling on them (no albedo) into a light map on a second UV layer. The web
    multiplies the sharp tiled texture by it, so paving stays crisp and keeps the baked shadows."""
    t = time.time()
    select_only(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = f'lbaked_{name}'
    me = o.data
    for uvl in [u for u in me.uv_layers if u.name != 'detail']:
        me.uv_layers.remove(uvl)
    lm = me.uv_layers.new(name='bake')
    me.uv_layers.active = lm
    # the square bake image must be the materials' active image BEFORE unwrapping: smart_project and
    # pack_islands correct the UVs for the active image's aspect, and with the 主席台 mural (6144x660) or a
    # plaque active the whole light map came out squashed ~9x one way (owner: the 五城路 sign half black)
    img = bpy.data.images.new(f'bake_{name}', RES, RES, alpha=False, float_buffer=True)
    for m in me.materials:
        nt = m.node_tree
        n = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE_TARGET'
        n.image = img
        nt.nodes.active = n
    select_only([o])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    # weld first: meshes made of separate quads (the field's turf rings, the track) otherwise unwrap into
    # thousands of tiny islands, and the thin ones bake black (owner: black wedges on the field)
    bpy.ops.mesh.remove_doubles(threshold=0.002)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003, area_weight=0.0, scale_to_bounds=True)
    bpy.ops.uv.pack_islands(margin=0.003, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    bs.target = 'IMAGE_TEXTURES'
    bs.use_pass_color = False
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'})
    bs.use_pass_color = True
    path = os.path.join(OUT, f'{name}.webp')
    img.save_render(path, scene=sc)
    # export material: base colour = the detail texture only (TEXCOORD_0); the light map is a
    # separate file the web loader applies on TEXCOORD_1 (glTF has no light-map slot)
    for i, m in enumerate(me.materials):
        tex = m.name.split('.')[0][len('detail_'):]
        src = next(n.image for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.name != 'BAKE_TARGET')
        nm = bpy.data.materials.new(f'lbaked_{tex}')
        if nm.node_tree is None:
            nm.use_nodes = True
        nt = nm.node_tree
        bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        uvn = nt.nodes.new('ShaderNodeUVMap')
        uvn.uv_map = 'detail'
        it = nt.nodes.new('ShaderNodeTexImage')
        it.image = src
        it.extension = 'REPEAT'
        nt.links.new(uvn.outputs['UV'], it.inputs['Vector'])
        nt.links.new(it.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 1.0
        me.materials[i] = nm
    me.uv_layers.active = me.uv_layers['detail']
    log(f'light map {name} baked in {time.time() - t:.1f}s')
    return f'{name}.webp'


bake_vertex(vparts)
for g, objs in groups.items():
    bake_texture_group(g, objs)
# two light maps: the plaza/roads, and the sports ground + library (so neither loses resolution)
LIGHT_B = ('sports', 'library')
LIGHT_C = ('garden', 'south')
lp_b = [o for o in lparts if o['src_coll'] in LIGHT_B]
lp_c = [o for o in lparts if o['src_coll'] in LIGHT_C]
lp_a = [o for o in lparts if o not in lp_b and o not in lp_c]
lightmaps = {}
if lp_a:
    lightmaps['lbaked_light'] = bake_light_group(lp_a, 'light')
if lp_b:
    lightmaps['lbaked_light_b'] = bake_light_group(lp_b, 'light_b')
if lp_c:
    lightmaps['lbaked_light_c'] = bake_light_group(lp_c, 'light_c')
lightmap = lightmaps.get('lbaked_light')

# ---------------------------------------------------------------- 4. export
select_only([o for o in sc.objects if o.type == 'MESH'])
glb = os.path.join(OUT, 'scene.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', use_selection=True, export_apply=True,
                          export_extras=True, export_image_format='WEBP', export_image_quality=92,
                          export_vertex_color='ACTIVE', export_all_vertex_colors=False,
                          export_draco_mesh_compression_enable=True,
                          export_draco_mesh_compression_level=6,
                          # default 14-bit positions = ~3 cm steps over a 500 m campus: thin layers
                          # (track on ground, glass on walls) collapse into one plane and z-fight
                          export_draco_position_quantization=20, export_draco_texcoord_quantization=16,
                          export_cameras=False,
                          export_lights=False)
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if o.type == 'MESH')
with open(os.path.join(OUT, 'bake.json'), 'w') as f:
    json.dump({'hdrScale': HDR_SCALE, 'tris': tris, 'lightMap': lightmap, 'lightMaps': lightmaps}, f)
log(f'exported {glb} ({os.path.getsize(glb) / 1e6:.1f} MB, {tris} tris) in {time.time() - t0:.0f}s total')
