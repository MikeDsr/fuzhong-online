"""科技馆 + 小会议厅: the one plan, used by kejiguan.py (outside) and kejiguan_in.py (inside).

Campus frame: north (the street) = -y, west = +x. Storeys k = 0..3, floors ZF[k]. Outer faces X0/X1/Y0/Y1..., inner faces a wall's
thickness TW further in. Owner 2026-12-26: through the front door one sees the standing mirror; straight on and then left are the stairs;
facing the front door there is a small flight of steps on the left up to a little glass door: the stepped meeting hall, its platform on the right (north). GUESS: everything else in this plan (the block is 52 m long and the photos show the hall, one corridor and one laboratory).
"""
XE, XJ, XW = 50.2, 80.0, 102.6      # east end, joint of the plain block and the 科技馆 part, west end
YN, YS = -2.0, 13.3                 # street face, south face
XN, YNO = 96.7, 8.6                 # the notch in the south-west corner: its two walls
TW = .25                            # outer walls
GF, FH, NF = 1.12, 3.7, 4
ZF = tuple(GF + FH * k for k in range(NF))
TOP = GF + FH * NF
ZC = (ZF[0] + 3.25, ZF[1] + 3.05, ZF[2] + 3.05, ZF[3] + 3.05)
GD = .10                            # the panes stand this far inside the outer face
CY0, CY1 = 4.65, 7.05               # corridor
WT = .20
# rooms: spans along x between the partitions' middles
NORTH = [(54.3, 65.1), (65.1, 72.3), (72.3, 79.4), (79.4, 88.9), (88.9, 96.1), (96.1, None)]
SOUTH = [(None, 61.5), (61.5, 72.3), (72.3, 79.4), (79.4, 88.35), (88.35, None)]
HALL_X0 = 86.20                     # 1F entrance hall's east wall face; it runs west to the outer wall
DOORS = (93.7, 91.1, 88.5)          # front doors (middles), 2.0 wide, 2.6 + the light over them to 3.1
NOTCH_DOOR = (11.45, 12.85, 2.70)    # glass door from the hall to the notch platform: y0, y1, height
# stairs: the west one beside the hall (axis x), the east one at the far end (axis y)
NR, RISE, TREAD = 12, FH / 24, .29
SW = dict(axis='x', s0=97.50, d=1, a=(6.62, YNO - TW), b=(4.65, 6.38), x=(96.90, XW - TW), y=(4.65, YNO - TW))
SE = dict(axis='y', s0=3.10, d=-1, a=(52.42, 54.20), b=(XE + TW, 52.18), x=(XE + TW, 54.20), y=(YN + TW, 4.45))
STRIP = 99.5                        # the stair's window strip in the notch


def _row(L, m, sp, n):
    k = int((L - m) // sp)
    return [(L - k * sp) / 2 + (j + .5) * sp for j in range(k)]


EW = [XE + v for v in _row(XJ - XE, 1.0, 3.6, 0)]                 # plain block, both long faces (x)
KN = [XJ + v for v in _row(XW - XJ, 1.6, 2.4, 0)]                 # 科技馆 part, street side (x)
KS = [XN - v for v in _row(XN - XJ, 1.6, 2.4, 0)]                 # south side (x)
KW = [YN + v for v in _row(YNO - YN, 1.6, 2.4, 0)]                # west end (y)


def win_k(k):
    """科技馆 part: half width, sill, head."""
    return (.675, ZF[k] + .95, ZF[k] + 2.90) if k == 0 else (.60, ZF[k] + .90, ZF[k] + 2.50)


def north(k):
    """[(x, half width, sill, head)] of the street face."""
    w = []
    for x in EW:
        if x < 54.2:                                                # the east stair: on its half landings
            z = ZF[k] + FH / 2 if k < 3 else ZF[k]
            w.append((x, 1.05, z + .9, min(z + 2.5, TOP - .75)))
        else:
            w.append((x, 1.05, ZF[k] + .9, ZF[k] + 2.7))
    return w + [(x, *win_k(k)) for x in KN]


def south(k):
    w = [(x, 1.05, ZF[k] + .9, ZF[k] + 2.7) for x in EW]
    return w + [(x, *win_k(k)) for x in KS if k or not 84.5 < x < 95.9]


def west(k):
    return [(y, *win_k(k)) for y in KW if k >= 2 and y < 4.4]


def notch_w(k):
    return [(10.95, *win_k(k))] if k else []


def strip(k):
    return [(STRIP, .45, ZF[k] + 1.95, ZF[k] + (4.30 if k < 3 else 2.95))]


# ------------------------------------------------------------------ 小会议厅 (on the site plan's 报告厅 outline)
# Owner 2026-12-27 (refs/kejiguan/porch_left_owner.png = the left end of front_old.jpg): on the porch, beside the front door, an open bay in
# the west side wall; steps go up behind it, a glass door at their top, and through it one is in the hall. Nothing stands in the way (no cheek
# block, no rails, no steps of its own outside). GUESS: the covered landing's length, its two openings to the south; seven steps counted on the photo.
MX0, MX1 = XW, 118.6
MY0, MY1 = -1.5, 16.2
M_SN, M_SR, M_ST = 7, .14, .30      # the steps
M_UP = M_SN * M_SR
MH, MP = 6.7 + M_UP, 7.4 + M_UP     # roof, parapet
MI = (MX0 + .30, MY0 + TW, MX1 - TW, MY1 - TW)       # inner faces
M_REAR, M_ROWS, M_DROP, M_DEEP = GF + M_UP, 9, .125, .95
M_Y = 14.35                         # edge of the rear aisle; row i stands between M_Y - i * M_DEEP and the next
M_FRONT = M_REAR - (M_ROWS - 1) * M_DROP
M_STAGE_Y, M_STAGE = 3.30, M_FRONT + .55
M_ZC = 5.75 + M_UP
M_DOOR = (14.40, 15.66, 2.35)       # the glass door in the hall's east wall (y0, y1, height)
M_WIN = (4.9, 7.7, 10.5, 13.3)      # west windows (y), half width .85
M_WZ = (1.75 + M_UP, 4.55 + M_UP)
M_SIDE = (4.35, 6.9)                # the two shut doorways in the east wall near the front (y middles)
# the covered way up: outer faces x0 (the porch wall's back), north (onto the little court in the notch), south; roof, parapet, ceiling
FX0, FY0, FY1 = 95.6, YS, 16.0
F_ROOF, F_PAR, F_ZC = 5.10, 5.50, 4.80
FI = (FX0, FY0 + TW, MX0, FY1 - TW)                  # inner faces
F_BAY = (13.90, 15.70, 4.28)        # the open bay in the porch's side wall: y0, y1, its head
F_S0 = FX0 + .10                    # foot of the steps
F_WIN = (99.0, 101.2)               # openings to the south (x), half width .80, no glass
F_WZ = (M_REAR + .95, M_REAR + 2.35)
PLAT = (XN, YNO, MX0, FY0)          # paved court in the notch, reached from the entrance hall's glass door only
