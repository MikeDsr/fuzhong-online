"""教学楼 interior, step 1 (owner 2026-12-18): the 1F lobby (double-height atrium + rear lobby), the corridors of
1F and 2F, the two stairs of the centre block, and one complete classroom on 2F. Built into the campus by
build_campus.py --interior (collection 'teach_in'); without that flag nothing here runs and the campus is
unchanged.

Ground truth
  owner    : classrooms on both sides of the corridor (2026-12-18).
  vlog1    : refs/teach_in/douyin_vlog/ (Douyin, 2026-11): classroom (front wall: 惜时如金 in red, flag, clock,
             split AC and speaker; sliding whiteboards either side of a touch screen; blue dado and wood
             skirting; beige 600 tiles; blue desks with beige steel frames; hanging LED lights; a big picture
             on the back wall; radiators under the windows; brown curtain box), corridor (grey-white wall
             tiles to 1.2 m, mineral-tile ceiling with square panels, green exit signs, 有电危险 box, door with
             a transom), the rear lobby (glass doors, dark red pier beside them).
  vlog2    : refs/teach_in/douyin_vlog2/ (Douyin, 2026-04): the 1F lobby is a double-height atrium behind the
             front doors (t120: the front glass bay seen from inside above the doors), a 2F bridge across its
             south side with a black railing and an LED screen hung on it (t089), stone reliefs high on the
             side walls, honour boards over wooden radiator cabinets, a counter and notice board on the west
             wall, grey fire doors (常闭防火门 / 请保持关闭) into the stairs from the lobby (t117, grid_3); the
             rear lobby (t118): flat ceiling with square lights, red brick piers, a white-framed red screen wall
             with gold calligraphy 崇尚科学 培育英才 (the second line is read from a blurry frame: CHECK with the
             owner), the rear glass doors. Corridors (grid_5, grid_8): red brick pilasters, red-brown skirting
             line, the stair (white walls, tile dado, stainless railing).

GUESSES (no photo): the room layout along the corridors (classroom widths follow the 2.9 m window bays:
three bays = one classroom), where the doors are, the stairs' position and shape (from the staggered landing
windows on the front of the centre block: two flights a floor, a half landing against the front wall), the
under-bridge ceiling, the 2F rooms of the centre block, the teacher's desk, the reliefs (a blank stone
placeholder), the back-wall picture (placeholder), every notice and display board (blank).

Frame: campus/Blender world. Front = north = -Y; +X = west. Classrooms face the board with the windows on
their left: north rooms face east (-X), south rooms face west (+X).
"""
import json
import math
import os
import random
import bmesh
import bpy
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj
import plaza
import sports
import teach_old as TO
from teach_old import FH, Z0, CX, R as BAY_R, CY_F, zf, Face, face_n, surface, exposure, style_holes, _pt, SIDES

Z = Vector((0, 0, 1))

# ------------------------------------------------------------------ plan (metres, GUESS unless noted)
WALL_IN = 0.40           # inner face of the outer walls, measured in from the outer face
PT = 0.20                # partitions
SLAB = 0.15
CEIL_C = 2.95            # corridor: mineral-tile ceiling above the floor (vlog1 t113)
CEIL_R = FH - SLAB       # rooms: under the slab (3.45)
YC0, YC1 = 100.65, 104.25          # corridor, 3.6 m clear (owner 2026-12-18: wider, and 0.5 m further south so
                                   # the stair halls have room in front of their 2F+ doors)
YN, YS = YC0 - PT, YC1 + PT        # room faces of the corridor walls
XE, XW = 15.05, 83.19              # corridor end walls (wall centre lines)
CORE_E, HALL_E, HALL_W, CORE_W = 40.10, 43.80, 2 * CX - 43.80, 58.14
YF, YR = 91.70 + WALL_IN, 112.20 - WALL_IN       # centre block, inner faces of front and rear walls
YWR = 111.90 - WALL_IN                            # wings' rear inner face
DOOR_F, DOOR_R = 91.85, 112.05                    # the glass door walls (teach_old)
Z_LOBBY = zf(1) - SLAB                            # 1F lobby / rear lobby ceiling (3.9)
Z_ATR = zf(6) - SLAB                              # atrium: full height (owner photos), ceiling under the roof
BAY_FLOOR = TO.PORCH_Z[1]                         # lowest ledge inside the front glass bay (5.55)
BAY_LEDGES = [BAY_FLOOR] + [zf(k) for k in range(2, 6)]   # a curved ledge at the foot of each glazing tier
SDOOR1 = (98.25, 99.85)       # 1F stair door: y range in the hall's wall facing the atrium (owner 2026-12-18: in by
                              # the front door, turn left into the stair hall, the stairs ahead, turn left, up)
SDOOR2 = (41.15, 42.75)       # 2F-6F stair doors: x range in the hall's south wall, onto the corridor (owner)
# stairs: two flights of 12 x 150 mm a floor, 280 mm treads, half landing against the front wall
NR, RISE, TREAD = 12, FH / 24, 0.28
SX0, SX1 = CORE_E + PT / 2, HALL_E - PT / 2       # east stair hall (the west one mirrors about CX)
FA, FB = (SX1 - 1.65, SX1), (SX0, SX0 + 1.65)     # up-flight (north, on the atrium side) and the flight back
YL1 = YF + 1.6                                    # half landing y range YF..YL1
YT = YL1 + (NR - 1) * TREAD                       # flights end (96.78)
# classroom door positions
DOOR_W, DOOR_H, TRANSOM_H = 1.0, 2.1, 2.6
CLER = (2.35, 2.85)      # clerestory windows into the corridor (vlog1 t118, vlog2 grid_5 43 s)

# rooms along the corridor, both floors: (x0, x1, kind); the centre block is handled separately
# (owner 2026-12-20: the end rooms are classrooms too; the north-east one is entered from the east stair, whose
# door is in the corridor's north wall there; see 'the rooms beyond' below)
TN0, TN1 = 75.94 + 0.10, 75.94 + 1.10                  # the north-west end classroom's door (east end of its board wall)
ESD = (15.95, 17.10)                                    # the east stair's door from the corridor (all floors;
                                                        # owner: a little west, the landing is wider)
WCP = (17.30, 19.50, 98.35)                             # the toilets' passage west off the stair landing (x0, x1,
                                                        # its south face; the north face is the landing's)
WCE = (18.00, 18.95)                                    # the toilets' entrances, facing across it (curtains)
NORTH = [(XE, 17.30, ('fire', ESD[0], ESD[1])), (17.30, 22.70, 'wall'), (22.70, 31.40, 'class'), (31.40, CORE_E, 'class'),
         (CORE_W, 66.84, 'class'), (66.84, 75.54, 'class'), (75.54, XW, ('tclass', TN0, TN1))]
SOUTH = [(XE, 22.70, 'open'), (22.70, 31.40, 'class'), (31.40, CORE_E, 'class'),
         (CORE_W, 66.84, 'class'), (66.84, 75.54, 'class'), (75.54, XW, 'open')]
YNO = 92.0 + WALL_IN                              # wings' front inner face (2F up; 1F is the arcade)
YLG = 92.0 + 2.6                                  # 1F north rooms: the glass wall behind the arcade (teach_old.loggia)
LOGGIA_X = [(23.1, 39.7), (2 * CX - 39.7, 2 * CX - 23.1)]
# enterable classrooms (owner 2026-12-18: every classroom, 1F-5F, both sides; the 1F north ones behind the
# arcade too): (floor, side, x0, x1). Their walls are built into the interior; the furniture is one shared model
# per variant (collections teach_cls_s / _n / _n1, built in the CANON room) that the web places in every room.
# Variant n1: the 1F north rooms, only 5.85 m deep (glass wall at YLG): three pairs of desks across.
CLASS_X = [(22.70, 31.40), (31.40, CORE_E), (CORE_W, 66.84), (66.84, 75.54)]
ROOMS = [(k, sd, a, b) for k in range(5) for sd in ('S', 'N') for a, b in CLASS_X]
CANON = {'S': (1, 31.40, CORE_E), 'N': (1, 31.40, CORE_E), 'N1': (0, 31.40, CORE_E)}


def _classes():
    """classes.json (make_interior_tex.py): the class in each room, in ROOMS order = the cell of its sign and
    door plate in the atlases tin_esigns / tin_plates (8 columns)."""
    import json
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'classes.json'), encoding='utf-8') as f:
        cl = json.load(f)
    return {(c['floor'], c['side'], round(c['x0'], 2)): i for i, c in enumerate(cl)}, (len(cl) + 7) // 8


CLASS_CELL, CLASS_ROWS = _classes()


def atlas_uv(i, cols, rows):
    """UVs (bottom-left, bottom-right, top-right, top-left) of cell i; image row 0 is the top (v = 1)."""
    c, r = i % cols, i // cols
    u0, u1 = c / cols, (c + 1) / cols
    v0, v1 = 1 - (r + 1) / rows, 1 - r / rows
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def variant(k, side):
    return 'N1' if (k == 0 and side == 'N') else side
PILASTERS = [22.70, 31.40, 40.10, 58.14, 66.84, 75.54]

rng = random.Random(18)


def mx(x):
    return 2 * CX - x


# ------------------------------------------------------------------ materials
def materials(M):
    T = {}
    T['white'] = mat('tin_plaster', (0.68, 0.68, 0.66), rough=0.9, var=0.08, var_scale=2, dark=0.95)
    T['blue'] = mat('tin_dado_blue', (0.13, 0.40, 0.66), rough=0.55)                  # vlog1 t350, t358
    T['skirt_wood'] = mat('tin_skirt_wood', (0.24, 0.11, 0.05), rough=0.5)
    T['skirt_red'] = mat('tin_skirt_red', (0.24, 0.07, 0.04), rough=0.35)             # vlog2 grid_8 326 s
    T['skirt_dark'] = mat('tin_skirt_stone', (0.10, 0.08, 0.07), rough=0.3)
    T['ceil'] = mat('tin_ceiling', (0.74, 0.74, 0.73), rough=0.95)
    T['steel_grey'] = mat('tin_door_grey', (0.42, 0.45, 0.47), rough=0.45, metal=0.2)  # doors, fire doors
    T['frame_grey'] = mat('tin_frame_grey', (0.30, 0.32, 0.33), rough=0.4, metal=0.3)
    T['inox'] = mat('tin_inox', (0.62, 0.63, 0.64), rough=0.25, metal=1.0)
    T['black'] = mat('tin_black', (0.012, 0.012, 0.014), rough=0.35)
    T['screen_off'] = mat('tin_screen_off', (0.01, 0.012, 0.016), rough=0.08, spec=0.7)
    T['alu'] = mat('tin_alu', (0.55, 0.56, 0.57), rough=0.3, metal=0.8)
    T['board'] = mat('tin_whiteboard', (0.80, 0.81, 0.80), rough=0.15)
    T['red'] = mat('tin_slogan_red', (0.55, 0.015, 0.015), rough=0.5)
    T['pelmet'] = mat('tin_pelmet', (0.30, 0.12, 0.04), rough=0.5)
    T['curtain'] = mat('tin_curtain', (0.50, 0.40, 0.28), rough=0.95)
    T['radiator'] = mat('tin_radiator', (0.45, 0.45, 0.44), rough=0.5, metal=0.3)
    T['desk_top'] = mat('tin_desk_blue', (0.06, 0.30, 0.66), rough=0.45)               # vlog1 t358
    T['desk_edge'] = mat('tin_desk_edge', (0.30, 0.15, 0.06), rough=0.5)
    T['desk_body'] = mat('tin_desk_body', (0.50, 0.48, 0.42), rough=0.5, metal=0.2)
    T['chair'] = mat('tin_chair_blue', (0.07, 0.32, 0.68), rough=0.5)
    T['cabinet'] = mat('tin_cabinet', (0.72, 0.72, 0.70), rough=0.4)
    T['wood'] = mat('tin_wood', (0.30, 0.13, 0.05), rough=0.45)                        # radiator cabinets
    T['grille'] = mat('tin_grille', (0.80, 0.80, 0.78), rough=0.5)
    T['plate_blue'] = mat('tin_plate_blue', (0.03, 0.12, 0.40), rough=0.4)
    T['glassblock'] = mat('tin_glassblock', (0.55, 0.62, 0.66), rough=0.3)             # frosted transoms
    T['door_win'] = mat('tin_door_window', (0.20, 0.24, 0.27), rough=0.1, spec=0.8)
    T['lamp'] = mat('tin_lamp', (0.95, 0.96, 1.0), emit=9.0)
    T['lamp_body'] = mat('tin_lamp_body', (0.75, 0.75, 0.74), rough=0.5)
    T['exit_emit'] = mat('tin_exit_glow', (0.15, 0.8, 0.35), emit=2.0)
    T['vermilion'] = mat('tin_vermilion', (0.42, 0.075, 0.03), rough=0.45)            # screen wall panel
    T['stone_white'] = mat('tin_stone_white', (0.72, 0.71, 0.68), rough=0.4, var=0.15, var_scale=6)
    T['granite_black'] = mat('tin_granite_black', (0.03, 0.03, 0.032), rough=0.25)
    T['gold'] = M.get('gold') or bpy.data.materials.get('gold_leaf') or mat('gold_leaf', (0.86, 0.6, 0.22), metal=1.0, rough=0.3)
    T['clear'] = bpy.data.materials.get('clear_glass') or mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02,
                                                                transmission=1.0)
    T['book'] = [mat(f'tin_book_{i}', c, rough=0.75) for i, c in enumerate(
        [(0.78, 0.78, 0.75), (0.82, 0.80, 0.74), (0.72, 0.72, 0.70), (0.80, 0.79, 0.77), (0.35, 0.55, 0.75),
         (0.75, 0.62, 0.35), (0.62, 0.30, 0.28), (0.40, 0.62, 0.48)])]
    T['bottle'] = mat('tin_bottle', (0.30, 0.55, 0.45), rough=0.3)
    T['bottle2'] = mat('tin_bottle2', (0.75, 0.75, 0.78), rough=0.25)
    T['pcase'] = mat('tin_pencilcase', (0.20, 0.22, 0.28), rough=0.6)
    T['bin'] = mat('tin_bin', (0.06, 0.06, 0.07), rough=0.5)
    T['water'] = mat('tin_water_barrel', (0.10, 0.35, 0.70), rough=0.15)
    T['fire_red'] = mat('tin_fire_red', (0.55, 0.03, 0.02), rough=0.35, metal=0.3)
    T['nosing'] = mat('tin_nosing', (0.10, 0.10, 0.10), rough=0.6)
    T['green_tape'] = mat('tin_green_tape', (0.05, 0.40, 0.12), rough=0.6)
    T['mullion_dark'] = mat('tin_mullion_dark', (0.035, 0.037, 0.04), rough=0.45, metal=0.4)
    # the grand piano in the rear lobby (owner 2026-12-21)
    T['piano_black'] = mat('tin_piano_black', (0.006, 0.006, 0.007), rough=0.06)
    T['key_white'] = mat('tin_key_white', (0.86, 0.85, 0.81), rough=0.18)
    T['spruce'] = mat('tin_spruce', (0.62, 0.44, 0.24), rough=0.45, var=0.1, var_scale=30)
    T['felt_red'] = mat('tin_felt_red', (0.30, 0.02, 0.03), rough=0.95)
    T['copper'] = mat('tin_copper', (0.62, 0.34, 0.16), rough=0.3, metal=1.0)
    for k, size, rough in (('floor_beige', 2.4, 0.4), ('floor_grey', 2.4, 0.25), ('wtile', 2.4, 0.3),
                           ('ceil', 2.4, 0.95), ('marble', 3.2, 0.22), ('terrazzo', 1.0, 0.35),
                           ('brick', 1.26, 0.7)):
        plaza.TEX_SIZE[f'tin_{k}'] = size
        T[k] = plaza.detail_mat(f'tin_{k}', rough)
    return T


def led_mat(name, tex, strength):
    """A lit screen: the picture glows (Cycles: lights its surroundings a little); in the web it is a 'live'
    material shown unlit at full brightness (bake_export LIVE_MATS, world.ts)."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 0.22
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'detail'
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.join(plaza.TEX, f'{tex}.png'), check_existing=True)
    im.extension = 'EXTEND'
    nt.links.new(uv.outputs['UV'], im.inputs['Vector'])
    nt.links.new(im.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(im.outputs['Color'], bsdf.inputs['Emission Color'])
    bsdf.inputs['Emission Strength'].default_value = strength
    return m


def screen_quad(K, key, tex, strength, axis, c, side, tc, hw, z0, z1, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
    """Glowing picture quad (pic() geometry) in its own object <prefix>_<key>."""
    mb = K.pics.get(key)
    if mb is None:
        mb = K.pics[key] = MB(f'{K.prefix}_{key}', [led_mat(key, tex, strength)], K.C)
    tl = tc + side * hw if axis == 'x' else tc - side * hw
    tr = 2 * tc - tl
    P3 = [Vector((t, c, z)) if axis == 'x' else Vector((c, t, z)) for t, z in ((tl, z0), (tr, z0), (tr, z1), (tl, z1))]
    n = Vector((0, side, 0)) if axis == 'x' else Vector((side, 0, 0))
    uvs = list(uvs)
    if (P3[1] - P3[0]).cross(P3[2] - P3[0]).dot(n) < 0:
        P3 = [P3[1], P3[0], P3[3], P3[2]]
        uvs = [uvs[1], uvs[0], uvs[3], uvs[2]]
    sports.quad_uv(mb, P3, uvs)


PLAIN = ['white', 'blue', 'skirt_wood', 'skirt_red', 'skirt_dark', 'ceil', 'steel_grey', 'frame_grey', 'inox',
         'black', 'screen_off', 'alu', 'board', 'red', 'pelmet', 'curtain', 'radiator', 'cabinet', 'wood',
         'grille', 'plate_blue', 'glassblock', 'door_win', 'lamp', 'lamp_body', 'exit_emit', 'vermilion',
         'stone_white', 'granite_black', 'gold', 'clear', 'desk_top', 'desk_edge', 'desk_body', 'chair',
         'bottle', 'bottle2', 'pcase', 'bin', 'water', 'fire_red', 'nosing', 'green_tape', 'mullion_dark',
         'piano_black', 'key_white', 'spruce', 'felt_red', 'copper']
DETAIL = ['floor_beige', 'floor_grey', 'wtile', 'ceil', 'marble', 'terrazzo', 'brick']
# wall finishes, heights above the floor
B_CORR = [(0.0, 0.10, 'skirt_red'), (0.10, 1.20, 'wtile'), (1.20, 99, 'white')]
B_CLASS = [(0.0, 0.08, 'skirt_wood'), (0.08, 1.15, 'blue'), (1.15, 99, 'white')]
B_LOBBY = [(0.0, 0.12, 'skirt_dark'), (0.12, 99, 'white')]


# Lights for the interior bakes: the lamp faces glow, these do the lighting (cleaner in Cycles than emitters).
# Powers in Blender W, set from renders at the web's indoor exposure (bright daytime school interior, owner
# 2026-12-18). The campus bake hides them (bake_export.py): the exterior stays as it was.
P_CORR, P_ROOM, P_LOBBY, P_ATR, P_STAIR, P_BOARD = 30.0, 18.0, 25.0, 40.0, 20.0, 8.0
LAMP_RGB = (1.0, 0.97, 0.93)                       # ~4500 K white
_nl = [0]


def area_light(C, prefix, loc, sx, sy, power, disk=False, rot=(0.0, 0.0, 0.0), point=False):
    _nl[0] += 1
    name = f'{prefix}_light_{_nl[0]}'
    if point:
        ld = bpy.data.lights.new(name, 'POINT')
        ld.shadow_soft_size = sx
    else:
        ld = bpy.data.lights.new(name, 'AREA')
        ld.shape = 'DISK' if disk else 'RECTANGLE'
        ld.size, ld.size_y = sx, sy
    ld.energy = power
    ld.color = LAMP_RGB
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    C.objects.link(ob)
    return ob


class Kit:
    """One MB per family: plain materials (atlas bake later), each tiling detail texture on its own (light
    map + sharp texture in the web), furniture (vertex bake), pictures (0..1 UVs)."""

    def __init__(self, T, C, prefix='teach_in'):
        self.T, self.C, self.prefix = T, C, prefix
        self.walls = MB(f'{prefix}_walls', [T[k] for k in PLAIN], C)
        self.det = {k: MB(f'{prefix}_{k}', [T[k]], C) for k in DETAIL}
        self.furn = MB(f'{prefix}_furniture', [T[k] for k in PLAIN] + T['book'] + [T['floor_beige']], C)
        self.fix = MB(f'{prefix}_fixtures', [T[k] for k in PLAIN], C)
        self.pics = {}
        self.ya = self.yb = None                      # furniture kits: room extent, corridor -> window wall
        self.chairs = None                            # furniture kits: [x, y, z, facing] of every chair (web: sit)

    def put(self, key):
        if key in self.det:
            return self.det[key], 0
        return self.walls, PLAIN.index(key)

    def pi(self, key):
        return PLAIN.index(key)

    def pic(self, tex):
        if tex not in self.pics:
            self.pics[tex] = MB(f'{self.prefix}_pic_{tex}', [sports.panel_mat(tex)], self.C)
        return self.pics[tex]

    def finish(self):
        for k, mb in self.det.items():
            plaza.detail_uv(mb)
        obs = []
        for mb in [self.walls, self.fix, *self.det.values(), *self.pics.values()]:
            obs.append(mb.finish(recalc=False))
        obs.append(self.furn.finish(recalc=False))
        return [o for o in obs if o is not None]


# ------------------------------------------------------------------ primitives
def rect_h(mb, x0, y0, x1, y1, z, up, mi=0):
    face_n(mb, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], Z if up else -Z, mi)


def hbox(mb, x0, y0, z0, x1, y1, z1, mi=0):
    mb.box(min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), mi)


def lbox(mb, o, ang, lo, hi, mi=0):
    """Box lo..hi in a local frame at origin o (x, y, z) turned by ang about Z."""
    lo, hi = Vector(lo), Vector(hi)
    M = (Matrix.Translation(o) @ Matrix.Rotation(ang, 4, 'Z') @ Matrix.Translation((lo + hi) / 2)
         @ Matrix.Diagonal((*(hi - lo), 1)))
    mb.boxm(M, mi)


def wall_face(K, axis, c, side, t0, t1, z0, z1, holes, bands, zbase):
    """Face of a wall: axis 'x' = runs along x at y = c, 'y' = along y at x = c; side +-1 = the face normal
    (+-y or +-x). holes: [(t0, t1, z0, z1)] world. bands: [(h0, h1, key)] above zbase."""
    n = Vector((0, side, 0)) if axis == 'x' else Vector((side, 0, 0))
    F = Face(n, n.dot(Vector((0, c, 0)) if axis == 'x' else Vector((c, 0, 0))))

    def A(t):
        return F.a_of(t, c) if axis == 'x' else F.a_of(c, t)
    a0, a1 = sorted((A(t0), A(t1)))
    hs = []
    for h in holes:
        p, q = sorted((A(h[0]), A(h[1])))
        hs.append(dict(a0=p, a1=q, z0=h[2], z1=h[3]))
    for b0, b1, key in bands:
        za, zb = max(z0, zbase + b0), min(z1, zbase + b1)
        if zb - za > 1e-4:
            mb, i = K.put(key)
            surface(mb, F, a0, a1, za, zb, hs, i, d=0.0, nrm=F.n)


BOXES = [dict(id=i, x0=x0, x1=x1, y0=y0, y1=y1, floors=nf, tag=tag, h=zf(nf))
         for i, x0, x1, y0, y1, nf, tag in TO.BOXES]
BOXD = {b['id']: b for b in BOXES}


def outer_holes(bid, side):
    """The openings of one outer wall, exactly as teach_old.build() makes them, and its Face."""
    b = BOXD[bid]
    n, _, _ = SIDES[side]
    F = Face(n, Vector(n).dot(Vector((*_pt(b, side, 0.0), 0))))
    st = TO.rng.getstate()
    out = []
    for t0, t1, cv in exposure(BOXES, b, side):
        if cv >= b['h'] - 1e-6:
            continue
        pa, pb = F.a_of(*_pt(b, side, t0)), F.a_of(*_pt(b, side, t1))
        a0, a1 = min(pa, pb), max(pa, pb)
        hs, ex = style_holes(b, side, a0, a1, cv)
        if b['tag'] == 'o4' and side in 'NS':        # no windows where 和平门路 runs under it (as teach_old.build)
            hs, ex = TO.passage_cut(side, hs, ex, b['y1'] - b['y0'])
            hs = [q for q in hs if q['kind'] != 'passage']
        out += [q for q in hs if q['a0'] >= a0 - 1e-6 and q['a1'] <= a1 + 1e-6 and q['z0'] >= cv]
    TO.rng.setstate(st)
    return F, out


def inner_wall(K, bid, side, t0, t1, z0, z1, bands, zbase, sill_boards=None, extra=()):
    """Inside face of an outer wall over world range t0..t1 (x for N/S walls, y for E/W), WALL_IN behind the
    outer face, with the outer openings cut through and their inner reveals."""
    b = BOXD[bid]
    F, holes = outer_holes(bid, side)
    holes = holes + list(extra)
    a0, a1 = sorted((F.a_of(*_pt(b, side, t0)), F.a_of(*_pt(b, side, t1))))
    for b0, b1, key in bands:
        za, zb = max(z0, zbase + b0), min(z1, zbase + b1)
        if zb - za > 1e-4:
            mb, i = K.put(key)
            surface(mb, F, a0, a1, za, zb, holes, i, d=WALL_IN, nrm=-F.n)
    wmb, wi = K.walls, K.pi('white')
    for h in holes:
        if h['a0'] < a0 - 1e-6 or h['a1'] > a1 + 1e-6:
            continue
        za, zb = max(h['z0'], z0), min(h['z1'], z1)
        if zb - za < 1e-4:
            continue
        d0, d1 = h['d'], WALL_IN
        if d1 - d0 < 1e-4:
            continue
        face_n(wmb, [F.P(h['a0'], za, d0), F.P(h['a0'], zb, d0), F.P(h['a0'], zb, d1), F.P(h['a0'], za, d1)], F.u, wi)
        face_n(wmb, [F.P(h['a1'], za, d0), F.P(h['a1'], zb, d0), F.P(h['a1'], zb, d1), F.P(h['a1'], za, d1)], -F.u, wi)
        if h['z1'] <= z1 + 1e-6:
            z = h['z1']
            face_n(wmb, [F.P(h['a0'], z, d0), F.P(h['a1'], z, d0), F.P(h['a1'], z, d1), F.P(h['a0'], z, d1)], -Z, wi)
        if h['z0'] >= z0 - 1e-6:
            z = h['z0']
            if sill_boards and h['kind'] in ('win', 'navy'):
                key, ext = sill_boards
                TO.box(K.fix, F.P(h['a0'] - 0.03, z - 0.035, d0 + 0.02), F.P(h['a1'] + 0.03, z, d1 + ext), K.pi(key))
            elif h['kind'] != 'door':
                face_n(wmb, [F.P(h['a0'], z, d0), F.P(h['a1'], z, d0), F.P(h['a1'], z, d1), F.P(h['a0'], z, d1)], Z, wi)
    return F, holes


# ------------------------------------------------------------------ doors, signs
def label_mat():
    """The yellow fire-door label printed on a leaf: a 'live' textured material, so it stays on the leaf when
    the leaf swings (a baked picture would stay behind in the doorway and block it)."""
    if 'door_label' in bpy.data.materials:
        return bpy.data.materials['door_label']
    m = bpy.data.materials.new('door_label')
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Roughness'].default_value = 0.5
    uv = nt.nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'detail'
    im = nt.nodes.new('ShaderNodeTexImage')
    im.image = bpy.data.images.load(os.path.join(plaza.TEX, 'tin_firesign.png'), check_existing=True)
    nt.links.new(uv.outputs['UV'], im.inputs['Vector'])
    nt.links.new(im.outputs['Color'], bsdf.inputs['Base Color'])
    return m


def door_set(K, axis, c, t0, t1, zb, kind='single', transom=True, name=None, swing=90.0, hinge_lo=True,
             vision='frosted', both=True, label_side=0):
    """Door in a PT-thick wall centred on line c (axis as wall_face), opening t0..t1 from floor zb: steel
    frame filling the reveals, grey leaf (vlog1 t113, vlog2 grid_8 322-324 s), a frosted transom panel
    over it. name: make the leaf an interactive door_ object (origin on the hinge). swing > 0: the leaves
    open toward +y for a wall along x, toward -x for a wall along y (door_swing turns about +Z)."""
    T = K.T
    fr, fi = K.fix, K.pi('frame_grey')
    top = zb + (TRANSOM_H if transom else DOOR_H)
    w = 0.06
    e = PT / 2 + 0.015

    def B(p0, p1, q0, q1, z0, z1, mb, mi):          # p along the wall, q across
        if axis == 'x':
            hbox(mb, p0, c + q0, z0, p1, c + q1, z1, mi)
        else:
            hbox(mb, c + q0, p0, z0, c + q1, p1, z1, mi)
    B(t0, t0 + w, -e, e, zb, top, fr, fi)
    B(t1 - w, t1, -e, e, zb, top, fr, fi)
    B(t0 + w, t1 - w, -e, e, zb, zb + 0.008, fr, fi)                  # threshold
    B(t0 + w, t1 - w, -e, e, top - w, top, fr, fi)
    if transom:                                      # a grid of small frosted panes (vlog1 t113, t114)
        B(t0 + w, t1 - w, -e, e, zb + DOOR_H, zb + DOOR_H + w, fr, fi)
        B(t0 + w, t1 - w, -0.012, 0.012, zb + DOOR_H + w, top - w, fr, K.pi('glassblock'))
        za, zt = zb + DOOR_H + w, top - w
        nc = max(2, round((t1 - t0 - 2 * w) / 0.15))
        for i in range(1, nc):
            p = t0 + w + (t1 - t0 - 2 * w) * i / nc
            B(p - 0.008, p + 0.008, -0.03, 0.03, za, zt, fr, fi)
        for j in range(1, 3):
            z = za + (zt - za) * j / 3
            B(t0 + w, t1 - w, -0.03, 0.03, z - 0.008, z + 0.008, fr, fi)
    leaves = [(t0 + w, t1 - w, hinge_lo)] if kind == 'single' else \
        [(t0 + w, (t0 + t1) / 2, True), ((t0 + t1) / 2, t1 - w, False)]
    for i, (p0, p1, lo) in enumerate(leaves):
        mb = MB(f'{name}_{i}', [T[k] for k in PLAIN] + [label_mat()], K.C) if name else K.fix
        if label_side:                               # 常闭防火门 label on the leaf (vlog2 grid_3 92 s)
            m_, hw_ = (p0 + p1) / 2, 0.16
            if name:
                q = label_side * 0.0315
                tl = m_ + label_side * hw_ if axis == 'x' else m_ - label_side * hw_
                tr = 2 * m_ - tl
                pts = [(tl, zb + 1.30), (tr, zb + 1.30), (tr, zb + 1.54), (tl, zb + 1.54)]
                P3 = [Vector((t, c + q, z)) if axis == 'x' else Vector((c + q, t, z)) for t, z in pts]
                nv = Vector((0, label_side, 0)) if axis == 'x' else Vector((label_side, 0, 0))
                if (P3[1] - P3[0]).cross(P3[2] - P3[0]).dot(nv) < 0:
                    P3 = [P3[1], P3[0], P3[3], P3[2]]
                sports.quad_uv(mb, P3, [(0, 0), (1, 0), (1, 1), (0, 1)], len(PLAIN))
            else:
                pic(K, 'tin_firesign', axis, c + label_side * 0.0315, label_side, m_, hw_, zb + 1.30, zb + 1.54)
        B(p0 + 0.003, p1 - 0.003, -0.022, 0.022, zb + 0.01, zb + DOOR_H - 0.004, mb, K.pi('steel_grey'))
        wv = p1 - p0
        # pressed steel leaf: a raised moulding round an upper and a lower panel on both faces (vlog1 t356)
        for q0, q1 in ((0.022, 0.030), (-0.030, -0.022)):
            for za_, zt_ in ((zb + 0.18, zb + 0.95), (zb + 1.12, zb + DOOR_H - 0.16)):
                a_, b_ = p0 + 0.11, p1 - 0.11
                if b_ - a_ < 0.2:
                    continue
                B(a_, b_, q0, q1, za_, za_ + 0.025, mb, K.pi('frame_grey'))
                B(a_, b_, q0, q1, zt_ - 0.025, zt_, mb, K.pi('frame_grey'))
                B(a_, a_ + 0.025, q0, q1, za_ + 0.025, zt_ - 0.025, mb, K.pi('frame_grey'))
                B(b_ - 0.025, b_, q0, q1, za_ + 0.025, zt_ - 0.025, mb, K.pi('frame_grey'))
        if vision:                                   # small window high in the leaf
            vm = K.pi('clear' if vision == 'clear' else 'door_win')
            m0 = p0 + wv * 0.35
            B(m0, m0 + 0.22, -0.026, 0.026, zb + 1.35, zb + 1.75, mb, vm)
        h = p1 - 0.09 if lo else p0 + 0.09             # lever handles on both faces
        for sg in (-1, 1):
            B(h - 0.012, h + 0.012, sg * 0.024, sg * 0.05, zb + 0.98, zb + 1.02, mb, K.pi('inox'))
            hh = h - 0.11 if lo else h + 0.11
            B(min(h, hh), max(h, hh), sg * 0.045, sg * 0.06, zb + 0.985, zb + 1.015, mb, K.pi('inox'))
        if name:
            ob = mb.finish(recalc=False)
            hx = p0 if lo else p1
            hinge = Vector((hx, c, zb)) if axis == 'x' else Vector((c, hx, zb))
            ob.data.transform(Matrix.Translation(-hinge))
            ob.location = hinge
            ob['door_swing'] = swing if lo else -swing


def fire_door(K, axis, c, t0, t1, zb, face_side, name=None, swing=90.0):
    """Grey steel double fire door with raised panel lines and the yellow label (vlog2 grid_3 92 s).
    swing > 0 opens the leaves toward +y (axis 'x') or -x (axis 'y'), see door_set."""
    door_set(K, axis, c, t0, t1, zb, kind='double', transom=False, name=name, vision=None, swing=swing,
             label_side=face_side)


def _pic_quad(K, tex, axis, c, pts, side, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
    """Picture on a wall plane: pts [(t, z)] counter-clockwise as seen from the side it faces."""
    mb = K.pic(tex)
    P3 = [Vector((t, c, z)) if axis == 'x' else Vector((c, t, z)) for t, z in pts]
    n = Vector((0, side, 0)) if axis == 'x' else Vector((side, 0, 0))
    fn = (P3[1] - P3[0]).cross(P3[2] - P3[0])
    if fn.dot(n) < 0:                               # seen from the other side: mirror the order
        P3 = [P3[1], P3[0], P3[3], P3[2]]
    sports.quad_uv(mb, P3, list(uvs))


def pic(K, tex, axis, c, side, tc, hw, z0, z1):
    """Picture centred at tc (along the wall), half width hw, on a wall plane facing side (+-y for axis 'x',
    +-x for axis 'y'), the right way round as seen from that side."""
    tl = tc + side * hw if axis == 'x' else tc - side * hw      # the viewer's left
    tr = 2 * tc - tl
    _pic_quad(K, tex, axis, c, [(tl, z0), (tr, z0), (tr, z1), (tl, z1)], side)


def exit_sign(K, x, y, z_ceil, along='x'):
    """Hanging green exit sign, both faces lit (vlog1 t113)."""
    w, h = 0.36, 0.13
    fx = K.fix
    if along == 'x':                                # faces +-x
        hbox(fx, x - 0.02, y - w / 2, z_ceil - 0.25 - h, x + 0.02, y + w / 2, z_ceil - 0.25, K.pi('exit_emit'))
        fx.cyl((x, y, z_ceil - 0.25), (x, y, z_ceil), 0.006, mat=K.pi('inox'), seg=6)
        for sg in (-1, 1):
            pic(K, 'tin_exit', 'y', x + sg * 0.025, sg, y, w / 2 - 0.01, z_ceil - 0.25 - h + 0.01, z_ceil - 0.26)
    else:
        hbox(fx, x - w / 2, y - 0.02, z_ceil - 0.25 - h, x + w / 2, y + 0.02, z_ceil - 0.25, K.pi('exit_emit'))
        fx.cyl((x, y, z_ceil - 0.25), (x, y, z_ceil), 0.006, mat=K.pi('inox'), seg=6)
        for sg in (-1, 1):
            pic(K, 'tin_exit', 'x', y + sg * 0.025, sg, x, w / 2 - 0.01, z_ceil - 0.25 - h + 0.01, z_ceil - 0.26)


# ------------------------------------------------------------------ corridor
def class_doors(x0, x1, side):
    """Front and back door ranges of a classroom x0..x1 (wall centre lines). North rooms face east (board
    at x0), south rooms west (board at x1)."""
    i0, i1 = x0 + PT / 2, x1 - PT / 2
    near0 = (i0 + 0.40, i0 + 0.40 + DOOR_W)
    near1 = (i1 - 0.40 - DOOR_W, i1 - 0.40)
    return (near0, near1) if side == 'N' else (near1, near0)       # (front, back)


def corridor_floor(K, k, rooms_n, rooms_s, xa=XE + PT / 2, xb=XW - PT / 2, ends='single', pilasters=True,
                   yc0=YC0, yc1=YC1):
    """One floor of the corridor xa..xb (y yc0..yc1): both walls with doors and their dressing, end walls.
    rooms_*: [(x0, x1, kind)] — kind 'class', 'open', 'room', 'room2', ('open_to', z_top) for a full
    opening, ('fire', t0, t1) for a stair door built elsewhere, ('tclass', t0, t1) the one door of a classroom
    whose board is on this wall, ('office', t0, t1) a plain office door, anything else: plain wall.
    ends: one kind for both ends or (east, west): 'single', 'double' (shut doors), 'none' (a wall), 'open' (no
    wall), ('fire', name) / ('door', name) a double fire door / a single door that opens away from the corridor."""
    zb = zf(k)
    zc = zb + CEIL_C
    for side, rooms, yw, sg in (('N', rooms_n, yc0, 1), ('S', rooms_s, yc1, -1)):
        holes = []
        for x0, x1, kind in rooms:
            if kind in ('class', 'open'):
                fd, bd = class_doors(x0, x1, side)
                for d in (fd, bd):
                    holes.append((d[0], d[1], zb, zb + TRANSOM_H))
                    door_set(K, 'x', yw - sg * PT / 2, d[0], d[1], zb,
                             name=(f'door_tin_c{k}{side.lower()}{int(x0)}_{"f" if d is fd else "b"}'
                                   if kind == 'open' else None),
                             vision='clear' if kind == 'open' else 'frosted', hinge_lo=(d[0] < (x0 + x1) / 2),
                             swing=-90.0 if side == 'N' else 90.0)          # into the room
                # clerestory windows between the doors (vlog1 t118, vlog2 grid_5 43 s)
                c0, c1 = sorted((fd[1] if fd[0] < bd[0] else bd[1], bd[0] if fd[0] < bd[0] else fd[0]))
                c0, c1 = c0 + 0.6, c1 - 0.6
                holes.append((c0, c1, zb + CLER[0], zb + CLER[1]))
                clerestory(K, yw - sg * PT / 2, c0, c1, zb, clear=(kind == 'open'))
                corridor_dressing(K, side, yw, sg, x0, x1, fd, bd, zb, k)
            elif kind == 'room':
                m = (x0 + x1) / 2
                holes.append((m - DOOR_W / 2, m + DOOR_W / 2, zb, zb + TRANSOM_H))
                door_set(K, 'x', yw - sg * PT / 2, m - DOOR_W / 2, m + DOOR_W / 2, zb)
            elif kind == 'room2':                     # centre block 2F-6F: the office's two doors (B, GUESS)
                for i, m in enumerate((x0 + 4.5, x1 - 4.5)):
                    holes.append((m - DOOR_W / 2, m + DOOR_W / 2, zb, zb + TRANSOM_H))
                    door_set(K, 'x', yw - sg * PT / 2, m - DOOR_W / 2, m + DOOR_W / 2, zb, name=f'door_tin_o{k}_{i}',
                             hinge_lo=(i == 0), swing=-90.0 if side == 'N' else 90.0)
            elif isinstance(kind, tuple) and kind[0] in ('tclass', 'office'):
                t0, t1 = kind[1], kind[2]
                holes.append((t0, t1, zb, zb + TRANSOM_H))
                nm = (f'door_tin_c{k}{side.lower()}{int(x0)}_f' if kind[0] == 'tclass' else
                      f'door_tin_o{k}{side.lower()}{int(x0)}')
                door_set(K, 'x', yw - sg * PT / 2, t0, t1, zb, name=nm, vision='clear' if kind[0] == 'tclass' else 'frosted',
                         hinge_lo=(t0 < (x0 + x1) / 2), swing=-90.0 if side == 'N' else 90.0)
                if kind[0] == 'tclass':
                    corridor_dressing(K, side, yw, sg, x0, x1, (t0, t1), (t0, t1), zb, k)
            elif isinstance(kind, tuple) and kind[0] == 'open_to':
                holes.append((x0, x1, zb - 1, zb + kind[1]))
            elif isinstance(kind, tuple) and kind[0] == 'fire':
                holes.append((kind[1], kind[2], zb, zb + DOOR_H))
        wall_face(K, 'x', yw, sg, xa, xb, zb, zc, holes, B_CORR, zb)
    # ends
    ym = (yc0 + yc1) / 2
    for (xw, sg), end in zip(((xa, 1), (xb, -1)), ends if isinstance(ends, tuple) else (ends, ends)):
        kind = end[0] if isinstance(end, tuple) else end
        if kind == 'open':
            continue
        if kind == 'none':
            wall_face(K, 'y', xw, sg, yc0, yc1, zb, zc, [], B_CORR, zb)
            exit_sign(K, xw + sg * 0.8, ym, zc)
            continue
        hw = DOOR_W / 2 if kind in ('single', 'door') else 0.8
        h = (ym - hw, ym + hw, zb, zb + (TRANSOM_H if kind in ('single', 'door') else DOOR_H))
        wall_face(K, 'y', xw, sg, yc0, yc1, zb, zc, [h], B_CORR, zb)
        if kind == 'single':
            door_set(K, 'y', xw - sg * PT / 2, h[0], h[1], zb)
        elif kind == 'door':
            door_set(K, 'y', xw - sg * PT / 2, h[0], h[1], zb, name=end[1], swing=90.0 * sg)
        elif kind == 'fire':
            fire_door(K, 'y', xw - sg * PT / 2, h[0], h[1], zb, sg, name=end[1], swing=90.0 * sg)
        else:
            fire_door(K, 'y', xw - sg * PT / 2, h[0], h[1], zb, sg)
        exit_sign(K, xw + sg * 0.8, ym, zc)
    # brick pilasters on both walls (vlog2 grid_5 42-43 s)
    for x in (PILASTERS if pilasters else []):
        for yw, sg in ((yc0, 1), (yc1, -1)):
            if k == 0 and CORE_E - 0.1 <= x <= CORE_W + 0.1:
                continue
            mb = K.det['brick']
            hbox(mb, x - 0.25, yw, zb, x + 0.25, yw + sg * 0.12, zc, 0)


def corridor_ceiling(K, k, x0, x1, yc0=YC0, yc1=YC1):
    zb = zf(k)
    zc = zb + CEIL_C
    rect_h(K.det['floor_grey'], x0, yc0, x1, yc1, zb, True)
    rect_h(K.det['ceil'], x0, yc0, x1, yc1, zc, False)
    x = x0 + 1.8
    ym = (yc0 + yc1) / 2
    while x < x1 - 0.5:                               # square LED panels (vlog1 t113)
        hbox(K.fix, x - 0.29, ym - 0.29, zc - 0.012, x + 0.29, ym + 0.29, zc, K.pi('lamp'))
        area_light(K.C, K.prefix, (x, ym, zc - 0.02), 0.58, 0.58, P_CORR)
        x += 3.6


def clerestory(K, c, t0, t1, zb, clear):
    """High window in a classroom's corridor wall: frame in the reveal, panes clear (the furnished room) or
    frosted (rooms not built yet)."""
    fr, fi = K.fix, K.pi('frame_grey')
    e = PT / 2 + 0.01
    z0, z1 = zb + CLER[0], zb + CLER[1]
    hbox(fr, t0, c - e, z0, t1, c + e, z0 + 0.04, fi)
    hbox(fr, t0, c - e, z1 - 0.04, t1, c + e, z1, fi)
    hbox(fr, t0, c - e, z0, t0 + 0.04, c + e, z1, fi)
    hbox(fr, t1 - 0.04, c - e, z0, t1, c + e, z1, fi)
    n = max(2, round((t1 - t0) / 1.0))
    for i in range(1, n):
        m = t0 + (t1 - t0) * i / n
        hbox(fr, m - 0.02, c - 0.03, z0, m + 0.02, c + 0.03, z1, fi)
    gi = K.pi('clear' if clear else 'glassblock')
    if clear:
        for sg in (-1, 1):
            face_n(K.fix, [(t0, c + sg * 0.005, z0), (t1, c + sg * 0.005, z0), (t1, c + sg * 0.005, z1),
                           (t0, c + sg * 0.005, z1)], Vector((0, sg, 0)), gi)
    else:
        hbox(fr, t0 + 0.04, c - 0.01, z0 + 0.04, t1 - 0.04, c + 0.01, z1 - 0.04, gi)


def corridor_dressing(K, side, yw, sg, x0, x1, fd, bd, zb, k, board=True):
    """Display board between the doors, the class sign by the front door, the blue door plate."""
    m = (x0 + x1) / 2
    if board:
        pic(K, 'tin_board', 'x', yw + sg * 0.015, sg, m, 1.2, zb + 1.30, zb + 2.25)
        hbox(K.fix, m - 1.23, yw, zb + 1.27, m + 1.23, yw + sg * 0.01, zb + 2.28, K.pi('alu'))
    # electronic class sign beside the front door, toward the middle of the room (vlog1 t113, t114): a flat
    # landscape screen in a black bezel (owner 2026-12-18), switched on
    fm = (fd[0] + fd[1]) / 2
    sx = fm + (0.85 if m > fm else -0.85)
    w, h, zc_ = 0.30, 0.19, zb + 1.62                 # half sizes of the bezel
    hbox(K.fix, sx - w, min(yw, yw + sg * 0.035), zc_ - h, sx + w, max(yw, yw + sg * 0.035), zc_ + h, K.pi('black'))
    cell = CLASS_CELL.get((k, side, round(x0, 2)))  # the class here (classes.json; owner: 高一/高二/高三 24班)
    if cell is None:
        screen_quad(K, 'led_sign_blank', 'tin_esign', 1.2, 'x', yw + sg * 0.036, sg, sx, w - 0.022, zc_ - h + 0.022,
                    zc_ + h - 0.022)
    else:
        screen_quad(K, 'led_sign', 'tin_esigns', 1.2, 'x', yw + sg * 0.036, sg, sx, w - 0.022, zc_ - h + 0.022,
                    zc_ + h - 0.022, uvs=atlas_uv(cell, 8, CLASS_ROWS))
    # blue door plate over the front door's corner, with the class name
    px = fd[1] + 0.22 if m > fm else fd[0] - 0.22
    hbox(K.fix, px - 0.11, yw, zb + 2.20, px + 0.11, yw + sg * 0.012, zb + 2.50, K.pi('plate_blue'))
    if cell is not None:
        tl = px + sg * 0.105
        _pic_quad(K, 'tin_plates', 'x', yw + sg * 0.0125, [(tl, zb + 2.205), (2 * px - tl, zb + 2.205),
                  (2 * px - tl, zb + 2.495), (tl, zb + 2.495)], sg, uvs=atlas_uv(cell, 8, CLASS_ROWS))


# ------------------------------------------------------------------ stairs
def stair_hall(K, west):
    """Stair of the centre block (east one; west mirrors about CX). Enclosed, fire doors: 1F into the
    lobby (vlog2 t117), 2F up onto the corridor. Floors 3F-6F: the doors are shut (not built yet)."""
    T = K.T
    X = mx if west else (lambda x: x)
    x0, x1 = sorted((X(SX0), X(SX1)))
    s = MB(f'teach_in_stair_{"w" if west else "e"}', [T['terrazzo']], K.C)
    for k in range(5):
        zb = zf(k)
        for (fa0, fa1), y_from, y_to, z_from in ((FA, YT, YL1, zb), (FB, YL1, YT, zb + FH / 2)):
            a, b = sorted((X(fa0), X(fa1)))
            flight(s, a, b, y_from, y_to, z_from)
        hbox(s, x0, YF, zb + FH / 2 - SLAB, x1, YL1, zb + FH / 2, 0)                      # half landing
        hbox(s, x0, YT, zf(k + 1) - SLAB, x1, YN, zf(k + 1), 0)                            # floor landing
        # dark anti-slip strip on every nosing
        for (fa0, fa1), y_from, y_to, z_from in ((FA, YT, YL1, zb), (FB, YL1, YT, zb + FH / 2)):
            a, b = sorted((X(fa0), X(fa1)))
            d = 1 if y_to > y_from else -1
            for i in range(NR - 1):
                ye = y_from + d * i * TREAD
                ze = z_from + (i + 1) * RISE
                hbox(K.fix, a + 0.03, ye, ze, b - 0.03, ye + d * 0.05, ze + 0.003, K.pi('nosing'))
        # stainless railings on the well side (vlog2 grid_8 328 s)
        for (fa0, fa1), y_from, y_to, z_from in ((FA, YT, YL1, zb), (FB, YL1, YT, zb + FH / 2)):
            mid = (SX0 + SX1) / 2                       # the well is between the flights
            edge = X(fa0) if abs(fa0 - mid) < abs(fa1 - mid) else X(fa1)
            rail(K, edge, y_from, y_to, z_from)
    # top-floor guard rail along the landing edge over the well
    zt = zf(5)
    hbox(K.fix, x0, YT - 0.03, zt, x1, YT + 0.03, zt + 0.05, K.pi('inox'))
    rx = [x0 + 0.05, (x0 + x1) / 2, x1 - 0.05]
    for x in rx:
        K.fix.cyl((x, YT, zt), (x, YT, zt + 1.05), 0.02, mat=K.pi('inox'), seg=10)
    K.fix.cyl((x0, YT, zt + 1.05), (x1, YT, zt + 1.05), 0.025, mat=K.pi('inox'), seg=10)
    rect_h(K.det['terrazzo'], x0, YF, x1, YN, Z0, True)                                    # 1F floor
    rect_h(K.walls, x0, YF, x1, YN, zf(6) - SLAB, False, K.pi('ceil'))                     # top ceiling
    plaza.detail_uv(s)
    s.finish(recalc=False)                                  # built outward (recalc flipped two flights)
    # walls, every floor; the outer (front) wall with the landing windows
    for k in range(6):
        zb = zf(k)
        ztop = zf(k + 1) if k < 5 else zf(6) - SLAB
        lo, hi = sorted((X(SX0), X(SX1)))
        inner_wall(K, 'core', 'N', lo, hi, zb, ztop, B_CORR, zb)
        side_core = X(SX0)                                   # wall against the wing
        side_hall = X(SX1)                                   # wall against the lobby / rooms
        sgc = 1 if not west else -1
        wall_face(K, 'y', side_core, sgc, YF, YN, zb, ztop, [], B_CORR, zb)
        nm = f'door_tin_stair_{"w" if west else "e"}{k}'                 # every floor opens (owner)
        if k == 0:
            # 1F: the door is in the wall facing the atrium (owner 2026-12-18), opening out into the lobby
            wall_face(K, 'y', side_hall, -sgc, YF, YN, zb, ztop, [(SDOOR1[0], SDOOR1[1], zb, zb + DOOR_H)], B_CORR, zb)
            fire_door(K, 'y', X(HALL_E), SDOOR1[0], SDOOR1[1], zb, sgc, name=nm, swing=90.0 if west else -90.0)
            wall_face(K, 'x', YN, -1, x0, x1, zb, ztop, [], B_CORR, zb)
        else:
            # 2F up: the door in the south wall onto the corridor (owner), opening into the stair hall
            wall_face(K, 'y', side_hall, -sgc, YF, YN, zb, ztop, [], B_CORR, zb)
            fx0, fx1 = sorted((X(SDOOR2[0]), X(SDOOR2[1])))
            wall_face(K, 'x', YN, -1, x0, x1, zb, ztop, [(fx0, fx1, zb, zb + DOOR_H)], B_CORR, zb)
            fire_door(K, 'x', YN + PT / 2, fx0, fx1, zb, 1, name=nm, swing=-90.0)
    # ceiling lamps: under each half landing, under each floor landing, at the top
    lamps = [(zf(k) + FH / 2 - SLAB, (YF + YL1) / 2) for k in range(5)]
    lamps += [(zf(k) - SLAB, (YT + YN) / 2) for k in range(1, 6)] + [(zf(6) - SLAB, (YT + YN) / 2)]
    for z, y in lamps:                                # round ceiling lamps, a white rim round the diffuser
        K.fix.cyl(((x0 + x1) / 2, y, z - 0.06), ((x0 + x1) / 2, y, z), 0.24, mat=K.pi('lamp_body'), seg=20)
        K.fix.cyl(((x0 + x1) / 2, y, z - 0.065), ((x0 + x1) / 2, y, z - 0.06), 0.2, mat=K.pi('lamp'), seg=20)
        area_light(K.C, K.prefix, ((x0 + x1) / 2, y, z - 0.08), 0.4, 0.4, P_STAIR, disk=True)
    for k in range(6):                                # wall lamp over each floor landing (GUESS)
        hbox(K.fix, (x0 + x1) / 2 - 0.25, YN - 0.08, zf(k) + 2.45, (x0 + x1) / 2 + 0.25, YN, zf(k) + 2.6, K.pi('lamp'))
    # electrical panel on the wall against the wing, by the 2F landing (vlog2 grid_8 328 s)
    xs = X(SX0)
    sgc = 1 if not west else -1
    hbox(K.fix, xs, 98.6, zf(1) + 1.4, xs + sgc * 0.1, 99.3, zf(1) + 2.2, K.pi('cabinet'))
    for k in range(6):                                # fire extinguisher box at the landing
        hbox(K.fix, xs, 99.6, zf(k), xs + sgc * 0.2, 100.1, zf(k) + 0.65, K.pi('fire_red'))


def flight(s, x0, x1, y_from, y_to, z_from):
    """Closed solid flight from (y_from, z_from) up to (y_to, z_from + NR * RISE): sawtooth top, sloping
    soffit 150 mm below the nosing line. Flights rising toward +y are built as the other kind turned half
    round (a mirrored outline came out inside out: dark treads and soffits in the web)."""
    if y_to > y_from:
        s.bm.verts.ensure_lookup_table()
        n0 = len(s.bm.verts)
        flight(s, x0, x1, y_to, y_from, z_from)
        s.bm.verts.ensure_lookup_table()
        cx, cy = (x0 + x1) / 2, (y_from + y_to) / 2
        for v in s.bm.verts[n0:]:
            v.co.x, v.co.y = 2 * cx - v.co.x, 2 * cy - v.co.y
        return
    d = -1
    pts = [(y_from, z_from - SLAB)]
    pts.append((y_from, z_from))
    for i in range(NR - 1):                         # the top riser is the landing slab's edge (RISE = SLAB): a
        y = y_from + d * i * TREAD                  # riser here too doubled back on the end face, a dark seam
        z = z_from + (i + 1) * RISE                 # at every landing (owner 2026-12-20)
        pts.append((y, z))
        pts.append((y + d * TREAD, z))
    ytop = y_from + d * (NR - 1) * TREAD
    pts.append((ytop, z_from + NR * RISE - SLAB - 0.02))
    # make it counter-clockwise in the (y, z) plane
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts.reverse()
    s.bm.faces.ensure_lookup_table()
    f0 = len(s.bm.faces)
    s.prism(pts, x0, x1, axis='x', mat=0)
    s.bm.faces.ensure_lookup_table()
    bmesh.ops.reverse_faces(s.bm, faces=list(s.bm.faces[f0:]))      # prism() winds this outline inward


def rail(K, x, y_from, y_to, z_from, posts=False):
    """Stainless railing along a flight: round top rail 0.9 m over the nosings, balusters every tread.
    posts: newel posts on the landings at both ends (the rail then stands on the flight, inside its edge)."""
    d = 1 if y_to > y_from else -1
    fx, mi = K.fix, K.pi('inox')
    if posts:
        _newels(fx, mi, lambda t, z: (x, t, z), y_from, y_from + d * (NR - 1) * TREAD, d, z_from)
    y_end = y_from + d * (NR - 1) * TREAD
    z_end = z_from + NR * RISE
    fx.cyl((x, y_from, z_from + 0.9 + RISE), (x, y_end, z_end + 0.9), 0.025, mat=mi, seg=10)
    for i in range(NR):
        y = y_from + d * (i + 0.5) * TREAD
        if (d > 0 and y > y_end) or (d < 0 and y < y_end):
            break
        z = z_from + (i + 1) * RISE
        fx.cyl((x, y, z), (x, y, z + 0.9 + RISE * 0.5), 0.009, mat=mi, seg=6)


# ------------------------------------------------------------------ the centre block, 1F
def lobby(K):
    T = K.T
    zb = Z0
    # floors and ceilings: atrium (double height), the zone under the bridge, the rear lobby
    rect_h(K.det['marble'], HALL_E + PT / 2, DOOR_F, HALL_W - PT / 2, YC0, zb, True)
    rect_h(K.det['marble'], SX0, YC0, mx(SX0), DOOR_R, zb, True)
    rect_h(K.walls, HALL_E + PT / 2, YF, HALL_W - PT / 2, YC0, Z_ATR, False, K.pi('ceil'))
    rect_h(K.walls, SX0, YC0, mx(SX0), DOOR_R, Z_LOBBY, False, K.pi('ceil'))
    ax0, ax1 = HALL_E + PT / 2, HALL_W - PT / 2
    # atrium side walls: faces of the stair halls' walls, full height
    for x, sg in ((ax0, 1), (ax1, -1)):                     # with the 1F stair doors (stair_hall)
        wall_face(K, 'y', x, sg, YF, YC0, zb, Z_ATR, [(SDOOR1[0], SDOOR1[1], zb, zb + DOOR_H)], B_LOBBY, zb)
    # front wall: the door wall below, a white band (the 2F floor of the bay), the bay above (vlog2 t120)
    inner_wall(K, 'core', 'N', ax0, ax1, zb, Z_ATR, B_LOBBY, zb)
    bay_inside(K)
    # under-bridge zone: its ceiling meets the corridors' lower ceilings with a step (bulkheads)
    for x, sg in ((SX0, 1), (mx(SX0), -1)):
        wall_face(K, 'y', x, sg, YC0, YC1, zb + CEIL_C, Z_LOBBY, [], [(0, 99, 'white')], zb)
    # stair halls' south walls face the under-bridge zone
    for lo, hi in ((SX0, SX1), (mx(SX1), mx(SX0))):
        wall_face(K, 'x', YC0, 1, lo, hi, zb, Z_LOBBY, [], B_LOBBY, zb)
        # a red display board and award plaques above (owner frame, WeChat vlog 2:45)
        far = (lo + hi) / 2
        pic(K, 'tin_honor', 'x', YC0 + 0.034, 1, far, 0.9, zb + 1.15, zb + 2.35)
        hbox(K.fix, far - 0.94, YC0, zb + 1.11, far + 0.94, YC0 + 0.028, zb + 2.39, K.pi('red'))
        pic(K, 'tin_plaques', 'x', YC0 + 0.02, 1, (lo + hi) / 2, (hi - lo) / 2 - 0.15, zb + 2.75, zb + 3.25)
    # the wall pieces between the stair halls and the atrium end at the corridor line: end caps
    for x in (HALL_E, HALL_W):
        wall_face(K, 'x', YC0, 1, x - PT / 2, x + PT / 2, zb, Z_LOBBY, [], B_LOBBY, zb)
    # rear lobby: side walls, the outer wall with the door wall and the dark landing windows
    for x, sg in ((SX0, 1), (mx(SX0), -1)):
        wall_face(K, 'y', x, sg, YC1, YR, zb, Z_LOBBY, [], B_LOBBY, zb)
    F, holes = inner_wall(K, 'core', 'S', SX0, mx(SX0), zb, Z_LOBBY, B_LOBBY, zb,
                          sill_boards=('vermilion', 0.12))
    # red brick piers either side of the door wall (vlog1 t190, vlog2 t118)
    for a, b in ((43.72, 44.27), (mx(44.27), mx(43.72))):
        hbox(K.det['brick'], a - 0.06, YR - 0.07, zb, b + 0.06, YR, Z_LOBBY, 0)
    # brick columns where the bridge meets the rear lobby (vlog2 t089)
    for x in (44.25, mx(44.25)):
        hbox(K.det['brick'], x - 0.3, YC1 - 0.3, zb, x + 0.3, YC1 + 0.3, Z_LOBBY, 0)
    # (the bridges over the atrium's south edge: bridges())
    # lights: square surface panels (vlog2 t118), a grid in the atrium ceiling
    for x in (CX - 3.3, CX, CX + 3.3):
        for y in (94.3, 97.6):
            K.fix.cyl((x, y, Z_ATR - 0.04), (x, y, Z_ATR), 0.15, mat=K.pi('lamp'), seg=14)
            area_light(K.C, K.prefix, (x, y, Z_ATR - 0.06), 0.3, 0.3, P_ATR, disk=True)
        for y in ((YC0 + YC1) / 2, 105.6, 108.4, 110.9):
            hbox(K.fix, x - 0.3, y - 0.3, Z_LOBBY - 0.05, x + 0.3, y + 0.3, Z_LOBBY, K.pi('lamp'))
            area_light(K.C, K.prefix, (x, y, Z_LOBBY - 0.06), 0.58, 0.58, P_LOBBY)
    for x in (41.95, mx(41.95)):
        for y in (105.6, 108.4, 110.9):
            hbox(K.fix, x - 0.3, y - 0.3, Z_LOBBY - 0.05, x + 0.3, y + 0.3, Z_LOBBY, K.pi('lamp'))
            area_light(K.C, K.prefix, (x, y, Z_LOBBY - 0.06), 0.58, 0.58, P_LOBBY)
    lobby_dressing(K)
    screen_wall(K)


def bay_inside(K):
    """Inside the front glass bay (owner photos refs/teach_in/owner/): a narrow curved ledge with a stone top
    at the foot of each glazing tier, a straight white beam across the bay line at each floor, two white
    round columns, a ceiling at the top of the glass. Below the lowest ledge, a flat roof over the porch."""
    c = (CX, CY_F)
    a0, a1 = math.pi, 2 * math.pi
    r1 = BAY_R - 0.03
    r0 = r1 - 0.55
    wi, ci = K.pi('white'), K.pi('ceil')
    for z in BAY_LEDGES:
        TO.annulus(K.det['marble'], c, r0, r1, z, 0, True, seg=40, a0=a0, a1=a1)              # stone top
        TO.annulus(K.walls, c, r0, r1, z - 0.32, wi, False, seg=40, a0=a0, a1=a1)
        TO.tube(K.walls, c, r0, z - 0.32, z, wi, seg=40, a0=a0, a1=a1, out=False)
        for ang in (a0, a1):                       # ends of the ring meet the wall line
            p0 = (CX + r0 * math.cos(ang), CY_F + r0 * math.sin(ang))
            p1 = (CX + r1 * math.cos(ang), CY_F + r1 * math.sin(ang))
            face_n(K.walls, [(*p0, z - 0.32), (*p1, z - 0.32), (*p1, z), (*p0, z)], Vector((0, 1, 0)), wi)
    TO.annulus(K.walls, c, 0.0, r1, TO.GLASS_TOP, ci, False, seg=40, a0=a0, a1=a1)           # ceiling
    TO.annulus(K.walls, c, 0.0, r1, TO.PORCH_Z[0] + 0.03, K.pi('frame_grey'), True, seg=40, a0=a0, a1=a1)
    # straight beams on the bay line, one each floor from 3F up (the 2F one is the band over the doors)
    for k in range(2, 6):
        z = zf(k)
        hbox(K.walls, CX - BAY_R, 91.70, z - 0.55, CX + BAY_R, YF, z + 0.40, wi)
        hbox(K.det['marble'], CX - BAY_R, 91.68, z + 0.40, CX + BAY_R, YF + 0.02, z + 0.44, 0)
    # dark steel glazing grid on the inside (owner photos): the bars of the bay (teach_old) are lined on the
    # room side, plus a transom in each tier; the outside keeps its look
    md = K.pi('mullion_dark')
    for i in range(18):
        TO.rbox(K.fix, c, a0 + math.pi * (i + 0.5) / 18, BAY_R - 0.075, BAY_R - 0.035, 0.07, BAY_FLOOR, TO.GLASS_TOP, md)
    for z in BAY_LEDGES:
        TO.tube(K.fix, c, BAY_R - 0.04, z + 1.95, z + 2.02, md, seg=40, a0=a0, a1=a1, out=False)
        TO.tube(K.fix, c, BAY_R - 0.04, z, z + 0.06, md, seg=40, a0=a0, a1=a1, out=False)
    TO.tube(K.fix, c, BAY_R - 0.04, TO.GLASS_TOP - 0.07, TO.GLASS_TOP, md, seg=40, a0=a0, a1=a1, out=False)
    for sg in (-1, 1):                              # white round columns inside the bay
        a = math.radians(270 + sg * 42)
        x, y = CX + (BAY_R - 0.85) * math.cos(a), CY_F + (BAY_R - 0.85) * math.sin(a)
        K.fix.cyl((x, y, TO.PORCH_Z[0] + 0.03), (x, y, TO.GLASS_TOP), 0.28, mat=K.pi('white'), seg=20)


def chandelier(K):
    """Gold tiered chandelier on a long chain from the top of the atrium (owner photo)."""
    fx = K.fix
    g, lm = K.pi('gold'), K.pi('lamp')
    cx, cy = CX, (YF + YC0) / 2
    zc = Z0 + 5.6
    fx.cyl((cx, cy, zc + 0.9), (cx, cy, Z_ATR), 0.012, mat=K.pi('black'), seg=6)                 # chain
    fx.cyl((cx, cy, zc - 0.5), (cx, cy, zc + 0.9), 0.05, mat=g, seg=10)
    fx.sphere((cx, cy, zc - 0.5), 0.12, mat=g, seg=12)
    area_light(K.C, K.prefix, (cx, cy, zc + 0.05), 0.6, 0.6, 60.0, point=True)
    for ring, (r, z, n) in enumerate(((0.95, zc - 0.25, 16), (0.7, zc + 0.1, 12), (0.45, zc + 0.45, 8))):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * ring) / n
            px, py = cx + r * math.cos(a), cy + r * math.sin(a)
            fx.cyl((cx, cy, z - 0.18), (px, py, z), 0.01, mat=g, seg=5)                         # arm
            fx.cyl((px, py, z), (px, py, z + 0.05), 0.03, mat=g, seg=8)                         # cup
            fx.cyl((px, py, z + 0.05), (px, py, z + 0.17), 0.04, mat=lm, seg=8, r2=0.055)       # glass shade
        for i in range(n):                                                                       # ring rail
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            fx.cyl((cx + r * math.cos(a), cy + r * math.sin(a), z), (cx + r * math.cos(b), cy + r * math.sin(b), z),
                   0.008, mat=g, seg=5)


def lobby_dressing(K):
    """Honour boards over wooden radiator cabinets on the atrium walls, a row of plaques and the stone
    reliefs above (placeholders), the counter and notice board on the west wall, a red mat at the doors."""
    fx = K.fix
    ax0, ax1 = HALL_E + PT / 2, HALL_W - PT / 2
    for x, sg in ((ax0, 1), (ax1, -1)):
        segs = [(YF + 0.6, SDOOR1[0] - 0.9)] if sg > 0 else [(YF + 0.6, 94.6)]
        for y0, y1 in segs:
            # radiator cabinet: wood, white grille panels (vlog2 t089, t120)
            hbox(fx, x, y0, Z0, x + sg * 0.25, y1, Z0 + 0.85, K.pi('wood'))
            n = max(1, round((y1 - y0) / 0.9))
            for i in range(n):
                a = y0 + (y1 - y0) * i / n + 0.08
                b = y0 + (y1 - y0) * (i + 1) / n - 0.08
                hbox(fx, x + sg * 0.25, a, Z0 + 0.12, x + sg * 0.255, b, Z0 + 0.72, K.pi('grille'))
            hbox(fx, x, y0 - 0.02, Z0 + 0.85, x + sg * 0.30, y1 + 0.02, Z0 + 0.89, K.pi('wood'))
        if sg > 0:                                   # east wall: honour boards
            for yc in (YF + 1.95, YF + 4.45):
                pic(K, 'tin_honor', 'y', x + sg * 0.034, sg, yc, 1.15, Z0 + 1.15, Z0 + 2.6)
                hbox(fx, x, yc - 1.19, Z0 + 1.11, x + sg * 0.028, yc + 1.19, Z0 + 2.64, K.pi('red'))
        else:                                        # west wall: the counter with a notice board over it (t117)
            hbox(fx, x, 95.6, Z0, x + sg * 0.6, 97.6, Z0 + 1.05, K.pi('cabinet'))
            hbox(fx, x, 95.55, Z0 + 1.05, x + sg * 0.68, 97.65, Z0 + 1.1, K.pi('wood'))
            pic(K, 'tin_notice', 'y', x + sg * 0.02, sg, 96.6, 1.0, Z0 + 1.35, Z0 + 2.55)
            pic(K, 'tin_honor', 'y', x + sg * 0.034, sg, YF + 1.95, 1.15, Z0 + 1.15, Z0 + 2.6)
            hbox(fx, x, YF + 0.76, Z0 + 1.11, x + sg * 0.028, YF + 3.14, Z0 + 2.64, K.pi('red'))
        # plaques row and the relief panel above (placeholders, see the textures)
        ym, hw = (YF + YC0) / 2, (YC0 - YF) / 2 - 0.6
        pic(K, 'tin_plaques', 'y', x + sg * 0.02, sg, ym, hw, Z0 + 3.05, Z0 + 3.55)
        pic(K, 'tin_relief', 'y', x + sg * 0.054, sg, ym, hw, Z0 + 4.3, Z0 + 6.6)
        hbox(fx, x, ym - hw - 0.06, Z0 + 4.24, x + sg * 0.048, ym + hw + 0.06, Z0 + 6.66, K.pi('stone_white'))
    hbox(fx, CX - 3.2, DOOR_F + 0.02, Z0, CX + 3.2, DOOR_F + 1.6, Z0 + 0.012, K.pi('red'))      # door mat
    gr = K.pi('green_tape')
    for sg in (-1, 1):                              # green marking lines on the floor (owner photo)
        x = CX + sg * 2.9
        hbox(fx, x - 0.03, 95.2, Z0, x + 0.03, YC0 - 0.3, Z0 + 0.004, gr)
        hbox(fx, min(x, x + sg * 1.9), 95.2, Z0, max(x, x + sg * 1.9), 95.26, Z0 + 0.004, gr)
    hbox(fx, CX - 2.6, DOOR_R - 1.4, Z0, CX + 2.6, DOOR_R - 0.02, Z0 + 0.012, K.pi('red'))


def screen_wall(K):
    """Free-standing screen wall in the rear lobby (vlog2 t118): white stone frame, vermilion panel, gold
    calligraphy 崇尚科学 / 培育英才 (second line read from a blurry frame: CHECK), black granite base."""
    fx = K.fix
    y = 108.2
    w, h, t = 4.6, 2.85, 0.45
    hbox(fx, CX - w / 2 - 0.15, y - t / 2 - 0.2, Z0, CX + w / 2 + 0.15, y + t / 2 + 0.2, Z0 + 0.14, K.pi('granite_black'))
    hbox(fx, CX - w / 2, y - t / 2, Z0 + 0.14, CX + w / 2, y + t / 2, Z0 + 0.14 + h, K.pi('stone_white'))
    hbox(fx, CX - w / 2 + 0.22, y - t / 2 - 0.01, Z0 + 0.36, CX + w / 2 - 0.22, y - t / 2 + 0.02, Z0 + h - 0.08,
         K.pi('vermilion'))
    T = K.T
    for row, text, zc in ((0, '崇尚科学', Z0 + 2.15), (1, '培育英才', Z0 + 1.05)):
        for i, ch in enumerate(text):
            # the face looks north (-y): a viewer there has +x on the right, so the text runs along +x
            x = CX - w / 2 + 0.85 + i * 0.98
            text_obj(f'teach_in_wall_{row}_{i}', ch, TO.MOTTO_FONT, 0.72, (x, y - t / 2 - 0.03, zc),
                     (math.pi / 2, 0, 0), T['gold'], K.C, extrude=0.012)


# ------------------------------------------------------------------ 2F: bridge and the core's rooms
def bridges(K):
    """The corridor crosses the atrium's south side on every floor from 2F (owner photos, vlog2 t089): a
    black steel railing, a white fascia down to the ceiling of the corridor below; the LED screen hangs on
    the 2F one facing the entrance."""
    ax0, ax1 = HALL_E + PT / 2, HALL_W - PT / 2
    fx, bi = K.fix, K.pi('black')
    yr = YC0 + 0.08
    for k in range(1, 6):
        zb = zf(k)
        hbox(fx, ax0, yr - 0.03, zb + 1.06, ax1, yr + 0.03, zb + 1.12, bi)
        hbox(fx, ax0, yr - 0.02, zb + 0.10, ax1, yr + 0.02, zb + 0.14, bi)
        x = ax0 + 0.06
        while x < ax1:
            hbox(fx, x - 0.012, yr - 0.012, zb + 0.14, x + 0.012, yr + 0.012, zb + 1.06, bi)
            x += 0.13
        hbox(fx, ax0, YC0 - 0.01, zb, ax1, YC0 + 0.30, zb + 0.10, K.pi('stone_white'))           # kerb
        # (3F up: 1 cm below the corridor ceiling under it; its bottom lay in the ceiling's plane over the same
        # strip and flickered in the web, owner 2026-12-21)
        z_lo = Z_LOBBY - 0.30 if k == 1 else zf(k - 1) + CEIL_C - 0.01
        hbox(K.walls, ax0, YC0, z_lo, ax1, YC0 + 0.30, zb - 0.01, K.pi('white'))                # fascia
    # over the top floor's corridor ceiling: a white bulkhead up to the atrium ceiling
    wall_face(K, 'x', YC0, -1, ax0, ax1, zf(5) + CEIL_C, Z_ATR, [], [(0, 99, 'white')], zf(5))
    # the LED screen (vlog2 t089), hung high on the 2F bridge's front over the kerb and the lower part of the
    # railing (owner 2026-12-18: it is high up). Size from the photo's proportions: GUESS, ask the owner.
    sw, sh, sb = 3.4, 1.55, zf(1) + 0.85 - 1.55     # top over the lower railing, bottom 2.9 m over the lobby
    yf = YC0 - 0.20                                   # screen face
    hbox(fx, CX - sw / 2 - 0.06, yf, sb - 0.06, CX + sw / 2 + 0.06, YC0 - 0.02, sb + sh + 0.06, bi)   # cabinet
    hbox(fx, CX - sw / 2 - 0.07, yf - 0.012, sb - 0.07, CX + sw / 2 + 0.07, yf, sb - 0.05, K.pi('alu'))
    hbox(fx, CX - sw / 2 - 0.07, yf - 0.012, sb + sh + 0.05, CX + sw / 2 + 0.07, yf, sb + sh + 0.07, K.pi('alu'))
    for x in (CX - sw / 2 - 0.07, CX + sw / 2 + 0.05):
        hbox(fx, x, yf - 0.012, sb - 0.05, x + 0.02, yf, sb + sh + 0.05, K.pi('alu'))
    screen_quad(K, 'led_screen', 'tin_led', 2.2, 'x', yf - 0.002, -1, CX, sw / 2, sb, sb + sh)


# ------------------------------------------------------------------ the classroom
def room_shell(K, k, side, x0, x1):
    """The walls of one classroom (side 'S' faces west, board on x1; 'N' faces east, board on x0): floor,
    ceiling, the corridor wall with its doors and clerestory, the window wall with sills, curtains and
    radiators (vlog1: t004-t010.5, t116-t118, t182, t342-t358). Its furniture is the shared model (furnish)."""
    zb = zf(k)
    zc = zb + CEIL_R
    i0, i1 = x0 + PT / 2, x1 - PT / 2           # inside faces
    lg = (k == 0 and side == 'N')                # behind the arcade: a glass wall at YLG
    yc_, yo = (YS, YWR) if side == 'S' else (YN, YLG if lg else YNO)     # corridor wall, window wall faces
    sg = 1 if side == 'S' else -1                # from the corridor toward the windows
    ylo, yhi = sorted((yc_, yo))
    W = K.walls
    K.walls = K.rooms                            # the rooms' walls get their own atlas (bake_export GROUPS)
    rect_h(K.det['floor_beige'], i0, ylo, i1, yhi, zb, True)
    rect_h(K.walls, i0, ylo, i1, yhi, zc, False, K.pi('white'))
    wall_face(K, 'y', i0, 1, ylo, yhi, zb, zc, [], B_CLASS, zb)
    wall_face(K, 'y', i1, -1, ylo, yhi, zb, zc, [], B_CLASS, zb)
    fd, bd = class_doors(x0, x1, side)
    holes = [(fd[0], fd[1], zb, zb + TRANSOM_H), (bd[0], bd[1], zb, zb + TRANSOM_H),
             (min(fd[0], bd[0]) + DOOR_W + 0.6, max(fd[0], bd[0]) - 0.6, zb + CLER[0], zb + CLER[1])]
    wall_face(K, 'x', yc_, sg, i0, i1, zb, zc, holes, B_CLASS, zb)
    bid = 'mid_e' if x1 <= CX else 'mid_w'
    if lg:                                       # the loggia's glass (teach_old) is the wall; plain wall past it
        la0, la1 = next(l for l in LOGGIA_X if l[0] < (i0 + i1) / 2 < l[1])
        a, b = max(i0, la0), min(i1, la1)
        if a > i0:
            wall_face(K, 'x', yo, 1, i0, a, zb, zc, [], B_CLASS, zb)
        if b < i1:
            wall_face(K, 'x', yo, 1, b, i1, zb, zc, [], B_CLASS, zb)
        wall_face(K, 'x', yo, 1, a, b, Z0 + 2.85, zc, [], B_CLASS, zb)   # over the glass (zg in loggia())
    else:
        inner_wall(K, bid, side, i0, i1, zb, zc, B_CLASS, zb, sill_boards=('cabinet', 0.08))
    K.walls = W
    fx = K.fix
    xm = (i0 + i1) / 2                            # ceiling beam across the room (t117)
    hbox(fx, xm - 0.15, ylo, zc - 0.45, xm + 0.15, yhi, zc, K.pi('white'))
    _, holes_o = outer_holes(bid, side)
    wins = []
    if lg:                                       # floor-to-ceiling glass: curtains at the ends and the middle
        for p in (a + 0.25, (a + b) / 2, b - 0.25):
            for j in range(3):
                o = (j - 1) * 0.11
                hbox(fx, p + o - 0.06, yo + 0.07 + (j % 2) * 0.03, zb + 0.05, p + o + 0.06, yo + 0.17 - (j % 2) * 0.03,
                     Z0 + 2.83, K.pi('curtain'))
        holes_o = []
    for h in holes_o:
        a, b = (-h['a1'], -h['a0']) if side == 'S' else (h['a0'], h['a1'])
        if h['kind'] in ('win', 'archwin') and zb < h['z0'] < zb + FH and i0 < a < i1:
            wins.append((a, b, h['kind']))
    wins.sort()
    if all(w[2] == 'win' for w in wins):          # curtain box along the window wall (not over the 1F arches)
        hbox(fx, i0, yo - sg * 0.2, zb + 3.0, i1, yo, zb + 3.22, K.pi('pelmet'))
    piers = [] if lg else [i0 + 0.2] + [(p[1] + q[0]) / 2 for p, q in zip(wins, wins[1:])] + [i1 - 0.2]
    for p in piers:                               # curtains gathered at the piers, a few folds
        for j in range(3):
            o = (j - 1) * 0.11
            y0, y1 = yo - sg * (0.17 - (j % 2) * 0.03), yo - sg * (0.07 - (j % 2) * 0.03)
            hbox(fx, p + o - 0.06, min(y0, y1), zb + 0.95, p + o + 0.06, max(y0, y1), zb + 2.98, K.pi('curtain'))
    for a, b, _k in wins:                         # radiators under the windows
        m = (a + b) / 2
        hbox(fx, m - 0.6, min(yo - sg * 0.11, yo - sg * 0.06), zb + 0.2, m + 0.6, max(yo - sg * 0.11, yo - sg * 0.06),
             zb + 0.67, K.pi('radiator'))
        for j in range(10):
            xx = m - 0.55 + j * 0.122
            hbox(fx, xx - 0.025, min(yo - sg * 0.16, yo - sg * 0.04), zb + 0.15, xx + 0.025,
                 max(yo - sg * 0.16, yo - sg * 0.04), zb + 0.72, K.pi('radiator'))
    for xx in (i0 + 1.0, i1 - 1.0):               # sockets on the window wall
        hbox(fx, xx - 0.04, min(yo, yo - sg * 0.012), zb + 0.3, xx + 0.04, max(yo, yo - sg * 0.012), zb + 0.38,
             K.pi('lamp_body'))


def furnish(T, var):
    """The furniture of a classroom, built once (in the CANON room) as its own collection teach_cls_<side>;
    the web copies it into every room of that side, the bake sees copies through collection instances.
    Built facing west like the south rooms (corridor at ya, windows at yb), turned round for the north side."""
    k, x0, x1 = CANON[var]
    side = var[0]
    C = bpy.data.collections.new(f'teach_cls_{var.lower()}')
    bpy.context.scene.collection.children.link(C)
    KF = Kit(T, C, prefix=f'teach_cls_{var.lower()}')
    yw = YLG if var == 'N1' else YNO                 # north rooms' window wall
    depth = (YWR - YS) if side == 'S' else (YN - yw)
    KF.ya, KF.yb = YS, YS + depth
    KF.chairs = []
    zb = zf(k)
    zc = zb + CEIL_R
    i0, i1 = x0 + PT / 2, x1 - PT / 2
    front_wall(KF, i1, zb, zc)
    back_wall(KF, i0, zb)
    fd, bd = class_doors(x0, x1, 'S')
    side_cabinets(KF, i0, i1, fd, bd, zb)
    pendants(KF, i0, i1, zb, zc)
    desks(KF, i0, i1, zb)
    fx, pi = KF.fix, KF.pi
    ya, yb = KF.ya, KF.yb
    # bin and broom at the back door, a small whiteboard leaning on the corridor wall at the front (vlog1
    # t182), a camera, light switches by the front door
    fx.cyl((i0 + 0.35, ya + 0.35, zb), (i0 + 0.35, ya + 0.35, zb + 0.5), 0.16, mat=pi('bin'), seg=14)
    fx.cyl((i0 + 0.12, ya + 0.75, zb), (i0 + 0.14, ya + 0.72, zb + 1.25), 0.012, mat=pi('frame_grey'), seg=6)
    lbox(fx, Vector((i0 + 0.16, ya + 0.75, zb)), 0.3, (-0.03, -0.12, 0.0), (0.03, 0.12, 0.25), pi('curtain'))
    lbox(fx, Vector((fd[0] - 1.1, ya + 0.06, zb)), 0.0, (-0.45, 0.0, 0.0), (0.45, 0.04, 1.15), pi('board'))
    lbox(fx, Vector((fd[0] - 1.1, ya + 0.06, zb)), 0.0, (-0.47, -0.02, 0.0), (0.47, 0.0, 1.17), pi('alu'))
    dome_cam(KF, i1 - 0.5, yb - 0.5, zb + CEIL_R)
    for j in range(3):
        hbox(fx, fd[0] - 0.3 - j * 0.09, ya, zb + 1.3, fd[0] - 0.22 - j * 0.09, ya + 0.012, zb + 1.38, pi('lamp_body'))
    obs = KF.finish() + [o for o in C.objects if o.type in ('FONT', 'LIGHT')]
    bpy.context.view_layer.update()               # matrix_world of the texts and lights set by location
    if side == 'N':                               # turn the west-facing set round into the north room
        cs = Vector(((i0 + i1) / 2, (ya + yb) / 2, 0))
        cn = Vector(((i0 + i1) / 2, (YN + yw) / 2, 0))
        M = Matrix.Translation(cn) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation(-cs)
        for o in obs:
            if o.type == 'MESH':
                o.data.transform(M)
            else:
                o.matrix_world = M @ o.matrix_world
        for c in KF.chairs:
            p = M @ Vector((c[0], c[1], c[2]))
            c[0], c[1], c[3] = p.x, p.y, c[3] + math.pi
    import json
    C['chairs'] = json.dumps([[round(v, 4) for v in c] for c in KF.chairs])
    return C


def room_instances(colls):
    """Rooms other than the CANON one get the furniture as collection instances: the bake sees desks (their
    shadows) in every room; nothing here is exported. Their offsets go to the scene (bake_export writes them
    into teach_cls/bake.json for the web)."""
    import json
    CI = bpy.data.collections.new('teach_cls_inst')
    bpy.context.scene.collection.children.link(CI)
    rooms = []
    for k, side, x0, x1 in ROOMS:
        var = variant(k, side)
        ck, cx0, _ = CANON[var]
        d = (x0 - cx0, 0.0, zf(k) - zf(ck))
        rooms.append(dict(v=var.lower(), dx=d[0], dy=d[1], dz=d[2],
                          doors=[f'door_tin_c{k}{side.lower()}{int(x0)}_f', f'door_tin_c{k}{side.lower()}{int(x0)}_b']))
        if max(abs(c) for c in d) < 1e-6:
            continue
        e = bpy.data.objects.new(f'teach_cls_inst_{k}{side.lower()}{int(x0)}', None)
        e.instance_type = 'COLLECTION'
        e.instance_collection = colls[var]
        e.location = d
        CI.objects.link(e)
    bpy.context.scene['teach_rooms'] = json.dumps(rooms)
    canon = {}                                      # each variant's room centre at floor level (Blender)
    for var, (k, x0, x1) in CANON.items():
        yw = YLG if var == 'N1' else YNO
        y0, y1 = (YS, YWR) if var == 'S' else (yw, YN)
        canon[var.lower()] = [(x0 + x1) / 2, (y0 + y1) / 2, zf(k)]
    bpy.context.scene['teach_canon'] = json.dumps(canon)
    bpy.context.scene['teach_chairs'] = json.dumps({v.lower(): json.loads(c['chairs']) for v, c in colls.items()})


def front_wall(K, x, zb, zc, hw=2.35, ac_win=True):
    """Board wall (faces east, -x): sliding whiteboards either side of the touch screen, the rail, a small
    board below, the slogan above (惜时如金 in the photos; 志若飞鸿，心将惊宇, owner), the flag, the clock, split AC + speaker by the window corner (t004-t010.5,
    t342, t346)."""
    T, fx = K.T, K.fix
    yc = (K.ya + K.yb) / 2
    yl, yr = yc - hw, yc + hw                          # north / south ends of the board system
    z0, z1 = zb + 0.92, zb + 2.30
    hbox(fx, x - 0.04, yl - 0.05, z0 - 0.05, x, yr + 0.05, z1 + 0.05, K.pi('alu'))        # back frame
    hbox(fx, x - 0.08, yc - 1.05, z0 + 0.04, x - 0.04, yc + 1.05, z1 - 0.06, K.pi('black'))  # screen bezel
    hbox(fx, x - 0.086, yc - 0.98, z0 + 0.1, x - 0.083, yc + 0.98, z1 - 0.12, K.pi('screen_off'))
    for a, b in ((yl, yc - 1.07), (yc + 1.07, yr)):
        hbox(fx, x - 0.06, a, z0, x - 0.04, b, z1, K.pi('board'))
    hbox(fx, x - 0.10, yl - 0.05, z1 - 0.02, x, yr + 0.05, z1 + 0.05, K.pi('alu'))       # top rail
    hbox(fx, x - 0.14, yl - 0.05, z0 - 0.06, x, yr + 0.05, z0, K.pi('alu'))              # pen tray
    # the slogan (red; 惜时如金 in t004/t346, owner 2026-12-21: 志若飞鸿 心将惊宇, normal classroom size, close,
    # a little lower than before, four either side of the clock), the clock in the middle of the line; the flag
    # where it was (off to the viewer's right), raised over the line. The line keeps clear of the AC in the
    # window corner: the clock may sit up to 0.3 m off the middle, and the characters get smaller only where
    # even that leaves no room (the shallow 1F north rooms).
    ac_lo = not ac_win                                   # the AC on the -y side (the viewer's right)
    lim_l = (K.yb - 1.25 - yc) if ac_win else (K.yb - 0.3 - yc)
    lim_r = (yc - K.ya - 1.25) if ac_lo else (yc - K.ya - 0.3)
    g = 0.255                                            # from the clock's centre to the first character's edge
    off = max(-0.3, min(0.3, (lim_l - lim_r) / 2))
    yk = yc + off
    size = min(0.44, (min(lim_l - off, lim_r + off) - g) / 4.02)   # owner 2026-12-21: 0.55 a bit big
    sp, w = 1.04 * size, 0.9 * size
    zt = zb + 2.70
    for half, sg in (('志若飞鸿', 1), ('心将惊宇', -1)):  # the left four (+y), the right four
        for i, ch in enumerate(half if sg < 0 else half[::-1]):
            y = yk + sg * (g + w / 2 + i * sp)
            text_obj(f'{K.prefix}_slogan_{"l" if sg > 0 else "r"}{i}', ch, TO.MOTTO_FONT, size, (x - 0.012, y, zt),
                     (math.pi / 2, 0, -math.pi / 2), T['red'], K.C, extrude=0.01)
    pic(K, 'flag_cn', 'y', x - 0.012, -1, yc - 2.15, 0.33, zb + 2.98, zb + 3.42)   # (clear of the board lamp)
    wall_clock(K, x, yk, zt)
    # split AC high in the window corner, a black speaker under it
    ya = K.yb - 0.75 if ac_win else K.ya + 0.75        # (ac_win False: a door is in the window-side corner)
    hbox(fx, x - 0.24, ya - 0.45, zb + 2.62, x, ya + 0.45, zb + 2.92, K.pi('lamp_body'))
    hbox(fx, x - 0.25, ya - 0.43, zb + 2.64, x - 0.24, ya + 0.43, zb + 2.70, K.pi('frame_grey'))
    hbox(fx, x - 0.18, ya - 0.13, zb + 2.05, x, ya + 0.13, zb + 2.42, K.pi('black'))
    # blackboard lights over the boards
    for y in (yc - 1.2, yc + 1.2):
        hbox(fx, x - 0.75, y - 0.6, zb + 3.02, x - 0.62, y + 0.6, zb + 3.08, K.pi('lamp_body'))
        hbox(fx, x - 0.76, y - 0.58, zb + 3.015, x - 0.61, y + 0.58, zb + 3.02, K.pi('lamp'))
        area_light(K.C, K.prefix, (x - 0.685, y, zb + 3.0), 0.15, 1.16, P_BOARD, rot=(0.0, math.radians(-35), 0.0))
        for s in (-0.5, 0.5):
            fx.cyl((x - 0.69, y + s, zb + 3.08), (x - 0.69, y + s, zb + CEIL_R), 0.004, mat=K.pi('inox'), seg=6)
    # teacher's desk (GUESS: not in the frames)
    hbox(fx, x - 1.35, yc + 1.1, zb + 0.08, x - 0.8, yc + 2.2, zb + 0.95, K.pi('cabinet'))
    hbox(fx, x - 1.33, yc + 1.12, zb, x - 0.82, yc + 2.18, zb + 0.08, K.pi('frame_grey'))
    hbox(fx, x - 1.38, yc + 1.07, zb + 0.95, x - 0.77, yc + 2.23, zb + 0.99, K.pi('desk_edge'))
    hbox(fx, x - 1.355, yc + 1.15, zb + 0.70, x - 1.35, yc + 2.15, zb + 0.705, K.pi('frame_grey'))
    hbox(fx, x - 1.36, yc + 1.55, zb + 0.78, x - 1.35, yc + 1.75, zb + 0.80, K.pi('inox'))


def wall_clock(K, x, yc, zc):
    """Round wall clock on a wall facing -x (owner 2026-12-21: a real round clock, not a square picture on a
    disc): a black rim with its lip, the dial set back inside it (ticks and numbers, tin_clock), the hour and
    minute hands in black and the red seconds hand standing off the dial, the centre cap, the glass. It reads
    8:51 (the clock in t004)."""
    fx, pi = K.fix, K.pi
    R0, R1, seg = 0.158, 0.175, 48
    X = lambda d: x - d                                 # d: out from the wall
    P = lambda d, u, v: (X(d), yc - u, zc + v)          # (u right, v up) as seen from the room
    ring = [(math.cos(2 * math.pi * i / seg), math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    blk = pi('black')
    for i in range(seg):
        (c0, s0), (c1, s1) = ring[i], ring[(i + 1) % seg]
        m = Vector((0, -(c0 + c1) / 2, (s0 + s1) / 2)).normalized()
        face_n(fx, [P(0.002, R1 * c0, R1 * s0), P(0.002, R1 * c1, R1 * s1), P(0.05, R1 * c1, R1 * s1),
                    P(0.05, R1 * c0, R1 * s0)], m, blk)                                   # the rim's side
        face_n(fx, [P(0.05, R0 * c0, R0 * s0), P(0.05, R0 * c1, R0 * s1), P(0.05, R1 * c1, R1 * s1),
                    P(0.05, R1 * c0, R1 * s0)], Vector((-1, 0, 0)), blk)                   # its front lip
        face_n(fx, [P(0.036, R0 * c0, R0 * s0), P(0.036, R0 * c1, R0 * s1), P(0.05, R0 * c1, R0 * s1),
                    P(0.05, R0 * c0, R0 * s0)], -m, pi('frame_grey'))                       # inside the lip
    sports.quad_uv(K.pic('tin_clock'), [P(0.036, R0 * c, R0 * s) for c, s in ring],
                   [(0.5 + 0.47 * c, 0.5 + 0.47 * s) for c, s in ring])                    # the dial
    def hand(ang, L, tail, w0, w1, d, mi):
        e = (math.sin(ang), math.cos(ang))
        q = (math.cos(ang), -math.sin(ang))
        pts = [(-tail * e[0] - w0 * q[0], -tail * e[1] - w0 * q[1]), (-tail * e[0] + w0 * q[0], -tail * e[1] + w0 * q[1]),
               (L * e[0] + w1 * q[0], L * e[1] + w1 * q[1]), (L * e[0] - w1 * q[0], L * e[1] - w1 * q[1])]
        face_n(fx, [P(d, u, v) for u, v in pts], Vector((-1, 0, 0)), mi)
    hm, mm, sec = 8, 51, 24
    hand(math.radians((hm + mm / 60) * 30), 0.075, 0.018, 0.0075, 0.004, 0.039, blk)
    hand(math.radians(mm * 6), 0.118, 0.02, 0.0055, 0.0025, 0.042, blk)
    hand(math.radians(sec * 6), 0.135, 0.035, 0.0018, 0.0012, 0.045, pi('red'))
    fx.cyl(P(0.036, 0, 0), P(0.047, 0, 0), 0.007, mat=blk, seg=12)
    fx.cyl(P(0.047, 0, 0), P(0.048, 0, 0), 0.004, mat=pi('red'), seg=10)
    face_n(fx, [P(0.049, R0 * c, R0 * s) for c, s in ring], Vector((-1, 0, 0)), pi('clear'))   # the glass


def back_wall(K, x, zb):
    """Back wall (faces west, +x): the big picture (placeholder) in a white frame, two blank notices, two
    wall dispensers on the blue band (t117, t350, t358)."""
    fx = K.fix
    yc = (K.ya + K.yb) / 2
    w, h, z0 = 4.6, 1.2, zb + 1.55
    off = w / 2 + 0.95                               # the notices' centres from the middle
    half = (K.yb - K.ya) / 2
    if off + 0.4 > half - 0.1:                       # a shallow room (1F north, behind the arcade): the notices
        off = half - 0.5                             # inside the room (they stuck out into the corridor, owner
        w = 2 * (off - 0.4 - 0.15)                   # 2026-12-20), the picture smaller to make room
        h = 1.2 * w / 4.6
    hbox(fx, x, yc - w / 2 - 0.05, z0 - 0.05, x + 0.02, yc + w / 2 + 0.05, z0 + h + 0.05, K.pi('cabinet'))
    pic(K, 'tin_painting', 'y', x + 0.025, 1, yc, w / 2, z0, z0 + h)
    for y in (yc - off, yc + off):
        hbox(fx, x, y - 0.4, zb + 1.6, x + 0.015, y + 0.4, zb + 2.4, K.pi('board'))
    for y in (yc - 1.1, yc + 1.1):
        hbox(fx, x, y - 0.12, zb + 0.95, x + 0.12, y + 0.12, zb + 1.30, K.pi('cabinet'))


def side_cabinets(K, i0, i1, fd, bd, zb):
    """White wall cabinets on the corridor wall, between the doors under the clerestory (t182)."""
    fx = K.fix
    a = min(fd[1], bd[1]) + 0.5
    b = max(fd[0], bd[0]) - 0.5
    hbox(fx, a, K.ya, zb + 1.30, b, K.ya + 0.36, zb + 2.20, K.pi('cabinet'))
    n = max(2, round((b - a) / 0.6))
    for i in range(1, n):
        m = a + (b - a) * i / n
        hbox(fx, m - 0.004, K.ya + 0.36, zb + 1.32, m + 0.004, K.ya + 0.362, zb + 2.18, K.pi('frame_grey'))
    for i in range(n):
        m = a + (b - a) * (i + 0.5) / n
        fx.cyl((m, K.ya + 0.36, zb + 1.75), (m, K.ya + 0.385, zb + 1.75), 0.022, mat=K.pi('frame_grey'), seg=10)


def pendants(K, i0, i1, zb, zc):
    """Hanging LED lights, long side toward the board, 3 x 3 (t117, t350)."""
    fx = K.fix
    xs = [i0 + 1.5, (i0 + i1) / 2 - 0.75, i1 - 2.4]
    ys = [K.ya + 1.6, (K.ya + K.yb) / 2, K.yb - 1.6]
    zl = zb + 2.72
    for x in xs:
        for y in ys:
            hbox(fx, x - 0.6, y - 0.11, zl, x + 0.6, y + 0.11, zl + 0.05, K.pi('lamp_body'))
            hbox(fx, x - 0.58, y - 0.095, zl - 0.004, x + 0.58, y + 0.095, zl, K.pi('lamp'))
            area_light(K.C, K.prefix, (x, y, zl - 0.01), 1.16, 0.19, P_ROOM)
            for s in (-0.45, 0.45):
                fx.cyl((x + s, y, zl + 0.05), (x + s, y, zc), 0.003, mat=K.pi('inox'), seg=5)


def desks(K, i0, i1, zb, rows=7):
    """8 desks across in pairs, 7 rows; blue tops with a brown edge, beige steel bodies with an open book
    box, blue chairs; piles of books on most desks (t116-t117, t356-t358). Facing +x."""
    fb = K.furn
    pi_ = PLAIN.index
    np_ = len(PLAIN)
    BI = [np_ + i for i in range(len(K.T['book']))]
    ys = []
    pairs = 4 if K.yb - K.ya > 6.6 else 3                # 4 pairs across (3 in the shallow 1F north rooms)
    aisle = (K.yb - K.ya - 0.12 - pairs * 1.2) / (pairs + 1)   # aisles between (radiators at the windows)
    for p in range(pairs):
        y = K.ya + aisle * (p + 1) + 1.2 * p
        ys += [y + 0.30, y + 0.90]
    front = i1 - 2.1
    for r in range(rows):
        xc = front - 0.225 - r * 0.85
        for y in ys:
            ang = rng.uniform(-0.03, 0.03)
            o = Vector((xc + rng.uniform(-0.03, 0.03), y + rng.uniform(-0.02, 0.02), zb))
            desk(fb, o, ang)
            co = o + Matrix.Rotation(ang, 3, 'Z') @ Vector((-0.43 + rng.uniform(-0.05, 0.08), 0, 0))
            ca = ang + rng.uniform(-0.08, 0.08)
            chair(fb, co, ca)
            if K.chairs is not None:                 # seat centre on the floor, facing the board (+x)
                K.chairs.append([co.x, co.y, zb, ca])
            Rz = Matrix.Rotation(ang, 3, 'Z')
            if rng.random() < 0.8:                   # 高三: piles of books and papers on the desks
                for side in ((-0.14,), (0.14,)) if rng.random() < 0.35 else ((rng.uniform(-0.14, 0.14),),):
                    n = rng.randint(3, 16)
                    z = 0.762
                    bx, by = rng.uniform(0.02, 0.09), side[0]
                    for i in range(n):
                        t = rng.uniform(0.006, 0.024)
                        a = ang + rng.uniform(-0.12, 0.12)
                        w, l = (0.105, 0.145) if rng.random() < 0.7 else (0.13, 0.185)
                        lbox(fb, o + Rz @ Vector((bx, by, 0)), a, (-w, -l, z), (w, l, z + t),
                             BI[rng.choice([0, 0, 1, 1, 2, 3, 4, 5, 6, 7])])
                        z += t
            elif rng.random() < 0.6:                 # a row of books standing at the front edge
                y0 = -0.27
                while y0 < 0.25:
                    t = rng.uniform(0.012, 0.035)
                    h = rng.uniform(0.21, 0.29)
                    lbox(fb, o + Rz @ Vector((0.17, y0, 0)), ang, (-0.04, 0, 0.762), (0.04, t, 0.762 + h),
                         BI[rng.choice([0, 1, 4, 5, 6, 7])])
                    y0 += t + 0.002
            if rng.random() < 0.45:                  # water bottle
                bp = o + Rz @ Vector((rng.uniform(0.05, 0.17), rng.uniform(-0.27, 0.27), 0.762))
                fb.cyl(bp, bp + Vector((0, 0, rng.uniform(0.2, 0.27))), 0.035, mat=pi_('bottle' if rng.random() < 0.5 else 'bottle2'), seg=10)
            if rng.random() < 0.35:                  # pencil case
                lbox(fb, o + Rz @ Vector((-0.08, rng.uniform(-0.2, 0.2), 0)), ang + rng.uniform(-0.4, 0.4),
                     (-0.03, -0.1, 0.762), (0.03, 0.1, 0.81), pi_('pcase'))


def desk(fb, o, ang):
    pi = PLAIN.index
    lbox(fb, o, ang, (-0.225, -0.30, 0.740), (0.225, 0.30, 0.758), pi('desk_edge'))
    lbox(fb, o, ang, (-0.222, -0.297, 0.758), (0.222, 0.297, 0.762), pi('desk_top'))
    lbox(fb, o, ang, (-0.20, -0.28, 0.60), (0.21, 0.28, 0.612), pi('desk_body'))       # book box bottom
    lbox(fb, o, ang, (0.195, -0.28, 0.612), (0.21, 0.28, 0.74), pi('desk_body'))       # front panel
    for s in (-1, 1):
        lbox(fb, o, ang, (-0.20, s * 0.28 - 0.006, 0.612), (0.21, s * 0.28 + 0.006, 0.74), pi('desk_body'))
        for xx in (-0.19, 0.19):
            lbox(fb, o, ang, (xx - 0.014, s * 0.27 - 0.014, 0.0), (xx + 0.014, s * 0.27 + 0.014, 0.60), pi('desk_body'))
        lbox(fb, o, ang, (-0.19, s * 0.27 - 0.01, 0.06), (0.19, s * 0.27 + 0.01, 0.08), pi('desk_body'))


def chair(fb, o, ang):
    pi = PLAIN.index
    lbox(fb, o, ang, (-0.19, -0.20, 0.42), (0.19, 0.20, 0.445), pi('chair'))
    lbox(fb, o, ang, (-0.22, -0.19, 0.62), (-0.20, 0.19, 0.88), pi('chair'))
    for sx in (-0.17, 0.17):
        for sy in (-0.18, 0.18):
            lbox(fb, o, ang, (sx - 0.011, sy - 0.011, 0.0), (sx + 0.011, sy + 0.011, 0.42), pi('desk_body'))
    for sy in (-0.18, 0.18):
        lbox(fb, o, ang, (-0.215, sy - 0.011, 0.445), (-0.193, sy + 0.011, 0.86), pi('desk_body'))


# ------------------------------------------------------------------ small fixtures
def dome_cam(K, x, y, zc):
    K.fix.cyl((x, y, zc - 0.03), (x, y, zc), 0.07, mat=K.pi('lamp_body'), seg=12)
    K.fix.sphere((x, y, zc - 0.03), 0.045, mat=K.pi('black'), seg=10)


def extras(K):
    fx, pi = K.fix, K.pi
    # corridors: smoke detectors and cameras on the ceiling, fire extinguisher boxes
    for k in range(5):
        zc = zf(k) + CEIL_C
        x = XE + 4.0
        while x < XW - 2:
            if not (k == 0 and SX0 < x < mx(SX0)):
                fx.cyl((x, (YC0 + YC1) / 2 + 0.6, zc - 0.035), (x, (YC0 + YC1) / 2 + 0.6, zc), 0.05,
                       mat=pi('lamp_body'), seg=10)
            x += 7.2
        for x in (24.5, 73.7):
            dome_cam(K, x, YC1 - 0.3, zc)
        # (2026-12-20: clear of the end classrooms' doors: east on the south wall past the back door, west on
        # the north wall, the north-west classroom's door being at the other end of it)
        hbox(fx, XE + 1.8, YC1, zf(k), XE + 2.2, YC1 - 0.18, zf(k) + 0.62, pi('fire_red'))
        hbox(fx, XW - 0.9, YC0, zf(k), XW - 0.5, YC0 + 0.18, zf(k) + 0.62, pi('fire_red'))
    # lobby: kiosk and water barrels by the counter, exit signs over both door walls, cameras (vlog2 t117, t120)
    xw = HALL_W - PT / 2
    hbox(fx, xw - 0.9, 94.85, Z0, xw - 0.5, 95.25, Z0 + 1.6, pi('black'))
    hbox(fx, xw - 0.906, 94.9, Z0 + 0.8, xw - 0.903, 95.2, Z0 + 1.5, pi('lamp'))
    for i, y in enumerate((93.3, 93.65, 94.0)):
        fx.cyl((xw - 0.45, y, Z0), (xw - 0.45, y, Z0 + 0.48), 0.14, mat=pi('water'), seg=14)
    hbox(fx, CX - 0.2, DOOR_F + 0.12, Z0 + 3.45, CX + 0.2, DOOR_F + 0.16, Z0 + 3.6, pi('exit_emit'))
    pic(K, 'tin_exit', 'x', DOOR_F + 0.161, 1, CX, 0.19, Z0 + 3.46, Z0 + 3.59)
    hbox(fx, CX - 0.2, DOOR_R - 0.16, Z0 + 3.2, CX + 0.2, DOOR_R - 0.12, Z0 + 3.35, pi('exit_emit'))
    pic(K, 'tin_exit', 'x', DOOR_R - 0.161, -1, CX, 0.19, Z0 + 3.21, Z0 + 3.34)
    dome_cam(K, HALL_E + 0.6, 99.6, Z_LOBBY)
    dome_cam(K, HALL_W - 0.6, 104.0, Z_LOBBY)
    # rear lobby side walls: radiator cabinets and display boards; a low glass case (vlog2 t118, t119)
    for x, sg in ((SX0, 1), (mx(SX0), -1)):
        r0, r1 = YC1 + 0.45, 110.9
        hbox(fx, x, r0, Z0, x + sg * 0.25, r1, Z0 + 0.85, pi('wood'))
        hbox(fx, x, r0 - 0.02, Z0 + 0.85, x + sg * 0.30, r1 + 0.02, Z0 + 0.89, pi('wood'))
        for i in range(6):
            a = r0 + i * ((r1 - r0) / 6) + 0.08
            hbox(fx, x + sg * 0.25, a, Z0 + 0.12, x + sg * 0.255, a + (r1 - r0) / 6 - 0.16, Z0 + 0.72, pi('grille'))
        if sg > 0:                                   # east: a wall of photos (owner frame, WeChat vlog 2:45)
            pic(K, 'tin_photos', 'y', x + sg * 0.03, sg, 107.75, 2.85, Z0 + 1.15, Z0 + 2.75)
            hbox(fx, x, 104.86, Z0 + 1.11, x + sg * 0.025, 110.64, Z0 + 2.79, pi('cabinet'))
        else:
            for yc in (106.2, 109.35):
                pic(K, 'tin_honor', 'y', x + sg * 0.034, sg, yc, 1.4, Z0 + 1.2, Z0 + 2.7)
                hbox(fx, x, yc - 1.44, Z0 + 1.16, x + sg * 0.028, yc + 1.44, Z0 + 2.74, pi('red'))
    gx = CX - 3.45                                   # low glass case beside the screen wall (same frame)
    hbox(fx, gx - 0.55, 107.5, Z0, gx + 0.55, 108.9, Z0 + 0.72, pi('granite_black'))
    hbox(fx, gx - 0.53, 107.52, Z0 + 0.72, gx + 0.53, 108.88, Z0 + 0.92, pi('clear'))


# ------------------------------------------------------------------ glass seen from inside
def glass_from_inside():
    """The teaching building's windows are dark mirror-like glass (opaque in Cycles). Copies of those
    materials let light and the view through from the BACK face only (the room side): seen from outside
    nothing changes. The '.in' copies keep the base name, so the baker and the web treat them as before."""
    for base in ('glass_dark', 'glass_navy'):
        m = bpy.data.materials.get(base)
        if m is None:
            continue
        m2 = m.copy()
        m2.name = base + '.in'
        nt = m2.node_tree
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        src = out.inputs['Surface'].links[0].from_socket
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        tr = nt.nodes.new('ShaderNodeBsdfTransparent')
        mix = nt.nodes.new('ShaderNodeMixShader')
        nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(tr.outputs['BSDF'], mix.inputs[2])
        nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
        for ob in bpy.data.objects:
            if ob.type == 'MESH' and (ob.name.startswith('teach_') or ob.name.startswith('door_teach')) \
                    and not ob.name.startswith('teach_in'):
                for i, s in enumerate(ob.data.materials):
                    if s is m:
                        ob.data.materials[i] = m2


# ------------------------------------------------------------------ the rooms beyond (owner 2026-12-20)
# The doors that did not open:
#   A  the rooms at both corridor ends, north and south (the towers, wing_e): classrooms (owner). The north-east
#      one is shallower: the east stair takes the tower's south part (owner).
#   B  the centre block's south room, 2F-6F: a teachers' office (GUESS, owner: 看着办).
#   C  the east end: on 1F the corridor runs on to a small door in the east face, beside the (widened) stair
#      tower, teach_old estair; just inside it, on the right, the stair hall (owner 2026-12-20). The hall fills
#      the stair tower and the end block and goes on into the tower (the stair); 2F-5F its door is beside the
#      north-east classroom's.
#   D  3F-4F: through the 连廊 (teach_old end_w) into the 4F block (o4, o4_end): a corridor in its middle,
#      classrooms both sides (owner); a stair beside the 连廊 (GUESS: where the road passes under the block on
#      1F-2F there is no room for one further in), a small office at the west end (GUESS).
# Every room here is a dict: k (floor), box (i0, i1, j0, j1: inside faces), facing of the class ('W', 'E', 'S'),
# walls [(axis, c, n, t0, t1, out, holes)] (out = (box id, side) for an outer wall, holes [(t0, t1, z0, z1)]
# above the floor), key (classes.json), var (furniture model), doors (web: the room's door objects).
WC_Y = 96.75                     # wall between the women's toilet (tower, north) and the stair / men's toilet
ESX = (14.88, 17.30)             # the east stair's floor landing (x): the flights end at its east edge, the
                                 # toilets' wall is its west one
EST = TO.EST                     # the stair tower (x0, x1, y0, y1), widened (owner)
EDOOR = TO.EDOOR_Y               # the outside door (y) at the east end of the 1F corridor (owner 2026-12-20: up the
                                 # steps from the south, left in through it, two steps on right into the stair hall,
                                 # straight on along the corridor)
O4_Y0, O4_Y1 = 103.1, 106.7      # the 4F block's corridor (clear), centred in the block
O4N = [(88.5, 94.57), (94.57, 103.63), (103.63, 112.7)]                 # 4F block north rooms (wall lines)
O4S = [(85.5, 93.7), (93.7, 100.9), (100.9, 108.1), (108.1, 117.2)]     # south rooms: walls between windows
W2X = (85.75, 88.4)              # the stair beside the 连廊 (inside faces)
W2_LAND = 100.68                 # its floor landings run from here to the corridor wall


def _wall(axis, c, n, t0, t1, out=None, holes=()):
    return dict(axis=axis, c=c, n=n, t0=t0, t1=t1, out=out, holes=list(holes))


def cler_range(fd, bd):
    c0, c1 = sorted((fd[1] if fd[0] < bd[0] else bd[1], bd[0] if fd[0] < bd[0] else fd[0]))
    return c0 + 0.6, c1 - 0.6


def corr_holes(x0, x1, side):
    """The corridor wall of a classroom as corridor_floor cuts it: two doors and the clerestory between."""
    fd, bd = class_doors(x0, x1, side)
    c0, c1 = cler_range(fd, bd)
    return [(fd[0], fd[1], 0.0, TRANSOM_H), (bd[0], bd[1], 0.0, TRANSOM_H), (c0, c1, CLER[0], CLER[1])]


def _xrooms():
    R = []
    nm = lambda k, sd, x0, f: f'door_tin_c{k}{sd.lower()}{int(x0)}_{f}'
    for k in range(5):
        # A, south-east (wing_e): faces west like the south rooms; its corridor wall starts at the corridor end
        i0, i1, j0, j1 = 12.70 + WALL_IN, 22.70 - PT / 2, YS, YWR
        R.append(dict(k=k, box=(i0, i1, j0, j1), facing='W', var='w7', key=(k, 'S', XE), x0=XE, x1=22.70, side='S',
                      doors=[nm(k, 'S', XE, 'f'), nm(k, 'S', XE, 'b')],
                      walls=[_wall('y', i0, 1, j0, j1, ('wing_e', 'E')), _wall('x', j1, -1, i0, i1, ('wing_e', 'S')),
                             _wall('y', i1, -1, j0, j1), _wall('x', j0, 1, i0, i1, holes=corr_holes(XE, 22.70, 'S'))]))
        # A, south-west (tower_w)
        i0, i1 = 75.54 + PT / 2, XW - PT / 2
        R.append(dict(k=k, box=(i0, i1, j0, j1), facing='W', var='w5', key=(k, 'S', 75.54), x0=75.54, x1=XW, side='S',
                      doors=[nm(k, 'S', 75.54, 'f'), nm(k, 'S', 75.54, 'b')],
                      walls=[_wall('y', i0, 1, j0, j1), _wall('x', j1, -1, i0, i1, ('tower_w', 'S')),
                             _wall('y', i1, -1, j0, j1), _wall('x', j0, 1, i0, i1, holes=corr_holes(75.54, XW, 'S'))]))
        # A, north-west (tower_w): the board on the corridor wall, its door at the east end
        i0, i1, j0, j1 = 75.54 + WALL_IN, XW - WALL_IN, 86.6 + WALL_IN, YN
        R.append(dict(k=k, box=(i0, i1, j0, j1), facing='S', var='t8', key=(k, 'N', 75.54), x0=75.54, x1=XW, side='N',
                      doors=[nm(k, 'N', 75.54, 'f')],
                      walls=[_wall('x', j0, 1, i0, i1, ('tower_w', 'N')),
                             _wall('y', i1, -1, j0, 96.3, ('tower_w', 'W')), _wall('y', i1, -1, 96.3, j1),
                             _wall('y', i0, 1, j0, 92.0, ('tower_w', 'E')), _wall('y', i0, 1, 92.0, j1),
                             _wall('x', j1, -1, i0, i1, holes=[(TN0, TN1, 0.0, TRANSOM_H)])]))
    for k in (2, 3):
        # D, the 4F block: north rooms face east (the first is small: beside the stair), south rooms face west
        j0, j1 = 95.1 + WALL_IN, O4_Y0 - PT
        for x0, x1 in O4N:
            i0, i1 = x0 + PT / 2, x1 - PT / 2
            R.append(dict(k=k, box=(i0, i1, j0, j1), facing='E', var='e4' if x0 < 90 else 'e7', key=(k, 'N', x0),
                          x0=x0, x1=x1, side='N', doors=[nm(k, 'N', x0, 'f'), nm(k, 'N', x0, 'b')],
                          walls=[_wall('x', j0, 1, i0, i1, ('o4', 'N')), _wall('y', i0, 1, j0, j1),
                                 _wall('y', i1, -1, j0, j1),
                                 _wall('x', j1, -1, i0, i1, holes=corr_holes(x0, x1, 'N'))]))
        j0, j1 = O4_Y1 + PT, 114.7 - WALL_IN
        for x0, x1 in O4S:
            i0, i1 = (85.5 + WALL_IN if x0 < 86 else x0 + PT / 2), x1 - PT / 2
            outs = [_wall('x', j1, -1, i0, min(i1, 112.7), ('o4', 'S'))]
            if i1 > 112.7:
                outs.append(_wall('x', j1, -1, 112.7, i1, ('o4_end', 'S')))
            east = ([_wall('y', i0, 1, j0, 111.9), _wall('y', i0, 1, 111.9, j1, ('o4', 'E'))] if x0 < 86 else
                    [_wall('y', i0, 1, j0, j1)])
            R.append(dict(k=k, box=(i0, i1, j0, j1), facing='W', var='w5o', key=(k, 'S', x0), x0=x0, x1=x1, side='S',
                          doors=[nm(k, 'S', x0, 'f'), nm(k, 'S', x0, 'b')],
                          walls=outs + east + [_wall('y', i1, -1, j0, j1),
                                               _wall('x', j0, 1, i0, i1, holes=corr_holes(x0, x1, 'S'))]))
        # its west end, north: a deep room facing south (board on the corridor wall, door at its east end)
        i0, i1, j0, j1 = 112.7 + WALL_IN, 121.7 - WALL_IN, 86.6 + WALL_IN, O4_Y0 - PT
        R.append(dict(k=k, box=(i0, i1, j0, j1), facing='S', var='s8', key=(k, 'N', 112.7), x0=112.7, x1=121.7,
                      side='N', doors=[nm(k, 'N', 112.7, 'f')],
                      walls=[_wall('x', j0, 1, i0, i1, ('o4_end', 'N')),
                             _wall('y', i0, 1, j0, 95.1, ('o4_end', 'E')), _wall('y', i0, 1, 95.1, j1),
                             _wall('y', i1, -1, j0, j1, ('o4_end', 'W')),
                             _wall('x', j1, -1, i0, i1, holes=[(i0 + 0.10, i0 + 1.10, 0.0, TRANSOM_H)])]))
    return R


XROOMS = _xrooms()
OFFICES = [dict(k=k, box=(CORE_E + PT / 2, CORE_W - PT / 2, YS, YR), var='of', doors=[f'door_tin_o{k}_0', f'door_tin_o{k}_1'],
                walls=[_wall('x', YS, 1, CORE_E + PT / 2, CORE_W - PT / 2,
                             holes=[(m - DOOR_W / 2, m + DOOR_W / 2, 0.0, TRANSOM_H) for m in (CORE_E + 4.5, CORE_W - 4.5)]),
                       _wall('x', YR, -1, CORE_E + PT / 2, CORE_W - PT / 2, ('core', 'S')),
                       _wall('y', CORE_E + PT / 2, 1, YS, YR), _wall('y', CORE_W - PT / 2, -1, YS, YR)])
           for k in range(1, 6)]
# furniture models for these rooms: the room each is built in, its rows of desks; the board's half width and
# the AC's corner where the door is in the board wall
XVARS = {'w7': dict(at=(1, 'S', XE), rows=7), 'w5': dict(at=(1, 'S', 75.54), rows=5),
         't8': dict(at=(1, 'N', 75.54), rows=8, hw=2.2, ac_win=False),
         'e7': dict(at=(3, 'N', 94.57), rows=7), 'e4': dict(at=(2, 'N', 88.5), rows=4),
         'w5o': dict(at=(2, 'S', 93.7), rows=5), 's8': dict(at=(2, 'N', 112.7), rows=8, hw=2.2, ac_win=False)}
XKEY = {r['key']: r for r in XROOMS}


def room_frame(R):
    """Local frame of a classroom -> world: u from the back wall to the board (0..L), v from the side wall the
    class has on its right (0) to its left (D, the windows of the side rooms); returns (L, D, P(u, v), angle)."""
    i0, i1, j0, j1 = R['box']
    f = R['facing']
    if f == 'W':
        return i1 - i0, j1 - j0, (lambda u, v: (i0 + u, j0 + v)), 0.0
    if f == 'E':
        return i1 - i0, j1 - j0, (lambda u, v: (i1 - u, j1 - v)), math.pi
    return j1 - j0, i1 - i0, (lambda u, v: (i1 - v, j0 + u)), math.pi / 2


def anchor(R):
    """The board wall's corner on the v = 0 side: where a furniture model is fixed to its room."""
    L, D, P, _ = room_frame(R)
    return P(L, 0.0)


def _lb(mb, P, u0, v0, z0, u1, v1, z1, mi):
    a, b = P(u0, v0), P(u1, v1)
    hbox(mb, a[0], a[1], z0, b[0], b[1], z1, mi)


def wall_box(mb, w, t0, t1, d0, d1, z0, z1, mi):
    """Box against a wall face: t along it, d out into the room."""
    c, n = w['c'], w['n']
    if w['axis'] == 'x':
        hbox(mb, t0, c + n * d0, z0, t1, c + n * d1, z1, mi)
    else:
        hbox(mb, c + n * d0, t0, z0, c + n * d1, t1, z1, mi)


def room_walls(K, R, bands, floor='floor_beige', holes_out=None):
    """Floor, ceiling and walls of a room; returns the windows [(wall, t0, t1, kind)]
    (holes_out: a list to get them with their heights, (wall, t0, t1, z0, z1))."""
    zb = zf(R['k'])
    zc = zb + CEIL_R
    i0, i1, j0, j1 = R['box']
    W = K.walls
    K.walls = K.rooms
    rect_h(K.det[floor], i0, j0, i1, j1, zb, True)
    rect_h(K.walls, i0, j0, i1, j1, zc, False, K.pi('white'))
    wins = []
    for w in R['walls']:
        if w['out']:
            bid, s = w['out']
            _, holes = inner_wall(K, bid, s, w['t0'], w['t1'], zb, zc, bands, zb, sill_boards=('cabinet', 0.08))
            for h in holes:
                a, b = (h['a0'], h['a1']) if s in 'NW' else (-h['a1'], -h['a0'])
                if h['kind'] in ('win', 'archwin', 'navy') and zb < h['z0'] < zb + FH and w['t0'] < (a + b) / 2 < w['t1']:
                    wins.append((w, a, b, h['kind']))
                    if holes_out is not None:
                        holes_out.append((w, a, b, h['z0'], h['z1']))
        else:
            wall_face(K, w['axis'], w['c'], w['n'], w['t0'], w['t1'], zb, zc,
                      [(a, b, zb + z0, zb + z1) for a, b, z0, z1 in w['holes']], bands, zb)
    K.walls = W
    return wins


def window_dressing(K, wins, zb):
    """Curtains gathered at the piers, a curtain box, radiators under the windows (as room_shell)."""
    fx = K.fix
    by_wall = {}
    for w, a, b, kind in wins:
        by_wall.setdefault(id(w), (w, []))[1].append((a, b, kind))
    for w, ws in by_wall.values():
        ws.sort()
        if all(q[2] == 'win' for q in ws):
            wall_box(fx, w, w['t0'], w['t1'], 0.0, 0.2, zb + 3.0, zb + 3.22, K.pi('pelmet'))
        piers = [w['t0'] + 0.2] + [(p[1] + q[0]) / 2 for p, q in zip(ws, ws[1:])] + [w['t1'] - 0.2]
        for p in piers:
            for j in range(3):
                o = (j - 1) * 0.11
                wall_box(fx, w, p + o - 0.06, p + o + 0.06, 0.07 + (j % 2) * 0.03, 0.17 - (j % 2) * 0.03,
                         zb + 0.95, zb + 2.98, K.pi('curtain'))
        for a, b, _k in ws:
            m = (a + b) / 2
            wall_box(fx, w, m - 0.6, m + 0.6, 0.06, 0.11, zb + 0.2, zb + 0.67, K.pi('radiator'))
            for j in range(10):
                xx = m - 0.55 + j * 0.122
                wall_box(fx, w, xx - 0.025, xx + 0.025, 0.04, 0.16, zb + 0.15, zb + 0.72, K.pi('radiator'))


def room_lamps(K, R, P, L, D, zb):
    """Hanging LED lights, long side toward the board, three across (t117, t350)."""
    fx = K.fix
    zc = zb + CEIL_R
    n = max(2, round((L - 3.9) / 3.0) + 1)
    hi, lo = (L - 2.4, 1.5) if L >= 5.5 else (L * 0.7, L * 0.3)
    us = [hi - i * (hi - lo) / (n - 1) for i in range(n)]
    vs = [1.6, D / 2, D - 1.6]
    zl = zb + 2.72
    along_x = R['facing'] in ('W', 'E')
    for u in us:
        for v in vs:
            _lb(fx, P, u - 0.6, v - 0.11, zl, u + 0.6, v + 0.11, zl + 0.05, K.pi('lamp_body'))
            _lb(fx, P, u - 0.58, v - 0.095, zl - 0.004, u + 0.58, v + 0.095, zl, K.pi('lamp'))
            x, y = P(u, v)
            area_light(K.C, K.prefix, (x, y, zl - 0.01), 1.16 if along_x else 0.19, 0.19 if along_x else 1.16, P_ROOM)
            for s in (-0.45, 0.45):
                p = P(u + s, v)
                fx.cyl((p[0], p[1], zl + 0.05), (p[0], p[1], zc), 0.003, mat=K.pi('inox'), seg=5)


def class_shell(K, R):
    """Walls, windows, curtains, radiators, lamps and the things fixed to the back and side walls of one of the
    rooms beyond (the desks and the board are the shared furniture model)."""
    k = R['k']
    zb = zf(k)
    zc = zb + CEIL_R
    wins = room_walls(K, R, B_CLASS)
    window_dressing(K, wins, zb)
    L, D, P, _ = room_frame(R)
    fx = K.fix
    _lb(fx, P, L / 2 - 0.15, 0.0, zc - 0.45, L / 2 + 0.15, D, zc, K.pi('white'))      # beam across (t117)
    room_lamps(K, R, P, L, D, zb)
    side = R['facing'] in ('W', 'E')
    if side:
        # back wall (no windows): the big picture, two blank notices, two dispensers (t117, t350, t358)
        bx, bs = P(0.0, D / 2)
        ax = 'y'
        sg = 1 if R['facing'] == 'W' else -1
        w, h, z0 = min(4.6, D - 2.6), 1.2, zb + 1.55
        _lb(fx, P, 0.0, D / 2 - w / 2 - 0.05, z0 - 0.05, 0.02, D / 2 + w / 2 + 0.05, z0 + h + 0.05, K.pi('cabinet'))
        pic(K, 'tin_painting', ax, bx + sg * 0.025, sg, bs, w / 2, z0, z0 + h)
        for v in (D / 2 - w / 2 - 0.65, D / 2 + w / 2 + 0.65):
            _lb(fx, P, 0.0, v - 0.3, zb + 1.6, 0.015, v + 0.3, zb + 2.4, K.pi('board'))
        for v in (D / 2 - 1.1, D / 2 + 1.1):
            _lb(fx, P, 0.0, v - 0.12, zb + 0.95, 0.12, v + 0.12, zb + 1.30, K.pi('cabinet'))
        # white cabinets on the corridor wall between the doors (t182)
        fd, bd = class_doors(R['x0'], R['x1'], R['side'])
        a, b = min(fd[1], bd[1]) + 0.5, max(fd[0], bd[0]) - 0.5
        cw = R['walls'][-1]
        wall_box(fx, cw, a, b, 0.0, 0.36, zb + 1.30, zb + 2.20, K.pi('cabinet'))
        nc = max(2, round((b - a) / 0.6))
        for i in range(1, nc):
            m = a + (b - a) * i / nc
            wall_box(fx, cw, m - 0.004, m + 0.004, 0.36, 0.362, zb + 1.32, zb + 2.18, K.pi('frame_grey'))
        # bin and broom in the back corner on the corridor side
        p = P(0.35, 0.35)
        fx.cyl((p[0], p[1], zb), (p[0], p[1], zb + 0.5), 0.16, mat=K.pi('bin'), seg=14)
    else:
        # deep rooms facing south: windows on the back wall; a row of lockers along the right-hand wall at the back
        n = int(min(4.0, L - 9.5) / 0.5) if L > 10.0 else 4
        for i in range(n):
            _lb(fx, P, 0.3 + i * 0.5, 0.0, zb, 0.78 + i * 0.5, 0.45, zb + 1.85, K.pi('cabinet'))
            _lb(fx, P, 0.3 + i * 0.5, 0.45, zb + 0.06, 0.78 + i * 0.5, 0.452, zb + 1.8, K.pi('frame_grey'))
        p = P(L - 1.5, 0.35)                          # bin at the front (not by a radiator: no climbing up)
        fx.cyl((p[0], p[1], zb), (p[0], p[1], zb + 0.5), 0.16, mat=K.pi('bin'), seg=14)


def furnish_x(T, name, R, rows, hw=2.35, ac_win=True):
    """Furniture model of the rooms beyond: the board wall, the desks, built in room R's local frame and turned
    into it (as furnish(); the things at the back and side walls are in the room shells, so one model fits
    rooms of the same width and facing however long they are)."""
    import json
    L, D, P, ang = room_frame(R)
    k = R['k']
    C = bpy.data.collections.new(f'teach_cls_{name}')
    bpy.context.scene.collection.children.link(C)
    KF = Kit(T, C, prefix=f'teach_cls_{name}')
    KF.ya, KF.yb = 0.0, D
    KF.chairs = []
    zb = zf(k)
    zc = zb + CEIL_R
    front_wall(KF, L, zb, zc, hw=hw, ac_win=ac_win)
    desks(KF, 0.0, L, zb, rows=rows)
    fx, pi = KF.fix, KF.pi
    lbox(fx, Vector((L - 2.6, 0.06, zb)), 0.0, (-0.45, 0.0, 0.0), (0.45, 0.04, 1.15), pi('board'))
    lbox(fx, Vector((L - 2.6, 0.06, zb)), 0.0, (-0.47, -0.02, 0.0), (0.47, 0.0, 1.17), pi('alu'))
    dome_cam(KF, L - 0.5, D - 0.5, zc)
    obs = KF.finish() + [o for o in C.objects if o.type in ('FONT', 'LIGHT')]
    bpy.context.view_layer.update()
    ox, oy = P(0.0, 0.0)
    M = Matrix.Translation((ox, oy, 0.0)) @ Matrix.Rotation(ang, 4, 'Z')
    for o in obs:
        if o.type == 'MESH':
            o.data.transform(M)
        else:
            o.matrix_world = M @ o.matrix_world
    for c in KF.chairs:
        p = M @ Vector((c[0], c[1], c[2]))
        c[0], c[1], c[3] = p.x, p.y, c[3] + ang
    C['chairs'] = json.dumps([[round(v, 4) for v in c] for c in KF.chairs])
    return C


def furnish_office(T, R):
    """B: the teachers' office (GUESS, no photo): three blocks of eight desks facing each other, a monitor,
    keyboard and papers on each, office chairs, steel filing cabinets along the corridor wall between the doors,
    a water dispenser. One model for the five floors."""
    import json
    k = R['k']
    zb = zf(k)
    i0, i1, j0, j1 = R['box']
    C = bpy.data.collections.new('teach_cls_of')
    bpy.context.scene.collection.children.link(C)
    KF = Kit(T, C, prefix='teach_cls_of')
    KF.chairs = []
    fb, pi = KF.furn, PLAIN.index
    ro = random.Random(26)
    BI = [len(PLAIN) + i for i in range(len(T['book']))]
    yc = (j0 + j1) / 2
    n, dw, gap = 4, 1.2, 1.0
    x0 = i0 + (i1 - i0 - (3 * n * dw + 2 * gap)) / 2
    for blk in range(3):
        bx = x0 + blk * (n * dw + gap)
        # the low frosted screen down the middle of the block
        hbox(fb, bx, yc - 0.015, zb + 0.75, bx + n * dw, yc + 0.015, zb + 1.12, pi('glassblock'))
        hbox(fb, bx, yc - 0.02, zb + 1.12, bx + n * dw, yc + 0.02, zb + 1.14, pi('alu'))
        for i in range(n):
            for sg in (-1, 1):                       # -1: the north row (sits facing south)
                xa, xb = bx + i * dw, bx + (i + 1) * dw
                ya, yb = sorted((yc, yc + sg * 0.7))
                hbox(fb, xa + 0.01, ya, zb + 0.72, xb - 0.01, yb, zb + 0.75, pi('wood'))
                for xx in (xa + 0.04, xb - 0.06):
                    hbox(fb, xx, ya + 0.04, zb, xx + 0.02, yb - 0.04, zb + 0.72, pi('frame_grey'))
                hbox(fb, xb - 0.45, ya + 0.05, zb + 0.08, xb - 0.06, yb - 0.05, zb + 0.70, pi('frame_grey'))   # drawers
                yf = yc + sg * 0.25                  # monitor near the screen, facing the sitter
                hbox(fb, (xa + xb) / 2 - 0.27, yf - 0.012, zb + 0.86, (xa + xb) / 2 + 0.27, yf + 0.012, zb + 1.18, pi('black'))
                hbox(fb, (xa + xb) / 2 - 0.25, yf + sg * 0.013 - 0.001, zb + 0.88, (xa + xb) / 2 + 0.25,
                     yf + sg * 0.013 + 0.001, zb + 1.16, pi('screen_off'))
                hbox(fb, (xa + xb) / 2 - 0.03, yf - 0.03, zb + 0.75, (xa + xb) / 2 + 0.03, yf + 0.03, zb + 0.86, pi('black'))
                yk = yc + sg * 0.5
                hbox(fb, (xa + xb) / 2 - 0.22, yk - 0.07, zb + 0.75, (xa + xb) / 2 + 0.22, yk + 0.07, zb + 0.77, pi('black'))
                z = zb + 0.75                        # papers and books at the side
                px, py = xa + ro.uniform(0.12, 0.25), yc + sg * ro.uniform(0.3, 0.45)
                for _ in range(ro.randint(2, 12)):
                    t = ro.uniform(0.006, 0.03)
                    lbox(fb, Vector((px, py, 0)), ro.uniform(-0.15, 0.15), (-0.105, -0.15, z), (0.105, 0.15, z + t),
                         BI[ro.randrange(len(BI))])
                    z += t
                if ro.random() < 0.5:
                    cp = Vector((xb - 0.15, yc + sg * 0.55, zb + 0.75))
                    fb.cyl(cp, cp + Vector((0, 0, 0.1)), 0.04, mat=pi('bottle2'), seg=10)
                # office chair
                cx, cy = (xa + xb) / 2 + ro.uniform(-0.1, 0.1), yc + sg * (0.7 + 0.42)
                ca = (math.pi / 2 if sg < 0 else -math.pi / 2) + ro.uniform(-0.25, 0.25)   # facing the desk
                o = Vector((cx, cy, zb))
                lbox(fb, o, ca, (-0.23, -0.23, 0.44), (0.23, 0.23, 0.52), pi('black'))
                lbox(fb, o, ca, (-0.27, -0.21, 0.58), (-0.22, 0.21, 1.05), pi('black'))
                fb.cyl((cx, cy, zb + 0.08), (cx, cy, zb + 0.44), 0.025, mat=pi('inox'), seg=8)
                for a in range(5):
                    aa = ca + a * 2 * math.pi / 5
                    lbox(fb, o, aa, (0.0, -0.02, 0.05), (0.3, 0.02, 0.09), pi('black'))
                KF.chairs.append([cx, cy, zb, ca])
    # filing cabinets along the corridor wall between the doors; a dispenser and a bin by the east door
    a, b = CORE_E + 4.5 + 0.9, CORE_W - 4.5 - 0.9
    m = a
    while m + 0.9 <= b:
        hbox(fb, m + 0.01, j0, zb, m + 0.89, j0 + 0.45, zb + 1.85, pi('steel_grey'))
        hbox(fb, m + 0.44, j0 + 0.45, zb + 0.05, m + 0.46, j0 + 0.452, zb + 1.8, pi('frame_grey'))
        for hz in (0.9, 1.1):
            hbox(fb, m + 0.38, j0 + 0.45, zb + hz, m + 0.52, j0 + 0.47, zb + hz + 0.02, pi('inox'))
        m += 0.9
    hbox(fb, i0 + 0.3, j0 + 0.3, zb, i0 + 0.62, j0 + 0.62, zb + 1.0, pi('lamp_body'))
    fb.cyl((i0 + 0.46, j0 + 0.46, zb + 1.0), (i0 + 0.46, j0 + 0.46, zb + 1.42), 0.14, mat=pi('water'), seg=14)
    fb.cyl((i0 + 0.35, j1 - 0.35, zb), (i0 + 0.35, j1 - 0.35, zb + 0.5), 0.16, mat=pi('bin'), seg=14)
    KF.finish()
    C['chairs'] = json.dumps([[round(v, 4) for v in c] for c in KF.chairs])
    return C


def office_shell(K, R):
    zb = zf(R['k'])
    wins = room_walls(K, R, B_LOBBY)
    window_dressing(K, wins, zb)
    i0, i1, j0, j1 = R['box']
    L, D = i1 - i0, j1 - j0
    room_lamps(K, dict(R, facing='W'), lambda u, v: (i0 + u, j0 + v), L, D, zb)


def flight_x(s, lane, x_from, x_to, z_from, nr=NR, rise=RISE, tread=TREAD):
    """A flight running along x (flight() runs along y): built along y, then x and y swapped (a mirror: the
    faces are turned back)."""
    s.bm.verts.ensure_lookup_table()
    s.bm.faces.ensure_lookup_table()
    n0, f0 = len(s.bm.verts), len(s.bm.faces)
    flight(s, lane[0], lane[1], x_from, x_to, z_from)
    s.bm.verts.ensure_lookup_table()
    s.bm.faces.ensure_lookup_table()
    for v in s.bm.verts[n0:]:
        v.co.x, v.co.y = v.co.y, v.co.x
    bmesh.ops.reverse_faces(s.bm, faces=list(s.bm.faces[f0:]))


def _newels(fx, mi, P, t_from, t_end, d, z_from):
    """Posts at both ends of a flight's rail, standing on the landings just off the first and last riser."""
    fx.cyl(P(t_from - d * 0.03, z_from), P(t_from - d * 0.03, z_from + 0.9 + RISE + 0.02), 0.02, mat=mi, seg=10)
    fx.cyl(P(t_from - d * 0.03, z_from + 0.9 + RISE), P(t_from, z_from + 0.9 + RISE), 0.025, mat=mi, seg=10)
    z_end = z_from + NR * RISE
    fx.cyl(P(t_end + d * 0.03, z_end), P(t_end + d * 0.03, z_end + 0.92), 0.02, mat=mi, seg=10)
    fx.cyl(P(t_end, z_end + 0.9), P(t_end + d * 0.03, z_end + 0.9), 0.025, mat=mi, seg=10)


def rail_x(K, y, x_from, x_to, z_from, posts=True):
    d = 1 if x_to > x_from else -1
    fx, mi = K.fix, K.pi('inox')
    if posts:
        _newels(fx, mi, lambda t, z: (t, y, z), x_from, x_from + d * (NR - 1) * TREAD, d, z_from)
    x_end = x_from + d * (NR - 1) * TREAD
    z_end = z_from + NR * RISE
    fx.cyl((x_from, y, z_from + 0.9 + RISE), (x_end, y, z_end + 0.9), 0.025, mat=mi, seg=10)
    for i in range(NR - 1):
        x = x_from + d * (i + 0.5) * TREAD
        z = z_from + (i + 1) * RISE
        fx.cyl((x, y, z), (x, y, z + 0.9 + RISE * 0.5), 0.009, mat=mi, seg=6)


def stair_lamp(K, x, y, z):
    K.fix.cyl((x, y, z - 0.06), (x, y, z), 0.24, mat=K.pi('lamp_body'), seg=20)
    K.fix.cyl((x, y, z - 0.065), (x, y, z - 0.06), 0.2, mat=K.pi('lamp'), seg=20)
    area_light(K.C, K.prefix, (x, y, z - 0.08), 0.4, 0.4, P_STAIR, disk=True)


def east_stair(K):
    """C: the east stair (owner 2026-12-20). The way in: up the steps outside from the south, left in through
    the small east door, right through the fire door, right again up the stair: so the stair runs east, in the
    stair tower and the end block (teach_old estair, end_e), two flights a floor: from the landing (in the tower's
    corner, by the fire door) up east along the corridor side, the half landing in the stair tower (its windows
    are at half-landing height), back west along the north side. West of it, in the tower: the toilets (owner),
    the women's off the landing, the men's off the corridor (restrooms()). GUESS: the plan. 1F-5F.
    Walls run floor to floor (no gap at the slabs, owner 2026-12-20); the slabs reach into the walls."""
    T = K.T
    s = MB('teach_in_stair_x', [T['terrazzo']], K.C)
    ex0, ey0 = EST[0] + WALL_IN, EST[2] + WALL_IN     # the stair tower's inside (east, north faces)
    hy0 = 96.3 + WALL_IN                               # the end block's north face inside
    xl, xw = ESX[0], ESX[1]                            # the floor landing: from the flights' top to the toilets' wall
    ya, yb = WC_Y + PT / 2, YN                         # the landing's north and south faces
    yw = 98.65                                         # the well between the lanes
    lane_up, lane_back = (yw + 0.1, yb), (hy0 + 0.2, yw - 0.1)
    ry_up, ry_back = lane_up[0] + 0.05, lane_back[1] - 0.05   # the rails: on the flights, by the well
    xh = xl - (NR - 1) * TREAD                         # the flights' east end: the half landing from there east
    e = 0.02                                           # slabs reach into the walls
    for k in range(5):
        zb = zf(k)
        top = zf(k + 1) if k < 4 else zf(5) - SLAB
        if k == 0:
            rect_h(K.det['terrazzo'], ex0, ey0, 12.70, yb, zb, True)
            rect_h(K.det['terrazzo'], 12.70, hy0, xl, yb, zb, True)
            rect_h(K.det['terrazzo'], xl, ya, xw, yb, zb, True)
            rect_h(K.det['terrazzo'], xw, ya, WCP[1], WCP[2], zb, True)
        else:
            hbox(s, xl, ya - e, zb - SLAB, xw + e, yb + e, zb, 0)                       # the floor landing
            hbox(s, xw, ya - e, zb - SLAB, WCP[1] + e, WCP[2] + e, zb, 0)               # the toilets' passage
        if k < 4:
            flight_x(s, lane_up, xl, xh, zb)
            flight_x(s, lane_back, xh, xl, zb + FH / 2)
            hbox(s, ex0 - e, ey0 - e, zb + FH / 2 - SLAB, xh, yb + e, zb + FH / 2, 0)    # half landing
            for lane, x0, x1, z0 in ((lane_up, xl, xh, zb), (lane_back, xh, xl, zb + FH / 2)):
                d = 1 if x1 > x0 else -1
                for i in range(NR - 1):
                    xe = x0 + d * i * TREAD
                    ze = z0 + (i + 1) * RISE
                    hbox(K.fix, xe, lane[0] + 0.03, ze, xe + d * 0.05, lane[1] - 0.03, ze + 0.003, K.pi('nosing'))
                rail_x(K, ry_up if lane is lane_up else ry_back, x0, x1, z0)
            # the rail turns across the well on the half landing and on the floor landing above
            zh = zb + FH / 2 + 0.9
            K.fix.cyl((xh - 0.03, ry_back, zh), (xh - 0.03, ry_up, zh), 0.025, mat=K.pi('inox'), seg=10)
            if k < 3:
                zt_ = zf(k + 1) + 0.9
                K.fix.cyl((xl + 0.03, ry_back, zt_), (xl + 0.03, ry_up, zt_), 0.025, mat=K.pi('inox'), seg=10)
            stair_lamp(K, (ex0 + xh) / 2, (ey0 + yb) / 2, zb + FH / 2 + FH - SLAB if k < 3 else zf(5) - SLAB)
        stair_lamp(K, (xl + xw) / 2, (ya + yb) / 2, top if k == 4 else zf(k + 1) - SLAB)
        # walls, floor to floor: the stair tower's (windows), the end block's north wall, the step between them,
        # the corridor wall (fire door), the toilets' walls (west, and north with the women's door)
        inner_wall(K, 'estair', 'E', ey0, yb, zb, top, B_CORR, zb)
        inner_wall(K, 'estair', 'N', ex0, 12.70, zb, top, B_CORR, zb)
        inner_wall(K, 'estair', 'S', ex0, 12.70, zb, top, B_CORR, zb)
        inner_wall(K, 'end_e', 'N', 12.70, 15.05, zb, top, B_CORR, zb)
        wall_face(K, 'y', 12.70, -1, ey0, hy0, zb, top, [], B_CORR, zb)
        wall_face(K, 'y', 15.05, -1, hy0, ya, zb, top, [], B_CORR, zb)
        # (turn left inside the fire door: the passage to the toilets, their entrances facing across it)
        wall_face(K, 'x', ya, 1, 15.05, WCP[1], zb, top, [(WCE[0], WCE[1], zb, zb + DOOR_H)], B_CORR, zb)
        wall_face(K, 'x', yb, -1, 12.70, xw, zb, top, [(ESD[0], ESD[1], zb, zb + DOOR_H)], B_CORR, zb)
        wall_face(K, 'y', xw, -1, WCP[2], yb, zb, top, [], B_CORR, zb)
        wall_face(K, 'x', WCP[2], -1, xw, WCP[1], zb, top, [(WCE[0], WCE[1], zb, zb + DOOR_H)], B_CORR, zb)
        wall_face(K, 'y', WCP[1], -1, ya, WCP[2], zb, top, [], B_CORR, zb)
        if k == 4:                                    # (below the top floor: the passage's floor above)
            rect_h(K.walls, xw, ya, WCP[1], WCP[2], zf(k + 1) - SLAB, False, K.pi('white'))
        _lamps(K, [((xw + WCP[1]) / 2, (ya + WCP[2]) / 2)], zf(k + 1) - SLAB)
        for c_, n_, who in ((ya, 1, 'f'), (WCP[2], -1, 'm')):
            _opening(K, dict(axis='x', c=c_, n=n_), WCE[0], WCE[1], zb)
            # the floor through the wall's thickness (owner 2026-12-22: one looked down through the doorway): from
            # the toilet's floor to the passage slab's edge (e inside the wall; 1F: its floor ends at the wall)
            y0_, y1_ = sorted((c_ - n_ * PT, c_ - n_ * (e if k else 0.0)))
            rect_h(K.det['floor_grey'], WCE[0], y0_, WCE[1], y1_, zb, True)
            wc_sign(K, 'x', c_ + n_ * 0.012, n_, WCE[0] - 0.4, zb, who)
            _curtain(K, dict(axis='x', c=c_, n=n_), WCE[0], WCE[1], zb, f'door_tin_curtain{k}{who}')
        if k == 4:
            rect_h(K.walls, ex0, ey0, 12.70, yb, top, False, K.pi('ceil'))
            rect_h(K.walls, 12.70, hy0, xw, yb, top, False, K.pi('ceil'))
        exit_sign(K, (xl + xw) / 2, yb - 0.3, zf(k + 1) - SLAB if k < 4 else top)
        hydrant(K, 'y', xw, -1, 98.85, 99.5, zb)
        # the fire door from the corridor
        door_set(K, 'x', YC0 - PT / 2, ESD[0], ESD[1], zb, kind='single', transom=False, name=f'door_tin_es{k}',
                 swing=-90.0, vision=None, label_side=1)
    plaza.detail_uv(s)
    s.finish(recalc=False)
    # top floor: guard rail along the landing's edge over the up flight below, from the last rail's post to the
    # wall, balusters on the slab edge
    zt = zf(4)
    mi = K.pi('inox')
    xg = xl + 0.03
    K.fix.cyl((xg, ry_back, zt + 0.9), (xg, ry_up, zt + 0.9), 0.025, mat=mi, seg=10)
    K.fix.cyl((xg, ry_up, zt + 1.05), (xg, yb, zt + 1.05), 0.025, mat=mi, seg=10)
    K.fix.cyl((xg, ry_up, zt), (xg, ry_up, zt + 1.07), 0.02, mat=mi, seg=10)
    y = ry_up + 0.12
    while y < yb - 0.06:
        K.fix.cyl((xg, y, zt), (xg, y, zt + 1.05), 0.009, mat=mi, seg=6)
        y += 0.12
    # the outside door (1F, at the corridor's east end): a grey steel door like the others (GUESS: its colour)
    door_set(K, 'y', 12.70 + WALL_IN / 2, EDOOR[0], EDOOR[1], Z0, kind='single', transom=False, name='door_tin_east',
             swing=-90.0, vision='clear')
    for y0, y1 in ((EDOOR[0] - 0.02, EDOOR[0] + 0.004), (EDOOR[1] - 0.004, EDOOR[1] + 0.02)):   # plaster on the
        hbox(K.fix, 12.70 + WALL_IN / 2 + 0.10, y0, Z0, 12.70 + WALL_IN + 0.004, y1, Z0 + DOOR_H, K.pi('white'))  # reveal inside
    hbox(K.fix, 12.70 + WALL_IN / 2 + 0.10, EDOOR[0] - 0.02, Z0 + DOOR_H - 0.004, 12.70 + WALL_IN + 0.004, EDOOR[1] + 0.02,
         Z0 + DOOR_H + 0.02, K.pi('white'))


# ------------------------------------------------------------------ the grand piano (rear lobby)
PIANO_SEAT = (55.15, 107.55)     # the bench's centre (owner 2026-12-21: where the player stood in his screenshot)
PIANO_FACING = 50.0              # degrees from +x (west) toward +y (south): the pianist faces the south-west corner


def _catmull(pts, sub=4):
    """Open Catmull-Rom through the points (ends kept)."""
    P = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = (Vector(P[j]) for j in (i - 1, i, i + 1, i + 2))
        for k in range(sub):
            t = k / sub
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2
                                    + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)))
    out.append(tuple(pts[-1]))
    return out


def _offset(poly, d):
    """Closed polygon (CCW) moved inward by d (vertex normals)."""
    n = len(poly)
    out = []
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        e0, e1 = (b - a).normalized(), (c - b).normalized()
        n0, n1 = Vector((-e0.y, e0.x)), Vector((-e1.y, e1.x))           # left normals: inward for CCW
        m = (n0 + n1)
        m = m.normalized() if m.length > 1e-6 else n0
        k = d / max(0.35, m.dot(n0))
        out.append(tuple(b + m * k))
    return out


def grand_piano(K, seat, facing):
    """A black lacquered grand piano (owner 2026-12-21; ~1.9 m, a usual school grand, no maker's name: GUESS
    what it is): the case with its curved bentside on three tapered legs on brass castors, the lid up on its long
    stick, inside the gold iron frame with its struts over the spruce soundboard, the strings (copper-wound in the
    bass), the dampers and tuning pins; 88 keys (52 white, 36 black) between the cheek blocks with the red felt
    strip, the music desk, the pedal lyre with three brass pedals; an adjustable bench with a padded top.
    Built in its own frame (x: the pianist's right, y: away from him, z up; origin: the keys' front edge, on the
    floor), then turned and moved. The web sits the player on the bench (bake.json pianos) and lets him play."""
    T = K.T
    mb = MB('teach_in_piano', [T[k] for k in PLAIN], K.C)
    # owner 2026-12-21: wide across (the keyboard too), not so deep: 1.72 m wide, ~1.8 m long, 1.40 m of keys
    HW, SY, KH = 0.86, 0.95, 0.70  # half width, length factor, half the keyboard
    pi = K.pi
    blk, gold, inox = pi('piano_black'), pi('gold'), pi('inox')
    # the case outline (CCW seen from above): the bass side straight, the bentside, the tail
    right = [(0.75, 0.0), (0.75, 0.26), (0.735, 0.39), (0.68, 0.52), (0.585, 0.65), (0.47, 0.78), (0.365, 0.91),
             (0.275, 1.04), (0.205, 1.16), (0.15, 1.27), (0.09, 1.37), (0.0, 1.45), (-0.13, 1.51), (-0.29, 1.545),
             (-0.46, 1.55), (-0.60, 1.525), (-0.70, 1.465), (-0.75, 1.38)]
    right = [(x_ * HW / 0.75, y_ * SY) for x_, y_ in right]
    outer = [(-HW, 0.0)] + _catmull(right, 4)
    outer = outer[::-1] if sum((outer[i][0] * outer[(i + 1) % len(outer)][1] - outer[(i + 1) % len(outer)][0] *
                                outer[i][1]) for i in range(len(outer))) < 0 else outer
    inner = _offset(outer, 0.038)
    zb_, zt, zsb = 0.60, 0.985, 0.70                   # belly, rim top, soundboard
    def ring(o, i_, z, mi, up=True):
        n = len(o)
        for a in range(n):
            b = (a + 1) % n
            q = [(*o[a], z), (*o[b], z), (*i_[b], z), (*i_[a], z)]
            face_n(mb, q, Vector((0, 0, 1 if up else -1)), mi)
    def walls(poly, z0, z1, mi, out=True):
        n = len(poly)
        for a in range(n):
            b = (a + 1) % n
            pa, pb = Vector(poly[a]), Vector(poly[b])
            e = (pb - pa).normalized()
            nrm = Vector((e.y, -e.x, 0)) if out else Vector((-e.y, e.x, 0))
            face_n(mb, [(*pa, z0), (*pb, z0), (*pb, z1), (*pa, z1)], nrm, mi)
    walls(outer, zb_, zt, blk, True)                   # the rim, outside
    walls(inner, zsb, zt, blk, False)                  # and inside
    ring(outer, inner, zt, blk)                        # its top
    face_n(mb, [(*p, zb_) for p in outer], Vector((0, 0, -1)), blk)          # the belly
    face_n(mb, [(*p, zsb) for p in inner], Vector((0, 0, 1)), pi('spruce'))  # the soundboard
    for i in range(1, 10):                             # its ribs show faintly through: thin darker lines
        y = 0.18 * SY * i
        xs = [p[0] for p in inner if abs(p[1] - y) < 0.09]
        if y < 1.45 * SY:
            mb.bar((-HW + 0.05, y, zsb + 0.001), (min(HW - 0.05, max(xs) - 0.03) if xs else 0.5, y - 0.12, zsb + 0.001),
                   0.012, 0.001, pi('wood'))
    # the iron frame: a band round the inside, the front over the pin block, struts to the tail
    pl = _offset(outer, 0.05)
    pl_in = _offset(outer, 0.125)
    zp = 0.80
    ring(pl, pl_in, zp, gold)
    walls(pl_in, zp - 0.05, zp, gold, False)
    hbox(mb, -HW + 0.06, 0.05, zp - 0.06, HW - 0.06, 0.30, zp, gold)          # over the pin block
    hbox(mb, -HW + 0.06, 0.30, zp - 0.06, HW - 0.06, 0.34, zp + 0.02, gold)   # the capo bar
    for x0, x1, y1 in ((-0.42, -0.50, 1.38), (-0.05, -0.25, 1.40), (0.25, 0.02, 1.18), (-0.62, -0.68, 1.30)):
        mb.bar((x0 * HW / 0.75, 0.32, zp - 0.01), (x1 * HW / 0.75, y1 * SY, zp - 0.01), 0.05, 0.04, gold)
    # tuning pins in two staggered rows, the strings, the dampers
    ys_end = lambda x: max([p[1] for p in inner if abs(p[0] - x) < 0.05] or [0.6]) - 0.09
    x = -HW + 0.09
    i = 0
    while x < HW - 0.08:
        bass = x < -0.30
        y1 = ys_end(x + (0.16 if bass else 0.0))
        mb.bar((x, 0.33, zp + 0.035 + (0.015 if bass else 0.0)), (x + (0.16 if bass else 0.0), y1, zp + 0.03 + (0.015 if bass else 0)),
               0.0028 if bass else 0.0014, 0.002, pi('copper') if bass else inox)
        hbox(mb, x - 0.002, 0.10 + 0.05 * (i % 2), zp, x + 0.002, 0.104 + 0.05 * (i % 2), zp + 0.03, inox)   # pin
        if x < 0.40:                                   # (no dampers in the top treble)
            hbox(mb, x - 0.005, 0.37, zp + 0.05, x + 0.005, 0.43, zp + 0.08, blk)
            hbox(mb, x - 0.004, 0.375, zp + 0.045, x + 0.004, 0.425, zp + 0.05, pi('felt_red'))
        x += 0.0175
        i += 1
    hbox(mb, -HW + 0.05, 0.355, zp + 0.08, 0.42, 0.445, zp + 0.10, blk)       # the damper rail
    # lid: hinged along the bass side, up at 40 degrees on its long stick; the front flap folded back on it
    th = math.radians(40.0)
    lid = [(-HW, 0.27), (HW, 0.27)] + [p for p in outer if p[1] > 0.27 and p[0] > -HW + 0.001]
    def L(x, y, z):                                    # lid point (flat lid coordinates) -> raised
        d = x + HW
        return (-HW + d * math.cos(th) - (z - zt) * math.sin(th), y, zt + d * math.sin(th) + (z - zt) * math.cos(th))
    for z, up in ((zt + 0.004, False), (zt + 0.026, True)):
        face_n(mb, [L(px, py, z) for px, py in lid], Vector((-math.sin(th), 0, math.cos(th))) * (1 if up else -1), blk)
    n = len(lid)
    for a in range(n):
        b = (a + 1) % n
        pa, pb = lid[a], lid[b]
        q = [L(*pa, zt + 0.004), L(*pb, zt + 0.004), L(*pb, zt + 0.026), L(*pa, zt + 0.026)]
        e = Vector((pb[0] - pa[0], pb[1] - pa[1]))
        nr = Vector((e.y, -e.x)).normalized()
        nn = Vector((nr.x * math.cos(th), nr.y, nr.x * math.sin(th)))
        face_n(mb, q, nn, blk)
    flap = [(-HW + 0.02, 0.29), (HW - 0.02, 0.29), (HW - 0.02, 0.56), (-HW + 0.02, 0.56)]   # the folded front flap
    for z, up in ((zt + 0.026, False), (zt + 0.046, True)):
        face_n(mb, [L(px, py, z) for px, py in flap], Vector((-math.sin(th), 0, math.cos(th))) * (1 if up else -1), blk)
    for a in range(4):
        pa, pb = flap[a], flap[(a + 1) % 4]
        q = [L(*pa, zt + 0.026), L(*pb, zt + 0.026), L(*pb, zt + 0.046), L(*pa, zt + 0.046)]
        e = Vector((pb[0] - pa[0], pb[1] - pa[1]))
        nr = Vector((e.y, -e.x)).normalized()
        face_n(mb, q, Vector((nr.x * math.cos(th), nr.y, nr.x * math.sin(th))), blk)
    for y in (0.40, 0.95 * SY, 1.40 * SY):            # the brass hinges on the bass side
        mb.cyl((-HW - 0.002, y - 0.05, zt + 0.004), (-HW - 0.002, y + 0.05, zt + 0.004), 0.008, mat=gold, seg=8)
    sb = (0.555 * HW / 0.75, 0.70 * SY)               # the long stick, from its cup on the rim to the lid
    top = L(sb[0] + 0.06, sb[1], zt + 0.004)
    mb.cyl((sb[0], sb[1], zt), top, 0.011, mat=blk, seg=8)
    mb.cyl((sb[0], sb[1], zt), (sb[0], sb[1], zt + 0.012), 0.022, mat=gold, seg=10)
    # the keys and their frame
    hbox(mb, -HW, -0.34, 0.60, HW, 0.0, 0.665, blk)                         # the key bed
    for sg in (-1, 1):                                 # cheek blocks, rounded at the front top
        x0, x1 = sorted((sg * KH, sg * HW))
        hbox(mb, x0, -0.34, 0.60, x1, 0.02, 0.76, blk)
        mb.cyl((x0, -0.30, 0.76), (x1, -0.30, 0.76), 0.04, mat=blk, seg=12)
        hbox(mb, x0, -0.30, 0.72, x1, 0.02, 0.80, blk)
    hbox(mb, -KH, -0.348, 0.665, KH, -0.332, 0.722, blk)              # the key slip
    hbox(mb, -KH, -0.15, 0.665, KH, 0.02, 0.84, blk)                  # the name board (no name)
    hbox(mb, -KH, -0.153, 0.735, KH, -0.15, 0.748, pi('felt_red'))   # felt strip
    hbox(mb, -KH, -0.04, 0.84, KH, 0.04, 0.97, blk)                   # the fallboard, pushed in
    W = 2 * KH / 52
    names = 'ABCDEFG'
    for i in range(52):                                # A0 .. C8
        x0 = -KH + i * W
        hbox(mb, x0 + 0.0006, -0.332, 0.668, x0 + W - 0.0006, -0.15, 0.735, pi('key_white'))
        if names[i % 7] in 'ACDFG' and i < 51:         # a black key after A, C, D, F and G
            xc = x0 + W
            hbox(mb, xc - 0.0074, -0.245, 0.72, xc + 0.0074, -0.15, 0.748, blk)
    # the music desk, leaning back, on its ledge
    hbox(mb, -0.42, 0.06, zt, 0.42, 0.12, zt + 0.03, blk)
    a = math.radians(14)
    for z0, z1, w_ in ((zt + 0.03, zt + 0.34, 0.40),):
        p0 = Vector((0, 0.10, z0))
        q = [(-w_, 0.10, z0), (w_, 0.10, z0), (w_, 0.10 + (z1 - z0) * math.tan(a), z1), (-w_, 0.10 + (z1 - z0) * math.tan(a), z1)]
        face_n(mb, q, Vector((0, -math.cos(a), math.sin(a))), blk)
        face_n(mb, [(x_, y_ + 0.018, z_) for x_, y_, z_ in q], Vector((0, math.cos(a), -math.sin(a))), blk)
        mb.bar((-w_, 0.10, z0), (-w_, 0.10 + (z1 - z0) * math.tan(a), z1), 0.018, 0.018, blk)
        mb.bar((w_, 0.10, z0), (w_, 0.10 + (z1 - z0) * math.tan(a), z1), 0.018, 0.018, blk)
        mb.bar((-w_, 0.10 + (z1 - z0) * math.tan(a), z1), (w_, 0.10 + (z1 - z0) * math.tan(a), z1), 0.018, 0.018, blk)
    # legs: tapered, on brass castors
    for lx, ly in ((-HW + 0.11, 0.10), (HW - 0.11, 0.10), (-0.38, 1.30 * SY)):
        hbox(mb, lx - 0.075, ly - 0.075, 0.54, lx + 0.075, ly + 0.075, zb_, blk)
        mb.cyl((lx, ly, 0.07), (lx, ly, 0.54), 0.04, mat=blk, seg=12, r2=0.058)
        mb.cyl((lx, ly, 0.055), (lx, ly, 0.075), 0.045, mat=gold, seg=12)
        mb.cyl((lx - 0.012, ly, 0.028), (lx + 0.012, ly, 0.028), 0.028, mat=gold, seg=10)
    # the pedal lyre: two posts, the box, three brass pedals, the brace rods to the belly
    for sx in (-0.07, 0.07):
        mb.bar((sx, 0.16, 0.13), (sx * 1.6, 0.16, zb_), 0.03, 0.04, blk)
    hbox(mb, -0.15, 0.08, 0.04, 0.15, 0.22, 0.13, blk)
    for px in (-0.065, 0.0, 0.065):
        hbox(mb, px - 0.014, -0.08, 0.072, px + 0.014, 0.09, 0.086, gold)
        hbox(mb, px - 0.018, -0.10, 0.066, px + 0.018, -0.07, 0.09, gold)
    for sx in (-0.05, 0.05):
        mb.cyl((sx, 0.21, 0.10), (sx * 3, 0.62 * SY, zb_), 0.008, mat=blk, seg=6)
    # the bench: adjustable, black, a buttoned black leather top, knobs either side
    by = -0.72
    bw, bd = 0.29, 0.175
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * (bw - 0.04), by + sy * (bd - 0.04), 0.0), (sx * (bw - 0.045), by + sy * (bd - 0.045), 0.36), 0.022,
                   mat=blk, seg=10, r2=0.026)
    hbox(mb, -bw, by - bd, 0.36, bw, by + bd, 0.42, blk)
    hbox(mb, -bw + 0.01, by - bd + 0.01, 0.42, bw - 0.01, by + bd - 0.01, 0.465, pi('black'))
    for sx in (-1, 1):
        mb.cyl((sx * bw, by, 0.39), (sx * (bw + 0.035), by, 0.39), 0.022, mat=blk, seg=12)
    for bx in (-0.15, 0.0, 0.15):
        hbox(mb, bx - 0.006, by - 0.006, 0.465, bx + 0.006, by + 0.006, 0.467, pi('black'))
    plaza.detail_uv(mb) if False else None
    ob = mb.finish(recalc=False)
    # into place: the bench's centre on the seat, turned to face the corner
    f = Vector((math.cos(math.radians(facing)), math.sin(math.radians(facing)), 0))
    origin = Vector((seat[0], seat[1], Z0)) + f * 0.72
    M = Matrix.Translation(origin) @ Matrix.Rotation(math.radians(facing - 90.0), 4, 'Z')
    ob.data.transform(M)
    ob.data.update()
    # the seat for the web: [x, y, z of the floor, the way the pianist faces (rad from +x)]
    bpy.context.scene['teach_pianos'] = json.dumps([[seat[0], seat[1], Z0, math.radians(facing)]])


def hydrant(K, axis, c, n, t0, t1, zb):
    """Fire hydrant cabinet set in a wall (GUESS): red steel frame 3 cm proud, a glazed door, 0.7-1.5 m up
    (a low box by a walked wall was climbed by the player's capsule)."""
    w = dict(axis=axis, c=c, n=n)
    fx, pi = K.fix, K.pi
    wall_box(fx, w, t0, t1, 0.0, 0.03, zb + 0.7, zb + 1.5, pi('fire_red'))
    wall_box(fx, w, t0 + 0.06, t1 - 0.06, 0.03, 0.032, zb + 0.78, zb + 1.42, pi('door_win'))
    wall_box(fx, w, t1 - 0.12, t1 - 0.09, 0.03, 0.045, zb + 1.05, zb + 1.15, pi('inox'))


def wc_sign(K, axis, c, n, t, zb, who):
    """Toilet sign beside a door: a blue plate with a white figure (no words, GUESS): f a woman (skirt),
    m a man."""
    fx = K.fix
    def B(t0, t1, d0, d1, z0, z1, mi):
        if axis == 'x':
            hbox(fx, t0, c + n * d0, z0, t1, c + n * d1, z1, mi)
        else:
            hbox(fx, c + n * d0, t0, z0, c + n * d1, t1, z1, mi)
    z = zb + 1.45
    B(t - 0.13, t + 0.13, 0.0, 0.012, z, z + 0.34, K.pi('plate_blue'))
    w = K.pi('white')
    B(t - 0.025, t + 0.025, 0.012, 0.016, z + 0.25, z + 0.3, w)                    # head
    if who == 'f':
        for i in range(5):                                                         # skirt, widening down
            hw = 0.03 + i * 0.012
            B(t - hw, t + hw, 0.012, 0.016, z + 0.15 - i * 0.016, z + 0.166 - i * 0.016, w)
        B(t - 0.03, t + 0.03, 0.012, 0.016, z + 0.165, z + 0.235, w)
        B(t - 0.025, t - 0.01, 0.012, 0.016, z + 0.03, z + 0.07, w)
        B(t + 0.01, t + 0.025, 0.012, 0.016, z + 0.03, z + 0.07, w)
    else:
        B(t - 0.04, t + 0.04, 0.012, 0.016, z + 0.13, z + 0.235, w)
        B(t - 0.035, t - 0.005, 0.012, 0.016, z + 0.03, z + 0.13, w)
        B(t + 0.005, t + 0.035, 0.012, 0.016, z + 0.03, z + 0.13, w)


B_WC = [(0.0, 0.10, 'skirt_dark'), (0.10, 2.40, 'wtile'), (2.40, 99, 'white')]


def restrooms(K):
    """The toilets at the east end (owner 2026-12-20: west of the east stair, toilets, not classrooms; in through
    the fire door, right: the stair, left: the men's and the women's facing each other, curtains, no doors;
    the cubicles can be entered), 1F-5F.
    GUESS, no photos (a usual Chinese school toilet): grey anti-slip floor, white tiles to 2.4 m, frosted film
    on the lower half of the windows, squat pans on a step in cubicles (laminate partitions on legs, doors with
    a latch that open, a flush valve, a bin), a vanity counter with basins under a long mirror, a mop sink,
    floor drains, ceiling lights and extract grilles.
    Women's (the tower's north part, entrance on the passage's north side): the basins along the south wall,
    seven cubicles on the west wall, six facing them back to back with a panel; the window side: the mop sink,
    a bucket, the cleaner's mops.
    Men's (south of the passage and west of it, an L; entrance on the passage's south side): three cubicles on
    the west wall, two urinals with a divider, the basins along the corridor wall, the mop sink."""
    fx, pi = K.fix, K.pi
    for k in range(5):
        zb = zf(k)
        zc = zb + CEIL_R
        # ---- women's
        i0, i1, j0, j1 = 15.05 + WALL_IN, 22.70 - WALL_IN, 86.6 + WALL_IN, WC_Y - PT / 2
        R = dict(k=k, box=(i0, i1, j0, j1), walls=[
            _wall('x', j0, 1, i0, i1, ('tower_e', 'N')),
            _wall('y', i0, 1, j0, 96.3, ('tower_e', 'E')), _wall('y', i0, 1, 96.3, j1),
            _wall('y', i1, -1, j0, 92.0, ('tower_e', 'W')), _wall('y', i1, -1, 92.0, j1),
            _wall('x', j1, -1, i0, i1, holes=[(WCE[0], WCE[1], 0.0, DOOR_H)])])
        _wc_shell(K, R)
        _counter(K, dict(axis='x', c=j1, n=-1), WCE[1] + 0.45, i1 - 0.35, zb)
        # cubicles: seven on the west wall (doors face east), six back to back facing them across a 1.4 m aisle
        y = j0 + 0.2
        for i in range(7):
            _stall(K, dict(axis='y', c=i1, n=-1), y, y + 1.0, zb, door_lo=False, name=f'door_tin_wcs{k}f{i}')
            y += 1.0
        xb = i1 - 1.3 - 1.4 - 1.3                      # the middle row's back
        hbox(fx, xb - 0.03, j0 + 0.6, zb, xb, j0 + 6.6, zb + 2.0, pi('cabinet'))
        y = j0 + 0.6
        for i in range(6):
            _stall(K, dict(axis='y', c=xb, n=1), y, y + 1.0, zb, door_lo=True, name=f'door_tin_wcs{k}f{7 + i}')
            y += 1.0
        _mop_sink(K, dict(axis='x', c=j0, n=1), i0 + 0.15, i0 + 0.85, zb)
        _bucket(K, i0 + 1.35, j0 + 0.35, zb)
        for xx, yy in ((i1 - 2.0, j0 + 3.6), (i0 + 1.4, j0 + 4.5), (18.6, j1 - 1.3)):
            _drain(K, xx, yy, zb)
        _lamps(K, [(i1 - 2.0, j0 + 1.8), (i1 - 2.0, j0 + 5.3), (i0 + 1.4, j0 + 2.5), (i0 + 1.4, j0 + 6.0),
                   ((i0 + i1) / 2, j1 - 1.1)], zc)
        _vent(K, i1 - 2.0, j0 + 3.6, zc)
        _vent(K, i0 + 1.4, j0 + 4.3, zc)
        # ---- men's: an L, the east part under the passage, the west part the strip's full depth
        ex0_, ex1_, ey0_ = 17.5, 19.7, WCP[2] + PT        # east part x, its north face
        wx1, wy0, wy1 = 22.70 - PT / 2, WC_Y + PT / 2, YN  # west part: x ex1_..wx1, y wy0..wy1
        W = K.walls
        K.walls = K.rooms
        for a, b, c, d in ((ex0_, ey0_, ex1_, wy1), (ex1_, wy0, wx1, wy1)):
            rect_h(K.det['floor_grey'], a, b, c, d, zb, True)
            rect_h(K.walls, a, b, c, d, zc, False, K.pi('white'))
        wall_face(K, 'x', ey0_, 1, ex0_, ex1_, zb, zc, [(WCE[0], WCE[1], zb, zb + DOOR_H)], B_WC, zb)
        wall_face(K, 'y', ex0_, 1, ey0_, wy1, zb, zc, [], B_WC, zb)
        wall_face(K, 'x', wy1, -1, ex0_, wx1, zb, zc, [], B_WC, zb)
        wall_face(K, 'y', wx1, -1, wy0, wy1, zb, zc, [], B_WC, zb)
        wall_face(K, 'x', wy0, 1, ex1_, wx1, zb, zc, [], B_WC, zb)
        wall_face(K, 'y', ex1_, 1, wy0, ey0_, zb, zc, [], B_WC, zb)
        K.walls = W
        y = wy0 + 0.1
        for i in range(3):                            # cubicles on the west wall
            _stall(K, dict(axis='y', c=wx1, n=-1), y, y + 1.0, zb, door_lo=False, name=f'door_tin_wcs{k}m{i}')
            y += 1.0
        wn = dict(axis='x', c=wy0, n=1)
        for i in range(2):                            # urinals on the north wall, a divider between
            _urinal(K, wn, ex1_ + 0.4 + i * 0.7, zb)
        wall_box(fx, wn, ex1_ + 0.735, ex1_ + 0.765, 0.0, 0.45, zb + 0.55, zb + 1.5, pi('cabinet'))
        _counter(K, dict(axis='x', c=wy1, n=-1), ex0_ + 0.15, ex1_ - 0.1, zb)
        _mop_sink(K, dict(axis='x', c=wy1, n=-1), wx1 - 1.0, wx1 - 0.3, zb)
        _drain(K, 18.6, ey0_ + 0.5, zb)
        _drain(K, ex1_ + 0.9, wy0 + 1.4, zb)
        _lamps(K, [((ex0_ + ex1_) / 2, (ey0_ + wy1) / 2), (ex1_ + 0.8, (wy0 + wy1) / 2)], zc)
        _vent(K, ex1_ + 0.8, wy0 + 0.7, zc)


def _opening(K, w, t0, t1, zb):
    """A doorway with no door (the toilets' entrances): tiled reveals through the wall, the head, a stainless
    corner guard on the jambs."""
    fx, pi = K.fix, K.pi
    depth = PT
    wall_box(fx, w, t0 - 0.004, t0, -depth, 0.0, zb, zb + DOOR_H, pi('stone_white'))
    wall_box(fx, w, t1, t1 + 0.004, -depth, 0.0, zb, zb + DOOR_H, pi('stone_white'))
    wall_box(fx, w, t0, t1, -depth, 0.0, zb + DOOR_H, zb + DOOR_H + 0.004, pi('white'))
    for t in (t0, t1):
        wall_box(fx, w, t - 0.015, t + 0.015, -0.01, 0.01, zb + 0.1, zb + 1.8, pi('inox'))


def _curtain(K, w, t0, t1, zb, name):
    """Door curtain (owner 2026-12-20: plain blue cloth hanging from the top, a little over half way down, not
    drawn to the floor) on a rod across the doorway, on the passage side, in soft pleats; a door_ object the
    web does not collide with (one walks through it)."""
    T = K.T
    mb = MB(f'{name}_0', [T[k] for k in PLAIN] + [label_mat()], K.C)
    a, b = t0 - 0.06, t1 + 0.06
    zt, zh = zb + DOOR_H + 0.04, zb + 0.95             # the rod's height, the hem (1.2 m of cloth)
    n = 12
    for i in range(n):                                 # pleats: strips set alternately forward and back
        p0, p1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
        d0 = 0.035 if i % 2 else 0.055
        wall_box(mb, w, p0 - 0.004, p1 + 0.004, d0, d0 + 0.008, zh + (0.01 if i % 3 == 1 else 0.0), zt,
                 K.pi('blue'))
    ob = mb.finish(recalc=False)
    ob['door_swing'] = 0.0
    fx = K.fix                                        # the rod and its brackets stay on the wall
    wall_box(fx, w, a - 0.08, b + 0.08, 0.04, 0.055, zt, zt + 0.015, K.pi('inox'))
    for t in (a - 0.06, b + 0.06):
        wall_box(fx, w, t - 0.01, t + 0.01, 0.0, 0.06, zt - 0.02, zt + 0.03, K.pi('inox'))


def _wc_shell(K, R):
    """Walls and floor of a toilet, frosted film on the lower half of its windows."""
    hs = []
    room_walls(K, R, B_WC, floor='floor_grey', holes_out=hs)
    for w, a, b, z0, z1 in hs:
        wall_box(K.fix, w, a, b, -0.10, -0.095, z0, z0 + (z1 - z0) * 0.55, K.pi('glassblock'))


def _lamps(K, pts, zc):
    """Square LED panels in the ceiling."""
    for x, y in pts:
        hbox(K.fix, x - 0.31, y - 0.31, zc - 0.014, x + 0.31, y + 0.31, zc, K.pi('lamp_body'))
        hbox(K.fix, x - 0.29, y - 0.29, zc - 0.016, x + 0.29, y + 0.29, zc - 0.014, K.pi('lamp'))
        area_light(K.C, K.prefix, (x, y, zc - 0.02), 0.58, 0.58, P_CORR * 0.7)


def _vent(K, x, y, zc):
    """Extract fan grille in the ceiling."""
    fx = K.fix
    hbox(fx, x - 0.15, y - 0.15, zc - 0.012, x + 0.15, y + 0.15, zc, K.pi('lamp_body'))
    for i in range(7):
        t = y - 0.105 + i * 0.035
        hbox(fx, x - 0.11, t - 0.008, zc - 0.016, x + 0.11, t + 0.008, zc - 0.012, K.pi('frame_grey'))


def _drain(K, x, y, zb):
    """Square stainless floor drain."""
    hbox(K.fix, x - 0.06, y - 0.06, zb, x + 0.06, y + 0.06, zb + 0.003, K.pi('inox'))
    for i in range(4):
        t = x - 0.036 + i * 0.024
        hbox(K.fix, t - 0.005, y - 0.04, zb + 0.003, t + 0.005, y + 0.04, zb + 0.0035, K.pi('black'))


def _stall(K, w, t0, t1, zb, door_lo=True, name=None):
    """One squat-toilet cubicle against a wall (w as wall_box), 1.3 m deep: a 15 cm tiled step, the white
    ceramic pan (rim, bowl, outlet) with the flush pipe and push valve on the wall behind, a bin, a hook;
    laminate partitions to 1.95 m on stainless legs either side, the door (shut, latch showing 'vacant'
    green) hung at the front, a gap under it."""
    fx, pi = K.fix, K.pi
    d = 1.3
    zs = zb + 0.15
    wall_box(fx, w, t0, t1, 0.0, d - 0.02, zb, zs, pi('stone_white'))
    wall_box(fx, w, t0, t1, d - 0.02, d, zb, zs - 0.01, pi('skirt_dark'))           # dark tile riser
    m = (t0 + t1) / 2
    wall_box(fx, w, m - 0.21, m + 0.21, 0.28, 0.95, zs, zs + 0.012, pi('board'))    # pan rim
    wall_box(fx, w, m - 0.15, m + 0.15, 0.34, 0.80, zs + 0.012, zs + 0.013, pi('stone_white'))  # bowl
    wall_box(fx, w, m - 0.07, m + 0.07, 0.38, 0.52, zs + 0.013, zs + 0.014, pi('black'))       # outlet
    for s in (-1, 1):                                # foot treads
        wall_box(fx, w, m + s * 0.17 - 0.035, m + s * 0.17 + 0.035, 0.55, 0.82, zs + 0.012, zs + 0.016, pi('board'))
    # flush: valve on the wall, pipe down behind the pan
    wall_box(fx, w, m - 0.012, m + 0.012, 0.03, 0.055, zs + 0.05, zs + 0.95, pi('inox'))
    wall_box(fx, w, m - 0.05, m + 0.05, 0.0, 0.08, zs + 0.95, zs + 1.05, pi('inox'))
    wall_box(fx, w, m - 0.012, m + 0.012, 0.03, 0.055, zs + 0.012, zs + 0.06, pi('inox'))
    wall_box(fx, w, m - 0.04, m + 0.04, 0.03, 0.28, zs + 0.01, zs + 0.04, pi('board'))
    # bin in the corner, a hook on the partition
    tb = t0 + 0.18 if door_lo else t1 - 0.18
    if w['axis'] == 'x':
        fx.cyl((tb, w['c'] + w['n'] * 0.2, zs), (tb, w['c'] + w['n'] * 0.2, zs + 0.3), 0.11, mat=pi('bin'), seg=12)
    else:
        fx.cyl((w['c'] + w['n'] * 0.2, tb, zs), (w['c'] + w['n'] * 0.2, tb, zs + 0.3), 0.11, mat=pi('bin'), seg=12)
    # partitions on legs (the wall end ones), the front: pilasters and the door
    for t in (t0, t1):
        wall_box(fx, w, t - 0.012, t + 0.012, 0.0, d, zs + 0.12, zb + 1.95, pi('cabinet'))
        wall_box(fx, w, t - 0.02, t + 0.02, d - 0.06, d - 0.02, zb, zs + 0.12, pi('inox'))
        wall_box(fx, w, t - 0.02, t + 0.02, d - 0.06, d, zb + 1.93, zb + 1.97, pi('alu'))
    hk = t1 - 0.06 if door_lo else t0 + 0.06
    wall_box(fx, w, hk - 0.015, hk + 0.015, 0.6, 0.66, zb + 1.6, zb + 1.64, pi('inox'))
    wall_box(fx, w, t0 + 0.012, t0 + 0.06, d - 0.03, d, zs + 0.12, zb + 1.95, pi('cabinet'))
    wall_box(fx, w, t1 - 0.06, t1 - 0.012, d - 0.03, d, zs + 0.12, zb + 1.95, pi('cabinet'))
    wall_box(fx, w, t0 + 0.04, t1 - 0.04, d - 0.04, d, zb + 1.95, zb + 1.97, pi('alu'))    # head rail
    # the door: an interactive door_ object hinged on its pilaster, opening inward (owner: one can go in)
    dm = MB(f'{name}_0', [K.T[k_] for k_ in PLAIN] + [label_mat()], K.C) if name else fx
    a, b = t0 + 0.066, t1 - 0.066
    wall_box(dm, w, a, b, d - 0.025, d - 0.005, zb + 0.18, zb + 1.93, pi('cabinet'))
    lt = b - 0.08 if door_lo else a + 0.08          # latch: a little indicator and a knob (both faces)
    wall_box(dm, w, lt - 0.04, lt + 0.04, d - 0.005, d + 0.008, zb + 1.0, zb + 1.06, pi('inox'))
    wall_box(dm, w, lt - 0.02, lt + 0.02, d + 0.008, d + 0.01, zb + 1.015, zb + 1.045, pi('green_tape'))
    wall_box(dm, w, lt - 0.03, lt + 0.03, d - 0.035, d - 0.025, zb + 1.0, zb + 1.06, pi('inox'))
    hg = a + 0.02 if door_lo else b - 0.02          # hinges
    for z in (zb + 0.35, zb + 1.7):
        wall_box(dm, w, hg - 0.02, hg + 0.02, d - 0.03, d + 0.01, z, z + 0.08, pi('inox'))
    if name:
        ob = dm.finish(recalc=False)
        th, dh = (a if door_lo else b), d - 0.015
        c, n = w['c'], w['n']
        if w['axis'] == 'x':
            hinge, v, inward = Vector((th, c + n * dh, zb)), ((1 if door_lo else -1), 0), (0, -n)
        else:
            hinge, v, inward = Vector((c + n * dh, th, zb)), (0, (1 if door_lo else -1)), (-n, 0)
        ob.data.transform(Matrix.Translation(-hinge))
        ob.location = hinge
        ob['door_swing'] = 90.0 if (-v[1], v[0]) == inward else -90.0


def _urinal(K, w, t, zb):
    """Wall-hung white ceramic urinal with its exposed flush valve."""
    fx, pi = K.fix, K.pi
    wall_box(fx, w, t - 0.18, t + 0.18, 0.0, 0.10, zb + 0.45, zb + 1.08, pi('board'))
    wall_box(fx, w, t - 0.17, t + 0.17, 0.10, 0.32, zb + 0.55, zb + 0.62, pi('board'))   # lip
    wall_box(fx, w, t - 0.18, t - 0.15, 0.10, 0.32, zb + 0.55, zb + 1.02, pi('board'))   # sides
    wall_box(fx, w, t + 0.15, t + 0.18, 0.10, 0.32, zb + 0.55, zb + 1.02, pi('board'))
    wall_box(fx, w, t - 0.15, t + 0.15, 0.10, 0.12, zb + 0.62, zb + 1.04, pi('stone_white'))  # inside
    wall_box(fx, w, t - 0.18, t + 0.18, 0.10, 0.30, zb + 1.02, zb + 1.08, pi('board'))
    wall_box(fx, w, t - 0.012, t + 0.012, 0.03, 0.055, zb + 1.08, zb + 1.32, pi('inox'))
    wall_box(fx, w, t - 0.045, t + 0.045, 0.0, 0.08, zb + 1.32, zb + 1.42, pi('inox'))
    wall_box(fx, w, t - 0.03, t + 0.03, 0.12, 0.2, zb + 0.6, zb + 0.605, pi('inox'))       # strainer


def _counter(K, w, t0, t1, zb):
    """Vanity: a stone counter on a tiled plinth with white basins, pillar taps, a soap dispenser, the long
    mirror over it."""
    fx, pi = K.fix, K.pi
    wall_box(fx, w, t0, t1, 0.0, 0.55, zb + 0.80, zb + 0.84, pi('granite_black'))
    wall_box(fx, w, t0, t1, 0.53, 0.55, zb + 0.68, zb + 0.80, pi('granite_black'))        # apron
    wall_box(fx, w, t0, t1, 0.0, 0.5, zb, zb + 0.08, pi('skirt_dark'))
    for t in (t0 + 0.05, t1 - 0.12):
        wall_box(fx, w, t, t + 0.07, 0.0, 0.5, zb + 0.08, zb + 0.80, pi('stone_white'))    # legs
    n = max(1, int((t1 - t0) / 0.75))
    for i in range(n):
        m = t0 + (t1 - t0) * (i + 0.5) / n
        wall_box(fx, w, m - 0.22, m + 0.22, 0.12, 0.48, zb + 0.84, zb + 0.845, pi('board'))   # basin rim
        wall_box(fx, w, m - 0.17, m + 0.17, 0.16, 0.44, zb + 0.845, zb + 0.846, pi('stone_white'))
        wall_box(fx, w, m - 0.025, m + 0.025, 0.28, 0.32, zb + 0.846, zb + 0.847, pi('inox'))
        wall_box(fx, w, m - 0.016, m + 0.016, 0.05, 0.08, zb + 0.84, zb + 1.06, pi('inox'))   # tap
        wall_box(fx, w, m - 0.016, m + 0.016, 0.05, 0.20, zb + 1.04, zb + 1.07, pi('inox'))
        if i < n - 1:
            sm = t0 + (t1 - t0) * (i + 1) / n
            wall_box(fx, w, sm - 0.04, sm + 0.04, 0.0, 0.09, zb + 1.05, zb + 1.25, pi('lamp_body'))  # soap
    wall_box(fx, w, t0, t1, 0.0, 0.006, zb + 1.15, zb + 1.95, pi('clear'))
    wall_box(fx, w, t0 - 0.015, t1 + 0.015, 0.0, 0.004, zb + 1.135, zb + 1.965, pi('alu'))


def _mop_sink(K, w, t0, t1, zb):
    """Tiled mop sink on the floor with a tap, mops hung over it."""
    fx, pi = K.fix, K.pi
    wall_box(fx, w, t0, t1, 0.0, 0.5, zb, zb + 0.4, pi('stone_white'))
    wall_box(fx, w, t0 + 0.05, t1 - 0.05, 0.05, 0.45, zb + 0.4, zb + 0.401, pi('frame_grey'))
    m = (t0 + t1) / 2
    wall_box(fx, w, m - 0.015, m + 0.015, 0.0, 0.18, zb + 0.75, zb + 0.78, pi('inox'))
    wall_box(fx, w, m - 0.03, m + 0.03, 0.0, 0.05, zb + 0.72, zb + 0.82, pi('inox'))
    wall_box(fx, w, t0, t1, 0.0, 0.03, zb + 1.45, zb + 1.48, pi('inox'))                   # hanger rail
    for i, t in enumerate((t0 + 0.15, m, t1 - 0.15)):
        wall_box(fx, w, t - 0.012, t + 0.012, 0.05, 0.075, zb + 0.55, zb + 1.47, pi('wood'))
        wall_box(fx, w, t - 0.07, t + 0.07, 0.03, 0.1, zb + 0.42, zb + 0.58, pi('curtain' if i != 1 else 'lamp_body'))


def _bucket(K, x, y, zb):
    K.fix.cyl((x, y, zb), (x, y, zb + 0.3), 0.16, mat=K.pi('water'), seg=14)
    K.fix.cyl((x, y, zb + 0.3), (x, y, zb + 0.31), 0.165, mat=K.pi('water'), seg=14)


def west_block(K):
    """D: the 连廊 and the 4F block (3F-4F corridor, classrooms both sides), the stair beside the 连廊, the hall
    at the 连廊 on 1F-2F, the end of the corridor on 5F (a hall in the 连廊 with its windows; the 4F block's
    roof outside). GUESS: all of it (owner: classrooms both sides)."""
    T = K.T
    jx0, jx1 = XW + PT / 2, 85.5                       # the hall in the 连廊
    jy0, jy1 = YC0, O4_Y1
    for k in range(4):
        zb = zf(k)
        zc = zb + CEIL_C
        rect_h(K.det['floor_grey'], jx0, jy0, jx1, jy1, zb, True)
        rect_h(K.det['ceil'], jx0, jy0, jx1, jy1, zc, False)
        hbox(K.fix, (jx0 + jx1) / 2 - 0.29, (jy0 + jy1) / 2 - 0.29, zc - 0.012, (jx0 + jx1) / 2 + 0.29,
             (jy0 + jy1) / 2 + 0.29, zc, K.pi('lamp'))
        area_light(K.C, K.prefix, ((jx0 + jx1) / 2, (jy0 + jy1) / 2, zc - 0.02), 0.58, 0.58, P_CORR)
        ym = (YC0 + YC1) / 2
        wall_face(K, 'y', jx0, 1, jy0, jy1, zb, zc, [(ym - 0.8, ym + 0.8, zb, zb + DOOR_H)], B_CORR, zb)
        wall_face(K, 'x', jy0, 1, jx0, jx1, zb, zc, [], B_CORR, zb)
        wall_face(K, 'x', jy1, -1, jx0, jx1, zb, zc, [], B_CORR, zb)
        wall_face(K, 'y', jx1, -1, jy0, O4_Y0, zb, zc, [], B_CORR, zb)
        # the 4F block's corridor: 3F-4F all the way west; 1F-2F a short stub to the stair door
        stub = k < 2
        xe = 88.5 - PT / 2 if stub else 121.7 - WALL_IN
        rn = [(85.5, 88.5, ('fire', 86.25, 87.85))]
        rs = [(85.5, 88.5, 'plain')]
        if not stub:
            rn += [(x0, x1, 'open') for x0, x1 in O4N] + [(112.7, 121.7, ('tclass', 112.7 + WALL_IN + 0.10,
                                                                          112.7 + WALL_IN + 1.10))]
            rs = [(x0, x1, 'open') for x0, x1 in O4S] + [(117.2, 121.7, ('office', 118.8, 119.8))]
        corridor_floor(K, k, rn, rs, xa=85.5, xb=xe, ends=('open', 'none'), pilasters=False, yc0=O4_Y0, yc1=O4_Y1)
        corridor_ceiling(K, k, 85.5, xe, yc0=O4_Y0, yc1=O4_Y1)
        x = 87.0
        while x < xe - 1.5:
            K.fix.cyl((x, O4_Y1 - 0.6, zc - 0.035), (x, O4_Y1 - 0.6, zc), 0.05, mat=K.pi('lamp_body'), seg=10)
            x += 7.2
        hbox(K.fix, xe - 0.9, O4_Y1, zb, xe - 0.5, O4_Y1 - 0.18, zb + 0.62, K.pi('fire_red'))
        fire_door(K, 'x', O4_Y0 - PT / 2, 86.25, 87.85, zb, 1, name=f'door_tin_w2_{k}', swing=-90.0)
    # the stair beside the 连廊: two flights a floor along y, half landing against the north wall, 1F-4F
    s = MB('teach_in_stair_w2', [T['terrazzo']], K.C)
    x0, x1 = W2X
    y0, y1 = 95.1 + WALL_IN, O4_Y0 - PT / 2 - PT / 2
    mid = (x0 + x1) / 2
    lane_up, lane_back = (x0, mid - 0.12), (mid + 0.12, x1)
    rx_up, rx_back = lane_up[1] - 0.05, lane_back[0] + 0.05    # the rails: on the flights, by the well
    yh = W2_LAND - (NR - 1) * TREAD
    for k in range(4):
        zb = zf(k)
        top = zf(k + 1) if k < 3 else zf(4) - SLAB      # walls floor to floor (no gap at the slabs)
        if k == 0:
            rect_h(K.det['terrazzo'], x0, W2_LAND, x1, y1, zb, True)
            rect_h(K.det['terrazzo'], x0, y0, x1, W2_LAND, zb, True)
        else:
            hbox(s, x0 - 0.02, W2_LAND, zb - SLAB, x1 + 0.02, y1 + 0.02, zb, 0)
        if k < 3:
            flight(s, lane_up[0], lane_up[1], W2_LAND, yh, zb)
            flight(s, lane_back[0], lane_back[1], yh, W2_LAND, zb + FH / 2)
            hbox(s, x0 - 0.02, y0 - 0.02, zb + FH / 2 - SLAB, x1 + 0.02, yh, zb + FH / 2, 0)
            for (a, b), yf, yt, z0 in ((lane_up, W2_LAND, yh, zb), (lane_back, yh, W2_LAND, zb + FH / 2)):
                d = 1 if yt > yf else -1
                for i in range(NR - 1):
                    ye = yf + d * i * TREAD
                    ze = z0 + (i + 1) * RISE
                    hbox(K.fix, a + 0.03, ye, ze, b - 0.03, ye + d * 0.05, ze + 0.003, K.pi('nosing'))
                rail(K, rx_up if (a, b) == lane_up else rx_back, yf, yt, z0, posts=True)
            mi = K.pi('inox')                           # the rail turns across the well at the landings
            K.fix.cyl((rx_up, yh - 0.03, zb + FH / 2 + 0.9), (rx_back, yh - 0.03, zb + FH / 2 + 0.9), 0.025, mat=mi, seg=10)
            if k < 2:
                K.fix.cyl((rx_up, W2_LAND + 0.03, zf(k + 1) + 0.9), (rx_back, W2_LAND + 0.03, zf(k + 1) + 0.9), 0.025,
                          mat=mi, seg=10)
            stair_lamp(K, mid, (y0 + yh) / 2, zb + FH / 2 + FH - SLAB if k < 2 else zf(4) - SLAB)
        stair_lamp(K, mid, (W2_LAND + y1) / 2, zf(k + 1) - SLAB if k < 3 else top)
        inner_wall(K, 'o4', 'N', x0, x1, zb, top, B_CORR, zb)
        wall_face(K, 'y', x0, 1, y0, y1, zb, top, [], B_CORR, zb)
        wall_face(K, 'y', x1, -1, y0, y1, zb, top, [], B_CORR, zb)
        wall_face(K, 'x', y1, -1, x0, x1, zb, top, [(86.25, 87.85, zb, zb + DOOR_H)], B_CORR, zb)
        hydrant(K, 'y', x0, 1, y1 - 0.85, y1 - 0.2, zb)
    # top floor: guard rail on the landing's edge over the up flight (the flight arriving stays open)
    zt = zf(3)
    mi = K.pi('inox')
    yg = W2_LAND + 0.03
    K.fix.cyl((rx_back, yg, zt + 0.9), (rx_up, yg, zt + 0.9), 0.025, mat=mi, seg=10)
    K.fix.cyl((rx_up, yg, zt + 1.05), (x0, yg, zt + 1.05), 0.025, mat=mi, seg=10)
    K.fix.cyl((rx_up, yg, zt), (rx_up, yg, zt + 1.07), 0.02, mat=mi, seg=10)
    x = rx_up - 0.12
    while x > x0 + 0.06:
        K.fix.cyl((x, yg, zt), (x, yg, zt + 1.05), 0.009, mat=mi, seg=6)
        x -= 0.12
    rect_h(K.walls, x0, y0, x1, y1, zf(4) - SLAB, False, K.pi('ceil'))
    plaza.detail_uv(s)
    s.finish(recalc=False)
    # 5F: the corridor's west door opens into a hall along the 连廊 (windows over the 4F block's roof)
    zb = zf(4)
    top = zb + CEIL_C
    hx0, hx1, hy0, hy1 = XW + PT / 2, 85.5 - WALL_IN, 96.3 + WALL_IN, 111.9 - WALL_IN
    rect_h(K.det['floor_grey'], hx0, hy0, hx1, hy1, zb, True)
    rect_h(K.det['ceil'], hx0, hy0, hx1, hy1, top, False)
    ym = (YC0 + YC1) / 2
    wall_face(K, 'y', hx0, 1, hy0, hy1, zb, top, [(ym - DOOR_W / 2, ym + DOOR_W / 2, zb, zb + TRANSOM_H)], B_CORR, zb)
    inner_wall(K, 'end_w', 'W', hy0, hy1, zb, top, B_CORR, zb)
    inner_wall(K, 'end_w', 'N', hx0, hx1, zb, top, B_CORR, zb)
    inner_wall(K, 'end_w', 'S', hx0, hx1, zb, top, B_CORR, zb)
    for y in (99.0, 104.0, 109.0):
        hbox(K.fix, (hx0 + hx1) / 2 - 0.29, y - 0.29, top - 0.012, (hx0 + hx1) / 2 + 0.29, y + 0.29, top, K.pi('lamp'))
        area_light(K.C, K.prefix, ((hx0 + hx1) / 2, y, top - 0.02), 0.58, 0.58, P_CORR)
    # R5: the small office at the 4F block's west end, south (GUESS): two desks, a cabinet
    for k in (2, 3):
        zb = zf(k)
        i0, i1, j0, j1 = 117.2 + PT / 2, 121.7 - WALL_IN, O4_Y1 + PT, 114.7 - WALL_IN
        R = dict(k=k, box=(i0, i1, j0, j1), walls=[
            _wall('x', j0, 1, i0, i1, holes=[(118.8, 119.8, 0.0, TRANSOM_H)]),
            _wall('x', j1, -1, i0, i1, ('o4_end', 'S')), _wall('y', i0, 1, j0, j1),
            _wall('y', i1, -1, j0, j1, ('o4_end', 'W'))])
        office_shell(K, R)
        fx, pi = K.fix, K.pi
        for yy in (j0 + 2.4, j0 + 4.6):
            hbox(fx, i0 + 0.6, yy, zb + 0.72, i0 + 2.0, yy + 0.7, zb + 0.75, pi('wood'))
            for xx in (i0 + 0.62, i0 + 1.96):
                hbox(fx, xx, yy + 0.05, zb, xx + 0.02, yy + 0.65, zb + 0.72, pi('frame_grey'))
            hbox(fx, i0 + 1.0, yy + 0.25, zb + 0.86, i0 + 1.54, yy + 0.27, zb + 1.18, pi('black'))
        hbox(fx, i1 - 0.45, j0 + 0.4, zb, i1, j0 + 2.2, zb + 1.85, pi('steel_grey'))


def xroom_instances(xcolls):
    """As room_instances() for the rooms beyond: each furniture model is fixed to its board wall (anchor());
    adds the rooms, the models' room boxes (the web splits the exported furniture by them) and their seats."""
    import json
    sc = bpy.context.scene
    CI = bpy.data.collections['teach_cls_inst']
    rooms = json.loads(sc['teach_rooms'])
    canon = json.loads(sc['teach_canon'])
    chairs = json.loads(sc['teach_chairs'])
    boxes = {}
    m = 0.08
    for var, (k, x0, x1) in CANON.items():           # the first three models' rooms
        yw = YLG if var == 'N1' else YNO
        y0, y1 = (YS, YWR) if var == 'S' else (yw, YN)
        boxes[var.lower()] = [x0 + PT / 2 - m, y0 - m, zf(k) - 0.1, x1 - PT / 2 + m, y1 + m, zf(k) + FH]
    canons = {name: XKEY[spec['at']] for name, spec in XVARS.items()}
    canons['of'] = OFFICES[0]
    for name, Rc in canons.items():
        i0, i1, j0, j1 = Rc['box']
        boxes[name] = [i0 - m, j0 - m, zf(Rc['k']) - 0.1, i1 + m, j1 + m, zf(Rc['k']) + FH]
        canon[name] = [(i0 + i1) / 2, (j0 + j1) / 2, zf(Rc['k'])]
        chairs[name] = json.loads(xcolls[name]['chairs'])
    for R in XROOMS + OFFICES:
        Rc = canons[R['var']]
        if R['var'] == 'of':
            d = (0.0, 0.0, zf(R['k']) - zf(Rc['k']))
        else:
            a, c = anchor(R), anchor(Rc)
            d = (a[0] - c[0], a[1] - c[1], zf(R['k']) - zf(Rc['k']))
        rooms.append(dict(v=R['var'], dx=round(d[0], 4), dy=round(d[1], 4), dz=round(d[2], 4), doors=R['doors']))
        if max(abs(v) for v in d) < 1e-6:
            continue
        e = bpy.data.objects.new(f'teach_cls_inst_{R["var"]}_{len(rooms)}', None)
        e.instance_type = 'COLLECTION'
        e.instance_collection = xcolls[R['var']]
        e.location = d
        CI.objects.link(e)
    sc['teach_rooms'] = json.dumps(rooms)
    sc['teach_canon'] = json.dumps(canon)
    sc['teach_chairs'] = json.dumps(chairs)
    sc['teach_boxes'] = json.dumps(boxes)


# ------------------------------------------------------------------ build
def build(M, C):
    T = materials(M)
    K = Kit(T, C)
    K.rooms = MB('teach_in_room_walls', [T[k] for k in PLAIN], C)
    rng.seed(18)

    def opened(rooms, k, side):                     # the enterable classrooms of this floor and side
        keys = {(a, b) for kk, sd, a, b in ROOMS if kk == k and sd == side}
        return [(a, b, 'open' if (a, b) in keys and kind == 'class' else kind) for a, b, kind in rooms]
    # 1F
    n1 = NORTH[:4] + [(SX0, mx(SX0), ('open_to', CEIL_C))] + NORTH[4:]
    s1 = SOUTH[:3] + [(SX0, mx(SX0), ('open_to', CEIL_C))] + SOUTH[3:]
    corridor_floor(K, 0, opened(n1, 0, 'N'), opened(s1, 0, 'S'), xa=12.70 + WALL_IN,
                   ends=('open', ('fire', 'door_tin_w0')))
    corridor_ceiling(K, 0, 12.70 + WALL_IN, SX0)
    inner_wall(K, 'end_e', 'E', YC0, YC1, Z0, Z0 + CEIL_C, B_CORR, Z0)            # its east end: the outside door
    exit_sign(K, 12.70 + WALL_IN + 0.8, (YC0 + YC1) / 2, Z0 + CEIL_C)
    corridor_ceiling(K, 0, mx(SX0), XW - PT / 2)
    exit_sign(K, SX0 - 0.6, (YC0 + YC1) / 2, Z0 + CEIL_C)
    exit_sign(K, mx(SX0) + 0.6, (YC0 + YC1) / 2, Z0 + CEIL_C)
    lobby(K)
    # 2F
    fe = sorted((41.15, 42.75))
    fw = sorted((mx(41.15), mx(42.75)))
    n2 = NORTH[:4] + [(SX0 - PT / 2, SX1 + PT / 2, ('fire', fe[0], fe[1])),
                      (SX1 + PT / 2, mx(SX1) - PT / 2, ('open_to', CEIL_C)),
                      (mx(SX1) - PT / 2, mx(SX0) + PT / 2, ('fire', fw[0], fw[1]))] + NORTH[4:]
    s2 = SOUTH[:3] + [(CORE_E, CORE_W, 'room2')] + SOUTH[3:]
    for k in range(1, 5):                           # 2F-5F alike (owner: 3F-5F as 2F)
        corridor_floor(K, k, opened(n2, k, 'N'), opened(s2, k, 'S'),
                       ends=('none', ('fire', f'door_tin_w{k}') if k < 4 else ('door', f'door_tin_w{k}')))
        corridor_ceiling(K, k, XE + PT / 2, XW - PT / 2)
        if k > 1:
            for x in (SX0 + 0.6, mx(SX0) - 0.6):
                exit_sign(K, x, (YC0 + YC1) / 2, zf(k) + CEIL_C)
    # 6F: the centre block only (the 5F wings' roofs either side): the corridor across it with the stair doors;
    # its west door leads out onto the wing's roof (owner 2026-12-22; teach_old.wing_roof: steps up to the strip), the
    # east one stays shut (no steps there on the drone shots), the room on the south is shut (GUESS, no photo)
    for k in range(5, 6):
        nk = [(SX0, SX1, ('fire', fe[0], fe[1])), (SX1 + PT / 2, mx(SX1) - PT / 2, ('open_to', CEIL_C)),
              (mx(SX1), mx(SX0), ('fire', fw[0], fw[1]))]
        corridor_floor(K, k, nk, [(CORE_E, CORE_W, 'room2')], xa=SX0, xb=mx(SX0),
                       ends=('double', ('fire', 'door_tin_roof')), pilasters=False)
        corridor_ceiling(K, k, SX0, mx(SX0))
    bridges(K)
    chandelier(K)
    for x in (SX0 + 0.6, mx(SX0) - 0.6):
        exit_sign(K, x, (YC0 + YC1) / 2, zf(1) + CEIL_C)
    # electrical box with its warning label on the 2F corridor (vlog1 t113, vlog2 grid_5 40 s)
    hbox(K.fix, 29.0, YC0, zf(1) + 1.55, 29.6, YC0 + 0.12, zf(1) + 2.25, K.pi('lamp_body'))
    pic(K, 'tin_warning', 'x', YC0 + 0.125, 1, 29.3, 0.23, zf(1) + 1.65, zf(1) + 2.18)
    for west in (False, True):
        stair_hall(K, west)
    for room in ROOMS:
        room_shell(K, *room)
    for R in XROOMS:                                # owner 2026-12-20: the end rooms, the 4F block
        class_shell(K, R)
    for R in OFFICES:
        office_shell(K, R)
    east_stair(K)
    restrooms(K)
    grand_piano(K, PIANO_SEAT, PIANO_FACING)
    west_block(K)
    extras(K)
    K.finish()
    K.rooms.finish(recalc=False)
    colls = {v: furnish(T, v) for v in ('S', 'N', 'N1')}
    xcolls = {name: furnish_x(T, name, XKEY[sp['at']], sp['rows'], sp.get('hw', 2.35), sp.get('ac_win', True))
              for name, sp in XVARS.items()}
    xcolls['of'] = furnish_office(T, OFFICES[0])
    room_instances(colls)
    xroom_instances(xcolls)
    glass_from_inside()
