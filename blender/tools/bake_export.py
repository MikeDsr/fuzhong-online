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
import math
import bpy

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default):
    return ARGS[ARGS.index(name) + 1] if name in ARGS else default


OUT = os.path.abspath(arg('--out', 'web/public/assets/gate'))
# The 教学楼 interior (collection teach_in) is baked and exported on its own (--only teach_in, to
# web/public/assets/teach_in): the web loads it after the campus and draws it only near the building.
# The campus run leaves it out (it stays in the scene for the light, but is neither baked nor exported).
ONLY = arg('--only', '')
SEPARATE = ('teach_in', 'teach_cls', 'canteen_in', 'dorm_', 'gym_in', 'library_in', 'kjg_in')    # collection name prefixes baked on their own (teach_cls_s, teach_cls_n, ...)


def in_part(c):
    """Is collection c baked and exported by this run?"""
    if ONLY:
        return c == ONLY or c.startswith(ONLY + '_')
    return not c.startswith(SEPARATE)
RES = int(arg('--res', '4096'))
SAMPLES = int(arg('--samples', '256'))
HDR_SCALE = 8.0                                   # radiance range stored in [0,1]
if ONLY:
    HDR_SCALE = 2.0      # the interior is dim (lamps + bounce): a smaller range keeps 4x more precision in its darks
DROP_PREFIX = ('cedar_', 'bush_')                 # old placeholder trees (gate scene); campus trees are
                                                  # collection instances: they shade the bake, and the
                                                  # web draws them from assets/trees (instanced)
LIVE_MATS = {'clear_glass', 'chainlink', 'cable', 'glass_dark', 'glass_navy', 'water_bottle',
             'dome_metal', 'gold_leaf', 'school_badge',
             'led_screen', 'led_sign', 'led_sign_blank', 'led_canteen', 'led_gym_n', 'led_gym_s', 'led_kjg', 'door_label'}                    # 教学楼 interior: lit screens, shown unlit at full brightness   # shiny/metal or image-textured: lit live
DENSE_KEYS = ('_tiles', '_wadang', '_hips', '_ridge', '_rafters', 'lattice', 'door_', 'ped_gate',
              'retract_gate', 'stone_balls', 'cone_', 'furniture', 'details', 'house_number',
              'plaque_text', '_txt', 'guard_glass', 'guard_door',
              '_lines', '_goals', '_canopy', '_posts', '_dome', '_frames',
              'fence_', '_truss', '_rails', 'street_lamps', 'flagpoles', 'pingpong', 'garden_benches',
              'balustrade', 'court_gear', 'court_lines', 'garden_fence', 'tap_', 'space_frame', 'lanterns', 'nanmen_retract',
              'pavilion_roof', '_ribs', 'lane_furniture', 'pavilion_couplets', 'pond_lotus',
              'teach_in_fixtures', 'teach_in_slogan', 'teach_in_wall_', 'teach_cls_',
              'canteen_in_fixtures', 'canteen_in_slogan', 'dorm_in_fixtures', 'gym_in_fixtures', 'library_in_fixtures',
              'kjg_in_fixtures')
SPLIT_KEYS = ('canteen_terrace_rails', 'canteen_pipe_rails', 'fence_court_posts')    # campus: see bake_vertex
# (court_pads are large flat quads: a per-vertex bake leaves them black, so they go into the atlas;
#  ground_far gets its own atlas, see GROUPS)
GROUPS = [   # texture-bake groups: (name, predicate) — one atlas each
    ('far', lambda o: o['src'].startswith('ground_far')),     # ground under/around it all (big triangles:
                                                             # a per-vertex bake smeared the wall bases black)
    ('gate', lambda o: o['src_coll'] == 'gate'),
    ('teach', lambda o: o['src_coll'] == 'teach'),           # 教学楼: its own atlas (detail)
    ('library', lambda o: o['src_coll'] == 'library'),       # 佳賢圖書馆 trims, roof, cylinder
    ('sports', lambda o: o['src_coll'] == 'sports'),         # 主席台 body, signpost posts, ...
    ('kjg', lambda o: o['src_coll'] == 'campus_bldg' and o['src'].startswith(('kjg_', 'bld_kejilou_east'))),   # 科技馆 outside and the block beside it: in the one atlas
                                                             # with all other blocks its white bands were too few pixels and baked black
    ('bldg', lambda o: o['src_coll'] == 'campus_bldg'),
    ('garden', lambda o: o['src_coll'] == 'garden'),         # 园子, 锅炉房 lane (garden.py)
    ('gym', lambda o: o['src'] == 'gym'),                    # 体育馆's outside (gym.py): with the rest of the south part in one
                                                             # atlas the bridge's rails got too few pixels and baked black
    ('south', lambda o: o['src_coll'] == 'south'),           # 南门, name stone, bridge, gym terrace (south.py)
    ('ground', lambda o: o['src_coll'] == 'campus_ground'),
    ('teach_in_rooms', lambda o: o['src_coll'] == 'teach_in' and o['src'].startswith('teach_in_room')),
    ('teach_in', lambda o: o['src_coll'] == 'teach_in'),     # 教学楼 interior (--only teach_in)
    ('canteen_in', lambda o: o['src_coll'] == 'canteen_in'), # 餐厅 interior (--only canteen_in)
    ('dorm_fur', lambda o: o['src'] == 'dorm_panels'),       # their lockers, desks, boards (bake_furn.py)
    ('dorm_in', lambda o: o['src_coll'] == 'dorm_in'),       # 1号 / 2号学生公寓 (--only dorm_in)
    ('gym_in', lambda o: o['src_coll'] == 'gym_in'),         # 体育馆 inside (--only gym_in)
    ('library_in', lambda o: o['src_coll'] == 'library_in'), # 图书馆 inside (--only library_in)
    ('kjg_in', lambda o: o['src_coll'] == 'kjg_in'),         # 科技馆 + 小会议厅 inside (--only kjg_in)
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
if not ONLY:     # the interior's lamps light the interior bakes only: the campus bake stays as it was
    for o in sc.objects:
        if o.type == 'LIGHT' and o.name.startswith(SEPARATE):
            o.hide_render = True
else:            # and each interior's bake sees only its own building's lamps (doorlamp_: gym.door, for the campus bake)
    mine = next((p for p in ('canteen_', 'dorm_', 'gym_', 'library_', 'kjg_') if ONLY.startswith(p)), 'teach_')
    for o in sc.objects:
        if o.type == 'LIGHT' and (o.name.startswith('doorlamp_') or o.name.startswith(SEPARATE) and not o.name.startswith(mine)):
            o.hide_render = True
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
meshes = [o for o in sc.objects if o.type == 'MESH' and in_part(o['src_coll'])]


def mat_name(o):
    m = o.active_material
    return m.name.split('.')[0] if m else ''


live = [o for o in meshes if mat_name(o) in LIVE_MATS]
lparts = [o for o in meshes if o not in live and mat_name(o).startswith('detail_')]
vparts = [o for o in meshes if o not in live and o not in lparts and any(k in o['src'] for k in DENSE_KEYS)]
if ONLY in ('library_in', 'kjg_in'):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bake_furn
if ONLY == 'dorm_in':                            # the rooms' panels (lockers, desks, boards) go into an atlas: bake_furn.py
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import bake_furn
    for o in [o for o in vparts if o['src'].startswith('dorm_in_furniture')]:
        n = bake_furn.split_panels(o, 'dorm_panels')
        if n:
            meshes.append(n)
        if not len(o.data.polygons):
            vparts.remove(o)
            meshes.remove(o)
            bpy.data.objects.remove(o, do_unlink=True)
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
sc.view_settings.exposure = -3.0 if HDR_SCALE == 8.0 else -math.log2(HDR_SCALE)   # 2^-3 = 1/8 = 1/HDR_SCALE
sc.view_settings.gamma = 1.0
sc.render.image_settings.file_format = 'WEBP'
sc.render.image_settings.quality = 92


def save_baked(img, path):
    """Write a baked image (radiance / HDR_SCALE, sRGB). The interior (--only) is lit mostly by small lamps and
    bounced light, which stays noisy even with many samples: its images go through Blender's denoiser (OIDN,
    in the compositor) first. The campus bake is saved exactly as before."""
    if not ONLY:
        img.save_render(path, scene=sc)
        return
    r = sc.render
    keep = (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_compositing,
            sc.compositing_node_group)
    t = bpy.data.node_groups.new('bake_denoise', 'CompositorNodeTree')
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    n_img = t.nodes.new('CompositorNodeImage')
    n_img.image = img
    n_dn = t.nodes.new('CompositorNodeDenoise')
    out = t.nodes.new('NodeGroupOutput')
    t.links.new(n_img.outputs['Image'], n_dn.inputs['Image'])
    t.links.new(n_dn.outputs['Image'], out.inputs[0])
    if 'HDR' in n_dn.inputs:
        n_dn.inputs['HDR'].default_value = True
    sc.compositing_node_group = t
    r.use_compositing = True
    r.engine = 'BLENDER_WORKBENCH'                 # the scene itself is not needed: cheapest engine
    r.resolution_x, r.resolution_y = img.size
    r.resolution_percentage = 100
    bpy.ops.render.render()
    bpy.data.images['Render Result'].save_render(path, scene=sc)
    (r.engine, r.resolution_x, r.resolution_y, r.resolution_percentage, r.use_compositing,
     sc.compositing_node_group) = keep
    bpy.data.node_groups.remove(t)
    log(f'denoised {os.path.basename(path)}')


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
    if gname in ('library_in', 'kjg_in', 'kjg'):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import bake_furn
        for o in rest:
            bake_furn.stitch(o)
    tight = ONLY == 'dorm_in' or gname in ('gym', 'kjg')
    gap = 0.0008 if tight else 0.003       # thousands of small islands: 12 px round each left no room for them
    select_only(parts)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=gap, area_weight=0.0,
                             scale_to_bounds=True)
    if tight:
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(margin_method='FRACTION', margin=0.0006, rotate=True, rotate_method='CARDINAL', shape_method='AABB')
    else:
        bpy.ops.uv.pack_islands(margin=gap, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    select_only(parts)
    bs.target = 'IMAGE_TEXTURES'
    bpy.ops.object.bake(type='COMBINED')
    path = os.path.join(OUT, f'{gname}.webp')
    save_baked(img, path)
    baked = bpy.data.images.load(path)
    m = baked_material(f'tbaked_{gname}', baked)
    for o in parts:
        o.data.materials.clear()
        o.data.materials.append(m)
    log(f'texture group {gname} baked in {time.time() - t:.1f}s')


def bake_vertex(objs):
    t = time.time()
    if ONLY:
        # the interior's boxes are big flat faces (whiteboards, door leaves, cabinets): baked at their four
        # corners only, a face takes the dark of the corner it meets the wall at. Split long edges first so
        # the light is sampled every ~0.4 m (the campus run is left as it was).
        import bmesh
        # Not the lettering (screen-wall 崇尚科学/培育英才, the classroom slogan): its glyph faces are thin
        # concave polygons, split they get points inside the strokes / on the wall, baked as black dots.
        for o in objs:
            src = o.get('src', o.name)
            if '_wall_' in src or 'slogan' in src:
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for _ in range(4):
                long = [e for e in bm.edges if e.calc_length() > 0.4]
                if not long:
                    break
                bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
            bm.to_mesh(o.data)
            bm.free()
    else:
        # long thin bars whose ends sit inside posts or against walls: only their end corners were sampled, so the
        # whole bar came out black
        import bmesh
        for o in objs:
            if not o.get('src', o.name).startswith(SPLIT_KEYS):
                continue
            bm = bmesh.new()
            bm.from_mesh(o.data)
            for _ in range(7):
                long = [e for e in bm.edges if e.calc_length() > (0.6 if 'fence' in o.get('src', o.name) else 0.3)]
                if not long:
                    break
                bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
            bm.to_mesh(o.data)
            bm.free()
    mine = [o for o in objs if ONLY == 'dorm_in' and o['src'].startswith('dorm_in_furniture') or
            ONLY in ('library_in', 'kjg_in') and o['src'].startswith((ONLY + '_furniture', ONLY + '_fixtures'))]
    if mine:
        if ONLY == 'dorm_in':
            bake_furn.split_edges(mine)
        near = bake_furn.tree([o for o in meshes if mat_name(o) not in LIVE_MATS])
        hid = {o.name: bake_furn.buried(o, near) for o in mine}
        log(f'buried vertices: {sum(map(len, hid.values()))} of {sum(len(o.data.vertices) for o in mine)}')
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
    for o in mine:
        bake_furn.fill(o, hid[o.name])
        if ONLY != 'dorm_in':
            bake_furn.smooth(o)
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


def bake_light_group(objs, name='light', res=RES):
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
    img = bpy.data.images.new(f'bake_{name}', res, res, alpha=False, float_buffer=True)
    for m in me.materials:
        nt = m.node_tree
        n = nt.nodes.get('BAKE_TARGET') or nt.nodes.new('ShaderNodeTexImage')
        n.name = 'BAKE_TARGET'
        n.image = img
        nt.nodes.active = n
    select_only([o])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    if ONLY in ('library_in', 'kjg_in'):
        bpy.ops.object.mode_set(mode='OBJECT')
        bake_furn.stitch(o)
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
    save_baked(img, path)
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
IN_C = 'wuc_'                                     # the fronts along 五城路 (light_c has the room for them)
PFX = '_in' if ONLY else ''                      # interior light maps: light_in.webp ...
lp_b = [o for o in lparts if o['src_coll'] in LIGHT_B]
lp_c = [o for o in lparts if o['src_coll'] in LIGHT_C or o['src'].startswith(IN_C)]
lp_d = [o for o in lparts if o['src'] in ('gym', 'kjg_tile')]     # 体育馆's brick walls, the 科技馆's panels: a map of their own (they would take half of light_c)
lp_c = [o for o in lp_c if o not in lp_d]
lp_a = [o for o in lparts if o not in lp_b and o not in lp_c and o not in lp_d]
lightmaps = {}
if lp_a:
    lightmaps['lbaked_light' + PFX] = bake_light_group(lp_a, 'light' + PFX)
if lp_b:
    lightmaps['lbaked_light_b' + PFX] = bake_light_group(lp_b, 'light_b' + PFX)
if lp_c:
    lightmaps['lbaked_light_c' + PFX] = bake_light_group(lp_c, 'light_c' + PFX)
if lp_d:
    lightmaps['lbaked_light_d' + PFX] = bake_light_group(lp_d, 'light_d' + PFX, RES * 3 // 4)
lightmap = lightmaps.get('lbaked_light' + PFX)

# ---------------------------------------------------------------- 4. export
keep = set(o.name for o in sc.objects if o.type == 'MESH' and in_part(o.get('src_coll', '')))
# a door split into material parts (glass, frame, handles) must swing as one: parent the parts to
# the part that kept the door's name; the web moves the outermost door_ node
door_parts = {}
for o in sc.objects:
    if o.name in keep and str(o.get('src', '')).startswith('door_'):
        door_parts.setdefault(o['src'], []).append(o)
for src, parts in door_parts.items():
    if len(parts) < 2:
        continue
    head = next((o for o in parts if o.name == src), parts[0])
    for o in parts:
        if o is not head:
            mw = o.matrix_world.copy()
            o.parent = head
            o.matrix_world = mw
select_only([o for o in sc.objects if o.name in keep])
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
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if o.name in keep)
with open(os.path.join(OUT, 'bake.json'), 'w') as f:
    meta = {'hdrScale': HDR_SCALE, 'tris': tris, 'lightMap': lightmap, 'lightMaps': lightmaps}
    if sc.get('courts') and not ONLY:                          # the basketball courts' centres (web: npc/games.ts placeCourts)
        meta['courts'] = json.loads(sc['courts'])
    if ONLY == 'teach_cls' and sc.get('teach_rooms'):          # where the web puts copies of the furniture
        meta['rooms'] = json.loads(sc['teach_rooms'])
        meta['canon'] = json.loads(sc.get('teach_canon', '{}'))   # each variant's room centre (Blender)
        meta['chairs'] = json.loads(sc.get('teach_chairs', '{}'))  # [x, y, z, facing] per variant (web: sit)
        meta['boxes'] = json.loads(sc.get('teach_boxes', '{}'))    # each variant's room box (web: which is which)
    if ONLY == 'teach_in' and sc.get('teach_pianos'):          # the piano bench(es): [x, y, z, facing] (web: play)
        meta['pianos'] = json.loads(sc['teach_pianos'])
    if ONLY == 'canteen_in' and sc.get('canteen_seats'):       # the hall's seats: [x, y, z, facing] (web: sit)
        meta['seats'] = json.loads(sc['canteen_seats'])
    if ONLY == 'gym_in' and sc.get('gym_seats'):               # the stands' seats; where the building stands (gym_plan.world)
        meta['seats'] = json.loads(sc['gym_seats'])
        meta['frame'] = json.loads(sc['gym_frame'])
    for part, key in (('library_in', 'library'), ('kjg_in', 'kjg')):    # their seats and outlines
        if ONLY == part and sc.get(key + '_seats'):
            meta['seats'] = json.loads(sc[key + '_seats'])
            meta['frame'] = json.loads(sc[key + '_frame'])
    if ONLY == 'dorm_in' and sc.get('dorm'):                   # the modules and where the web puts their copies (dorm_in.py)
        meta['dorm'] = json.loads(sc['dorm'])
    json.dump(meta, f)
log(f'exported {glb} ({os.path.getsize(glb) / 1e6:.1f} MB, {tris} tris) in {time.time() - t0:.0f}s total')
