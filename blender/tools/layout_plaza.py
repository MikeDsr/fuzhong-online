"""Layout of the 五彩广场 garden block, the roads around it and the gate forecourt.

  python blender/tools/layout_plaza.py        (needs shapely)

Writes blender/campus/plaza.json, read by blender/campus/plaza.py. Campus frame, metres.

Sources
  refs/siteplan/site_plan_gov.jpg  roads and the garden block outline: the block is x 6.5..89.5,
      from the fire lane (y 17..27, between the office/科技楼 and the block) to the teaching building;
      a lane runs between the block and the library (owner: wider than the drawing, and the library
      sits ~8 m further west — site_corrections.py; now x 89.5..98 + a granite apron to the library); the main road from the gate runs south
      at x ~ -2.1..6.5 (slightly skewed). All road corners are rounded (~8 m).
  refs/teach_old/topdown_front.jpg, topdown_full.jpg, refs/plaza/plaza_from_north_high.jpg
      the promenade (~15 m wide) from the fire lane to the fan of steps; a cross path in front of the
      wings; short paths to the arcade; a small square with a round pool on the east side (-X); a
      branch to the west side with a sculpture and a curve of stepping stones; lawns and trees around.
  refs/gate_inside/gate_back.jpg   forecourt inside the gate: asphalt, a yellow line across it.
  owner: the planned 综合教学楼 (x 12.6..85.2, y 148..172 on the drawing) was never built; the area is
      a large garden (园子). ROUGH: its paths, lawns and trees are a placeholder layout, no photos yet.
GUESSES: exact widths/positions inside the block (measured from drone photos, +-1 m), the walkway
along the arcade, the lamp and board positions.
"""
import os
import json
import math
from shapely import affinity
from shapely.geometry import Polygon, Point, box, LineString, mapping
from shapely.ops import unary_union
from shapely.geometry.polygon import orient

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'blender', 'campus', 'plaza.json')
CX = 49.12           # teaching building axis
FRONT = 91.7         # centre-block front wall = fan centre line
FAN_R = 11.85        # outer edge of the fan of steps (teach_old.py)

# ---------------------------------------------------------------- roads
def main_road_x(y):
    """Left (east, -X) edge of the main road; it is 8.6 m wide (site plan)."""
    return -2.14 + 0.028 * (y - 35.5)


main_road = Polygon([(main_road_x(-0.05), -0.05), (main_road_x(228) + 0, 228),
                     (main_road_x(228) + 8.6, 228), (main_road_x(-0.05) + 8.6, -0.05)])
forecourt = box(-7.0, -0.05, 9.0, 17.5)
fire_lane = box(5.0, 17.0, 99.0, 27.0)
east_lane = box(89.5, 22.0, 98.0, 95.0)        # GUESS width (owner: not that narrow)
SITE = json.load(open(os.path.join(ROOT, 'blender', 'campus', 'site.json'), encoding='utf-8'))
LIBRARY = Polygon(next(b for b in SITE['buildings'] if b['id'] == 'tushuguan')['polygon'])  # moved west
# 五城路: in through the gate, turn left (east) along the north side of the sports ground
# (refs/wucheng_road/*: asphalt with a kerb, a lawn strip with lime-washed street trees and banner lamps,
# then the black iron fence). East end GUESS. Owner 2026-12-23 (east_part_summer.jpg, east_part_winter_video.jpg): along
# the buildings the road is about 7 m wide (measured with the child in the photo) and a planted strip with a kerb,
# a low hedge and small round trees runs between it and the colonnades.
WU_N = 19.4                                              # the north kerb along the buildings
WUCHENG = unary_union([box(-160.0, WU_N, -2.0, 26.4), box(-15.5, 17.6, -2.0, 26.4)])
CAMPUS = Polygon(SITE['boundary'])


# Road names from the school's own map board (refs/campus/official_map_board.jpg): 五城路 (north, inside the
# gate), 玄风桥路 (= the main road south from the gate), 和平门路 (the lane by the library, continuing south
# past the teaching building, 艺体楼 and the gym), 城固路 (south: along the south end of the sports ground,
# and from the south gate along the gym). The south part is ~2.5 m lower (owner; see TERRAIN below).
def bnd_x(y):
    """West campus boundary south of y 179 (site plan)."""
    return 102.83 + (87.75 - 102.83) * (y - 179.48) / (278.73 - 179.48)


GYM = Polygon(next(b for b in SITE['buildings'] if b['id'] == 'gym')['polygon'])
# 和平门路 south of the teaching building. It passes under the 4F wing (owner: the road goes through;
# teach_old.PASSAGE opens the ground floor there, same x range as PASS_ROAD).
HEPING_S = Polygon([(90.0, 114.0), (96.4, 114.0), (96.4, 176.0), (bnd_x(200) - 0.6, 200.0), (bnd_x(274) - 0.6, 274.0),
                    (bnd_x(274) - 7.0, 274.0), (bnd_x(200) - 7.0, 200.0), (90.0, 176.0)])
PASS_ROAD = box(88.5, 94.0, 99.0, 115.0)               # through the passage
CROSS_S = box(4.0, 129.5, 91.0, 135.5)             # road behind the teaching building (board), GUESS width
main_road_s = Polygon([(main_road_x(220), 220), (main_road_x(285), 285), (main_road_x(285) + 8.6, 285),
                       (main_road_x(220) + 8.6, 220)])
CHENGGU = box(-101.0, 219.0, 4.0, 226.0)           # 城固路 along the south end of the sports ground; GUESS width
SOUTH_GATE_YARD = box(-58.0, 226.0, 6.0, 262.0)    # in front of the south gate (南大门, site plan)
GYM_LOOP = GYM.buffer(7.5, join_style=1)               # fire road round the gym (site plan); in the north as much wider as the garden
GYM_LOOP = GYM_LOOP.union(affinity.translate(GYM_LOOP, 0.0, -2.2)).difference(GYM.buffer(0.5))      # was moved (GAR_N, owner 2026-12-24)
roads = unary_union([main_road, forecourt, fire_lane, east_lane, WUCHENG, HEPING_S, PASS_ROAD, CROSS_S, main_road_s,
                     CHENGGU, SOUTH_GATE_YARD, GYM_LOOP])
roads = roads.buffer(8, join_style=1).buffer(-8, join_style=1)          # round the inside corners
roads = roads.intersection(CAMPUS.buffer(-0.3).union(box(-170, -0.05, 200, 30)))

# ---------------------------------------------------------------- sports ground fence (refs/track/*)
# A long iron fence separates the sports ground from the main road / teaching building (west run, dark
# green, display boards on the field side) and from 五城路 (north run, black, ornamental top band).
# Owner: one iron gate a little south-east of the teaching building, none on the north side.
# GUESSES: where the runs end (north-east corner, south end), the gate width, the board positions.
FENCE_Y = 31.5
GATE_Y = (119.0, 123.4)
FENCE_S = 216.0


def fence_x(y):
    return main_road_x(y) - 0.45


TRK_C, TRK_U, TRK_HALF, TRK_R = (-47.55, 124.95), (-0.0282, -0.9996), 84.39 / 2, 36.5 + 8 * 1.22 + 1.0
stadium = LineString([(TRK_C[0] + TRK_U[0] * TRK_HALF, TRK_C[1] + TRK_U[1] * TRK_HALF),
                      (TRK_C[0] - TRK_U[0] * TRK_HALF, TRK_C[1] - TRK_U[1] * TRK_HALF)]).buffer(TRK_R, 96)
fenced = Polygon([(-101.0, FENCE_Y), (fence_x(FENCE_Y), FENCE_Y), (fence_x(FENCE_S), FENCE_S), (-101.0, FENCE_S)])
# owner: the strip north of the track (flags, table tennis) is a long concrete platform ~0.5 m above the
# field. Its edge towards the track is two steps (GUESS: 0.25 m each); the fence stands on it.
PLAT_H = 0.5
# owner: it is a plain rectangle (no curve along the track) between the fence and the track's north end.
PLAT_Y = round(stadium.bounds[1] - 1.1, 2)          # its south edge, straight
platform = Polygon([(-101.0, FENCE_Y - 0.3), (fence_x(FENCE_Y - 0.3) + 0.3, FENCE_Y - 0.3), (fence_x(PLAT_Y) + 0.3, PLAT_Y),
                    (-101.0, PLAT_Y)])
plat_step = Polygon([(-101.0, PLAT_Y), (fence_x(PLAT_Y), PLAT_Y), (fence_x(PLAT_Y + 0.7), PLAT_Y + 0.7),
                     (-101.0, PLAT_Y + 0.7)])
sports_apron = fenced.difference(stadium.buffer(-0.02)).difference(platform).difference(plat_step)   # rubber (photos)
fence = {'north': [[-101.0, FENCE_Y], [round(fence_x(FENCE_Y), 3), FENCE_Y]],
         'west': [[[round(fence_x(FENCE_Y), 3), FENCE_Y], [round(fence_x(GATE_Y[0]), 3), GATE_Y[0]]],
                  [[round(fence_x(GATE_Y[1]), 3), GATE_Y[1]], [round(fence_x(FENCE_S), 3), FENCE_S]]],
         'gate': [[round(fence_x(GATE_Y[0]), 3), GATE_Y[0]], [round(fence_x(GATE_Y[1]), 3), GATE_Y[1]]]}
pingpong = [[-18.0, 33.0], [-24.5, 33.0], [-31.0, 33.0]]       # blue tables behind the north fence (photo)
flagpoles = [[-43.5, 33.3], [-47.5, 33.3], [-51.5, 33.3]]     # owner: north side of the ground, near the middle
signpost = [-14.0, 29.4]                                       # 五城路 signpost, faces the road (north)
wucheng_lawn = box(-101.0, 26.4, fence_x(FENCE_Y) - 0.5, FENCE_Y - 0.35).difference(roads.buffer(0.01))
wucheng_lamps = [[round(x, 2), 27.2] for x in [-9.0 - 14.0 * i for i in range(7)]]

# ---------------------------------------------------------------- garden block
block = box(6.5, 27.0, 89.5, 120.0).buffer(-8, join_style=1).buffer(8, join_style=1)
building = unary_union([
    box(15.05, 86.6, 22.70, 104.0), box(75.54, 86.6, 83.19, 111.9), box(22.70, 92.0, 40.10, 111.9),
    box(58.14, 92.0, 75.54, 111.9), box(40.10, 91.7, 58.14, 112.2), box(12.70, 96.3, 15.05, 104.0),
    box(10.20, 96.0, 12.70, 100.85), box(12.70, 104.0, 22.70, 111.9), box(83.19, 96.3, 85.50, 111.9),
    box(85.50, 95.1, 112.70, 114.7)])
half = box(-200, -200, 200, FRONT)
fan = Point(CX, FRONT).buffer(FAN_R, 128).intersection(half)
block = block.intersection(box(-100, -100, 200, 92.0)).difference(building)

# coloured diamond paving (五彩)
prom = box(41.6, 27.0, 56.6, 84.0)
apron = Point(CX, FRONT).buffer(13.5, 128).intersection(half)
cross = box(14.0, 74.0, 84.0, 78.5)
links = [box(37.5, 78.5, 40.0, 88.0), box(58.2, 78.5, 60.7, 88.0)]
POOL = (28.0, 62.7, 2.8)
east_sq = unary_union([box(24.0, 58.5, 41.6, 67.0), Point(POOL[0], POOL[1]).buffer(4.6, 64)])
west_br = box(56.6, 63.0, 80.0, 68.6)
pool = Point(POOL[0], POOL[1]).buffer(POOL[2], 64)
wucai = unary_union([prom, apron, cross, *links, east_sq, west_br]).intersection(block).difference(fan).difference(pool)
# grey granite walkway along the wings' arcades (GUESS: photos show grey paving there)
walk = unary_union([box(22.7, 88.2, 40.1, 92.0), box(58.14, 88.2, 75.54, 92.0)]).difference(wucai).intersection(block)
lib_apron = box(98.0, 27.0, LIBRARY.bounds[0] + 10.0, 69.0).difference(roads).difference(LIBRARY)     # GUESS: paving in front of the library
lawn = block.difference(unary_union([wucai, walk, fan, pool]))
lawn = lawn.buffer(-0.01).buffer(0.01)                    # drop slivers
lawn = [p for p in getattr(lawn, 'geoms', [lawn]) if p.area > 2.0]

KERB = 0.12          # granite kerb around every lawn

# ---------------------------------------------------------------- objects
SCULPTURE = (60.7, 58.9)          # the 科學 SCIENCE sculpture (library photos)
STONE_BOOK = (76.5, 46.0)         # tilted stone book 知识本身就是力量 (photo 8/9); GUESS position
BENCHES = [[62.5, 62.2, 0.0], [69.0, 62.2, 0.0], [81.0, 58.8, 0.6]]   # [x, y, yaw]; GUESS
stones = []
path = LineString([(59.2, 55.6), (63.5, 55.0), (68.0, 55.4), (72.5, 56.4), (76.5, 58.2), (79.2, 60.6), (80.5, 62.9)])
d = 0.0
k = 0
while d < path.length:
    p = path.interpolate(d)
    q = path.interpolate(min(d + 0.1, path.length))
    ang = math.atan2(q.y - p.y, q.x - p.x)
    stones.append([round(p.x, 3), round(p.y, 3), round(ang, 3), 0.62 + 0.08 * ((k * 37) % 5) / 4])
    d += 0.72
    k += 1
lamps = [[x, y] for y in (31.0, 43.0, 55.0) for x in (41.25, 56.95)] + [[56.95, 71.0], [41.25, 71.0]]
boards = [[40.9, 44.0 + 1.6 * i] for i in range(4)]          # display boards, facing the promenade (+X)
manholes = [[CX + 2.5, 40.0], [CX - 3.0, 58.5], [CX + 1.0, 72.0]]


# ---------------------------------------------------------------- trees (GUESS: species mix and
# positions are statistical — the drone shots show an almost closed canopy over every lawn of the block,
# mostly broadleaf (国槐/白蜡), 雪松 cedars, a few 银杏; cedars behind the building (rear photo))
import random
from shapely.prepared import prep
TR = random.Random(3)
CROWN = {'bamboo': 1.0, 'broad': 4.0, 'ginkgo': 2.8, 'cedar': 3.6, 'shrub': 0.8, 'broadw': 4.0}
VARS = {'broad': ['broad_0', 'broad_1', 'broad_2'], 'ginkgo': ['ginkgo_0'], 'cedar': ['cedar_0', 'cedar_1'],
        'shrub': ['shrub_0', 'shrub_1'], 'broadw': ['broadw_0', 'broadw_1']}
trees = []                                   # [variant, x, y, yaw, scale]
_pts = [(*SCULPTURE, 2.6), (*STONE_BOOK, 2.2)] + [(b[0], b[1], 0.9) for b in BENCHES]   # keep clear
clear = prep(building.buffer(3.2))


def _free(x, y, rad, k=0.62):
    return all((x - a) ** 2 + (y - b) ** 2 >= (k * (rad + c)) ** 2 for a, b, c in _pts)


def _add(sp, x, y, s):
    trees.append([TR.choice(VARS[sp]), round(x, 2), round(y, 2), round(TR.uniform(0, 2 * math.pi), 3), round(s, 3)])
    _pts.append((x, y, CROWN[sp] * s))


zones = [prep(p.buffer(-0.9)) for p in lawn]
zone_polys = [p.buffer(-0.9) for p in lawn]
areas = [p.area for p in zone_polys]
for _ in range(9000):
    zi = TR.choices(range(len(zone_polys)), weights=areas)[0]
    x0_, y0_, x1_, y1_ = zone_polys[zi].bounds
    x, y = TR.uniform(x0_, x1_), TR.uniform(y0_, y1_)
    if not zones[zi].contains(Point(x, y)) or clear.contains(Point(x, y)):
        continue
    sp = TR.choices(['broad', 'cedar', 'ginkgo'], weights=[0.62, 0.22, 0.16])[0]
    if sp == 'ginkgo' and sum(1 for t in trees if t[0].startswith('ginkgo')) >= 14:
        sp = 'broad'
    s = TR.uniform(0.85, 1.15)
    if _free(x, y, CROWN[sp] * s):
        _add(sp, x, y, s)
# shrubs along the lawn edges that face the paving
edge = unary_union([wucai, walk]).buffer(1.3).intersection(unary_union(lawn).buffer(-0.5))
lawn_in = prep(unary_union(lawn).buffer(-0.4))
for g in getattr(edge, 'geoms', [edge]):
    ring = g.exterior
    d0 = 0.0
    while d0 < ring.length:
        q = ring.interpolate(d0)
        if TR.random() < 0.6 and lawn_in.contains(q) and all(
                (q.x - a) ** 2 + (q.y - b) ** 2 >= (1.7 if c < 1.5 else 1.4) ** 2 for a, b, c in _pts):
            _add('shrub', q.x, q.y, TR.uniform(0.8, 1.2))
        d0 += TR.uniform(1.8, 3.0)
# owner (2026-12-06): no trees south of the teaching building (the old cedar row and grove are gone);
# that strip is open (the sundial and the 嘉量 are gone too, owner 2026-12-16; the rear entrance's round
# shrubs and hedges: REAR_* below). The random draws of the old row/grove are still made so
# every later placement stays where it was.
xr = 14.0
while xr < 84.0:
    TR.random(); TR.uniform(-1, 1); TR.uniform(-1.5, 1.5); TR.uniform(0.9, 1.15)
    xr += TR.uniform(6.5, 8.5)
for _ in range(400):
    TR.uniform(10.0, 84.0), TR.uniform(121.0, 128.0)
    TR.choices(['broad', 'cedar', 'ginkgo'], weights=[0.6, 0.3, 0.1]); TR.uniform(0.85, 1.1)


# a row along the east side of the main road, where it does not touch the running track
TC, TRK = (-47.55, 124.95), (84.39 / 2, 36.5 + 8 * 1.22 + 1.6)


def _track_dist(x, y):
    dy = max(0.0, abs(y - TC[1]) - TRK[0])
    return math.hypot(x - TC[0], dy) - TRK[1]


# (the old row along the east side of the main road is gone: that strip is inside the fence now)
# street trees with lime-washed trunks: 五城路 lawn strip, and the walk in front of the library
xr = -6.0
while xr > -100.0:
    x = xr + TR.uniform(-0.6, 0.6)
    if abs(x - signpost[0]) > 3.0 and all(abs(x - l[0]) > 1.5 for l in wucheng_lamps):
        _add('broadw', x, 29.0 + TR.uniform(-0.3, 0.3), TR.uniform(0.85, 1.05))
    xr -= TR.uniform(6.5, 7.5)
lib_x = LIBRARY.bounds[0] - 2.0
for y in (31.0, 38.0, 58.5, 65.0):
    _add('broadw', lib_x + TR.uniform(-0.3, 0.3), y, TR.uniform(0.85, 1.0))
lib_lamps = [[round(lib_x, 2), 42.0], [round(lib_x, 2), 55.5]]


# ---------------------------------------------------------------- 园子 (south of the teaching building)
# School map board (refs/campus/official_map_board.jpg) + owner photos of the garden (in chat):
#   behind the teaching building: a road, then a row with the 开水房 (pink walls, green glazed-tile roof)
#   in a paved yard; a pink garden wall with green tile coping and a round moon gate; in front of it the
#   hexagonal 鸿宇 pavilion (red columns, green tiles) on a raised base with steps down to the pond;
#   a large kidney-shaped pond with a white stone balustrade, a walk along it with orange benches, a
#   taihu rock in the water, clipped box hedges, dense trees; on the west side (facing 和平门路, owner:
#   it faces west) a grey stone arch gate in an iron fence.
# The 浴室 / 卫生间 labels on the board are wrong (owner): those blocks are left out.
# GUESSES: every size and position (the board is schematic), the yard, hedge lines, the pavilion base.
G_EDGE = 203.9
def g_n(x):
    """South edge of the garden level: the drop to the gym (8 m off the gym's north wall, site plan)."""
    return G_EDGE + 0.1547 * (x - 19.0)


# 锅炉房 / 开水房 (owner photos): walking south from the teaching building you go through a moon gate into a
# lane that runs N-S between two walls. On its west side is the boiler house (pink walls, green glazed
# tiles; its lane-side wall is red face brick) with an open-air water point: a long two-tier stainless
# trough with taps under a flat canopy along that wall. On the east side of the lane a grey stone
# balustrade with a bed of bamboo and a tree, a steel bench. The night photo looks north: the moon gate
# at the far end (white surround, round top with straight jambs), the teaching building behind it.
# Through the south end of the lane, a second moon gate in the pink garden wall leads into the 园子.
_t_row = len(trees)
N_WALL_Y = 141.6                                   # wall with the first moon gate (night photo)
# owner (2026-12-06, 2nd note): the lane with the moon gate and the open-air water point sits further west;
# the east end of the row is a low one-storey house. So, east to west: a row house, the bamboo bed + lane,
# the taller 锅炉房/开水房 (taps on its red-brick lane wall), the other row houses. The houses' north walls
# are the yard edge, in line with the lane wall. GUESS: the sizes; the 开水房 is taller than the row houses.
KAISHUI = box(31.5, N_WALL_Y, 52.0, 161.0)         # 锅炉房 (+开水房)
LANE = (25.0, 31.5)                                # lane x (east edge = balustrade, west edge = boiler wall)
TAPS = [31.5, 145.0, 160.0, 2.3]                   # trough wall x, y0, y1, canopy depth
BAMBOO_BED = box(22.3, 144.5, LANE[0], 164.8)
# owner: the rest of the row: similar one-storey houses (not garden). GUESS: three blocks.
BOILER_ROW = [box(10.3, N_WALL_Y, 22.3, 161.0), box(54.0, N_WALL_Y, 71.0, 161.0), box(73.0, N_WALL_Y, 89.0, 161.0)]
YARD = unary_union([box(10.3, 135.5, 90.5, N_WALL_Y + 0.05), box(LANE[0], N_WALL_Y + 0.2, 90.5, 165.0),
                    box(10.3, 161.0, 22.3, 165.0)])     # behind the east-end house
WALL_Y = 165.6                                     # pink garden wall with the moon gate
WALL_X = (10.3, 86.0)
MOON = (28.25, 1.05)                               # moon gate: x, radius (lane centre)
N_MOONS = [28.25]                                   # moon gates in the north wall
PAV = (40.85, 170.6, 2.2, 0.75)                    # pavilion: x, y, column radius, base height (12.6 m west of the moon gate)
GARDEN = Polygon([(11.0, 166.2), (89.2, 166.2), (89.2, g_n(89.2) - 0.8), (11.0, g_n(11.0) - 0.8)])
_ea = Point(0, 0).buffer(1.0, 64)
POND = unary_union([affinity.translate(affinity.scale(_ea, 13.5, 8.6), 44.5, 188.0),
                    affinity.translate(affinity.scale(_ea, 10.0, 6.6), 62.0, 186.4)]).buffer(1.5).buffer(-1.5)
RIM = POND.buffer(0.45, 64).difference(POND)       # stone rim the balustrade stands on
POND_WALK = POND.buffer(2.6, 64).difference(POND.buffer(0.45, 64))      # paved walk along the balustrade
ARCH = (89.2, 187.0, 3.4)                          # arch gate on the west edge: x, y, opening width
pav_base = Point(PAV[0], PAV[1]).buffer(3.4, 6)
pav_steps = box(PAV[0] - 1.3, PAV[1] + 2.9, PAV[0] + 1.3, POND_WALK.bounds[1] + 0.6).difference(POND_WALK)
paths = unary_union([
    LineString([(ARCH[0], ARCH[1]), (74.0, 186.0)]).buffer(1.3, cap_style=2),               # from the arch gate
    LineString([(MOON[0], WALL_Y), (MOON[0], 178.0), (31.5, 183.0)]).buffer(1.1, cap_style=2),  # through the moon gate
    LineString([(MOON[0] + 1.0, 171.0), (PAV[0] - 2.9, PAV[1])]).buffer(0.9, cap_style=2),     # to the pavilion
    LineString([(56.0, 166.2), (56.0, 176.5)]).buffer(1.0, cap_style=2),
]).intersection(GARDEN).difference(POND.buffer(0.45))
garden_walk = unary_union([POND_WALK, paths, pav_steps]).intersection(GARDEN).difference(pav_base)
HEDGE = POND.buffer(3.5, 64).difference(POND.buffer(2.6, 64)).difference(paths.buffer(0.6)).difference(
    pav_steps.buffer(0.8)).difference(pav_base.buffer(0.5)).intersection(GARDEN)
HEDGE = unary_union([HEDGE, LineString([(12.0, 191.5), (12.0, 182.0)]).buffer(0.45),       # they end before the
                     LineString([(88.2, 172.0), (88.2, 179.0)]).buffer(0.45),              # garden's south slope
                     LineString([(88.2, 195.0), (88.2, 203.0)]).buffer(0.45)]).intersection(GARDEN.buffer(-0.2))
HEDGE = [p for p in getattr(HEDGE, 'geoms', [HEDGE]) if p.area > 0.8]
g_lawn = GARDEN.difference(unary_union([POND.buffer(0.45), garden_walk, pav_base, *HEDGE]))
g_lawn = g_lawn.buffer(-0.01).buffer(0.01)
g_lawn = [p for p in getattr(g_lawn, 'geoms', [g_lawn]) if p.area > 2.0]
LANE_BENCH = [23.9 + 1.0, 159.0, 0.0]               # steel bench by the balustrade, facing the lane (+X)
LANE_BINS = [[26.1, 142.9], [26.9, 142.9]]          # blue + black wheelie bins by the north wall
_pts += [(KAISHUI.centroid.x, KAISHUI.centroid.y, 12.0)]
for _i in range(9):                                 # bamboo clumps along the bed (night photo)
    _y = 146.0 + _i * 2.2 + TR.uniform(-0.4, 0.4)
    trees.append([TR.choice(['bamboo_0', 'bamboo_1']), round(23.6 + TR.uniform(-0.4, 0.4), 2), round(_y, 2),
                  round(TR.uniform(0, 6.283), 3), round(TR.uniform(0.85, 1.1), 3)])
_add('broad', 23.4, 152.5, 0.8)                     # the tree in the bed
_t_gar = len(trees)
ROCK = (33.2, 186.2)                               # taihu rock in the water (photos 1, 3)
# sculptures (校园赋 notes: 嘉量 and 日晷 right south of the teaching building; 附中十六景 photos: white stone
# sundial on a carved pedestal, magnolias next to it; bronze 孔子 (吴为山) on a granite block near the
# 未名湖 = the lotus pond, under pear trees). GUESSES: exact spots, the 嘉量's look (no photo).
# owner (2026-12-16): no sundial and no 嘉量 behind the teaching building
SCULPTURES = {'confucius': [79.5, 180.0, math.radians(-150)]}
# lotus pads over most of the pond (十六景 荷花塘, 校园景色 photos)
LOTUS = []
_LR = random.Random(11)
for _ in range(4000):
    _x, _y = _LR.uniform(POND.bounds[0], POND.bounds[2]), _LR.uniform(POND.bounds[1], POND.bounds[3])
    if POND.buffer(-0.6).contains(Point(_x, _y)) and Point(_x, _y).distance(Point(ROCK)) > 2.2 \
            and all((_x - a) ** 2 + (_y - b) ** 2 > (r + 0.25) ** 2 for a, b, r in LOTUS[-60:]) and len(LOTUS) < 700:
        LOTUS.append((round(_x, 2), round(_y, 2), round(_LR.uniform(0.22, 0.42), 2)))
G_BENCHES = [[44.0, 177.6, math.pi], [52.0, 178.2, math.pi], [61.0, 178.6, math.pi]]   # former benches (removed: owner)
_pts += [(KAISHUI.centroid.x, KAISHUI.centroid.y, 13.0), (PAV[0], PAV[1], 4.2), (ROCK[0], ROCK[1], 2.0)]
_pts += [(b[0], b[1], 0.9) for b in G_BENCHES]
_block = prep(unary_union([POND.buffer(1.2), garden_walk.buffer(0.3), pav_base.buffer(1.0), KAISHUI.buffer(3.0),
                           *[h.buffer(0.3) for h in HEDGE], box(10.0, WALL_Y - 1.0, 90.0, WALL_Y + 1.5)]))
g_zone = [p.buffer(-0.9) for p in g_lawn]
g_zone = [(prep(p), p) for p in g_zone if not p.is_empty]
g_area = [p.area for _, p in g_zone]
n_ginkgo = 0
for _ in range(7000):
    zp, zg = TR.choices(g_zone, weights=g_area)[0]
    x0_, y0_, x1_, y1_ = zg.bounds
    x, y = TR.uniform(x0_, x1_), TR.uniform(y0_, y1_)
    if not zp.contains(Point(x, y)) or _block.contains(Point(x, y)):
        continue
    sp = TR.choices(['broad', 'cedar', 'ginkgo'], weights=[0.7, 0.15, 0.15])[0]
    if sp == 'ginkgo' and n_ginkgo >= 10:
        sp = 'broad'
    s = TR.uniform(0.85, 1.15)
    if _free(x, y, CROWN[sp] * s, 0.7):             # photos: an almost closed canopy
        _add(sp, x, y, s)
        n_ginkgo += sp == 'ginkgo'
g_in = prep(unary_union(g_lawn).buffer(-0.5))
for h in HEDGE:                                     # a few shrubs along the hedges
    ring = h.exterior
    d0 = 0.0
    while d0 < ring.length:
        q = ring.interpolate(d0)
        if TR.random() < 0.35 and g_in.contains(q) and all(
                (q.x - a) ** 2 + (q.y - b) ** 2 >= (1.7 if c < 1.5 else 1.4) ** 2 for a, b, c in _pts):
            _add('shrub', q.x, q.y, TR.uniform(0.8, 1.2))
        d0 += TR.uniform(2.5, 4.0)
# owner 2026-12-24: the road between the gym (with its brick screen and stairs) and the garden was too narrow, and the yard between
# the row of houses and the garden wall a little wide: everything above is laid out as before and then moved north as it is, the row by
# ROW_N, the garden (wall, pond, trees, slope) by GAR_N. "Not too much, a little is enough" (owner). GUESS: how far.
ROW_N, GAR_N = 1.2, 2.2


def _mv(g, d=None):
    return affinity.translate(g, 0.0, -(GAR_N if d is None else d))


def _rnd(v):
    return round(v, 3)


for _i in range(_t_row, len(trees)):
    if _i < _t_gar:                                   # (the bed between them gets shorter by the difference)
        trees[_i][2] = round(trees[_i][2] - ROW_N - (GAR_N - ROW_N) * (trees[_i][2] - 144.5) / 20.3, 2)
    else:
        trees[_i][2] = round(trees[_i][2] - GAR_N, 2)
N_WALL_Y = _rnd(N_WALL_Y - ROW_N)
KAISHUI, BOILER_ROW = _mv(KAISHUI, ROW_N), [_mv(b, ROW_N) for b in BOILER_ROW]
TAPS = [TAPS[0], _rnd(TAPS[1] - ROW_N), _rnd(TAPS[2] - ROW_N), TAPS[3]]
LANE_BENCH[1], LANE_BINS = _rnd(LANE_BENCH[1] - ROW_N), [[x, _rnd(y - ROW_N)] for x, y in LANE_BINS]
BAMBOO_BED = box(22.3, 144.5 - ROW_N, LANE[0], 164.8 - GAR_N)
YARD = unary_union([box(10.3, 135.5, 90.5, N_WALL_Y + 0.05), box(LANE[0], N_WALL_Y + 0.2, 90.5, 165.0 - GAR_N),
                    box(10.3, 161.0 - ROW_N, 22.3, 165.0 - GAR_N)])
WALL_Y, G_EDGE = _rnd(WALL_Y - GAR_N), _rnd(G_EDGE - GAR_N)
PAV, ARCH, ROCK = (PAV[0], _rnd(PAV[1] - GAR_N), *PAV[2:]), (ARCH[0], _rnd(ARCH[1] - GAR_N), ARCH[2]), (ROCK[0], _rnd(ROCK[1] - GAR_N))
GARDEN, POND, garden_walk, pav_base = _mv(GARDEN), _mv(POND), _mv(garden_walk), _mv(pav_base)
HEDGE, g_lawn = [_mv(h) for h in HEDGE], [_mv(p) for p in g_lawn]
SCULPTURES = {k: [v[0], _rnd(v[1] - GAR_N), v[2]] for k, v in SCULPTURES.items()}
LOTUS = [(x, round(y - GAR_N, 2), r) for x, y, r in LOTUS]

lawn = lawn + g_lawn + [p for p in getattr(wucheng_lawn, 'geoms', [wucheng_lawn]) if p.area > 2.0]
walk = unary_union([walk, lib_apron, garden_walk, YARD.difference(unary_union([KAISHUI, *BOILER_ROW]))])
lawn.append(BAMBOO_BED)

# ---------------------------------------------------------------- south (owner photos, in chat)
# 南门 from outside: a tall portal of pinkish-beige stone tiles, gold name 西北師範大學附屬中學 + badge on the
# attic, a white lintel with stepped fins, bronze lanterns, dark granite plinths, a retractable gate; side
# passages under white flat canopies. Inside it, facing the gate, a long boulder with the gold name
# 西北师范大学附属中学 on a paved plaza, a hedge bed behind it. From the track looking south: the fence with
# display boards and a hedge (yellow flowers) along the south end, the gate's back beyond, the gym (体育馆)
# on the right. Owner: the gym's 2nd floor is joined to the sports ground by a bridge you can walk over.
_ng = [(-20.3, 260.1), (-50.4, 255.9)]               # front (street) edge of the 南大门 footprint (site plan)
_gu = ((_ng[0][0] - _ng[1][0]) / 30.39, (_ng[0][1] - _ng[1][1]) / 30.39)
_gn = (-_gu[1], _gu[0])                               # out to the street (+Y side)
_gc = ((_ng[0][0] + _ng[1][0]) / 2 - _gn[0] * 2.95, (_ng[0][1] + _ng[1][1]) / 2 - _gn[1] * 2.95)
NANMEN = {'c': [round(_gc[0], 3), round(_gc[1], 3)], 'u': [round(_gu[0], 4), round(_gu[1], 4)],
          'n': [round(_gn[0], 4), round(_gn[1], 4)], 'w': 34.0, 'd': 5.9}


def _gpt(a, b):
    """Point a metres along the gate, b metres out to the street, from the gate centre."""
    return (_gc[0] + _gu[0] * a + _gn[0] * b, _gc[1] + _gu[1] * a + _gn[1] * b)


NS_SHIFT = 8.0        # owner (2026-12-12): the stone and its lawn stand well further north (into the campus). GUESS: 8 m
NAME_STONE = {'c': [round(v, 3) for v in _gpt(0.0, -14.0 - NS_SHIFT)], 'len': 9.6, 'h': 2.5}
# the paved plaza reaches as far behind the lawn as before
nanmen_plaza = Polygon([_gpt(-16, -2.5), _gpt(16, -2.5), _gpt(16, -21.5 - NS_SHIFT), _gpt(-16, -21.5 - NS_SHIFT)])
stone_bed = Polygon([_gpt(-9, -16.6 - NS_SHIFT), _gpt(9, -16.6 - NS_SHIFT), _gpt(9, -19.6 - NS_SHIFT),
                     _gpt(-9, -19.6 - NS_SHIFT)])     # hedge bed behind it
walk = walk.union(nanmen_plaza.difference(stone_bed))
lawn.append(stone_bed)
# the display boards seen on the south fence are left out (owner: no display boards in the game)
SOUTH_HEDGE = [box(-100.6, 214.9, fence_x(FENCE_S) - 0.6, 215.35),            # yellow-flowering low row
               box(-100.6, 215.35, fence_x(FENCE_S) - 0.6, 215.85)]           # green row along the fence
# gym bridge: from the gym's east face (2nd floor) across 玄风桥路 to the sports ground; a long stair from the
# road up to it along the gym (photo: right of the colonnade). GUESSES: where it lands, width, levels.
_f0, _f1 = (17.8, 211.8), (11.4, 251.7)               # gym east face, NE -> SE corner (site plan)
_fl = math.hypot(_f1[0] - _f0[0], _f1[1] - _f0[1])
_fu = ((_f1[0] - _f0[0]) / _fl, (_f1[1] - _f0[1]) / _fl)
_fo = (-_fu[1], _fu[0])                               # out of the face (east)
_s0 = (_f0[0] + _fu[0] * 2.6, _f0[1] + _fu[1] * 2.6)
_t = 0.0
while _s0[0] + _fo[0] * _t > fence_x(_s0[1] + _fo[1] * _t) - 0.6:
    _t += 0.05
GYM_BRIDGE = {'s0': [round(_s0[0], 3), round(_s0[1], 3)], 'u': [round(_fo[0], 4), round(_fo[1], 4)],
              'v': [round(_fu[0], 4), round(_fu[1], 4)], 'len': round(_t, 2), 'w': 2.6, 'z': 2.8,
              'field_steps': 16, 'road_steps': 30, 'run': 0.3, 'face': [_f0, _f1]}
# cedars in front of the gym's colonnade (photo), between the columns (s 6..32 along the face). Owner
# 2026-12-16: a 2nd-floor terrace runs round the gym (4.3 m wide on this side): the cedars are smaller and a
# little further out so their crowns clear its edge and the road stair beside it (south.STAIR_*)
gym_pits = []
for _s in (9.2, 23.4, 28.8):                     # (23.4, was 22.2: clear of the road stair's foot)
    _x, _y = _f0[0] + _fu[0] * _s + _fo[0] * 5.1, _f0[1] + _fu[1] * _s + _fo[1] * 5.1
    trees.append([TR.choice(VARS['cedar']), round(_x, 2), round(_y, 2), round(TR.uniform(0, 6.283), 3), 0.5])
    gym_pits.append(Point(_x, _y).buffer(1.1, 8))
lawn += gym_pits
_by = _s0[1] + _fo[1] * (_t - 0.6)
fence['west'] = [fence['west'][0],
                 [[round(fence_x(GATE_Y[1]), 3), GATE_Y[1]], [round(fence_x(_by - 1.7), 3), round(_by - 1.7, 3)]],
                 [[round(fence_x(_by + 1.7), 3), round(_by + 1.7, 3)], [round(fence_x(FENCE_S), 3), FENCE_S]]]
fence['south'] = [[-101.0, FENCE_S], [round(fence_x(FENCE_S), 3), FENCE_S]]     # black, as the north (photo)

# ---------------------------------------------------------------- courts (map board)
# 2 basketball courts east of the sports ground (south of the 餐厅), 4 volleyball courts further south on
# the low level. GUESSES: surface colour, exact size (14 x 26 / 9 x 18 m) and position.
# Owner 2026-12-23: both basketball courts 5.5 m further east, so a walk of plain concrete (3.6-4.4 m) is left between them and
# the printed boards behind the stand, and less empty ground in the east. The web takes the places of the courts from
# web/src/npc/courts.json, which bake_export.py writes (they change with the model, not before).
COURTS = [{'kind': 'basketball', 'c': [-116.0, 102.5], 'w': 14.0, 'l': 26.0},
          {'kind': 'basketball', 'c': [-131.0, 102.5], 'w': 14.0, 'l': 26.0}]
for cx_ in (-120.5, -134.5):
    for cy_ in (133.0, 160.0):
        COURTS.append({'kind': 'volleyball', 'c': [cx_, cy_], 'w': 9.0, 'l': 18.0})
# owner (2026-12-12): two badminton courts on the open ground south of the volleyball courts, in line with
# them; their pads the same size as the volleyball pads (12 x 21 m). GUESS: the exact spot
for cx_ in (-120.5, -134.5):
    COURTS.append({'kind': 'badminton', 'c': [cx_, 187.0], 'w': 6.1, 'l': 13.4, 'pad': [12.0, 21.0]})
court_pad = unary_union([box(c['c'][0] - c.get('pad', [c['w'] + 3.0])[0] / 2, c['c'][1] - c.get('pad', [0, c['l'] + 3.0])[1] / 2,
                             c['c'][0] + c.get('pad', [c['w'] + 3.0])[0] / 2, c['c'][1] + c.get('pad', [0, c['l'] + 3.0])[1] / 2)
                         for c in COURTS])

# ---------------------------------------------------------------- terrain (owner, 2026-12)
# Two levels, ~2.5 m apart: the low part is the south gate, 城固路, the gym, the south end of 和平门路 and the
# volleyball courts; everything else is the upper level (the sports ground, z = 0).
#   - south of the basketball courts the ground drops vertically, except next to the sports ground where a
#     gentle ramp comes down (R3, behind the 主席台);
#   - 城固路 is a vertical drop below the south end of the sports ground;
#   - 玄风桥路 runs down a gentle slope towards the south (R1); from the south end of the field on it is
#     below the field;
#   - the south end of 和平门路 (by the gym) slopes down from north to south (R2);
#   - the concrete platform north of the track is ~0.5 m up (owner), with two steps.
# GUESSES: the drop (owner: 2-3 m -> 2.5), where each ramp starts and ends, the line of the drop by the gym.
DROP = 2.5
mr = main_road_x


def plane_y(y0, y1, z0, z1):
    g = (z1 - z0) / (y1 - y0)
    return [round(z0 - g * y0, 5), 0.0, round(g, 6)]          # z = a + bx*x + by*y


R1_Y = 205.0 - GAR_N                                 # its foot stays beside the garden slope's foot (else a step at the junction)
R1 = Polygon([(mr(163.0), 163.0), (mr(R1_Y), R1_Y), (mr(R1_Y) + 8.6, R1_Y), (mr(163.0) + 8.6, 163.0)])
R2 = Polygon([(bnd_x(200) - 7.0, 200.0), (bnd_x(200) + 3.0, 200.0), (bnd_x(240) + 3.0, 240.0), (bnd_x(240) - 7.0, 240.0)])
# owner (2026-12-06): the ramp hugs the back of the 主席台; next to the volleyball courts (further east)
# the ground drops vertically. GUESS: its width.
R3_X = (-108.8, -103.9)
R3 = box(R3_X[0], 118.0, R3_X[1], 148.0)


def r2_west(y):
    """West edge of the 和平门路 ramp (R2)."""
    return bnd_x(200) - 7.0 + (bnd_x(240) - bnd_x(200)) * (y - 200.0) / 40.0


# owner: the 园子 has no retaining wall towards the gym: its south part slopes down naturally to the
# road round the gym. GUESS: the slope is the last 10 m before the road (the pond stays level).
G_SLOPE = 10.0
def _on_road_west(c0, cx):
    """Exact point where the main road's west edge x = mr(y) + 8.6 meets the line y = c0 + cx * x (both
    are straight). The garden slope's corners must lie exactly on the ramp's edge: found by a single
    substitution they missed it by under a millimetre, and that hair-thin sliver between the two outlines
    tore the ground into a dark vertical sheet beside the 玄风桥路 ramp (owner: a strange wall)."""
    # x = -2.14 + 0.028 (y - 35.5) + 8.6 ; y = c0 + cx x
    x = (-2.14 - 0.028 * 35.5 + 8.6 + 0.028 * c0) / (1.0 - 0.028 * cx)
    return x, c0 + cx * x


_GN0, _GNX = G_EDGE - 0.1547 * 19.0, 0.1547                # g_n(x) = _GN0 + _GNX x
_xr, _yr = _on_road_west(_GN0, _GNX)                     # main road west edge, where the garden's foot meets it
_xg, _yg = _on_road_west(_GN0 - G_SLOPE, _GNX)            # ... where the top of the garden slope meets it
_xw = 90.44                                          # R2 west edge at the garden's foot (90.44 before the garden was moved)
for _ in range(20):
    _xw = r2_west(_GN0 + _GNX * _xw)


def g_top(x):
    return g_n(x) - G_SLOPE


def _r2_at_top():
    y = g_top(92.0)
    for _ in range(20):
        y = g_top(r2_west(y))
    return r2_west(y), y


_xt, _yt = _r2_at_top()
GSLOPE = Polygon([(_xg, _yg), (_xt, _yt), (_xw, g_n(_xw)), (_xr, _yr)])
# the ramp's west edge carries both corners as vertices, so the outlines share them exactly
R1 = Polygon([(mr(163.0), 163.0), (mr(R1_Y), R1_Y), (mr(R1_Y) + 8.6, R1_Y), (_xr, _yr), (_xg, _yg),
              (mr(163.0) + 8.6, 163.0)])
_k = DROP / G_SLOPE
GSLOPE_PLANE = [round(_k * (g_n(0.0) - G_SLOPE), 5), round(_k * 0.1547, 6), round(-_k, 6)]   # z = a + bx x + by y
LOW = Polygon([(-460.0, 118.0), (R3_X[0], 118.0), (R3_X[0], 148.0), (R3_X[1], 148.0), (R3_X[1], FENCE_S),
               (mr(FENCE_S), FENCE_S), (mr(R1_Y), R1_Y), (mr(R1_Y) + 8.6, R1_Y), (_xr, _yr),
               (_xw, g_n(_xw)), (bnd_x(240) - 7.0, 240.0), (bnd_x(240) + 3.0, 240.0), (460.0, 240.0), (460.0, 700.0),
               (-460.0, 700.0)])
TERRAIN = [
    ('platform', platform, [PLAT_H, 0.0, 0.0]),
    ('plat_step', plat_step, [PLAT_H / 2, 0.0, 0.0]),
    ('ramp_xuanfeng', R1, plane_y(163.0, R1_Y, 0.0, -DROP)),
    ('ramp_heping', R2, plane_y(200.0, 240.0, 0.0, -DROP)),
    ('ramp_courts', R3, plane_y(118.0, 148.0, 0.0, -DROP)),
    ('garden_slope', GSLOPE, GSLOPE_PLANE),
    ('low', LOW, [-DROP, 0.0, 0.0]),
]


def zone_of(x, y):
    p = Point(x, y)
    for name, poly, pl in TERRAIN:
        if poly.contains(p):
            return name, pl
    return 'upper', [0.0, 0.0, 0.0]


def zh(pl, x, y):
    return pl[0] + pl[1] * x + pl[2] * y


def cliffs():
    """Every piece of zone boundary where the two sides differ in height: a retaining wall / step."""
    lines = unary_union([p.exterior for _, p, _ in TERRAIN])
    out = []
    segs = []
    for ls in getattr(lines, 'geoms', [lines]):
        c = list(ls.coords)
        for (ax, ay), (bx, by) in zip(c, c[1:]):
            # look at the neighbour every <= 2 m: an outline edge can border different zones along its length
            # (the 和平门路 ramp: garden level, then the garden slope, then the low level). Judged only at its
            # midpoint, one wall was built for the whole edge and the garden side was left open (owner:
            # a half-invisible wall / see-through triangles by the gym).
            k = max(1, math.ceil(math.hypot(bx - ax, by - ay) / 2.0))
            pts = [(ax + (bx - ax) * i / k, ay + (by - ay) * i / k) for i in range(k + 1)]
            segs += list(zip(pts, pts[1:]))
    while segs:
        (ax, ay), (bx, by) = segs.pop(0)
        if True:
            L = math.hypot(bx - ax, by - ay)
            if L < 1e-3:
                continue
            nx, ny = (by - ay) / L, -(bx - ax) / L                    # right-hand normal
            mx, my = (ax + bx) / 2, (ay + by) / 2
            zl, pl = zone_of(mx - nx * 0.05, my - ny * 0.05)
            zr, pr = zone_of(mx + nx * 0.05, my + ny * 0.05)
            dl = [zh(pl, ax, ay) - zh(pr, ax, ay), zh(pl, bx, by) - zh(pr, bx, by)]
            if max(abs(dl[0]), abs(dl[1])) < 0.02:
                continue
            if dl[0] * dl[1] < -1e-6 and L > 0.2:          # the higher side swaps along it: split there
                t = dl[0] / (dl[0] - dl[1])
                m = (ax + (bx - ax) * t, ay + (by - ay) * t)
                segs[:0] = [((ax, ay), m), (m, (bx, by))]
                continue
            hi, lo, sgn = (pl, pr, 1.0) if dl[0] + dl[1] > 0 else (pr, pl, -1.0)
            # n points to the LOW side
            out.append({'a': [round(ax, 3), round(ay, 3)], 'b': [round(bx, 3), round(by, 3)],
                        'n': [round(nx * sgn, 4), round(ny * sgn, 4)],
                        'top': [round(zh(hi, ax, ay), 3), round(zh(hi, bx, by), 3)],
                        'bot': [round(zh(lo, ax, ay), 3), round(zh(lo, bx, by), 3)],
                        'zones': [zl, zr]})
    return out


CLIFFS = []
for _c in cliffs():                                   # the zone outlines can share a piece twice
    _key = tuple(sorted((tuple(_c['a']), tuple(_c['b']))))
    if all(tuple(sorted((tuple(o['a']), tuple(o['b'])))) != _key for o in CLIFFS):
        CLIFFS.append(_c)

# No walls on these ramp sides (owner 2026-12-11: the 和平门路 ramp on the gym side, the foot of the 玄风桥路
# ramp on the garden side). There the ramp and its neighbour are both slopes that cross, so a wall came out as triangles that
# flip sides (seen from one side only). Instead the neighbour's ground leans into the ramp over SOFT_W metres
# (terrain.heights): no wall, no tear, no gap. The other sides keep their real retaining walls (玄风桥路 under
# the fence of the sports ground, 和平门路 along the boundary wall).
SOFT_W = 2.5
# (owner, same day: only the broken pieces. The 玄风桥路 ramp keeps its solid garden-side wall where the garden
# is level; only its foot, where the ramp crosses the garden slope, loses the triangle pieces.)
# (owner, same day: only the broken pieces; then the bank at the foot of the 玄风桥路 ramp baked with jagged
# lawn edges, so that ramp is exactly as in v1.0.0 again)
SOFT_SIDES = {'ramp_heping': lambda x, other: x < 94.6}  # east side (gym); the west side is the boundary wall
SOFT = []
for _c in list(CLIFFS):
    _r = [z for z in _c['zones'] if z in SOFT_SIDES]
    _mx = (_c['a'][0] + _c['b'][0]) / 2
    if not _r:
        continue
    _other = [z for z in _c['zones'] if z != _r[0]][0]
    if not SOFT_SIDES[_r[0]](_mx, _other):
        continue
    CLIFFS.remove(_c)
    (_ax, _ay), (_bx, _by) = _c['a'], _c['b']
    _L = math.hypot(_bx - _ax, _by - _ay)
    _nx, _ny = (_by - _ay) / _L, -(_bx - _ax) / _L    # right-hand normal; zones = [left, right]
    _s = 1.0 if _c['zones'][1] != _r[0] else -1.0     # point away from the ramp, into the neighbour
    SOFT.append({'a': _c['a'], 'b': _c['b'], 'n': [round(_nx * _s, 4), round(_ny * _s, 4)], 'ramp': _r[0]})


def polys_list(g):
    return [q for q in getattr(g, 'geoms', [g]) if q.area > 0.01]


def poly_json(p):
    p = orient(p.simplify(0.005), 1.0)          # exterior CCW, holes CW: outside is always to the right
    return {'ext': [list(map(lambda c: [round(c[0], 3), round(c[1], 3)], p.exterior.coords[:-1]))],
            'holes': [[[round(c[0], 3), round(c[1], 3)] for c in r.coords[:-1]] for r in p.interiors]}


def polys(g):
    return [poly_json(p) for p in getattr(g, 'geoms', [g]) if p.area > 0.05]


# trees west of the 科技馆 where the site plan had 学术报告厅 / 配电室 (owner: no building there; the 科技馆
# photo shows trees left of the porch). Own RNG. GUESS: spacing and species.
_KR = random.Random(78)
for _gx in range(4):
    for _gy in range(4):
        _x, _y = 105.5 + _gx * 6.0 + _KR.uniform(-1.2, 1.2), 2.0 + _gy * 5.6 + _KR.uniform(-1.0, 1.0)
        _t = [_KR.choice(VARS['broad'] + VARS['cedar']), round(_x, 2), round(_y, 2),
              round(_KR.uniform(0, 2 * math.pi), 3), round(_KR.uniform(0.85, 1.1), 3)]
        if _x < 121.0:                                 # the 小会议厅 stands here now (owner 2026-12-26): only the south row stays,
            if _gy < 3:                                # a little further from its wall
                continue
            _t[2] = round(_y + 3.0, 2)
        trees.append(_t)

for _t in trees:                                       # crowns kept out of the walls and windows (one sees them from inside now)
    if _t[0].startswith('broadw') and 98.0 < _t[1] < 101.9 and 36.0 < _t[2] < 62.0:
        _t[1], _t[4] = 98.7, round(_t[4] * 0.70, 3)       # the two right in front of the 图书馆
    elif 121.0 < _t[1] < 124.0 and 0.0 < _t[2] < 20.0:
        _t[1] = round(_t[1] + 0.8, 2)                     # west of the 小会议厅

# a row of trees behind the display boards either side of the 主席台 (owner photo from the west side of the
# field): own RNG, so nothing above moves. GUESS: spacing and species.
_BR = random.Random(77)
for _y in list(range(90, 118, 6)) + list(range(155, 211, 6)):     # behind the boards (they stand in line
    _x = -103.6 + _BR.uniform(-0.3, 0.3)                           # with the mural wall, x ~ -102.6)
    _yy = _y + _BR.uniform(-1.0, 1.0)
    trees.append([_BR.choice(VARS['broad']), round(_x, 2), round(_yy, 2), round(_BR.uniform(0, 2 * math.pi), 3),
                  round(_BR.uniform(0.9, 1.1), 3)])

# cedars along the 餐厅's west face (owner photo from the track, refs/canteen/canteen_from_track.png): own RNG,
# so nothing above moves. GUESS: count and spacing
_CR = random.Random(79)
for _cy in (59.0, 64.5, 70.0, 75.5, 81.0):
    trees.append([_CR.choice(VARS['cedar']), round(-107.0 + _CR.uniform(-0.4, 0.4), 2), round(_cy + _CR.uniform(-0.5, 0.5), 2),
                  round(_CR.uniform(0, 2 * math.pi), 3), round(_CR.uniform(0.9, 1.08), 3)])

# rear entrance of the teaching building (owner photos 2026-12-16): the fan of steps is teach_old.rear_bay;
# two pairs of clipped round shrubs on the steps either side of the middle flight; low hedge beds against
# the wing walls at the ends of the steps. The yard behind the building is the same concrete as the road
# next to it (owner 2026-12-16: no coloured paving there, no second shade of grey: one natural surface),
# so it joins the road polygon.
_free = box(7.0, 92.0, 90.5, 129.6).difference(building).difference(roads)
REAR_YARD = max(getattr(_free, 'geoms', [_free]), key=lambda g: g.area)
REAR_HEDGE = [box(CX + 9.4, 112.0, CX + 14.4, 115.0), box(CX - 14.4, 112.0, CX - 9.4, 115.0)]   # GUESS sizes
# round shrubs: x, y, radius, height (topdown: ~2.9 and ~2.4 m across)
REAR_BALLS = [[round(CX + sg * dx, 2), y, r, h] for sg in (1, -1)
              for dx, y, r, h in ((7.9, 121.5, 1.45, 2.0), (6.0, 119.0, 1.2, 1.7))]

# a narrow arm of the pond with a small white stone arch bridge carrying the pond walk over it (B站 video
# 附中·浮光掠影 2017, 0:44-0:57; owner 2026-12-16: add it). The video does not show where it is: GUESS the
# north side of the east lobe, where no path or tree is in the way. Applied only to the output (water, rim,
# walk, lawn, hedges), so every random placement above stays where it was.
POND_ARM = box(62.1, 173.8 - GAR_N, 64.9, 181.5 - GAR_N)
POND_D = POND.union(POND_ARM)
_arm_cut = POND_ARM.buffer(0.45, join_style=2)


def _cut_arm(ps, keep=0.5):
    """Polygons minus the arm (with its rim); the ones it does not touch are passed on untouched."""
    out = []
    for p in ps:
        if not p.intersects(_arm_cut):
            out.append(p)
            continue
        d = p.difference(_arm_cut)
        out += [q for q in getattr(d, 'geoms', [d]) if q.area > keep]
    return out
_lawn_d = _cut_arm(lawn)
POND_BRIDGE = {'x': [60.3, 66.7], 'y': _rnd(178.4 - GAR_N), 'w': 2.0, 'rise': 0.6, 'banks': [61.65, 65.35]}

# owner 2026-12-16 (screenshot): the bare concrete between the library and the teaching building's west
# wing, west of 和平门路, gets some green: a lawn with rounded corners (walks kept along the lane, the two
# buildings and the boundary wall), a few trees and shrubs. GUESS: all of it (no photo of this spot).
LIB_GREEN = box(104.5, 72.0, 200.0, 83.0).intersection(CAMPUS.buffer(-1.5)) \
    .buffer(-1.2, join_style=1).buffer(1.2, join_style=1)
_lawn_d.append(LIB_GREEN)

# owner 2026-12-17: trees south of the teaching building, as in the references (refs/teach_old/topdown_full.jpg,
# the owner's drone still, the B站 video 2:42-2:46): a planted bed either side of the rear steps, between the
# building and the road, its inner edge curving round the steps (the circle that held the coloured paving),
# broadleaf trees and a couple of cedars (west bed) where the topdown shows crowns. GUESS: the exact outlines,
# the species (from the crowns' look) and sizes.
_rc = (CX, 112.2 - 1.66)
REAR_BEDS = [b.intersection(REAR_YARD).difference(Point(_rc).buffer(18.2, 128)).buffer(-0.8, join_style=1)
             .buffer(0.8, join_style=1) for b in (box(59.0, 113.3, 84.0, 128.6), box(13.5, 113.3, 39.2, 128.6))]
_lawn_d += REAR_BEDS
trees += [['broad_0', 79.5, 119.3, 0.7, 1.05], ['broad_2', 79.5, 125.5, 2.9, 1.0], ['cedar_0', 71.9, 120.3, 1.4, 0.8],
          ['cedar_1', 68.1, 123.6, 4.4, 0.75], ['broad_1', 76.1, 126.9, 5.5, 0.95], ['ginkgo_0', 62.6, 124.8, 3.3, 0.85],
          ['broad_1', 28.7, 118.4, 2.0, 1.05], ['broad_0', 22.6, 126.4, 5.0, 1.0], ['broad_2', 31.1, 125.0, 0.2, 0.95],
          ['shrub_1', 15.9, 122.7, 1.2, 1.0]]
trees += [['broad_1', 108.5, 77.2, 1.1, 0.95], ['broad_0', 114.0, 74.6, 4.0, 1.0], ['ginkgo_0', 114.5, 80.6, 2.3, 0.9],
          ['broad_2', 120.0, 77.0, 5.2, 0.95], ['ginkgo_0', 124.0, 74.3, 0.4, 0.85],
          ['shrub_0', 106.6, 73.8, 3.1, 0.9], ['shrub_1', 110.8, 81.3, 1.7, 0.9], ['shrub_0', 117.6, 73.8, 5.9, 0.85],
          ['shrub_1', 119.0, 80.6, 2.6, 0.9]]

# owner 2026-12-20 (two photos, spring): at the small east door of the teaching building, beside the steps up
# along the wall: a big 樱花 left of the steps' foot, a young one further north (owner: without the street
# lamp between them). GUESS: the exact spots (from the photos' composition).
trees += [['cherry_0', 8.55, 105.7, 2.2, 1.0], ['cherry_1', 8.7, 98.9, 1.0, 1.0]]
# owner (same day): they stand in a small planted bed, not in the concrete (a kerbed lawn strip along the
# street). GUESS: its size.
EAST_BED = box(7.55, 97.7, 9.6, 107.2)
_lawn_d.append(EAST_BED)
# owner 2026-12-23 (refs/teach_old/cherry_bench_se_corner.jpg): a park bench left of the big cherry (south of it, seen from
# the road), its back to the building, on a kerbed piece of pavement. GUESS: the pavement's size.
BENCH_PAD = box(7.55, 106.0, 10.2, 110.5).buffer(-0.5).buffer(0.5, join_style=1).intersection(box(0, 107.2, 20, 120))
CHERRY_BENCH = [9.2, 108.55, -1.0, 0.1]                   # x, y, the way it faces (to the road)

# ---------------------------------------------------------------- 五城路, east part (owner 2026-12-23, two photos)
# North side: a kerbed strip along the colonnades (wucheng.py): a low natural hedge at the kerb, small round trees behind it
# (lime-washed; some with purple-red leaves), one big old tree at its west start. South side: the lawn's row of big old
# 国槐 that fork low into long limbs arching over the road, clipped box hedges and round shrubs before the iron fence.
# The openings are at the doors of the 2号 (x -95.3) and the 1号 (x -105.1), see dorm_plan.py. GUESS: the exact number and places of the trees.
WU_SEGS = [(-41.9, -31.0, 18.2), (-27.8, -17.4, 18.2), (-73.0, -49.0, 17.9), (-93.4, -76.0, 17.9),
           (-103.5, -97.2, 17.9), (-150.0, -106.7, 17.7)]                      # x from, to, the strip's north edge
WU_BIG = [-51.0, 18.5]                                    # the big tree in the strip
WT = random.Random(2312)
wu_hedge = []                                             # [module, x, y, turned]
for x0_, x1_, y0_ in WU_SEGS:
    _lawn_d.append(box(x0_, y0_, x1_, WU_N).buffer(-0.35).buffer(0.35, join_style=1))
    n_ = int((x1_ - x0_ - 0.7) // 3.4)
    for i in range(n_):
        wu_hedge.append(['n', round((x0_ + x1_) / 2 + (i - (n_ - 1) / 2) * 3.4, 3), WU_N - 0.42, i % 2])
    m_ = max(2, round((x1_ - x0_) / 4.9))
    for i in range(m_):
        x = x0_ + (x1_ - x0_) * (i + 0.5) / m_ + WT.uniform(-0.35, 0.35)
        if abs(x - WU_BIG[0]) < 3.6:
            continue
        red = -108.0 < x < -76.0 and WT.random() < 0.42 or WT.random() < 0.06
        trees.append(['strpr_0' if red else WT.choice(['strp_0', 'strp_1']), round(x, 2), round((y0_ + WU_N) / 2 - 0.12, 2),
                      round(WT.uniform(0, 2 * math.pi), 3), round(WT.uniform(0.9, 1.08), 3)])
trees.append(['huai_1', *WU_BIG, 0.15, 0.8])
_k = 0
for t in trees:                                           # the old row of round street trees -> the big 国槐, nearer the kerb
    if t[0].startswith('broadw') and t[1] < 0 and t[2] < 30.0:
        t[0] = ('huai_0', 'huai_1', 'huai_2')[_k % 3]
        t[2] = round(28.05 + WT.uniform(-0.15, 0.25), 2)
        t[3] = round(math.pi + WT.uniform(-0.5, 0.5), 3)       # (their open side is +y: turned to the road)
        t[4] = round(WT.uniform(0.92, 1.08), 3)
        _k += 1
for cx_ in (-24.0, -38.0, -52.0, -66.0, -80.0, -94.0):
    wu_hedge.append(['s', cx_, 30.15, 0])
for cx_ in (-31.2, -44.6, -46.3, -59.2, -73.4, -86.6, -88.2):
    trees.append([WT.choice(['shrub_0', 'shrub_1']), cx_, round(30.0 + WT.uniform(-0.25, 0.15), 2),
                  round(WT.uniform(0, 2 * math.pi), 3), round(WT.uniform(1.15, 1.4), 3)])
manholes.append([-56.0, 24.2, 0.012])                     # x, y, level (asphalt)

_roads_all = roads.union(REAR_YARD.difference(unary_union(REAR_BEDS)))
# what is really built in the road's surface: the yard round the row of houses too, one piece without a seam (the strips between the
# houses began 15 cm behind the slab: closed)
_yard = unary_union([q for q in _cut_arm(polys_list(walk), 0.01) if q.within(YARD.buffer(0.1))]).buffer(0.08, join_style=2).buffer(-0.08, join_style=2)
_yard = _yard.union(box(22.3, 140.45, 25.0, 143.3))                  # (the corner by the bamboo bed was bare ground)
_surface = unary_union([_roads_all, _yard]).buffer(0.011, join_style=2).buffer(-0.011, join_style=2)
data = {
    'roads': polys(_roads_all),
    'wucai': polys(wucai),
    'walk': [poly_json(q) for q in _cut_arm(polys_list(walk), 0.01) if not q.within(YARD.buffer(0.1))],
    'yard': [poly_json(q) for q in _cut_arm(polys_list(walk), 0.01) if q.within(YARD.buffer(0.1))],   # round the row of houses: like the road
    'road_surface': polys(_surface),
    'lawn': [poly_json(q) for p in _lawn_d for q in getattr(p.buffer(-KERB), 'geoms', [p.buffer(-KERB)])],
    'kerb': [poly_json(q) for p in _lawn_d for q in getattr(p.difference(p.buffer(-KERB)), 'geoms',
                                                         [p.difference(p.buffer(-KERB))])],
    'pool': POOL,
    'sculpture': SCULPTURE,
    'stones': stones,
    'lamps': lamps,
    'boards': boards,
    'manholes': manholes,
    'yellow_line': None,                                  # owner: no yellow centre line on 五城路 (removed, v1.3)
    'bollards': [[-6.4, 6.0 + 0.6 * i] for i in range(6)],  # steel bollards by the guard house (photo)
    'gate_boards': [[8.2, 2.0 + 1.05 * i] for i in range(7)],  # display boards left of the gate (photo)
    'trees': trees,
    'garden': poly_json(GARDEN),
    'pond': polys(POND_D), 'pond_rim': polys(POND_D.buffer(0.45, 64).difference(POND_D)),
    'hedges': [poly_json(q) for q in _cut_arm(HEDGE, 0.3)],
    'pond_bridge': POND_BRIDGE,
    'kaishui': poly_json(KAISHUI), 'boiler_row': [poly_json(b) for b in BOILER_ROW], 'garden_wall': {'y': WALL_Y, 'x': WALL_X, 'moon': MOON},
    'boiler_lane': {'lane': LANE, 'north_wall_y': N_WALL_Y, 'north_moons': N_MOONS, 'taps': TAPS,
                    'bamboo_bed': poly_json(BAMBOO_BED), 'bench': LANE_BENCH, 'bins': LANE_BINS},
    'pavilion': PAV, 'arch_gate': ARCH, 'sculptures': SCULPTURES, 'lotus': LOTUS, 'rock': ROCK, 'garden_benches': [],   # owner: no benches (G_BENCHES stay as clearings)
   
    'courts': COURTS, 'court_pad': polys(court_pad.intersection(CAMPUS)),
    'platform': polys(platform), 'plat_step': polys(plat_step),
    'nanmen': NANMEN, 'name_stone': NAME_STONE,
    'south_hedge': [poly_json(h) for h in SOUTH_HEDGE], 'gym_bridge': GYM_BRIDGE,
    'rear_hedge': [poly_json(h) for h in REAR_HEDGE], 'rear_balls': REAR_BALLS,
    'terrain': {'zones': [{'name': n, 'plane': pl, **poly_json(p)} for n, p, pl in TERRAIN], 'cliffs': CLIFFS,
                'soft': SOFT, 'soft_w': SOFT_W,
                # every zone + the rest of the world (upper level) as clean polygons, for the ground under it all
                # (opened by 2 mm: the zones' shared edges differ by hairs, which left hair-thin spikes of
                # the upper level along the 和平门路 ramp; ground_far made them a wire 14 cm under the upper
                # level, in the air over the ramp: an invisible wall (owner 2026-12-12))
                'far': [{'plane': [0.0, 0.0, 0.0], **poly_json(q)} for q in polys_list(
                    box(-470.0, -350.0, 470.0, 710.0).difference(unary_union([p for _, p, _ in TERRAIN]))
                    .buffer(-0.002, join_style=2).buffer(0.002, join_style=2))] +
                       [{'plane': pl, **poly_json(p)} for n, p, pl in TERRAIN],
                'drop': DROP, 'plat_h': PLAT_H},
    'sports_apron': polys(sports_apron),
    'fence': fence,
    'pingpong': pingpong,
    'flagpoles': flagpoles,
    'signpost': signpost,
    'wu_hedge': wu_hedge,
    'bench_pad': poly_json(BENCH_PAD),
    'cherry_bench': CHERRY_BENCH,
    'wucheng_lamps': wucheng_lamps,
    'lib_lamps': lib_lamps,
    'stone_book': STONE_BOOK,
    'benches': BENCHES,
    'block': poly_json(block if block.geom_type == 'Polygon' else max(block.geoms, key=lambda g: g.area)),
}
with open(OUT, 'w') as f:
    json.dump(data, f)
print(len(trees), 'trees:', {k: sum(1 for t in trees if t[0].startswith(k)) for k in CROWN})
print('wrote', OUT, {k: len(v) for k, v in data.items() if isinstance(v, list)},
      'lawn %.0f m2, wucai %.0f m2, roads %.0f m2' % (sum(p.area for p in lawn), wucai.area, roads.area))
