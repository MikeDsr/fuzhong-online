"""The printed sports boards on the east side of the volleyball / badminton courts, and the chain-link mesh
of the basketball courts' south fence.

  python blender/tools/make_board_tex.py        (numpy, Pillow; deterministic)

Writes blender/campus/tex/court_boards.png (3 x 3 cells, sports.court_boards maps one cell per board) and
blender/campus/tex/chainlink.png (RGBA, one tile = CHAIN_TILE m).

Source: refs/courts/volleyball_east_boards.jpg (owner). A board is only ~110 pixels wide in the photo, so
the pictures are redrawn after it: same subjects, places and colours, in its ink / watercolour style.
Read off the photo: 1 horse racing, 2 leap in a stadium at night, 3 cyclist in a white frame, 4 goalkeeper's
gloves and the flying ball, 5 volleyball spike over a city, 6 blue runner in a thin frame, 7 basketball with
生命在于运动 on a wave, 8 blue header 生命在… (the rest is hidden by the app's button; taken as the same slogan)
over a figure in a ring, 9 a blue-purple figure.
GUESSES: 9 (mostly hidden) and every fine detail. The rows of small print are not legible: left out.
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'blender', 'campus', 'tex')
F_HEI = 'C:/Windows/Fonts/msyhbd.ttc'
CELL = 896                      # pixels per board in the atlas
U = 900.0                       # drawing units per board height
K = 2                           # supersampling
S = CELL * K / U
CHAIN_TILE = 0.24               # m: 4 x 4 diamonds of 60 mm
rng = np.random.default_rng(41)


# ---------------------------------------------------------------- helpers (arrays are float RGB 0..255)
def fnoise(h, w, scale, octaves=4, ax=1.0, ay=1.0, seed=0):
    """Fractal noise in [0, 1]; ax / ay stretch it (streaks)."""
    r = np.random.default_rng(seed)
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for o in range(octaves):
        gw, gh = max(2, int(w / (scale * ax)) + 2), max(2, int(h / (scale * ay)) + 2)
        g = Image.fromarray((r.random((gh, gw)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        out += amp * np.asarray(g, np.float32) / 255
        tot += amp
        amp *= 0.55
        scale /= 2
    out /= tot
    lo, hi = np.percentile(out, (1, 99))
    return np.clip((out - lo) / (hi - lo), 0, 1)


def curve(pts, n=14, closed=False):
    """Catmull-Rom through pts (any number of components)."""
    P = np.asarray(pts, float)
    if len(P) < 3 and not closed:
        t = np.linspace(0, 1, n)[:, None]
        return P[0] * (1 - t) + P[-1] * t
    Q = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                              + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    if not closed:
        out.append(P[-1])
    return np.array(out)


class Board:
    def __init__(self, w=U, seed=0):
        self.w, self.W, self.H = w, int(round(w * S)), int(round(U * S))
        self.seed = seed
        self.a = np.zeros((self.H, self.W, 3), np.float32)
        self.yy, self.xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32) / S

    def ns(self, scale, octaves=4, ax=1.0, ay=1.0):
        self.seed += 1
        return fnoise(self.H, self.W, scale * S, octaves, ax, ay, self.seed)

    # masks -------------------------------------------------------------
    def mask(self, draw, blur=0.0):
        im = Image.new('L', (self.W, self.H), 0)
        draw(ImageDraw.Draw(im))
        if blur:
            im = im.filter(ImageFilter.GaussianBlur(blur * S))
        return np.asarray(im, np.float32) / 255

    def poly(self, pts, blur=0.0, smooth=True):
        q = curve(pts, closed=True) if smooth else np.asarray(pts, float)
        return self.mask(lambda d: d.polygon([tuple(p * S) for p in q], fill=255), blur)

    def limb(self, *paths, blur=0.0):
        """Tapered strokes: each path is a list of (x, y, radius)."""
        def dr(d):
            for path in paths:
                q = curve(path, 20) * S
                for (x0, y0, r0), (x1, y1, r1) in zip(q[:-1], q[1:]):
                    r0, r1 = max(r0, .4), max(r1, .4)
                    L = math.hypot(x1 - x0, y1 - y0)
                    if L > 1e-6:
                        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
                        d.polygon([(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1),
                                   (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)], fill=255)
                    d.ellipse((x0 - r0, y0 - r0, x0 + r0, y0 + r0), fill=255)
                x, y, r = q[-1]
                d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        return self.mask(dr, blur)

    def ell(self, cx, cy, rx, ry, rot=0.0, blur=0.0, ring=None):
        t = np.linspace(0, 2 * math.pi, 90, endpoint=False)
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        P = np.stack([cx + rx * np.cos(t) * c - ry * np.sin(t) * s, cy + rx * np.cos(t) * s + ry * np.sin(t) * c], 1)
        if ring:
            return self.limb([(x, y, ring) for x, y in np.vstack([P, P[:1]])[::3]] + [], blur=blur)
        return self.poly(P, blur, smooth=False)

    def field(self, pts, power=2.2):
        """Colour field: (x, y, (r, g, b)) control points, smoothly interpolated."""
        num = np.zeros_like(self.a)
        den = np.zeros((self.H, self.W, 1), np.float32)
        for x, y, c in pts:
            w = 1.0 / (((self.xx - x) ** 2 + (self.yy - y) ** 2) / 2500 + 0.35) ** (power / 2)
            num += w[..., None] * np.asarray(c, np.float32)
            den += w[..., None]
        return num / den

    # painting ----------------------------------------------------------
    def over(self, m, col, op=1.0):
        m = np.clip(m * op, 0, 1)[..., None]
        self.a = self.a * (1 - m) + np.asarray(col, np.float32) * m

    def mul(self, m, col, op=1.0):
        """Transparent wash (multiply)."""
        m = np.clip(m * op, 0, 1)[..., None]
        self.a = self.a * (1 - m + m * np.asarray(col, np.float32) / 255)

    def water(self, m, col, op=0.95, edge=0.35, grain=0.35):
        """Watercolour: uneven pigment, darker rim."""
        im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
        inner = np.asarray(im.filter(ImageFilter.GaussianBlur(7 * S)), np.float32) / 255
        rim = np.clip(m - inner, 0, 1) * 1.6
        n = self.ns(90, 5)
        c = np.asarray(col, np.float32)
        c = c + (255 - c) * (grain * 0.55 * n)[..., None]
        c = c * (1 - edge * rim)[..., None]
        self.over(m, c, op)

    def ink(self, m, dark, light, angle=30, scale=10, bias=0.5, op=1.0, soft=0.18):
        """Dry-brush hatching inside m: dark strokes along `angle` over a light tone."""
        a = math.radians(angle)
        u = (self.xx * math.cos(a) + self.yy * math.sin(a))
        v = (-self.xx * math.sin(a) + self.yy * math.cos(a))
        r = np.random.default_rng(self.seed + 991)
        self.seed += 1
        gw, gh = 256, 256
        g = np.asarray(Image.fromarray((r.random((gh, gw)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)),
                       np.float32) / 255
        g = (g - g.min()) / (g.max() - g.min())
        iu, iv = u / (scale * 7), v / scale
        def samp(iu, iv):
            x0, y0 = np.floor(iu), np.floor(iv)
            fx, fy = iu - x0, iv - y0
            fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
            x0, y0 = x0.astype(int), y0.astype(int)
            G = lambda a, b: g[b % gh, a % gw]
            return ((G(x0, y0) * (1 - fx) + G(x0 + 1, y0) * fx) * (1 - fy)
                    + (G(x0, y0 + 1) * (1 - fx) + G(x0 + 1, y0 + 1) * fx) * fy)
        t = 0.65 * samp(iu, iv) + 0.35 * samp(iu * 2.3 + 17, iv * 2.3 + 5)
        t = np.clip((t - (1 - bias) * 0.5 - 0.25) / soft + 0.5, 0, 1)[..., None]
        self.over(m, np.asarray(light, np.float32) * (1 - t) + np.asarray(dark, np.float32) * t, op)

    def spatter(self, cx, cy, spread, n, col, rmax=6, op=0.8, sx=1.0):
        r = np.random.default_rng(self.seed + 5)
        self.seed += 1
        P = r.normal(size=(n, 2)) * (spread * sx, spread) + (cx, cy)
        R = rmax * r.random(n) ** 3 + 0.8
        m = self.mask(lambda d: [d.ellipse(((x - q) * S, (y - q) * S, (x + q) * S, (y + q) * S), fill=255)
                                 for (x, y), q in zip(P, R)], 0.3)
        self.over(m, col, op)

    def paper(self, col, pts=()):
        """Pale printed ground with soft colour clouds."""
        self.a[:] = np.asarray(col, np.float32)
        self.a *= (0.965 + 0.05 * self.ns(260, 4))[..., None]
        for x, y, rx, ry, c, op in pts:
            d = np.exp(-(((self.xx - x) / rx) ** 2 + ((self.yy - y) / ry) ** 2))
            self.over(d * (0.55 + 0.45 * self.ns(160, 4)), c, op)

    def slogan(self, text, x, y, size, col=(250, 250, 250), shear=0.22, gap=0.98, shade=None):
        f = ImageFont.truetype(F_HEI, int(size * S))
        im = Image.new('L', (self.W, self.H), 0)
        d = ImageDraw.Draw(im)
        for i, ch in enumerate(text):
            d.text(((x + i * size * gap) * S, y * S), ch, font=f, fill=255)
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * (y + size) * S, 0, 1, 0), Image.BICUBIC)
        m = np.asarray(im, np.float32) / 255
        if shade is not None:
            k = int(3 * S)
            sh = np.zeros_like(m)
            sh[k:, k:] = m[:-k, :-k]
            self.over(sh, shade, 0.6)
        self.over(m, col)

    def finish(self, streak=0.10, seam=True):
        """What years outside do to a banner: soft diagonal folds, dirt from the top and bottom edges, the
        joint of the sheets behind it (a hairline at the same height on the paler boards in the photo)."""
        a = math.radians(-27)
        v = -self.xx * math.sin(a) + self.yy * math.cos(a)
        u = self.xx * math.cos(a) + self.yy * math.sin(a)
        k = np.random.default_rng(self.seed + 77)
        L = np.zeros_like(v)
        for _ in range(11):
            c0, wd, am, ph = k.uniform(v.min(), v.max()), k.uniform(6, 26), k.uniform(-1, 1), k.uniform(0, 6)
            c = c0 + 14 * np.sin(u / 260 + ph)
            L += am * np.exp(-((v - c) / wd) ** 2) * (0.6 + 0.4 * np.sin(u / 190 + ph))
        self.a *= (1 + streak * L)[..., None]
        if seam:
            y0 = 582 + 1.5 * np.sin(self.xx / 120)
            self.a *= (1 - 0.30 * np.exp(-((self.yy - y0) / 1.3) ** 2) + 0.05 * np.exp(-((self.yy - y0 - 5) / 3) ** 2))[..., None]
        drip = self.ns(26, 3, 0.8, 14)
        top = np.exp(-self.yy / 60) * (0.35 + 0.65 * drip)
        bot = np.exp(-(U - self.yy) / 34) * (0.4 + 0.6 * self.ns(40, 3))
        self.mul(top, (150, 145, 140), 0.30)
        self.mul(bot, (128, 118, 104), 0.42)
        self.a *= (0.985 + 0.03 * self.ns(12, 2))[..., None]
        im = Image.fromarray(np.clip(self.a, 0, 255).astype(np.uint8))
        return im.resize((CELL, CELL), Image.LANCZOS)


# ---------------------------------------------------------------- the nine boards
PAPER = (214, 214, 222)
INK = (34, 36, 48)


def horse():
    """1: racehorse at full gallop on the water's edge, ink on pale grey (wider than the others)."""
    b = Board(1120, 100)
    b.paper((205, 203, 212), [(260, 180, 420, 240, (222, 220, 228), .6), (900, 420, 420, 260, (194, 192, 204), .5)])
    a = math.radians(-27)                                     # driving diagonal light
    v = -b.xx * math.sin(a) + b.yy * math.cos(a)
    st = fnoise(1, 4000, 60, 4, seed=7)[0]
    b.a *= (0.93 + 0.13 * st[np.clip(((v + 100) * 2.2).astype(int), 0, 3999)])[..., None]
    # far bank, rail, water
    b.over(np.clip(1 - np.abs(b.yy - 652) / 7, 0, 1) * (b.ns(24, 3) > .28), (58, 66, 74), .85)
    b.over(((b.yy > 660) & (b.yy < 722)).astype(np.float32), (190, 190, 200), .6)
    b.over(np.clip(1 - np.abs(b.yy - 729) / 5, 0, 1), (30, 38, 48), .95)
    wat = np.clip((b.yy - 733) / 5, 0, 1)
    rip = b.ns(16, 3, 10, 0.5)
    b.over(wat, b.field([(60, 800, (84, 132, 146)), (420, 850, (132, 158, 166)), (800, 780, (60, 124, 150)),
                         (1080, 820, (52, 112, 140)), (560, 890, (150, 170, 176))]), .95)
    b.a = np.where((wat > 0)[..., None], b.a * (0.86 + 0.26 * rip)[..., None], b.a)
    D, G = (32, 32, 42), (150, 146, 158)
    # tail, far legs
    b.ink(b.limb([(226, 700, 20), (150, 735, 21), (70, 742, 17), (-20, 748, 9)], [(200, 715, 9), (120, 716, 8), (40, 722, 4)],
                 [(190, 745, 8), (110, 764, 8), (20, 766, 3)]), D, (70, 70, 84), 4, 7, .75)
    far = b.limb([(300, 740, 30), (276, 786, 17), (238, 806, 10), (196, 800, 7), (168, 792, 8)],
                 [(610, 765, 26), (664, 800, 15), (722, 800, 9), (768, 826, 7), (790, 836, 8)])
    b.ink(far, D, (92, 92, 106), 20, 8, .7)
    # body: rump, barrel, shoulder, neck, head
    body = b.poly([(214, 712), (232, 672), (290, 648), (360, 645), (430, 654), (520, 662), (600, 660), (650, 640),
                   (700, 604), (752, 582), (800, 578), (818, 596), (780, 640), (738, 700), (704, 760), (668, 796),
                   (610, 800), (520, 784), (440, 776), (392, 770), (330, 786), (262, 772), (226, 748)])
    b.ink(body, D, G, 12, 11, .50)
    b.over(b.poly([(300, 660), (380, 660), (420, 690), (370, 716), (296, 700)], 12), (196, 192, 204), .55)
    b.over(b.poly([(560, 690), (640, 676), (690, 690), (650, 744), (580, 744)], 14), (176, 172, 186), .45)
    b.over(b.poly([(400, 768), (520, 780), (620, 796), (560, 806), (440, 792)], 8), D, .7)
    # muscle lines
    b.over(b.limb([(392, 664, 2), (420, 710, 4), (404, 768, 6)], [(270, 690, 1), (310, 740, 3), (344, 776, 5)],
                  [(640, 660, 2), (668, 708, 4), (652, 770, 5)], [(486, 690, 1), (470, 740, 2), (482, 774, 3)],
                  [(700, 612, 2), (706, 660, 4), (680, 730, 4)], blur=1.2), D, .85)
    head = b.poly([(782, 584), (806, 574), (832, 592), (862, 616), (896, 646), (908, 664), (900, 676), (878, 672),
                   (846, 652), (816, 640), (794, 626)])
    b.ink(head, D, (118, 114, 126), 40, 8, .55)
    b.over(b.limb([(806, 580, 6), (812, 562, 2)], [(796, 582, 5), (792, 566, 2)], [(886, 652, 3), (904, 664, 3)]), D)
    b.over(b.ell(838, 612, 5, 3.5, 35), (14, 14, 18))
    b.over(b.limb([(862, 616, 2), (858, 654, 2)], [(858, 640, 1.6), (780, 648, 1.6), (690, 640, 1.6)], [(808, 600, 2), (850, 652, 2)]),
           (24, 22, 30), .95)                                  # bridle, reins
    b.ink(b.limb([(800, 578, 8), (756, 580, 11), (706, 600, 13), (664, 630, 9)]), D, (60, 58, 70), -30, 5, .8)   # mane
    # near legs: hind driving back, fore reaching out
    near = b.limb([(300, 730, 44), (336, 782, 27), (372, 808, 15), (424, 830, 9), (474, 862, 8), (504, 874, 10)],
                  [(640, 760, 34), (640, 806, 20), (612, 838, 12), (596, 872, 8), (572, 886, 8)])
    b.ink(near, D, (128, 124, 138), 35, 9, .60)
    b.over(b.limb([(494, 868, 9), (512, 880, 9)], [(580, 884, 8), (562, 892, 7)], [(160, 790, 7), (150, 786, 5)],
                  [(786, 834, 7), (800, 842, 6)]), (18, 18, 24))
    # jockey: crouched, white breeches, dark silk, cap; whip hand back
    b.over(b.poly([(520, 700), (540, 640), (590, 616), (628, 640), (606, 686), (560, 716)], 1), (206, 200, 210))
    b.over(b.limb([(600, 650, 17), (566, 690, 14), (590, 724, 10)], blur=.6), (222, 218, 226))
    b.over(b.limb([(590, 726, 9), (570, 760, 8), (596, 772, 6)]), (24, 24, 32))
    b.ink(b.poly([(576, 640), (596, 596), (640, 566), (690, 566), (706, 588), (676, 618), (626, 640)]), (26, 28, 40),
          (92, 96, 116), -30, 8, .7)
    b.over(b.limb([(668, 592, 12), (700, 622, 9), (742, 634, 6)]), (52, 54, 68))
    b.over(b.limb([(606, 594, 11), (572, 602, 8), (546, 594, 6)], [(546, 594, 2.2), (508, 574, 1.6)]), (44, 46, 58))
    b.over(b.ell(712, 566, 12, 14, 20), (184, 170, 170))
    b.over(b.poly([(686, 558), (694, 536), (714, 532), (728, 546), (738, 556), (724, 558), (700, 566)]), (20, 20, 28))
    # spray
    for cx, cy, sp in ((230, 830, 26), (520, 880, 30), (600, 876, 26), (800, 850, 24)):
        b.spatter(cx, cy, sp, 90, (224, 230, 234), 5, .8, 1.8)
    b.mul(np.exp(-(b.yy - 0) / 30) * 1.0, (200, 198, 206), .4)
    return b.finish(.05, seam=False)


def leap():
    """2: a leap in mid-air under floodlights, dark stands, white ground."""
    b = Board(seed=200)
    b.a[:] = (18, 20, 32)
    # upper light: blue glow with torn white beams from both corners
    glow = np.exp(-((b.yy - 95) / 80) ** 2) * (0.5 + 0.5 * b.ns(150, 4, 3, 1))
    b.over(glow, (38, 104, 150), .95)
    b.over(np.exp(-((b.xx - 40) / 130) ** 2 - ((b.yy - 50) / 70) ** 2), (206, 216, 224), .95)
    b.over(b.poly([(900, 0), (900, 118), (700, 150), (560, 214), (620, 120), (740, 40)], 14, False), (196, 212, 224), .85)
    b.over(b.poly([(660, 100), (900, 10), (900, 60), (700, 128)], 8, False), (232, 238, 244), .8)
    right = np.clip((b.xx - 520) / 200, 0, 1) * np.clip((b.yy - 130) / 60, 0, 1)
    b.over(right, b.field([(620, 300, (28, 70, 92)), (850, 260, (14, 48, 78)), (700, 440, (60, 104, 118))]), .9)
    cur = fnoise(1, b.W, 14 * S, 4, seed=9)[0]
    b.a *= (1 - .45 * right * cur[None, :])[..., None]                     # curtain-like vertical bands
    crowd = (np.random.default_rng(3).random((int(b.H / S / 3), int(b.W / S / 3))) ** 7 * 255).astype(np.uint8)
    crowd = np.asarray(Image.fromarray(crowd).resize((b.W, b.H), Image.BICUBIC), np.float32) / 255
    b.over(crowd * np.exp(-((b.yy - 430) / 34) ** 2), (150, 170, 190), .55)
    for x, y, rx, ry in ((208, 217, 18, 5), (668, 226, 13, 6), (782, 150, 20, 8), (585, 355, 3, 14)):
        b.over(b.ell(x, y, rx, ry, 0, 2), (226, 236, 244), .95)
    b.over(b.ell(722, 368, 90, 52, 0, 26), (150, 190, 206), .55)
    b.over(b.ell(722, 368, 70, 38, 0, 5), (240, 244, 248))
    # ground: white, stand rim curving up at both ends, far crowd line, painted box
    rim = 478 - 40 * ((b.xx - 450) / 450) ** 2
    g = np.clip((b.yy - rim) / 6, 0, 1)
    b.over(g, b.field([(100, 520, (176, 178, 192)), (500, 560, (206, 204, 214)), (820, 520, (182, 188, 200)),
                       (300, 760, (222, 222, 220)), (700, 820, (212, 212, 216))]))
    b.over(np.exp(-((b.yy - rim) / 5) ** 2), (150, 186, 196), .8)
    hor = np.exp(-((b.yy - 700) / 14) ** 2) * b.ns(22, 3)
    b.over(hor, (112, 104, 106), .9)
    for s in (-1, 1):
        x = 450 + s * 330
        b.over(b.poly([(450 + s * 470, 700), (x - s * 60, 716), (x + s * 40, 770), (450 + s * 470, 800)], 12, False),
               (116, 118, 128), .6)
        b.over(b.poly([(x - s * 40, 740), (x - s * 20, 738), (450 + s * 470, 830), (450 + s * 470, 850)], 3, False),
               (236, 236, 238), .9)
    b.over(np.exp(-((b.yy - 772) / 9) ** 2) * b.ns(60, 3), (150, 148, 152), .6)
    # the athlete, curled in the air (rim light along the back)
    BK, WH = (14, 15, 22), (214, 214, 224)
    b.over(b.poly([(498, 226), (560, 196), (640, 130), (600, 214), (650, 214), (560, 304), (540, 290)], 5, False), WH, .85)
    b.ink(b.limb([(300, 390, 15), (220, 386, 15), (150, 392, 15)]), (120, 122, 136), WH, 5, 9, .3)
    leg1 = b.limb([(500, 412, 44), (400, 396, 33), (300, 384, 22), (218, 384, 15)])
    b.ink(leg1, (90, 92, 110), WH, 4, 10, .38)
    b.over(b.limb([(236, 384, 17), (180, 384, 18)]), BK)                    # sock band
    b.ink(b.poly([(196, 372), (170, 368), (110, 384), (56, 402), (40, 424), (56, 438), (110, 430), (190, 408)]),
          (70, 72, 88), (232, 232, 238), 10, 7, .35)                        # boot
    b.over(b.limb([(52, 436, 3), (110, 428, 3), (190, 408, 3)]), (40, 40, 52))
    leg2 = b.limb([(510, 440, 42), (452, 472, 30), (380, 510, 20), (318, 548, 13)])
    b.ink(leg2, (96, 98, 114), (206, 206, 216), -28, 9, .4)
    b.over(b.limb([(470, 505, 5), (400, 528, 5), (312, 552, 5)], blur=1), BK, .8)
    b.over(b.limb([(324, 544, 15), (300, 554, 15)]), BK)
    b.ink(b.poly([(298, 572), (252, 560), (240, 520), (226, 514), (216, 560), (206, 618), (220, 616), (238, 580), (292, 580)]),
          BK, (120, 122, 134), 80, 6, .7)
    torso = b.poly([(330, 158), (392, 150), (456, 180), (506, 226), (536, 290), (544, 360), (532, 430), (486, 452),
                    (430, 438), (404, 392), (396, 330), (366, 268), (336, 214)])
    b.over(torso, BK)
    b.ink(torso, BK, (52, 56, 74), 55, 14, .72, .9)
    b.over(b.limb([(506, 222, 1), (540, 300, 3), (548, 372, 3.5), (536, 432, 2.5), (520, 470, 2)], blur=.6), (222, 232, 242), .95)
    # arm folded in front, fist, head tucked behind it
    b.over(b.ell(330, 176, 34, 42, -30), (30, 28, 36))
    b.over(b.poly([(300, 168), (322, 150), (336, 176), (330, 208), (306, 204)], 1), (150, 138, 142))
    b.over(b.limb([(430, 300, 20), (386, 250, 16), (322, 192, 12), (284, 154, 10)]), (164, 158, 168))
    b.over(b.limb([(436, 306, 8), (384, 262, 6), (314, 200, 5), (276, 168, 5)], blur=2), (52, 50, 62), .8)
    b.over(b.limb([(290, 166, 9), (268, 166, 8), (262, 150, 6), (276, 136, 6), (292, 144, 8)]), (190, 182, 190))
    b.over(b.limb([(268, 160, 1.5), (282, 146, 1.5)], [(276, 168, 1.5), (290, 152, 1.5)]), (60, 58, 70))
    b.over(b.limb([(360, 330, 5), (372, 312, 3)], [(404, 340, 4), (436, 372, 9), (456, 380, 8)]), (170, 168, 180), .8)
    b.spatter(330, 480, 60, 60, (220, 224, 232), 4, .7, 1.6)
    b.over(b.poly([(740, 660), (764, 644), (790, 650), (776, 664)], 3), (120, 120, 132), .6)
    # blue surround on the right and under the picture
    e = np.maximum(np.clip((b.xx - 872) / 4, 0, 1), np.clip((b.yy - 852) / 4, 0, 1))
    b.over(e, b.field([(890, 200, (30, 92, 136)), (890, 700, (36, 90, 130)), (300, 880, (40, 62, 84)), (700, 885, (30, 74, 108))]))
    return b.finish(.05, seam=False)


def cyclist():
    """3: road cyclist in ink on wet asphalt, white frame on a blue surround."""
    b = Board(seed=300)
    b.a[:] = (40, 82, 116)
    b.a *= (0.85 + 0.3 * b.ns(200, 3))[..., None]
    fr = b.poly([(20, 14), (892, 6), (892, 40), (846, 880), (22, 866)], 0, False)
    b.over(b.mask(lambda d: d.rectangle((20 * S, 12 * S, 852 * S, 880 * S), fill=255)), (232, 234, 240))
    inn = b.mask(lambda d: d.rectangle((46 * S, 26 * S, 826 * S, 856 * S), fill=255))
    keep = b.a.copy()
    b.paper((204, 204, 214), [(180, 240, 200, 130, (216, 214, 222), .7), (640, 160, 260, 120, (190, 194, 206), .6)])
    b.over(np.exp(-((b.xx - 60) / 60) ** 2 - ((b.yy - 60) / 60) ** 2), (120, 146, 158), .6)
    b.over(np.exp(-((b.xx - 90) / 90) ** 2 - ((b.yy - 630) / 16) ** 2), (92, 90, 108), .75)
    b.over(np.exp(-((b.xx - 70) / 60) ** 2 - ((b.yy - 680) / 24) ** 2), (120, 118, 134), .5)
    # wet road: dark smear along the bottom, blue mirror under the wheels
    road = np.clip((b.yy - 772 - 26 * b.ns(70, 3)) / 40, 0, 1)
    b.over(road * (0.55 + 0.45 * b.ns(34, 4, 5, 1)), (70, 66, 70), .8)
    b.over(np.exp(-((b.xx - 430) / 190) ** 2 - ((b.yy - 838) / 38) ** 2), (52, 88, 138), .9)
    b.over(np.exp(-((b.xx - 545) / 70) ** 2 - ((b.yy - 800) / 60) ** 2) * b.ns(30, 3, 1, 5), (206, 214, 226), .8)
    G = (42, 58, 62)

    def wheel(cx, cy, rx, ry, rot, w):
        b.over(b.ell(cx, cy, rx, ry, rot, .4, ring=w), G)
        b.over(b.ell(cx, cy, rx - w * 1.6, ry - w * 2.2, rot, .4, ring=1.6), (110, 120, 126), .9)
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        sp = []
        for k in range(18):
            t = 2 * math.pi * k / 18
            x, y = (rx - w) * math.cos(t), (ry - w) * math.sin(t)
            sp.append([(cx, cy, .9), (cx + x * c - y * s, cy + x * s + y * c, .7)])
        b.over(b.limb(*sp), (120, 128, 136), .55)
        b.over(b.ell(cx, cy, 9, 13, rot), G)
    wheel(676, 520, 52, 142, 12, 6)                               # rear wheel, half hidden
    wheel(448, 580, 78, 156, 20, 8.5)
    b.over(b.limb([(394, 742, 9), (366, 700, 10), (352, 640, 9)], blur=2), G, .8)
    # frame, fork, cranks
    b.over(b.limb([(448, 578, 6), (512, 470, 8), (538, 400, 7)], [(538, 420, 7), (556, 520, 7), (586, 604, 7), (628, 668, 6)],
                  [(538, 440, 8), (600, 470, 7), (652, 520, 6)], [(586, 604, 6), (640, 560, 6), (676, 520, 6)],
                  [(620, 470, 5), (600, 540, 5), (586, 604, 6)]), (56, 92, 96))
    b.ink(b.poly([(508, 520), (536, 486), (566, 560), (556, 606), (520, 620), (500, 580)]), G, (116, 150, 154), 70, 8, .6)
    b.over(b.ell(640, 552, 30, 40, 15, .4, ring=5), (30, 34, 40))
    b.over(b.limb([(640, 552, 7), (662, 596, 6), (690, 600, 6)], [(640, 552, 6), (616, 500, 6)]), (34, 40, 48))
    # rider: leaning into the bend; crisp legs, the upper body dissolving in the light
    b.ink(b.poly([(470, 300), (520, 262), (604, 262), (660, 300), (668, 356), (640, 404), (570, 400), (520, 380), (480, 340)], 9),
          (120, 116, 142), (194, 192, 208), 12, 12, .42, .85)
    b.over(b.limb([(500, 330, 24), (510, 380, 17), (536, 412, 11)], blur=3), (150, 150, 168), .8)
    b.over(b.ell(520, 262, 30, 24, -12, 4), (138, 136, 156), .75)
    b.over(b.limb([(498, 264, 3), (540, 250, 4), (556, 262, 3)], blur=1), (70, 70, 90), .7)
    b.ink(b.limb([(628, 380, 26), (640, 440, 21), (634, 500, 14), (652, 560, 11)]), (30, 32, 42), (170, 168, 180), 85, 9, .55)
    b.ink(b.limb([(590, 390, 24), (580, 450, 20), (592, 520, 13), (604, 570, 10)]), (62, 66, 80), (186, 184, 196), 80, 9, .42)
    b.over(b.limb([(626, 300, 3), (630, 360, 4), (622, 420, 5), (632, 470, 6), (616, 500, 5)], blur=.6), (28, 30, 40), .9)
    b.over(b.limb([(652, 562, 11), (684, 578, 10), (704, 590, 7)], [(604, 572, 9), (584, 592, 8)]), (26, 30, 38))
    b.over(b.limb([(524, 404, 6), (546, 414, 6), (560, 430, 4)]), (40, 42, 54))
    # shadow and spray on the road
    b.over(b.limb([(330, 778, 3), (430, 738, 5), (520, 716, 5), (640, 678, 4)], [(500, 752, 5), (560, 720, 6), (640, 684, 5)],
                  [(648, 690, 6), (624, 750, 9), (596, 790, 9)], blur=1), (58, 66, 76), .85)
    b.over(b.ell(412, 780, 26, 20, 0, 3), (64, 84, 92), .9)
    b.over(b.ell(434, 772, 24, 34, 10, 2), (196, 220, 226), .75)
    for cx, cy, sp in ((480, 772, 40), (610, 772, 34), (300, 800, 40)):
        b.spatter(cx, cy, sp, 110, (214, 226, 232), 5, .85, 1.7)
        b.spatter(cx, cy, sp, 50, (60, 74, 84), 5, .7, 1.7)
    b.over(1 - inn, keep)
    return b.finish(.09, seam=False)


def keeper():
    """4: plain blue strip, then a night match: the goalkeeper's gloves and the ball coming in."""
    b = Board(seed=400)
    b.a[:] = b.field([(60, 60, (52, 110, 150)), (200, 330, (28, 92, 146)), (300, 600, (30, 96, 150)), (100, 860, (40, 92, 142)),
                      (60, 560, (40, 112, 150))])
    b.a *= (0.93 + 0.12 * b.ns(180, 3))[..., None]
    dk = np.clip((b.xx - 352) / 10, 0, 1)
    b.over(dk, b.field([(420, 60, (48, 74, 84)), (420, 420, (40, 58, 76)), (600, 260, (60, 98, 118)), (840, 220, (70, 124, 160)),
                        (800, 440, (30, 38, 48)), (860, 620, (22, 34, 34)), (640, 560, (26, 34, 44)), (840, 830, (24, 34, 44))]))
    beam = b.poly([(900, 180), (900, 330), (560, 470), (420, 520), (560, 400)], 40, False)
    b.over(beam * dk, (96, 140, 166), .5)
    # stands: rows of people out of focus, a rail, touchline
    r = np.random.default_rng(8)
    crowd = r.random((90, 90))
    cr = np.asarray(Image.fromarray((crowd ** 4 * 255).astype(np.uint8)).resize((b.W, b.H), Image.BICUBIC), np.float32) / 255
    band = np.exp(-((b.yy - (520 - .14 * (b.xx - 400))) / 60) ** 2) * dk
    b.over(cr * band, (150, 134, 120), .55)
    b.over(np.exp(-((b.yy - (590 - 46 * np.clip((b.xx - 640) / 260, 0, 1) ** 2)) / 3) ** 2), (110, 150, 170), .55)
    b.over(np.exp(-((b.yy - 676) / 2.5) ** 2) * np.clip((b.xx - 640) / 60, 0, 1), (120, 130, 130), .5)
    # flare and sparkle on the blue strip
    b.over(b.ell(290, 172, 116, 15, 0, 7), (176, 208, 236), .85)
    b.over(b.ell(290, 172, 60, 11, 0, 4), (232, 242, 252), .95)
    for x, y, q in ((94, 486, 10), (90, 520, 6), (270, 466, 9), (272, 508, 8), (110, 466, 4), (30, 576, 14), (300, 540, 4), (770, 584, 10)):
        b.over(b.ell(x, y, q * 1.8, q * 1.8, 0, q * .8), (110, 176, 220), .6)
        b.over(b.ell(x, y, q * .7, q * .5, 0, 1.5), (206, 230, 244), .8)
    # the ball, with a comet tail to the left
    tail = b.limb([(500, 76, 2), (560, 78, 14), (640, 92, 40)], [(516, 152, 2), (580, 148, 16), (660, 142, 40)],
                  [(560, 112, 3), (620, 116, 30), (690, 120, 50)], blur=5)
    b.over(tail * (0.35 + 0.65 * b.ns(14, 3, 9, .6)), (208, 214, 224), .95)
    ball = b.ell(706, 122, 82, 74)
    sh = np.clip(1.08 - (((b.xx - 680) / 130) ** 2 + ((b.yy - 96) / 120) ** 2) * .75, .35, 1)
    b.over(ball, np.stack([228 * sh, 230 * sh, 240 * sh], -1))
    for P in ([(676, 112), (706, 104), (728, 124), (712, 146), (682, 142)], [(744, 116), (778, 104), (784, 136), (762, 160), (740, 146)],
              [(640, 72), (668, 62), (684, 78), (662, 92), (640, 90)], [(716, 58), (748, 66), (742, 80), (716, 74)],
              [(636, 146), (654, 150), (666, 176), (644, 170)], [(706, 180), (736, 172), (742, 184), (716, 194)]):
        b.over(b.poly(P, .6, False) * ball, (24, 24, 34))
    b.over(b.limb([(728, 124, 1.4), (742, 128, 1.4)], [(706, 104, 1.4), (716, 74, 1.4)], [(676, 112, 1.4), (662, 92, 1.4)],
                  [(682, 142, 1.4), (656, 156, 1.4)], [(712, 146, 1.4), (722, 174, 1.4)]) * ball, (70, 72, 84), .9)
    # keeper seen from behind: forearms rising from the lower corners, two gloves side by side
    BL = (24, 30, 40)
    arm1 = b.poly([(90, 900), (190, 800), (300, 726), (390, 690), (430, 760), (350, 850), (300, 900)], 1)
    b.ink(arm1, (52, 84, 112), (150, 188, 204), -36, 16, .55)
    arm2 = b.poly([(610, 720), (650, 740), (740, 820), (820, 900), (560, 900), (560, 800)], 1)
    b.ink(arm2, (44, 72, 94), (120, 162, 178), 42, 16, .55)
    b.over(b.limb([(96, 896, 3), (200, 796, 3), (300, 726, 3)], [(650, 738, 2.5), (740, 816, 3), (822, 898, 3)], blur=1), (196, 220, 230), .8)
    b.over(b.poly([(270, 860), (330, 806), (420, 820), (440, 900), (260, 900)], 3), (178, 206, 212), .9)
    palm = b.poly([(290, 720), (340, 676), (420, 640), (520, 640), (604, 670), (632, 720), (610, 790), (560, 850), (470, 840),
                   (380, 820), (320, 790)], 1)
    b.over(palm, BL)
    fingers = [[(340, 700, 17), (384, 640, 20), (424, 588, 21), (452, 566, 19)],
               [(388, 716, 17), (430, 646, 21), (474, 580, 22), (504, 558, 20)],
               [(440, 730, 17), (490, 664, 21), (536, 598, 22), (560, 574, 20)],
               [(500, 740, 17), (546, 682, 20), (584, 622, 21), (596, 600, 18)],
               [(290, 742, 14), (322, 706, 16), (356, 672, 16)]]
    for i, p in enumerate(fingers):
        m = b.limb(p)
        b.over(b.limb([(x, y, q + 4) for x, y, q in p]), BL)
        b.ink(m, (52, 66, 80), (208, 220, 224), 28, 26, .34, soft=.07)
        n = curve(p, 9)
        for j in range(3, len(n) - 2, 5):                      # rubber ribs across the fingers
            x, y, q = n[j]
            dx, dy = n[j + 1][:2] - n[j - 1][:2]
            L = math.hypot(dx, dy)
            nx, ny = -dy / L * q * .92, dx / L * q * .92
            b.over(b.limb([(x - nx, y - ny, 3.2), (x + dx / L * 5, y + dy / L * 5, 4), (x + nx, y + ny, 3.2)]), BL, .9)
    for p in ([(610, 700, 14), (632, 730, 14), (616, 790, 13)], [(566, 700, 13), (584, 760, 13), (570, 820, 12)],
              [(520, 712, 12), (530, 770, 12), (520, 826, 11)], [(330, 756, 13), (380, 770, 14), (440, 800, 13)]):
        b.ink(b.limb(p), (90, 116, 128), (190, 212, 216), 60, 14, .35)
    b.over(b.poly([(410, 782), (500, 760), (570, 780), (600, 830), (560, 900), (440, 900)], 3), (156, 190, 196), .8)
    b.over(b.limb([(430, 800, 4), (500, 786, 5), (586, 806, 4)], [(436, 830, 3), (510, 818, 4), (584, 836, 3)]), BL, .75)
    b.ink(b.limb([(452, 560, 9), (504, 546, 11), (560, 560, 9), (596, 588, 6)], blur=1), (120, 134, 144), (226, 234, 238), 10, 8, .3, .8)
    return b.finish(.06, seam=False)


def volley():
    """5: volleyball spike, ink and pastel wash, city skyline below."""
    b = Board(seed=500)
    b.paper((212, 211, 220), [(720, 480, 260, 260, (186, 210, 212), .85), (110, 830, 190, 110, (214, 156, 180), .85),
                              (420, 440, 150, 130, (208, 196, 216), .6), (60, 80, 160, 120, (184, 200, 204), .7), (860, 90, 130, 100, (184, 200, 206), .7)])
    for p in ([(20, 120, 3), (110, 74, 5), (210, 14, 3)], [(700, 210, 3), (800, 150, 5), (900, 90, 3)], [(560, 590, 2), (700, 584, 3), (850, 584, 2)]):
        b.over(b.limb(p, blur=5), (140, 158, 166), .5)
    # skyline: layered washes with towers
    r = np.random.default_rng(12)
    for y0, col, op, x0, hh in ((800, (120, 130, 176), .75, 470, 60), (838, (70, 92, 142), .95, 240, 50)):
        pts, x = [(x0 - 60, 905), (x0 - 20, 880), (x0, y0 + 26)], x0
        while x < 900:
            w = r.uniform(20, 48)
            h = y0 - r.uniform(0, hh) * min(1, (x - x0) / 200 + .2)
            pts += [(x, h), (x + w, h)]
            x += w
        b.water(b.poly(pts + [(905, 905)], 1.0, False), col, op, .4, .5)
    b.water(b.poly([(640, 800), (770, 786), (808, 752), (826, 800), (846, 830), (860, 780), (905, 762), (905, 905), (640, 905)], 1, False),
            (58, 84, 124), .9, .3, .4)
    win = (np.random.default_rng(5).random((90, 90)) > .82).astype(np.uint8) * 255
    win = np.asarray(Image.fromarray(win).resize((b.W, b.H), Image.NEAREST), np.float32) / 255
    b.over(win * np.clip((b.yy - 826) / 20, 0, 1) * np.clip((b.xx - 330) / 60, 0, 1), (150, 176, 208), .25)
    # ball
    b.ink(b.ell(648, 116, 47, 34, 12), (44, 48, 62), (188, 190, 200), 20, 12, .5)
    b.over(b.limb([(604, 112, 2), (640, 100, 3), (690, 118, 2)], [(620, 138, 2), (646, 116, 3), (662, 88, 2)], [(650, 148, 2), (660, 124, 2), (692, 126, 2)]),
           (30, 32, 44), .9)
    D = (44, 46, 58)
    # left arm: hand up, elbow far out; right arm swung back
    armL = b.limb([(372, 356, 25), (300, 350, 20), (220, 340, 16), (150, 322, 14), (122, 304, 12), (150, 288, 12), (188, 250, 11), (214, 214, 8), (230, 200, 8)])
    b.ink(armL, D, (150, 152, 160), -30, 9, .62)
    b.over(b.limb([(228, 204, 8), (222, 180, 4), (218, 162, 2.6)], [(232, 200, 7), (240, 176, 4), (244, 156, 2.6)], [(238, 200, 6), (258, 182, 4), (272, 170, 2.6)],
                  [(236, 206, 6), (264, 200, 4), (282, 188, 2.6)], [(224, 210, 6), (206, 194, 3.6), (196, 184, 2.4)]), D)
    armR = b.limb([(420, 352, 30), (500, 340, 24), (570, 330, 17), (640, 320, 15), (712, 306, 11), (780, 280, 9), (836, 254, 7), (866, 240, 6)])
    b.over(armR, b.field([(420, 350, (92, 160, 180)), (500, 335, (108, 180, 188)), (580, 325, (56, 116, 134)), (700, 310, (40, 58, 74)), (840, 250, (52, 60, 72))]))
    b.ink(armR, (40, 56, 72), (120, 176, 186), -8, 8, .5, .5)
    b.over(b.limb([(862, 242, 5), (884, 226, 2.6)], [(864, 240, 5), (894, 234, 2.4)], [(862, 244, 5), (890, 246, 2.4)], [(856, 240, 4), (866, 222, 2.2)]), (52, 60, 72))
    # torso, shorts, legs folded back
    b.ink(b.poly([(360, 330), (440, 320), (540, 340), (560, 390), (566, 450), (572, 500), (500, 520), (430, 508), (400, 470), (380, 410), (352, 372)]),
          (112, 116, 152), (214, 206, 224), 66, 13, .34)
    b.over(b.limb([(372, 372, 3), (440, 392, 5), (530, 384, 3)], [(400, 440, 3), (460, 460, 5), (556, 452, 4)], [(430, 402, 2), (446, 460, 3), (440, 506, 3)], blur=1.5),
           (110, 104, 146), .7)
    b.water(b.poly([(400, 330), (470, 322), (540, 336), (520, 366), (430, 372)], 5), (96, 168, 186), .7)
    legF = b.limb([(440, 500, 46), (400, 570, 42), (380, 640, 34), (372, 690, 26), (310, 700, 21), (240, 684, 17), (170, 676, 14), (120, 664, 12)])
    b.ink(legF, (56, 72, 122), (196, 204, 224), 70, 12, .48)
    b.water(b.limb([(330, 690, 21), (240, 676, 17), (160, 664, 14), (110, 660, 10)], blur=3), (92, 170, 176), .65)
    legB = b.limb([(520, 510, 50), (520, 590, 48), (500, 660, 38), (478, 712, 28), (400, 716, 18), (320, 728, 15), (250, 752, 12), (196, 768, 10)])
    b.ink(legB, (24, 40, 78), (136, 156, 196), 76, 13, .62)
    b.over(b.poly([(470, 540), (500, 520), (560, 540), (570, 620), (530, 700), (478, 720), (452, 660)], 10), (28, 58, 104), .6)
    b.ink(b.poly([(436, 500), (500, 508), (480, 580), (440, 620), (420, 560)], 4), (90, 130, 150), (216, 226, 232), 80, 11, .4)
    b.over(b.limb([(126, 654, 12), (92, 646, 10), (84, 660, 7)], [(204, 764, 10), (178, 776, 8), (164, 768, 5)]), (46, 74, 92))
    b.over(b.limb([(540, 700, 2), (580, 668, 3), (624, 632, 1.5)], [(250, 760, 2), (300, 752, 3), (380, 738, 2)], [(232, 690, 2), (300, 716, 4), (400, 712, 3)], blur=.6), D, .85)
    # head: hair knot, face turned to the ball
    b.over(b.ell(348, 298, 34, 38, -10), (128, 140, 178))
    b.ink(b.poly([(298, 310), (296, 280), (322, 256), (366, 252), (400, 264), (428, 276), (404, 286), (392, 306), (372, 288), (336, 290), (318, 318)]),
          (40, 42, 80), (96, 92, 146), 10, 6, .75)
    b.over(b.limb([(326, 318, 3), (350, 330, 4), (374, 322, 3)], blur=1.5), (60, 70, 110), .7)
    # wash blots
    b.water(b.poly([(84, 576), (120, 556), (168, 574), (176, 610), (130, 634), (86, 622)], 8), (112, 184, 178), .8)
    b.water(b.poly([(590, 320), (660, 300), (700, 320), (640, 350)], 9), (150, 200, 200), .5)
    b.over(b.ell(624, 474, 9, 17, 5, 1.5), (74, 96, 100), .8)
    for c in ((130, 600, (90, 170, 170)), (300, 770, (60, 80, 130)), (600, 430, (120, 170, 176)), (430, 560, (60, 80, 130)), (220, 460, (150, 150, 170))):
        b.spatter(c[0], c[1], 55, 70, c[2], 6, .7)
    return b.finish(.06)


def runner():
    """6: sprinter melting into a blue swirl, thin dark frame."""
    b = Board(seed=600)
    b.paper((216, 213, 220), [(700, 250, 200, 90, (222, 206, 212), .8), (860, 640, 90, 90, (170, 206, 214), .8), (100, 420, 160, 300, (206, 214, 220), .5)])
    D = (38, 40, 54)
    # sweeping back arm / scarf: from the shoulder out right and curling back in
    sw = b.limb([(420, 180, 52), (520, 162, 46), (640, 158, 36), (740, 178, 28), (820, 236, 24), (868, 312, 20), (872, 390, 10)])
    b.over(sw, b.field([(440, 170, (26, 78, 142)), (580, 150, (28, 86, 150)), (680, 166, (52, 116, 172)), (770, 190, (136, 178, 206)), (860, 300, (112, 172, 196))]), .96)
    b.water(sw, b.field([(440, 170, (26, 78, 142)), (600, 150, (30, 90, 152)), (760, 190, (140, 184, 210)), (860, 300, (110, 172, 196))]), .6, .4, .5)
    b.water(b.limb([(500, 330, 40), (560, 280, 30), (660, 290, 22), (760, 322, 16), (870, 326, 8)], blur=2), (120, 184, 214), .85, .3, .5)
    b.over(b.limb([(560, 262, 3), (680, 262, 4), (800, 300, 3)], [(600, 330, 3), (720, 336, 5), (850, 340, 3)], blur=2), (86, 156, 190), .7)
    # torso, belly wash running into the swirl at the hip
    body = b.poly([(396, 150), (470, 140), (540, 170), (560, 230), (536, 300), (560, 380), (540, 420), (490, 400), (470, 340), (420, 340),
                   (372, 330), (376, 250), (394, 200)])
    b.over(body, b.field([(420, 200, (22, 74, 140)), (400, 310, (28, 70, 130)), (500, 200, (24, 82, 146)), (520, 300, (120, 184, 222)), (530, 390, (130, 200, 220))], 3))
    # head in profile (facing left), hair strands behind
    head = b.poly([(338, 62), (380, 44), (428, 46), (458, 72), (462, 110), (446, 148), (420, 176), (388, 178), (360, 166), (334, 158), (328, 142),
                   (318, 134), (322, 122), (308, 114), (322, 94), (326, 78)])
    b.over(head, b.field([(350, 70, (62, 130, 158)), (330, 140, (60, 118, 164)), (430, 110, (28, 82, 144)), (400, 170, (26, 76, 140))]))
    b.over(b.limb([(440, 66, 7), (466, 52, 4), (482, 38, 1.5)], [(452, 88, 6), (492, 78, 4), (540, 68, 2.6), (584, 60, 1.5)], [(456, 104, 4), (500, 98, 2.4), (536, 82, 1)],
                  [(486, 76, 2), (560, 72, 5), (580, 64, 2)]), (44, 62, 92), .9)
    # front arm: elbow low, open hand
    arm = b.limb([(430, 230, 40), (428, 300, 34), (408, 338, 24), (340, 312, 21), (280, 278, 16), (240, 248, 13), (214, 230, 13)])
    b.over(arm, b.field([(430, 240, (24, 70, 134)), (410, 340, (40, 62, 100)), (300, 290, (54, 56, 74)), (220, 232, (50, 48, 60))]))
    b.ink(arm * np.clip((400 - b.xx) / 60, 0, 1), D, (116, 116, 134), 32, 8, .62, .85)
    b.over(b.limb([(226, 236, 12), (190, 220, 6), (150, 210, 4), (122, 208, 2.6)], [(222, 228, 10), (180, 204, 5), (134, 190, 2.8)], [(228, 224, 9), (200, 200, 4.6), (168, 192, 2.6)],
                  [(236, 228, 9), (256, 212, 5), (276, 198, 2.8)], [(220, 238, 10), (184, 230, 5), (152, 226, 2.6)]), D)
    b.over(b.limb([(196, 214, 1.4), (226, 226, 1.6)], [(204, 206, 1.2), (232, 222, 1.4)]), (170, 166, 178), .8)
    # hip swirl, thigh, shin
    hip = b.poly([(486, 400), (560, 352), (640, 350), (696, 384), (708, 430), (680, 470), (610, 486), (520, 480), (440, 470), (400, 440), (430, 412)])
    b.over(hip, b.field([(440, 430, (30, 44, 80)), (560, 450, (18, 62, 116)), (600, 390, (104, 186, 202)), (680, 410, (24, 86, 140)), (520, 400, (130, 200, 216)), (640, 470, (20, 40, 80))], 3))
    b.ink(hip, (18, 34, 70), (70, 150, 190), 14, 11, .5, .4)
    b.over(b.limb([(566, 420, 5), (560, 370, 6), (600, 340, 7), (650, 356, 6)], [(590, 410, 4), (596, 376, 4), (630, 376, 4)], blur=1.4), (176, 222, 226), .8)
    b.over(b.limb([(572, 356, 7), (596, 330, 6), (604, 348, 3)]), (56, 74, 92), .9)
    thigh = b.poly([(486, 404), (410, 410), (340, 440), (284, 468), (264, 492), (276, 512), (330, 520), (420, 508), (520, 500), (600, 486), (560, 430)])
    b.ink(thigh, (34, 36, 54), (190, 190, 206), -14, 11, .60)
    shin = b.limb([(286, 496, 22), (330, 536, 26), (390, 574, 22), (440, 598, 13), (470, 612, 10)])
    b.ink(shin, (50, 50, 68), (206, 204, 216), 32, 10, .46)
    b.over(b.limb([(272, 506, 3), (330, 556, 4), (400, 592, 4), (450, 616, 6)], [(300, 470, 2), (380, 432, 3), (460, 412, 2)], blur=.5), D, .9)
    b.over(b.poly([(440, 604), (470, 598), (510, 608), (512, 622), (470, 634), (436, 628)]), D)
    b.over(b.limb([(560, 500, 2), (620, 536, 5), (700, 500, 2)], [(540, 490, 2), (600, 520, 4), (650, 490, 2)], blur=2), (150, 156, 184), .8)
    for c in ((840, 660, (70, 160, 184), 26), (580, 680, (90, 120, 140), 20), (240, 770, (80, 96, 116), 12), (560, 560, (100, 110, 140), 60), (720, 420, (70, 140, 180), 50)):
        b.spatter(c[0], c[1], c[3], 60, c[2], 7, .75, 1.5)
    b.water(b.poly([(830, 640), (870, 620), (905, 640), (905, 700), (850, 700)], 10), (110, 190, 206), .85)
    for p in ([(520, 575, 1), (680, 580, 3), (860, 560, 1)], [(760, 735, 1), (830, 732, 3), (905, 736, 2)]):
        b.over(b.limb(p, blur=2), (120, 130, 150), .6)
    f = np.minimum.reduce([b.xx - 10, 886 - b.xx, b.yy - 8, 890 - b.yy])
    b.over(np.clip(1 - np.abs(f - 5) / 5, 0, 1), (54, 78, 100), .95)
    b.over((f < 0).astype(np.float32), (196, 204, 212), .8)
    return b.finish(.06)


def hoop_net(b, cx, cy, rx, ry, col, back=True):
    """Sketched basketball rim, net and bracket (panel 7)."""
    b.over(b.ell(cx, cy, rx, ry, -4, .3, ring=4.2), col)
    n, lines = 12, []
    for k in range(n):
        for s in (-1, 1):
            pts = []
            for j in range(5):
                t = 2 * math.pi * (k + s * j * .5) / n
                q = 1 - .13 * j
                pts.append((cx + 6 * j + rx * q * math.cos(t), cy + ry * q * math.sin(t) + 23 * j, 1.5))
            lines.append(pts)
    b.over(b.limb(*lines), (92, 108, 128), .8)


def shooter():
    """7: blue basketball player driving to the hoop, wave with 生命在于运动."""
    b = Board(seed=700)
    b.paper((212, 210, 220), [(20, 300, 60, 420, (150, 190, 204), .8), (720, 420, 130, 220, (170, 172, 190), .75), (740, 610, 150, 40, (150, 158, 176), .8),
                              (640, 230, 130, 70, (196, 188, 212), .7), (440, 260, 80, 60, (172, 172, 206), .7)])
    # grey ghost of a second player at the right
    g = b.limb([(712, 330, 24), (716, 420, 48), (730, 500, 44), (700, 590, 24), (660, 640, 14)], [(740, 520, 30), (790, 590, 20), (840, 630, 12)],
               [(716, 390, 22), (660, 340, 14), (640, 280, 9)], blur=13)
    b.over(g, (150, 150, 172), .55)
    hoop_net(b, 632, 98, 106, 42, (48, 60, 80))
    b.over(b.limb([(620, 222, 4), (680, 200, 5), (760, 172, 5), (800, 158, 5), (868, 182, 6)], [(730, 134, 4), (800, 160, 5), (866, 138, 6)], [(738, 104, 3), (752, 150, 5)]),
           (60, 78, 100), .95)
    T = lambda q: b.field([(300, 250, (88, 156, 168)), (270, 350, (40, 78, 104)), (350, 400, (96, 134, 174)), (340, 450, (40, 100, 156)), (260, 530, (30, 92, 156)),
                           (120, 640, (44, 62, 122)), (60, 680, (40, 52, 84)), (420, 520, (96, 150, 200))], 3)
    fig = T(0)
    # motion wash to the right
    for p, o in (([(330, 300, 20), (400, 290, 22), (470, 280, 10)], .55), ([(350, 500, 34), (420, 510, 26), (500, 520, 8)], .6), ([(350, 400, 34), (420, 420, 26), (480, 410, 8)], .5)):
        b.over(b.limb(p, blur=12) * (0.5 + 0.5 * b.ns(14, 3, 8, .6)), (110, 156, 200), o)
    legB = b.limb([(350, 480, 32), (300, 520, 30), (230, 562, 23), (170, 612, 17), (110, 660, 12), (76, 676, 10)])
    legF = b.limb([(360, 486, 30), (400, 540, 25), (376, 580, 17), (352, 600, 12)], blur=4)
    torso = b.poly([(300, 300), (352, 288), (398, 320), (410, 400), (400, 480), (350, 510), (308, 480), (322, 420), (320, 360)], 1)
    b.over(legF, (92, 124, 172), .8)
    b.water(torso, fig, .95, .35, .45)
    b.water(legB, fig, .97, .35, .25)
    b.ink(legB, (30, 56, 118), (60, 128, 190), -38, 9, .5, .45)
    b.over(b.limb([(80, 672, 11), (52, 684, 9), (38, 686, 6)]), (40, 50, 80))
    # arms: both hands on the ball held low on the left
    b.over(b.limb([(304, 262, 17), (326, 296, 21)]), fig)
    b.over(b.ell(300, 236, 34, 38, 8), fig)
    b.over(b.poly([(262, 236), (274, 204), (310, 194), (342, 212), (346, 244), (326, 232), (290, 226)]), (70, 122, 142))
    b.over(b.limb([(348, 306, 22), (300, 312, 17), (268, 336, 13)], [(384, 330, 20), (346, 366, 15), (290, 362, 12)]), fig)
    b.ink(b.ell(256, 354, 27, 25), (30, 52, 76), (76, 122, 146), 20, 9, .6)
    b.over(b.limb([(232, 350, 1.4), (256, 344, 1.6), (282, 350, 1.4)], [(252, 330, 1.4), (258, 354, 1.6), (252, 378, 1.4)]), (150, 186, 200), .8)
    b.over(b.limb([(310, 404, 2), (356, 430, 3), (404, 410, 2)], [(326, 470, 2), (366, 486, 3), (400, 470, 2)], blur=1), (226, 238, 246), .75)
    for c in ((330, 560, (90, 150, 200), 60), (170, 580, (60, 110, 170), 40), (450, 400, (130, 160, 200), 60)):
        b.spatter(c[0], c[1], c[3], 70, c[2], 6, .7)
    # the wave
    xs = np.linspace(-5, 905, 90)
    w1 = [(x, 690 + 70 * ((x / 900) ** 1.0) + 26 * math.sin(x / 150)) for x in xs]
    b.water(b.poly(w1 + [(905, 905), (-5, 905)], 1.5, False), (96, 172, 186), .8, .2, .6)
    b.over(b.poly([(480, 800), (560, 700), (650, 690), (740, 760), (790, 830), (600, 830)], 12), (158, 188, 192), .8)
    w2 = [(x, 712 + 96 * max(x, 0) ** .8 / 900 ** .8 + 12 * math.sin(x / 110 + 1)) for x in xs]
    b.over(b.poly(w2 + [(905, 905), (-5, 905)], 2, False), b.field([(40, 760, (26, 104, 160)), (300, 830, (20, 92, 152)), (600, 860, (34, 112, 166)), (860, 860, (62, 128, 176))]), .96)
    b.over(b.limb([(0, 716, 3), (240, 762, 4), (520, 780, 3), (900, 816, 2)], blur=2), (210, 234, 240), .7)
    b.slogan('生命在于运动', 186, 770, 90, (246, 248, 250), .22, .98, (14, 60, 108))
    return b.finish(.06)


def ring():
    """8: blue header with the slogan, a leaping player in an ink ring."""
    b = Board(seed=800)
    b.paper((212, 213, 219), [(200, 420, 130, 150, (190, 212, 214), .7), (640, 330, 200, 150, (200, 198, 216), .6), (820, 760, 160, 120, (200, 206, 214), .6)])
    b.over(b.ell(430, 468, 338, 236, 6, .6, ring=5), (62, 78, 92), .92)
    b.over(b.ell(436, 474, 346, 246, 3, 1, ring=2), (110, 124, 140), .6)
    fig = b.field([(220, 300, (70, 136, 148)), (240, 400, (120, 176, 184)), (290, 440, (84, 150, 176)), (310, 540, (32, 122, 146)), (230, 540, (24, 116, 134)),
                   (330, 620, (28, 96, 146)), (200, 690, (22, 82, 92)), (110, 640, (26, 90, 98))], 3)
    b.over(b.limb([(228, 318, 17), (250, 352, 22)]), fig)
    b.over(b.ell(222, 298, 40, 33, 10), fig)
    b.over(b.poly([(180, 300), (190, 268), (232, 258), (266, 278), (268, 306), (240, 292), (206, 290)]), (44, 98, 112))
    torso = b.poly([(210, 338), (262, 328), (316, 380), (352, 450), (360, 540), (334, 580), (270, 566), (244, 500), (224, 420)], 1)
    b.water(torso, fig, .95, .35, .45)
    leg1 = b.limb([(316, 540, 38), (240, 550, 31), (170, 590, 21), (130, 624, 15), (90, 646, 10)])
    leg2 = b.limb([(320, 560, 40), (326, 620, 32), (280, 662, 22), (224, 690, 15), (190, 720, 12), (178, 734, 9)])
    b.water(leg2, fig, .96, .3, .3)
    b.water(leg1, fig, .96, .3, .3)
    b.ink(leg1, (16, 84, 98), (60, 160, 170), -25, 9, .5, .4)
    b.over(b.limb([(140, 624, 14), (100, 650, 11), (70, 650, 8)], [(224, 694, 13), (196, 724, 13), (176, 738, 9)]), (18, 62, 72))
    b.over(b.limb([(252, 350, 18), (236, 410, 14), (228, 470, 10)]), (96, 158, 170), .95)
    b.water(b.limb([(300, 372, 20), (360, 340, 15), (420, 296, 11), (452, 262, 8)], blur=1), (96, 164, 184), .9)
    b.over(b.limb([(450, 266, 7), (470, 246, 3)], [(452, 264, 7), (478, 262, 3)], [(448, 262, 6), (456, 240, 3)]), (60, 120, 140))
    b.water(b.limb([(340, 440, 30), (400, 470, 26), (460, 470, 8)], blur=12), (130, 160, 206), .6)
    b.over(b.ell(498, 236, 30, 29), (58, 104, 140))
    b.over(b.limb([(470, 232, 1.5), (498, 228, 1.8), (526, 238, 1.5)], [(494, 208, 1.5), (502, 236, 1.8), (496, 264, 1.5)], [(478, 214, 1.4), (488, 236, 1.6), (478, 256, 1.4)]), (190, 214, 226), .9)
    # blot on the ring, white sparks under the leap
    b.water(b.poly([(536, 600), (560, 586), (584, 566), (620, 574), (650, 560), (662, 596), (648, 616), (664, 650), (626, 644), (606, 668), (584, 648), (552, 656)], 1.5), (40, 88, 150), .95, .4, .3)
    b.spatter(600, 620, 44, 90, (40, 88, 150), 8, .85)
    b.spatter(230, 620, 34, 60, (226, 220, 232), 7, .8)
    b.spatter(300, 600, 80, 80, (60, 140, 160), 6, .6)
    # header
    hd = np.clip((126 - b.yy) / 2, 0, 1)
    b.over(hd, b.field([(60, 60, (26, 92, 142)), (500, 40, (34, 112, 160)), (860, 80, (24, 84, 136))]))
    b.over(np.clip(1 - np.abs(b.yy - 134) / 5, 0, 1), (232, 238, 244), .9)
    b.slogan('生命在于运动', 120, 10, 84, (240, 244, 248), .2, 1.06, (12, 56, 100))
    return b.finish(.06)


def dancer():
    """9 (GUESS: mostly hidden in the photo): blue-purple ink figure, one arm thrown up, legs apart."""
    b = Board(seed=900)
    b.paper((213, 210, 221), [(420, 420, 260, 220, (202, 194, 220), .7), (800, 160, 160, 130, (190, 206, 216), .7), (140, 800, 220, 90, (190, 200, 216), .7)])
    fig = b.field([(470, 260, (110, 122, 176)), (560, 160, (96, 164, 196)), (430, 420, (92, 92, 160)), (300, 600, (52, 60, 128)), (600, 640, (50, 74, 140)), (450, 520, (60, 66, 136))], 3)
    arm = b.limb([(470, 330, 26), (540, 256, 21), (590, 176, 14), (640, 104, 9)])
    b.water(arm, fig, .95)
    b.over(b.limb([(638, 108, 8), (646, 80, 3)], [(640, 104, 7), (664, 82, 3)], [(642, 106, 7), (672, 98, 3)], [(636, 108, 6), (630, 84, 2.6)]), (84, 140, 176))
    arm2 = b.limb([(400, 346, 24), (330, 386, 19), (262, 372, 13), (206, 340, 8)])
    b.water(arm2, fig, .95)
    b.over(b.limb([(210, 342, 7), (186, 326, 3)], [(208, 342, 7), (178, 344, 3)], [(212, 342, 6), (196, 316, 3)]), (76, 80, 146))
    b.over(b.ell(420, 262, 33, 40, 12), fig)
    b.ink(b.poly([(388, 262), (392, 226), (430, 212), (464, 230), (470, 262), (510, 280), (470, 288), (446, 262), (416, 246)]), (40, 38, 92), (96, 92, 160), 20, 7, .7)
    torso = b.poly([(384, 322), (440, 304), (492, 326), (500, 390), (486, 450), (500, 520), (440, 540), (390, 520), (404, 450), (380, 390)])
    b.water(torso, fig, .96, .35, .4)
    b.ink(torso, (60, 58, 128), (150, 150, 204), 70, 12, .45, .5)
    l1 = b.limb([(420, 510, 42), (350, 570, 34), (290, 620, 22), (220, 640, 16), (150, 676, 11)])
    l2 = b.limb([(470, 510, 42), (560, 570, 33), (620, 640, 22), (690, 690, 16), (740, 750, 11)])
    b.ink(l2, (36, 48, 108), (128, 150, 200), 40, 11, .58)
    b.ink(l1, (40, 42, 104), (140, 142, 196), -30, 11, .56)
    b.over(b.limb([(156, 672, 11), (118, 690, 9), (96, 684, 5)], [(736, 744, 11), (760, 776, 10), (786, 780, 6)]), (36, 40, 84))
    for c in ((300, 640, (60, 66, 140), 70), (620, 300, (110, 170, 200), 70), (560, 620, (60, 80, 150), 70), (420, 420, (120, 110, 180), 90)):
        b.spatter(c[0], c[1], c[3], 90, c[2], 8, .75)
    b.water(b.poly([(560, 380), (640, 340), (700, 380), (660, 440), (590, 430)], 16), (150, 190, 214), .6)
    b.over(b.limb([(120, 726, 2), (420, 742, 4), (800, 800, 2)], blur=3), (130, 140, 176), .6)
    return b.finish(.06)


def atlas():
    im = Image.new('RGB', (CELL * 3, CELL * 3))
    for i, f in enumerate((horse, leap, cyclist, keeper, volley, runner, shooter, ring, dancer)):
        im.paste(f(), ((i % 3) * CELL, (i // 3) * CELL))
        print('[boards]', f.__name__, flush=True)
    im.save(os.path.join(OUT, 'court_boards.png'))


def chainlink():
    """One tile of woven wire (4 x 4 diamonds): each wire zigzags and hooks round its neighbour, lit from
    above; alpha = coverage, so the mip maps fade to the right see-through tone in the distance."""
    n, k, cells = 512, 4, 4
    N = n * k
    p = N / cells                                              # diamond pitch
    y, x = np.mgrid[0:N, 0:N].astype(np.float32)
    r = 0.030 * p                                              # wire radius: 3.6 mm wire on 60 mm mesh
    # zigzag wires along y: x = pitch * i +- triangle wave of half a pitch (rounded knees at the hooks)
    t = (y / p) % 1.0
    tri = np.abs(t - .5) * 2                                   # 1 at the knees, 0 half way
    tri = 0.5 + (tri - .5) * .97
    cov, lum = np.zeros((N, N), np.float32), np.zeros((N, N), np.float32)
    for s, top in ((1, 0), (-1, 1)):
        c = (tri if s > 0 else 1 - tri) * p / 2 + (0 if s > 0 else p / 2)
        d = (x - c + p / 2) % p - p / 2
        dist = d * math.cos(math.atan(1.0))                    # 45 degree wires
        m = np.clip((r - np.abs(dist)) / k * 1.2 + .5, 0, 1)
        shade = np.sqrt(np.clip(1 - (dist / r) ** 2, 0, 1)) * (1 - .35 * dist / r)
        cov, lum = np.maximum(cov, m), np.where(m > .02, .45 + .55 * shade * (1 if top else .86), lum)
    a = np.asarray(Image.fromarray((cov * 255).astype(np.uint8)).resize((n, n), Image.BOX))
    base = np.array((24, 40, 31), np.float32)                  # dark green plastic-coated wire (owner photo)
    wsum = np.asarray(Image.fromarray(lum * cov).resize((n, n), Image.BOX))
    csum = np.asarray(Image.fromarray(cov).resize((n, n), Image.BOX))
    L = np.where(csum > .01, wsum / np.maximum(csum, .01), .7)
    rgb = np.clip(base * L[..., None] * 1.15, 0, 255).astype(np.uint8)
    Image.fromarray(np.dstack([rgb, a])).save(os.path.join(OUT, 'chainlink.png'))
    print(f'[boards] chainlink: mean cover {a.mean() / 255:.3f}')


if __name__ == '__main__':
    chainlink()
    atlas()
