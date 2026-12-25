"""The inside of the 2号 and 1号学生公寓 (owner 2026-12-23: 把宿舍做出来，真实一点).

Ground truth: refs/dorm/story_corridor.jpg (the corridor), refs/dorm/vlog_sheet_*.jpg (a room), the storeys and window
columns measured on refs/dorm/story_dorm2_front.jpg (dorm_plan.py).

About 310 rooms would be far too much to model, bake and download one by one, and they are alike anyway. So every part
is modelled and baked ONCE, where it stands on a middle floor, and the web copies it to every other place (bake.json 'dorm':
modules with their boxes, places with their offsets; world.ts loadDorm):
  c2 / g2     the 2号's corridor: upper floors / ground floor with the entrance hall; x2s / x2w its east end, blind / with window
  c1 / g1     the 1号's: upper floors with the water room / ground floor with the hall behind the small door
  rs rn rb    a room towards 五城路, towards 十里店南街, in the projecting part (deeper)
  ws wn       a washroom, south and north
  s2g s2 s2t  the 2号's stair: ground floor, middle floors, top; s1g s1 s1t the 1号's
A module ends in the middle of the wall between it and the next (door frames are two halves), so any two fit together.

Frames: '2', '1' = dorm_plan's (s east along the front, t into the building); '2N', '1N' = the same turned half round, in
which the north rooms are built by the very same code as the south ones.

GUESSES: which bays hold stairs and washrooms and everything inside them (cubicles and counters as in the 教学楼), the
entrance halls, the water room, bedding and things on the shelves, the door into the ground floor of the 1号. No room
numbers (none can be read in the photos).
"""
import json
import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector
from cbuild import MB, mat
import plaza
import sports
import teach_in as TI
from teach_in import Kit, wall_face, hbox, rect_h, area_light, pic
from teach_old import face_n
import dorm_plan as DP
from dorm_plan import WO, PT, RD, RW, CW, TS1, TC0, TC1, D, MS, MN, WIN, WIN_B

Z = Vector((0, 0, 1))
CZ = 2.55                    # the corridor's ceiling, over the floor
RZ = 2.86                    # rooms
DOOR = (1.0, 2.10)           # doorways: width, height
STONE = 1.25                 # wainscot
TC = (TC0 + TC1) / 2
H = RW / 2
PRE = 'dorm_in'
XM = ['bed', 'blue', 'blue2', 'board', 'slat', 'mattress', 'curtain', 'pvc', 'ochre', 'iron', 'door', 'dframe', 'shaft', 'plaster',
      'alu', 'brass', 'quilt0', 'quilt1', 'quilt2', 'pillow', 'black', 'red', 'lamp', 'grey', 'inox', 'sill', 'glass', 'granite',
      'book0', 'book1', 'book2', 'book3', 'navy', 'bin', 'cloth_w', 'cloth_n', 'cloth_r', 'steel', 'pink', 'shoe']
rng = random.Random(23)


def _materials(M):
    T = TI.materials(M)
    m = lambda n, c, r=0.5, **k: mat(f'dorm_{n}', c, rough=r, **k)
    X = dict(bed=m('bed_white', (0.66, 0.66, 0.60), 0.35), blue=m('panel_blue', (0.045, 0.22, 0.62), 0.4),
             blue2=m('drawer_blue', (0.025, 0.085, 0.52), 0.4), board=m('board_grey', (0.40, 0.375, 0.34), 0.6),
             slat=m('slat_wood', (0.48, 0.33, 0.18), 0.7, var=0.3, var_scale=9), mattress=m('mattress', (0.72, 0.66, 0.50), 0.9),
             curtain=m('curtain_blue', (0.022, 0.075, 0.27), 0.95), pvc=m('pvc_white', (0.74, 0.75, 0.76), 0.35),
             ochre=m('skirt_ochre', (0.47, 0.28, 0.115), 0.5, var=0.5, var_scale=7, dark=0.7), iron=m('radiator_iron', (0.20, 0.195, 0.18), 0.6),
             door=m('door_bluegrey', (0.33, 0.40, 0.445), 0.4), dframe=m('door_frame', (0.27, 0.33, 0.37), 0.4),
             shaft=m('shaft_beige', (0.56, 0.42, 0.32), 0.5), plaster=T['white'], alu=m('alu', (0.55, 0.56, 0.57), 0.3, metal=0.8),
             brass=m('brass', (0.60, 0.50, 0.28), 0.35, metal=0.6),
             quilt0=m('quilt_white', (0.68, 0.70, 0.72), 0.95), quilt1=m('quilt_blue', (0.22, 0.34, 0.52), 0.95),
             quilt2=m('quilt_grey', (0.42, 0.43, 0.46), 0.95), pillow=m('pillow', (0.70, 0.69, 0.65), 0.95),
             black=m('black', (0.018, 0.018, 0.02), 0.45), red=m('red', (0.52, 0.03, 0.025), 0.45),
             lamp=m('lamp', (0.95, 0.97, 1.0), emit=4.0), grey=m('grey', (0.45, 0.46, 0.47), 0.5), inox=T['inox'],
             sill=m('sill_stone', (0.42, 0.41, 0.38), 0.4, var=0.3, var_scale=14), glass=m('door_pane', (0.055, 0.07, 0.08), 0.1, spec=0.8),
             granite=m('border_black', (0.022, 0.022, 0.025), 0.2),
             book0=T['book'][0], book1=T['book'][4], book2=T['book'][5], book3=T['book'][6],
             navy=m('navy', (0.02, 0.03, 0.09), 0.8), bin=m('bin', (0.60, 0.60, 0.58), 0.5),
             cloth_w=m('cloth_white', (0.62, 0.63, 0.65), 0.95), cloth_n=m('cloth_navy', (0.018, 0.028, 0.085), 0.95),
             cloth_r=m('cloth_red', (0.40, 0.045, 0.05), 0.95), steel=m('flask', (0.05, 0.16, 0.30), 0.3),
             pink=m('basin', (0.62, 0.30, 0.34), 0.4), shoe=m('shoe', (0.50, 0.50, 0.50), 0.8))
    plaza.TEX_SIZE['dorm_stone'] = 1.25
    plaza.TEX_SIZE['dorm_rfloor'] = 2.4
    plaza.TEX_SIZE['dorm_plaster'] = 2.4
    D_ = {'dorm_plaster': plaza.detail_mat('dorm_plaster', 0.85), 'dorm_stone': plaza.detail_mat('dorm_stone', 0.7), 'dorm_rfloor': plaza.detail_mat('dorm_rfloor', 0.3)}
    return T, X, D_


class DKit(Kit):
    """teach_in's kit for one frame, with the dormitory's own materials (x: vertex-baked furniture and fittings)."""

    def __init__(self, T, X, D_, C, frame):
        super().__init__(T, C, PRE)
        self.frame = frame
        self.X = X
        for k, m in D_.items():
            self.det[k] = MB(f'{PRE}_{k}', [m], C)
        self.x = MB(f'{PRE}_furniture_x', [X[k] for k in XM], C)
        self.trim = MB(f'{PRE}_trim', [X[k] for k in XM], C)          # bigger smooth faces: into the atlas, not per vertex
        self.old = set(C.objects)
        self.seats = []

    def done(self, B):
        """Finish the meshes and move everything built here from the frame into the world."""
        self.finish()
        for mb in (self.x, self.trim):
            mb.finish(recalc=False)
        bpy.context.view_layer.update()
        for o in self.C.objects:
            if o not in self.old:
                o.matrix_world = B @ o.matrix_world
        bpy.context.view_layer.update()


def xi(k):
    return XM.index(k)


def matrix(fr):
    (ex, ey), (nx, ny) = fr.e, fr.n
    return Matrix(((ex, nx, 0, fr.o[0]), (ey, ny, 0, fr.o[1]), (0, 0, 1, 0), (0, 0, 0, 1)))


def turned(fr):
    """The frame turned half round about the building's middle."""
    q = DP.Frame(fr.P(fr.L, D), fr.P(0, D))
    return q


def uvquad(K, tex, P, uv):
    """A horizontal or vertical quad with its own UVs (tiles laid from the corridor's middle line)."""
    mb = K.pic(tex)
    if len({round(p[2], 4) for p in P}) == 1 and (Vector(P[1]) - Vector(P[0])).cross(Vector(P[2]) - Vector(P[0])).z * uvquad.up < 0:
        P, uv = P[::-1], uv[::-1]
    sports.quad_uv(mb, [Vector(p) for p in P], uv)


uvquad.up = 1


def tiled(K, tex, s0, t0, s1, t1, z, size, s_o, t_o, up=True):
    uvquad.up = 1 if up else -1
    P = [(s0, t0, z), (s1, t0, z), (s1, t1, z), (s0, t1, z)]
    uvquad(K, tex, P, [((p[0] - s_o) / size, (p[1] - t_o) / size) for p in P])


def oval(mb, P, n, a, z, ra, rz, out, m, N=20):
    """Raised oval (a stadium) on a panel: P(a, z, d) -> point, n the panel's normal."""
    pts = []
    r = min(ra, rz)
    for i in range(N):
        q = 2 * math.pi * (i + 0.5) / N
        c, s = math.cos(q), math.sin(q)
        pts.append((a + c * r + math.copysign(ra - r, c), z + s * r + math.copysign(rz - r, s)))
    face = [P(x, y, out) for x, y in pts]
    face_n(mb, face, n, m)
    mid = P(a, z, 0.0)
    for (x, y), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        q = [P(x, y, 0.0), P(x2, y2, 0.0), P(x2, y2, out), P(x, y, out)]
        face_n(mb, q, (Vector(q[0]) + Vector(q[1])) / 2 - Vector(mid), m)


# ------------------------------------------------------------------ doorways
def doorway(K, c, z, side, w=DOOR[0], h=DOOR[1], frame=True, floor=None):
    """One half of a doorway in the partition TS1..TC0: side 's' the room's half, 'c' the corridor's. frame: the steel
    door frame; without: plastered reveals."""
    t0, t1 = (TS1, MS) if side == 's' else (MS, TC0)
    p0, p1 = (TS1 - 0.015, MS) if side == 's' else (MS, TC0 + 0.015)
    mb = K.trim
    if frame:
        f = 0.055
        for a, b, y0, y1 in ((c - w / 2, c - w / 2 + f, 0.0, h), (c + w / 2 - f, c + w / 2, 0.0, h), (c - w / 2 + f, c + w / 2 - f, h - f, h)):
            _open_box(mb, a, p0, z + y0, b, p1, z + y1, xi('dframe'), skip_t=MS)
        hbox(mb, c - w / 2 + f, t0, z - 0.02, c + w / 2 - f, t1, z + 0.004, xi('grey'))
    else:
        for a, n in ((c - w / 2, Vector((1, 0, 0))), (c + w / 2, Vector((-1, 0, 0)))):
            face_n(mb, [(a, t0, z), (a, t1, z), (a, t1, z + h), (a, t0, z + h)], n, xi('plaster'))
        face_n(mb, [(c - w / 2, t0, z + h), (c + w / 2, t0, z + h), (c + w / 2, t1, z + h), (c - w / 2, t1, z + h)], -Z, xi('plaster'))
        face_n(mb, [(c - w / 2, t0, z), (c + w / 2, t0, z), (c + w / 2, t1, z), (c - w / 2, t1, z)], Z, xi('granite'))


def _open_box(mb, x0, y0, z0, x1, y1, z1, m, skip_t=None):
    """A box without the face in the plane t = skip_t (the seam between two modules)."""
    for y, n in ((y0, -1), (y1, 1)):
        if skip_t is None or abs(y - skip_t) > 1e-6:
            face_n(mb, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], Vector((0, n, 0)), m)
    for x, n in ((x0, -1), (x1, 1)):
        face_n(mb, [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], Vector((n, 0, 0)), m)
    for zz, n in ((z0, -1), (z1, 1)):
        face_n(mb, [(x0, y0, zz), (x1, y0, zz), (x1, y1, zz), (x0, y1, zz)], Vector((0, 0, n)), m)


def room_door(K, name, c, z):
    """The steel door leaf (vlog sheet 2: grey-blue, bevelled mouldings, a small pane at eye height): opens into the room."""
    mb = MB(name, [K.X[k] for k in XM], K.C)
    w = DOOR[0] - 0.11 - 0.006
    h = DOOR[1] - 0.055 - 0.012
    s1 = c + w / 2                                              # the hinge
    tm = TS1 + 0.072                                            # just in front of the frame's stop (_doorway_c)

    def bx(a0, a1, y0, y1, e0, e1, m):
        hbox(mb, s1 - a0, tm + e0, z + y0, s1 - a1, tm + e1, z + y1, xi(m))
    bx(0, w, 0.008, h, -0.022, 0.022, 'door')
    for e0, e1 in ((-0.031, -0.022), (0.022, 0.031)):
        a0, a1 = 0.13, w - 0.13
        for y0, y1 in ((0.16, 0.92), (1.06, h - 0.13)):          # two moulded panels: a frame, a raised field
            for q in ((a0, a1, y0, y0 + 0.028), (a0, a1, y1 - 0.028, y1), (a0, a0 + 0.028, y0 + 0.028, y1 - 0.028),
                      (a1 - 0.028, a1, y0 + 0.028, y1 - 0.028)):
                bx(*q, e0, e1, 'door')
        m = (a0 + a1) / 2
        g = (e0 - 0.004, e1 + 0.002) if e0 < 0 else (e0 - 0.002, e1 + 0.004)
        for q in ((m - 0.13, m + 0.13, 1.40, 1.43), (m - 0.13, m + 0.13, 1.72, 1.75), (m - 0.13, m - 0.10, 1.43, 1.72), (m + 0.10, m + 0.13, 1.43, 1.72)):
            bx(*q, *g, 'dframe')
        bx(m - 0.10, m + 0.10, 1.43, 1.72, e0 + 0.004 if e0 < 0 else e0, e1 if e0 < 0 else e1 - 0.004, 'glass')
        o = e0 - 0.006 if e0 < 0 else e1
        bx(w - 0.105, w - 0.055, 0.96, 1.16, min(o, e0), max(o + 0.006, e1), 'inox')                              # lock plate, lever
        q = -1 if e0 < 0 else 1
        bx(w - 0.088, w - 0.072, 1.06, 1.076, min(q * 0.03, q * 0.07), max(q * 0.03, q * 0.07), 'inox')
        bx(w - 0.20, w - 0.072, 1.06, 1.076, min(q * 0.06, q * 0.072), max(q * 0.06, q * 0.072), 'inox')
    ob = mb.finish(recalc=False)
    hp = Vector((s1, tm - 0.022, z))
    ob.data.transform(Matrix.Translation(-hp))
    ob.location = hp
    ob['door_swing'] = 88.0


# ------------------------------------------------------------------ corridor
def corridor(K, S, k, s0, s1, south, north, ends=(None, None), hall=None):
    """south / north: [(centre, width, height, kind)] openings: 'd' door frame, 'o' plastered opening, 'x' shaft doors."""
    z = S['z'][k]
    zc = z + CZ
    xs = lambda L_: [(c - w / 2, c + w / 2, z, z + h) for c, w, h, _ in L_]
    B = [(0.0, STONE, 'dorm_stone'), (STONE, 99, 'dorm_plaster')]
    for t, sd, op in ((TC0, 1, south), (TC1, -1, north)):
        wall_face(K, 'x', t, sd, s0, s1, z, zc + 0.02, xs(op), B, z)
    # floor: light polished tiles, two across, between black borders (story_corridor)
    e = 0.20
    tiled(K, 'dorm_floor', s0, TC0 + e, s1, TC1 - e, z, 1.7, 0.0, TC)
    for a, b in ((TC0, TC0 + e), (TC1 - e, TC1)):
        rect_h(K.trim, s0, a, s1, b, z, True, xi('granite'))
    tiled(K, 'tin_ceil', s0, TC0, s1, TC1, zc, 2.4, 0.0, TC - 0.3, up=False)
    for t, d in ((TC0, 1), (TC1, -1)):                                          # the ceiling's edge angle
        hbox(K.x, s0, t, zc - 0.012, s1, t + d * 0.02, zc, xi('pvc'))
    # square panels, sprinklers, a camera
    n = int((s1 - s0) // 3.0)
    for i in range(n):
        s = round(((s0 + s1) / 2 + (i - (n - 1) / 2) * 3.0) / 0.6) * 0.6 + 0.3
        hbox(K.x, s - 0.29, TC - 0.29, zc - 0.012, s + 0.29, TC + 0.29, zc - 0.002, xi('lamp'))
        for q in ((s - 0.30, s + 0.30, -0.30, -0.285), (s - 0.30, s + 0.30, 0.285, 0.30), (s - 0.30, s - 0.285, -0.285, 0.285), (s + 0.285, s + 0.30, -0.285, 0.285)):
            hbox(K.x, q[0], TC + q[2], zc - 0.016, q[1], TC + q[3], zc, xi('pvc'))
        area_light(K.C, PRE, (s, TC, zc - 0.03), 0.56, 0.56, 13.0)
        if i % 2 == 0:
            K.x.cyl((s + 1.5, TC, zc), (s + 1.5, TC, zc - 0.05), 0.012, mat=xi('inox'), seg=8)
            K.x.cyl((s + 1.5, TC, zc - 0.004), (s + 1.5, TC, zc), 0.035, mat=xi('pvc'), seg=14)
            K.x.cyl((s + 1.5, TC, zc - 0.055), (s + 1.5, TC, zc - 0.05), 0.02, mat=xi('red'), seg=10)
    for op, t, sd in ((south, TC0, 1), (north, TC1, -1)):
        for c, w, h, kind in op:
            if kind == 'x':
                _shaft(K, c, w, h, z, t, sd)
                continue
            _doorway_c(K, c, w, h, z, t, sd, kind == 'd')
            if kind == 'o':
                for a, d in ((c - w / 2, -1), (c + w / 2, 1)):                      # light edge strips (story_corridor)
                    _edge(K, a, d, t, sd, z)
        _wall_things(K, op, t, sd, z, s0, s1)
    # ends: the window over the wainscot, or a blind wall
    for s, sd, kind in ((s0, 1, ends[0]), (s1, -1, ends[1])):
        if kind:
            _corridor_end(K, s, sd, z, kind)


def _corridor_end(K, s, sd, z, kind):
    zc = z + CZ
    hs = [(TC - 0.75, TC + 0.75, z + 0.9, z + 2.35)] if kind == 'win' else []
    wall_face(K, 'y', s, sd, TC0, TC1, z, zc + 0.02, hs, [(0.0, STONE, 'dorm_stone'), (STONE, 99, 'dorm_plaster')], z)
    if hs:
        t0, t1, z0, z1 = hs[0]
        o = s - sd * 0.12                                        # reveals out to the glass, a white window
        for a, n in ((t0, 1), (t1, -1)):
            face_n(K.trim, [(s, a, z0), (o, a, z0), (o, a, z1), (s, a, z1)], Vector((0, n, 0)), xi('plaster'))
        face_n(K.trim, [(s, t0, z1), (o, t0, z1), (o, t1, z1), (s, t1, z1)], -Z, xi('plaster'))
        hbox(K.x, s + sd * 0.03, t0 - 0.03, z0 - 0.03, o, t1 + 0.03, z0 + 0.002, xi('sill'))
        _pvc(K, lambda a, zz, d: (o - sd * d, a, zz), t0, t1, z0, z1)
    else:
        for t in (TC,):                                          # a hydrant cabinet's place: a framed print
            _print(K, 'y', s, sd, t, z, 1)


def _pvc(K, P, a0, a1, z0, z1):
    """White window: a transom light over a wide and a narrow sash (vlog sheet 3). P(a, z, d): d = into the wall."""
    def bar(p0, p1, y0, y1, d0=0.0, d1=0.055):
        a, b = P(p0, y0, d0), P(p1, y1, d1)
        hbox(K.x, *a, *b, xi('pvc'))
    f = 0.05
    zt = z1 - (z1 - z0) * 0.36
    am = a0 + (a1 - a0) * 0.62
    for q in ((a0, a0 + f, z0, z1), (a1 - f, a1, z0, z1), (a0 + f, a1 - f, z0, z0 + f), (a0 + f, a1 - f, z1 - f, z1), (a0 + f, a1 - f, zt - 0.03, zt + 0.03),
              (am - 0.03, am + 0.03, z0 + f, zt - 0.03)):
        bar(*q)
    for b0, b1 in ((a0 + f, am - 0.03), (am + 0.03, a1 - f)):     # sash frames, a little proud
        y0, y1 = z0 + f, zt - 0.03
        for q in ((b0, b0 + 0.045, y0, y1), (b1 - 0.045, b1, y0, y1), (b0 + 0.045, b1 - 0.045, y0, y0 + 0.045), (b0 + 0.045, b1 - 0.045, y1 - 0.045, y1)):
            bar(*q, -0.012, 0.03)
    bar(am - 0.06, am - 0.045, (z0 + zt) / 2 - 0.06, (z0 + zt) / 2 + 0.06, -0.04, -0.012)


def _doorway_c(K, c, w, h, z, t, sd, frame):
    """The corridor's half of a doorway on the wall t (sd: the way the wall faces)."""
    m = t - sd * PT / 2                                          # the seam
    mb = K.trim
    a, b = min(m, t + sd * (0.015 if frame else 0)), max(m, t + sd * (0.015 if frame else 0))
    if frame:
        f = 0.055
        for p, q, y0, y1 in ((c - w / 2, c - w / 2 + f, 0.0, h), (c + w / 2 - f, c + w / 2, 0.0, h), (c - w / 2 + f, c + w / 2 - f, h - f, h)):
            _open_box(mb, p, a, z + y0, q, b, z + y1, xi('dframe'), skip_t=m)
        hbox(mb, c - w / 2 + f, min(m, t), z - 0.02, c + w / 2 - f, max(m, t), z + 0.004, xi('grey'))
        # the stop the leaf shuts against (on this side of the seam: a shut room is not drawn, no gap may show it)
        i0, i1, e = c - w / 2 + f, c + w / 2 - f, 0.022
        for p, q, y0, y1 in ((i0, i0 + e, 0.004, h - f), (i1 - e, i1, 0.004, h - f), (i0 + e, i1 - e, h - f - e, h - f)):
            hbox(mb, p, m + sd * 0.0005, z + y0, q, m + sd * 0.03, z + y1, xi('dframe'))
        return
    for p, n in ((c - w / 2, 1), (c + w / 2, -1)):
        face_n(mb, [(p, a, z), (p, b, z), (p, b, z + h), (p, a, z + h)], Vector((n, 0, 0)), xi('plaster'))
    face_n(mb, [(c - w / 2, a, z + h), (c + w / 2, a, z + h), (c + w / 2, b, z + h), (c - w / 2, b, z + h)], -Z, xi('plaster'))
    face_n(mb, [(c - w / 2, a, z), (c + w / 2, a, z), (c + w / 2, b, z), (c - w / 2, b, z)], Z, xi('granite'))


def _edge(K, a, d, t, sd, z):
    """The wainscot's edge at an opening: small light blocks one over the other."""
    n = 14
    for i in range(n):
        y0, y1 = z + STONE * i / n + 0.004, z + STONE * (i + 1) / n - 0.004
        hbox(K.x, a + d * 0.002, t - sd * 0.0, y0, a + d * (0.05 if i % 2 else 0.065), t + sd * 0.012, y1, xi('pillow' if i % 3 else 'grey'))


def _print(K, axis, c, sd, tc, z, i):
    """A framed print between two doors (what they show cannot be made out: wordless pictures)."""
    w, h = 0.42, 0.63
    y = z + 1.42
    if axis == 'x':
        hbox(K.x, tc - w / 2 - 0.02, c, y - 0.02, tc + w / 2 + 0.02, c + sd * 0.018, y + h + 0.02, xi('black'))
    else:
        hbox(K.x, c, tc - w / 2 - 0.02, y - 0.02, c + sd * 0.018, tc + w / 2 + 0.02, y + h + 0.02, xi('black'))
    sg = sd
    q = c + sg * 0.0205
    tl = tc + sg * w / 2 if axis == 'x' else tc - sg * w / 2
    tr = 2 * tc - tl
    P = [Vector((a, q, b)) if axis == 'x' else Vector((q, a, b)) for a, b in ((tl, y), (tr, y), (tr, y + h), (tl, y + h))]
    n = Vector((0, sg, 0)) if axis == 'x' else Vector((sg, 0, 0))
    u0, u1 = (i % 4) / 4 + 0.004, (i % 4 + 1) / 4 - 0.004
    uv = [(u0, 0), (u1, 0), (u1, 1), (u0, 1)]
    if (P[1] - P[0]).cross(P[2] - P[0]).dot(n) < 0:
        P, uv = [P[1], P[0], P[3], P[2]], [uv[1], uv[0], uv[3], uv[2]]
    sports.quad_uv(K.pic('dorm_prints'), P, uv)


def _shaft(K, c, w, h, z, t, sd):
    """管道井: a pair of wide beige doors set back in the wall, steel hinges, round blue locks, two black vents, the red sign
    (story_corridor)."""
    b = t - sd * 0.075                                           # the leaves' face
    mb = K.trim
    for p, n in ((c - w / 2, 1), (c + w / 2, -1)):
        face_n(mb, [(p, b, z), (p, t, z), (p, t, z + h), (p, b, z + h)], Vector((n, 0, 0)), xi('pvc'))
    face_n(mb, [(c - w / 2, b, z + h), (c + w / 2, b, z + h), (c + w / 2, t, z + h), (c - w / 2, t, z + h)], -Z, xi('pvc'))
    face_n(mb, [(c - w / 2, b, z), (c + w / 2, b, z), (c + w / 2, t, z), (c - w / 2, t, z)], Z, xi('granite'))
    for p0, p1 in ((c - w / 2, c - 0.004), (c + 0.004, c + w / 2)):
        face_n(mb, [(p0 + 0.004, b, z + 0.012), (p1 - 0.004, b, z + 0.012), (p1 - 0.004, b, z + h - 0.01), (p0 + 0.004, b, z + h - 0.01)], Vector((0, sd, 0)), xi('shaft'))
    face_n(mb, [(c - w / 2, b - sd * 0.012, z), (c + w / 2, b - sd * 0.012, z), (c + w / 2, b - sd * 0.012, z + h), (c - w / 2, b - sd * 0.012, z + h)], Vector((0, sd, 0)), xi('black'))
    for i, (p, q) in enumerate(((c - w / 2, 1), (c + w / 2, -1))):
        for y in (0.35, 1.15, 1.85):
            hbox(K.x, p, b, z + y, p + q * 0.02, b + sd * 0.012, z + y + 0.11, xi('inox'))
        for a in (0.10, 0.17):
            hbox(K.x, p + q * a, b, z + h - 0.16, p + q * (a + 0.045), b + sd * 0.004, z + h - 0.11, xi('black'))
        a = c - q * 0.10
        K.x.cyl((a, b, z + 0.98), (a, b + sd * 0.016, z + 0.98), 0.03, mat=xi('blue2'), seg=16)
        K.x.cyl((a, b + sd * 0.016, z + 0.98), (a, b + sd * 0.022, z + 0.98), 0.012, mat=xi('black'), seg=10)
    pic(K, 'dorm_shaft', 'x', b + sd * 0.004, sd, c - sd * w * 0.24, 0.085, z + 1.60, z + 1.69)
    for a, d in ((c - w / 2, -1), (c + w / 2, 1)):
        _edge(K, a, d, t, sd, z)


def _wall_things(K, op, t, sd, z, s0, s1):
    """Between the doors: framed prints, the green exit signs low on the wall, emergency lamps, white wall boxes with their
    conduit."""
    op = sorted(op)
    gaps = []
    for (c, w, _, _), (c2, w2, _, _) in zip(op, op[1:]):
        gaps.append((c + w / 2, c2 - w2 / 2))
    for i, (a, b) in enumerate(gaps):
        if b - a < 1.3:
            continue
        m = (a + b) / 2
        _print(K, 'x', t, sd, m, z, i + (3 if sd > 0 else 0))
        if i % 4 == 1:                                           # low exit sign in the wainscot
            p = a + 0.42
            hbox(K.x, p - 0.17, t, z + 0.28, p + 0.17, t + sd * 0.014, z + 0.46, xi('alu'))
            pic(K, 'tin_exit', 'x', t + sd * 0.0165, sd, p, 0.155, z + 0.30, z + 0.44)
        if i % 4 == 3:                                           # emergency lamp: a box with two heads
            p = b - 0.45
            hbox(K.x, p - 0.13, t, z + 2.14, p + 0.13, t + sd * 0.05, z + 2.22, xi('pvc'))
            for e in (-0.07, 0.07):
                K.x.cyl((p + e, t + sd * 0.05, z + 2.18), (p + e, t + sd * 0.10, z + 2.16), 0.032, mat=xi('lamp'), seg=12)
        if (i + (2 if sd > 0 else 0)) % 5 == 2:                    # wall box, conduit up to the ceiling
            p = b - 0.32
            hbox(K.x, p - 0.10, t, z + 1.12, p + 0.10, t + sd * 0.09, z + 1.62, xi('pvc'))
            K.x.cyl((p, t + sd * 0.012, z + 1.62), (p, t + sd * 0.012, z + CZ), 0.011, mat=xi('pvc'), seg=8)
            hbox(K.x, p - 0.09, t + sd * 0.09, z + 1.36, p - 0.08, t + sd * 0.095, z + 1.40, xi('black'))


# ------------------------------------------------------------------ a room
def grid(mb, V, m, closed=False, smooth=True, both=False):
    """Smooth surface through rows of points (closed: each row runs round); the normals point the way the rows turn."""
    for sg in ((1, -1) if both else (1,)):
        rows = [[mb.bm.verts.new(p) for p in row] for row in V]
        n = len(rows[0])
        for a, b in zip(rows, rows[1:]):
            for i in range(n if closed else n - 1):
                q = [a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]]
                if (q[0].co - q[2].co).length < 1e-6 or (q[1].co - q[3].co).length < 1e-6:
                    continue
                f = mb.bm.faces.new(q if sg > 0 else q[::-1])
                f.material_index, f.smooth = m, smooth


def _curtain(K, s0, s1, t, z0, z1):
    """A drawn-back curtain: deep gathered folds hanging from the rod, no two alike, wider and looser towards the hem."""
    r = random.Random(round(s0 * 100))
    n, w, c = 44, s1 - s0, (s0 + s1) / 2
    ph = [r.uniform(0, 6.28) for _ in range(4)]
    V = []
    for k in range(9):
        q = k / 8
        y = z1 - (z1 - z0) * q
        wide = 1.0 + 0.16 * q + 0.03 * math.sin(q * 7 + ph[0])
        row = []
        for i in range(n + 1):
            u = i / n
            a = c + (u - 0.5) * w * wide + 0.010 * math.sin(u * 31 + ph[1] + q * 2.0)
            d = (0.030 + 0.014 * q) * math.sin(u * 2 * math.pi * 5 + 0.8 * math.sin(u * 5 + ph[2]) + 0.5 * q * math.sin(ph[3] + u * 4))
            row.append((a, t + d + 0.012 * math.sin(u * 9 + ph[1]) * q, y))
        V.append(row)
    grid(K.x, V, xi('curtain'), both=True)


def _radiator(K, c, t, z, n=11):
    """Cast-iron column radiator under the window, its pipe running off along the wall (vlog sheet 3)."""
    p = 0.062
    for i in range(n):
        s = c + (i - (n - 1) / 2) * p
        for e in (0.05, 0.11):
            K.x.cyl((s, t + e, z + 0.16), (s, t + e, z + 0.70), 0.018, mat=xi('iron'), seg=8)
        for y in (0.13, 0.685):
            hbox(K.x, s - 0.026, t + 0.03, z + y, s + 0.026, t + 0.13, z + y + 0.05, xi('iron'))
    w = (n - 1) / 2 * p + 0.03
    for y in (0.155, 0.71):
        K.x.cyl((c - w, t + 0.08, z + y), (c + w, t + 0.08, z + y), 0.021, mat=xi('iron'), seg=8)
    for e in (-0.6, 0.6):
        hbox(K.x, c + e * w - 0.015, t, z, c + e * w + 0.015, t + 0.10, z + 0.13, xi('iron'))
    K.x.cyl((c + w, t + 0.08, z + 0.71), (c + H - 0.06, t + 0.08, z + 0.71), 0.016, mat=xi('pvc'), seg=8)
    K.x.cyl((c + w, t + 0.08, z + 0.155), (c + H - 0.06, t + 0.08, z + 0.155), 0.016, mat=xi('pvc'), seg=8)
    K.x.cyl((c + H - 0.06, t + 0.08, z), (c + H - 0.06, t + 0.08, z + RZ), 0.018, mat=xi('pvc'), seg=8)


def _bed(K, wall, sg, ta, d, z, num, bedding):
    """Loft bed with desk, shelf and locker below (vlog sheets 0-5). wall: the side wall's s, sg: into the room (+-1); ta: the ladder
    end's t, d: the way from there to the far end. a = along the bed, b = out of the wall."""
    x = K.x
    L, W = 1.95, 0.92

    def Q(a, b, y):
        return (wall + sg * b, ta + d * a, z + y)

    def bx(a0, a1, b0, b1, y0, y1, m):
        hbox(x, *Q(a0, b0, y0), *Q(a1, b1, y1), xi(m))

    def tube(pts, r=0.014, m='bed', seg=8):
        for p, q in zip(pts, pts[1:]):
            x.cyl(Q(*p), Q(*q), r, mat=xi(m), seg=seg)
    n = Vector((sg, 0, 0))
    # frame: four posts, the rounded side rail with its lip, end rails, slats, a thin mattress
    for a in (0.03, L - 0.03):
        top = 1.98 if a < 1 else 1.90
        x.cyl(Q(a, W - 0.027, 0.0), Q(a, W - 0.027, top), 0.029, mat=xi('bed'), seg=14)
        x.cyl(Q(a, W - 0.027, top), Q(a, W - 0.027, top + 0.012), 0.029, mat=xi('bed'), seg=14, r2=0.016)
        for y0, y1 in ((1.575, 1.60), (1.74, 1.765), (0.30, 0.322)):                      # clamps at the joints
            x.cyl(Q(a, W - 0.027, y0), Q(a, W - 0.027, y1), 0.034, mat=xi('bed'), seg=14)
        bx(a - 0.022, a + 0.022, 0.006, 0.05, 0.0, 2.05 if a < 1 else 1.90, 'bed')
        bx(a - 0.018, a + 0.018, 0.05, W - 0.054, 1.62, 1.72, 'bed')
        K.x.cyl(Q(a, W - 0.027, 0.0), Q(a, W - 0.027, 0.025), 0.036, mat=xi('black'), seg=12)
    bx(0.057, L - 0.057, W - 0.04, W - 0.008, 1.60, 1.74, 'bed')
    x.cyl(Q(0.0, W - 0.012, 1.665), Q(L, W - 0.012, 1.665), 0.043, mat=xi('bed'), seg=14)
    bx(0.057, L - 0.057, 0.006, 0.036, 1.62, 1.72, 'bed')
    for i in range(9):
        a = 0.14 + i * (L - 0.28) / 8
        bx(a - 0.045, a + 0.045, 0.036, W - 0.04, 1.68, 1.70, 'slat')
    for a in (0.65, 1.30):
        bx(a - 0.015, a + 0.015, 0.036, W - 0.04, 1.65, 1.68, 'bed')
    bx(0.05, L - 0.05, 0.04, W - 0.05, 1.70, 1.78, 'mattress')
    # guard: long flat blue panel, the moulded one with the school badge, a low one at the far end, white tubes round them
    y0 = 1.77
    for a0, a1, h in ((0.12, 1.02, 0.27), (1.04, 1.52, 0.34), (1.54, 1.90, 0.18)):
        bx(a0, a1, W - 0.032, W - 0.014, y0, y0 + h, 'blue')
    P = lambda a, y, o: Q(a, W - 0.014 + o, y)
    oval(x, P, n, 1.28, y0 + 0.17, 0.19, 0.125, 0.008, xi('blue'))
    P2 = lambda a, y, o: Q(a, W - 0.032 - o, y)
    oval(x, P2, -n, 1.28, y0 + 0.17, 0.19, 0.125, 0.008, xi('blue'))
    q = [(1.21, 1.87), (1.35, 1.87), (1.35, 2.01), (1.21, 2.01)]
    pts = [Vector(P(a, y, 0.0095)) for a, y in q]
    uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(n) < 0:     # seen from the aisle: turn the picture round, not mirrored
        pts, uv = [pts[1], pts[0], pts[3], pts[2]], uv
    sports.quad_uv(K.pic('dorm_badge'), pts, uv)
    yt = 2.13
    tube([(0.03, W - 0.027, 1.95), (0.06, W - 0.024, yt - 0.03), (0.12, W - 0.024, yt), (1.50, W - 0.024, yt), (1.60, W - 0.024, yt - 0.03),
          (1.72, W - 0.024, y0 + 0.24), (1.80, W - 0.024, y0 + 0.21), (L - 0.03, W - 0.026, y0 + 0.21), (L - 0.03, W - 0.026, 1.85)])
    for a in (0.10, 1.03, 1.53):
        tube([(a, W - 0.024, y0 - 0.04), (a, W - 0.024, yt)], 0.011)
    # hoops at both ends
    for a, t1 in ((0.03, 2.10), (L - 0.03, 2.02)):
        tube([(a, 0.30, 1.72), (a, 0.30, t1 - 0.08), (a, 0.36, t1), (a, W - 0.12, t1), (a, W - 0.06, t1 - 0.06), (a, W - 0.05, 1.72)])
        tube([(a, 0.58, 1.72), (a, 0.58, t1)], 0.011)
    # the number on the rail
    q = [(0.86, 1.645), (0.93, 1.645), (0.93, 1.695), (0.86, 1.695)]
    pts = [Vector(Q(a, W + 0.0325, y)) for a, y in q]
    u = num / 4
    uv = [(u, 0), (u + 0.25, 0), (u + 0.25, 1), (u, 1)]
    if (pts[1] - pts[0]).cross(pts[2] - pts[0]).dot(n) < 0:
        pts = [pts[1], pts[0], pts[3], pts[2]]
    sports.quad_uv(K.pic('dorm_nums'), pts, uv)
    # ladder at the end, in the gap between two beds: two slanted white rails, blue treads
    lb = (0.13, 0.42) if num % 2 else (0.50, 0.79)
    for b in lb:
        bx_p = [Q(-0.41, b, 0.0), Q(0.0, b, 1.70)]
        x.bar(Vector(bx_p[0]), Vector(bx_p[1]), 0.028, 0.045, xi('bed'))
    for i in range(5):
        y = 0.27 + i * 0.29
        a = -0.41 + 0.41 * y / 1.70
        bx(a - 0.055, a + 0.055, lb[0] + 0.015, lb[1] - 0.015, y - 0.012, y + 0.012, 'blue')
    # below: the grey board side towards the ladder, the locker with its two moulded doors
    bx(0.062, 0.08, 0.02, 0.86, 0.02, 1.60, 'board')
    la, lbk, lw = 0.08, 0.56, 0.60                              # locker: a from, to; depth
    bx(la, lbk, 0.02, lw, 0.0, 0.07, 'board')
    bx(la, lbk, 0.02, lw, 1.565, 1.585, 'board')
    bx(lbk - 0.018, lbk, 0.02, lw, 0.07, 1.565, 'board')
    bx(la, lbk - 0.018, 0.02, 0.03, 0.07, 1.565, 'board')
    P = lambda a, y, o: Q(a, lw + 0.018 + o, y)
    for k0, k1 in ((0.075, 0.815), (0.822, 1.56)):
        bx(la + 0.003, lbk - 0.003, lw, lw + 0.018, k0, k1, 'blue')
        m = (k0 + k1) / 2
        oval(x, P, n, (la + lbk) / 2, m, 0.12, 0.24, 0.010, xi('blue'))
        oval(x, lambda a, y, o: Q(a, lw + 0.028 + o, y), n, (la + lbk) / 2, m, 0.085, 0.20, 0.006, xi('blue'))
        bx(lbk - 0.065, lbk - 0.02, lw + 0.018, lw + 0.021, m + 0.06, m + 0.14, 'brass')
        bx(lbk - 0.052, lbk - 0.033, lw + 0.021, lw + 0.032, m + 0.085, m + 0.115, 'inox')
    # desk: top, back board, the drawer and the little cupboard at the far end
    da, db, dd = lbk, 1.86, 0.60
    bx(da, db, 0.02, dd, 0.735, 0.76, 'board')
    bx(da, db, 0.02, 0.035, 0.0, 0.735, 'board')
    ca = 1.46
    for a in (ca, db - 0.018):
        bx(a, a + 0.018, 0.035, dd - 0.02, 0.0, 0.735, 'board')
    bx(ca + 0.018, db - 0.018, 0.035, dd - 0.02, 0.03, 0.05, 'board')
    bx(ca + 0.002, db - 0.002, dd - 0.02, dd - 0.002, 0.575, 0.73, 'blue2')
    bx(ca + 0.002, db - 0.002, dd - 0.02, dd - 0.002, 0.03, 0.568, 'blue')
    P = lambda a, y, o: Q(a, dd - 0.002 + o, y)
    oval(x, P, n, (ca + db) / 2, 0.30, 0.11, 0.15, 0.009, xi('blue'))
    bx((ca + db) / 2 - 0.022, (ca + db) / 2 + 0.022, dd - 0.002, dd + 0.012, 0.655, 0.735, 'inox')
    bx(ca + 0.03, ca + 0.07, dd - 0.002, dd + 0.002, 0.40, 0.47, 'brass')
    bx(da, ca, dd - 0.03, dd - 0.01, 0.66, 0.735, 'board')
    # shelves on the desk, open, three rows, the end board with a rounded corner
    sd, st = 0.24, 1.58
    pts = [(0.02, 0.76), (sd, 0.76), (sd, st - 0.12)] + [(sd - 0.12 + 0.12 * math.cos(q), st - 0.12 + 0.12 * math.sin(q)) for q in (0.4, 0.8, 1.2, math.pi / 2)] + [(0.02, st)]
    for a in (db - 0.018, 1.40):
        for e, m in ((a, -1), (a + 0.018, 1)):
            face_n(x, [Q(e, b, y) for b, y in pts], Vector((0, d * m, 0)), xi('board'))
        for (b, y), (b2, y2) in zip(pts[1:], pts[2:]):
            q = [Q(a, b, y), Q(a + 0.018, b, y), Q(a + 0.018, b2, y2), Q(a, b2, y2)]
            face_n(x, q, Vector((sg * (y2 - y), 0, abs(b2 - b))) + Vector((sg * 1e-3, 0, 1e-3)), xi('board'))
    bx(da, db - 0.018, 0.02, 0.03, 0.76, 0.80, 'board')
    for y in (1.02, 1.29):
        bx(da, 1.40, 0.02, sd - 0.01, y, y + 0.018, 'board')
        bx(1.418, db - 0.018, 0.02, sd - 0.01, y, y + 0.018, 'board')
    # stool: blue moulded seat on white bent tubes
    a, b = 1.02, 0.72
    bx(a - 0.17, a + 0.17, b - 0.14, b + 0.14, 0.425, 0.45, 'blue2')
    bx(a - 0.15, a + 0.15, b - 0.12, b + 0.12, 0.45, 0.458, 'navy')
    bx(a - 0.17, a + 0.17, b + 0.12, b + 0.15, 0.40, 0.462, 'blue')
    for e in (-0.14, 0.14):
        tube([(a + e, b - 0.16, 0.0), (a + e, b - 0.09, 0.425)], 0.010)
        tube([(a + e, b + 0.17, 0.0), (a + e, b + 0.10, 0.425)], 0.010)
    tube([(a - 0.14, b + 0.145, 0.10), (a + 0.14, b + 0.145, 0.10)], 0.008)
    tube([(a - 0.14, b - 0.14, 0.12), (a + 0.14, b - 0.14, 0.12)], 0.008)
    sx, sy, _ = Q(a, b, 0)
    K.seats.append([round(sx, 3), round(sy, 3), z, math.pi if sg > 0 else 0.0])
    # bedding and things (GUESS): a folded quilt, a pillow, books, a mug, a towel over the hoop
    if bedding:
        c = f'quilt{num % 3}'
        y = 1.782
        for i, (bh, w, la0) in enumerate(((0.105, 0.52, 1.42), (0.09, 0.50, 1.44), (0.08, 0.49, 1.45))):       # the quilt, folded in three
            _soft(x, Q, la0, 1.86, 0.46 - w / 2, 0.46 + w / 2, y, y + bh, xi(c), seed=num * 5 + i, p=5)
            y += bh * 0.90
        _soft(x, Q, 1.03, 1.40, 0.15, 0.76, 1.782, 1.90, xi('pillow'), seed=num + 40, p=2.4)
        _soft(x, Q, 0.08, 1.88, 0.05, 0.85, 1.76, 1.806, xi(('quilt2', 'quilt0', 'quilt1')[num % 3]), seed=num + 60, p=16, N=18, amp=0.006)   # the sheet
        for row, a0, m in ((0.76, 0.62, 9), (1.038, 0.62, 7), (1.308, 1.45, 5)):
            a = a0
            for i in range(m):
                w, h = rng.uniform(0.014, 0.034), rng.uniform(0.17, 0.225)
                bx(a, a + w, 0.045, 0.045 + rng.uniform(0.13, 0.17), row, row + h, f'book{rng.randrange(4)}')
                a += w + 0.001
        x.cyl(Q(1.32, 0.38, 0.76), Q(1.32, 0.38, 0.86), 0.038, mat=xi(('red', 'pvc', 'blue2', 'quilt1')[num]), seg=14)
        bx(0.80, 1.06, 0.30, 0.48, 0.76, 0.775, f'book{num}')


def _soft(mb, Q, a0, a1, b0, b1, y0, y1, m, seed=0, p=4, N=12, amp=0.010):
    """Bedding: a stuffed shape with round sides (p: how square its outline and section are), sagging and creased."""
    r = random.Random(seed)
    w = [(r.uniform(2, 6), r.uniform(2, 6), r.uniform(0, 6.28), r.uniform(0.3, 1)) for _ in range(5)]
    A, B, h = (a1 - a0) / 2, (b1 - b0) / 2, y1 - y0

    def P(u, v, top):
        """u, v in -1..1 on the plan."""
        e = max(0.0, (1 - abs(u) ** p) * (1 - abs(v) ** p)) ** (1 / max(2.0, p * 0.55))
        k = sum(q[3] * math.sin(u * q[0] + v * q[1] + q[2]) for q in w) / 2.2
        y = y0 + h * (0.45 + 0.55 * e) + amp * k * e if top else y0 + h * 0.45 * (1 - e)
        s_ = 1 + 0.012 * k
        return Q((a0 + a1) / 2 + A * u * s_, (b0 + b1) / 2 + B * v * s_, y)
    c = [-math.cos(math.pi * i / N) for i in range(N + 1)]       # closer together towards the edges
    c = [math.copysign(abs(v) ** 0.8, v) for v in c]
    up = (Vector(P(0.1, 0, 1)) - Vector(P(0, 0, 1))).cross(Vector(P(0, 0.1, 1)) - Vector(P(0, 0, 1))).z > 0
    for top in (True, False):
        V = [[P(u, v, top) for u in c] for v in c]
        if up != top:
            V = V[::-1]
        grid(mb, V, m)


def _garment(K, s, t, y, m, kind, seed):
    """A jacket / shirt on its hanger (hanging across the room's length, as the drying rods run from wall to wall): shoulders,
    a body with folds, sleeves. y: the hook's height."""
    r = random.Random(seed)
    L_, W_ = (0.64, 0.225) if kind == 'jacket' else (0.58, 0.215)
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    N = 20
    V, cut = [], None
    prof = [(0.105, 0.055, 0.022), (0.125, 0.10, 0.035), (0.155, 0.185, 0.045), (0.20, W_, 0.05), (0.30, W_ * 0.95, 0.055), (0.42, W_ * 0.93, 0.058),
            (0.54, W_ * 0.95, 0.058), (0.105 + L_, W_ * 0.97, 0.056)]
    for k, (d, hw, dp) in enumerate(prof):
        row = []
        for i in range(N):
            q = 2 * math.pi * i / N
            f = 1 + 0.16 * math.sin(q * 5 + ph[0] + d * 3) * min(1, d * 1.7) + 0.08 * math.sin(q * 9 + ph[1])
            row.append((s + math.sin(q) * dp * f, t + math.cos(q) * hw, y - d + 0.012 * math.sin(q * 3 + ph[2]) * (k == 7)))
        V.append(row)
    white = 'cloth_w' if kind == 'jacket' else m
    grid(K.x, [w_[::-1] for w_ in V[:5]], xi(m), closed=True)
    grid(K.x, [w_[::-1] for w_ in V[4:]], xi(white), closed=True)      # the uniform's lower half is white
    for sg in (-1, 1):                                              # sleeves
        n = 0.52 if kind == 'jacket' else 0.22
        R = []
        for k in range(6):
            q = k / 5
            c = Vector((s + 0.012 * math.sin(q * 5 + ph[0]) * sg, t + sg * (W_ - 0.045 + 0.075 * q ** 0.7), y - 0.155 - n * q))
            rad = 0.052 - 0.014 * q
            R.append([c + Vector((math.sin(a) * rad * 0.8, math.cos(a) * rad * (1 + 0.1 * math.sin(k * 2.1 + ph[1])), 0)) for a in (2 * math.pi * i / 10 for i in range(10))])
        grid(K.x, [w_[::-1] for w_ in R], xi(m), closed=True)
    K.x.cyl((s, t, y), (s, t, y - 0.10), 0.0035, mat=xi('inox'), seg=6)


def _things(K, c, tw, z):
    """What a lived-in room has lying about (GUESS; the vlog's room was being cleared): uniform jackets and a shirt drying, a
    flask, wash basins under the desks, shoes."""
    x = K.x
    for a, m, kind in ((-1.50, 'cloth_n', 'jacket'), (-1.34, 'cloth_w', 'shirt'), (1.48, 'cloth_n', 'jacket')):
        _garment(K, c + a, tw + 0.38, z + 2.31, m, kind, int(abs(a) * 100))
    for sg, m, t in ((-1, 'steel', tw + 1.42), (1, 'cloth_r', tw + 1.46)):                  # thermos flasks by the desks
        s = c + sg * (H - 0.10)
        x.cyl((s, t, z), (s, t, z + 0.26), 0.062, mat=xi(m), seg=18)
        x.cyl((s, t, z + 0.26), (s, t, z + 0.31), 0.062, mat=xi(m), seg=18, r2=0.036)
        x.cyl((s, t, z + 0.31), (s, t, z + 0.355), 0.034, mat=xi('pvc'), seg=14)
        for y in (0.012, 0.25):
            x.cyl((s, t, z + y), (s, t, z + y + 0.012), 0.065, mat=xi('inox'), seg=18)
        P = [(s - sg * 0.06, t, z + 0.24), (s - sg * 0.105, t, z + 0.22), (s - sg * 0.105, t, z + 0.11), (s - sg * 0.06, t, z + 0.08)]
        for p, q in zip(P, P[1:]):
            x.cyl(p, q, 0.009, mat=xi('black'), seg=7)
    far = TS1 - 1.955
    for sg, m, t in ((-1, 'pink', far + 1.05), (1, 'quilt1', far - 0.45 - 1.02)):            # basins: a bowl with a rolled rim
        s = c + sg * (H - 0.26)
        N = 22
        for rows, k in (([(0.13, 0.0), (0.175, 0.11), (0.186, 0.118)], 1), ([(0.186, 0.118), (0.168, 0.11), (0.125, 0.012), (0.001, 0.010)], 1)):
            V = [[(s + math.cos(2 * math.pi * i / N) * q, t + math.sin(2 * math.pi * i / N) * q, z + 0.002 + y) for i in range(N)] for q, y in rows]
            grid(x, V, xi(m), closed=True)
    for sg, t, m in ((-1, far - 0.45 - 1.30, 'shoe'), (1, far + 1.32, 'cloth_n')):           # a pair of shoes under the desk's edge
        for e in (0.0, 0.115):
            _soft(x, lambda a, b, y: (c + sg * (H - 0.50) + b, t + e + a, z + y), -0.045, 0.045, -0.135, 0.135, 0.018, 0.085, xi(m), seed=int(e * 100), p=2.6, amp=0.004)
            hbox(x, c + sg * (H - 0.50) - 0.135, t + e - 0.044, z, c + sg * (H - 0.50) + 0.135, t + e + 0.044, z + 0.02, xi('pvc'))


def room(K, c, z, tw=WO, win=WIN, tag='s'):
    """A room: c its middle, tw the window wall's inner face (the projecting part's rooms are deeper)."""
    s0, s1 = c - H, c + H
    zc = z + RZ
    ww, w0, w1 = win
    rect_h(K.det['dorm_rfloor'], s0, tw, s1, TS1, z, True)
    rect_h(K.walls, s0, tw, s1, TS1, zc, False, K.pi('ceil'))
    W = [(0, 99, 'dorm_plaster')]
    wall_face(K, 'y', s0, 1, tw, TS1, z, zc, [], W, z)
    wall_face(K, 'y', s1, -1, tw, TS1, z, zc, [], W, z)
    wall_face(K, 'x', TS1, -1, s0, s1, z, zc, [(c - DOOR[0] / 2, c + DOOR[0] / 2, z, z + DOOR[1])], W, z)
    wall_face(K, 'x', tw, 1, s0, s1, z, zc, [(c - ww / 2, c + ww / 2, z + w0, z + w1)], W, z)
    doorway(K, c, z, 's')
    room_door(K, f'door_dorm_{tag}', c, z)
    # skirting: ochre wood
    hb = 0.09
    for a, b, e, f in ((s0, tw, s0 + 0.014, TS1), (s1 - 0.014, tw, s1, TS1), (s0 + 0.014, tw, s1 - 0.014, tw + 0.014),
                       (s0 + 0.014, TS1 - 0.014, c - DOOR[0] / 2, TS1), (c + DOOR[0] / 2, TS1 - 0.014, s1 - 0.014, TS1)):
        hbox(K.x, a, b, z, e, f, z + hb, xi('ochre'))
    # the window: reveals, stone sill, white frame just behind the outer glass
    o = tw - 0.12
    for a, n in ((c - ww / 2, 1), (c + ww / 2, -1)):
        face_n(K.trim, [(a, tw, z + w0), (a, o, z + w0), (a, o, z + w1), (a, tw, z + w1)], Vector((n, 0, 0)), xi('plaster'))
    face_n(K.trim, [(c - ww / 2, tw, z + w1), (c + ww / 2, tw, z + w1), (c + ww / 2, o, z + w1), (c - ww / 2, o, z + w1)], -Z, xi('plaster'))
    hbox(K.x, c - ww / 2 - 0.04, o, z + w0 - 0.03, c + ww / 2 + 0.04, tw + 0.05, z + w0 + 0.002, xi('sill'))
    _pvc(K, lambda a, zz, d: (a, o + 0.056 - d, zz), c - ww / 2, c + ww / 2, z + w0, z + w1)
    # the beam a little into the room, curtain rod and the dark blue curtains drawn back
    hbox(K.trim, s0, tw + 0.98, zc - 0.27, s1, tw + 1.20, zc, xi('plaster'))
    K.x.cyl((c - ww / 2 - 0.30, tw + 0.10, z + w1 + 0.20), (c + ww / 2 + 0.30, tw + 0.10, z + w1 + 0.20), 0.012, mat=xi('inox'), seg=8)
    for sg in (-1, 1):
        a = c + sg * (ww / 2 + 0.02)
        _curtain(K, min(a, a + sg * 0.24), max(a, a + sg * 0.24), tw + 0.10, z + 0.52, z + w1 + 0.20)
        K.x.cyl((c + sg * (ww / 2 + 0.26), tw, z + w1 + 0.20), (c + sg * (ww / 2 + 0.26), tw + 0.10, z + w1 + 0.20), 0.008, mat=xi('inox'), seg=6)
    _radiator(K, c, tw, z)
    # two aluminium drying rods from wall to wall, a few hangers
    for t, y in ((tw + 0.38, 2.33), (tw + 0.72, 2.16)):
        hbox(K.x, s0, t - 0.014, z + y, s1, t + 0.014, z + y + 0.03, xi('alu'))
        for i in range(12):
            a = s0 + 0.45 + i * 0.22
            K.x.cyl((a, t, z + y), (a, t, z + y - 0.035), 0.004, mat=xi('alu'), seg=5)
    r = random.Random(5)
    for a in (-0.62, -0.38, 0.30, 0.52, 0.84):
        t, y = tw + 0.72, z + 2.13
        P = [(c + a, t, y), (c + a + r.uniform(-.01, .01), t + 0.01, y - 0.07), (c + a - 0.02, t - 0.19, y - 0.17), (c + a + 0.02, t + 0.19, y - 0.17), (c + a, t + 0.01, y - 0.07)]
        for p, q in zip(P, P[1:]):
            K.x.cyl(p, q, 0.004, mat=xi('pvc' if a < 0.4 else 'blue'), seg=5)
    # ceiling lamp, sockets, bin, broom
    m = (tw + 1.2 + TS1) / 2
    K.x.cyl((c, m, zc - 0.075), (c, m, zc), 0.20, mat=xi('pvc'), seg=24)
    K.x.cyl((c, m, zc - 0.08), (c, m, zc - 0.074), 0.18, mat=xi('lamp'), seg=24)
    area_light(K.C, PRE, (c, m, zc - 0.10), 0.34, 0.34, 36.0, disk=True)
    hbox(K.x, c - DOOR[0] / 2 - 0.20, TS1 - 0.009, z + 1.28, c - DOOR[0] / 2 - 0.115, TS1, z + 1.365, xi('pvc'))
    for sg in (-1, 1):
        a = c + sg * H
        hbox(K.x, a, tw + 0.60, z + 0.38, a - sg * 0.009, tw + 0.685, z + 0.465, xi('pvc'))
    K.x.cyl((s0 + 0.20, tw + 0.32, z), (s0 + 0.20, tw + 0.32, z + 0.27), 0.095, mat=xi('bin'), seg=18, r2=0.12)
    K.x.cyl((s0 + 0.20, tw + 0.32, z + 0.27), (s0 + 0.20, tw + 0.32, z + 0.274), 0.11, mat=xi('black'), seg=18)
    K.x.cyl((s0 + 0.10, tw + 0.66, z + 0.06), (s0 + 0.03, tw + 0.60, z + 1.05), 0.011, mat=xi('navy'), seg=8)
    hbox(K.x, s0 + 0.03, tw + 0.55, z, s0 + 0.15, tw + 0.79, z + 0.08, xi('blue2'))
    # four beds: two on each side wall, the ladders between them
    _things(K, c, tw, z)
    far = TS1 - 1.955
    near = far - 0.45
    for i, (w, sg) in enumerate(((s0, 1), (s1, -1))):
        _bed(K, w, sg, near, -1, z, i * 2, True)
        _bed(K, w, sg, far, 1, z, i * 2 + 1, True)


# ------------------------------------------------------------------ washroom, stairs
B_WET = [(0.0, 2.0, 'wtile'), (2.0, 99, 'white')]


def wet(K, c, z, win_w, tag):
    """Washroom: counter with basins along one wall, four cubicles along the other, a mop sink (as in the 教学楼: GUESS)."""
    s0, s1 = c - H, c + H
    zc = z + 2.70
    rect_h(K.det['floor_grey'], s0, WO, s1, TS1, z, True)
    rect_h(K.walls, s0, WO, s1, TS1, zc, False, K.pi('ceil'))
    wall_face(K, 'y', s0, 1, WO, TS1, z, zc, [], B_WET, z)
    wall_face(K, 'y', s1, -1, WO, TS1, z, zc, [], B_WET, z)
    wall_face(K, 'x', TS1, -1, s0, s1, z, zc, [(c - 0.5, c + 0.5, z, z + 2.1)], B_WET, z)
    wall_face(K, 'x', WO, 1, s0, s1, z, zc, [(c - win_w / 2, c + win_w / 2, z + WIN[1], z + WIN[2])], B_WET, z)
    doorway(K, c, z, 's', frame=False)
    _window_in(K, c, z, win_w, WIN[1], WIN[2])
    E = dict(axis='y', c=s1, n=-1)
    for i in range(4):
        TI._stall(K, E, WO + 0.25 + i, WO + 1.25 + i, z, door_lo=False, name=f'door_tin_wcs_{tag}{i}')
    TI._counter(K, dict(axis='y', c=s0, n=1), WO + 1.35, TS1 - 0.45, z)
    TI._mop_sink(K, dict(axis='y', c=s0, n=1), WO + 0.35, WO + 1.05, z)
    TI._drain(K, c - 0.35, WO + 2.3, z)
    for t in (WO + 1.5, WO + 3.9):
        K.x.cyl((c - 0.25, t, zc - 0.06), (c - 0.25, t, zc), 0.17, mat=xi('pvc'), seg=20)
        K.x.cyl((c - 0.25, t, zc - 0.065), (c - 0.25, t, zc - 0.059), 0.15, mat=xi('lamp'), seg=20)
        area_light(K.C, PRE, (c - 0.25, t, zc - 0.08), 0.3, 0.3, 11.0, disk=True)


def _window_in(K, c, z, w, y0, y1, tw=WO):
    o = tw - 0.12
    for a, n in ((c - w / 2, 1), (c + w / 2, -1)):
        face_n(K.trim, [(a, tw, z + y0), (a, o, z + y0), (a, o, z + y1), (a, tw, z + y1)], Vector((n, 0, 0)), xi('plaster'))
    face_n(K.trim, [(c - w / 2, tw, z + y1), (c + w / 2, tw, z + y1), (c + w / 2, o, z + y1), (c - w / 2, o, z + y1)], -Z, xi('plaster'))
    hbox(K.x, c - w / 2 - 0.02, o, z + y0 - 0.03, c + w / 2 + 0.02, tw + 0.03, z + y0 + 0.002, xi('sill'))
    _pvc(K, lambda a, zz, d: (a, o + 0.056 - d, zz), c - w / 2, c + w / 2, z + y0, z + y1)


NR, TREAD, SLAB, LAND = 10, 0.28, 0.15, 1.35


def _flight(mb, s0, s1, t0, d, z0, rise, m=0):
    """NR risers from (t0, z0) going the way d: treads, risers, both sides, the soffit. The last riser is the landing's edge."""
    n = NR
    run = (n - 1) * TREAD
    side = []
    for i in range(n):
        t = t0 + d * TREAD * i
        z = z0 + rise * i
        if i < n - 1:
            face_n(mb, [(s0, t, z), (s1, t, z), (s1, t, z + rise), (s0, t, z + rise)], Vector((0, -d, 0)), m)
            face_n(mb, [(s0, t, z + rise), (s1, t, z + rise), (s1, t + d * TREAD, z + rise), (s0, t + d * TREAD, z + rise)], Z, m)
            lo = z0 - SLAB + (rise * n - 0.0) * (i / (n - 1)) * (n - 1) / n
            lo2 = z0 - SLAB + rise * (i + 1)
            lo = z0 - SLAB + rise * i
            for s, q in ((s0, -1), (s1, 1)):
                face_n(mb, [(s, t, lo), (s, t + d * TREAD, lo2), (s, t + d * TREAD, z + rise), (s, t, z + rise)], Vector((q, 0, 0)), m)
    a, b = (t0, z0 - SLAB), (t0 + d * run, z0 - SLAB + rise * (n - 1))
    face_n(mb, [(s0, *a), (s1, *a), (s1, *b), (s0, *b)], Vector((0, d * rise, -TREAD)) , m)
    face_n(mb, [(s0, a[0], a[1]), (s1, a[0], a[1]), (s1, a[0], z0), (s0, a[0], z0)], Vector((0, -d, 0)), m)


def stair(K, sa, sb, z, fh, kind, open_c, open_w):
    """One storey of a stair between the walls sa..sb: floor landing at the corridor, two flights, half landing at the window.
    kind: 'g' ground floor (no window, the space under the half landing closed), 'm' middle, 't' top (the window raised, no
    flights, a guard rail)."""
    st = K.det['terrazzo']
    rise = fh / 2 / NR
    t_h = WO + LAND                                            # the half landing's edge
    t_l = t_h + (NR - 1) * TREAD                               # the floor landing's
    well = 0.16 if sb - sa < 3 else 0.24
    lw = (sb - sa - well) / 2
    up, back = (sa, sa + lw), (sb - lw, sb)
    top = z + 2.90 if kind == 't' else z + fh - SLAB
    B = [(-SLAB, 0.0, 'white'), (0.0, 0.12, 'skirt_dark'), (0.12, 99, 'dorm_plaster')]
    lo = z - (0.0 if kind == 'g' else SLAB)
    mid = (sa + sb) / 2
    yw = {'g': None, 'm': DP.STW[1:], 't': (1.06, 2.36)}[kind]
    hs = [(mid - DP.STW[0] / 2, mid + DP.STW[0] / 2, z + yw[0], z + yw[1])] if yw else []
    if kind == 'g':
        B = B[1:]
        rect_h(st, sa, t_h, sb, TS1, z, True)
        wall_face(K, 'x', t_h, 1, sa, sb, z, z + fh / 2 - SLAB, [], [(0, 99, 'white')], z)       # the closet under the half landing
        hbox(K.x, mid - 0.95, t_h, z, mid - 0.15, t_h + 0.02, z + 1.42, xi('door'))
        hbox(K.x, mid - 0.24, t_h + 0.02, z + 0.72, mid - 0.21, t_h + 0.05, z + 0.86, xi('inox'))
        w0 = t_h
    else:
        rect_h(st, sa, t_l, sb, TS1, z, True)
        rect_h(K.walls, sa, t_l, sb, TS1, z - SLAB, False, K.pi('white'))
        face_n(st, [(sa, t_l, z - SLAB), (sb, t_l, z - SLAB), (sb, t_l, z), (sa, t_l, z)], Vector((0, -1, 0)), 0)
        w0 = WO
    wall_face(K, 'y', sa, 1, WO, TS1, lo, top, [], [(0 if kind == 'g' else -SLAB, 99, 'dorm_plaster')], z)
    wall_face(K, 'y', sb, -1, WO, TS1, lo, top, [], [(0 if kind == 'g' else -SLAB, 99, 'dorm_plaster')], z)
    wall_face(K, 'x', WO, 1, sa, sb, lo, top, hs, [(0 if kind == 'g' else -SLAB, 99, 'dorm_plaster')], z)
    wall_face(K, 'x', TS1, -1, sa, sb, lo, top, [(open_c - open_w / 2, open_c + open_w / 2, z, z + 2.3)], B, z)
    doorway(K, open_c, z, 's', open_w, 2.3, frame=False)
    for s, q in ((sa, 1), (sb, -1)):                             # skirting on the landing
        hbox(K.x, s, t_l, z, s + q * 0.012, TS1, z + 0.12, xi('grey'))
    if hs:
        _window_in(K, mid, z, DP.STW[0], *yw)
    inox = xi('inox')

    def rail(s, t0, d, z0):
        """Along a flight, 60 mm inside its edge, with posts on both landings."""
        t1 = t0 + d * (NR - 1) * TREAD
        z1 = z0 + NR * rise
        for t, y in ((t0 - d * 0.03, z0), (t1 + d * 0.03, z1)):
            K.x.cyl((s, t, y), (s, t, y + 0.93), 0.021, mat=inox, seg=10)
        K.x.cyl((s, t0 - d * 0.03, z0 + 0.92), (s, t0, z0 + 0.9 + rise), 0.024, mat=inox, seg=10)
        K.x.cyl((s, t0, z0 + 0.9 + rise), (s, t1, z1 + 0.9), 0.024, mat=inox, seg=10)
        K.x.cyl((s, t1, z1 + 0.9), (s, t1 + d * 0.03, z1 + 0.9), 0.024, mat=inox, seg=10)
        for h in (0.30, 0.60):
            K.x.cyl((s, t0, z0 + h + rise), (s, t1, z1 + h), 0.010, mat=inox, seg=8)
        for i in range(NR - 1):
            t = t0 + d * (i + 0.5) * TREAD
            y = z0 + (i + 1) * rise
            K.x.cyl((s, t, y), (s, t, y + 0.9 + rise * 0.5), 0.010, mat=inox, seg=6)
    r1, r2 = up[1] - 0.05, back[0] + 0.05
    if kind != 't':
        zh = z + fh / 2
        _flight(st, *up, t_l, -1, z, rise)
        _flight(st, *back, t_h, 1, zh, rise)
        rect_h(st, sa, WO, sb, t_h, zh, True)
        rect_h(K.walls, sa, WO, sb, t_h, zh - SLAB, False, K.pi('white'))
        face_n(st, [(sa, t_h, zh - SLAB), (sb, t_h, zh - SLAB), (sb, t_h, zh), (sa, t_h, zh)], Vector((0, 1, 0)), 0)
        for lane, t0, d, z0 in ((up, t_l, -1, z), (back, t_h, 1, zh)):
            for i in range(NR - 1):
                t, y = t0 + d * TREAD * i, z0 + rise * (i + 1)
                hbox(K.x, lane[0] + 0.03, t + d * 0.012, y, lane[1] - 0.03, t + d * 0.052, y + 0.003, xi('black'))
        rail(r1, t_l, -1, z)
        rail(r2, t_h, 1, zh)
        K.x.cyl((r1, t_h - 0.03, zh + 0.9), (r2, t_h - 0.03, zh + 0.9), 0.024, mat=inox, seg=10)
        _lamp(K, mid, TS1 - 0.75, top)
        _lamp(K, mid, WO + 0.7, zh - SLAB - 0.0, 0.0) if False else None
    else:
        rect_h(K.walls, sa, WO, sb, TS1, top, False, K.pi('white'))
        # guard across the well and the lane that does not go on
        t = t_l + 0.05
        for y in (0.92, 0.62, 0.32):
            K.x.cyl((sa, t, z + y), (r2, t, z + y), 0.024 if y > 0.9 else 0.010, mat=inox, seg=10)
        n = max(3, round((r2 - sa) / 0.14))
        for i in range(1, n + 1):
            a = sa + (r2 - sa) * i / n
            K.x.cyl((a, t, z), (a, t, z + 0.92), 0.021 if i == n else 0.010, mat=inox, seg=8)
        _lamp(K, mid, TS1 - 0.75, top)
        _lamp(K, mid, WO + 1.6, top)
    # low exit sign beside the opening
    pic(K, 'tin_exit', 'x', TS1 - 0.004, -1, open_c + open_w / 2 + 0.24, 0.15, z + 0.30, z + 0.43)


def _lamp(K, s, t, z, p=13.0):
    K.x.cyl((s, t, z - 0.06), (s, t, z), 0.17, mat=xi('pvc'), seg=20)
    K.x.cyl((s, t, z - 0.065), (s, t, z - 0.059), 0.15, mat=xi('lamp'), seg=20)
    area_light(K.C, PRE, (s, t, z - 0.08), 0.3, 0.3, p, disk=True)


# ------------------------------------------------------------------ entrance halls, the water room
def hall2(K, c, z):
    """The 2号's entrance hall (GUESS): one bay, open to the corridor; the porter's window, a notice board, a mirror."""
    s0, s1 = c - H, c + H
    zc = z + RZ
    w = 1.80
    B = [(0.0, STONE, 'dorm_stone'), (STONE, 99, 'dorm_plaster')]
    tiled(K, 'dorm_floor', s0, WO, s1, TS1, z, 1.7, c, TC)
    rect_h(K.walls, s0, WO, s1, TS1, zc, False, K.pi('ceil'))
    pw = (3.05, 4.25)                                            # the porter's window
    wall_face(K, 'y', s0, 1, WO, TS1, z, zc, [], B, z)
    wall_face(K, 'y', s1, -1, WO, TS1, z, zc, [], B, z)
    wall_face(K, 'x', WO, 1, s0, s1, z, zc, [(c - w / 2, c + w / 2, z, z + 2.45)], B, z)
    wall_face(K, 'x', TS1, -1, s0, s1, z, zc, [(c - 1.2, c + 1.2, z, z + 2.4)], B, z)
    doorway(K, c, z, 's', 2.4, 2.4, frame=False)
    f = 0.05
    for q in ((pw[0], pw[1], 1.0, 1.05), (pw[0], pw[1], 1.95, 2.0), (pw[0], pw[0] + f, 1.05, 1.95), (pw[1] - f, pw[1], 1.05, 1.95),
              ((pw[0] + pw[1]) / 2 - 0.02, (pw[0] + pw[1]) / 2 + 0.02, 1.05, 1.95)):
        hbox(K.x, s1 - 0.045, q[0], z + q[2], s1, q[1], z + q[3], xi('alu'))
    hbox(K.x, s1 - 0.02, pw[0] + f, z + 1.05, s1, pw[1] - f, z + 1.95, xi('glass'))
    hbox(K.x, s1 - 0.26, pw[0] - 0.06, z + 0.96, s1, pw[1] + 0.06, z + 1.0, xi('sill'))
    hbox(K.x, s0, 2.3, z + 1.15, s0 + 0.03, 4.5, z + 2.15, xi('alu'))                       # notice board, blank
    hbox(K.x, s0 + 0.03, 2.35, z + 1.20, s0 + 0.034, 4.45, z + 2.10, xi('quilt1'))
    hbox(K.x, c - 0.85, WO + 0.15, z, c + 0.85, WO + 1.25, z + 0.012, xi('black'))             # door mat
    for t in (1.9, 4.2):
        _lamp(K, c, t, zc, 22.0)


def hall1(K, S, z, water):
    """The 1号's bay beside the stair: the hall behind the small door; upstairs (water) the water room with its slim window."""
    s0, s1 = S['hall']
    c, w, y0, y1 = S['hall_win']
    m = (s0 + s1) / 2
    zc = z + 2.70
    ow = 1.0 if water else 1.6
    B = [(0.0, 2.0, 'wtile'), (2.0, 99, 'white')] if water else [(0.0, STONE, 'dorm_stone'), (STONE, 99, 'dorm_plaster')]
    if water:
        rect_h(K.det['floor_grey'], s0, WO, s1, TS1, z, True)
        hs = [(c - w / 2, c + w / 2, z + y0, z + y1)]
        _window_in(K, c, z, w, y0, y1)
    else:
        tiled(K, 'dorm_floor', s0, WO, s1, TS1, z, 1.7, m, TC)
        hs = [(c - 0.53, c + 0.53, z, z + 2.2)]
    rect_h(K.walls, s0, WO, s1, TS1, zc, False, K.pi('ceil'))
    wall_face(K, 'y', s0, 1, WO, TS1, z, zc, [], B, z)
    wall_face(K, 'y', s1, -1, WO, TS1, z, zc, [], B, z)
    wall_face(K, 'x', WO, 1, s0, s1, z, zc, hs, B, z)
    wall_face(K, 'x', TS1, -1, s0, s1, z, zc, [(m - ow / 2, m + ow / 2, z, z + (2.1 if water else 2.3))], B, z)
    doorway(K, m, z, 's', ow, 2.1 if water else 2.3, frame=False)
    if water:                                                    # two boilers with their taps, a long trough, a mop sink
        for i in range(2):
            t = WO + 1.0 + i * 0.95
            hbox(K.x, s1 - 0.42, t - 0.36, z + 0.62, s1 - 0.004, t + 0.36, z + 1.72, xi('inox'))
            hbox(K.x, s1 - 0.426, t - 0.28, z + 1.40, s1 - 0.42, t + 0.28, z + 1.62, xi('black'))
            for e in (-0.18, 0.0, 0.18):
                K.x.cyl((s1 - 0.42, t + e, z + 0.98), (s1 - 0.52, t + e, z + 0.98), 0.012, mat=xi('brass'), seg=8)
                K.x.cyl((s1 - 0.51, t + e, z + 0.98), (s1 - 0.51, t + e, z + 0.92), 0.010, mat=xi('brass'), seg=8)
                hbox(K.x, s1 - 0.50, t + e - 0.02, z + 0.99, s1 - 0.46, t + e + 0.02, z + 1.02, xi('red'))
            hbox(K.x, s1 - 0.58, t - 0.40, z + 0.46, s1 - 0.004, t + 0.40, z + 0.54, xi('inox'))
            for e in (-0.36, 0.36):
                hbox(K.x, s1 - 0.54, t + e - 0.015, z, s1 - 0.51, t + e + 0.015, z + 0.46, xi('inox'))
        TI._mop_sink(K, dict(axis='y', c=s0, n=1), WO + 1.0, WO + 1.7, z)
        TI._drain(K, m, WO + 1.6, z)
    else:
        hbox(K.x, s1 - 0.03, 2.2, z + 1.15, s1, 4.0, z + 2.1, xi('alu'))                     # notice board, blank
        hbox(K.x, s1 - 0.034, 2.25, z + 1.20, s1 - 0.03, 3.95, z + 2.05, xi('quilt1'))
        hbox(K.x, c - 0.5, WO + 0.15, z, c + 0.6, WO + 1.0, z + 0.012, xi('black'))
    for t in (1.7, 4.2):
        _lamp(K, m, t, zc, 11.0)


# ------------------------------------------------------------------ putting it together
def _openings(S, k):
    """The corridor's openings on floor k: south, north."""
    out = []
    for row in ('south', 'north'):
        q = []
        for c, kind in S[row]:
            if kind == 's':
                q.append((c, 1.6, 2.3, 'o'))
            elif kind == 'w':
                q.append((c, 1.0, 2.1, 'o'))
            elif kind == 'e' and k == 0:
                q.append((c, 2.4, 2.4, 'o'))
            else:
                q.append((c, *DOOR, 'd'))
        out.append(q)
    if 'shaft' in S:
        a, b = S['shaft']
        for q in out:
            q.append(((a + b) / 2, 1.16, 2.25, 'x'))
    else:
        s0, s1 = S['hall']
        out[0].append(((s0 + s1) / 2, 1.6 if k == 0 else 1.0, 2.3 if k == 0 else 2.1, 'o'))
        out[1].append((1.35, 1.16, 2.25, 'x'))
    return out


def _block(mb, S, k, seen):
    """Dark-free stand-ins behind the doorways nobody modelled at this place (they only keep the light right while baking)."""
    z = S['z'][k]
    for row, t in zip(_openings(S, k), (MS - 0.02, MN + 0.02)):
        for c, w, h, kind in row:
            if kind != 'x' and (round(c, 2), t < 5.9) not in seen:
                hbox(mb, c - w / 2 - 0.05, t - 0.004, z - 0.05, c + w / 2 + 0.05, t + 0.004, z + h + 0.05, 0)


def build(M, C, CB):
    """C: collection dorm_in (baked on its own); CB: dorm_block (only casts shadows in that bake, never exported)."""
    T, X, D_ = _materials(M)
    D2, D1 = DP.D2, DP.D1
    F = {'2': D2['fr'], '1': D1['fr']}
    F['2N'], F['1N'] = turned(F['2']), turned(F['1'])
    K = {}

    def kit(f):                                                 # one after the other: each moves what it built into its frame
        K[f] = DKit(T, X, D_, C, f)
        return K[f]
    mods, L2, L1 = {}, F['2'].L, F['1'].L
    e2, t2, t1 = round(L2 - WO, 3), 3, 2                       # typical floors: the 2号's 4th, the 1号's 3rd
    n2 = lambda c: round(L2 - c, 3)
    z2, z1 = D2['z'], D1['z']

    def box(name, f, *bs):
        mods[name] = dict(f=f, b=[[round(v, 3) for v in b] for b in bs])
    # ---- the 2号
    k2 = kit('2')
    es = 52.30
    for name, k in (('c2', t2), ('g2', 0)):
        so, no = _openings(D2, k)
        corridor(k2, D2, k, WO, es, so, no, ends=('win', None))
        box(name, '2', [0, MS, z2[k] - 0.2, es, MN, z2[k] + 3.0])
    ec = next(c for c, q in D2['south'] if q == 'e')
    hall2(k2, ec, z2[0])
    mods['g2']['b'].append([ec - 1.8, 0.0, z2[0] - 0.2, ec + 1.8, MS, z2[0] + 3.0])
    for name, k, kind in (('x2s', t2, 'wall'), ('x2w', 6, 'win')):
        z = z2[k]
        for t, sd in ((TC0, 1), (TC1, -1)):
            wall_face(k2, 'x', t, sd, es, e2, z, z + CZ + 0.02, [], [(0.0, STONE, 'dorm_stone'), (STONE, 99, 'dorm_plaster')], z)
        tiled(k2, 'dorm_floor', es, TC0, e2, TC1, z, 1.7, 0.0, TC)
        tiled(k2, 'tin_ceil', es, TC0, e2, TC1, z + CZ, 2.4, 0.0, TC - 0.3, up=False)
        _corridor_end(k2, e2, -1, z, kind)
        box(name, '2', [es, MS, z - 0.2, L2 + 0.5, MN, z + 3.0])
        if kind == 'win':
            area_light(C, PRE, (es - 0.4, TC, z + CZ - 0.05), 0.5, 0.5, 8.0)
    crs = D2['south'][1][0]
    crb = [c for c, q in D2['south'] if q == 'b'][1]
    cws = next(c for c, q in D2['south'] if q == 'w')
    room(k2, crs, z2[t2], tag='s')
    box('rs', '2', [crs - 1.75, 0, z2[t2] - 0.2, crs + 1.75, MS, z2[t2] + 3.0])
    out = D2['bay'][2]
    room(k2, crb, z2[t2], tw=WO - out, win=WIN_B, tag='b')
    box('rb', '2', [crb - 1.75, -out, z2[t2] - 0.2, crb + 1.75, MS, z2[t2] + 3.0])
    wet(k2, cws, z2[t2], D2['win_w'], 's')
    box('ws', '2', [cws - 1.75, 0, z2[t2] - 0.2, cws + 1.75, MS, z2[t2] + 3.0])
    seats = {'rs': [], 'rb': []}
    for q in k2.seats:
        seats['rs' if abs(q[0] - crs) < 2 else 'rb'].append(q)
    k2.done(matrix(F['2']))
    kn = kit('2N')
    crn = n2(D2['north'][2][0])
    cwn = n2(next(c for c, q in D2['north'] if q == 'w'))
    room(kn, crn, z2[t2], tag='n')
    box('rn', '2N', [crn - 1.75, 0, z2[t2] - 0.2, crn + 1.75, MS, z2[t2] + 3.0])
    seats['rn'] = list(kn.seats)
    wet(kn, cwn, z2[t2], WIN[0], 'n')
    box('wn', '2N', [cwn - 1.75, 0, z2[t2] - 0.2, cwn + 1.75, MS, z2[t2] + 3.0])
    st2 = [n2(c) for c, q in D2['north'] if q == 's']
    fh = 3.29
    for name, k, kind in (('s2g', 0, 'g'), ('s2', t2, 'm'), ('s2t', 7, 't')):
        c = st2[0]
        stair(kn, c - H, c + H, z2[k], fh, kind, c, 1.6)
        box(name, '2N', [c - 1.75, 0, z2[k] - 0.2, c + 1.75, MS, z2[k] + fh + 1.6])
    kn.done(matrix(F['2N']))
    # ---- the 1号
    k1 = kit('1')
    for name, k in (('c1', t1), ('g1', 0)):
        so, no = _openings(D1, k)
        corridor(k1, D1, k, WO, round(L1 - WO, 3), so, no, ends=('wall', 'win'))
        box(name, '1', [0, MS, z1[k] - 0.2, L1 + 0.5, MN, z1[k] + 2.85],
            [D1['hall'][0] - 0.05, 0, z1[k] - 0.2, D1['hall'][1] + 0.05, MS, z1[k] + 2.85])
        hall1(k1, D1, z1[k], k > 0)
    sa, sb = max(WO, D1['stair'][0]), D1['stair'][1]
    for name, k, kind in (('s1g', 0, 'g'), ('s1', t1, 'm'), ('s1t', 4, 't')):
        stair(k1, sa, sb, z1[k], 3.10, kind, D1['south'][0][0], 1.6)
        box(name, '1', [0, 0, z1[k] - 0.2, D1['stair'][1] + 0.07, MS, z1[k] + 3.10 + 1.6])
    k1.done(matrix(F['1']))
    # ---- where everything goes: [module, frame, ds, dt, dz, floor]
    place = []
    org = {'rs': (crs, z2[t2]), 'rb': (crb, z2[t2]), 'rn': (crn, z2[t2]), 'ws': (cws, z2[t2]), 'wn': (cwn, z2[t2])}

    def put(name, f, c, z, k):
        o = org.get(name)
        place.append([name, f, round(c - o[0], 3), 0.0, round(z - o[1], 3), k])
    for S, f in ((D2, '2'), (D1, '1')):
        two = f == '2'
        L_ = F[f].L
        typ = t2 if two else t1
        for k in range(S['floors']):
            z = S['z'][k]
            place.append([('g' if k == 0 else 'c') + f, f, 0.0, 0.0, 0.0 if k == 0 else round(z - S['z'][typ], 3), k])
            if two:
                q = 'x2s' if k < 5 else 'x2w'
                place.append([q, f, 0.0, 0.0, round(z - S['z'][t2 if k < 5 else 6], 3), k])
            for c, q in S['south']:
                if q == 's' or q == 'e' and k == 0:
                    continue
                put({'r': 'rs', 'e': 'rs', 'b': 'rb', 'w': 'ws'}[q], f, c, z, k)
            for c, q in S['north']:
                if q != 's':
                    put({'r': 'rn', 'w': 'wn'}[q], f + 'N', L_ - c, z, k)
            last = S['floors'] - 1
            kind = 'g' if k == 0 else 't' if k == last else ''
            zc = S['z'][0 if k == 0 else last if k == last else typ]
            for c in (st2 if two else [None]):
                ds = round(c - st2[0], 3) if two else 0.0
                place.append([f's{f}{kind}', '2N' if two else '1', ds, 0.0, round(z - zc, 3), k])
    # ---- stand-ins behind the open doorways of the places that are baked
    for S, f, ks in ((D2, '2', (t2, 0)), (D1, '1', (t1, 0))):
        mb = MB(f'dorm_block_{f}', [T['white']], CB)
        for k in ks:
            seen = set()
            if k == t2 and f == '2':
                seen = {(round(crs, 2), True), (round(crb, 2), True), (round(cws, 2), True), (round(D2['north'][2][0], 2), False),
                        (round(D2['north'][8][0], 2), False), (round(D2['north'][0][0], 2), False)}
            elif f == '2':
                seen = {(round(ec, 2), True), (round(D2['north'][0][0], 2), False)}
            else:
                seen = {(round(D1['south'][0][0], 2), True), (round(sum(D1['hall']) / 2, 2), True)}
            _block(mb, S, k, seen)
        for k in ks + ((7,) if f == '2' else (4,)):               # over and under the stairs' open storeys
            c = L2 - st2[0] if f == '2' else (sa + sb) / 2
            t = (TN := DP.TN0, D) if f == '2' else (0.0, TS1)
            for y in ((S['z'][k] - 1.75,) if k else ()) + ((S['z'][k] + (fh if f == '2' else 3.1) + 1.4,) if k < S['floors'] - 1 else ()):
                hbox(mb, c - 1.9, t[0], y - 0.01, c + 1.9, t[1], y, 0)
        ob = mb.finish(recalc=False)
        if ob:
            ob.matrix_world = matrix(F[f])
    glass_from_inside()
    sc = bpy.context.scene
    sc['dorm'] = json.dumps(dict(
        frames={k: [round(f.o[0], 4), round(f.o[1], 4), round(f.e[0], 7), round(f.e[1], 7)] for k, f in F.items()},
        mods=mods, place=place, seats=seats, floors={'2': z2, '1': z1}, L={'2': round(L2, 3), '1': round(L1, 3)}, D=D))
    print(f'[dorm_in] {len(mods)} modules, {len(place)} places, {sum(p[0] in ("rs", "rn", "rb") for p in place)} rooms')


def glass_from_inside():
    """The dormitories' outer panes (and the curtains one sees behind them from the street) let light and the view through from
    the back, as in the 教学楼."""
    made = {}
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or not ob.name.startswith(('wuc_dorm', 'door_dorm1', 'door_dorm2')):
            continue
        for i, m in enumerate(ob.data.materials):
            k = m.name.split('.')[0]
            if m.name.endswith('.in') or k not in ('glass_dark', 'wuc_pane_light', 'wuc_pane_blue'):
                continue
            if k not in made:
                made[k] = bpy.data.materials.get(k + '.in') or see_through(m, k + '.in')
            ob.data.materials[i] = made[k]


def see_through(m, name):
    m2 = m.copy()
    m2.name = name
    nt = m2.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    src = out.inputs['Surface'].links[0].from_socket
    geo, tr, mix = (nt.nodes.new(k) for k in ('ShaderNodeNewGeometry', 'ShaderNodeBsdfTransparent', 'ShaderNodeMixShader'))
    nt.links.new(geo.outputs['Backfacing'], mix.inputs['Fac'])
    nt.links.new(src, mix.inputs[1])
    nt.links.new(tr.outputs['BSDF'], mix.inputs[2])
    nt.links.new(mix.outputs['Shader'], out.inputs['Surface'])
    return m2
