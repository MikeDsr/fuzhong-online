"""2号 and 1号学生公寓: one plan for the outside (wucheng.py) and the inside (dorm_in.py). No bpy here.

Local frame of a building: s along the front (五城路) from its west corner to the east, t into the building, z up; the
floors' heights are absolute. World = O + s * E + t * N (see Frame). Measured in refs/dorm/story_dorm2_front.jpg (rectified,
out/rect.py): the window columns of the 1号 and of the 2号's east half, their widths, heights and the storeys (3.10 / 3.29 m),
the stair windows of the 1号, the projecting part of the 2号. The corridor in the middle with the window at its west end,
the shaft doors facing each other and the rooms beyond them: story_corridor.jpg; the rooms: the vlog.

GUESS: the 2号 west of its projecting part (hidden in the photo: the same 3.6 m bays, which hit the two windows one sees),
everything on the street side, which bays hold the stairs, the washrooms and the way in.
"""
import math

WO = 0.30                     # outer walls
PT = 0.20                     # partitions
RD = 5.35                     # rooms: depth, width (inside)
RW = 3.37
CW = 2.10                     # corridor
TS1 = WO + RD                 # south rooms' back wall (inner face)
TC0 = TS1 + PT                # corridor
TC1 = TC0 + CW
TN0 = TC1 + PT                # north rooms' back wall
D = TN0 + RD + WO             # 13.80, the building's depth
MS = TS1 + PT / 2             # middles of the corridor walls: the web cuts the modules there
MN = TC1 + PT / 2
F0 = 0.45                     # 1号: ground floor over the ground
WIN = (1.46, 0.92, 2.34)      # a room's window: width, sill, top (over the floor)
WIN_B = (1.75, 0.84, 2.39)    # the projecting part's
STW = (1.42, 0.03, 1.11)      # stair window: it lights the half landing below the floor it is measured from


class Frame:
    def __init__(self, w, e):
        dx, dy = e[0] - w[0], e[1] - w[1]
        self.L = math.hypot(dx, dy)
        self.o, self.e = w, (dx / self.L, dy / self.L)
        self.n = (-self.e[1], self.e[0])                 # into the building

    def P(self, s, t):
        return (self.o[0] + self.e[0] * s + self.n[0] * t, self.o[1] + self.e[1] * s + self.n[1] * t)


def _bays(s0, pitch, n):
    return [round(s0 + pitch * (i + 0.5), 3) for i in range(n)]


# --- 2号: 8 storeys. bays: centre, what stands south / north of the corridor ('r' room, 'b' deep room of the projecting
# part, 'w' washroom, 's' stair, 'e' way in on the ground floor, a room above)
_w = _bays(0.24, 3.6, 9)
_e = _bays(34.01, 3.675, 5)
D2 = dict(
    id='dorm2', fr=Frame((-48.43, 15.22), (-101.24, 16.035)), floors=8,
    z=[round(1.12 + 3.29 * k, 3) for k in range(9)],                    # floor levels, the last one = under the roof
    south=[(c, 'w' if i == 7 else 'r') for i, c in enumerate(_w)] + list(zip(_e, 'bbber')),
    north=[(c, 's' if i == 0 else 'w' if i == 8 else 'r') for i, c in enumerate(_w)] + list(zip(_e, 'rrrsr')),
    shaft=(32.70, 33.95), bay=(33.80, 45.05, 1.60), top=28.95, win_w=1.15,
)
# --- 1号: 5 storeys; its west end stands against the 2号
_o = _bays(6.07, 3.57, 12)
D1 = dict(
    id='dorm1', fr=Frame((-101.55, 14.96), (-150.58, 15.79)), floors=5,
    z=[F0 + 3.10 * k for k in range(6)],
    south=[(1.55, 's')] + [(c, 'r') for c in _o],
    north=[(4.17, 'w')] + [(c, 'r') for c in _o],
    stair=(0.24, 2.86), hall=(3.00, 5.93), hall_win=(3.55, 0.97, 0.87, 2.32),   # column B: centre, width, sill, top
    top=17.35,
)
