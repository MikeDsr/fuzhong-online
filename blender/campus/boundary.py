"""Campus enclosure along the site boundary (site.json 'boundary', the surveyed red line), wherever no
building stands on it (owner: close the campus off).

Two kinds, from the references (官网 十六景 / 校园景色: black iron railings along the roads, a palisade
seen from the sports ground; satellite view refs/campus/map_satellite.jpg: housing right against the
east and west sides):
  * street sides (十里店南街 in the north, the road past 南门 in the south): black iron palisade with
    spear tips on a grey stone plinth, square stone piers every 3.6 m;
  * neighbour sides (east and west): a 2.5 m plastered wall with a grey tile coping and piers.
Each bay is its own mesh island, so terrain.apply() lets the enclosure follow the ground levels.
GUESSES: heights, spacing, colours, which sides get which kind (no close photo of the boundary).
"""
import math
from mathutils import Vector
from cbuild import MB, mat

CLEAR = 1.6                   # skip boundary stretches closer than this to a building (it is the wall there)
GATE_N = (-17.5, 9.5)         # the north gate model (gate, guard house, its side walls) stands here
STEP = 0.5
SOUTH_IN = 2.1               # the south run is set in to the 南门 gate's outer face


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length


def _pip(p, poly):
    ins = False
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        if (a.y > p.y) != (b.y > p.y) and p.x < a.x + (p.y - a.y) * (b.x - a.x) / (b.y - a.y):
            ins = not ins
    return ins


def _near_building(p, polys):
    for poly in polys:
        if _pip(p, poly):
            return True
        n = len(poly)
        if any(_seg_dist(p, poly[i], poly[(i + 1) % n]) < CLEAR for i in range(n)):
            return True
    return False


def _nearest_on(p, polys):
    best, bq = 1e9, None
    for poly in polys:
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            ab = b - a
            t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
            q = a + ab * t
            if (q - p).length < best:
                best, bq = (q - p).length, q
    return best, bq


def _gate_end(gate):
    """Where the fence meets the east end wall of the modelled 南门 (narrower than its outline on the site plan:
    a 3 m opening was left there; owner 2026-12-24)."""
    c, u, n = (Vector(gate[k]) for k in ('c', 'u', 'n'))
    return c - u * (gate['w'] / 2 + 0.05) + n * 2.2


def runs(boundary, buildings, roads=(), gate=None):
    """[(kind, a, b)]: the enclosure only where the campus is open. A boundary point is 'covered' when a
    building stands on the red line or within REACH metres inside it (the building is the edge there:
    owner, no railing in front of the buildings by the gate). An open stretch follows the red line and is
    joined to the neighbouring building's wall; a short gap between two buildings is closed straight
    from one building corner to the other, in line with their walls."""
    ring = [Vector((x, y)) for x, y in boundary]
    polys = [[Vector(q) for q in b['polygon']] for b in buildings]
    rpolys = [[Vector(q) for q in r['ext'][0]] for r in roads]
    area = sum(ring[i].x * ring[(i + 1) % len(ring)].y - ring[(i + 1) % len(ring)].x * ring[i].y for i in range(len(ring)))
    REACH = 10.0
    out, ends = [], []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        d = b - a
        L = d.length
        if L < 1.0:
            continue
        u = d / L
        nin = Vector((-u.y, u.x)) if area > 0 else Vector((u.y, -u.x))
        north = a.y < 5 and b.y < 5
        south = a.y > 230 and b.y > 230
        kind = 'fence' if (north or south) else 'wall'
        if south:                                  # owner: in line with the 南门's outer face (2.1 m inside
            a, b = a + nin * SOUTH_IN, b + nin * SOUTH_IN   # the red line), not a second layer behind it
            d = b - a
        # street sides: a building set back up to REACH from the line is the edge (by the north gate). Neighbour
        # sides: only a building standing at the line; a walkable gap behind it is closed along the line
        # (owner: the open strip south of the 餐厅 must be walled and joined to the wall further on)
        probes = (1, 2.5, 4, 5.5, 7, 8.5, REACH) if kind == 'fence' else (1, 2.0)
        k = max(1, int(L / STEP))
        free, road = [], []
        for j in range(k + 1):
            p = a + d * (j / k)
            cov = _near_building(p, polys) or any(_pip(p + nin * t, poly) for t in probes for poly in polys)
            if north and GATE_N[0] < p.x < GATE_N[1]:
                cov = True
            on_road = False   # (no road crosses the red line: the gates have their own openings; owner: the
                              # stretch west of the 南门 must be closed too)
            free.append(not cov and not on_road)
            road.append(on_road)
        j = 0
        while j <= k:
            if not free[j]:
                j += 1
                continue
            j0 = j
            while j <= k and free[j]:
                j += 1
            pa, pb = a + d * (j0 / k), a + d * ((j - 1) / k)
            ca = j0 > 0 and not road[j0 - 1]           # ends that meet a building stretch (not a ring corner,
            cb = j - 1 < k and not road[j]              # not a road opening): those get joined to the wall
            if (pb - pa).length < 0.4:
                continue
            da, qa = _nearest_on(pa, polys)
            db, qb = _nearest_on(pb, polys)
            if ca and cb and (pb - pa).length < 12.0 and da < 14 and db < 14:
                out.append((kind, qa, qb))             # short gap: wall/fence from corner to corner
                continue
            if (pb - pa).length >= 1.0:
                out.append((kind, pa, pb))
            for c, dd, q, e in ((ca, da, qa, pa), (cb, db, qb, pb)):
                if gate and c and kind == 'fence' and (q - _gate_end(gate)).length < 5.0:
                    out.append((kind, e, _gate_end(gate)))
                elif c and 0.3 < dd < 14:
                    out.append((kind, e, q + (e - q).normalized() * 0.05))   # join the building's wall
    return out


def build(C, boundary, buildings, roads=(), gate=None):
    stone = mat('bnd_stone', (0.36, 0.355, 0.34), rough=0.8, var=0.4, var_scale=4, dark=0.8, bump=0.05, bump_scale=30)
    iron = mat('fence_bnd_iron', (0.02, 0.022, 0.024), rough=0.45, metal=0.6)
    plaster = mat('bnd_plaster', (0.62, 0.60, 0.56), rough=0.85, var=0.35, var_scale=0.8, dark=0.85)
    tile = mat('bnd_coping', (0.13, 0.135, 0.14), rough=0.6)
    F = MB('fence_bnd', [iron], C)     # 'fence_' -> vertex bake, like the sports fences
    S = MB('bnd_stonework', [stone, plaster, tile], C)

    def obox(mb, c, u, lu, ln, z0, z1, m=0):
        """Box centred on c (2D) with half-sizes along u / its normal."""
        nrm = Vector((-u.y, u.x))
        pts = [c - u * lu - nrm * ln, c + u * lu - nrm * ln, c + u * lu + nrm * ln, c - u * lu + nrm * ln]
        V = [mb.bm.verts.new((p.x, p.y, z0)) for p in pts] + [mb.bm.verts.new((p.x, p.y, z1)) for p in pts]
        for ix in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            f = mb.bm.faces.new([V[i] for i in ix])
            f.material_index = m
        return V

    piers = []
    for kind, a, b in runs(boundary, buildings, roads, gate):
        d = b - a
        L = d.length
        u = d / L
        sp = 3.6 if kind == 'fence' else 4.0
        nb = max(1, round(L / sp))
        if kind == 'fence' and L / nb > 1.25 * sp:
            nb += 1
        bay = L / nb
        for i in range(nb + 1):                                   # piers with flat stone caps
            c = a + u * (i * bay)
            if any((c - q).length < 0.05 for q in piers):       # the joint starts at the run's last pier
                continue
            piers.append(c)
            if kind == 'fence':
                obox(S, c, u, 0.26, 0.26, 0.0, 2.4, 0)
                obox(S, c, u, 0.31, 0.31, 2.4, 2.5, 0)
                obox(S, c, u, 0.24, 0.24, 2.5, 2.56, 0)
            else:
                obox(S, c, u, 0.28, 0.28, 0.0, 2.6, 1)
                obox(S, c, u, 0.34, 0.34, 2.6, 2.72, 2)
        for i in range(nb):                                       # bays
            c = a + u * ((i + 0.5) * bay)
            half = bay / 2 - 0.26
            if half <= 0.1:
                continue
            if kind == 'fence':
                # 通透式围墙: a 0.9 m stone base wall with a cap, iron railing between the piers
                obox(S, c, u, half, 0.18, 0.0, 0.9, 0)
                obox(S, c, u, half, 0.23, 0.9, 0.98, 0)
                for z in (1.12, 2.02):                            # rails
                    obox(F, c, u, half, 0.022, z - 0.025, z + 0.025)
                nbars = max(2, int(2 * half / 0.13))
                for k in range(nbars):
                    p = c + u * (-half + (k + 0.5) * 2 * half / nbars)
                    # bars start inside the base wall (z 0.3): the iron is then not 'up in the air' for
                    # terrain.apply and follows the ground with the wall (owner: floating panels)
                    obox(F, p, u, 0.011, 0.011, 0.3, 2.12)
                    F.cyl((p.x, p.y, 2.12), (p.x, p.y, 2.22), 0.022, 0, seg=4, smooth=False, r2=0.002)   # spear tip
            else:
                obox(S, c, u, half, 0.14, 0.0, 2.45, 1)          # wall
                obox(S, c, u, half, 0.2, 2.45, 2.55, 2)          # coping
                obox(S, c, u, half, 0.16, 0.0, 0.35, 0)          # stone base course
    F.finish(recalc=False)
    S.finish(recalc=False)
