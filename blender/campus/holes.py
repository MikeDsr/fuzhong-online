"""The holes in the outer walls of 图书馆, 科技馆 and 小会议厅, for the web (bake.json `frame.windows`, web/src/portal.ts): inside, only what is
seen through one of them is drawn of the campus. From the plans alone, no Blender needed.
One hole = [x0, y0, x1, y1, z0, z1, nx, ny, part]: a piece of the walls' inner face (campus metres), the way out, and the storey whose
walls it is in (annex.ts: 9 = the hall, 30 = seen from several storeys).
"""
import math

import kejiguan_plan as KP
import library_plan as LP

HALL, EVERY = 9, 30


def _wall(axis, c, out, part, spans):
    """spans: (t0, t1, z0, z1) in the wall axis = c."""
    r = []
    for t0, t1, z0, z1 in spans:
        q = [t0, c, t1, c] if axis == 'x' else [c, t0, c, t1]
        r.append([round(v, 3) for v in (*q, z0, z1)] + ([0, out] if axis == 'x' else [out, 0]) + [part])
    return r


def library():
    H = []
    c = LP.XD + .12
    H += _wall('y', c, -1, 0, [(LP.YC - 1.78, LP.YC + 1.78, LP.ZF[0], LP.ZC[0])]) + _wall('y', c, -1, 1, [(LP.YC - 1.78, LP.YC + 1.78, LP.ZF[1], LP.ZC[1])])
    H += _wall('x', LP.Y1, 1, 0, [(*LP.SD, LP.ZF[0], LP.ZF[0] + LP.SD_H)])
    for k in range(3):
        if k < 2:
            z = (1.75, LP.ZC[0]) if k == 0 else (LP.ZF[1], LP.ZC[1])
            H += _wall('y', LP.X0, -1, k, [(t - 1, t + 1, *z) for t in LP.FRONT_WIN]) + _wall('x', LP.Y0, -1, k, [(t - 1, t + 1, *z) for t in LP.NORTH_WIN])
        s, h = LP.row(k)
        h += LP.W2 if k == 2 else 0
        W = lambda L: [(t - LP.W2, t + LP.W2, s, h) for t in L]                                      # noqa: E731
        H += _wall('y', LP.XM, -1, k, W(LP.E_WIN) + ([(t - LP.E3['r'], t + LP.E3['r'], LP.E3['sill'], LP.E3['spring'] + LP.E3['r']) for t in LP.E3_WIN] if k == 2 else []))
        H += _wall('x', LP.MYS, 1, k, W(LP.S_WIN)) + _wall('y', LP.X1, 1, k, W(LP.W_WIN)) + _wall('x', LP.MYN, -1, k, W(LP.N_WIN))
        for a0, a1 in LP.CYL_WIN:
            a, b, m = (math.radians(v) for v in (a0, a1, (a0 + a1) / 2))
            P = lambda q: (LP.CCX + LP.RI * math.cos(q), LP.CCY + LP.RI * math.sin(q))                # noqa: E731
            H.append([round(v, 3) for v in (*P(a), *P(b), LP.ZF[k] + .85, LP.ZF[k] + 2.75, math.cos(m), math.sin(m))] + [k])
    return H


def kjg():
    T = KP.TW
    x0, x1, xn, y0, y1, yn = KP.XE + T, KP.XW - T, KP.XN - T, KP.YN + T, KP.YS - T, KP.YNO - T
    W = lambda L: [(t - r, t + r, a, b) for t, r, a, b in L]                                          # noqa: E731
    H = _wall('x', y1, 1, 0, [(x - 1.0, x + 1.0, KP.GF, KP.GF + 3.1) for x in KP.DOORS])
    a, b, h = KP.NOTCH_DOOR
    H += _wall('y', xn, 1, 0, [(a, b, KP.GF, KP.GF + h)])
    for k in range(KP.NF):
        n = KP.north(k)
        H += _wall('x', y0, -1, EVERY, W([w for w in n if w[0] < 54.2])) + _wall('x', y0, -1, k, W([w for w in n if w[0] >= 54.2]))
        H += _wall('x', y1, 1, k, W(KP.south(k))) + _wall('y', x1, 1, k, W(KP.west(k))) + _wall('y', xn, 1, k, W(KP.notch_w(k))) + _wall('x', yn, 1, EVERY, W(KP.strip(k)))
    a, b, h = KP.M_DOOR
    H += _wall('y', KP.MI[0], -1, HALL, [(a, b, KP.M_REAR, KP.M_REAR + h)]) + _wall('y', KP.MI[2], 1, HALL, [(y - .85, y + .85, *KP.M_WZ) for y in KP.M_WIN])
    return H


if __name__ == '__main__':                                            # put them into bake.json files that were baked without them
    import json
    import sys
    for p in sys.argv[1:]:
        m = json.load(open(p, encoding='utf8'))
        m['frame']['windows'] = library() if 'library_in' in p else kjg()
        json.dump(m, open(p, 'w', encoding='utf8'))
        print(p, len(m['frame']['windows']), 'holes')
