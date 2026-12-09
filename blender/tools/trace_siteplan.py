"""Trace the published site plan (refs/siteplan/site_plan_gov.jpg, 1:500) into blender/campus/site.json.

    python blender/tools/trace_siteplan.py [--vis out.png]

Needs numpy + opencv-python-headless. Every number here comes from the plan:
  * survey calibration: 8 labelled corner coordinates of the new buildings (X = northing, Y = easting,
    1996 Lanzhou grid). Fit residuals are <= 0.25 m, scale 0.1827 m/px, drawing is north-up.
  * existing buildings (hatched) are flood-filled from a seed inside each outline.
  * new buildings (thick outline, no hatch) use their surveyed corners directly.
Campus frame (= Blender world): origin at the centre of the north gate's roof, +Y into campus
(perpendicular to 十里店南街, pointing SSW), +X along the street (WNW), metres.
"""
import json
import math
import sys
import os
import numpy as np
import cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import site_corrections   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLAN = os.path.join(ROOT, 'refs/siteplan/site_plan_gov.jpg')
OUT = os.path.join(ROOT, 'blender/campus/site.json')

# ---------------------------------------------------------------- calibration (pixel -> survey metres)
SURVEY = {  # name: (pixel x, pixel y, X northing, Y easting)
    'A': (749.1, 990.4, 557677.568, 541924.423), 'B': (863.8, 1030.4, 557670.218, 541944.946),
    'C': (872.0, 1192.6, 557640.640, 541946.575), 'D': (665.6, 1231.4, 557633.44, 541908.61),
    'E': (777.6, 1272.8, 557626.064, 541929.136), 'F': (829.8, 1314.8, 557618.421, 541938.614),
    'G': (1245.5, 1326.1, 557616.104, 542014.792), 'H': (1204.5, 1444.9, 557594.074, 542006.904),
}


def fit_similarity():
    A, r = [], []
    for x, y, N, E in SURVEY.values():
        A += [[x, -y, 1, 0], [-y, -x, 0, 1]]
        r += [E, N]
    s, *_ = np.linalg.lstsq(np.array(A), np.array(r), rcond=None)
    return s


SIM = fit_similarity()


def px_to_en(x, y):
    a, b, c, d = SIM
    return a * x - b * y + c, -(b * x + a * y) + d


# campus frame: street runs at 20.0 deg below image-east; origin = north gate roof centre
GATE_PX = (1585.75, 586.0)
STREET_DEG = 20.0
O_E, O_N = px_to_en(*GATE_PX)
_t = math.radians(STREET_DEG)
XH = (-math.cos(_t), math.sin(_t))      # +X: along the street, WNW
YH = (-math.sin(_t), -math.cos(_t))     # +Y: into campus, SSW


def en_to_campus(E, N):
    dE, dN = E - O_E, N - O_N
    return round(dE * XH[0] + dN * XH[1], 2), round(dE * YH[0] + dN * YH[1], 2)


def px_to_campus(x, y):
    return en_to_campus(*px_to_en(x, y))


# ---------------------------------------------------------------- existing buildings (hatched)
# id: (name on plan, floors, [seed pixels])  -- floors as labelled on the plan
EXISTING = {
    # label partly hidden under the outline; reads "…配电综合楼". Text over the hatch defeats the
    # flood fill here, so its outline is given directly (pixels).
    'peidian_zonghe': ('配电综合楼', 4, {'outline': [(926, 339), (978, 360), (940, 460), (887, 441)]}),
    'baogaoting': ('报告厅', 2, [(990, 420)]),
    'kejilou': ('科技楼', 4, [(1180, 480)]),
    'bangonglou': ('办公楼', 5, [(1420, 560)]),
    'menfang': ('门房', 1, [(1622, 640)]),
    'dierketang': ('第二课堂综合楼', 5, [(1726, 668)]),
    'dorm2': ('2号学生公寓', 8, [(1940, 760)]),
    'dorm1': ('1号学生公寓', 5, [(2220, 870)]),
    'dorm16': ('学生公寓', 16, [(2240, 1030)]),
    'minzu_canting': ('民族餐厅', 3, [(2060, 1180)]),
    'xuesheng_canting': ('学生餐厅', 3, [(2200, 1220)]),
    'tushuguan': ('图书馆', 4, [(900, 640)]),
    'old_teach4': ('原有教学楼', 4, [(850, 920)]),
    'old_teach6': ('原有教学楼', 6, [(1140, 980)]),
    'zhuxitai': ('主席台', 1, [(1846, 1460)]),
    'gym': ('体育训练馆', 2, [(925, 1700)]),
    'wc': ('公共厕所', 1, [(1756, 1935)]),
    'nandamen': ('南大门', 1, [(1235, 1942), (1380, 1965)]),
}

# new buildings (outlined, from the surveyed corners); floors / height as labelled
NEW = {
    'yitilou': ('艺体楼', 3, 16.9, ['A', 'B', 'E', 'D']),
    'zonghe_jiaoxue': ('综合教学楼', 6, 23.9, ['C', 'G', 'H', 'F']),
}

# campus boundary (用地红线), clockwise from the NW corner, pixels
# (north edge = the street-side red line at 20.0 deg, which the street-front buildings sit on)
BOUNDARY_PX = [(930, 314), (2475, 889), (2462, 945), (2440, 1200), (2385, 1195), (2318, 1185),
               (2290, 1345), (2110, 1305), (2058, 1740), (2045, 1860), (1993, 2130), (618, 1859),
               (724, 1320), (729, 1290), (632, 1287), (636, 1260), (681, 1180),
               (710, 1100), (739, 1020), (748, 940), (766, 890), (806, 785), (820, 700), (859, 590),
               (882, 530), (871, 500), (867, 470)]
# street edges (pixel y at x=1586, all parallel at 20.0 deg): campus red line / road centre / far edge
STREET_Y_PX = {'red_line': 564.0, 'centre': 518.0, 'far_edge': 471.5}
# south road (B585#) at 11.1 deg: campus-side red line and far edge, as pixel segments
SOUTH_ROAD_PX = {'red_line': [(274, 1792), (2468, 2223)], 'far_edge': [(272, 1881), (2369, 2292)]}
# old 6F teaching building: semicircle on the north wall = glass cylinder with the observatory dome
CYLINDER_PX = {'centre': (1162.5, 969.0), 'radius_px': 28.0}
# the main road from the north gate into campus: its east edge (pixels) and the 主席台 west face
# bound the 400 m track (standard: 84.39 m straights, 36.5 m inner radius, 8 x 1.22 m lanes)
ROAD_EAST_EDGE_PX = [(1531, 773), (1152, 1741)]


def trace(im, seeds):
    block = cv2.dilate((im < 165).astype(np.uint8), np.ones((3, 3), np.uint8))
    free = (block == 0).astype(np.uint8)
    reg = np.zeros(im.shape, np.uint8)
    for x, y in seeds:
        best = None
        for r in range(12):
            cand = [(x + dx, y + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                    if max(abs(dx), abs(dy)) == r and free[y + dy, x + dx]]
            if cand:
                best = cand[0]
                break
        lab = np.zeros((im.shape[0] + 2, im.shape[1] + 2), np.uint8)
        cv2.floodFill(free.copy(), lab, best, 2, flags=4 | (255 << 8))
        reg |= lab[1:-1, 1:-1]
    reg = cv2.morphologyEx(reg, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    cnts, _ = cv2.findContours(reg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnts, key=cv2.contourArea)
    filled = np.zeros_like(reg)
    cv2.drawContours(filled, [c], -1, 255, -1)
    filled = cv2.dilate(filled, np.ones((5, 5), np.uint8))       # out to the line centre
    cnts, _ = cv2.findContours(filled, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cnts, key=cv2.contourArea)
    return cv2.approxPolyDP(c, 1.8, True).reshape(-1, 2).tolist()


def fit_track(site):
    a, b = [np.array(px_to_campus(*q)) for q in ROAD_EAST_EDGE_PX]
    u = (a - b) / np.linalg.norm(a - b)                 # long axis, pointing to the street (north)
    if u[1] > 0:
        u = -u
    stand = np.array(next(x for x in site['buildings'] if x['id'] == 'zhuxitai')['polygon'])
    sc = stand.mean(0)
    w = np.array([-u[1], u[0]])                         # across the track
    if w[0] < 0:
        w = -w                                          # +X side = the road side (WNW)
    road = a + u * np.dot(sc - a, u)                    # road edge point level with the stand
    road_off = np.dot(road - sc, w)
    stand_face = np.max((stand - sc) @ w)               # stand face toward the track
    across = (road_off + stand_face) / 2                # centre the track in the gap
    centre = sc + w * across + u * 9.0                  # 9 m north of the stand centre (satellite)
    r_out = 36.5 + 8 * 1.22
    return {'centre': [round(float(v), 2) for v in centre], 'axis': [round(float(v), 4) for v in u],
            'straight': 84.39, 'r_inner': 36.5, 'lanes': 8, 'lane_w': 1.22,
            'gap_each_side': round(float((road_off - stand_face) / 2 - r_out), 2)}


def ccw(poly):
    a = sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))
    return poly if a < 0 else poly[::-1]   # signed-area sign flips: campus frame is right-handed


def main():
    im = cv2.imread(PLAN, 0)
    site = {'source': 'refs/siteplan/site_plan_gov.jpg (总平面布置图 1:500)',
            'frame': 'origin north-gate roof centre; +Y into campus (SSW); +X along street (WNW); metres',
            'north': [round(XH[1], 4), round(YH[1], 4)],   # true north as a campus-frame unit vector
            'buildings': [], 'boundary': [], 'px_scale_m': round(float(math.hypot(SIM[0], SIM[1])), 5)}
    vis = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    for bid, (name, floors, seeds) in EXISTING.items():
        px = seeds['outline'] if isinstance(seeds, dict) else trace(im, seeds)
        poly = ccw([list(px_to_campus(x, y)) for x, y in px])
        site['buildings'].append({'id': bid, 'name': name, 'floors': floors, 'status': 'existing',
                                  'polygon': poly})
        cv2.polylines(vis, [np.array(px, np.int32)], True, (0, 0, 255), 2)
    for bid, (name, floors, h, keys) in NEW.items():
        px = [SURVEY[k][:2] for k in keys]
        poly = ccw([list(en_to_campus(SURVEY[k][3], SURVEY[k][2])) for k in keys])
        site['buildings'].append({'id': bid, 'name': name, 'floors': floors, 'height': h,
                                  'status': 'new (planned in this drawing)', 'polygon': poly})
        cv2.polylines(vis, [np.array(px, np.int32)], True, (0, 160, 0), 3)
    site['boundary'] = ccw([list(px_to_campus(x, y)) for x, y in BOUNDARY_PX])
    site['south_road'] = {k: [list(px_to_campus(*q)) for q in v] for k, v in SOUTH_ROAD_PX.items()}
    cx, cy = px_to_campus(*CYLINDER_PX['centre'])
    site['features'] = {'old_teach6_cylinder': {'centre': [cx, cy],
                                                'radius': round(CYLINDER_PX['radius_px'] * site['px_scale_m'], 2)}}
    site['track'] = fit_track(site)
    # street: signed campus-frame Y of each line (they are parallel to X by construction)
    site['street_y'] = {k: px_to_campus(GATE_PX[0], v)[1] for k, v in STREET_Y_PX.items()}
    cv2.polylines(vis, [np.array(BOUNDARY_PX, np.int32)], True, (255, 0, 255), 2)
    site_corrections.apply(site)                  # owner corrections (names, library, garden)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(site, f, ensure_ascii=False, indent=1)
    print('wrote', OUT, len(site['buildings']), 'buildings')
    for b in site['buildings']:
        p = np.array(b['polygon'])
        area = 0.5 * abs(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1)))
        print(f"  {b['id']:16s} {b['name']:8s} {b['floors']:2d}F  {area:7.0f} m2  {len(p):2d} pts")
    if '--vis' in sys.argv:
        cv2.imwrite(sys.argv[sys.argv.index('--vis') + 1], cv2.resize(vis, None, fx=0.5, fy=0.5)[0:1170, 150:1300])


if __name__ == '__main__':
    main()
