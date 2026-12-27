"""Nothing of the campus reaches into the rooms of 科技馆, 小会议厅 and 图书馆: window sills of the 行政楼 (wall to wall with the 科技馆), ends of the
boundary wall and the like stood up to half a metre inside. Vertices found there go back into the thickness of the wall next to them.
run() at the end of build_campus.py, after everything stands at its place."""
import math

import bpy
from mathutils import Vector

import kejiguan_plan as KP
import library_plan as LP

IN = .05                 # so far behind the wall's inner face
E = .004


def _box(p, x0, y0, x1, y1):
    """The nearest way out of the rectangle, or None when p is not inside."""
    d = [(p.x - x0, 0), (x1 - p.x, 1), (p.y - y0, 2), (y1 - p.y, 3)]
    if min(d)[0] <= E:
        return None
    k = min(d)[1]
    return Vector((x0 - IN if k == 0 else x1 + IN if k == 1 else p.x, y0 - IN if k == 2 else y1 + IN if k == 3 else p.y, p.z))


def moved(p):
    T = KP.TW
    if KP.GF + .01 < p.z < KP.ZC[3] and not (p.x > KP.XN - T - E and p.y > KP.YNO - T - E):
        q = _box(p, KP.XE + T, KP.YN + T, KP.XW - T, KP.YS - T)
        if q:
            return q
    if KP.M_FRONT + .01 < p.z < KP.M_ZC:
        q = _box(p, *KP.MI)
        if q:
            return q
    if LP.ZF[0] + .01 < p.z < LP.ZC[2]:
        dx, dy = p.x - LP.CCX, p.y - LP.CCY
        r = math.hypot(dx, dy)
        if r < LP.RI - E:
            k = (LP.RI + IN) / max(r, .01)
            return Vector((LP.CCX + dx * k, LP.CCY + dy * k, p.z))
        if not (p.x < LP.CCX and p.y < LP.CCY + .2):
            q = _box(p, LP.XM, LP.MYN, LP.X1, LP.MYS)
            if q:
                return q
        if p.z < LP.ZC[1] and p.x < LP.XM and not (p.x < LP.XD + .13 and abs(p.y - LP.YC) < 2.49):
            q = _box(p, LP.X0, LP.Y0, LP.XM + 5, LP.Y1)
            if q:
                return q
    return None


def run():
    for o in bpy.data.objects:
        if o.type != 'MESH' or not o.data.vertices or o.name.startswith('door_') or any(c.name in ('kjg_in', 'library_in') for c in o.users_collection):
            continue
        M = o.matrix_world
        B = [M @ Vector(c) for c in o.bound_box]
        if max(b.x for b in B) < 50 or min(b.x for b in B) > 133 or max(b.y for b in B) < -3 or min(b.y for b in B) > 69 or o.data.users > 1:
            continue
        inv, n, far = M.inverted(), 0, 0
        for v in o.data.vertices:
            p = M @ v.co
            q = moved(p)
            if q:
                far = max(far, (q - p).length)
                v.co = inv @ q
                n += 1
        if n:
            print(f'[clear_rooms] {o.name}: {n} vertices out of the rooms (up to {far:.2f} m)')
