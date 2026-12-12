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

GUESSES (no photo yet): the west faces, the arcade running the whole front ground floor, the rear door
and porch details (mirrored from the front, no lettering), roof equipment, and the motto lettering:
华文行楷 stands in for the real 毛体 strokes until there is a close photo.

Frame: campus/Blender world, metres. Front = north = -Y. "East" faces are -X, "west" faces +X.
"""
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix
from cbuild import MB, mat, text_obj

# ------------------------------------------------------------------ dimensions
FH = 3.6                 # storey height
Z0 = 0.45                # ground-floor level (the building sits on a plinth, steps up to it)
CX, R = 49.12, 5.12      # glass bay (front): axis x and radius (plan semicircle)
REAR_DOOR = 4.2          # rear: flat glass door on the axis (owner), GUESS width
CY_F, CY_R = 91.7, 112.2 # front and rear bay axes (on the centre-block walls)
PAR = 1.1                # parapet height above the roof slab
T_PAR = 0.25             # parapet thickness
MOTTO = '勤慎诚勇'
MOTTO_FONT = 'C:/Windows/Fonts/STXINGKA.TTF'   # 华文行楷: closest installed face to the 毛体 original
BADGE_IMG = 'refs/school_logo/badge_raw.jpg'

# glass bays
GLASS_TOP = 20.85        # glass curtain from the porch band up to here, then a white band to the parapet
# dome on the centre block roof (drone shots: 4.5 m behind the front wall)
DOME_Y = 96.5
DRUM_R, DRUM_TOP = 4.75, 24.3     # red brick drum
FLANGE_R, FLANGE_TOP = 5.3, 24.75 # white flange
DOME_R = 4.6
SHUTTER_AZ = math.radians(-45)    # observatory slit (drone shots: toward the front-west)

# entrance porch: a curved white band (the motto) on columns, concentric with the bay
PORCH_R = 7.7
PORCH_Z = (3.95, 5.55)   # soffit, top of the band
FAN_R0, FAN_STEP, FAN_N, FAN_RISE = 8.1, 0.75, 5, Z0 / 5   # fan of shallow steps down to the plaza
# 和平门路 passes under the 4F wing (owner: the road goes through, the building above spans it like a
# corridor). x range = the road north and south of it; clear height GUESS (no photo of the passage).
PASSAGE = (88.5, 99.0)   # owner: wider again (10.5 m)
PASS_H = Z0 + 2 * FH - 0.3  # owner: ground and first floor both open: soffit 7.35 m, just under the 2F band


def zf(k):
    """Floor level of storey k (0 = ground floor)."""
    return Z0 + k * FH


# id, x0, x1, y0, y1, floors, tag.  Tags pick the façade pattern (see style_holes).
BOXES = [
    # old_teach6, symmetric about x = CX
    ('tower_e', 15.05, 22.70, 86.6, 104.0, 6, 'tower'),
    ('tower_w', 75.54, 83.19, 86.6, 111.9, 6, 'tower'),
    ('mid_e', 22.70, 40.10, 92.0, 111.9, 5, 'mid'),          # 5F wings: arcade in front, arches behind
    ('mid_w', 58.14, 75.54, 92.0, 111.9, 5, 'mid'),
    ('core', 40.10, 58.14, 91.7, 112.2, 6, 'core'),          # square centre block, glass bays front+back
    ('end_e', 12.70, 15.05, 96.3, 104.0, 6, 'end'),
    ('estair', 10.80, 12.70, 96.4, 100.5, 6, 'estair'),
    ('wing_e', 12.70, 22.70, 104.0, 111.9, 5, 'wing'),       # plan "5F"; the badge wall
    ('end_w', 83.19, 85.50, 96.3, 111.9, 6, 'end'),
    # old_teach4 (教学楼 4F)
    ('o4', 85.50, 112.70, 95.1, 114.7, 4, 'o4'),
    ('o4_end', 112.70, 121.70, 86.6, 114.7, 4, 'o4end'),
]
ROOF_MAT = {'mid': 4, 'core': 4, 'o4': 5, 'o4end': 5}     # walls MB indices: 1 concrete, 4 tiles, 5 teal
DOTS = {'tower', 'core', 'mid', 'end', 'estair', 'wing'}  # row of small white squares under the coping
RAILING = {'mid', 'core'}                                 # steel railing on top of the parapet (photos)
DOWNPIPES = [(31.35, 91.88, 0.0, 19.4), (66.89, 91.88, 0.0, 19.4),   # mid-front (aerial photo)
             (10.68, 100.2, 0.0, 23.0), (14.93, 93.0, 0.0, 23.0),    # east end (track photo)
             (25.6, 112.02, 0.0, 19.4), (31.35, 112.02, 0.0, 19.4), (37.2, 112.02, 0.0, 19.4),
             (61.0, 112.02, 0.0, 19.4), (66.89, 112.02, 0.0, 19.4), (72.7, 112.02, 0.0, 19.4)]
ROOF_BOXES = [   # small rooftop structures: x0, x1, y0, y1, z0, z1 (photos: white vent stacks, units)
    (13.3, 14.4, 97.6, 98.7, 22.05, 24.1), (11.4, 12.4, 101.3, 102.3, 22.05, 23.7),
    (16.5, 18.0, 88.5, 89.6, 22.05, 23.0), (19.5, 21.3, 99.5, 100.6, 22.05, 22.9),
    (77.5, 79.0, 88.5, 89.6, 22.05, 23.0), (80.0, 81.8, 105.0, 106.2, 22.05, 22.9),
]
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
    elif t == 'core' and s == 'S':                # owner (2026-12-06): the rear is flat, no glass bay: a flat
        # glass door on the axis (in line with the front door), steps down; windows above, landing windows
        out.append(hole(a_x(s, CX + REAR_DOOR / 2), a_x(s, CX - REAR_DOOR / 2), Z0, Z0 + 3.0, d=0.25, kind='door',
                        sill=False))
        for k in range(1, nf):
            out += row([a_x(s, CX + dx) for dx in (-2.4, 0.0, 2.4)], 1.8, zf(k) + 0.85, zf(k) + 2.8)
        for sg in (-1, 1):
            c = a_x(s, CX + sg * (R + 1.95))
            for k in range(nf):
                out += row([c], 1.7, zf(k) + 0.7, zf(k) + 1.6, transom=False)
                out += row([c], 1.7, zf(k) + 2.3, zf(k) + 3.2, transom=False)
        ac_units(extra, [a_x(s, CX + dx) for dx in (-2.4, 2.4)], range(1, nf), 0.5, 0.15, 0.5)
    elif t == 'core' and s in 'NS':               # glass bay in the middle, landing windows either side
        d0, d1 = sorted((a_x(s, CX - R), a_x(s, CX + R)))
        out.append(hole(d0, d1, Z0, PORCH_Z[0], d=0.15, kind='door', sill=False))
        for sg in (-1, 1):
            c = a_x(s, CX + sg * (R + 1.95))
            for k in range(nf):
                out += row([c], 1.7, zf(k) + 0.7, zf(k) + 1.6, transom=False)
                out += row([c], 1.7, zf(k) + 2.3, zf(k) + 3.2, transom=False)
    elif t == 'core' and s in 'EW' and z0 > 0.1:  # 6th storey above the wing roofs
        for k in fl:
            out += row([a_y(s, y) for y in (106.3, 109.3)], 1.5, zf(k) + 0.9, zf(k) + 2.75)
        if s == 'E':                              # painted satellite + stars (rear photo)
            extra.append(('mural', a_y(s, 102.5)))
    elif t == 'end' and s == 'E' and W > 3.0:     # recessed balconies + a slit window column (track photo)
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


def window(fr, gl, F, h):
    """Glass at the back of the reveal, white aluminium frame with mullions/transom, stone sill."""
    a0, a1, z0, z1, d = h['a0'], h['a1'], h['z0'], h['z1'], h['d']
    face_n(gl, [F.P(a0, z0, d), F.P(a1, z0, d), F.P(a1, z1, d), F.P(a0, z1, d)], F.n, 0)
    w, e0, e1 = 0.06, d - 0.07, d - 0.005
    box(fr, F.P(a0, z0, e0), F.P(a1, z0 + w, e1))
    box(fr, F.P(a0, z1 - w, e0), F.P(a1, z1, e1))
    box(fr, F.P(a0, z0 + w, e0), F.P(a0 + w, z1 - w, e1))
    box(fr, F.P(a1 - w, z0 + w, e0), F.P(a1, z1 - w, e1))
    for i in range(1, h['ndiv']):
        m = a0 + (a1 - a0) * i / h['ndiv']
        box(fr, F.P(m - 0.025, z0 + w, e0), F.P(m + 0.025, z1 - w, e1))
    if h['transom'] and z1 - z0 > 1.6:
        box(fr, F.P(a0 + w, z1 - 0.6, e0 + 0.01), F.P(a1 - w, z1 - 0.55, e1))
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
    Tp, L, zc = 0.5, 2.6, 3.95
    surface(walls, F, la0, la1, Z0, zc, [dict(h, z1=h['z1']) for h in arches], 0, d=Tp, nrm=-F.n)
    face_n(walls, [F.P(la0, zc, Tp), F.P(la1, zc, Tp), F.P(la1, zc, L), F.P(la0, zc, L)], -Z, 2)
    face_n(walls, [F.P(la0, Z0, Tp), F.P(la1, Z0, Tp), F.P(la1, Z0, L), F.P(la0, Z0, L)], Z, 3)
    for a, nrm in ((la0, F.u), (la1, -F.u)):
        face_n(walls, [F.P(a, Z0, Tp), F.P(a, zc, Tp), F.P(a, zc, L), F.P(a, Z0, L)], nrm, 2)
    zg = 3.3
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
    zc = 20.3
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


def build(M, C):
    T = materials(M)
    rng.seed(7)
    B = [dict(id=i, x0=x0, x1=x1, y0=y0, y1=y1, floors=nf, tag=tag, h=zf(nf))
         for i, x0, x1, y0, y1, nf, tag in BOXES]
    walls = MB('teach_walls', [T['brick'], T['roof'], T['plaster'], T['granite'], T['tile'], T['teal']], C)
    trim = MB('teach_trim', [T['trim'], T['plinth'], T['band']], C)
    fr = MB('teach_frames', [T['frame'], T['trim'], T['steel'], T['mullion']], C)
    gl = MB('teach_glass', [T['glass']], C)
    det = MB('teach_details', [T['ac'], T['acdark'], T['star'], T['trim']], C)
    for b in B:
        h = b['h']
        ex = {s: exposure(B, b, s) for s in 'NSEW'}
        face_n(walls, [(b['x0'], b['y0'], h), (b['x1'], b['y0'], h), (b['x1'], b['y1'], h), (b['x0'], b['y1'], h)],
               Z, ROOF_MAT.get(b['tag'], 1))
        if b['tag'] == 'mid':                        # grey strip down the middle of the tiled roof
            face_n(walls, [(b['x0'], 99.5, h + 0.01), (b['x1'], 99.5, h + 0.01), (b['x1'], 103.0, h + 0.01),
                           (b['x0'], 103.0, h + 0.01)], Z, 1)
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
    bay(T, C, walls, trim, fr, CY_F, True)
    rear_door(T, C, fr)
    dome(T, C, walls, trim)
    badge(T, C, trim)
    for mb in (walls, trim, det):
        weld(mb)
    for mb in (walls, trim, fr, gl, det):
        mb.finish(recalc=False)


def bay(T, C, walls, trim, fr, cy, front):
    """Half-cylinder glass bay on the centre block, with the open porch, the flat glass door wall and
    the fan of steps. The front one carries the motto; the rear one (GUESS: mirrored) has none."""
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
    d = MB(f'teach_door_glass_{sfx}', [T['glass']], C)
    face_n(d, [(x0, y, Z0), (x1, y, Z0), (x1, y, zs), (x0, y, zs)], Vector((0, out, 0)), 0)
    d.finish(recalc=False)
    N = 8
    w = (x1 - x0) / N
    yo, yi = sorted((y + out * 0.1, y - out * 0.02))
    for zz in (Z0, Z0 + 2.7, zs - 0.1):                     # rails (bottom, door head, top)
        fr.box(x0, yo, zz, x1, yi, zz + 0.1, 2)
    for i in range(N + 1):                                    # stiles
        fr.box(x0 + i * w - 0.06, yo, Z0, x0 + i * w + 0.06, yi, zs, 2)
    for i in range(N):                                        # pull handles at the meeting stiles
        xh = x0 + (i + 1) * w - 0.14 if i % 2 == 0 else x0 + i * w + 0.14
        fr.cyl((xh, y + out * 0.16, Z0 + 0.8), (xh, y + out * 0.16, Z0 + 1.9), 0.02, mat=2, seg=8)
    if front:                                                 # 勤慎诚勇, left to right from the plaza
        step = 1.75 / PORCH_R
        for i, ch in enumerate(MOTTO):
            a = math.radians(270) + (i - (len(MOTTO) - 1) / 2) * step
            text_obj(f'teach_motto_{i}', ch, MOTTO_FONT, 1.3,
                     (CX + PORCH_R * math.cos(a), cy + PORCH_R * math.sin(a), (zs + zt) / 2 - 0.05),
                     (math.pi / 2, 0, a - math.radians(270)), T['gold'], C, extrude=0.025)


def rear_door(T, C, fr):
    """Flat glass door on the rear axis (owner: where the front door looks through), a landing and a flight
    of steps down to the ground. GUESSES: width, leaves, the number of steps."""
    y = CY_R - 0.25                              # glass at the back of the reveal
    x0, x1 = CX - REAR_DOOR / 2, CX + REAR_DOOR / 2
    z1 = Z0 + 3.0
    d = MB('teach_door_glass_r', [T['glass']], C)
    face_n(d, [(x0, y, Z0), (x1, y, Z0), (x1, y, z1), (x0, y, z1)], Vector((0, 1, 0)), 0)
    d.finish(recalc=False)
    N = 4
    w = (x1 - x0) / N
    for zz in (Z0, Z0 + 2.4, z1 - 0.1):
        fr.box(x0, y - 0.02, zz, x1, y + 0.1, zz + 0.1, 2)
    for i in range(N + 1):
        fr.box(x0 + i * w - 0.06, y - 0.02, Z0, x0 + i * w + 0.06, y + 0.1, z1, 2)
    for i in (1, 3):
        xh = x0 + i * w + (-0.14 if i == 1 else 0.14)
        fr.cyl((xh, y + 0.16, Z0 + 0.8), (xh, y + 0.16, Z0 + 1.9), 0.02, mat=2, seg=8)
    p = MB('teach_porch_r', [T['granite']], C)
    W = REAR_DOOR / 2 + 1.6
    p.box(CX - W, CY_R, 0.0, CX + W, CY_R + 1.6, Z0, 0)                   # landing
    n = 3
    for k in range(n):                                                    # steps down to the ground
        p.box(CX - W - 0.3 * (k + 1), CY_R + 1.6 + 0.35 * k, 0.0, CX + W + 0.3 * (k + 1), CY_R + 1.6 + 0.35 * (k + 1),
              Z0 * (n - k - 1) / n + 0.001, 0)
    p.finish()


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


def badge(T, C, trim):
    """School badge on the east wall of the 5F wing (track photo), image from refs/school_logo."""
    x, yc, zc, rb = 12.70, 109.1, 16.6, 1.3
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
