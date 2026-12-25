"""园子 south of the teaching building, and the 锅炉房 lane that leads into it (owner photos, in chat).

Walking south from the teaching building: a pink wall with a white-rimmed moon gate (round top on straight
jambs), then a lane between the 锅炉房 (boiler house, also the 开水房: pink walls, green glazed hip roof;
its lane-side wall is red face brick) and a grey stone balustrade with a bed of bamboo. Along the brick
wall is the open-air water point: a long two-tier stainless trough with a row of taps under a flat white
canopy with ceiling lamps. West of the boiler house is a row of similar one-storey houses (owner). The lane
ends at the pink garden wall (green tile coping) with a second moon gate. In the garden: the hexagonal
鸿宇 pavilion (red columns, green glazed roof, plaque 鸿宇) on a stone base, a large pond with a white
stone balustrade, a taihu rock in the water, clipped box hedges, orange benches, dense trees, and on the
west side a grey stone arch gate in an iron fence, facing west (owner).

Layout: plaza.json (blender/tools/layout_plaza.py). GUESSES: all sizes and positions (the school's map
board is schematic), the boiler house's doors/windows, the row houses, the pavilion's base and
benches, the balustrade panel pattern, the pond depth. The pavilion couplets are not legible in the
photos: plain boards, no text.
"""
import math
import random
import bmesh
import bpy
from mathutils import Vector, noise
from mathutils.geometry import tessellate_polygon
import plaza
import sports
from cbuild import MB, mat, HipRoof

D = plaza.D
plaza.TEX_SIZE.update({'brick_lib': 2.0, 'plaque_hongyu': 1.0})
WALL_T = 0.6           # garden walls (owner: 0.3 m and then 0.48 m still looked too thin; with plinth + piers)


def _m(name, *a, **k):
    return bpy.data.materials.get(name) or mat(name, *a, **k)


def materials():
    return {
        'pink': _m('garden_pink', (0.50, 0.17, 0.15), rough=0.85, var=0.4, var_scale=1.0, dark=0.85,
                   bump=0.05, bump_scale=60),
        'white': _m('moon_white', (0.74, 0.73, 0.70), rough=0.7, var=0.3, var_scale=2.0, dark=0.9),
        'plinth': _m('garden_plinth', (0.22, 0.215, 0.20), rough=0.85, var=0.5, var_scale=2, dark=0.8),
        'tile': _m('green_glaze', (0.045, 0.07, 0.058), rough=0.3, var=0.6, var_scale=1.2, dark=0.6,
                   rough_var=0.12, coat=0.1),
        'tile_dark': _m('green_glaze_dark', (0.025, 0.045, 0.038), rough=0.5, var=0.5, var_scale=2, dark=0.6),
        'soffit': _m('soffit_white', (0.74, 0.74, 0.71), rough=0.7, var=0.4, var_scale=3, dark=0.85),
        'brick': plaza.detail_mat('brick_lib', 0.85),
        'glass': _m('glass_dark', (0.02, 0.03, 0.035), rough=0.05, spec=0.9),
        'door': _m('door_green', (0.04, 0.09, 0.07), rough=0.5, var=0.3, var_scale=5, dark=0.8),
        'steel': _m('stainless', (0.55, 0.56, 0.57), rough=0.25, metal=1.0),
        'stone': _m('balustrade_stone', (0.55, 0.54, 0.51), rough=0.8, var=0.5, var_scale=3, dark=0.8,
                    bump=0.05, bump_scale=50),
        'greystone': _m('arch_stone', (0.30, 0.30, 0.29), rough=0.8, var=0.6, var_scale=2, dark=0.75,
                        bump=0.06, bump_scale=40),
        'water': _m('pond_water', (0.012, 0.03, 0.018), rough=0.25, spec=0.2),     # green, still (photos)
        'red': _m('pavilion_red', (0.36, 0.035, 0.025), rough=0.5, var=0.3, var_scale=4, dark=0.8),
        'beam': _m('pavilion_beam', (0.04, 0.12, 0.10), rough=0.5, var=0.3, var_scale=4, dark=0.8),
        'rock': _m('taihu_rock', (0.45, 0.44, 0.41), rough=0.9, var=0.7, var_scale=3, dark=0.6,
                   bump=0.3, bump_scale=8),
        'hedge': _m('hedge_box', (0.03, 0.075, 0.022), rough=0.9, var=0.7, var_scale=3, dark=0.55,
                    bump=0.5, bump_scale=25),
        'hedge_y': _m('hedge_yellow', (0.30, 0.26, 0.02), rough=0.9, var=0.8, var_scale=6, dark=0.45,
                      bump=0.5, bump_scale=25),
        'orange': _m('bench_orange', (0.75, 0.20, 0.02), rough=0.45),
        'grey': _m('metal_gray', (0.35, 0.36, 0.37), metal=0.6, rough=0.4),
        'blue': _m('bin_blue', (0.01, 0.12, 0.40), rough=0.5),
        'black': _m('bin_black', (0.015, 0.015, 0.017), rough=0.5),
        'iron': _m('fence_black', (0.025, 0.025, 0.027), rough=0.45, metal=0.6),
        'fence_green': _m('fence_green', (0.03, 0.10, 0.06), rough=0.5),    # 荷花塘 photos: green railings
        'lamp': _m('lantern_glow', (0.9, 0.85, 0.7), rough=0.4, emit=0.0),
        'lotus': _m('lotus_leaf', (0.05, 0.14, 0.035), rough=0.6, var=0.5, var_scale=8, dark=0.7),
        'lotus_pink': _m('lotus_pink', (0.75, 0.30, 0.42), rough=0.6),
        'marble': _m('sundial_marble', (0.74, 0.73, 0.69), rough=0.5, var=0.25, var_scale=4, dark=0.9),
        'granite_d': _m('pedestal_granite', (0.20, 0.19, 0.18), rough=0.6, var=0.5, var_scale=6, dark=0.8),
        'bronze': _m('statue_bronze', (0.07, 0.06, 0.04), rough=0.45, var=0.5, var_scale=3, dark=0.6,
                     bump=0.4, bump_scale=6),
        'gnomon': _m('gnomon_dark', (0.03, 0.03, 0.03), rough=0.4),
    }


# ---------------------------------------------------------------- helpers
def _quad(mb, pts, m):
    f = mb.bm.faces.new([mb.bm.verts.new(p) for p in pts])
    f.material_index = m
    return f


def opening(a, R, zc, n=20):
    """Outline (s, z) of a moon gate / arch from the left foot to the right foot: straight jambs at
    s = -a..a, a circular top of radius R centred at height zc (a = R: a round arch)."""
    al = math.acos(min(1.0, a / R))
    pts = [(-a, 0.0)]
    for i in range(n + 1):
        ph = math.pi + al - (math.pi + 2 * al) * i / n
        pts.append((R * math.cos(ph), zc + R * math.sin(ph)))
    pts.append((a, 0.0))
    return pts


def wall_run(mb, p0, u, L, t, h, gates=(), m=0, m_rev=None, band=None, z0=0.0, top=None, ends=False):
    """Wall from p0 along unit u (horizontal), length L, thickness t (centred), height h, with openings
    gates = [(s_centre, a, R, zc)] down to the ground. m_rev = material of the reveals; band = (width,
    material) for a raised surround on both faces. ends: also close the two vertical end faces; off by
    default, since every wall here ends against a pier, a pillar or a house, whose own face would lie in
    the same plane and flicker (z-fighting) in the web."""
    p0, u = Vector((p0[0], p0[1], 0.0)), Vector((u[0], u[1], 0.0)).normalized()
    nrm = Vector((-u.y, u.x, 0.0))
    outline = [(0.0, 0.0)]
    rev = []
    for sc, a, R, zc in sorted(gates):
        op = [(sc + s, z) for s, z in opening(a, R, zc)]
        rev.append((len(outline), len(outline) + len(op) - 1))
        outline += op
    outline += [(L, 0.0)] + (top if top else [(L, h), (0.0, h)])   # top: (s, z) from s = L back to 0
    W = lambda s, z, side: p0 + u * s + nrm * (side * t / 2) + Vector((0, 0, z0 + z))
    bm = mb.bm
    for side in (-1, 1):
        vs = [bm.verts.new(W(s, z, side)) for s, z in outline]
        for tri in tessellate_polygon([[Vector((s, z, 0)) for s, z in outline]]):
            f = bm.faces.new([vs[i] for i in tri])
            f.material_index = m
            f.normal_update()                       # (faces.new leaves the normal at zero)
            if (f.normal.dot(nrm) > 0) != (side > 0):
                f.normal_flip()
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        (s0, z0_), (s1, z1_) = outline[i], outline[j]
        if not ends and s0 == s1 and s0 in (0.0, L):
            continue
        is_rev = any(a <= i < b for a, b in rev)
        f = _quad(mb, [W(s0, z0_, -1), W(s1, z1_, -1), W(s1, z1_, 1), W(s0, z0_, 1)],
                  (m_rev if (is_rev and m_rev is not None) else m))
        mid = (W(s0, z0_, 0) + W(s1, z1_, 0)) / 2
        # outward = away from the polygon interior: test a point just off the edge
        e = Vector((s1 - s0, z1_ - z0_))
        off = Vector((e.y, -e.x)).normalized() * 0.01        # right of the edge (outline is CCW in s,z)
        inside = _pip2((s0 + s1) / 2 + off.x, (z0_ + z1_) / 2 + off.y, outline)
        f.normal_update()                       # (faces.new leaves the normal at zero)
        fn = f.normal
        want = (u * off.x + Vector((0, 0, off.y))) * (-1 if inside else 1)
        if fn.dot(want) < 0:
            f.normal_flip()
    if band:
        bw, bm_ = band
        for sc, a, R, zc in gates:
            inner = [(sc + s, z) for s, z in opening(a, R, zc)]
            outer = [(sc + s, z) for s, z in opening(a + bw, R + bw, zc)]
            for side in (-1, 1):
                d = side * (t / 2 + 0.012)
                for k in range(len(inner) - 1):
                    q = [inner[k], inner[k + 1], outer[k + 1], outer[k]]
                    f = _quad(mb, [p0 + u * s + nrm * d + Vector((0, 0, z0 + z)) for s, z in q], bm_)
                    f.normal_update()                       # (faces.new leaves the normal at zero)
                    if f.normal.dot(nrm * side) < 0:
                        f.normal_flip()


def wall_dress(mb, x0, x1, y, h, gates=(), ends=True, pier=0.72, sp=4.2, proud=0.07):
    """Make a straight wall along X read as solid masonry: a grey stone plinth (both faces, stopping at
    the gates), brick piers standing proud of both faces at the ends and every ~4 m, end caps.
    gates = [(x centre, half width incl. surround)]. GUESS: pier spacing and sizes (no close photo)."""
    t = WALL_T
    free = lambda a, b: all(b <= gx - gw - 0.15 or a >= gx + gw + 0.15 for gx, gw in gates)
    cuts = sorted([x0] + [v for gx, gw in gates for v in (gx - gw, gx + gw)] + [x1])
    for a, b in zip(cuts[::2], cuts[1::2]):                       # plinth, interrupted at the gates
        if b - a > 0.05:
            mb.box(a, y - t / 2 - 0.05, 0.0, b, y + t / 2 + 0.05, 0.42, 2)
            mb.box(a, y - t / 2 - 0.07, 0.42, b, y + t / 2 + 0.07, 0.48, 2)   # weathered top course
    n = max(1, round((x1 - x0) / sp))
    xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]
    if not ends:
        xs = xs[1:-1]
    for xc in xs:
        a, b = max(x0, xc - pier / 2), min(x1, xc + pier / 2)
        if not free(a, b):
            continue
        mb.box(a, y - t / 2 - proud, 0.48, b, y + t / 2 + proud, h, 0)
        mb.box(a - 0.03, y - t / 2 - proud - 0.03, h - 0.22, b + 0.03, y + t / 2 + proud + 0.03, h - 0.12, 1)


def _pip2(x, y, poly):
    c = False
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i], poly[i - 1]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def coping(C, M, name, x0, x1, y, z):
    """Green glazed tile coping on a wall running along X (as the gate's wall, build_gate.py)."""
    HipRoof(name, C, M, cx=(x0 + x1) / 2, cy=y, hx=(x1 - x0) / 2 + 0.1, hy=WALL_T / 2 + 0.21, ze=z, rise=0.26, lift=0.04,
            ext=0.03, rc=0.7, tile_sp=0.22, tile_r=0.04, slab=0.06, ridge_h=0.1, ridge_w=0.13,
            chiwen_h=0, beasts=False).build()


def light_roof(C, M, name, cx, cy, hx, hy, ze, rise):
    """Hip roof for the plain one-storey houses: the HipRoof surface + ridges, with low-poly tile ribs
    (the full tube tiles would be ~300k vertices per roof)."""
    r = HipRoof(name, C, M, cx=cx, cy=cy, hx=hx, hy=hy, ze=ze, rise=rise, k1=0.35, lift=0.25, ext=0.12, rc=2.0,
                tile_sp=0.3, tile_r=0.05, slab=0.16, ridge_h=0.42, ridge_w=0.3, chiwen_h=0.7, beasts=False)
    r.surface()
    r.ridges()
    mb = MB(name + '_ribs', M['tile'], C)
    sp, D_ = 0.3, r.D
    for lx in _centered(hx - 0.2, sp):
        ue = min(D_, hx - abs(lx)) - 0.04
        if ue < 0.2:
            continue
        for sg in (-1, 1):
            us = [ue * k / 5 for k in range(6)]
            pts = [r.P(lx, sg * (hy - uu), dz=0.035) for uu in us]
            for p, q in zip(pts, pts[1:]):
                mb.bar(p, q, 0.11, 0.06)
    for ly in _centered(hy - 0.2, sp):
        ue = hy - abs(ly) - 0.04
        if ue < 0.2:
            continue
        for sg in (-1, 1):
            us = [ue * k / 5 for k in range(6)]
            pts = [r.P(sg * (hx - uu), ly, dz=0.035) for uu in us]
            for p, q in zip(pts, pts[1:]):
                mb.bar(p, q, 0.11, 0.06)
    mb.finish(recalc=False)
    return r


def _centered(half, sp):
    n = int(half / sp)
    return [i * sp for i in range(-n, n + 1)]


# ---------------------------------------------------------------- 锅炉房 + row houses
def house(C, M, name, x0, y0, x1, y1, door_side=-1, brick_east=False, H=4.1):
    """One-storey pink house, green glazed hip roof; windows N and S, a door on the north (yard) side."""
    mb = MB(name, [M['pink'], M['plinth'], M['brick'], M['glass'], M['door'], M['white']], C)
    mb.box(x0, y0, 0.0, x1, y1, 0.45, 1)
    mb.box(x0 + 0.02, y0 + 0.02, 0.45, x1 - 0.02, y1 - 0.02, H, 0)
    if brick_east:                                     # lane side: red face brick up to the canopy
        mb.box(x0 - 0.02, y0 + 0.02, 0.0, x0 + 0.1, y1 - 0.02, 3.3, 2)
    for y, s in ((y0, -1), (y1, 1)):
        n = max(1, int((x1 - x0 - 2.0) / 3.6))
        for i in range(n):
            xc = x0 + (x1 - x0) * (i + 0.5) / n
            if s == door_side and i == n // 2:
                mb.box(xc - 0.8, y + s * 0.02 - 0.06, 0.45, xc + 0.8, y + s * 0.02 + 0.06, 2.75, 4)
                mb.box(xc - 0.95, y + s * 0.02 - 0.05, 2.75, xc + 0.95, y + s * 0.02 + 0.07, 2.95, 5)
                continue
            mb.box(xc - 0.9, y - 0.04 if s < 0 else y - 0.02, 1.15, xc + 0.9, y + 0.02 if s < 0 else y + 0.04, 2.55, 3)
            mb.box(xc - 1.0, y - 0.07 if s < 0 else y - 0.02, 1.05, xc + 1.0, y + 0.02 if s < 0 else y + 0.07, 1.15, 5)
    mb.box(x0 - 0.35, y0 - 0.35, H, x1 + 0.35, y1 + 0.35, H + 0.12, 5)     # eave ceiling under the roof
    plaza.detail_uv(mb)
    mb.finish(recalc=False)
    light_roof(C, M, name + '_roof', (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 + 0.75, (y1 - y0) / 2 + 0.75,
               H + 0.1, min(3.4, (y1 - y0) * 0.2 + 0.8))


def boiler_lane(C, M):
    B = D['boiler_lane']
    k = D['kaishui']['ext'][0]
    xs, ys = [p[0] for p in k], [p[1] for p in k]
    # owner (2026-12-06): the 开水房 is taller than the low row houses; the lane with the taps runs along
    # its east wall (red face brick); the east end of the row is a low row house
    house(C, M, 'boiler_house', min(xs), min(ys), max(xs), max(ys), H=5.4,
          brick_east=abs(min(xs) - B['lane'][1]) < 0.05)
    for i, r in enumerate(D['boiler_row']):
        xs, ys = [p[0] for p in r['ext'][0]], [p[1] for p in r['ext'][0]]
        house(C, M, f'boiler_row_{i}', min(xs), min(ys), max(xs), max(ys),
              brick_east=abs(min(xs) - B['lane'][1]) < 0.05)
    # open-air water point: canopy, lamps, two-tier stainless trough with taps (night photo)
    xw, ya, yb, dep = B['taps']
    cv = MB('water_shelter', [M['soffit'], M['white']], C)   # not 'tap_'/'_canopy': big quads bake black per vertex
    cv.box(xw - dep, ya - 0.3, 3.30, xw, yb + 0.3, 3.46, 0)
    cv.box(xw - dep - 0.02, ya - 0.32, 3.24, xw - dep + 0.06, yb + 0.32, 3.50, 1)
    for i in range(5):
        y = ya + (yb - ya) * (i + 0.5) / 5
        cv.cyl((xw - dep / 2, y, 3.27), (xw - dep / 2, y, 3.30), 0.22, 1, seg=16)
    cv.finish(recalc=False)
    tr = MB('tap_troughs', [M['steel'], M['grey']], C)
    tr.box(xw - 0.42, ya, 0.92, xw - 0.02, yb, 1.08, 0)                  # upper trough on the wall
    tr.box(xw - 1.25, ya, 0.66, xw - 0.42, yb, 0.84, 0)                  # lower trough in front
    tr.box(xw - 1.18, ya + 0.04, 0.80, xw - 0.49, yb - 0.04, 0.845, 1)   # its inside (shadowed)
    y = ya + 0.3
    while y < yb:
        for x in (xw - 1.2, xw - 0.47):
            tr.box(x - 0.025, y - 0.025, 0.0, x + 0.025, y + 0.025, 0.66, 0)
        y += 1.6
    y = ya + 0.35
    while y < yb - 0.2:                                                  # taps
        tr.cyl((xw - 0.02, y, 1.28), (xw - 0.17, y, 1.28), 0.012, 0, seg=6)
        tr.cyl((xw - 0.17, y, 1.30), (xw - 0.17, y, 1.20), 0.012, 0, seg=6)
        tr.box(xw - 0.2, y - 0.02, 1.30, xw - 0.14, y + 0.02, 1.34, 0)
        y += 0.55
    tr.finish(recalc=False)
    # balustrade along the bamboo bed + bench + bins
    xl = B['lane'][0]
    bal = MB('lane_balustrade', [M['stone']], C)
    balustrade(bal, [(xl - 0.15, B['taps'][1] + 2.0), (xl - 0.15, D['garden_wall']['y'] - 1.0)], closed=False)
    bal.finish(recalc=False)
    stuff = MB('lane_furniture', [M['grey'], M['blue'], M['black']], C)
    bx, by, _ = B['bench']
    for j in range(3):                                                   # 3-seat steel bench, faces the lane
        y = by - 1.0 + j * 0.65
        stuff.box(bx - 0.25, y - 0.27, 0.42, bx + 0.25, y + 0.27, 0.46, 0)
        stuff.box(bx - 0.3, y - 0.27, 0.46, bx - 0.25, y + 0.27, 0.85, 0)
    stuff.box(bx - 0.3, by - 1.35, 0.36, bx + 0.25, by + 0.65, 0.40, 0)
    for y in (by - 1.25, by + 0.55):
        stuff.box(bx - 0.03, y - 0.03, 0.0, bx + 0.03, y + 0.03, 0.38, 0)
        stuff.box(bx - 0.25, y - 0.03, 0.0, bx + 0.25, y + 0.03, 0.04, 0)
    for (x, y), m in zip(B['bins'], (1, 2)):
        stuff.box(x - 0.3, y - 0.35, 0.05, x + 0.3, y + 0.35, 1.0, m)
        stuff.box(x - 0.33, y - 0.38, 1.0, x + 0.33, y + 0.38, 1.07, m)
        for dx in (-0.22, 0.22):
            stuff.cyl((x + dx, y + 0.38, 0.1), (x + dx, y + 0.3, 0.1), 0.1, 2, seg=10)
    stuff.finish(recalc=False)
    # wall with the first moon gate (north end of the lane)
    # owner: one with the houses, not a separate thin wall in front of them: it only closes the lane mouth,
    # its south face in line with the houses' north walls
    yw = B['north_wall_y']
    x0 = min(p[0] for p in B['bamboo_bed']['ext'][0])         # from the east-end house's corner
    x1 = B['lane'][1]                                          # to the boiler house's corner
    w = MB('lane_wall_n', [M['pink'], M['white'], M['plinth']], C)
    yw += WALL_T / 2
    wall_run(w, (x0, yw), (1, 0), x1 - x0, WALL_T, 3.3,
             [(xm - x0, 0.72, 1.05, 1.9) for xm in B['north_moons']], m=0, m_rev=1, band=(0.16, 1))
    wall_dress(w, x0, x1, yw, 3.3, [(xm, 1.05 + 0.16) for xm in B['north_moons']], ends=False)
    w.finish(recalc=False)
    coping(C, M, 'lane_wall_n_coping', x0, x1, yw, 3.3)


# ---------------------------------------------------------------- balustrade
def balustrade(mb, pts, closed=True, h=0.85, sp=1.7, z0=0.0, m=0):
    """Stone balustrade along a polyline: square posts with round caps, a top and a bottom rail and a
    framed panel between each pair of posts."""
    P = [Vector((x, y, 0)) for x, y in pts]
    if closed:
        P.append(P[0])
    L = sum((b - a).length for a, b in zip(P, P[1:]))
    n = max(1, round(L / sp))
    posts = []
    for i in range(n + (0 if closed else 1)):
        d = L * i / n
        for a, b in zip(P, P[1:]):
            l = (b - a).length
            if d <= l + 1e-6:
                posts.append(a + (b - a) * (d / l if l > 1e-9 else 0))
                break
            d -= l
    if closed:
        posts.append(posts[0])
    for p in posts[:len(posts) - (1 if closed else 0)]:
        mb.box(p.x - 0.09, p.y - 0.09, z0, p.x + 0.09, p.y + 0.09, z0 + h, m)
        mb.box(p.x - 0.11, p.y - 0.11, z0 + h, p.x + 0.11, p.y + 0.11, z0 + h + 0.05, m)
        mb.sphere((p.x, p.y, z0 + h + 0.13), 0.085, m, seg=10, scale=(1, 1, 1.15))
    for a, b in zip(posts, posts[1:]):
        u = (b - a)
        if u.length < 0.3:
            continue
        un = u.normalized()
        a2, b2 = a + un * 0.09, b - un * 0.09
        mb.bar(a2 + Vector((0, 0, z0 + h - 0.08)), b2 + Vector((0, 0, z0 + h - 0.08)), 0.13, 0.12, m)
        mb.bar(a2 + Vector((0, 0, z0 + 0.08)), b2 + Vector((0, 0, z0 + 0.08)), 0.13, 0.12, m)
        mb.bar(a2 + Vector((0, 0, z0 + h / 2)), b2 + Vector((0, 0, z0 + h / 2)), 0.06, h - 0.3, m)
        # raised frame on the panel (both faces)
        for zz in (z0 + 0.22, z0 + h - 0.22):
            mb.bar(a2 + un * 0.08 + Vector((0, 0, zz)), b2 - un * 0.08 + Vector((0, 0, zz)), 0.09, 0.035, m)
        for q in (a2 + un * 0.08, b2 - un * 0.08):
            mb.cyl(q + Vector((0, 0, z0 + 0.22)), q + Vector((0, 0, z0 + h - 0.22)), 0.04, m, seg=4)


# ---------------------------------------------------------------- garden
def garden_wall(C, M):
    g = D['garden_wall']
    y, (x0, x1), (xm, R) = g['y'], g['x'], g['moon']
    w = MB('garden_wall', [M['pink'], M['white'], M['plinth']], C)
    wall_run(w, (x0, y), (1, 0), x1 - x0, WALL_T, 3.3, [(xm - x0, 0.72, R, 1.9)], m=0, m_rev=1, band=(0.16, 1))
    wall_dress(w, x0, x1, y, 3.3, [(xm, R + 0.16)])
    w.finish(recalc=False)
    coping(C, M, 'garden_wall_coping', x0, x1, y, 3.3)


def pond(C, M):
    w = MB('pond_water', [M['water']], C)
    for p in D['pond']:
        plaza.slab(w, p, 0.08)          # above the campus ground plane (z 0), 0.22 under the rim
    w.finish(recalc=False)
    r = MB('pond_rim', [M['stone']], C)
    for p in D['pond_rim']:
        plaza.slab(r, p, 0.3, -0.05)
    r.finish(recalc=False)
    b = MB('pond_balustrade', [M['stone']], C)
    for p in D['pond']:
        ring = p['ext'][0]
        # the rim's centre line (0.22 m off the water)
        c = Vector((sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring), 0))
        pts = []
        for i, q in enumerate(ring):
            a, nx = Vector(ring[i - 1] + [0]), Vector(ring[(i + 1) % len(ring)] + [0])
            t = (nx - a).normalized()
            n = Vector((t.y, -t.x, 0))                      # CCW ring: right side = outside
            pts.append((q[0] + n.x * 0.22, q[1] + n.y * 0.22))
        B = D.get('pond_bridge')
        if not B:
            balustrade(b, pts, closed=True, z0=0.3, h=0.8)
            continue
        # where the footbridge lands on the walk the balustrade stops (both banks of the pond's arm)
        gap = lambda q: B['x'][0] < q[0] < B['x'][1] and abs(q[1] - B['y']) < B['w'] / 2 + 0.15
        dense = []                                          # (the arm's sides are long straight edges)
        for i, q in enumerate(pts):
            r_ = pts[(i + 1) % len(pts)]
            m = max(1, math.ceil(math.dist(q, r_) / 0.25))
            dense += [(q[0] + (r_[0] - q[0]) * k / m, q[1] + (r_[1] - q[1]) * k / m) for k in range(m)]
        pts = dense
        k0 = next(i for i, q in enumerate(pts) if gap(q))
        while gap(pts[k0 - 1]):
            k0 -= 1
        k0 %= len(pts)
        order = pts[k0:] + pts[:k0]                         # starts at the first point in a gap
        runs, cur = [], []
        for q in order:
            if gap(q):
                if len(cur) > 1:
                    runs.append(cur)
                cur = []
            else:
                cur.append(q)
        if len(cur) > 1:
            runs.append(cur)
        for r_ in runs:
            balustrade(b, r_, closed=False, z0=0.3, h=0.8)
    b.finish(recalc=False)
    # taihu rock: a few lumpy, holed limestone masses in the water
    x, y = D['rock']
    rk = MB('taihu_rock', [M['rock']], C)
    rnd = random.Random(7)
    for k, (dx, dy, z, s) in enumerate([(0, 0, 0.4, 1.0), (0.5, 0.3, 1.6, 0.8), (-0.3, -0.2, 2.5, 0.6),
                                        (0.9, -0.4, 0.3, 0.6), (-0.8, 0.5, 0.2, 0.55)]):
        res = bmesh.ops.create_icosphere(rk.bm, subdivisions=3, radius=1.0)
        off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
        for v in res['verts']:
            p = v.co.copy()
            d = 1.0 + 0.35 * noise.noise(p * 1.6 + off) + 0.15 * noise.noise(p * 4.0 + off)
            v.co = Vector((x + dx + p.x * d * s * 0.9, y + dy + p.y * d * s * 0.7, z + p.z * d * s * 1.1))
        for f in {f for v in res['verts'] for f in v.link_faces}:
            f.smooth = True
    rk.finish()


def footbridge(C, M):
    """Small white stone arch bridge over the pond's arm, carrying the pond walk (B站 video 2017, 0:44-0:57;
    owner 2026-12-16): a gentle hump, an arched opening over the water, solid parapets following the curve,
    each pierced with a row of hexagonal openings, end posts with round caps.
    GUESSES: where it is (plaza.json pond_bridge), its size, the number of openings."""
    B = D.get('pond_bridge')
    if not B:
        return
    x0, x1 = B['x']
    yc, w, rise = B['y'], B['w'], B['rise']
    b0, b1 = B['banks']
    zw = plaza.Z_PAVE
    L = x1 - x0
    N = 32

    def top(x):
        return zw + rise * math.sin(math.pi * min(max((x - x0) / L, 0.0), 1.0))
    # body: profile in x-z (deck curve on top; the arched opening between the banks below), extruded across
    xs = [x0 + L * i / N for i in range(N + 1)]
    prof = [(x, top(x)) for x in xs]
    ao = [(b0 + (b1 - b0) * i / 16, 0.08 + (top((b0 + b1) / 2) - 0.32) * math.sin(math.pi * i / 16))
          for i in range(17)]
    lower = [(x1, zw - 0.25), (b1, -0.05)] + list(reversed(ao)) + [(b0, -0.05), (x0, zw - 0.25)]
    ring = prof + lower
    mb = MB('pond_bridge', [M['stone']], C)
    bm = mb.bm
    ya, yb = yc - w / 2, yc + w / 2
    va = [bm.verts.new((x, ya, z)) for x, z in ring]
    vb = [bm.verts.new((x, yb, z)) for x, z in ring]
    for tri in tessellate_polygon([[Vector((x, z, 0)) for x, z in ring]]):
        for vs, flip in ((va, True), (vb, False)):
            f = bm.faces.new([vs[i] for i in tri])
            f.normal_update()
            want = -1 if vs is va else 1
            if f.normal.y * want < 0:
                f.normal_flip()
    n = len(ring)
    sg = 1 if _area2(ring) > 0 else -1
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((va[i], va[j], vb[j], vb[i]))
        f.normal_update()
        dx, dz = ring[j][0] - ring[i][0], ring[j][1] - ring[i][1]
        if f.normal.dot(Vector((dz * sg, 0, -dx * sg))) < 0:            # out of the solid
            f.normal_flip()
    # parapets: a curved solid panel on each side, pierced by a row of hexagonal openings
    ph, pt = 0.72, 0.14
    for side in (-1, 1):
        yo = yc + side * (w / 2 - pt / 2)
        pa, pb = x0 + 0.35, x1 - 0.35
        M2 = 24
        px = [pa + (pb - pa) * i / M2 for i in range(M2 + 1)]
        outline = [(x, top(x)) for x in px] + [(x, top(x) + ph) for x in reversed(px)]
        holes = []
        nh = 5
        for k in range(nh):
            cx = pa + (pb - pa) * (k + 0.5) / nh
            cz = top(cx) + ph * 0.5
            r = 0.17
            holes.append([(cx + r * math.cos(math.pi / 3 * m + math.pi / 6) * 1.15,
                           cz + r * math.sin(math.pi / 3 * m + math.pi / 6)) for m in range(6)])
        rings2 = [outline] + holes
        for yy, sgn in ((yo - pt / 2, -1), (yo + pt / 2, 1)):
            flat = [(x, z) for r_ in rings2 for x, z in r_]
            for tri in tessellate_polygon([[Vector((x, z, 0)) for x, z in r_] for r_ in rings2]):
                f = bm.faces.new([bm.verts.new((flat[i][0], yy, flat[i][1])) for i in tri])
                f.normal_update()
                if f.normal.y * sgn < 0:
                    f.normal_flip()
        for r_, hole in [(outline, False)] + [(h, True) for h in holes]:
            sg = (1 if _area2(r_) > 0 else -1) * (-1 if hole else 1)
            for i in range(len(r_)):
                (xa, za), (xb, zb) = r_[i], r_[(i + 1) % len(r_)]
                f = bm.faces.new([bm.verts.new(p) for p in ((xa, yo - pt / 2, za), (xb, yo - pt / 2, zb),
                                                            (xb, yo + pt / 2, zb), (xa, yo + pt / 2, za))])
                f.normal_update()
                if f.normal.dot(Vector(((zb - za) * sg, 0, -(xb - xa) * sg))) < 0:   # out of the solid
                    f.normal_flip()
        # coping along the top, end posts with round caps
        for i in range(M2):
            xa, xb = px[i], px[i + 1]
            mb.bar(Vector((xa, yo, top(xa) + ph + 0.03)), Vector((xb, yo, top(xb) + ph + 0.03)), 0.2, 0.06, 0)
        for xp in (x0 + 0.17, x1 - 0.17):
            mb.box(xp - 0.17, yo - 0.12, top(xp) - 0.05, xp + 0.17, yo + 0.12, top(xp) + ph + 0.12, 0)
            mb.sphere((xp, yo, top(xp) + ph + 0.24), 0.13, 0, seg=12, scale=(1, 1, 1.1))
    plaza.weld(mb)
    mb.finish(recalc=False)                             # (every face is wound out of the solid above)


def _area2(r):
    """Twice the signed area of a 2D ring (> 0: counter-clockwise)."""
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))


def pavilion(C, M):
    """鸿宇 hexagonal pavilion: stone base with steps to the pond walk (south), 6 red columns, benches,
    a painted beam ring, plaque 鸿宇 on the south side, concave hexagonal green-tile roof with
    upturned corners and a finial."""
    x, y, rc, hb = D['pavilion']
    Rb = 3.4
    V = lambda r, k, z=0.0: Vector((x + r * math.cos(math.radians(60 * k)), y + r * math.sin(math.radians(60 * k)), z))
    mb = MB('pavilion', [M['greystone'], M['red'], M['beam'], M['stone'], M['soffit']], C)
    # base: hexagonal prism
    bm = mb.bm
    top = [bm.verts.new(V(Rb, k, hb)) for k in range(6)]
    bot = [bm.verts.new(V(Rb, k, -0.1)) for k in range(6)]
    bm.faces.new(top).material_index = 3
    for k in range(6):
        f = bm.faces.new([bot[k], bot[(k + 1) % 6], top[(k + 1) % 6], top[k]])
        f.material_index = 0
    ap = Rb * math.cos(math.radians(30))
    for i, zt in enumerate((hb * 2 / 3, hb / 3)):                      # steps down to the south (+Y)
        mb.box(x - 1.3, y + ap + 0.35 * i, -0.1, x + 1.3, y + ap + 0.35 * (i + 1), zt, 0)
    # columns, benches, beam ring
    H = 2.7
    for k in range(6):
        p = V(rc, k, hb)
        mb.cyl(p, p + Vector((0, 0, H)), 0.13, 1, seg=12)
        mb.cyl(p, p + Vector((0, 0, 0.12)), 0.2, 0, seg=12)
    for k in range(6):
        a, b = V(rc, k, hb), V(rc, k + 1, hb)
        mid = (a + b) / 2
        if mid.y - y > 1.5:                                             # entrance (south)
            continue
        u = (b - a).normalized()
        a2, b2 = a + u * 0.15, b - u * 0.15
        n_in = (Vector((x, y, mid.z)) - mid).normalized()
        mb.bar(a2 + Vector((0, 0, 0.45)) + n_in * 0.1, b2 + Vector((0, 0, 0.45)) + n_in * 0.1, 0.38, 0.06, 1)
        mb.bar(a2 + Vector((0, 0, 0.2)), b2 + Vector((0, 0, 0.2)), 0.12, 0.42, 1)
        mb.bar(a2 + Vector((0, 0, 0.75)) - n_in * 0.05, b2 + Vector((0, 0, 0.75)) - n_in * 0.05, 0.05, 0.5, 1)
    for k in range(6):
        a, b = V(rc, k, hb + H), V(rc, k + 1, hb + H)
        mb.bar(a + Vector((0, 0, 0.15)), b + Vector((0, 0, 0.15)), 0.22, 0.3, 2)
        mb.bar(a - Vector((0, 0, 0.12)), b - Vector((0, 0, 0.12)), 0.16, 0.14, 1)
    mb.finish(recalc=False)
    # plaque and blank couplet boards (not legible in the photos) on the south side
    pz = hb + H - 0.35
    pl = MB('pavilion_plaque', [sports.panel_mat('plaque_hongyu')], C)
    ys = y + ap * rc / Rb + 0.18
    sports.quad_uv(pl, [Vector((x - 0.6, ys, pz - 0.24)), Vector((x + 0.6, ys, pz - 0.24)),
                        Vector((x + 0.6, ys, pz + 0.24)), Vector((x - 0.6, ys, pz + 0.24))][::-1],
                   [(1, 1), (0, 1), (0, 0), (1, 0)])        # top of the picture up (owner: 鸿宇 read mirrored)
    pl.finish(recalc=False)
    cb = MB('pavilion_couplets', [M['black']], C)
    for k in (1, 2):
        p = V(rc, k, hb)
        n = (p - Vector((x, y, p.z))).normalized()
        q = p + n * 0.14
        cb.box(q.x - 0.13, q.y - 0.02, hb + 0.5, q.x + 0.13, q.y + 0.02, hb + 2.4, 0)
    cb.finish(recalc=False)
    hex_roof(C, M, x, y, ze=hb + H + 0.3, Re=3.25, rise=2.3)


def hex_roof(C, M, x, y, ze, Re, rise, n_t=10, n_s=10):
    """Concave six-sided pyramid roof with upturned corners, tile ribs, hip ridges and a finial."""
    C0 = Vector((x, y, 0))

    def P(k, t, s, dz=0.0):
        """Facet k (between corners k and k+1), t 0..1 along the eave, s 0 (apex) .. 1 (eave)."""
        a = Vector((math.cos(math.radians(60 * k)), math.sin(math.radians(60 * k)), 0))
        b = Vector((math.cos(math.radians(60 * (k + 1))), math.sin(math.radians(60 * (k + 1))), 0))
        q = (a + (b - a) * t) * Re * s
        corner = max(0.0, 1 - min(t, 1 - t) / 0.28) ** 2 * s ** 3
        q += q.normalized() * 0.25 * corner if q.length > 1e-6 else Vector()
        u = 1 - s
        z = ze + rise * (0.25 * u + 0.75 * u * u) + 0.45 * corner + dz
        return C0 + q + Vector((0, 0, z))

    mb = MB('pavilion_roof', [M['tile'], M['red'], M['tile_dark']], C)
    bm = mb.bm
    for k in range(6):
        for layer, (dz, m, up) in enumerate(((0.0, 0, True), (-0.16, 1, False))):
            grid = [[bm.verts.new(P(k, i / n_t, j / n_s, dz)) for j in range(n_s + 1)] for i in range(n_t + 1)]
            for i in range(n_t):
                for j in range(n_s):
                    f = bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]])
                    f.material_index = m
                    f.normal_update()
                    if (f.normal.z > 0) != up:
                        f.normal_flip()
        for i in range(n_t):                                         # eave edge
            _quad(mb, [P(k, i / n_t, 1), P(k, (i + 1) / n_t, 1), P(k, (i + 1) / n_t, 1, -0.16),
                       P(k, i / n_t, 1, -0.16)], 0)
        for i in range(1, 16):                                       # tile ribs
            t = i / 16
            pts = [P(k, t, s, 0.04) for s in (1.0, 0.75, 0.5, 0.3)]
            for p, q in zip(pts, pts[1:]):
                mb.bar(p, q, 0.1, 0.06, 0)
    for k in range(6):                                               # hip ridges
        pts = [P(k, 0.0, s, 0.1) for s in (1.03, 0.85, 0.65, 0.45, 0.25, 0.05)]
        for p, q in zip(pts, pts[1:]):
            mb.bar(p, q, 0.2, 0.22, 2)
    apex = Vector((x, y, ze + rise))
    mb.cyl(apex - Vector((0, 0, 0.1)), apex + Vector((0, 0, 0.35)), 0.28, 2, seg=12, r2=0.18)
    mb.sphere(apex + Vector((0, 0, 0.55)), 0.2, 0, seg=12)
    mb.cyl(apex + Vector((0, 0, 0.7)), apex + Vector((0, 0, 1.05)), 0.06, 2, seg=8, r2=0.01)
    mb.finish(recalc=False)


def hedges(C, M):
    """The hedges (garden + south of the sports ground) are leaf-card meshes now, built with the trees
    (build_campus.plant_trees -> trees.hedge): owner, the green boxes looked fake."""
    return


def benches(C, M):
    b = MB('garden_benches', [M['orange'], M['grey']], C)
    for x, y, yaw in D['garden_benches']:
        c, s = math.cos(yaw), math.sin(yaw)
        R = lambda u, v, z: Vector((x + u * c - v * s, y + u * s + v * c, z))
        for k in range(4):                                           # seat slats
            v0 = -0.22 + k * 0.12
            b.bar(R(-0.9, v0, 0.44), R(0.9, v0, 0.44), 0.09, 0.03, 0)
        for k in range(3):                                           # back slats
            b.bar(R(-0.9, -0.3, 0.58 + k * 0.12), R(0.9, -0.3, 0.58 + k * 0.12), 0.09, 0.025, 0)
        for u in (-0.75, 0.75):
            b.bar(R(u, 0.2, 0.0), R(u, 0.2, 0.42), 0.05, 0.05, 1)
            b.bar(R(u, -0.28, 0.0), R(u, -0.3, 0.85), 0.05, 0.05, 1)
            b.bar(R(u, 0.22, 0.42), R(u, -0.3, 0.42), 0.05, 0.05, 1)
    b.finish(recalc=False)


def arch_gate(C, M):
    """旧校门 (附中十六景 / 校园景色 photos; owner: the gate on the garden's west side, facing 和平门路): grey
    stone, a big round central arch under a segmental pediment with a blank inscription panel, two tall
    square pillars with stepped capitals and pointed tops carrying lamps, a lower round arch on either
    side. It stands in the green iron fence. GUESSES: all sizes (proportions from the photos), the
    inscription (not legible: left blank)."""
    x, y, w = D['arch_gate']
    g = MB('garden_arch', [M['greystone'], M['white'], M['lamp']], C)
    T = 0.7
    wc, ws, wp = 5.0, 3.6, 0.95                     # central bay, side bay, pillar widths (along y)
    L = wc + 2 * (ws + wp)
    s_p = [ws, ws + wp + wc]                        # pillar starts along the run
    y0 = y - L / 2
    hc = 4.6                                        # top of the central bay's straight sides
    # central bay: round arch, segmental top (the pediment)
    top = [(wc, hc)] + [(wc / 2 + wc / 2 * math.cos(math.pi * k / 12) * 1.0,
                         hc + 0.75 * math.sin(math.pi * k / 12)) for k in range(1, 12)] + [(0.0, hc)]
    wall_run(g, (x, y0 + ws + wp), (0, 1), wc, T, hc, [(wc / 2, w / 2, w / 2, 2.4)], m=0, top=top)
    # side bays: lower round arches, flat top with a cornice
    for s0 in (0.0, ws + 2 * wp + wc):
        wall_run(g, (x, y0 + s0), (0, 1), ws, T * 0.85, 3.5, [(ws / 2, 1.05, 1.05, 1.9)], m=0)
        g.box(x - T * 0.55, y0 + s0, 3.5, x + T * 0.55, y0 + s0 + ws, 3.66, 0)
        g.box(x - T * 0.5, y0 + s0, 0.0, x + T * 0.5, y0 + s0 + ws, 0.3, 0)
    # inscription panel on the pediment (lighter stone, blank)
    g.box(x - T / 2 - 0.04, y - 1.5, hc - 0.2, x + T / 2 + 0.04, y + 1.5, hc + 0.45, 1)
    # pillars: plinth, shaft, stepped capital, pointed top; a lantern on each face toward the road/garden
    for sp in s_p:
        yc = y0 + sp + wp / 2
        g.box(x - 0.6, yc - 0.6, 0.0, x + 0.6, yc + 0.6, 0.45, 0)
        g.box(x - wp / 2, yc - wp / 2, 0.45, x + wp / 2, yc + wp / 2, 5.9, 0)
        g.box(x - 0.6, yc - 0.6, 5.9, x + 0.6, yc + 0.6, 6.12, 0)
        g.box(x - 0.52, yc - 0.52, 6.12, x + 0.52, yc + 0.52, 6.4, 0)
        g.cyl((x, yc, 6.4), (x, yc, 7.5), 0.5, 0, seg=4, r2=0.04)          # four-sided spire
        for sx in (-1, 1):
            lx = x + sx * (wp / 2 + 0.18)
            g.box(lx - 0.13, yc - 0.13, 3.3, lx + 0.13, yc + 0.13, 3.75, 2)
            g.box(lx - 0.17, yc - 0.17, 3.75, lx + 0.17, yc + 0.17, 3.85, 0)
            g.bar((x + sx * wp / 2, yc, 3.55), (lx, yc, 3.55), 0.05, 0.05, 0)
    g.finish(recalc=False)
    f = MB('garden_fence', [M['fence_green']], C)
    ys0 = D['garden_wall']['y'] + WALL_T / 2
    ys1 = max(p[1] for p in D['garden']['ext'][0] if p[0] > 80)
    sports.palisade(f, (x, ys0), (x, y0 - 0.05), 1.9)
    sports.palisade(f, (x, y0 + L + 0.05), (x, ys1), 1.9)
    f.finish(recalc=False)


def lotus(C, M):
    """Lotus pads over most of the pond (荷花塘 photos), a few pink flowers."""
    zw = 0.08 + 0.02
    mb = MB('pond_lotus', [M['lotus'], M['lotus_pink']], C)
    rnd = random.Random(5)
    for i, (x, y, r) in enumerate(D['lotus']):
        n = 10
        a0 = rnd.uniform(0, 2 * math.pi)
        c = mb.bm.verts.new((x, y, zw + 0.03))
        ring = [mb.bm.verts.new((x + r * math.cos(a0 + 0.35 + (2 * math.pi - 0.5) * k / n),
                                 y + r * math.sin(a0 + 0.35 + (2 * math.pi - 0.5) * k / n), zw + rnd.uniform(0.0, 0.04)))
                for k in range(n + 1)]                     # a notch where the stem joins (photos)
        for a, b in zip(ring, ring[1:]):
            f = mb.bm.faces.new((c, a, b))
            if f.normal.z < 0:
                f.normal_flip()
        if rnd.random() < 0.05:                            # flower on a stem
            mb.cyl((x, y, zw), (x, y, zw + 0.55), 0.008, 0, seg=4)
            mb.sphere((x, y, zw + 0.62), 0.09, 1, seg=8, scale=(1, 1, 1.3))
        elif rnd.random() < 0.12:                          # a raised, cupped leaf
            h = rnd.uniform(0.3, 0.7)
            mb.cyl((x, y, zw), (x, y, zw + h), 0.008, 0, seg=4)
            mb.cyl((x, y, zw + h - 0.05), (x, y, zw + h + 0.06), 0.05, 0, seg=10, r2=r * 0.9)
    mb.finish(recalc=False)


def _sundial(mb, x, y):
    """Carved square pedestal, round dial tilted toward the pole (lat. 36 N), dark gnomon."""
    mb.box(x - 0.75, y - 0.75, 0.0, x + 0.75, y + 0.75, 0.22, 1)
    mb.box(x - 0.55, y - 0.55, 0.22, x + 0.55, y + 0.55, 0.42, 0)
    mb.box(x - 0.42, y - 0.42, 0.42, x + 0.42, y + 0.42, 1.25, 0)
    mb.box(x - 0.55, y - 0.55, 1.25, x + 0.55, y + 0.55, 1.4, 0)
    lat = math.radians(36.0)
    nrm = Vector((0.0, -math.cos(lat), math.sin(lat)))      # north = campus -Y
    c = Vector((x, y, 1.4 + 0.62))
    mb.cyl(c - nrm * 0.06, c + nrm * 0.06, 0.62, 0, seg=32)
    mb.box(x - 0.18, y - 0.25, 1.4, x + 0.18, y + 0.25, 1.75, 0)
    mb.cyl(c - nrm * 0.45, c + nrm * 0.55, 0.012, 3, seg=6)


def _jialiang(mb, x, y):
    """嘉量: bronze measure on a granite block."""
    mb.box(x - 0.7, y - 0.7, 0.0, x + 0.7, y + 0.7, 0.2, 1)
    mb.box(x - 0.55, y - 0.55, 0.2, x + 0.55, y + 0.55, 1.1, 1)
    mb.cyl((x, y, 1.1), (x, y, 1.22), 0.5, 2, seg=24)
    mb.cyl((x, y, 1.22), (x, y, 1.82), 0.46, 2, seg=24)
    mb.cyl((x, y, 1.82), (x, y, 1.9), 0.5, 2, seg=24)
    for sx in (-1, 1):
        mb.cyl((x + sx * 0.62, y, 1.4), (x + sx * 0.62, y, 1.66), 0.14, 2, seg=12)
        mb.bar((x + sx * 0.44, y, 1.45), (x + sx * 0.5, y, 1.45), 0.08, 0.08, 2)


def sculptures(C, M):
    """日晷 and 嘉量 south of the teaching building, 孔子 by the 未名湖 (校园赋 notes, 附中十六景 photos).
    GUESSES: sizes, the 嘉量's form (no photo: a bronze vessel with two small cups on a granite block),
    the Confucius figure (a simplified robed figure in the sculptor's rough style)."""
    S = D['sculptures']
    mb = MB('sculptures', [M['marble'], M['granite_d'], M['bronze'], M['gnomon']], C)
    # (owner 2026-12-16: the sundial and the 嘉量 are not there any more; plaza.json leaves them out)
    if 'sundial' in S:
        _sundial(mb, *S['sundial'][:2])
    if 'jialiang' in S:
        _jialiang(mb, *S['jialiang'][:2])
    # Confucius: granite block, standing robed bronze figure
    x, y, yaw = S['confucius']
    fwd = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    mb.box(x - 0.6, y - 0.6, 0.0, x + 0.6, y + 0.6, 1.0, 1)
    res = bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=16, radius1=0.48, radius2=0.26, depth=1.75,
                                matrix=__import__('mathutils').Matrix.Translation((x, y, 1.0 + 0.875)))
    for v in res['verts']:
        d = 1.0 + 0.12 * noise.noise(v.co * 2.3)
        v.co.x = x + (v.co.x - x) * d
        v.co.y = y + (v.co.y - y) * d
    for v in res['verts']:
        v.co += fwd * 0.08 * max(0.0, (v.co.z - 1.0) / 1.75)               # leaning slightly forward
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = 2
    mb.sphere((x + fwd.x * 0.14, y + fwd.y * 0.14, 3.0), 0.17, 2, seg=12, scale=(1, 1, 1.15))
    mb.cyl((x, y, 2.75), (x + fwd.x * 0.05, y + fwd.y * 0.05, 2.88), 0.15, 2, seg=10)
    mb.finish(recalc=False)


def build(M0, C):
    M = materials()
    boiler_lane(C, M)
    garden_wall(C, M)
    pond(C, M)
    footbridge(C, M)
    pavilion(C, M)
    hedges(C, M)
    benches(C, M)
    arch_gate(C, M)
    lotus(C, M)
    sculptures(C, M)
    print('[garden] built')
