"""佳賢圖書館: the one plan, used by library.py (outside) and library_in.py (inside). Campus frame (+X = west, +Y = south, metres).

What is known: the front (owner photos), the way in (owner 2026-12-26: gates, reading areas left and right of them, the stairs ahead on the
right), the rooms on refs/library_in/. From the 2017 photo blog there: the main block behind the front is higher than it and has three rows of
windows, the top row arched with white surrounds; a side door with a steel-and-glass canopy in the front block's blank south end; a
roof terrace with lawn, a deer and rabbits; on it the cylinder's top storey, glass behind timber slats of varied length.
GUESS: every dimension not in site.json, which room lies where, the third storey's height, the inside of the 2nd floor's hall.
"""
FX, YN, YS = 101.94, 35.12, 62.0            # front block: east face, north and south ends
XB = 108.3                                  # where the main block begins
MX1, MY0, MY1 = 132.54, 30.27, 67.93        # main block: west, north, south faces
CCX, CCY, CR = 114.457, 35.401, 6.99        # the cylinder (its slats)
TW, IN = .45, .47                           # outer walls; the rooms' faces stand 2 cm inside them
ZF = (1.5, 5.1, 8.7)                        # floors
FH = 3.6
ROOF = 12.3                                 # terrace
PARA = 13.4                                 # the main block's parapet (1.1 m over the terrace)
H1 = 10.2                                   # the front block's
ZC = tuple(z + 3.05 for z in ZF)            # ceilings
CYL_TOP = 16.6
YC = (YN + YS) / 2                          # the portal's axis
XD = FX + 2.4                               # the glass front of the portal's tunnel

# rooms' faces
X0, X1 = FX + IN, MX1 - IN
Y0, Y1 = YN + IN, YS - IN                   # front block
MYN, MYS = MY0 + IN, MY1 - IN               # main block
XM = XB + IN                                # its east wall where it is an outer wall

# the core behind the entrance hall: stairs, then closed rooms
SX0, SX1, SY0, SY1 = 112.3, 118.8, 42.3, 45.9      # stair hall, clear
SY2 = 54.0                                          # the closed rooms' south wall (centre line)
WT = .20                                            # inner walls
CXE, CXW = SX0 - WT / 2, SX1 + WT / 2               # centre lines of the core's east and west walls
CYN, CYM = SY0 - WT / 2, SY1 + WT / 2
ST = dict(nr=12, rise=.15, tread=.29)
SF0 = SX0 + 1.60                                    # foot of the first flight; half landing from SF1
SF1 = SF0 + 11 * .29
LN, LS = (SY0, 43.98), (44.22, SY1)                 # lanes: first flight north (up to the west), second south (back to the east)

# round room
RI, RO = 6.20, 6.45

# windows: (centre, half width, sill, spring or head, arched)
W_TALL = dict(r=1.0, sill=1.75, spring=6.6)


def bays(a, b, n):
    w = (b - a) / n
    return [a + w * (i + .5) for i in range(n)]


FRONT_WIN = bays(YN, YC - 3.5, 3) + bays(YC + 3.5, YS, 3)         # y of the front's tall windows
NORTH_WIN = [(FX + XB) / 2]                                        # x, the front block's north end
W2 = .75                                                           # half width of the main block's windows
S_WIN = bays(XB, MX1, 7)                                           # x, main block south
W_WIN = bays(MY0, MY1, 11)                                         # y, west
CYL_X = 119.2                                                      # where the cylinder leaves the north face
N_WIN = bays(CYL_X, MX1, 4)                                        # x, north
E_WIN = bays(YS, MY1, 2)                                           # y, east, beside the front block's south end
E3_WIN = bays(39.4, YS, 7)                                         # y, east, 3F: over the front block's roof
E3 = dict(r=.70, sill=10.28, spring=11.0)


def row(k):
    """(sill, head) of the main block's windows on floor k; the top row is arched: head = spring there."""
    return (ZF[k] + .9, ZF[k] + (2.6 if k < 2 else 1.85))


# side door (blog2017_4.jpg)
SD = (104.35, 105.65)
SD_H = 2.35
# ways into the round room (angles in degrees from +x towards +y), by floor
RD = {0: (149.0, 14.0), 1: (165.0, 14.0), 2: (124.0, 14.0)}
RD_W = 8.5                                                          # half width in degrees (1.86 m)
# the round room's glass: the part of the cylinder that stands outside
CYL_OUT = (-176.0, -47.5)
CYL_WIN = [(-172.0 + i * 20.0 + 2.6, -172.0 + (i + 1) * 20.0 - 2.6) for i in range(6)]      # six windows a storey
RG = 6.62                                                          # the glass
# roof: stair house, the pavilion's way in
SH_TOP = 15.2
PAV_IN = (106.0, 122.0)
