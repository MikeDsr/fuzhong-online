"""Sports ground surroundings: the rubber apron around the track, the long iron fence (with its gate
and display boards), the 五城路 signpost and banner lamps, library lamps, flagpoles and table-tennis
tables. Track + field surfaces are in build_campus.track() (natural grass / rubber detail textures);
the 主席台 is stand.py. Layout from plaza.json (blender/tools/layout_plaza.py).

Sources: refs/track/field_to_teach_west.jpg (west fence: dark green, red rubber right up to it; the owner
does not want the display boards in the game), refs/wucheng_road/signpost_wucheng.jpg (north fence: black bars with an
ornamental band of rings at the top; blue table-tennis tables; the signpost),
refs/wucheng_road/road_east.jpg (black lamps with a white lantern and two purple banners).
GUESSES: fence heights (~1.9-2.0 m), post spacing, the gate design (a plain double iron gate, shown
open), flagpole heights (owner: on the north side of the ground, near the middle),
the banners (plain purple: their text is not legible), the side flagpoles' flags (none).
"""
import math
import bmesh
from mathutils import Vector
from cbuild import MB, mat, frange
import plaza
from plaza import D

plaza.TEX_SIZE.update({'grass_field': 4.0, 'track_rubber': 2.0, 'brick_lib': 2.0, 'stone_base': 2.4})
Z_APRON = 0.022


def panel_mat(tex):
    """detail_<tex> material for a picture mapped 0..1 (signs, murals): sharp image x baked light."""
    plaza.TEX_SIZE.setdefault(tex, 1.0)
    return plaza.detail_mat(tex, 0.6)


def quad_uv(mb, pts, uvs, mat_i=0):
    """One quad with explicit 'detail' UVs (pts CCW seen from the front)."""
    bm = mb.bm
    uvl = bm.loops.layers.uv.get('detail') or bm.loops.layers.uv.new('detail')
    f = bm.faces.new([bm.verts.new(p) for p in pts])
    f.material_index = mat_i
    for lp, uv in zip(f.loops, uvs):
        lp[uvl].uv = uv
    return f


def build(M, C):
    iron = mat('fence_black', (0.025, 0.025, 0.027), rough=0.45, metal=0.6)
    green = mat('fence_green', (0.025, 0.06, 0.04), rough=0.45, metal=0.5)
    apron(C)
    fence_north(C, iron)
    fence_west(C, green)
    gate(C, iron)
    signpost(C)
    lamps(C, iron)
    flagpoles(C)
    tables(C)
    garden_pieces(C)
    courts(C)


def apron(C):
    a = MB('sports_apron', [plaza.detail_mat('track_rubber', 0.9)], C)
    for p in D['sports_apron']:
        plaza.slab(a, p, Z_APRON)
    plaza.weld(a)
    plaza.detail_uv(a)
    a.finish(recalc=False)


def _run(a, b):
    a, b = Vector((*a, 0)), Vector((*b, 0))
    d = b - a
    L = d.length
    return a, d / L, L


def palisade(mb, a, b, h, post_sp=2.5, bar_sp=0.13, ornament=False):
    """Iron railing from a to b: square posts with ball caps, three rails, square bars, and (north
    run) a band of rings between the upper rails."""
    a, u, L = _run(a, b)
    n = Vector((-u.y, u.x, 0))
    np_ = max(1, round(L / post_sp))
    sp = L / np_
    for i in range(np_ + 1):
        p = a + u * (i * sp)
        mb.box(p.x - 0.05, p.y - 0.05, 0.0, p.x + 0.05, p.y + 0.05, h + 0.1, 0)
        mb.sphere((p.x, p.y, h + 0.16), 0.06, seg=10)
    for z in (0.12, h - 0.45 if ornament else h * 0.5, h - 0.05):
        mb.bar(a + Vector((0, 0, z)), a + u * L + Vector((0, 0, z)), 0.03, 0.04, 0)
    nb = int(L / bar_sp)
    for i in range(1, nb):
        p = a + u * (i * L / nb)
        mb.box(p.x - 0.008, p.y - 0.008, 0.12, p.x + 0.008, p.y + 0.008, h + 0.04, 0)
    if ornament:                                     # rings between the two upper rails
        zc, rr = h - 0.25, 0.13
        nr = int(L / 0.33)
        for i in range(nr):
            c = a + u * ((i + 0.5) * L / nr) + Vector((0, 0, zc))
            k = 10
            for j in range(k):
                a0, a1 = 2 * math.pi * j / k, 2 * math.pi * (j + 1) / k
                p0 = c + u * (rr * math.cos(a0)) + Vector((0, 0, rr * math.sin(a0)))
                p1 = c + u * (rr * math.cos(a1)) + Vector((0, 0, rr * math.sin(a1)))
                mb.bar(p0, p1, 0.012, 0.014, 0)


def fence_north(C, iron):
    mb = MB('fence_north', iron, C)
    a, b = D['fence']['north']
    palisade(mb, a, b, 1.9, ornament=True)
    if 'south' in D['fence']:                         # south end of the ground (photos from the track)
        a, b = D['fence']['south']
        palisade(mb, a, b, 1.9)
    mb.finish(recalc=False)


def fence_west(C, green):
    mb = MB('fence_west', green, C)
    for a, b in D['fence']['west']:
        palisade(mb, a, b, 2.0)
    mb.finish(recalc=False)


def gate(C, iron):
    """Double iron gate in the west fence (owner: a little south-east of the teaching building),
    leaves swung open into the sports ground."""
    mb = MB('fence_gate', iron, C)
    (x0, y0), (x1, y1) = D['fence']['gate']
    a, u, L = _run((x0, y0), (x1, y1))
    into = Vector((-1, 0, 0))                        # the field is on the -X side
    for p in (a, a + u * L):
        mb.box(p.x - 0.13, p.y - 0.13, 0.0, p.x + 0.13, p.y + 0.13, 2.4, 0)
        mb.sphere((p.x, p.y, 2.5), 0.1, seg=12)
    leaf = L / 2 - 0.15
    for hinge, sgn in ((a + u * 0.15, 1), (a + u * (L - 0.15), -1)):
        ang = math.radians(75)
        d = (u * sgn * math.cos(ang) + into * math.sin(ang)).normalized()
        e = hinge + d * leaf
        for z in (0.1, 1.0, 2.0):
            mb.bar(hinge + Vector((0, 0, z)), e + Vector((0, 0, z)), 0.04, 0.05, 0)
        for p in (hinge, e):
            mb.box(p.x - 0.03, p.y - 0.03, 0.06, p.x + 0.03, p.y + 0.03, 2.05, 0)
        nb = int(leaf / 0.13)
        for i in range(1, nb):
            p = hinge + d * (i * leaf / nb)
            mb.box(p.x - 0.009, p.y - 0.009, 0.1, p.x + 0.009, p.y + 0.009, 2.15, 0)
            mb.cyl((p.x, p.y, 2.15), (p.x, p.y, 2.25), 0.02, seg=4, r2=0.001)     # spear tips
    mb.finish(recalc=False)


def signpost(C):
    """五城路 signpost: blue name post (+X side) and orange direction post (-X side), facing 五城路."""
    x, y = D['signpost']
    bw, ow, h = 0.56, 0.42, 2.6
    blue = mat('sign_blue', (0.02, 0.07, 0.30), rough=0.5)
    orange = mat('sign_orange', (0.80, 0.30, 0.02), rough=0.5)
    body = MB('sign_wucheng_posts', [blue, orange], C)
    xb0, xb1 = x + 0.03, x + 0.03 + bw                 # blue post
    xo0, xo1 = x - 0.03 - ow, x - 0.03                 # orange post
    body.box(xb0, y, 0.0, xb1, y + 0.22, h, 0)
    body.box(xo0, y, 0.0, xo1, y + 0.2, h, 1)
    body.box(xo1, y + 0.06, 1.0, xb0, y + 0.14, 1.06, 1)
    body.box(xo1, y + 0.06, 2.2, xb0, y + 0.14, 2.26, 1)
    body.finish(recalc=False)
    f = MB('sign_wucheng_face', [panel_mat('sign_wucheng')], C)
    k = bw / (bw + ow)
    e = y - 0.003
    quad_uv(f, [(xb0, e, 0.0), (xb1, e, 0.0), (xb1, e, h), (xb0, e, h)], [(0, 0), (k, 0), (k, 1), (0, 1)])
    quad_uv(f, [(xo0, e, 0.0), (xo1, e, 0.0), (xo1, e, h), (xo0, e, h)], [(k, 0), (1, 0), (1, 1), (k, 1)])
    f.finish(recalc=False)


def lamp(mb, x, y, banners=None):
    """Black street lamp with a white lantern; banners = unit vector along which two banners hang."""
    mb.cyl((x, y, 0.0), (x, y, 0.55), 0.12, mat=0, seg=12)
    mb.cyl((x, y, 0.55), (x, y, 4.2), 0.06, mat=0, seg=10)
    mb.cyl((x, y, 4.2), (x, y, 4.32), 0.14, mat=0, seg=12)
    mb.sphere((x, y, 4.55), 0.2, mat=1, seg=14)
    mb.cyl((x, y, 4.75), (x, y, 4.85), 0.16, mat=0, seg=12, r2=0.04)
    if banners is not None:
        d = Vector((*banners, 0)).normalized()
        for sg in (1, -1):
            e = Vector((x, y, 0)) + d * sg * 0.6
            for z in (3.75, 2.35):
                mb.bar((x, y, z), (e.x, e.y, z), 0.025, 0.025, 0)
            c = Vector((x, y, 0)) + d * sg * 0.33
            n = Vector((-d.y, d.x, 0)) * 0.006
            mb.box(min(c.x - d.x * 0.25, c.x + d.x * 0.25) - abs(n.x), min(c.y - d.y * 0.25, c.y + d.y * 0.25) - abs(n.y), 2.35,
                   max(c.x - d.x * 0.25, c.x + d.x * 0.25) + abs(n.x), max(c.y - d.y * 0.25, c.y + d.y * 0.25) + abs(n.y), 3.72, 2)


def lamps(C, iron):
    globe = mat('lamp_globe', (0.85, 0.85, 0.82), rough=0.3)
    purple = mat('banner_purple', (0.22, 0.04, 0.30), rough=0.7)
    mb = MB('street_lamps', [iron, globe, purple], C)
    for x, y in D['wucheng_lamps']:
        lamp(mb, x, y, banners=(0, 1))               # banners across the road direction (photo)
    for x, y in D['lib_lamps']:
        lamp(mb, x, y)
    mb.finish(recalc=False)


def flagpoles(C):
    steel = mat('flagpole_steel', (0.7, 0.71, 0.72), rough=0.2, metal=1.0)
    stone = mat('flag_base', (0.30, 0.29, 0.27), rough=0.7)
    mb = MB('flagpoles', [steel, stone], C)
    hs = []
    for i, (x, y) in enumerate(D['flagpoles']):
        h = 12.0 if i == 1 else 10.5
        hs.append(h)
        mb.box(x - 0.6, y - 0.6, 0.0, x + 0.6, y + 0.6, 0.3, 1)
        mb.cyl((x, y, 0.3), (x, y, h), 0.07, seg=12, r2=0.045)
        mb.sphere((x, y, h + 0.06), 0.08, seg=10)
    mb.finish(recalc=False)
    x, y = D['flagpoles'][1]                          # national flag on the centre pole
    f = MB('flag_cn', [panel_mat('flag_cn')], C)
    w, hh, top = 2.4, 1.6, hs[1] - 0.1
    pts = [(x + 0.06, y, top - hh), (x + 0.06 + w, y + 0.25, top - hh), (x + 0.06 + w, y + 0.25, top), (x + 0.06, y, top)]
    quad_uv(f, pts, [(0, 0), (1, 0), (1, 1), (0, 1)])
    quad_uv(f, pts[::-1], [(0, 1), (1, 1), (1, 0), (0, 0)])
    f.finish(recalc=False)


def tables(C):
    top = mat('pingpong_blue', (0.03, 0.12, 0.40), rough=0.4)
    conc = mat('pingpong_base', (0.40, 0.40, 0.38), rough=0.8)
    white = mat('pingpong_line', (0.8, 0.8, 0.78), rough=0.6)
    mb = MB('pingpong', [top, conc, white], C)
    for x, y in D['pingpong']:
        mb.box(x - 1.37, y - 0.76, 0.70, x + 1.37, y + 0.76, 0.76, 0)
        for dx in (-0.9, 0.9):
            mb.box(x + dx - 0.12, y - 0.5, 0.0, x + dx + 0.12, y + 0.5, 0.70, 1)
        mb.box(x - 0.01, y - 0.85, 0.76, x + 0.01, y + 0.85, 0.92, 2)
    mb.finish(recalc=False)


# ---------------------------------------------------------------- 五彩广场 west lawns (library photos)
def _slab(mb, front, back_off, m=0):
    """Closed slab from 4 front corners (CCW seen from the front) pushed back by back_off."""
    bm = mb.bm
    a = [bm.verts.new(p) for p in front]
    b = [bm.verts.new(p + back_off) for p in front]
    for q in ([a[0], a[1], a[2], a[3]], [b[3], b[2], b[1], b[0]], [a[0], b[0], b[1], a[1]], [a[1], b[1], b[2], a[2]],
              [a[2], b[2], b[3], a[3]], [a[3], b[3], b[0], a[0]]):
        f = bm.faces.new(q)
        f.material_index = m


def _picture(name, tex, front, uvs, C):
    mb = MB(name, [panel_mat(tex)], C)
    n = (front[1] - front[0]).cross(front[3] - front[0]).normalized()
    pts = [p + n * 0.004 for p in front]
    quad_uv(mb, pts, uvs)
    return mb.finish(recalc=False)


def garden_pieces(C):
    """科學 SCIENCE sculpture (a leaning bar over a triangular slab on a granite plinth), the tilted
    stone book 知识本身就是力量, and park benches. Facing directions and sizes from the photos (GUESS
    +-20 %); every word on them copied from the photos."""
    from library import Face, fbox
    granite = plaza.detail_mat('granite', 0.7)
    dark = mat('sculpt_slate', (0.035, 0.045, 0.043), rough=0.45)
    grey = mat('sculpt_stone_grey', (0.17, 0.18, 0.18), rough=0.7)
    pl = MB('garden_plinths', [granite], C)
    body = MB('garden_sculptures', [dark, grey], C)
    Z = Vector((0, 0, 1))

    def frame(x, y, fx, fy):
        f = Vector((fx, fy, 0)).normalized()          # towards the viewer in the photo
        r = (-f).cross(Z)                               # viewer's right
        F = Face((x, y), r, 1.0)
        return F, f, r
    # 科學 SCIENCE: seen from the east (the camera stood between it and the 五彩 promenade)
    sx, sy = D['sculpture']
    F, f, r = frame(sx, sy, -0.82, 0.57)
    fbox(pl, F, -1.7, 1.7, 0.0, 0.5, -1.7, 1.7)
    P = F.P
    slab = [P(-1.55, 0.5, 0.2), P(0.95, 0.5, 0.55), P(0.95, 2.05, -0.1), P(-1.55, 1.05, -0.1)]
    _slab(body, slab, -F.n * 0.08)
    _picture('garden_science_slab', 'sculpt_science_slab', slab, [(0, 0), (1, 0), (1, 1), (0, 0.35)], C)
    b0, b1 = P(1.35, 0.5, 0.35), P(-0.15, 3.35, -0.05)           # the leaning bar
    ax = (b1 - b0).normalized()
    w = r * 0.28
    bar = [b0 - w, b0 + w, b1 + w, b1 - w]
    _slab(body, bar, -F.n * 0.24)
    _picture('garden_science_bar', 'sculpt_science_bar', bar, [(0, 0), (1, 0), (1, 1), (0, 1)], C)
    # stone book, leaning back on a low plinth, facing the stepping-stone path (east)
    bx, by = D['stone_book']
    F, f, r = frame(bx, by, -0.95, 0.3)
    fbox(pl, F, -1.3, 1.3, 0.0, 0.35, -0.9, 0.9)
    P = F.P
    book = [P(-1.0, 0.35, 0.45), P(1.0, 0.35, 0.45), P(1.0, 1.55, -0.25), P(-1.0, 1.55, -0.25)]
    _slab(body, book, -F.n * 0.3 + Z * 0.0, 1)
    _picture('garden_stone_book', 'sculpt_stone_book', book, [(0, 0), (1, 0), (1, 1), (0, 1)], C)
    plaza.detail_uv(pl)
    pl.finish()
    body.finish()
    # benches: orange-brown slats on black cast-iron ends (library photos)
    wood = mat('bench_wood', (0.38, 0.12, 0.04), rough=0.6)
    iron = mat('bench_iron', (0.02, 0.02, 0.02), rough=0.5, metal=0.5)
    be = MB('garden_benches', [wood, iron], C)
    for x, y, yaw in D['benches']:
        F = Face((x, y), (math.cos(yaw), math.sin(yaw)), 1.0)
        for s in (-0.75, 0.75):
            fbox(be, F, s - 0.04, s + 0.04, 0.0, 0.45, -0.25, 0.25, 1)
            fbox(be, F, s - 0.04, s + 0.04, 0.45, 0.85, -0.28, -0.2, 1)
        for k in range(4):
            fbox(be, F, -0.85, 0.85, 0.43, 0.46, -0.22 + 0.11 * k, -0.14 + 0.11 * k, 0)
        for k in range(3):
            fbox(be, F, -0.85, 0.85, 0.55 + 0.11 * k, 0.63 + 0.11 * k, -0.27, -0.24, 0)
    be.finish(recalc=False)


# ---------------------------------------------------------------- courts (school map board)
def courts(C):
    """2 basketball + 4 volleyball courts east of the ground (board). GUESSES: green acrylic surface with
    white lines, standard hoops and nets, sizes 14 x 26 / 9 x 18 m (the board is schematic)."""
    surf = mat('court_green', (0.05, 0.16, 0.09), rough=0.75, var=0.3, var_scale=1, dark=0.85)
    edge = mat('court_edge', (0.16, 0.06, 0.04), rough=0.8, var=0.3, var_scale=1, dark=0.85)
    white = mat('line_white', (0.80, 0.80, 0.78), rough=0.8)
    pad = MB('court_pads', [edge, surf], C)
    for p in D['court_pad']:
        plaza.slab(pad, p, 0.04, 0.0, 0)
    for c in D['courts']:
        (x, y), w, l = c['c'], c['w'], c['l']
        pad.box(x - w / 2, y - l / 2, 0.0, x + w / 2, y + l / 2, 0.045, 1)
    plaza.weld(pad)
    pad.finish(recalc=False)
    ln = MB('court_lines', [white], C)
    z = 0.047

    def seg(a, b, wd=0.05):
        ln.bar(Vector((a[0], a[1], z)), Vector((b[0], b[1], z)), wd, 0.004)

    def arc(cx, cy, r, a0, a1, n=24):
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
        for p, q in zip(pts, pts[1:]):
            seg(p, q)

    gear = MB('court_gear', [mat('court_post', (0.08, 0.12, 0.30), rough=0.4, metal=0.5),
                             mat('backboard', (0.85, 0.86, 0.86), rough=0.3), mat('rim_orange', (0.75, 0.2, 0.03), rough=0.4),
                             mat('net_dark', (0.03, 0.03, 0.03), rough=0.8)], C)
    for c in D['courts']:
        (x, y), w, l = c['c'], c['w'], c['l']
        x0, x1, y0, y1 = x - w / 2, x + w / 2, y - l / 2, y + l / 2
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            seg(a, b)
        seg((x0, y), (x1, y))
        if c['kind'] == 'basketball':
            arc(x, y, 1.8, 0, 2 * math.pi, 32)
            for e in (-1, 1):
                yb = y + e * l / 2
                ry = yb - e * 1.575                                   # rim centre
                seg((x - 2.45, yb), (x - 2.45, yb - e * 5.8))         # key
                seg((x + 2.45, yb), (x + 2.45, yb - e * 5.8))
                seg((x - 2.45, yb - e * 5.8), (x + 2.45, yb - e * 5.8))
                arc(x, yb - e * 5.8, 1.8, (0 if e < 0 else math.pi), (math.pi if e < 0 else 2 * math.pi), 16)
                arc(x, ry, 6.75, (0.1 if e < 0 else math.pi + 0.1), (math.pi - 0.1 if e < 0 else 2 * math.pi - 0.1), 40)
                # hoop: post behind the end line, arm, backboard, rim, net
                py = yb + e * 1.0
                gear.box(x - 0.1, py - 0.1, 0.0, x + 0.1, py + 0.1, 3.3, 0)
                gear.bar(Vector((x, py, 3.2)), Vector((x, yb - e * 1.15, 3.2)), 0.08, 0.08, 0)
                gear.box(x - 0.9, yb - e * 1.2 - 0.02, 2.9, x + 0.9, yb - e * 1.2 + 0.02, 3.95, 1)
                gear.cyl((x, ry, 3.05), (x, ry, 3.07), 0.23, 2, seg=16)
                gear.cyl((x, ry, 3.05), (x, ry, 2.65), 0.21, 3, seg=10, r2=0.14)
        else:
            for e in (-1, 1):
                seg((x0, y + e * 3.0), (x1, y + e * 3.0))
                px = x + e * (w / 2 + 0.6)
                gear.cyl((px, y, 0.0), (px, y, 2.55), 0.045, 0, seg=8)
            gear.box(x - w / 2 - 0.6, y - 0.015, 2.43, x + w / 2 + 0.6, y + 0.015, 2.5, 1)    # net top band
            gear.box(x - w / 2 - 0.5, y - 0.005, 1.55, x + w / 2 + 0.5, y + 0.005, 2.43, 3)   # net (solid, dark)
    ln.finish(recalc=False)
    gear.finish(recalc=False)
