"""The one plan of the 体育馆 (used by gym.py, the outside, and gym_in.py, the inside).

Two frames, z in both from the hall's floor (FL above the ground round the building):
* the building's (gym.py): x from the outer face of the east (field) wall to the west, y from the outer face of the north wall to the
  south; world() turns it into campus coordinates;
* the hall's (gym_in.py): the same turned by 180 degrees: x from the WEST wall ("far": the stand in the photos) to the east, y from
  the SOUTH wall (the one with the big screen, "led") to the north, where the stage is; world_in(). to_out() converts.

Measured (2026-12-24) by solving the cameras of five photos in refs/gym_in/ together (known: a badminton court, the basketball
court's circle and key, the 40.4 m of the building's north-south side = six bays); they agree to a few pixels. The hall takes the whole
building: 60 x 40 m, a stand along each end, stage and big screen on the long sides.
Which way round (owner: you come in from the north face beside the stage): the photos are taken from the EAST stand. Proof: through the
windows over the doors beside the stage (stage_side.jpg) one sees the little square holes of the brick field that stands before that
very door on the north face (B_2m01.jpg), and the glass strips next to it; the outside screen wall stands SKIN before the hall's wall.
GUESS: the east wall (the photos were taken from the stand before it), the rooms under the stands; that the south face mirrors the north.
"""
import math
from mathutils import Matrix, Vector

W, L = 60.4, 40.36                       # outside, east-west and north-south
FL = 0.45                                # the hall's floor over the ground outside (three granite steps, entrance_steps.jpg)
WT = 0.35                                # outer walls
CX, CY = 30.2, 20.18                     # middle of the hall
XB = [4.25 + 6.5 * k for k in range(9)]  # pilasters of the north and south walls
BAY = [7.5 + 6.5 * k for k in range(8)]  # the bays between them (a narrow one is left at each corner)
YB = [0.68 + 6.5 * k for k in range(7)]  # pilasters of the east and west walls
YBAY = [3.93 + 6.5 * k for k in range(6)]
F2 = 4.85                                # the terrace outside / the corner platforms inside


def zc(x):
    """Underside of the roof's space frame (hall frame): 18.3 m at the west wall, falling in a hollow curve to 14.2 m seven metres
    before the east wall, then rising again (gym_bridge_nw.png, B_2m01.jpg: the roof's edge along the north face)."""
    return 14.2 + 4.1 * ((53 - x) / 53) ** 2 if x < 53 else 14.2 + .0052 * (x - 53) ** 2


ZDECK = 2.3                              # the roof deck over zc
GW = 2.1                                 # glass width of the tall north / south windows
FR = 0.36                                # their broad timber frames inside
MID, SMALL, TOP0 = (8.30, 10.90), (6.47, 7.29), 11.75
E_W, E_Z, E_SHORT = 4.7, (11.8, 17.5), 15.1          # the big west windows; the two in the middle are only the upper part
W_Z = (10.7, 13.0)                       # east (GUESS)
G_W, G_Z = 4.4, (0.72, 3.75)             # ground-floor windows
DOOR_H = 2.2
DOOR_A = (0.9, 3.1)                      # east wall, by the north-east corner under the bridge (owner); building frame
SKIN = (3.62, 3.92)                      # the brick and glass screen before the north / south wall: inner, outer face
SKIN_X = (-2.0, 30.25)                   # how far it goes (building frame)
P_DOOR = (0.72, 2.12, 2.52)              # 2nd-floor doors in bays 0 and 7: half width, door head, fanlight head (over F2)


def pair(c):
    """The two double doors of a door bay."""
    return ((c - 2.10, c - 0.28), (c + 0.28, c + 2.10))


def windows_ns(led):
    """Hall frame. Glass of the wall with the big screen (led) or behind the stage: [(x0, x1, z0, z1, columns, rows)]."""
    out = []
    for k, c in enumerate(BAY):
        a, b = c - GW / 2, c + GW / 2
        zt = zc(c) - 0.95
        screen = led and k in (3, 4)                       # the big screen hangs before the lower ones
        if k in (0, 7):
            out.append((a, b, *MID, 2, 4))
            if k == 0:
                out += [(a, b, TOP0, 14.35, 2, 4), (a, b, 15.05, zt, 2, 2)]
            else:
                out.append((a, b, TOP0, zt, 2, 2))
            continue
        out.append((a, b, TOP0, zt, 2, max(2, round((zt - TOP0) / 0.75))))
        if not screen:
            out += [(a, b, *MID, 2, 4), (a, b, *SMALL, 2, 1)]
    for c, w in ((2.35, 1.2), (W - 2.35, 1.2)):              # the narrow corner bays, over the control rooms
        zt = zc(c) - 0.95
        if zt > 15:
            out += [(c - w / 2, c + w / 2, 12.2, 14.2, 2, 3), (c - w / 2, c + w / 2, 14.7, zt, 2, 3)]
        else:
            out.append((c - w / 2, c + w / 2, 12.0, zt, 2, 1))
    for k in (1, 3, 4, 6):
        out.append((BAY[k] - G_W / 2, BAY[k] + G_W / 2, *G_Z, 5, 3))
    return out


def doors_ns(led):
    """[(name, x0, x1, z0, z1 of the opening, door head)]"""
    s = 's' if led else 'n'
    out = []
    for k in (2, 5):
        for i, (a, b) in enumerate(pair(BAY[k])):
            out.append((f'{s}{k}{"ab"[i]}', a, b, 0.0, DOOR_H, DOOR_H))
    for k in (0, 7):
        out.append((f'{s}up{k}', BAY[k] - P_DOOR[0], BAY[k] + P_DOOR[0], F2, F2 + P_DOOR[2], F2 + P_DOOR[1]))
    return out


def windows_ew(far):
    out = []
    for k, c in enumerate(YBAY):
        if far:
            out.append((c - E_W / 2, c + E_W / 2, E_SHORT if k in (2, 3) else E_Z[0], E_Z[1]))
        else:
            out.append((c - E_W / 2, c + E_W / 2, *W_Z))
    return out


def openings():
    """Every hole in the hall's walls on their inner faces, hall frame: [axis of the wall, its place, from, to, z from, to] (web: portal.ts)."""
    out = []
    for led in (True, False):
        out += [['x', WT if led else L - WT, *h[:4]] for h in windows_ns(led)] + [['x', WT if led else L - WT, *d[1:5]] for d in doors_ns(led)]
    for far in (True, False):
        out += [['y', WT if far else W - WT, *h] for h in windows_ew(far)]
    out.append(['y', W - WT, L - DOOR_A[1], L - DOOR_A[0], 0.0, DOOR_H])
    return [[h[0], *(round(v, 4) for v in h[1:])] for h in out]


def big_bars(y0, y1, z0, z1):
    """The irregular bars of the big windows (stand_wide.jpg): [(y0, z0, y1, z1)] centre lines."""
    out = []
    n = round((z1 - z0) / 0.72)
    h = (z1 - z0) / n
    for i in range(1, n):
        out.append((y0, z0 + i * h, y1, z0 + i * h))
    pat = ((0.25, 0.5, 0.75), (0.13, 0.37, 0.5, 0.63, 0.87), (0.25, 0.5, 0.75), (0.25, 0.5, 0.75), (0.13, 0.5, 0.87))
    for i in range(n):
        for f in pat[(n - i) % len(pat)]:
            y = y0 + (y1 - y0) * f
            out.append((y, z0 + i * h, y, z0 + (i + 1) * h))
    return out


def grid_bars(x0, x1, z0, z1, nc, nr):
    out = [(x0 + (x1 - x0) * i / nc, z0, x0 + (x1 - x0) * i / nc, z1) for i in range(1, nc)]
    return out + [(x0, z0 + (z1 - z0) * j / nr, x1, z0 + (z1 - z0) * j / nr) for j in range(1, nr)]


def frame(br):
    """(origin, x axis, y axis) in campus coordinates from plaza.json gym_bridge: the east face runs from face[0] to face[1]."""
    a, b = Vector((*br['face'][0], 0)), Vector((*br['face'][1], 0))
    v = (b - a).normalized()
    return a, Vector((v.y, -v.x, 0)), v


def world(br, zb):
    o, ux, uy = frame(br)
    M = Matrix.Identity(4)
    for i in range(3):
        M[i][0], M[i][1], M[i][2] = ux[i], uy[i], (0, 0, 1)[i]
        M[i][3] = o[i]
    M[2][3] = zb + FL
    return M


def world_in(br, zb):
    """The hall's frame: turned by 180 degrees about the building's middle."""
    return world(br, zb) @ Matrix.Translation((W, L, 0)) @ Matrix.Rotation(math.pi, 4, 'Z')


def to_out(rows, size=W):
    """[(a, b, ...)] spans of the hall's frame -> the building's."""
    return [(size - r[1], size - r[0], *r[2:]) for r in rows]


def rect(br):
    """The outline as an exact rectangle in campus coordinates (the site plan's is up to 0.3 m out of square)."""
    o, ux, uy = frame(br)
    return [[*(o + ux * x + uy * y)[:2]] for x, y in ((W, 0), (W, L), (0, L), (0, 0))]


def wall(face, t0, t1, z0, ztop, holes, cuts=()):
    """A wall plane with holes [(t0, t1, z0, z1)], its top following ztop(t). Calls face([(t, z) x 4], counter-clockwise in t, z)."""
    T = {t0, t1, *(c for c in cuts if t0 < c < t1)}
    for h in holes:
        T |= {t for t in h[:2] if t0 < t < t1}
    T = sorted(T)
    for a, b in zip(T, T[1:]):
        if b - a < 1e-5:
            continue
        m = (a + b) / 2
        z = z0
        for h in sorted((h for h in holes if h[0] < m < h[1] and h[2] < ztop(m)), key=lambda h: h[2]):
            if h[2] - z > 1e-4:
                face([(a, z), (b, z), (b, h[2]), (a, h[2])])
            z = max(z, h[3])
        face([(a, z), (b, z), (b, ztop(b)), (a, ztop(a))])
