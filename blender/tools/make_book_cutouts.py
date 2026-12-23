"""Paper cut-outs for the pop-up book of the web's opening (web/src/book.ts): the campus' own buildings, trees seen
straight from the front, on nothing.

  blender -b out/campus/campus.blend -P blender/tools/make_book_cutouts.py          -> out/book/<name>.png, <name>_win.png
  python blender/tools/make_book_tex.py                                             -> web/public/assets/ui/intro/

<name>_win.png is white where there is window glass (they light up one by one in the winter evening).
"""
import os
import sys
import bpy
from mathutils import Vector

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
sys.path[:0] = [os.path.join(ROOT, 'blender', 'lib')]
from cbuild import setup_cycles  # noqa: E402

OUT = os.path.join(ROOT, 'out', 'book')
os.makedirs(OUT, exist_ok=True)
only = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sc = bpy.context.scene
objs = {o.name: o for o in sc.objects}


def pick(*pre, no=()):
    return [n for n, o in objs.items() if o.type == 'MESH' and n.startswith(pre) and not n.startswith(tuple(no))]


# name: (objects, direction the camera looks (x, y), window [a0, a1] across, [z0, z1], pixels across)
#       across = x for a look along y, y for a look along x
JOBS = {
    'gate': (pick('gate_', 'plaque', 'retract', 'ped_gate', 'door_pedgate', 'guard', 'house', 'wall', 'vestibule', no=('gate_apron',)), (0, 1), (-15, 15), (0, 10.4), 1400),
    'teach': (pick('teach_', 'door_teach_f', no=('teach_in', 'teach_cls', 'teach_east')), (0, 1), (8, 90), (0, 31), 2000),
    'library': (pick('lib_'), (1, 0), (26, 70), (0, 14.5), 1300),
    'stand': (pick('stand_', no=('stand_board',)), (-1, 0), (117, 153.6), (0, 11), 1500),
    'canteen': (pick('canteen_', 'door_canteen', no=('canteen_in', 'canteen_terrace_furn')), (0, -1), (-161, -111), (0, 14.2), 1500),
    'pavilion': (pick('pavilion'), (0, -1), (36.6, 45), (0, 7.6), 700),
    'arch': (pick('garden_arch'), (-1, 0), (179, 195), (0, 8), 900),
    'flag': (pick('flag'), (0, 1), None, None, 700),
}
TREES = {'broad': 'tree_broad_0', 'broad2': 'tree_broad_1', 'ginkgo': 'tree_ginkgo_0', 'cedar': 'tree_cedar_0', 'cherry': 'tree_cherry_0', 'shrub': 'tree_shrub_0'}

# lettering is text / curve objects: whatever of it stands in front of the gate and the canteen
for n, (x0, x1, y0, y1) in {'gate': (-15, 15, -3, 3), 'canteen': (-161, -111, 78, 90)}.items():
    for o in sc.objects:
        if o.type in ('FONT', 'CURVE') and not o.name.startswith(('boiler', 'lane', 'garden')) and x0 < o.matrix_world.translation.x < x1 and y0 < o.matrix_world.translation.y < y1:
            JOBS[n][0].append(o.name)
            print('[book] lettering', n, o.name)
setup_cycles(samples=48, exposure=0)
for o in sc.objects:
    o.hide_render = True
w = bpy.data.worlds.new('book')
sc.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND')
bg.inputs[0].default_value, bg.inputs[1].default_value = (.86, .92, 1, 1), .55
sun = bpy.data.objects.new('book_sun', bpy.data.lights.new('book_sun', 'SUN'))
sun.data.energy, sun.data.angle, sun.data.color = 3.0, .06, (1, .95, .86)
cam = bpy.data.objects.new('book_cam', bpy.data.cameras.new('book_cam'))
cam.data.type = 'ORTHO'
cam.data.clip_end = 2000
for o in (sun, cam):
    sc.collection.objects.link(o)
sc.camera = cam
sc.render.film_transparent = True
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'


def shoot(name, show, look, across, zs, px):
    for o in show:
        o.hide_render = False
    d = Vector((look[0], look[1], 0))
    mid = (across[0] + across[1]) / 2
    p = Vector((mid if look[1] else 0, 0 if look[1] else mid, (zs[0] + zs[1]) / 2))
    if look[0]:
        p.x = sum((o.matrix_world @ Vector(o.bound_box[0])).x for o in show if o.type == 'MESH') / max(1, sum(o.type == 'MESH' for o in show)) if show[0].type == 'MESH' else 0
    else:
        p.y = sum((o.matrix_world @ Vector(o.bound_box[0])).y for o in show if o.type == 'MESH') / max(1, sum(o.type == 'MESH' for o in show)) if show[0].type == 'MESH' else 0
    cam.location = p - d * 300
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    right = d.cross(Vector((0, 0, 1)))
    sun.rotation_euler = (d * 1.0 + right * .75 + Vector((0, 0, -1.0))).to_track_quat('-Z', 'Y').to_euler()
    wd, ht = across[1] - across[0], zs[1] - zs[0]
    cam.data.ortho_scale = max(wd, ht)
    sc.render.resolution_x, sc.render.resolution_y = (px, round(px * ht / wd))
    sc.render.engine = 'CYCLES'
    sc.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    glass = [o for o in show if 'glass' in o.name]
    if glass:
        for o in show:
            o.color = (1, 1, 1, 1) if o in glass else (0, 0, 0, 1)
        sc.render.engine = 'BLENDER_WORKBENCH'
        s = sc.display.shading
        s.light, s.color_type, s.show_shadows, s.show_cavity, s.show_object_outline = 'FLAT', 'OBJECT', False, False, False
        sc.render.filepath = os.path.join(OUT, name + '_win.png')
        bpy.ops.render.render(write_still=True)
    for o in show:
        o.hide_render = True
    print('[book]', name, len(show), 'objects', sc.render.resolution_x, sc.render.resolution_y)


for n, (names, look, across, zs, px) in JOBS.items():
    if only and n not in only:
        continue
    show = [objs[k] for k in names]
    if across is None:
        P = [o.matrix_world @ Vector(c) for o in show for c in o.bound_box]
        across, zs = (min(p.x for p in P) - .3, max(p.x for p in P) + .3), (min(p.z for p in P), max(p.z for p in P) + .2)
        print('[book]', n, across, zs, names)
    shoot(n, show, look, across, zs, px)
for n, c in TREES.items():
    if only and n not in only:
        continue
    col = bpy.data.collections[c]
    e = bpy.data.objects.new('book_' + n, None)
    e.instance_type, e.instance_collection = 'COLLECTION', col
    sc.collection.objects.link(e)
    bpy.context.view_layer.update()
    P = [o.matrix_world @ Vector(q) for o in col.all_objects if o.type == 'MESH' for q in o.bound_box]
    a, z = max(max(abs(p.x) for p in P), .3) * 1.02, max(p.z for p in P) * 1.02
    hid = [o for o in col.all_objects if o.hide_render]
    for o in hid:
        o.hide_render = False
    shoot(n, [e], (0, 1), (-a, a), (0, z), 700)
    print('[book]', n, 'width', round(2 * a, 2), 'height', round(z, 2))
