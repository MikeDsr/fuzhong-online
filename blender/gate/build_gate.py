"""校门 (school main gate) — procedural model, built from reference photos in refs/gate/.

Run headless:
  blender -b --factory-startup -P blender/gate/build_gate.py -- --cams p5,p2,hero --samples 128 --scale 100
Outputs go to out/gate/.
"""
import os
import sys
import math
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import importlib
import cbuild
importlib.reload(cbuild)
from cbuild import (MB, HipRoof, mat, wall, collection, clear_scene, frange, centered, tube_curve,
                    text_obj, cedar, bush_tree, daylight, camera, setup_cycles)
import bpy
from mathutils import Vector, Matrix

OUT = os.path.join(ROOT, 'out', 'gate')
FONT_TITLE = r'C:\Windows\Fonts\STXINGKA.TTF'   # 华文行楷 — brush style like the plaque
FONT_SANS = r'C:\Windows\Fonts\simhei.ttf'

# ------------------------------------------------------------------ dimensions (m)
OPEN = 2.45                 # half width of the vehicle opening
IP = (2.45, 3.20)           # inner pillar |x| range
LT = (3.20, 5.45)           # lattice panel |x| range
OPL = (5.45, 6.05)          # outer pilaster |x| range
EDGE = OPL[1]               # half width of the gate body
SHIFT = EDGE - 4.90         # how far the side buildings moved out vs. v1
BASE = 1.45                 # black granite skirt height
LAT_Z0, CELL, ROWS, COLS = 1.50, 0.45, 8, 4
OPEN_TOP = 4.90
WALL_TOP = 6.60


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    o = {'cams': 'p5,hero', 'samples': 128, 'scale': 100, 'export': True, 'exposure': 0.0}
    i = 0
    while i < len(a):
        k = a[i]
        if k == '--cams':
            o['cams'] = a[i + 1]; i += 1
        elif k == '--samples':
            o['samples'] = int(a[i + 1]); i += 1
        elif k == '--scale':
            o['scale'] = int(a[i + 1]); i += 1
        elif k == '--exposure':
            o['exposure'] = float(a[i + 1]); i += 1
        elif k == '--noexport':
            o['export'] = False
        i += 1
    return o


def materials():
    M = {}
    M['white'] = mat('white_paint', (0.78, 0.77, 0.74), rough=0.6, var=0.5, var_scale=2.0, dark=0.86,
                     bump=0.12, bump_scale=80)
    M['plaque'] = mat('plaque', (0.80, 0.79, 0.75), rough=0.45, var=0.3, var_scale=3, dark=0.9)
    M['granite'] = mat('black_granite', (0.012, 0.012, 0.014), rough=0.22, spec=0.35, var=0.7, var_scale=45,
                       dark=2.6, rough_var=0.06)
    M['tile'] = mat('green_glaze', (0.045, 0.07, 0.058), rough=0.3, var=0.6, var_scale=1.2, dark=0.6,
                    rough_var=0.12, coat=0.1)
    M['tile_dark'] = mat('green_glaze_dark', (0.025, 0.045, 0.038), rough=0.5, var=0.5, var_scale=2, dark=0.6)
    M['soffit'] = mat('soffit_white', (0.74, 0.74, 0.71), rough=0.7, var=0.4, var_scale=3, dark=0.85)
    M['red'] = mat('red_text', (0.50, 0.025, 0.02), rough=0.45)
    M['iron'] = mat('iron_black', (0.012, 0.012, 0.013), metal=0.4, rough=0.45, var=0.4, var_scale=8, dark=2.0)
    M['orange'] = mat('cap_orange', (0.85, 0.22, 0.02), rough=0.5)
    M['asphalt'] = mat('asphalt', (0.07, 0.07, 0.072), rough=0.88, var=0.6, var_scale=1.5, dark=0.7,
                       bump=0.25, bump_scale=220)
    M['concrete'] = mat('concrete', (0.24, 0.235, 0.22), rough=0.85, var=0.5, var_scale=0.8, dark=0.75,
                        bump=0.15, bump_scale=150)
    M['yellow'] = mat('yellow_paint', (0.70, 0.45, 0.02), rough=0.7, var=0.5, var_scale=4, dark=0.7)
    M['stone'] = mat('granite_light', (0.42, 0.41, 0.39), rough=0.6, var=0.8, var_scale=70, dark=0.55,
                     bump=0.08, bump_scale=120)
    M['glass'] = mat('glass_dark', (0.02, 0.03, 0.035), rough=0.05, spec=0.9)
    M['frame'] = mat('door_frame', (0.05, 0.08, 0.12), metal=0.3, rough=0.4)
    M['blue'] = mat('sign_blue', (0.01, 0.10, 0.42), rough=0.35)
    M['signwhite'] = mat('sign_white', (0.9, 0.9, 0.9), rough=0.4)
    M['foliage'] = mat('foliage', (0.018, 0.04, 0.016), rough=0.8, var=0.7, var_scale=2.5, dark=0.6,
                       bump=0.6, bump_scale=30)
    M['bark'] = mat('bark', (0.07, 0.045, 0.03), rough=0.9, bump=0.4, bump_scale=20)
    M['bldg'] = mat('building_white', (0.62, 0.60, 0.56), rough=0.7, var=0.5, var_scale=0.5, dark=0.85)
    M['bldg_glass'] = mat('building_glass', (0.015, 0.025, 0.03), rough=0.15, spec=0.6)
    M['green_glass'] = mat('stair_glass', (0.06, 0.22, 0.18), rough=0.1, spec=0.8)
    M['cable'] = mat('cable', (0.01, 0.01, 0.01), rough=0.6)
    M['clearglass'] = mat('clear_glass', (0.85, 0.92, 0.9), rough=0.02, transmission=1.0)
    M['lamp'] = mat('ceiling_lamp', (0.9, 0.9, 0.9), rough=0.5, emit=12.0, emit_color=(1.0, 0.95, 0.85))
    M['floortile'] = mat('floor_tile', (0.48, 0.46, 0.42), rough=0.25, var=0.4, var_scale=6, dark=0.85)
    M['desk'] = mat('desk_laminate', (0.35, 0.22, 0.12), rough=0.4)
    M['metalgray'] = mat('metal_gray', (0.35, 0.36, 0.37), metal=0.6, rough=0.4)
    M['screen'] = mat('screen', (0.01, 0.012, 0.015), rough=0.1, emit=1.5, emit_color=(0.25, 0.35, 0.5))
    M['bluebottle'] = mat('water_bottle', (0.2, 0.45, 0.8), rough=0.1, transmission=0.6)
    M['roofgray'] = mat('roof_membrane', (0.12, 0.12, 0.12), rough=0.9, var=0.5, var_scale=2)
    return M


# ------------------------------------------------------------------ parts
def lattice_panel(mb, x0, x1, z0, cols, rows, cell, y0=-0.24, y1=0.24):
    """回纹 pierced lattice (花格): grid frame + interlocking hook bars in each cell."""
    tf, tb = 0.11, 0.095
    cw = (x1 - x0) / cols
    z1 = z0 + rows * cell
    for i in range(cols + 1):
        x = x0 + i * cw
        mb.box(max(x0, x - tf / 2), y0, z0, min(x1, x + tf / 2), y1, z1)
    for j in range(rows + 1):
        z = z0 + j * cell
        mb.box(x0, y0, max(z0, z - tf / 2), x1, y1, min(z1, z + tf / 2))
    for i in range(cols):
        for j in range(rows):
            ax, az = x0 + i * cw + tf / 2, z0 + j * cell + tf / 2
            w, h = cw - tf, cell - tf

            def R(u0, v0, u1, v1):
                mb.box(ax + u0 * w, y0 + 0.01, az + v0 * h, ax + u1 * w, y1 - 0.01, az + v1 * h)
            tu, tv = tb / w, tb / h
            R(0.0, 0.64, 0.70, 0.64 + tv)          # top tongue from left
            R(0.70 - tu, 0.40, 0.70, 0.64 + tv)    # hook down
            R(0.30, 0.36 - tv, 1.0, 0.36)          # bottom tongue from right
            R(0.30, 0.36 - tv, 0.30 + tu, 0.60)    # hook up


def build_gate(M, C):
    white = MB('gate_white', M['white'], C)
    base = MB('gate_base', M['granite'], C)
    lat = MB('gate_lattice', M['white'], C)
    for s in (-1, 1):
        def X(a, b):
            return (min(s * a, s * b), max(s * a, s * b))
        # outer pilaster
        x0, x1 = X(*OPL)
        base.box(x0 - 0.02, -0.47, 0, x1 + 0.02, 0.47, BASE)
        white.box(x0, -0.45, BASE, x1, 0.45, WALL_TOP)
        # inner pillar (deeper) + capital
        x0, x1 = X(*IP)
        base.box(x0 - 0.02, -0.52, 0, x1 + 0.02, 0.52, BASE)
        white.box(x0, -0.5, BASE, x1, 0.5, WALL_TOP)
        white.box(x0 - 0.05, -0.55, WALL_TOP - 0.35, x1 + 0.05, 0.55, WALL_TOP - 0.25)
        # lattice wall
        x0, x1 = X(*LT)
        base.box(x0, -0.27, 0, x1, 0.27, BASE)
        white.box(x0, -0.27, BASE, x1, 0.27, LAT_Z0)
        lattice_panel(lat, x0, x1, LAT_Z0, COLS, ROWS, CELL)
        white.box(x0, -0.25, LAT_Z0 + ROWS * CELL, x1, 0.25, WALL_TOP)
        # wall lamps on the inner pillar
        xl = s * (IP[0] + IP[1]) / 2
        white.box(xl - 0.09, -0.62, 3.25, xl + 0.09, -0.5, 3.6)
    # wall above the opening + plaque
    white.box(-OPEN, -0.45, OPEN_TOP, OPEN, 0.45, WALL_TOP)
    white.box(-OPEN, -0.47, OPEN_TOP, OPEN, 0.47, OPEN_TOP + 0.08)
    plq = MB('plaque', [M['plaque'], M['white']], C)
    pw = OPEN - 0.1
    plq.box(-pw + 0.05, -0.47, 5.0, pw - 0.05, -0.45, 5.86)
    for (a, b, c, d) in ((-pw, 5.0, pw, 5.06), (-pw, 5.8, pw, 5.86), (-pw, 5.0, -pw + 0.06, 5.86),
                         (pw - 0.06, 5.0, pw, 5.86)):
        plq.box(a, -0.5, b, c, -0.45, d, mat=1)
    plq.finish(bevel=0.006, seg=1)
    t = text_obj('plaque_text', '西北师范大学附属中学', FONT_TITLE, 0.5, (0, -0.475, 5.43),
                 (math.radians(90), 0, 0), M['red'], C, extrude=0.008)
    bpy.context.view_layer.update()
    t.data.size *= (2 * pw - 0.45) / max(t.dimensions.x, 1e-3)     # fit the plaque width
    # architrave
    white.box(-EDGE - 0.1, -0.55, WALL_TOP, EDGE + 0.1, 0.55, WALL_TOP + 0.2)
    white.box(-EDGE - 0.15, -0.6, WALL_TOP + 0.2, EDGE + 0.15, 0.6, WALL_TOP + 0.32)
    base.finish(bevel=0.008, seg=1)
    lat.finish(bevel=0.008, seg=1)

    roof = HipRoof('gate_roof', C, M, cx=0, cy=0, hx=EDGE + 1.5, hy=1.85, ze=7.2, rise=2.0, k1=0.3,
                   lift=0.42, ext=0.22, rc=2.6, wall_hx=EDGE + 0.15, wall_hy=0.6,
                   ridge_h=0.5, ridge_w=0.32, chiwen_h=0.85)
    roof.build()
    roof.fill_prism(white, -EDGE - 0.1, EDGE + 0.1, -0.55, 0.55, WALL_TOP + 0.3)
    white.finish(bevel=0.012, seg=2)


def build_retractable_gate(M, C):
    g = MB('retract_gate', [M['iron'], M['orange']], C)
    xs = frange(-OPEN + 0.09, OPEN - 0.5, 0.24)
    for x in xs:
        g.box(x - 0.018, -0.04, 0.1, x + 0.018, 0.04, 1.55)
        g.box(x - 0.03, -0.03, 1.55, x + 0.03, 0.03, 1.62, mat=1)
        g.cyl((x, -0.05, 0.05), (x, 0.05, 0.05), 0.05, seg=10)
    for xa, xb in zip(xs, xs[1:]):
        for z0, z1 in ((0.2, 0.86), (0.86, 1.5)):
            g.bar((xa, 0, z0), (xb, 0, z1), 0.02, 0.02)
            g.bar((xa, 0, z1), (xb, 0, z0), 0.02, 0.02)
    g.box(-OPEN + 0.05, -0.03, 1.4, xs[-1], 0.03, 1.44)
    g.box(OPEN - 0.45, -0.15, 0.05, OPEN - 0.05, 0.15, 1.5)          # motor housing
    g.finish()


def build_guardhouse(M, C, gate_open=0.0):
    """Guard house (保安室) + pedestrian entrance, left of the main gate.

    Plan (looking from the street, +Y = into campus):
      - front: iron pedestrian gate between PX0..PX1, under the small tiled roof
      - behind the gate: a covered vestibule; straight ahead is the guard room's glass door
      - the guard room wraps the vestibule on the LEFT and BEHIND (L-shape, extends back)
      - to enter campus you turn RIGHT, exiting behind the main gate's left pier
    gate_open: 0 = closed (as in the photos) .. 1 = fully open.
    """
    E = EDGE
    PX0, PX1 = -E - 2.6, -E - 0.4      # vestibule x range (2.2 m wide)
    GX0 = -E - 5.7                      # guard room left end
    VB = 2.6                            # vestibule back wall (guard room starts here)
    GB = 5.0                            # guard room back
    ZW, T = 3.6, 0.24                   # wall height, wall thickness
    w = MB('guard_white', M['white'], C)
    b = MB('guard_base', M['granite'], C)

    # ---- small wall pier between vestibule and main gate (front part only)
    w.box(PX1, -0.3, 0, -E, 0.5, 3.9)
    b.box(PX1, -0.33, 0, -E, 0.5, 0.9)
    b.box(PX1 - 0.03, -0.3, 0, PX1, 0.5, 0.9)
    # column carrying the vestibule ceiling at the campus-side corner
    w.box(-E - 0.3, VB - 0.3, 0, -E, VB, ZW)
    b.box(-E - 0.33, VB - 0.33, 0, -E + 0.03, VB + 0.03, 0.6)

    # ---- guard room walls (L-shaped), with openings
    win_pass = (0.25, 1.85, 0.95, 2.2)              # service window onto the vestibule
    door_back = (PX0 + 0.35, PX0 + 1.35, 0.0, 2.3)  # glass door straight ahead when entering
    wall(w, 'x', -0.3, -0.3 + T, GX0, PX0, 0, ZW)                                   # street facade
    wall(w, 'y', GX0, GX0 + T, -0.3, GB, 0, ZW, holes=[(1.6, 3.2, 0.95, 2.2)])     # left wall
    wall(w, 'y', PX0 - T, PX0, -0.3, VB + T, 0, ZW, holes=[win_pass])               # vestibule-left wall
    wall(w, 'x', VB, VB + T, PX0 - T, PX1, 0, ZW, holes=[door_back])                # vestibule-back wall
    wall(w, 'y', PX1 - T, PX1, VB, GB, 0, ZW, holes=[(3.2, 4.4, 0.95, 2.2)])        # campus-side wall
    wall(w, 'x', GB - T, GB, GX0, PX1, 0, ZW,
         holes=[(GX0 + 1.0, GX0 + 2.4, 0.95, 2.2), (PX0 - 0.6, PX0 + 0.8, 0.95, 2.2)])  # back wall
    # granite skirting on exterior faces
    for x0, y0, x1, y1 in ((GX0, -0.33, PX0, -0.3), (GX0 - 0.03, -0.3, GX0, GB),
                           (PX0, -0.3, PX0 + 0.03, VB), (PX0, VB - 0.03, PX1, VB),
                           (PX1, VB, PX1 + 0.03, GB), (GX0, GB, PX1, GB + 0.03)):
        if (x0, y0) == (PX0, VB - 0.03):
            for a, c in ((PX0, door_back[0]), (door_back[1], PX1)):
                b.box(a, y0, 0, c, y1, 0.9)
            continue
        b.box(x0, y0, 0, x1, y1, 0.9)
    # ceilings / roofs
    w.box(PX0, -0.3, 3.4, -E, 1.6, 3.86)        # vestibule ceiling under the tiled roof
    w.box(PX0 - T, 1.6, 3.4, -E, VB + T, 3.6)   # vestibule ceiling, rear part
    w.box(GX0, -0.3, ZW, PX0, 1.6, 3.86)        # top band of the front block, under tiled roof
    flat = MB('guard_flatroof', [M['roofgray'], M['white']], C)
    flat.box(GX0, 1.6, ZW, PX1, GB, ZW + 0.12)
    for x0, y0, x1, y1 in ((GX0, 1.6, GX0 + 0.15, GB), (PX1 - 0.15, VB, PX1, GB),
                           (GX0, GB - 0.15, PX1, GB), (PX0, VB, PX1, VB + 0.15)):
        flat.box(x0, y0, ZW, x1, y1, ZW + 0.45, mat=1)
    flat.finish(bevel=0.008, seg=1)
    # interior floor + ceiling
    inner = MB('guard_interior', [M['floortile'], M['white'], M['lamp']], C)
    for x0, y0, x1, y1 in ((GX0 + T, -0.3 + T, PX0 - T, GB - T), (PX0 - T, VB + T, PX1 - T, GB - T)):
        inner.box(x0, y0, 0.0, x1, y1, 0.02)
        inner.box(x0, y0, 3.12, x1, y1, ZW, mat=1)
    for cx, cy in ((GX0 + 1.6, 1.2), (GX0 + 1.6, 3.6), (PX0 + 0.5, 3.8)):
        inner.box(cx - 0.3, cy - 0.3, 3.1, cx + 0.3, cy + 0.3, 3.12, mat=2)
    inner.finish()
    b.finish(bevel=0.004, seg=1)

    # ---- glazing: service window, back door, other windows
    gl = MB('guard_glass', [M['clearglass'], M['frame']], C)

    def window(axis, t, a0, a1, z0, z1, mull=True):
        def BX(p0, p1, q0, q1, d0, d1, m):
            if axis == 'x':
                gl.box(p0, t + d0, q0, p1, t + d1, q1, m)
            else:
                gl.box(t + d0, p0, q0, t + d1, p1, q1, m)
        BX(a0, a1, z0, z1, -0.006, 0.006, 0)
        f = 0.05
        BX(a0, a1, z0, z0 + f, -0.04, 0.04, 1)
        BX(a0, a1, z1 - f, z1, -0.04, 0.04, 1)
        BX(a0, a0 + f, z0, z1, -0.04, 0.04, 1)
        BX(a1 - f, a1, z0, z1, -0.04, 0.04, 1)
        if mull:
            m = (a0 + a1) / 2
            BX(m - 0.025, m + 0.025, z0, z1, -0.035, 0.035, 1)
    window('y', PX0 - T / 2, *win_pass)
    gl.box(PX0 - 0.02, win_pass[0], win_pass[2] - 0.04, PX0 + 0.25, win_pass[1], win_pass[2])  # sill counter
    window('y', GX0 + T / 2, 1.6, 3.2, 0.95, 2.2)
    window('y', PX1 - T / 2, 3.2, 4.4, 0.95, 2.2)
    window('x', GB - T / 2, GX0 + 1.0, GX0 + 2.4, 0.95, 2.2)
    window('x', GB - T / 2, PX0 - 0.6, PX0 + 0.8, 0.95, 2.2)
    # glass door (double leaf with handles)
    window('x', VB + T / 2, door_back[0], door_back[1], 0.0, 2.3)
    for hx in (door_back[0] + 0.45, door_back[0] + 0.55):
        gl.box(hx - 0.012, VB - 0.06, 0.9, hx + 0.012, VB - 0.03, 1.3, 1)
    gl.finish()

    # ---- interior furniture
    fu = MB('guard_furniture', [M['desk'], M['metalgray'], M['screen'], M['iron'], M['bluebottle']], C)
    dx0, dx1 = PX0 - T - 0.7, PX0 - T                     # desk along the service window
    fu.box(dx0, 0.1, 0.72, dx1, 2.0, 0.76)
    for y0 in (0.1, 1.95):
        fu.box(dx0, y0, 0.0, dx1, y0 + 0.05, 0.72, 1)
    fu.box(dx0 + 0.25, 0.15, 0.76, dx0 + 0.29, 0.55, 1.1, 1)            # monitor (back)
    fu.box(dx0 + 0.21, 0.13, 0.8, dx0 + 0.25, 0.57, 1.08, 2)            # monitor screen
    fu.box(dx0 + 0.3, 1.2, 0.76, dx0 + 0.5, 1.6, 0.78, 3)               # keyboard/logbook
    # chair
    cx, cy = dx0 - 0.45, 1.0
    fu.box(cx - 0.24, cy - 0.24, 0.45, cx + 0.24, cy + 0.24, 0.52, 3)
    fu.box(cx - 0.3, cy - 0.22, 0.52, cx - 0.25, cy + 0.22, 1.0, 3)
    fu.cyl((cx, cy, 0.05), (cx, cy, 0.45), 0.03, mat=1)
    for k in range(5):
        a = k * 2 * math.pi / 5
        fu.bar((cx, cy, 0.05), (cx + math.cos(a) * 0.3, cy + math.sin(a) * 0.3, 0.05), 0.03, 0.03, 1)
    # CCTV monitor wall on the back wall + cabinet + water dispenser
    for i in range(2):
        for j in range(2):
            x0 = GX0 + 2.8 + i * 0.6
            fu.box(x0, GB - T - 0.06, 1.3 + j * 0.42, x0 + 0.56, GB - T - 0.01, 1.68 + j * 0.42, 2)
    fu.box(GX0 + T, 3.4, 0, GX0 + T + 0.45, 4.6, 1.9, 1)
    fu.box(GX0 + T + 0.5, 4.3, 0, GX0 + T + 0.85, 4.65, 1.0, 1)
    fu.cyl((GX0 + T + 0.675, 4.475, 1.0), (GX0 + T + 0.675, 4.475, 1.45), 0.13, mat=4)
    fu.finish(bevel=0.004, seg=1)

    # ---- vestibule details: CCTV camera, ceiling lamp
    dt = MB('vestibule_details', [M['signwhite'], M['screen']], C)
    cam_x, cam_y = PX1 - 0.15, -0.1
    dt.box(cam_x - 0.04, cam_y - 0.04, 3.25, cam_x + 0.04, cam_y + 0.04, 3.4)
    dt.bar((cam_x, cam_y + 0.12, 3.2), (cam_x, cam_y - 0.18, 3.17), 0.1, 0.1)
    dt.cyl((cam_x, cam_y - 0.18, 3.17), (cam_x, cam_y - 0.2, 3.17), 0.035, mat=1)
    dt.cyl(((PX0 + PX1) / 2, 1.3, 3.36), ((PX0 + PX1) / 2, 1.3, 3.4), 0.16, seg=20)
    dt.finish()

    # ---- pedestrian iron gate (two leaves; closed by default)
    # Each leaf is its own object with its origin on the hinge, so the web game can swing it
    # (object names start with "door_" — the web loader treats those as interactive).
    leaf = (PX1 - PX0) / 2 - 0.05
    for name, hinge_x, closed_ang, sgn in (('door_pedgate_L', PX0 + 0.05, 0, 1),
                                           ('door_pedgate_R', PX1 - 0.05, 180, -1)):
        g = MB(name, M['iron'], C)

        def lb(u0, z0, u1, z1, t=0.03):
            g.box(u0, -t / 2, z0, u1, t / 2, z1)
        for u in frange(0.08, leaf - 0.06, 0.11):
            lb(u - 0.012, 0.34, u + 0.012, 1.72)
        for z0, z1 in ((0.04, 0.08), (0.32, 0.36), (1.48, 1.52), (1.66, 1.72)):
            lb(0.0, z0, leaf, z1, t=0.045)
        lb(0.0, 0.0, 0.07, 1.8, t=0.07)
        lb(leaf - 0.05, 0.0, leaf, 1.8, t=0.05)
        for u in frange(0.17, leaf - 0.1, 0.19):          # ring ornaments in the kick band
            pts = [Vector((u + 0.085 * math.cos(k * math.pi / 8), 0, 0.2 + 0.085 * math.sin(k * math.pi / 8)))
                   for k in range(17)]
            for p0, p1 in zip(pts, pts[1:]):
                g.bar(p0, p1, 0.018, 0.018)
        ob = g.finish()
        ob.location = (hinge_x, -0.22, 0)
        ob.rotation_euler = (0, 0, math.radians(closed_ang + sgn * 85 * gate_open))
        ob['door_swing'] = sgn * 85          # opening angle (deg) for the web game
    g = MB('ped_gate_posts', M['iron'], C)
    for x in (PX0 + 0.02, PX1 - 0.02):
        g.box(x - 0.045, -0.27, 0, x + 0.045, -0.17, 1.85)
    g.finish()

    # ---- small tiled roof over the street front
    roof = HipRoof('guard_roof', C, M, cx=(GX0 - E) / 2, cy=0.65, hx=(-E - GX0) / 2 + 0.1, hy=1.3, ze=3.95,
                   rise=0.9, k1=0.3, lift=0.25, ext=0.12, rc=1.5, tile_sp=0.24, tile_r=0.055, slab=0.14,
                   ridge_h=0.3, ridge_w=0.24, chiwen_h=0.5, wall_hy=0.95)
    roof.build()
    roof.fill_prism(w, GX0, -E, -0.3, 1.6, 3.85)
    w.finish(bevel=0.01, seg=2)

    # ---- house number plate on the left outer pilaster
    xc = -(OPL[0] + OPL[1]) / 2
    p = MB('house_number', [M['blue'], M['signwhite']], C)
    p.box(xc - 0.3, -0.48, 2.1, xc + 0.3, -0.455, 2.52)
    p.box(xc - 0.27, -0.485, 2.13, xc + 0.27, -0.48, 2.49, mat=1)
    p.box(xc - 0.25, -0.49, 2.15, xc + 0.25, -0.485, 2.47)
    p.finish()
    text_obj('house_number_txt', '21', FONT_SANS, 0.2, (xc, -0.492, 2.3), (math.radians(90), 0, 0),
             M['signwhite'], C, extrude=0.002)


def build_side_wall(M, C):
    w = MB('wall_right', [M['white'], M['granite']], C)
    w.box(EDGE, -0.2, 0.6, EDGE + 9.1, 0.2, 2.45)
    w.box(EDGE, -0.22, 0, EDGE + 9.1, 0.22, 0.6, mat=1)
    w.finish(bevel=0.006, seg=1)
    HipRoof('wall_coping', C, M, cx=EDGE + 4.55, cy=0, hx=4.65, hy=0.42, ze=2.45, rise=0.3, lift=0.05,
            ext=0.03, rc=0.8, tile_sp=0.2, tile_r=0.042, slab=0.06, ridge_h=0.1, ridge_w=0.14,
            chiwen_h=0, beasts=False).build()


def build_east_wall(M, C, x_end=-17.3):
    """Wall from the guard room's east end to the next building east (site.json dierketang, west face x -16.44):
    the owner does not want a gap there. Same white wall, granite base and tiled coping as the west
    side wall. GUESS: its exact look (no photo of this stretch)."""
    x0, x1 = x_end, -EDGE - 5.7                   # -> the guard room's left wall (GX0)
    w = MB('wall_left', [M['white'], M['granite']], C)
    w.box(x0, -0.2, 0.6, x1, 0.2, 2.45)
    w.box(x0, -0.22, 0, x1, 0.22, 0.6, mat=1)
    w.finish(bevel=0.006, seg=1)
    HipRoof('wall_coping_l', C, M, cx=(x0 + x1) / 2, cy=0, hx=(x1 - x0) / 2 + 0.1, hy=0.42, ze=2.45, rise=0.3,
            lift=0.05, ext=0.03, rc=0.8, tile_sp=0.2, tile_r=0.042, slab=0.06, ridge_h=0.1, ridge_w=0.14,
            chiwen_h=0, beasts=False).build()


def build_ground(M, C, base=True):
    # near ground gets baked lighting in the web build; far ground is a plain fill underneath.
    # base=False: only the gate apron (asphalt, yellow grid, bollards, cones) — the campus supplies the rest
    g = MB('ground' if base else 'gate_apron', [M['concrete'], M['asphalt'], M['yellow']], C)
    if base:
        far = MB('ground_far', M['concrete'], C)
        far.box(-80, -80, -0.4, 80, 80, -0.006)
        far.finish()
        g.box(-26, -20, -0.3, 26, 26, 0.0)
    g.box(-EDGE - 1.6, -8.2, -0.03, EDGE + 1.6, -0.05, 0.015, mat=1)   # 1.5 cm proud: no z-fighting
    x0, x1, y0, y1, sp, lw, z = -EDGE - 1.4, EDGE + 1.4, -8.0, -0.6, 1.6, 0.12, 0.02
    for c in frange(x0 - y1, x1 - y0, sp):          # lines x = y + c
        ya, yb = max(y0, x0 - c), min(y1, x1 - c)
        if yb - ya > 0.1:
            g.bar((ya + c, ya, z), (yb + c, yb, z), lw, 0.006, mat=2)
    for c in frange(x0 + y0, x1 + y1, sp):          # lines x = c - y
        ya, yb = max(y0, c - x1), min(y1, c - x0)
        if yb - ya > 0.1:
            g.bar((c - ya, ya, z), (c - yb, yb, z), lw, 0.006, mat=2)
    for (a, b) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
        g.bar((*a, z), (*b, z), lw, 0.006, mat=2)
    g.finish()
    # granite ball bollards
    s = MB('stone_balls', M['stone'], C)
    for x, y in ((-3.2, -2.3), (-2.9, -3.7), (-2.5, -5.5), (6.9, -1.3), (8.7, -1.7)):
        s.sphere((x, y, 0.27), 0.28, seg=32)
    s.finish()
    # traffic cones
    cmat = [M['iron'], M['yellow']]
    for i, (x, y) in enumerate(((-8.0, -7.6), (3.3, -6.6))):
        c = MB(f'cone_{i}', cmat, C)
        c.box(x - 0.19, y - 0.19, 0, x + 0.19, y + 0.19, 0.04)
        segs = [(0.04, 0.24, 0.16, 0.13, 0), (0.24, 0.44, 0.13, 0.095, 1), (0.44, 0.6, 0.095, 0.065, 0),
                (0.6, 0.74, 0.065, 0.035, 1)]
        for z0, z1, r0, r1, m in segs:
            c.cyl((x, y, z0), (x, y, z1), r0, r2=r1, mat=m, seg=20)
        c.finish()


def build_context(M, C):
    # campus building behind, right (white tower) + glass stair block
    b = MB('bg_building', [M['bldg'], M['bldg_glass']], C)
    bx0, bx1, by0, by1, H = 2.8, 15.0, 9.0, 21.0, 24.0
    b.box(bx0, by0, 0, bx1, by1, H)
    for f in range(8):
        z = 0.9 + f * 3.0
        for x in frange(bx0 + 1.0, bx1 - 1.6, 2.6):
            b.box(x, by0 - 0.04, z, x + 1.5, by0 + 0.02, z + 1.7, mat=1)
        for y in frange(by0 + 1.0, by1 - 1.6, 2.6):
            b.box(bx0 - 0.04, y, z, bx0 + 0.02, y + 1.5, z + 1.7, mat=1)
    b.finish()
    s = MB('bg_stair_glass', M['green_glass'], C)
    s.box(0.6, 9.5, 0, 2.8, 13.0, 19.0)
    s.finish()
    # trees
    TM = {'foliage': M['foliage'], 'bark': M['bark']}
    cedar('cedar_l', C, (-9.5, 10.0), 14.0, TM, seed=1)
    cedar('cedar_r', C, (9.8, 4.6), 12.5, TM, seed=2)
    cedar('cedar_bl', C, (-14.0, 9.0), 11.0, TM, seed=3)
    bush_tree('bush_1', C, (0.3, 6.0), 6.5, TM, seed=4)
    bush_tree('bush_2', C, (-1.8, 8.0), 7.5, TM, seed=5)
    bush_tree('bush_3', C, (2.0, 7.0), 5.5, TM, seed=6)
    # overhead cable bundle (catenary)
    lines = []
    for (a, b2, sag) in (((-30, -1.6, 6.3), (30, -4.6, 5.7), 0.7), ((-30, -1.3, 6.7), (30, -4.2, 6.15), 0.6),
                         ((-30, -1.45, 6.5), (30, -4.4, 5.95), 0.65)):
        pts = []
        for i in range(61):
            t = i / 60
            p = Vector(a).lerp(Vector(b2), t)
            p.z -= sag * 4 * t * (1 - t)
            pts.append(p)
        lines.append(pts)
    tube_curve('cables', lines, 0.014, M['cable'], C, res=1)


# ------------------------------------------------------------------ main
def main():
    o = args()
    t0 = time.time()
    clear_scene()
    os.makedirs(OUT, exist_ok=True)
    M = materials()
    C_gate = collection('gate')
    C_env = collection('environment')
    build_gate(M, C_gate)
    build_retractable_gate(M, C_gate)
    build_guardhouse(M, C_gate)
    build_side_wall(M, C_gate)
    build_ground(M, C_env)
    build_context(M, C_env)
    daylight(sun_elev=48, sun_az=-35, sun_strength=9.0, sky_strength=0.25)
    setup_cycles(samples=o['samples'], exposure=o['exposure'])
    cams = {
        'p5': (camera('cam_p5', (-2.8, -13.5, 1.5), (0.4, 0, 4.4), 22), (1610, 1280)),
        'p2': (camera('cam_p2', (3.3, -22.0, 1.6), (-0.8, 0, 4.3), 30), (1264, 892)),
        'hero': (camera('cam_hero', (-11.5, -15.0, 2.0), (0.6, 0, 4.6), 24), (1600, 1000)),
        'side': (camera('cam_side', (-10.5, -5.5, 1.6), (-7.3, 1.5, 1.4), 24), (1600, 1000)),
        'vest_r': (camera('cam_vest_r', (-8.3, 0.1, 1.6), (-4.6, 1.8, 1.2), 18), (1600, 1000)),
        'vest_l': (camera('cam_vest_l', (-6.75, -0.15, 1.6), (-8.9, 2.4, 1.3), 18), (1600, 1000)),
        'campus': (camera('cam_campus', (-2.0, 6.5, 1.6), (-7.8, 1.2, 1.6), 24), (1600, 1000)),
        'roof': (camera('cam_roof', (-4.0, -7.0, 11.5), (0, 0, 7.6), 30), (1600, 1000)),
    }
    print(f'[gate] built in {time.time() - t0:.1f}s')
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'gate.blend'))
    sc = bpy.context.scene
    for name in o['cams'].split(','):
        cam, (rx, ry) = cams[name]
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = rx, ry
        sc.render.resolution_percentage = o['scale']
        sc.render.filepath = os.path.join(OUT, f'render_{name}.png')
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'[gate] rendered {name} in {time.time() - t1:.1f}s')
    if o['export']:
        for ob in bpy.data.collections['environment'].objects:
            ob.hide_set(False)
        bpy.ops.object.select_all(action='DESELECT')
        conv = [ob for ob in sc.objects if ob.type in ('CURVE', 'FONT')]
        for ob in conv:
            ob.select_set(True)
        if conv:
            bpy.context.view_layer.objects.active = conv[0]
            bpy.ops.object.convert(target='MESH')
        bpy.ops.object.select_all(action='DESELECT')
        for ob in bpy.data.collections['gate'].objects:
            ob.select_set(True)
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'gate.glb'), export_format='GLB',
                                  use_selection=True, export_apply=True)
        print('[gate] exported gate.glb')
    print(f'[gate] total {time.time() - t0:.1f}s')


if __name__ == '__main__':
    main()
