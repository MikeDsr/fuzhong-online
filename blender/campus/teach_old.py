"""教学楼 (原有教学楼 on the site plan) — the teaching building (red brick, glass bays, observatory dome) and the adjoining
4F wing to its west. Built into the campus by build_campus.py (collection 'teach').

Ground truth
  plan     : refs/siteplan/site_plan_gov.jpg via blender/campus/site.json (ids old_teach6, old_teach4).
             The traced outline is regularised into boxes; the building is symmetric about x = CX.
  photos   : refs/teach_old/front_aerial.png        front, from the north-east, above
             refs/teach_old/front_plaza.png         front, from the plaza
             refs/teach_old/east_end_from_track.webp, rear_east_from_track.jpg   east end + rear
             refs/teach_old/topdown_front.jpg, topdown_full.jpg   drone shots straight down (roofs,
               the square centre block, dome position, both glass bays, the fans of steps)
             refs/plaza/plaza_from_north_high.jpg   front, from high up in the north
  badge    : refs/school_logo/badge_raw.jpg
  the user : a white curved band over the main door carries 勤慎诚勇 in gold 毛体 calligraphy; under it
             is a flat glass door wall, the porch is open all round; above it the glass cylinder.

Shape (from the drone shots): a square 6F centre block (CX +- 9 m) with a half-cylinder glass bay on
its front AND its back, each with a porch and a wide fan of shallow steps. The dome sits on a red drum
on the centre block roof, 4.5 m behind the front wall. The wings either side are 5F (roof railing on
the parapet), the end towers 6F. Roofs: terracotta tiles on the centre and wings (a grey strip down
the middle of each wing), grey concrete on the towers/ends, light teal metal on the 4F wing.

Rear (south) centre, owner photos 2026-12-16 (a drone still from the south, a view up the rear steps):
a half-cylinder bay of very dark blue glass from the canopy up to the wings' roof line, the 6th storey
wall above it with a wide window; dark glass landing-window columns either side; a thick curved canopy
of light stone panels on four round columns over a flat glass door wall; a wide fan of shallow granite
steps down to the concrete yard (the same surface as the road next to it, owner), two pairs of clipped
round shrubs and low hedges by the wing walls (blender/tools/layout_plaza.py). The topdown drone shots give the plan sizes.

GUESSES (no photo yet): the west faces, the arcade running the whole front ground floor, the rear
canopy's exact plan curve and its door wall (leaf count), roof equipment, and the motto lettering:
华文行楷 stands in for the real 毛体 strokes until there is a close photo.

Frame: campus/Blender world, metres. Front = north = -Y. "East" faces are -X, "west" faces +X.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj
import plaza

# ------------------------------------------------------------------ dimensions
FH = 3.6                 # storey height
Z0 = 1.50                # ground-floor level (the building sits on a plinth, steps up to it). Owner 2026-12-20:
                         # well above the ground outside (was 0.45): the east door's long flight; the porches and
                         # the steps front and back rise with it
DZ = Z0 - 0.45           # how much the heights below that were measured at Z0 = 0.45 have gone up
CX, R = 49.12, 5.12      # glass bay (front): axis x and radius (plan semicircle)
CY_F, CY_R = 91.7, 112.2 # front and rear bay axes (on the centre-block walls)
PAR = 1.1                # parapet height above the roof slab
T_PAR = 0.25             # parapet thickness
MOTTO = '勤慎诚勇'
MOTTO_FONT = 'C:/Windows/Fonts/STXINGKA.TTF'   # 华文行楷: closest installed face to the 毛体 original
BADGE_IMG = 'refs/school_logo/badge_raw.jpg'

# glass bays
GLASS_TOP = 20.85 + DZ        # glass curtain from the porch band up to here, then a white band to the parapet
# dome on the centre block roof (drone shots: 4.5 m behind the front wall)
DOME_Y = 96.5
DRUM_R, DRUM_TOP = 4.75, 24.3 + DZ     # red brick drum
FLANGE_R, FLANGE_TOP = 5.3, 24.75 + DZ # white flange
DOME_R = 4.6
SHUTTER_AZ = math.radians(-45)    # observatory slit (drone shots: toward the front-west)

# entrance porch: a curved white band (the motto) on columns, concentric with the bay
PORCH_R = 7.7
PORCH_Z = (3.95 + DZ, 5.55 + DZ)   # soffit, top of the band
FAN_N = max(5, round(Z0 / 0.15))                          # fan of shallow steps down to the plaza (5 at the old
FAN_R0, FAN_STEP, FAN_RISE = 8.1, 3.75 / FAN_N, Z0 / FAN_N  # Z0; the same outer edge, layout_plaza FAN_R)
# rear (south) bay, owner photos 2026-12-16 + topdown_full.jpg. The canopy is a flatter curve than the
# front porch, nearly as wide as the centre block (south drone still): a circle centred RC_E behind the
# wall, so it meets the wall at +-8.5 m and stands out 7.0 m.
RB_R = 4.85              # dark glass half-cylinder (topdown ~4.6, the south drone still ~5.0)
RB_TOP = 19.25 + DZ           # glass top; its white coping is level with the wings' (photo)
RB_LAND, RB_LAND_W = 6.85, 2.9    # dark landing-window columns either side (centre offset, width)
RC_R, RC_E = 8.66, 1.66  # canopy circle radius, centre this far behind the wall line
RC_DECK = 5.35 + DZ           # canopy roof deck (the stone band stands up round it: white rims from above)
RF_R0, RF_STEP, RF_N = 9.0, 0.6, 9     # rear steps: concentric with the canopy, 9 x 4.5 cm down to the yard
RF_RISE = (Z0 - 0.045) / RF_N
# 和平门路 passes under the 4F wing (owner: the road goes through, the building above spans it like a
# corridor). x range = the road north and south of it; clear height GUESS (no photo of the passage).
PASSAGE = (88.5, 99.0)   # owner: wider again (10.5 m)
# Set by build_campus.py --interior (blender/campus/teach_in.py): the centre block's front wall gets an
# opening behind the glass bay over its whole height, so the full-height atrium sees the bay from inside
# (vlog2 t120, refs/teach_in/owner/). The opening is behind the opaque bay glass: the outside looks the same.
INTERIOR = False
PASS_H = Z0 + 2 * FH - 0.3  # owner: ground and first floor both open: soffit 7.35 m, just under the 2F band


def zf(k):
    """Floor level of storey k (0 = ground floor)."""
    return Z0 + k * FH


# id, x0, x1, y0, y1, floors, tag.  Tags pick the façade pattern (see style_holes).
# the narrow stair tower at the east end: widened (owner 2026-12-20, from x 10.8-12.7, y 96.4-100.5); its south
# face is in line with the corridor's north wall inside (its inner face, teach_in)
EST = (10.20, 12.70, 96.0, 100.85)
EDOOR_Y = (101.85, 103.05)    # the east door (y), in the end block's east face, on the 1F corridor's axis
BOXES = [
    # old_teach6, symmetric about x = CX
    ('tower_e', 15.05, 22.70, 86.6, 104.0, 6, 'tower'),
    ('tower_w', 75.54, 83.19, 86.6, 111.9, 6, 'tower'),
    ('mid_e', 22.70, 40.10, 92.0, 111.9, 5, 'mid'),          # 5F wings: arcade in front, arches behind
    ('mid_w', 58.14, 75.54, 92.0, 111.9, 5, 'mid'),
    ('core', 40.10, 58.14, 91.7, 112.2, 6, 'core'),          # square centre block, glass bays front+back
    ('end_e', 12.70, 15.05, 96.3, 104.0, 6, 'end'),
    ('estair', *EST, 6, 'estair'),
    ('wing_e', 12.70, 22.70, 104.0, 111.9, 5, 'wing'),       # plan "5F"; the badge wall
    ('end_w', 83.19, 85.50, 96.3, 111.9, 6, 'end'),
    # old_teach4 (教学楼 4F)
    ('o4', 85.50, 112.70, 95.1, 114.7, 4, 'o4'),
    ('o4_end', 112.70, 121.70, 86.6, 114.7, 4, 'o4end'),
]
ROOF_MAT = {'mid': 4, 'core': 4, 'o4': 5, 'o4end': 5}     # walls MB indices: 1 concrete, 4 tiles, 5 teal
DOTS = {'tower', 'core', 'mid', 'end', 'estair', 'wing'}  # row of small white squares under the coping
# The 5F wings' roofs (owner 2026-12-22: the 6F door leads out there). Drone shots: tiled either side of a raised strip
# over the corridor (grey felt, brick sides with a row of low windows, light edges); at the west door steps in a recess
# go up to the strip. Heights GUESS: low enough to climb back onto it from the tiles (a jump is 0.87 m).
STRIP_Y, STRIP_H, STRIP_EDGE = (100.55, 103.95), 0.66, 0.08
ROOF_DOOR = (101.65, 103.25)     # the 6F corridor's west door (y; teach_in: its end wall)
ROOF_REC, ROOF_STEPS = (101.55, 103.35, 0.95), (5, 0.45)       # recess (y0, y1, landing depth), risers and tread
RAILING = {'mid', 'core'}                                 # steel railing on top of the parapet (photos)
DOWNPIPES = [(x, y, z0, z1 + DZ) for x, y, z0, z1 in [
    (31.35, 91.88, 0.0, 19.4), (66.89, 91.88, 0.0, 19.4),   # mid-front (aerial photo)
    (EST[0] - 0.12, EST[3] - 0.25, 0.0, 23.0), (14.93, 93.0, 0.0, 23.0),    # east end (track photo)
    (25.6, 112.02, 0.0, 19.4), (31.35, 112.02, 0.0, 19.4), (37.2, 112.02, 0.0, 19.4),
    (61.0, 112.02, 0.0, 19.4), (66.89, 112.02, 0.0, 19.4), (72.7, 112.02, 0.0, 19.4)]]
ROOF_BOXES = [(x0, x1, y0, y1, z0 + DZ, z1 + DZ) for x0, x1, y0, y1, z0, z1 in [   # small rooftop structures
    (13.3, 14.4, 97.6, 98.7, 22.05, 24.1), (11.4, 12.4, 101.3, 102.3, 22.05, 23.7),   # (photos: white vent
    (16.5, 18.0, 88.5, 89.6, 22.05, 23.0), (19.5, 21.3, 99.5, 100.6, 22.05, 22.9),    # stacks, units)
    (77.5, 79.0, 88.5, 89.6, 22.05, 23.0), (80.0, 81.8, 105.0, 106.2, 22.05, 22.9)]]
rng = random.Random(7)


def materials(M):
    T = dict(M)
    T['brick'] = mat('teach_brick', (0.25, 0.048, 0.027), rough=0.85, var=0.35, var_scale=2.0, dark=0.82,
                     bump=0.15, bump_scale=60)
    T['trim'] = mat('teach_trim', (0.64, 0.63, 0.59), rough=0.6, var=0.2, var_scale=3, dark=0.9)
    T['band'] = mat('teach_band', (0.50, 0.40, 0.31), rough=0.6, var=0.2, var_scale=3, dark=0.9)
    T['mullion'] = mat('teach_mullion', (0.42, 0.44, 0.46), rough=0.35)
    T['dome'] = mat('dome_metal', (0.52, 0.53, 0.55), metal=1.0, rough=0.45)
    T['plinth'] = mat('teach_plinth', (0.46, 0.44, 0.40), rough=0.7, var=0.4, var_scale=5, dark=0.85)
    T['tile'] = tile_roof()
    T['teal'] = mat('roof_teal', (0.16, 0.36, 0.34), rough=0.5, metal=0.3, var=0.3, var_scale=0.5, dark=0.85)
    T['ac'] = mat('teach_ac', (0.70, 0.70, 0.68), rough=0.5)
    T['acdark'] = mat('teach_ac_grille', (0.08, 0.08, 0.085), rough=0.6)
    T['star'] = mat('teach_star', (0.80, 0.55, 0.08), rough=0.5)
    T['plaster'] = mat('teach_plaster', (0.50, 0.48, 0.44), rough=0.8)
    T['granite'] = mat('teach_granite', (0.40, 0.39, 0.37), rough=0.6, var=0.3, var_scale=8, dark=0.85)
    T['frame'] = mat('teach_frame', (0.72, 0.72, 0.70), rough=0.4)
    T['gold'] = mat('gold_leaf', (0.86, 0.60, 0.22), metal=1.0, rough=0.3)
    # rear bay: near-black blue glass (photos), lit live in the web like glass_dark
    T['glass_navy'] = mat('glass_navy', (0.006, 0.01, 0.022), rough=0.05, spec=0.9)
    T['frame_dark'] = mat('teach_frame_dark', (0.045, 0.05, 0.06), rough=0.4)
    T['canopy'] = mat('teach_canopy_stone', (0.60, 0.61, 0.60), rough=0.55, var=0.25, var_scale=1.5, dark=0.9)
    T['joint'] = mat('teach_canopy_joint', (0.20, 0.205, 0.21), rough=0.8)
    T['riser'] = mat('teach_granite_riser', (0.27, 0.265, 0.255), rough=0.7, var=0.3, var_scale=8, dark=0.85)
    b = mat('school_badge', (1, 1, 1), rough=0.5)
    nt = b.node_tree
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(bpy.path.abspath(_root(BADGE_IMG)), check_existing=True)
    tex.extension = 'EXTEND'
    bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    T['badge'] = b
    return T


def tile_roof():
    """Terracotta roof tiles, 0.5 m squares with mortar joints (drone shots)."""
    m = mat('roof_tile', (0.42, 0.17, 0.12), rough=0.85)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = next(n for n in N if n.type == 'BSDF_PRINCIPLED')
    tc = N.new('ShaderNodeTexCoord')
    br = N.new('ShaderNodeTexBrick')
    br.offset = 0.0
    br.inputs['Color1'].default_value = (0.42, 0.17, 0.12, 1)
    br.inputs['Color2'].default_value = (0.36, 0.15, 0.11, 1)
    br.inputs['Mortar'].default_value = (0.30, 0.26, 0.23, 1)
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.012
    br.inputs['Brick Width'].default_value = 0.5
    br.inputs['Row Height'].default_value = 0.5
    nz = N.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 0.35
    mix = N.new('ShaderNodeMixRGB')
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Fac'].default_value = 0.35
    L.new(tc.outputs['Object'], br.inputs['Vector'])
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    L.new(br.outputs['Color'], mix.inputs['Color1'])
    L.new(nz.outputs['Color'], mix.inputs['Color2'])
    L.new(mix.outputs['Color'], bsdf.inputs['Base Color'])
    return m


def _root(rel):
    import os
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', rel)


# ------------------------------------------------------------------ mesh helpers
Z = Vector((0, 0, 1))


def face_n(mb, pts, nrm, mat=0):
    """Polygon (3 or 4 points) whose normal is turned to agree with nrm."""
    vs = [Vector(p) for p in pts]
    fn = (vs[1] - vs[0]).cross(vs[2] - vs[0])
    if fn.length < 1e-12 and len(vs) == 4:
        fn = (vs[2] - vs[0]).cross(vs[3] - vs[0])
    if fn.dot(nrm) < 0:
        vs.reverse()
    f = mb.bm.faces.new([mb.bm.verts.new(v) for v in vs])
    f.material_index = mat
    return f


def box(mb, p, q, mat=0):
    mb.box(min(p.x, q.x), min(p.y, q.y), min(p.z, q.z), max(p.x, q.x), max(p.y, q.y), max(p.z, q.z), mat)


def rbox(mb, c, ang, r0, r1, w, z0, z1, mat=0):
    """Box radial to the axis c: from radius r0 to r1 at angle ang, width w across."""
    u = Vector((math.cos(ang), math.sin(ang), 0))
    t = Vector((-u.y, u.x, 0))
    m = Vector((c[0], c[1], 0)) + u * ((r0 + r1) / 2)
    mb.boxm(Matrix(((u.x * (r1 - r0), t.x * w, 0, m.x), (u.y * (r1 - r0), t.y * w, 0, m.y),
                    (0, 0, z1 - z0, (z0 + z1) / 2), (0, 0, 0, 1))), mat)


def tube(mb, c, r, z0, z1, mat=0, seg=72, a0=0.0, a1=2 * math.pi, out=True):
    for i in range(seg):
        t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
        tm = (t0 + t1) / 2
        p0 = (c[0] + r * math.cos(t0), c[1] + r * math.sin(t0))
        p1 = (c[0] + r * math.cos(t1), c[1] + r * math.sin(t1))
        n = Vector((math.cos(tm), math.sin(tm), 0)) * (1 if out else -1)
        face_n(mb, [(*p0, z0), (*p1, z0), (*p1, z1), (*p0, z1)], n, mat)


def annulus(mb, c, r0, r1, z, mat=0, up=True, seg=72, a0=0.0, a1=2 * math.pi):
    for i in range(seg):
        t0, t1 = a0 + (a1 - a0) * i / seg, a0 + (a1 - a0) * (i + 1) / seg
        pts = [(c[0] + r * math.cos(t), c[1] + r * math.sin(t), z) for r, t in ((r0, t0), (r1, t0), (r1, t1), (r0, t1))]
        if r0 < 1e-6:
            pts = pts[1:]
        face_n(mb, pts, Z if up else -Z, mat)


def weld(mb, dist=1e-4):
    bmesh.ops.remove_doubles(mb.bm, verts=list(mb.bm.verts), dist=dist)


# ------------------------------------------------------------------ façade frame
class Face:
    """A vertical wall plane. a runs along it (u = Z x n), z is height, d is depth into the wall."""

    def __init__(self, n, pd):
        self.n = Vector(n)
        self.u = Z.cross(self.n)
        self.c = self.n * pd

    def P(self, a, z, d=0.0):
        return self.c + self.u * a + Z * z - self.n * d

    def a_of(self, x, y):
        return self.u.dot(Vector((x, y, 0)))


SIDES = {'N': ((0, -1, 0), 'y0', ('x0', 'x1')), 'S': ((0, 1, 0), 'y1', ('x0', 'x1')),
         'E': ((-1, 0, 0), 'x0', ('y0', 'y1')), 'W': ((1, 0, 0), 'x1', ('y0', 'y1'))}


def _pt(b, s, t, off=0.0):
    n, fk, _ = SIDES[s]
    f = b[fk]
    return (t, f + n[1] * off) if s in 'NS' else (f + n[0] * off, t)


def exposure(B, b, s):
    """Pieces of side s of box b not hidden by a neighbour: [(t0, t1, cover_height)]."""
    n, fk, (k0, k1) = SIDES[s]
    t0, t1 = b[k0], b[k1]
    br = {t0, t1}
    for c in B:
        for k in (k0, k1):
            if t0 + 1e-6 < c[k] < t1 - 1e-6:
                br.add(c[k])
    br = sorted(br)
    out = []
    for a, e in zip(br, br[1:]):
        x, y = _pt(b, s, (a + e) / 2, 0.01)
        cv = max([c['h'] for c in B if c is not b and c['x0'] < x < c['x1'] and c['y0'] < y < c['y1']],
                 default=0.0)
        if out and abs(out[-1][2] - cv) < 1e-6:
            out[-1][1] = e
        else:
            out.append([a, e, cv])
    return out


# ------------------------------------------------------------------ openings
def hole(a0, a1, z0, z1, d=0.22, ndiv=2, transom=True, sill=True, kind='win', spring=None):
    h = dict(a0=a0, a1=a1, z0=z0, z1=z1, d=d, ndiv=ndiv, transom=transom, sill=sill, kind=kind)
    if spring is not None:
        h['spring'] = spring
    return h


def row(cs, w, z0, z1, **kw):
    return [hole(c - w / 2, c + w / 2, z0, z1, **kw) for c in cs]


def centred(a0, a1, n, p):
    m = (a0 + a1) / 2
    return [m + (i - (n - 1) / 2) * p for i in range(n)]


def a_x(s, x):
    """Along-wall coordinate of world x on an N (a = x) or S (a = -x) face."""
    return x if s == 'N' else -x


def a_y(s, y):
    """Along-wall coordinate of world y on an E (a = -y) or W (a = y) face."""
    return -y if s == 'E' else y


def ac_units(extra, cs, floors, off, z, p):
    """Outdoor air-conditioner units hung under some of the windows (photos: front and rear)."""
    for k in floors:
        for c in cs:
            if rng.random() < p:
                extra.append(('ac', c + off * (1 if rng.random() < 0.5 else -1), zf(k) + z))


def style_holes(b, s, a0, a1, z0):
    """Openings for one exposed wall piece, from the box tag and the side. Returns (holes, extras)."""
    t, W, nf = b['tag'], a1 - a0, b['floors']
    fl = [k for k in range(nf) if zf(k) >= z0 - 1e-6]
    out, extra = [], []
    if t in ('tower', 'o4end') and s == 'N':
        for k in fl:
            if t == 'tower' and k == nf - 1:      # top floor: three big deep-set windows (photos)
                out += row(centred(a0, a1, 3, 2.45), 1.95, zf(k) + 0.55, zf(k) + 2.85, d=0.55, transom=False)
            elif t == 'tower':
                out += row(centred(a0, a1, 2, 3.5), 1.5, zf(k) + 0.9, zf(k) + 2.75)
            else:
                out += row(centred(a0, a1, 3, 2.8), 1.5, zf(k) + 0.9, zf(k) + 2.75)
    elif t in ('tower', 'o4end') and s in 'EW':
        if W > 4.0:
            for k in fl:
                out += row([a0 + 1.6, a1 - 1.6], 1.0, zf(k) + 1.0, zf(k) + 2.4, ndiv=1, transom=False)
    elif t == 'mid' and s == 'N':                 # front: ground-floor arcade, a triple window per bay
        n = max(1, round(W / 2.88))
        p = W / n
        cs = centred(a0, a1, n, p)
        for c in cs:
            out.append(hole(c - 1.05, c + 1.05, Z0, Z0 + 2.2 + 1.05, d=0.5, kind='arch', spring=Z0 + 2.2))
        for k in range(1, nf):
            out += row(cs, p - 0.45, zf(k) + 0.85, zf(k) + 2.85, d=0.3, ndiv=3)
        extra.append(('loggia', cs[0] - 1.05, cs[-1] + 1.05))
        ac_units(extra, cs, range(1, nf), 0.55, 0.12, 0.4)
    elif t in ('mid', 'wing') and s == 'S':       # rear (track photo): arched ground floor, 2.1 m windows
        n = max(1, round(W / 2.9))
        cs = centred(a0, a1, n, W / n)
        if 0 in fl:
            for c in cs:
                out.append(hole(c - 1.05, c + 1.05, Z0 + 0.75, Z0 + 2.35 + 1.05, d=0.3, kind='archwin',
                                spring=Z0 + 2.35, ndiv=2))
        for k in fl:
            if k >= 1:
                out += row(cs, 2.1, zf(k) + 0.9, zf(k) + 2.8)
        ac_units(extra, cs, [k for k in fl if k >= 1], 0.5, 0.15, 0.6)
    elif t == 'core' and s == 'S':                # rear (owner photos 2026-12-16): dark glass bay over the
        # canopy, a flat glass door wall under it; dark landing-window columns either side up to the 5th
        # storey; the 6th storey above the bay (its windows start at the wings' roof line): a wide window
        # in the middle, one over each landing column
        d0, d1 = sorted((a_x(s, CX - RB_R), a_x(s, CX + RB_R)))
        out.append(hole(d0, d1, Z0, PORCH_Z[0], d=0.15, kind='door', sill=False))
        top = nf - 1
        for sg in (-1, 1):
            c = a_x(s, CX + sg * RB_LAND)
            for k in range(top):
                out += row([c], RB_LAND_W, zf(k) + 0.85, zf(k) + 2.85, transom=False, kind='navy')
            out += row([c], RB_LAND_W, zf(top) + 1.3, zf(top) + 3.3, ndiv=3)
            for k in range(1, top):                # outdoor units at the bay side of the landing windows
                extra.append(('ac', a_x(s, CX + sg * (RB_LAND - RB_LAND_W / 2 + 0.55)), zf(k) + 0.2))
        out += row([a_x(s, CX)], 8.2, zf(top) + 1.3, zf(top) + 3.3, ndiv=5)
    elif t == 'core' and s in 'NS':               # glass bay in the middle, landing windows either side
        d0, d1 = sorted((a_x(s, CX - R), a_x(s, CX + R)))
        out.append(hole(d0, d1, Z0, PORCH_Z[0], d=0.15, kind='door', sill=False))
        if INTERIOR and s == 'N':
            out.append(hole(d0, d1, PORCH_Z[1], GLASS_TOP, d=0.0, kind='void', sill=False, transom=False))
        for sg in (-1, 1):
            c = a_x(s, CX + sg * (R + 1.95))
            for k in range(nf):
                out += row([c], 1.7, zf(k) + 0.7, zf(k) + 1.6, transom=False)
                out += row([c], 1.7, zf(k) + 2.3, zf(k) + 3.2, transom=False)
    elif t == 'core' and s in 'EW' and z0 > 0.1:  # 6th storey above the wing roofs
        for k in fl:
            out += row([a_y(s, y) for y in (106.3, 109.3)], 1.5, zf(k) + 0.9, zf(k) + 2.75)
        if s == 'W' and INTERIOR:                 # the door onto the west wing's roof (teach_in: its leaves)
            out.append(hole(a_y(s, ROOF_DOOR[0]), a_y(s, ROOF_DOOR[1]), zf(5), zf(5) + 2.1, d=0.1, kind='roofdoor',
                            sill=False, transom=False))
        if s == 'E':                              # painted satellite + stars (rear photo)
            extra.append(('mural', a_y(s, 102.5)))
    elif t == 'end' and s == 'E' and W > 3.0:     # recessed balconies + a slit window column (track photo)
        if INTERIOR and 0 in fl:                  # the small door at the east end of the 1F corridor (owner
            # 2026-12-20: up the steps outside from the south, left in through it; teach_in: the leaf)
            out.append(hole(a_y(s, EDOOR_Y[1]), a_y(s, EDOOR_Y[0]), Z0, Z0 + 2.1, d=0.4, kind='door', sill=False,
                            transom=False))
        for k in fl:
            out.append(hole(a_y(s, 101.45), a_y(s, 100.85), zf(k) + 1.0, zf(k) + 2.4, ndiv=1, transom=False))
            if k >= 1:
                out.append(hole(a_y(s, 103.8), a_y(s, 101.8), zf(k), zf(k) + 3.05, d=1.3, ndiv=3,
                                kind='balcony', sill=False))
    elif t == 'estair' and s == 'E':
        for k in range(nf):
            out += row([(a0 + a1) / 2], 1.3, zf(k) + 1.7, zf(k) + 3.2, ndiv=1, transom=False)
    elif t == 'end' and s == 'N':
        if W > 2.0:
            for k in fl:
                out += row([(a0 + a1) / 2], 1.0, zf(k) + 1.1, zf(k) + 2.4, ndiv=1, transom=False)
    elif t == 'o4' and s == 'N':
        n = max(1, round(W / 3.0))
        p = W / n
        cs = centred(a0, a1, n, p)
        for k in fl:
            out += row(cs, p - 0.55, zf(k) + 0.85, zf(k) + 2.85, d=0.3, ndiv=3)
        for i in range(3, n, 3):
            extra.append(('pilaster', a0 + i * p))
    elif t in ('core', 'mid', 'wing', 'estair'):  # wing E = the badge wall, blank; the rest is hidden
        pass
    else:                                         # GUESS: plain punched windows (rear and minor faces)
        n = int((W - 0.8) // 3.6)
        if n >= 1:
            cs, w = centred(a0, a1, n, 3.6), 2.1
        elif W >= 2.0:
            cs, w = [(a0 + a1) / 2], min(1.2, W - 0.8)
        else:
            cs, w = [], 0
        for k in fl:
            out += row(cs, w, zf(k) + 0.9, zf(k) + 2.8)
    return out, extra


def passage_cut(s, holes, extra, depth):
    """Open the ground floor of the 4F wing where 和平门路 runs through it (N and S faces)."""
    p0, p1 = sorted((a_x(s, PASSAGE[0]), a_x(s, PASSAGE[1])))
    m0, m1 = p0 - 0.3, p1 + 0.3                       # keep a pier between the passage and the next window
    holes = [q for q in holes if q['z0'] >= PASS_H or q['a1'] <= m0 or q['a0'] >= m1]
    extra = [e for e in extra if not (e[0] in ('ac', 'pilaster') and m0 < e[1] < m1)]
    holes.append(hole(p0, p1, 0.0, PASS_H, d=depth, kind='passage', sill=False, transom=False))
    return holes, extra


def passage(walls, trim, F, h):
    """The tunnel through the wing: plastered side walls and soffit, stone plinth on the side walls."""
    a0, a1, z1, d = h['a0'], h['a1'], h['z1'], h['d']
    face_n(walls, [F.P(a0, 0, 0), F.P(a0, z1, 0), F.P(a0, z1, d), F.P(a0, 0, d)], F.u, 2)
    face_n(walls, [F.P(a1, 0, 0), F.P(a1, z1, 0), F.P(a1, z1, d), F.P(a1, 0, d)], -F.u, 2)
    face_n(walls, [F.P(a0, z1, 0), F.P(a1, z1, 0), F.P(a1, z1, d), F.P(a0, z1, d)], -Z, 2)
    for a, sg in ((a0, 1), (a1, -1)):                  # plinth along both side walls
        box(trim, F.P(a, 0.0, 0.0), F.P(a + sg * 0.04, 1.0, d), 1)
    box(trim, F.P(a0 - 0.05, z1 - 0.06, -0.05), F.P(a1 + 0.05, z1 + 0.06, 0.02), 0)   # lintel edge


# ------------------------------------------------------------------ builders
def surface(mb, F, a0, a1, z0, z1, holes, mat, d=0.0, nrm=None):
    """Wall plane with rectangular holes, as a grid of quads (no T-junctions)."""
    nrm = F.n if nrm is None else nrm
    xs = sorted({a0, a1, *[h[k] for h in holes for k in ('a0', 'a1') if a0 < h[k] < a1]})
    zs = sorted({z0, z1, *[h[k] for h in holes for k in ('z0', 'z1') if z0 < h[k] < z1]})
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            ca, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if any(h['a0'] < ca < h['a1'] and h['z0'] < cz < h['z1'] for h in holes):
                continue
            face_n(mb, [F.P(xs[i], zs[j], d), F.P(xs[i + 1], zs[j], d), F.P(xs[i + 1], zs[j + 1], d),
                        F.P(xs[i], zs[j + 1], d)], nrm, mat)


def reveals(mb, F, h, mat, sill_mat):
    a0, a1, z0, z1, d = h['a0'], h['a1'], h['z0'], h['z1'], h['d']
    top = h.get('spring', z1)
    face_n(mb, [F.P(a0, z0, 0), F.P(a0, top, 0), F.P(a0, top, d), F.P(a0, z0, d)], F.u, mat)
    face_n(mb, [F.P(a1, z0, 0), F.P(a1, top, 0), F.P(a1, top, d), F.P(a1, z0, d)], -F.u, mat)
    face_n(mb, [F.P(a0, z0, 0), F.P(a1, z0, 0), F.P(a1, z0, d), F.P(a0, z0, d)], Z, sill_mat)
    if 'spring' not in h:
        face_n(mb, [F.P(a0, z1, 0), F.P(a1, z1, 0), F.P(a1, z1, d), F.P(a0, z1, d)], -Z, mat)


def arch_fill(mb, F, h, mat, back_d):
    """Spandrels (front and back) and the curved soffit of a semicircular arch."""
    a0, a1, zs, z1 = h['a0'], h['a1'], h['spring'], h['z1']
    r, ac, N = (a1 - a0) / 2, (a0 + a1) / 2, 12
    arc = [(ac - r * math.cos(math.pi * k / N), zs + r * math.sin(math.pi * k / N)) for k in range(N + 1)]
    for d, nrm in ((0.0, F.n), (back_d, -F.n)):
        for k in range(N):
            corner = (a0, z1) if k < N // 2 else (a1, z1)
            face_n(mb, [F.P(*corner, d), F.P(*arc[k], d), F.P(*arc[k + 1], d)], nrm, mat)
    for k in range(N):
        (pa, pz), (qa, qz) = arc[k], arc[k + 1]
        inward = -(F.u * ((pa + qa) / 2 - ac) + Z * ((pz + qz) / 2 - zs))
        face_n(mb, [F.P(pa, pz, 0), F.P(qa, qz, 0), F.P(qa, qz, back_d), F.P(pa, pz, back_d)], inward, mat)


def window(fr, gl, F, h, fmat=0):
    """Glass at the back of the reveal, white aluminium frame with mullions/transom, stone sill."""
    a0, a1, z0, z1, d = h['a0'], h['a1'], h['z0'], h['z1'], h['d']
    face_n(gl, [F.P(a0, z0, d), F.P(a1, z0, d), F.P(a1, z1, d), F.P(a0, z1, d)], F.n, 0)
    w, e0, e1 = 0.06, d - 0.07, d - 0.005
    box(fr, F.P(a0, z0, e0), F.P(a1, z0 + w, e1), fmat)
    box(fr, F.P(a0, z1 - w, e0), F.P(a1, z1, e1), fmat)
    box(fr, F.P(a0, z0 + w, e0), F.P(a0 + w, z1 - w, e1), fmat)
    box(fr, F.P(a1 - w, z0 + w, e0), F.P(a1, z1 - w, e1), fmat)
    for i in range(1, h['ndiv']):
        m = a0 + (a1 - a0) * i / h['ndiv']
        box(fr, F.P(m - 0.025, z0 + w, e0), F.P(m + 0.025, z1 - w, e1), fmat)
    if h['transom'] and z1 - z0 > 1.6:
        box(fr, F.P(a0 + w, z1 - 0.6, e0 + 0.01), F.P(a1 - w, z1 - 0.55, e1), fmat)
    if h['sill']:
        box(fr, F.P(a0 - 0.06, z0 - 0.06, -0.06), F.P(a1 + 0.06, z0 + 0.03, e0), 1)


def band(mb, F, a0, a1, zb0, zb1, holes, proud, mat, ext=0.035):
    """Horizontal strip on the wall, interrupted (or cut down) where it meets an opening."""
    cuts = sorted((h['a0'], h['a1'], h['z0']) for h in holes
                  if h['a1'] > a0 and h['a0'] < a1 and h['z0'] < zb1 and h['z1'] > zb0)
    cur = a0 - ext
    pieces = []
    for c0, c1, cz in cuts:
        pieces.append((cur, c0, zb1))
        if cz > zb0 + 0.01:
            pieces.append((c0, c1, min(zb1, cz)))
        cur = c1
    pieces.append((cur, a1 + ext, zb1))
    for p0, p1, top in pieces:
        if p1 - p0 > 0.01:
            box(mb, F.P(p0, zb0, -proud), F.P(p1, top, 0.0), mat)


def loggia(walls, gl, fr, F, la0, la1, arches):
    """Covered walkway behind the ground-floor arches."""
    Tp, L, zc = 0.5, 2.6, Z0 + 3.5
    surface(walls, F, la0, la1, Z0, zc, [dict(h, z1=h['z1']) for h in arches], 0, d=Tp, nrm=-F.n)
    face_n(walls, [F.P(la0, zc, Tp), F.P(la1, zc, Tp), F.P(la1, zc, L), F.P(la0, zc, L)], -Z, 2)
    face_n(walls, [F.P(la0, Z0, Tp), F.P(la1, Z0, Tp), F.P(la1, Z0, L), F.P(la0, Z0, L)], Z, 3)
    for a, nrm in ((la0, F.u), (la1, -F.u)):
        face_n(walls, [F.P(a, Z0, Tp), F.P(a, zc, Tp), F.P(a, zc, L), F.P(a, Z0, L)], nrm, 2)
    zg = Z0 + 2.85
    face_n(walls, [F.P(la0, zg, L), F.P(la1, zg, L), F.P(la1, zc, L), F.P(la0, zc, L)], F.n, 2)
    face_n(gl, [F.P(la0, Z0, L), F.P(la1, Z0, L), F.P(la1, zg, L), F.P(la0, zg, L)], F.n, 0)
    n = max(1, round((la1 - la0) / 1.45))
    for i in range(n + 1):
        m = la0 + (la1 - la0) * i / n
        box(fr, F.P(m - 0.04, Z0, L - 0.08), F.P(m + 0.04, zg, L))
    for zz in (Z0 + 2.4, zg - 0.06):
        box(fr, F.P(la0, zz, L - 0.08), F.P(la1, zz + 0.06, L))


def parapet(walls, trim, fr, b, s, t0, t1, dots, cut0=False, cut1=False):
    """Parapet + white coping along one roof edge. Side (E/W) pieces start/stop short of the N/S
    pieces at corners (cut0/cut1) so no two copings overlap."""
    n = Vector(SIDES[s][0])
    h = b['h']
    inward = -n
    A, Bv = Vector((*_pt(b, s, t0), 0)), Vector((*_pt(b, s, t1), 0))
    run = (Bv - A).normalized()
    box(walls, A + Z * h, Bv + inward * T_PAR + Z * (h + PAR), 0)
    e0 = -0.05 if cut0 else 0.05
    e1 = -0.05 if cut1 else 0.05
    if s in 'EW':
        e0, e1 = (-0.05 if cut0 else 0.0), (-0.05 if cut1 else 0.0)
    box(trim, A - run * e0 + n * 0.05 + Z * (h + PAR), Bv + run * e1 + inward * (T_PAR + 0.05) + Z * (h + PAR + 0.09), 0)
    if dots and (Bv - A).length > 1.2:
        L = (Bv - A).length
        k = int((L - 0.6) // 0.62)
        zc = h + PAR - 0.32
        for i in range(k):
            c = A + run * (L / 2 + (i - (k - 1) / 2) * 0.62)
            box(fr, c - run * 0.1 + Z * (zc - 0.1), c + run * 0.1 + n * 0.03 + Z * (zc + 0.1), 1)


def arch_glass(gl, F, h):
    """Glass in the semicircular head of an arched window."""
    a0, a1, zs, d = h['a0'], h['a1'], h['spring'], h['d']
    r, ac, N = (a1 - a0) / 2, (a0 + a1) / 2, 12
    arc = [(ac - r * math.cos(math.pi * k / N), zs + r * math.sin(math.pi * k / N)) for k in range(N + 1)]
    for k in range(N):
        face_n(gl, [F.P(ac, zs, d), F.P(*arc[k], d), F.P(*arc[k + 1], d)], F.n, 0)


def railing(fr, b, s, t0, t1):
    """Steel railing on top of a parapet (photos: wings and centre block)."""
    n = Vector(SIDES[s][0])
    A = Vector((*_pt(b, s, t0 + 0.15, -T_PAR / 2), 0))
    Bv = Vector((*_pt(b, s, t1 - 0.15, -T_PAR / 2), 0))
    zt = b['h'] + PAR + 0.09
    L = (Bv - A).length
    k = max(1, round(L / 1.6))
    e = Vector((0.025, 0.025, 0))
    for i in range(k + 1):
        p = A + (Bv - A) * (i / k)
        box(fr, p - e + Z * zt, p + e + Z * (zt + 1.0), 2)
    for zz in (zt + 0.45, zt + 0.95):
        box(fr, A - e + Z * zz, Bv + e + Z * (zz + 0.05), 2)


def ac_unit(det, F, a, z):
    box(det, F.P(a - 0.42, z, -0.3), F.P(a + 0.42, z + 0.58, 0.0), 0)
    box(det, F.P(a - 0.36, z + 0.08, -0.31), F.P(a + 0.08, z + 0.5, -0.3), 1)    # fan grille
    for s in (-0.3, 0.3):                                                           # brackets
        box(det, F.P(a + s - 0.02, z - 0.05, -0.32), F.P(a + s + 0.02, z, 0.0), 1)


def mural(det, F, a):
    """Satellite with two panels and a dish, and four yellow stars, painted/relief on the 6th storey.
    Shape from the rear photo; exact outlines are a GUESS."""
    zc = 20.3 + DZ
    box(det, F.P(a - 0.35, zc - 0.3, -0.12), F.P(a + 0.35, zc + 0.3, 0.0), 3)          # body
    for sg in (-1, 1):
        box(det, F.P(a + sg * 0.35, zc - 0.03, -0.06), F.P(a + sg * 0.5, zc + 0.03, 0.0), 3)
        box(det, F.P(a + sg * 0.5, zc - 0.22, -0.06), F.P(a + sg * 1.6, zc + 0.22, 0.0), 3)
    p0 = F.P(a + 0.25, zc + 0.55, -0.12)
    det.cyl(p0, p0 - F.n * 0.06, 0.3, mat=3, seg=16, smooth=False, r2=0.22)       # dish
    box(det, F.P(a + 0.1, zc + 0.28, -0.1), F.P(a + 0.18, zc + 0.5, -0.04), 3)
    for ya, za in ((-100.9, 21.3), (-101.3, 19.85), (-104.1, 21.25), (-103.8, 19.8)):
        sa = a + (ya - (-102.5))
        pts = [F.P(sa + (0.3 if i % 2 == 0 else 0.12) * math.sin(math.pi * i / 5),
                   za + (0.3 if i % 2 == 0 else 0.12) * math.cos(math.pi * i / 5), -0.01) for i in range(10)]
        ctr = F.P(sa, za, -0.01)
        for i in range(10):
            face_n(det, [ctr, pts[i], pts[(i + 1) % 10]], F.n, 2)


def wing_roof(b, walls, trim, fr, gl, det, deck, steps):
    """A 5F wing's roof: tiles, the raised felt strip over the corridor and (west) the steps up from the 6F door."""
    x0, x1, y0, y1, h = b['x0'], b['x1'], b['y0'], b['y1'], b['h']
    ys0, ys1 = STRIP_Y
    top = h + STRIP_H

    def flat(xa, ya, xb, yb, z, m):
        face_n(deck, [(xa, ya, z), (xb, ya, z), (xb, yb, z), (xa, yb, z)], Z, m)
    flat(x0, y0, x1, ys0, h, 0)
    flat(x0, ys1, x1, y1, h, 0)
    xr = x0
    if steps:
        r0, r1, land = ROOF_REC
        n, tr = ROOF_STEPS
        xr = x0 + land + (n - 1) * tr
        flat(x0, r0, x0 + land, r1, h, 1)
        for i in range(1, n + 1):                          # risers, treads (the last tread is the strip itself)
            xa, za = x0 + land + (i - 1) * tr, h + STRIP_H * i / n
            face_n(walls, [(xa, r0, za - STRIP_H / n), (xa, r1, za - STRIP_H / n), (xa, r1, za), (xa, r0, za)], Vector((-1, 0, 0)), 1)
            if i < n:
                flat(xa, r0, xa + tr, r1, za, 1)
        for y, ny in ((r0, 1), (r1, -1)):                  # the recess's sides
            face_n(walls, [(x0, y, h), (xr, y, h), (xr, y, top), (x0, y, top)], Vector((0, ny, 0)), 0)
        flat(x0, ys0, xr, r0, top, 1)
        flat(x0, r1, xr, ys1, top, 1)
    flat(xr, ys0, x1, ys1, top, 1)
    for y, s in ((ys0, 'N'), (ys1, 'S')):
        F = Face(SIDES[s][0], Vector(SIDES[s][0]).dot(Vector((x0, y, 0))))
        a0, a1 = sorted((F.a_of(x0, y), F.a_of(x1, y)))
        k = int((a1 - a0) // 2.9)
        holes = [hole(c - 0.7, c + 0.7, h + 0.20, h + 0.52, d=0.1, ndiv=2, transom=False, sill=False)
                 for c in [(a0 + a1) / 2 + (i - (k - 1) / 2) * 2.9 for i in range(k)]]
        surface(walls, F, a0, a1, h, top, holes, 0)
        for q in holes:
            reveals(walls, F, q, 0, 0)
            window(fr, gl, F, q)
        o = 0.05 if s == 'N' else -0.05
        box(trim, Vector((x0, y - o, top - 0.05)), Vector((x1, y + 4 * o, top + STRIP_EDGE)), 0)
    if steps:                                              # two outdoor units by the front parapet (drone shots)
        for i in range(2):
            x = 66.9 + i * 1.35
            det.box(x - 0.5, 93.2, h + 0.12, x + 0.5, 93.62, h + 0.95, 0)
            det.box(x - 0.42, 93.62, h + 0.22, x + 0.18, 93.632, h + 0.85, 1)
            for e in (-0.38, 0.38):
                det.box(x + e - 0.04, 93.15, h, x + e + 0.04, 93.67, h + 0.12, 1)


def build(M, C):
    T = materials(M)
    rng.seed(7)
    B = [dict(id=i, x0=x0, x1=x1, y0=y0, y1=y1, floors=nf, tag=tag, h=zf(nf))
         for i, x0, x1, y0, y1, nf, tag in BOXES]
    walls = MB('teach_walls', [T['brick'], T['roof'], T['plaster'], T['granite'], T['tile'], T['teal']], C)
    trim = MB('teach_trim', [T['trim'], T['plinth'], T['band']], C)
    fr = MB('teach_frames', [T['frame'], T['trim'], T['steel'], T['mullion'], T['frame_dark']], C)
    gl = MB('teach_glass', [T['glass']], C)
    gn = MB('teach_glass_navy', [T['glass_navy']], C)
    det = MB('teach_details', [T['ac'], T['acdark'], T['star'], T['trim']], C)
    for t in ('roof_tile', 'roof_felt'):
        plaza.TEX_SIZE[t] = 3.0
    deck = MB('teach_roof_deck', [plaza.detail_mat('roof_tile', 0.85), plaza.detail_mat('roof_felt', 0.9)], C)
    for b in B:
        h = b['h']
        ex = {s: exposure(B, b, s) for s in 'NSEW'}
        if b['tag'] == 'mid':
            wing_roof(b, walls, trim, fr, gl, det, deck, INTERIOR and b['x0'] > CX)
        else:
            face_n(walls, [(b['x0'], b['y0'], h), (b['x1'], b['y0'], h), (b['x1'], b['y1'], h), (b['x0'], b['y1'], h)],
                   Z, ROOF_MAT.get(b['tag'], 1))
        for s in 'NSEW':
            n, fk, _ = SIDES[s]
            F = Face(n, Vector(n).dot(Vector((*_pt(b, s, 0.0), 0))))
            for t0, t1, cv in ex[s]:
                if cv >= h - 1e-6:
                    continue
                pa, pb = F.a_of(*_pt(b, s, t0)), F.a_of(*_pt(b, s, t1))
                a0, a1 = min(pa, pb), max(pa, pb)
                holes, extra = style_holes(b, s, a0, a1, cv)
                if b['tag'] == 'o4' and s in 'NS':
                    holes, extra = passage_cut(s, holes, extra, b['y1'] - b['y0'])
                holes = [q for q in holes if q['a0'] >= a0 - 1e-6 and q['a1'] <= a1 + 1e-6 and q['z0'] >= cv]
                surface(walls, F, a0, a1, cv, h, holes, 0)
                for q in holes:
                    k = q['kind']
                    if k == 'passage':
                        if s == 'N':
                            passage(walls, trim, F, q)
                        continue
                    if k == 'void':                       # interior opening (INTERIOR): faces in teach_in.py
                        continue
                    reveals(walls, F, q, 0, 3 if k in ('arch', 'door') else 2 if k == 'balcony' else 0)
                    if k == 'arch':
                        arch_fill(walls, F, q, 0, q['d'])
                    elif k == 'archwin':
                        arch_fill(walls, F, q, 0, q['d'])
                        window(fr, gl, F, dict(q, z1=q['spring'], transom=False))
                        arch_glass(gl, F, q)
                    elif k == 'balcony':
                        window(fr, gl, F, dict(q, transom=True))
                        box(walls, F.P(q['a0'], q['z0'], 0.02), F.P(q['a1'], q['z0'] + 1.05, 0.22), 0)
                        box(trim, F.P(q['a0'], q['z0'] + 1.05, 0.0), F.P(q['a1'], q['z0'] + 1.12, 0.24), 0)
                    elif k == 'win':
                        window(fr, gl, F, q)
                    elif k == 'navy':
                        window(fr, gn, F, q, fmat=4)
                for k in range(1, b['floors']):           # light stone band at every floor line
                    if cv + 0.1 < zf(k) < h - 0.1:
                        band(trim, F, a0, a1, zf(k) - 0.06, zf(k) + 0.06, holes, 0.025, 2)
                if s in 'SEW' and b['tag'] not in ('o4', 'o4end'):   # second band at sill level (rear photo)
                    for k in range(1, b['floors']):
                        if cv + 0.1 < zf(k) + 0.72 and zf(k) + 0.86 < h - 0.1:
                            band(trim, F, a0, a1, zf(k) + 0.72, zf(k) + 0.86, holes, 0.02, 2)
                if cv < 0.01:                               # stone plinth
                    band(trim, F, a0, a1, 0.0, 1.0 if b['tag'] not in ('mid', 'wing') or s != 'S' else Z0 + 0.75, holes, 0.04, 1)
                for e in extra:
                    if e[0] == 'loggia':
                        loggia(walls, gl, fr, F, e[1], e[2], [q for q in holes if q['kind'] == 'arch'])
                    elif e[0] == 'pilaster':
                        box(trim, F.P(e[1] - 0.2, 0.0, -0.08), F.P(e[1] + 0.2, h + PAR, 0.0), 0)
                    elif e[0] == 'ac':
                        ac_unit(det, F, e[1], e[2])
                    elif e[0] == 'mural':
                        mural(det, F, e[1])
        # parapets on roof edges whose outside is lower
        for s in 'NSEW':
            for t0, t1, cv in ex[s]:
                if cv >= h - 1e-6:
                    continue
                cut0 = cut1 = False
                if s in 'EW':
                    xk = 'x0' if s == 'E' else 'x1'

                    def has_par(sk):
                        return any(q0 - 1e-6 <= b[xk] <= q1 + 1e-6 and c2 < h - 1e-6 for q0, q1, c2 in ex[sk])
                    if abs(t0 - b['y0']) < 1e-6 and has_par('N'):
                        t0, cut0 = t0 + T_PAR, True
                    if abs(t1 - b['y1']) < 1e-6 and has_par('S'):
                        t1, cut1 = t1 - T_PAR, True
                elif b['tag'] in RAILING and t1 - t0 > 1.0:
                    railing(fr, b, s, t0, t1)
                parapet(walls, trim, fr, b, s, t0, t1, b['tag'] in DOTS, cut0, cut1)
    for x0, x1, y0, y1, z0, z1 in ROOF_BOXES:
        trim.box(x0, y0, z0, x1, y1, z1, 0)
    for x, y, z0, z1 in DOWNPIPES:
        fr.cyl((x, y, z0), (x, y, z1), 0.07, mat=1, seg=10)
    plaza.detail_uv(deck)
    deck.finish(recalc=False)
    bay(T, C, walls, trim, fr, CY_F, True)
    rear_bay(T, C, walls, trim, fr)
    dome(T, C, walls, trim)
    badge(T, C, trim)
    for mb in (walls, trim, det):
        weld(mb)
    for mb in (walls, trim, fr, gl, gn, det):
        mb.finish(recalc=False)


def bay(T, C, walls, trim, fr, cy, front):
    """Half-cylinder glass bay on the centre block, with the open porch, the flat glass door wall and
    the fan of steps, carrying the motto (used for the front; the rear is rear_bay())."""
    c = (CX, cy)
    a0, a1 = (math.pi, 2 * math.pi) if front else (0.0, math.pi)
    sfx = 'f' if front else 'r'
    out = -1 if front else 1                      # outward y direction
    hc = zf(6)
    zs, zt = PORCH_Z
    g = MB(f'teach_bay_glass_{sfx}', [T['glass']], C)
    tube(g, c, R, zt, GLASS_TOP, 0, seg=48, a0=a0, a1=a1)
    g.finish(recalc=False)
    for i in range(18):                           # mullions and a spandrel ring at every floor
        rbox(fr, c, a0 + math.pi * (i + 0.5) / 18, R - 0.02, R + 0.08, 0.05, zt, GLASS_TOP, 3)
    for k in range(2, 6):
        z = zf(k)
        tube(fr, c, R + 0.06, z - 0.12, z + 0.1, 3, seg=48, a0=a0, a1=a1)
        annulus(fr, c, R, R + 0.06, z + 0.1, 3, True, seg=48, a0=a0, a1=a1)
        annulus(fr, c, R, R + 0.06, z - 0.12, 3, False, seg=48, a0=a0, a1=a1)
    # white band from the top of the glass to the coping, tiled half-disc roof inside it
    tube(trim, c, R + 0.06, GLASS_TOP, hc + PAR + 0.09, 0, seg=48, a0=a0, a1=a1)
    annulus(trim, c, R, R + 0.06, GLASS_TOP, 0, False, seg=48, a0=a0, a1=a1)
    annulus(trim, c, R - T_PAR, R + 0.06, hc + PAR + 0.09, 0, True, seg=48, a0=a0, a1=a1)
    tube(trim, c, R - T_PAR, hc, hc + PAR + 0.09, 0, seg=48, a0=a0, a1=a1, out=False)
    annulus(walls, c, 0.0, R - T_PAR, hc, 4, True, seg=24, a0=a0, a1=a1)
    # porch: soffit, band, columns, floor
    p = MB(f'teach_porch_{sfx}', [T['trim'], T['granite'], T['plaster']], C)
    annulus(p, c, 0.0, PORCH_R, zs, 2, False, seg=48, a0=a0, a1=a1)
    tube(p, c, PORCH_R, zs, zt, 0, seg=64, a0=a0, a1=a1)
    annulus(p, c, R, PORCH_R, zt, 0, True, seg=64, a0=a0, a1=a1)
    annulus(p, c, 0.0, FAN_R0, Z0, 1, True, seg=48, a0=a0, a1=a1)
    tube(p, c, FAN_R0, Z0 - FAN_RISE, Z0, 1, seg=64, a0=a0, a1=a1)
    # fan of shallow granite steps down to the plaza (drone shots); slightly over 180 deg so the ends
    # tuck into the wing walls
    dl = 0.03
    r0, z = FAN_R0, Z0
    for i in range(FAN_N):
        r1, z = r0 + FAN_STEP, z - FAN_RISE
        # the lowest step came out at z = 0: level with the ground under the plaza paving and 3 cm below
        # the paving itself, so it baked black (owner: a black ring round the steps). Keep it just above
        # the paving (plaza.Z_PAVE = 0.03)
        z = max(z, 0.045)
        annulus(p, c, r0 - 0.05, r1, z, 1, True, seg=64, a0=a0 - dl, a1=a1 + dl)
        tube(p, c, r1, max(0.0, z - FAN_RISE), z, 1, seg=64, a0=a0 - dl, a1=a1 + dl)
        r0 = r1
    weld(p)
    p.finish(recalc=False)
    for deg in (-55, -20, 20, 55):
        a = (a0 + a1) / 2 + math.radians(deg)
        fr.cyl((CX + 7.15 * math.cos(a), cy + 7.15 * math.sin(a), Z0),
               (CX + 7.15 * math.cos(a), cy + 7.15 * math.sin(a), zs), 0.28, mat=1, seg=20)
    # the flat glass door wall in the opening of the centre block (user: 一平的玻璃门)
    # GUESS: leaf count, frame colour and handle shape (no close photo yet)
    x0, x1 = CX - R, CX + R
    y = cy - out * 0.15
    if INTERIOR:
        door_wall_open(T, C, fr, x0, x1, y, out, zs, 2, sfx)
    else:
        door_wall_fixed(T, C, fr, x0, x1, y, out, zs, 2, sfx)
    if front:                                                 # 勤慎诚勇, left to right from the plaza
        step = 1.75 / PORCH_R
        for i, ch in enumerate(MOTTO):
            a = math.radians(270) + (i - (len(MOTTO) - 1) / 2) * step
            text_obj(f'teach_motto_{i}', ch, MOTTO_FONT, 1.3,
                     (CX + PORCH_R * math.cos(a), cy + PORCH_R * math.sin(a), (zs + zt) / 2 - 0.05),
                     (math.pi / 2, 0, a - math.radians(270)), T['gold'], C, extrude=0.025)


def door_wall_fixed(T, C, fr, x0, x1, y, out, zs, fm, sfx):
    """Flat glass door wall: one glass plane, rails, stiles, pull handles (no interior: it does not open)."""
    d = MB(f'teach_door_glass_{sfx}', [T['glass']], C)
    face_n(d, [(x0, y, Z0), (x1, y, Z0), (x1, y, zs), (x0, y, zs)], Vector((0, out, 0)), 0)
    d.finish(recalc=False)
    N = 8
    w = (x1 - x0) / N
    yo, yi = sorted((y + out * 0.1, y - out * 0.02))
    for zz in (Z0, Z0 + 2.7, zs - 0.1):                     # rails (bottom, door head, top)
        fr.box(x0, yo, zz, x1, yi, zz + 0.1, fm)
    for i in range(N + 1):                                    # stiles
        fr.box(x0 + i * w - 0.06, yo, Z0, x0 + i * w + 0.06, yi, zs, fm)
    for i in range(N):                                        # pull handles at the meeting stiles
        xh = x0 + (i + 1) * w - 0.14 if i % 2 == 0 else x0 + i * w + 0.14
        fr.cyl((xh, y + out * 0.16, Z0 + 0.8), (xh, y + out * 0.16, Z0 + 1.9), 0.02, mat=2, seg=8)


def door_wall_open(T, C, fr, x0, x1, y, out, zs, fm, sfx):
    """INTERIOR: the same door wall, but its middle two leaves are doors (door_ objects hinged on their outer
    edges, opening inward), so the building can be entered. Closed, it looks as before."""
    N = 8
    w = (x1 - x0) / N
    yo, yi = sorted((y + out * 0.1, y - out * 0.02))
    da, db = x0 + 3 * w, x0 + 5 * w
    n = Vector((0, out, 0))
    d = MB(f'teach_door_glass_{sfx}', [T['glass']], C)
    for a, b, z0 in ((x0, da, Z0), (db, x1, Z0), (da, db, Z0 + 2.7)):
        face_n(d, [(a, y, z0), (b, y, z0), (b, y, zs), (a, y, zs)], n, 0)
    d.finish(recalc=False)
    for zz in (Z0 + 2.7, zs - 0.1):                         # rails (door head, top)
        fr.box(x0, yo, zz, x1, yi, zz + 0.1, fm)
    for a, b in ((x0, da), (db, x1)):                       # bottom rail beside the doors
        fr.box(a, yo, Z0, b, yi, Z0 + 0.1, fm)
    for i in range(N + 1):                                    # stiles (the middle one is on the leaves)
        if i != 4:
            fr.box(x0 + i * w - 0.06, yo, Z0, x0 + i * w + 0.06, yi, zs, fm)
    for i in range(N):                                        # pull handles of the fixed leaves
        if i in (3, 4):
            continue
        xh = x0 + (i + 1) * w - 0.14 if i % 2 == 0 else x0 + i * w + 0.14
        fr.cyl((xh, y + out * 0.16, Z0 + 0.8), (xh, y + out * 0.16, Z0 + 1.9), 0.02, mat=2, seg=8)
    mats = [T['glass'], fr.mats[fm], fr.mats[2]]
    for i, (h, sg) in enumerate(((da, 1), (db, -1))):
        a, b = sorted((h + sg * 0.06, CX - sg * 0.003))
        m = MB(f'door_teach_{sfx}_{i}', mats, C)
        face_n(m, [(a, y, Z0 + 0.1), (b, y, Z0 + 0.1), (b, y, Z0 + 2.62), (a, y, Z0 + 2.62)], n, 0)
        m.box(a, yo, Z0, b, yi, Z0 + 0.1, 1)                  # bottom rail
        m.box(a, yo, Z0 + 2.62, b, yi, Z0 + 2.7, 1)           # top rail
        m.box(CX - sg * 0.063, yo, Z0, CX - sg * 0.003, yi, Z0 + 2.7, 1)   # meeting stile
        xh = CX - sg * 0.14
        for yy in (y + out * 0.16, y - out * 0.14):           # pull handles, both faces
            m.cyl((xh, yy, Z0 + 0.8), (xh, yy, Z0 + 1.9), 0.02, mat=2, seg=8)
        ob = m.finish(recalc=False)
        hinge = Vector((h, y, Z0))
        ob.data.transform(Matrix.Translation(-hinge))
        ob.location = hinge
        ob['door_swing'] = 90.0 * sg * -out                   # inward

def _rc(phi):
    """Distance from the rear bay axis (CX, CY_R) to the canopy edge in plan direction phi
    (0 = +x along the wall, pi/2 = straight out to the south). The canopy circle is centred RC_E behind
    the wall."""
    uy = math.sin(phi)
    return -RC_E * uy + math.sqrt(RC_R ** 2 - RC_E ** 2 * (1 - uy ** 2))


def rear_bay(T, C, walls, trim, fr):
    """The rear (south) entrance, owner photos 2026-12-16: a half-cylinder of near-black blue glass from
    the canopy to the wings' roof line, a thick curved canopy of light stone panels on four round grey
    columns, a flat glass door wall under it, and a wide fan of shallow granite steps.
    GUESSES: the canopy's plan curve (from the topdown drone shot), the panel joint spacing, the door
    leaves, the exact step count (the photos show about nine to twelve shallow steps)."""
    c = (CX, CY_R)
    zs, zt = PORCH_Z
    N = 72
    # the glass half-cylinder, dark mullions and a dark spandrel ring at every floor
    g = MB('teach_bay_glass_r', [T['glass_navy']], C)
    tube(g, c, RB_R, zt, RB_TOP, 0, seg=48, a0=0.0, a1=math.pi)
    g.finish(recalc=False)
    for i in range(16):
        rbox(fr, c, math.pi * (i + 0.5) / 16, RB_R - 0.02, RB_R + 0.06, 0.05, zt, RB_TOP, 4)
    for k in range(2, 6):
        z = zf(k)
        tube(fr, c, RB_R + 0.05, z - 0.1, z + 0.08, 4, seg=48, a0=0.0, a1=math.pi)
        annulus(fr, c, RB_R, RB_R + 0.05, z + 0.08, 4, True, seg=48, a0=0.0, a1=math.pi)
        annulus(fr, c, RB_R, RB_R + 0.05, z - 0.1, 4, False, seg=48, a0=0.0, a1=math.pi)
    # white coping round the top of the glass, tiled half-disc roof inside it (drone shots: a red roof
    # inside a light rim), level with the wings' coping, just under the 6th-storey window
    ztop = RB_TOP + 0.45
    tube(trim, c, RB_R + 0.06, RB_TOP, ztop, 0, seg=48, a0=0.0, a1=math.pi)
    annulus(trim, c, RB_R, RB_R + 0.06, RB_TOP, 0, False, seg=48, a0=0.0, a1=math.pi)
    annulus(trim, c, RB_R - T_PAR, RB_R + 0.06, ztop, 0, True, seg=48, a0=0.0, a1=math.pi)
    tube(trim, c, RB_R - T_PAR, RB_TOP + 0.15, ztop, 0, seg=48, a0=0.0, a1=math.pi, out=False)
    annulus(walls, c, 0.0, RB_R - T_PAR, RB_TOP + 0.15, 4, True, seg=24, a0=0.0, a1=math.pi)

    # canopy: soffit, the stone band (panel joints), a white cap, the roof deck inside an upstand
    p = MB('teach_porch_r', [T['canopy'], T['granite'], T['plaster'], T['joint'], T['trim'], T['riser']], C)
    phis = [math.pi * i / N for i in range(N + 1)]
    rcs = [_rc(a) for a in phis]

    def P(a, r, z):
        return (CX + r * math.cos(a), CY_R + r * math.sin(a), z)

    def nrm(a):
        """Outward normal of the canopy band at plan direction a (radial from the canopy centre)."""
        q = Vector(P(a, _rc(a), 0.0)) - Vector((CX, CY_R - RC_E, 0.0))
        return q.normalized()

    c0 = (CX, CY_R, zs)
    for i in range(N):
        a, b = phis[i], phis[i + 1]
        ra, rb = rcs[i], rcs[i + 1]
        n = nrm((a + b) / 2)
        face_n(p, [c0, P(a, ra, zs), P(b, rb, zs)], -Z, 2)                                     # soffit
        face_n(p, [P(a, ra, zs), P(b, rb, zs), P(b, rb, zt - 0.06), P(a, ra, zt - 0.06)], n, 0)  # band
        # white cap: lip, face, top (over the upstand)
        ea, eb = ra + 0.04, rb + 0.04
        face_n(p, [P(a, ra, zt - 0.06), P(b, rb, zt - 0.06), P(b, eb, zt - 0.06), P(a, ea, zt - 0.06)], -Z, 4)
        face_n(p, [P(a, ea, zt - 0.06), P(b, eb, zt - 0.06), P(b, eb, zt + 0.08), P(a, ea, zt + 0.08)], n, 4)
        ia, ib = ra - 0.28, rb - 0.28
        face_n(p, [P(a, ia, zt + 0.08), P(b, ib, zt + 0.08), P(b, eb, zt + 0.08), P(a, ea, zt + 0.08)], Z, 4)
        face_n(p, [P(a, ia, RC_DECK), P(b, ib, RC_DECK), P(b, ib, zt + 0.08), P(a, ia, zt + 0.08)], -n, 0)
        face_n(p, [P(a, RB_R + 0.1, RC_DECK), P(b, RB_R + 0.1, RC_DECK), P(b, ib, RC_DECK), P(a, ia, RC_DECK)], Z, 2)
        # horizontal joint between the two courses of panels
        zm = (zs + zt - 0.06) / 2
        face_n(p, [P(a, ra + 0.006, zm - 0.012), P(b, rb + 0.006, zm - 0.012), P(b, rb + 0.006, zm + 0.012),
                   P(a, ra + 0.006, zm + 0.012)], n, 3)
    # flashing where the glass rises out of the deck
    tube(p, c, RB_R + 0.1, RC_DECK, zt + 0.05, 4, seg=48, a0=0.0, a1=math.pi)
    annulus(p, c, RB_R, RB_R + 0.1, zt + 0.05, 4, True, seg=48, a0=0.0, a1=math.pi)
    # vertical panel joints, about every 1.25 m along the band
    L = sum(math.dist(P(phis[i], rcs[i], 0)[:2], P(phis[i + 1], rcs[i + 1], 0)[:2]) for i in range(N))
    nj = round(L / 1.25)
    acc, j, want = 0.0, 1, L / nj
    for i in range(N):
        seg = math.dist(P(phis[i], rcs[i], 0)[:2], P(phis[i + 1], rcs[i + 1], 0)[:2])
        while j < nj and acc + seg >= j * want:
            a = phis[i] + (phis[i + 1] - phis[i]) * (j * want - acc) / seg
            n = nrm(a)
            t = Vector((-n.y, n.x, 0.0)) * 0.012
            q = Vector(P(a, _rc(a), 0.0)) + n * 0.006
            face_n(p, [(q - t).to_tuple()[:2] + (zs,), (q + t).to_tuple()[:2] + (zs,),
                       (q + t).to_tuple()[:2] + (zt - 0.06,), (q - t).to_tuple()[:2] + (zt - 0.06,)], n, 3)
            j += 1
        acc += seg
    # four round grey columns, dark base rings (photo: two in front of the doors, one at each end)
    for d in (-68, -30, 30, 68):
        a = math.pi / 2 + math.radians(d)
        r = _rc(a) - 0.75
        x, y = CX + r * math.cos(a), CY_R + r * math.sin(a)
        p.cyl((x, y, Z0), (x, y, zs), 0.3, mat=0, seg=24)
        p.cyl((x, y, Z0), (x, y, Z0 + 0.22), 0.34, mat=3, seg=24)

    # landing at the floor level under the canopy, then the fan of steps (concentric with the canopy);
    # the step ends run into the wing walls
    cc = (CX, CY_R - RC_E)
    yc = 111.85

    def arc(rho, M=96):
        s0 = math.asin(max(-1.0, min(1.0, (yc - cc[1]) / rho)))
        return [(cc[0] + rho * math.cos(s0 + (math.pi - 2 * s0) * k / M),
                 cc[1] + rho * math.sin(s0 + (math.pi - 2 * s0) * k / M)) for k in range(M + 1)]
    outer = arc(RF_R0)
    mid = (CX, yc, Z0)
    for (x0, y0), (x1, y1) in zip(outer, outer[1:]):
        face_n(p, [mid, (x0, y0, Z0), (x1, y1, Z0)], Z, 1)
    z_prev = Z0
    for k in range(RF_N):
        ra, rb = RF_R0 + k * RF_STEP, RF_R0 + (k + 1) * RF_STEP
        z = Z0 - (k + 1) * RF_RISE
        A, B = arc(ra), arc(rb)
        for i in range(len(A) - 1):
            face_n(p, [(*A[i], z), (*A[i + 1], z), (*B[i + 1], z), (*B[i], z)], Z, 1)
            out_n = Vector(((A[i][0] + A[i + 1][0]) / 2 - cc[0], (A[i][1] + A[i + 1][1]) / 2 - cc[1], 0)).normalized()
            face_n(p, [(*A[i], z), (*A[i + 1], z), (*A[i + 1], z_prev), (*A[i], z_prev)], out_n, 5)
        z_prev = z
    B = arc(RF_R0 + RF_N * RF_STEP)
    for i in range(len(B) - 1):
        out_n = Vector(((B[i][0] + B[i + 1][0]) / 2 - cc[0], (B[i][1] + B[i + 1][1]) / 2 - cc[1], 0)).normalized()
        face_n(p, [(*B[i], 0.0), (*B[i + 1], 0.0), (*B[i + 1], z_prev), (*B[i], z_prev)], out_n, 5)
    weld(p)
    p.finish(recalc=False)

    # the flat glass door wall under the canopy (photo: dark frames, two tiers of panes)
    x0, x1 = CX - RB_R, CX + RB_R
    y = CY_R - 0.15
    if INTERIOR:
        door_wall_open(T, C, fr, x0, x1, y, 1, zs, 4, 'r')
    else:
        d = MB('teach_door_glass_r', [T['glass']], C)
        face_n(d, [(x0, y, Z0), (x1, y, Z0), (x1, y, zs), (x0, y, zs)], Vector((0, 1, 0)), 0)
        d.finish(recalc=False)
        n = 8
        w = (x1 - x0) / n
        yo, yi = y - 0.02, y + 0.1
        for zz in (Z0, Z0 + 2.7, zs - 0.1):                     # rails (bottom, door head, top)
            fr.box(x0, yo, zz, x1, yi, zz + 0.1, 4)
        for i in range(n + 1):                                    # stiles
            fr.box(x0 + i * w - 0.06, yo, Z0, x0 + i * w + 0.06, yi, zs, 4)
        for i in range(n):                                        # pull handles at the meeting stiles
            xh = x0 + (i + 1) * w - 0.14 if i % 2 == 0 else x0 + i * w + 0.14
            fr.cyl((xh, y + 0.16, Z0 + 0.8), (xh, y + 0.16, Z0 + 1.9), 0.02, mat=2, seg=8)


def dome(T, C, walls, trim):
    """Observatory dome on a red brick drum, white flange (drone shots)."""
    c = (CX, DOME_Y)
    hc = zf(6)
    tube(walls, c, DRUM_R, hc, DRUM_TOP, 0, seg=96)
    tube(trim, c, FLANGE_R, DRUM_TOP, FLANGE_TOP, 0, seg=96)
    annulus(trim, c, DRUM_R, FLANGE_R, DRUM_TOP, 0, False, seg=96)
    annulus(trim, c, DOME_R, FLANGE_R, FLANGE_TOP, 0, True, seg=96)
    d = MB('teach_dome', [T['dome']], C)
    NS, NR = 32, 10
    ctr0 = Vector((CX, DOME_Y, FLANGE_TOP))

    def ring(j):
        e = math.pi / 2 * j / NR
        return [(CX + DOME_R * math.cos(e) * math.cos(2 * math.pi * i / NS),
                 DOME_Y + DOME_R * math.cos(e) * math.sin(2 * math.pi * i / NS),
                 FLANGE_TOP + DOME_R * math.sin(e)) for i in range(NS)]
    top = (CX, DOME_Y, FLANGE_TOP + DOME_R)
    for j in range(NR):
        q0, q1 = ring(j), ring(j + 1)
        for i in range(NS):
            k = (i + 1) % NS
            pts = [q0[i], q0[k], q1[k], q1[i]] if j < NR - 1 else [q0[i], q0[k], top]
            ctr = sum((Vector(p) for p in pts), Vector()) / len(pts)
            face_n(d, pts, ctr - ctr0, 0)
    ca, sa = math.cos(SHUTTER_AZ), math.sin(SHUTTER_AZ)
    pts = []
    for k in range(15):
        e = math.radians(-2 + 100 * k / 14)
        pts.append(Vector((CX + (DOME_R + 0.03) * math.cos(e) * ca, DOME_Y + (DOME_R + 0.03) * math.cos(e) * sa,
                           FLANGE_TOP + (DOME_R + 0.03) * math.sin(e))))
    for p, q in zip(pts, pts[1:]):
        d.bar(p, q, 1.1, 0.1, 0)
    weld(d)
    d.finish(recalc=False)


def east_entry(C, height):
    """The steps up to the small east door (owner photos 2026-12-20): from the south, up along the wall, to a
    landing in front of the door, which is in the end block's east face just south of the stair tower. The ground
    floor is well above the street (Z0, owner): ten risers (the photo shows a few more). The open side has a low wall of light grey block tiles stepping down with the flight, a red tile
    coping and a stainless railing; the building's base at the east end is the same grey tile (photos)
    (owner: no street lamp). Built after the terrain (absolute heights).
    GUESS: widths, the railing's pattern, how high the tiles go."""
    import plaza
    tile = plaza.detail_mat('tile_block')
    red = mat('teach_steps_red', (0.20, 0.085, 0.07), rough=0.55, var=0.25, var_scale=3, dark=0.85)
    cop = mat('teach_coping_red', (0.30, 0.085, 0.055), rough=0.5)
    steel = mat('teach_rail_steel', (0.72, 0.73, 0.74), rough=0.25, metal=1.0)
    mb = MB('teach_east_steps', [tile, red, cop, steel], C)
    x1 = 12.70                                     # the wall
    x0 = x1 - 1.55                                 # the open side of the landing and the flight
    y0, y1 = EST[3], EDOOR_Y[1] + 0.7              # landing: from the stair tower to past the door
    zs = height(x0 - 1.0, y1 + 2.5)                # the street at the foot
    n = max(2, round((Z0 - zs) / 0.15))
    rise, tread = (Z0 - zs) / n, 0.30
    ye = y1 + (n - 1) * tread                      # the foot
    zb = zs - 0.3
    mb.box(x0, y0, zb, x1, y1, Z0 - 0.02, 0)                                  # landing, clad
    mb.box(x0, y0, Z0 - 0.02, x1, y1, Z0, 1)                                  # its stone top
    for i in range(1, n):                                                     # the flight, down to the south
        mb.box(x0, y1 + (i - 1) * tread, zb, x1, y1 + i * tread, Z0 - i * rise, 1)
    # low wall along the open side, stepping down with the flight; red tile coping
    w0 = x0 - 0.24
    segs = [(y0, y1, Z0)] + [(y1 + (i - 1) * tread, y1 + i * tread, Z0 - i * rise) for i in range(1, n)]
    for a, b, walk in segs:
        top = walk + 0.55
        mb.box(w0, a, zb, x0, b, top, 0)
        mb.box(w0 - 0.02, a, top, x0 + 0.02, b, top + 0.04, 2)
    # stainless railing on the wall: over the landing (bars), then down the flight
    xr = (w0 + x0) / 2
    zr = 0.95
    pts = [(y0 + 0.08, Z0), (y1, Z0), (ye - 0.1, Z0 - (n - 1) * rise)]
    for y, z in pts:
        mb.cyl((xr, y, z + 0.59), (xr, y, z + zr), 0.022, mat=3, seg=10)
    for (ya, za), (yb, zb_) in zip(pts, pts[1:]):
        mb.cyl((xr, ya, za + zr), (xr, yb, zb_ + zr), 0.025, mat=3, seg=10)
        mb.cyl((xr, ya, za + 0.62), (xr, yb, zb_ + 0.62), 0.012, mat=3, seg=8)
    yb_ = y0 + 0.2
    while yb_ < y1 - 0.1:                                                     # bars over the landing (photo)
        mb.cyl((xr, yb_, Z0 + 0.59), (xr, yb_, Z0 + zr), 0.008, mat=3, seg=6)
        yb_ += 0.12
    for i in range(1, n - 1, 2):                                              # posts down the flight
        y = y1 + (i - 0.5) * tread
        z = Z0 - i * rise
        mb.cyl((xr, y, z + 0.59), (xr, y, z + zr - 0.03 * 0), 0.016, mat=3, seg=8)
    # the building's base at the east end: grey block tiles up to the ground floor's sill band (photos), not behind
    # the landing: [(a, b, outward normal)]
    tz = Z0 + 0.72
    faces = [((EST[0], EST[2]), (EST[0], EST[3]), (-1, 0)), ((EST[0], EST[3]), (x0, EST[3]), (0, 1)),
             ((x1, y1), (x1, 111.9), (-1, 0)), ((EST[0], EST[2]), (12.70, EST[2]), (0, -1))]
    for (ax, ay), (bx, by), (nx, ny) in faces:
        o = Vector((nx, ny, 0)) * 0.05
        za_, zb2 = height(ax + nx * 0.2, ay + ny * 0.2) - 0.1, height(bx + nx * 0.2, by + ny * 0.2) - 0.1
        V = [Vector((ax, ay, za_)) + o, Vector((bx, by, zb2)) + o, Vector((bx, by, tz)) + o, Vector((ax, ay, tz)) + o]
        if (V[1] - V[0]).cross(V[2] - V[0]).dot(Vector((nx, ny, 0))) < 0:
            V = [V[1], V[0], V[3], V[2]]
        f = mb.bm.faces.new([mb.bm.verts.new(v) for v in V])
        f.material_index = 0
        top = [Vector((ax, ay, tz)), Vector((bx, by, tz)), Vector((bx, by, tz)) + o, Vector((ax, ay, tz)) + o]
        if (top[1] - top[0]).cross(top[2] - top[0]).z < 0:
            top.reverse()
        f = mb.bm.faces.new([mb.bm.verts.new(v) for v in top])
        f.material_index = 0
    plaza.detail_uv(mb)
    mb.finish(recalc=False)


def badge(T, C, trim):
    """School badge on the east wall of the 5F wing (track photo), image from refs/school_logo."""
    x, yc, zc, rb = 12.70, 109.1, 16.6 + DZ, 1.3
    trim.cyl((x, yc, zc), (x - 0.03, yc, zc), rb + 0.09, mat=0, seg=48)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    ctr = bm.verts.new((x - 0.035, yc, zc))
    ring = []
    N = 64
    for i in range(N):
        ph = 2 * math.pi * i / N
        ring.append((bm.verts.new((x - 0.035, yc - rb * math.cos(ph), zc + rb * math.sin(ph))), ph))
    for i in range(N):
        (v0, p0), (v1, p1) = ring[i], ring[(i + 1) % N]
        f = bm.faces.new((ctr, v0, v1))
        if (Vector(v0.co) - ctr.co).cross(Vector(v1.co) - ctr.co).x > 0:   # must face -X (outward)
            f.normal_flip()
        for lp in f.loops:
            if lp.vert is ctr:
                lp[uv].uv = (0.5, 0.5)
            else:
                ph = p0 if lp.vert is v0 else p1
                lp[uv].uv = (0.5 + 0.5 * math.cos(ph), 0.5 + 0.5 * math.sin(ph))
    me = bpy.data.meshes.new('teach_badge')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(T['badge'])
    ob = bpy.data.objects.new('teach_badge', me)
    C.objects.link(ob)
