"""Textures of the canteen interior (blender/campus/canteen_in.py) -> blender/campus/tex/cin_*.png + cin_uv.json.

  python blender/tools/make_canteen_tex.py            (deterministic)

Sources: refs/canteen_in/* (owner photos, the 2018 餐饮中心一楼 video). Words are written only where they can be read
in a photo. Not legible, so left out: the slogans on the stair risers (plain red here), the small print on the
posters (thin pale strokes), the price sheets (orange with pale strokes), two of the metal plaques, one line of the
drinks board. GUESS: 'MACCHIATO' / 'CREAM' (the photo cuts the words off after MACC / CREA).
"""
import json
import math
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
TEX = os.path.join(ROOT, 'blender', 'campus', 'tex')
REF = os.path.join(ROOT, 'refs', 'canteen_in')
F = r'C:\Windows\Fonts'
HEI, YA, KAI, XING, INK, PRINT = (os.path.join(F, n) for n in
                                  ('simhei.ttf', 'msyhbd.ttc', 'simkai.ttf', 'STXINGKA.TTF', 'Inkfree.ttf', 'segoeprb.ttf'))
rng = np.random.default_rng(6)
R = random.Random(6)
UV = {}


def font(p, s):
    return ImageFont.truetype(p, int(s))


def save(im, name):
    im.save(os.path.join(TEX, f'{name}.png'), optimize=True)
    print(name, im.size)


def noise(h, w, cells, seed=0):
    """Smooth tiling noise, about -1..1."""
    r = np.random.default_rng(seed)
    g = r.standard_normal((cells, cells))
    g = np.pad(g, 2, mode='wrap')
    im = Image.fromarray(g.astype(np.float32)).resize((w * (cells + 4) // cells, h * (cells + 4) // cells), Image.BICUBIC)
    oy, ox = 2 * h // cells, 2 * w // cells
    return np.asarray(im)[oy:oy + h, ox:ox + w] / 1.6


def arr(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def center(d, xy, t, f, fill, **k):
    d.text(xy, t, font=f, fill=fill, anchor='mm', **k)


# ------------------------------------------------------------------ tiling surfaces
def floor():
    """Glossy beige 800 mm tiles, thin darker joints (wx_hall_bar_east, f1_checkout): 2 x 2 tiles = 1.6 m."""
    n = 1024
    a = np.zeros((n, n, 3), np.float32)
    base = np.array([203, 190, 168], np.float32)
    for i in range(2):
        for j in range(2):
            t = base * (1 + 0.018 * R.uniform(-1, 1))
            a[i * 512:(i + 1) * 512, j * 512:(j + 1) * 512] = t
    v = noise(n, n, 5, 1) * 2.4 + noise(n, n, 23, 2) * 1.6 + rng.standard_normal((n, n)) * 1.3
    a += v[..., None]
    for k in (0, 512):
        for s in range(-2, 3):
            f = 0.70 if abs(s) < 2 else 0.90
            a[(k + s) % n, :] *= f
            a[:, (k + s) % n] *= f
    save(arr(a), 'cin_floor')


def planks():
    """The wood wall: horizontal boards of three browns with staggered ends (f1_eating_wall_sign): 2.4 m."""
    n, rows = 1024, 16
    a = np.zeros((n, n, 3), np.float32)
    h = n // rows
    cols = [(176, 128, 80), (160, 112, 68), (190, 143, 94), (146, 100, 60), (170, 124, 82)]
    for r in range(rows):
        cuts = sorted(R.sample(range(60, n - 60), 2))
        for x0, x1 in zip([0] + cuts, cuts + [n]):
            c = np.array(R.choice(cols), np.float32) * R.uniform(0.94, 1.06)
            y = np.arange(h)[:, None]
            x = np.arange(x1 - x0)[None, :]
            ph = R.uniform(0, 50)
            g = np.sin(y * 0.7 + 1.6 * np.sin(x * 0.012 + ph) + ph) * 4 + np.sin(y * 2.1 + ph * 3 + x * 0.004) * 3
            a[r * h:(r + 1) * h, x0:x1] = c + g[..., None]
            a[r * h:(r + 1) * h, x0:x0 + 2] *= 0.6
        a[r * h:r * h + 2] *= 0.5
    save(arr(a + rng.standard_normal((n, n, 1)) * 2.5), 'cin_planks')


def terrazzo():
    """The bar's grey speckled stone top (f1_coffee_stairs): 0.8 m."""
    n = 768
    im = Image.new('RGB', (n, n), (121, 121, 122))
    d = ImageDraw.Draw(im)
    for _ in range(5200):
        x, y, r = R.randrange(n), R.randrange(n), R.choice((1, 1, 1, 2, 2, 3))
        g = R.choice((70, 88, 100, 150, 168, 190))
        d.ellipse((x - r, y - r * R.uniform(.6, 1.2), x + r, y + r), fill=(g, g, g + 1))
    save(im.filter(ImageFilter.GaussianBlur(0.6)), 'cin_terrazzo')


def chevron():
    """Bar front: grey-beige boards in a chevron, pale veins (f1_bakery_bar): 1.2 m."""
    n = 1024
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    k, w = 4, n / 4
    col = np.floor(x / w).astype(int)
    u = x - col * w
    s = np.where(col % 2 == 0, u, w - u)
    t = (y + s * 1.3) % n
    b = np.floor(t / (n / 8)).astype(int) % 8
    tone = np.array([[R.uniform(-13, 13) for _ in range(8)] for _ in range(k)], np.float32)
    v = 153 + tone[col % k, b]
    across = t % (n / 8)
    v += np.sin(across * 0.35 + col) * 3 + np.sin((x * 1.3 - y) * 0.02 + b) * 4 + noise(n, n, 9, 5) * 7
    vein = np.abs(np.sin(across * 0.045 + b * 1.7 + (x - y) * 0.004))
    v += np.where(vein > 0.988, 17, 0)
    v = np.where(across < 2, v * 0.72, v)
    v = np.where(u < 1.5, v * 0.78, v)
    a = np.stack([v * 1.0, v * 0.975, v * 0.925], -1) + rng.standard_normal((n, n, 1)) * 2
    save(arr(a), 'cin_chevron')


def reed():
    """Serving counter front: fine upright pale-wood reeds (f1_serving_counter): 0.6 m."""
    n = 512
    x = np.arange(n)[None, :].repeat(n, 0).astype(np.float32)
    y = np.arange(n)[:, None].astype(np.float32)
    v = 0.86 + 0.14 * np.abs(np.sin(x / n * math.pi * 24)) + 0.02 * np.sin(y * 0.05 + x * 0.5)
    tone = np.repeat(np.array([R.uniform(-0.03, 0.03) for _ in range(24)]), n // 24 + 1)[:n]
    a = np.array([214, 190, 146], np.float32) * (v + tone[None, :])[..., None]
    save(arr(a + rng.standard_normal((n, n, 1)) * 2), 'cin_reed')


def ktile():
    """Kitchen walls: pale blue-grey glazed tiles 300 x 450 (f1_serving_counter): 0.9 m x 0.9 m."""
    n = 768
    a = np.full((n, n, 3), (174, 186, 196), np.float32)
    for i in range(3):
        for j in range(2):
            a[j * 384:(j + 1) * 384, i * 256:(i + 1) * 256] *= 1 + R.uniform(-.015, .015)
    a += (noise(n, n, 6, 8) * 2)[..., None]
    for k in (0, 256, 512):
        a[:, k:k + 2] = (138, 148, 156)
    for k in (0, 384):
        a[k:k + 2] = (138, 148, 156)
    save(arr(a), 'cin_ktile')


# ------------------------------------------------------------------ chalk pictures
class Chalk:
    """Hand-drawn chalk lines on a black board; coordinates 0..640 x 0..480."""
    W, Y, B, P, G, RD, O = ((240, 240, 236), (246, 214, 52), (70, 172, 226), (238, 72, 142), (70, 190, 104),
                            (232, 64, 48), (242, 148, 48))

    def __init__(self):
        self.s = 2
        self.im = Image.new('RGB', (1280, 960), (27, 27, 29))
        self.d = ImageDraw.Draw(self.im)

    def line(self, pts, c=W, w=4, close=False):
        pts = [(x * 2 + R.uniform(-1.5, 1.5), y * 2 + R.uniform(-1.5, 1.5)) for x, y in pts]
        if close:
            pts.append(pts[0])
        self.d.line(pts, fill=c, width=w * 2, joint='curve')
        for p in (pts[0], pts[-1]):
            self.d.ellipse((p[0] - w, p[1] - w, p[0] + w, p[1] + w), fill=c)

    def curve(self, pts, c=W, w=4, close=False):
        """Catmull-Rom through pts."""
        P = [pts[-1]] + pts + pts[:2] if close else [pts[0]] + pts + [pts[-1]]
        out = []
        for i in range(1, len(P) - 2):
            for k in range(10):
                t = k / 10
                out.append(tuple(0.5 * (2 * P[i][a] + (P[i + 1][a] - P[i - 1][a]) * t + (
                    2 * P[i - 1][a] - 5 * P[i][a] + 4 * P[i + 1][a] - P[i + 2][a]) * t * t + (
                    3 * P[i][a] - P[i - 1][a] - 3 * P[i + 1][a] + P[i + 2][a]) * t ** 3) for a in (0, 1)))
        out.append(P[-2])
        self.line(out, c, w)

    def ell(self, cx, cy, rx, ry, c=W, w=4, a=0.0, t0=0, t1=360, fill=None):
        pts = []
        for k in range(41):
            t = math.radians(t0 + (t1 - t0) * k / 40)
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
        if fill:
            self.d.polygon([(x * 2, y * 2) for x, y in pts], fill=fill)
        self.line(pts, c, w)

    def poly(self, pts, fill, c=None):
        self.d.polygon([(x * 2, y * 2) for x, y in pts], fill=fill)
        if c:
            self.line(pts, c, 3, True)

    def heart(self, x, y, r, c=RD):
        self.poly([(x + r * 0.062 * 16 * math.sin(t) ** 3, y - r * 0.062 * (13 * math.cos(t) - 5 * math.cos(2 * t)
                  - 2 * math.cos(3 * t) - math.cos(4 * t))) for t in [k * 2 * math.pi / 40 for k in range(40)]], c)

    def leaf(self, x, y, L, a, c=G):
        for s in (-1, 1):
            self.curve([(x, y), (x + L * .5 * math.cos(a) - s * L * .2 * math.sin(a), y + L * .5 * math.sin(a) + s * L * .2 * math.cos(a)),
                        (x + L * math.cos(a), y + L * math.sin(a))], c, 3)
        self.line([(x, y), (x + L * .8 * math.cos(a), y + L * .8 * math.sin(a))], c, 2)

    def text(self, x, y, t, size, c=W, f=PRINT, rot=0, stroke=0):
        fo = font(f, size * 2)
        L = Image.new('L', (1280, 960), 0)
        ImageDraw.Draw(L).text((640, 480), t, font=fo, fill=255, anchor='mm', stroke_width=stroke)
        L = L.rotate(rot, resample=Image.BICUBIC).transform(L.size, Image.AFFINE, (1, 0, 640 - x * 2, 0, 1, 480 - y * 2))
        self.im.paste(Image.new('RGB', L.size, c), (0, 0), L)

    def done(self):
        im = self.im.resize((640, 480), Image.LANCZOS)
        a = np.asarray(im).astype(np.float32)
        lum = a.max(-1, keepdims=True) / 255
        g = rng.random((480, 640, 1))
        a *= np.where((g < 0.20) & (lum > 0.35), 0.72, 1.0)              # chalk grain
        a += np.maximum(noise(480, 640, 5, R.randrange(999)), 0)[..., None] * 3
        return arr(a)


def bamboo(c, x, y):
    for k in range(3):
        c.ell(x, y + k * 34, 48, 15, t0=0, t1=180)
    for sx in (-48, 48):
        c.line([(x + sx, y - 34), (x + sx, y + 68)])
    c.ell(x, y - 34, 48, 15)
    for dx in (-22, 0, 22):
        c.ell(x + dx, y - 40, 11, 8, w=3)


def chalkboards():
    B = []
    c = Chalk()                                                        # Hot AND / a good idea, I love coffee
    c.text(250, 105, 'Hot', 78, c.B, INK, 12, 2)
    bamboo(c, 95, 210)
    c.ell(430, 95, 92, 46, a=-.25)
    c.ell(430, 95, 74, 34, a=-.25, w=2)
    for dx, dy in ((-34, 8), (0, -10), (28, 0), (4, 14)):
        c.ell(430 + dx, 95 + dy, 17, 14, w=3)
    c.ell(255, 365, 92, 48, a=-.25)
    c.ell(255, 365, 74, 36, a=-.25, w=2)
    for dx, dy in ((-38, 8), (-6, -12), (26, -2), (0, 16)):
        c.curve([(232 + dx + 5, 372 + dy), (252 + dx, 350 + dy), (278 + dx, 372 + dy)], w=3)
        c.line([(237 + dx, 372 + dy), (278 + dx, 372 + dy)], w=3)
    c.text(92, 425, 'AND', 54, c.P, INK, 6, 2)
    c.text(480, 235, 'A GOOD IDEA', 40, c.W, INK, 6, 1)
    c.text(395, 318, 'I', 56, c.W, INK, 6, 1)
    c.heart(440, 310, 26)
    c.text(545, 300, 'COFFEE', 48, c.W, INK, 6, 1)
    B.append(c)
    c = Chalk()                                                        # 老北京烤鸭 正宗味
    c.text(290, 70, '老北京烤鸭', 56, c.W, KAI, 5, 2)
    c.text(265, 145, '正宗', 58, c.RD, KAI, 4, 3)
    c.text(375, 137, '味', 58, c.W, KAI, 4, 3)
    c.text(70, 290, 'SLEEP', 54, c.Y, INK, 74, 2)
    c.curve([(205, 215), (180, 235), (150, 238), (182, 256), (210, 262), (216, 310), (205, 350), (240, 395), (320, 402), (385, 370),
             (420, 300), (380, 318), (330, 296), (268, 318), (250, 280), (246, 232), (225, 212)], w=6, close=True)
    c.ell(215, 236, 4, 4, w=4)
    for k in range(4):
        c.curve([(270 + k * 8, 335 + k * 12), (320, 330 + k * 14), (375, 322 + k * 10)], w=4)
    for x in (275, 320):
        c.line([(x, 402), (x - 4, 440), (x - 26, 446)], w=5)
        c.line([(x - 4, 440), (x + 14, 448)], w=5)
    for a, y in ((-2.2, 330), (-1.5, 350), (-.8, 370), (-2.6, 380)):
        c.leaf(540, y, 78, a)
    c.curve([(480, 110), (505, 70), (522, 100), (545, 55), (560, 90), (600, 40)], c.B, 5)
    B.append(c)
    c = Chalk()                                                        # OK / burger, fries, greens
    c.text(110, 90, 'OK', 88, c.RD, INK, 8, 3)
    c.ell(330, 205, 105, 60, t0=180, t1=360, w=5)
    c.line([(225, 205), (435, 205)], w=5)
    for k in range(9):
        c.ell(275 + (k * 37) % 115, 170 + (k * 23) % 26, 4, 2, w=2)
    c.curve([(218, 222), (245, 236), (272, 220), (300, 238), (330, 220), (360, 238), (390, 220), (415, 236), (442, 222)], c.G, 5)
    c.line([(228, 250), (432, 250)], c.O, 9)
    c.curve([(226, 268), (240, 296), (420, 296), (434, 268)], w=5)
    c.line([(226, 268), (434, 268)], w=5)
    c.line([(80, 270), (96, 400), (170, 400), (186, 270)], c.RD, 5, True)
    for k in range(7):
        c.line([(88 + k * 14, 268), (84 + k * 15, 210 - (k * 31) % 34)], c.Y, 7)
    for a in (-2.4, -1.7, -1.0):
        c.leaf(560, 330, 100, a)
    c.curve([(330, 380), (360, 350), (385, 385), (420, 345), (450, 385), (500, 350)], c.B, 5)
    B.append(c)
    c = Chalk()                                                        # hotpot, chili, garlic
    c.ell(200, 270, 130, 36, c.O, 6)
    c.curve([(70, 270), (82, 360), (150, 410), (250, 410), (318, 360), (330, 270)], c.O, 6)
    for s in (-1, 1):
        c.ell(200 + s * 146, 300, 22, 15, c.O, 5)
    c.ell(200, 236, 90, 22, c.O, 5, t0=180, t1=360)
    c.ell(200, 208, 14, 10, c.O, 5)
    for x in (120, 200, 280):
        c.curve([(x, 180), (x - 16, 150), (x + 14, 120), (x - 6, 86)], w=4)
    c.curve([(470, 60), (510, 110), (505, 190), (450, 240), (470, 170), (462, 110)], c.RD, 7, True)
    c.curve([(470, 60), (478, 36), (500, 28)], c.G, 6)
    for x, y in ((410, 330), (560, 260)):
        c.curve([(x, y - 48), (x - 30, y - 12), (x - 34, y + 24), (x, y + 34), (x + 34, y + 24), (x + 30, y - 12)], w=4, close=True)
        c.curve([(x, y - 48), (x - 8, y), (x, y + 34)], w=3)
        c.curve([(x, y - 48), (x + 10, y), (x, y + 34)], w=3)
    c.curve([(480, 410), (530, 430), (590, 390), (612, 330)], w=6)
    c.curve([(480, 410), (520, 400), (575, 370), (612, 330)], w=6)
    B.append(c)
    c = Chalk()                                                        # FOOD / soup / organic FOOD
    c.text(150, 66, 'FOOD', 72, c.Y, PRINT, 0, 4)
    c.line([(34, 118), (270, 118), (270, 440), (34, 440)], w=4, close=True)
    c.text(150, 180, 'Soup', 62, c.W, INK, 6, 2)
    c.text(150, 252, 'of the day', 36, c.W, INK, 6, 1)
    c.ell(150, 330, 84, 20)
    c.curve([(66, 330), (90, 392), (150, 408), (210, 392), (234, 330)])
    c.ell(150, 420, 104, 10, w=3)
    for a in range(4):
        c.ell(390 + 26 * math.cos(a * 1.57), 80 + 22 * math.sin(a * 1.57), 26, 20, w=4)
    c.ell(560, 80, 46, 46, c.P, 6, fill=(170, 36, 96))
    c.text(480, 205, 'Organic', 66, c.W, INK, 5, 2)
    c.text(500, 285, 'FOOD', 74, c.B, PRINT, 4, 3)
    c.curve([(310, 400), (360, 360), (400, 410), (450, 380), (500, 410), (560, 370), (610, 390)], w=6)
    for a in (-.4, .5, 3.4):
        c.leaf(370, 425, 48, a)
    B.append(c)
    c = Chalk()                                                        # fish on a plate
    c.ell(320, 215, 225, 96, c.Y, 5)
    c.ell(320, 215, 190, 74, c.Y, 3)
    c.curve([(170, 220), (230, 172), (320, 160), (410, 185), (470, 220), (410, 250), (320, 268), (230, 256)], c.Y, 6, True)
    c.line([(470, 220), (520, 180), (508, 220), (522, 258)], c.Y, 6, True)
    c.ell(212, 208, 7, 7, c.Y, 5)
    c.curve([(246, 180), (262, 215), (246, 250)], c.Y, 5)
    for k in range(5):
        c.curve([(285 + k * 32, 175), (298 + k * 32, 214), (285 + k * 32, 252)], c.Y, 4)
    c.ell(120, 395, 34, 34, c.RD, 6, fill=(190, 48, 36))
    for a in (-2.4, -1.6, -.8):
        c.leaf(120, 362, 46, a)
    c.ell(485, 395, 100, 40, w=5)
    c.curve([(392, 392), (440, 372), (485, 386), (530, 370), (578, 392)], w=5)
    for x in (430, 480, 530):
        c.line([(x, 372), (x + 14, 360)], w=3)
    c.curve([(60, 90), (90, 50), (150, 60), (190, 40), (200, 80), (150, 110), (90, 120)], w=4, close=True)
    c.curve([(430, 70), (500, 50), (590, 66)], w=5)
    B.append(c)
    c = Chalk()                                                        # COCKTAILS
    c.text(430, 415, 'COCKTAILS', 62, c.W, PRINT, 4, 2)
    c.line([(110, 60), (145, 250), (200, 250), (236, 60)], w=5)
    c.ell(173, 60, 63, 14, w=4)
    c.line([(172, 250), (172, 330)], w=5)
    c.ell(172, 334, 46, 10, w=5)
    c.line([(122, 120), (224, 120)], c.RD, 5)
    c.ell(230, 52, 30, 30, c.O, 5)
    c.curve([(60, 420), (100, 360), (140, 420)], c.Y, 7)
    c.poly([(70, 420), (100, 372), (135, 420)], (226, 196, 44), c.Y)
    c.line([(470, 90), (590, 90), (530, 180)], w=5, close=True)
    c.line([(530, 180), (530, 262)], w=5)
    c.ell(530, 266, 38, 9, w=4)
    c.ell(560, 78, 14, 14, c.G, 4)
    for k in range(4):
        c.ell(330 + k * 26, 90 + (k % 2) * 16, 10, 10, w=4)
    for a in (-1.2, -.4):
        c.leaf(330, 250, 74, a)
    B.append(c)
    c = Chalk()                                                        # the cream in my macchiato
    c.curve([(105, 90), (112, 190), (150, 215), (190, 190), (200, 80)], w=6)
    c.curve([(105, 90), (125, 62), (152, 88), (178, 58), (200, 80)], w=6)
    c.curve([(200, 100), (242, 92), (238, 150), (194, 165)], w=6)
    c.heart(152, 145, 26)
    for k in range(3):
        c.line([(36, 120 + k * 46), (62, 84 + k * 46), (88, 120 + k * 46)], w=5)
    c.ell(150, 370, 118, 118, w=6)
    c.ell(150, 370, 100, 100, w=3)
    for x, y in ((110, 330), (96, 400), (160, 430), (205, 380), (150, 368)):
        c.ell(x, y, 17, 17, w=4)
    c.poly([(180, 352), (262, 236), (300, 330)], (244, 200, 40), c.Y)
    for x, y in ((250, 290), (272, 316), (222, 330)):
        c.ell(x, y, 6, 6, (190, 90, 20), 3)
    c.curve([(400, 70), (480, 36), (580, 60)], w=5)
    c.text(490, 105, 'THE CREAM', 46, c.W, INK, 3, 2)
    c.text(490, 172, 'IN MY', 52, c.W, INK, 3, 2)
    c.heart(400, 172, 22)
    c.heart(582, 164, 22)
    c.text(484, 290, 'MACCHIATO', 48, c.W, INK, 3, 2)
    c.curve([(330, 380), (400, 420), (480, 378), (550, 410), (620, 370)], w=9)
    c.curve([(330, 410), (400, 446), (480, 406), (550, 440), (620, 398)], w=5)
    for x, y in ((345, 210), (328, 236), (352, 345)):
        c.ell(x, y, 8, 13, w=5, a=.5)
    B.append(c)
    c = Chalk()                                                        # GOOD MORNING, a bird on a branch
    c.text(300, 66, 'GOOD', 92, c.W, PRINT, 0, 4)
    c.text(300, 66, 'GOOD', 92, (27, 27, 29), PRINT, 0, 0)
    c.text(320, 160, 'MORNING', 84, c.W, PRINT, 0, 4)
    c.text(320, 160, 'MORNING', 84, (27, 27, 29), PRINT, 0, 0)
    c.ell(218, 162, 27, 30, c.Y, 5, fill=(240, 206, 44))
    for k in range(60):                                                 # (a round body narrowing into the tail)
        t = k / 59
        c.d.ellipse([2 * v for v in (462 + 62 * t ** 1.5 - 42 + 34 * t, 290 + 118 * t - 42 + 30 * t, 462 + 62 * t ** 1.5 + 42 - 34 * t,
                                     290 + 118 * t + 42 - 30 * t)], fill=(232, 232, 228))
    c.ell(466, 284, 7, 4, (60, 60, 60), 4)
    c.ell(480, 345, 20, 38, (70, 70, 72), 5, a=-.3)
    for k in range(3):
        c.curve([(60, 400 + k * 10), (180, 372 + k * 14), (330, 408 + k * 8), (460, 420 + k * 6), (600, 452 + k * 4)], w=4)
    for x, y, a in ((90, 380, -1.2), (150, 370, -2.1), (190, 366, -.7), (120, 420, 1.9), (70, 60, -.6), (560, 60, -2.4)):
        c.leaf(x, y, 62, a)
    B.append(c)
    im = Image.new('RGB', (640 * 3, 480 * 3))
    for i, c in enumerate(B):
        im.paste(c.done(), (i % 3 * 640, i // 3 * 480))
    save(im, 'cin_chalk')


# ------------------------------------------------------------------ posters, notices, signs (one atlas)
def poster(word, col, src, box):
    """Framed poster: food picture (enlarged from the photo), rainbow swoosh, coloured ground with the word."""
    W, H = 420, 680
    im = Image.new('RGB', (W, H), col)
    ph = Image.open(os.path.join(REF, src)).convert('RGB').crop(box).resize((W, 330), Image.BICUBIC)
    im.paste(ph.filter(ImageFilter.UnsharpMask(5, 90, 2)), (0, 0))
    g = np.asarray(im).astype(np.float32).copy()
    yy = np.linspace(0, 1, H - 330)[:, None, None]
    g[330:] = np.array(col, np.float32) * (1.12 - 0.42 * yy)
    im = arr(g)
    d = ImageDraw.Draw(im)
    for k, c in enumerate(((60, 90, 190), (120, 60, 170), (196, 40, 130), (226, 60, 60), (240, 130, 40))):
        pts = [(x, 300 + k * 11 + 34 * math.sin((x / W) * 3.3 + .5 + k * .12)) for x in range(-10, W + 11, 6)]
        d.line(pts, fill=c, width=15, joint='curve')
    for i, ch in enumerate(word):
        center(d, (332, 432 + i * 108), ch, font(XING, 104), (245, 246, 242))
    for x in (258, 222, 186, 150, 114):                                 # the small print is not legible: strokes
        y, e = 400, 600 - (x * 7) % 90
        while y < e:
            d.line([(x, y), (x + R.randint(-3, 3), y + 7)], fill=tuple(int(v * .5 + 120) for v in col), width=5)
            y += 14
    d.rectangle((26, 630, 44, 648), fill=(240, 240, 240))
    return im


def logo(size, fg, bg):
    """天香百合: a rounded square with the 天 drawn as two bars and a bowl (f1_checkout)."""
    im = Image.new('RGB', (size * 4, size * 4), bg)
    d = ImageDraw.Draw(im)
    s = size * 4
    d.rounded_rectangle((0, 0, s - 1, s - 1), s * .14, fill=fg)
    w = int(s * .075)
    d.line((s * .22, s * .24, s * .78, s * .24), fill=bg, width=w)
    d.line((s * .15, s * .46, s * .85, s * .46), fill=bg, width=w)
    d.line((s * .5, s * .24, s * .5, s * .60), fill=bg, width=w)
    d.arc((s * .22, s * .58, s * .78, s * 1.22), 180, 360, fill=bg, width=w)
    return im.resize((size, size), Image.LANCZOS)


def brand(w, h, fg, bg):
    im = Image.new('RGB', (w, h), bg)
    d = ImageDraw.Draw(im)
    s = int(h * .72)
    im.paste(logo(s, fg, bg), (int(h * .1), (h - s) // 2))
    x = int(h * .1) + s + int(h * .14)
    d.text((x, h * .10), '天 香 百 合', font=font(YA, h * .31), fill=fg)
    d.text((x, h * .54), 'FRAGRANT LILY', font=font(YA, h * .145), fill=fg)
    d.text((x, h * .71), 'CREATIVE RESTAURANT', font=font(YA, h * .145), fill=fg)
    return im


def panel(w, h, t, bg=(226, 92, 34), fg=(246, 246, 242), f=YA, frame=True, size=None, sub=None):
    im = Image.new('RGB', (w, h), bg)
    d = ImageDraw.Draw(im)
    if frame:
        d.rectangle((8, 8, w - 9, h - 9), outline=fg, width=3)
    lines = t.split('\n')
    s = size or min(h * .62 / len(lines), w * .86 / max(1, max(len(x) for x in lines)))
    for i, ln in enumerate(lines):
        center(d, (w / 2, h / 2 + (i - (len(lines) - 1) / 2) * s * 1.25), ln, font(f, s), fg)
    return im


def signs():
    S = {}
    S['p_xinde'] = poster('信德', (44, 140, 62), 'f1_coffee_stairs.webp', (503, 112, 546, 160))
    S['p_xiliang'] = poster('惜粮', (44, 146, 66), 'f1_eating_wall_sign.webp', (99, 58, 148, 104))
    S['p_wenming'] = poster('文明', (150, 32, 44), 'f1_tree_long_table.webp', (969, 334, 1004, 362))
    S['checkout'] = panel(560, 420, '结算区', frame=False, size=150)
    S['return'] = panel(560, 300, '餐具回收区', size=92)
    S['brand'] = brand(640, 230, (214, 158, 40), (38, 38, 41))
    S['entry'] = panel(240, 120, '入口', (206, 34, 30), frame=False, size=80)
    S['exit_red'] = panel(240, 120, '出口', (206, 34, 30), frame=False, size=80)
    S['lost'] = panel(330, 250, '失物认领处\n失物保管处', (238, 130, 176), (60, 40, 50), KAI, False, 52)
    im = panel(560, 440, '', (222, 82, 28), frame=False)                # 由此进入 with arrows
    d = ImageDraw.Draw(im)
    d.ellipse((24, 60, 214, 330), fill=(248, 240, 232))
    d.polygon([(150, 95), (190, 95), (140, 195), (190, 295), (150, 295), (72, 195)], fill=(222, 82, 28))
    d.text((250, 100), '智慧餐厅', font=font(YA, 44), fill=(248, 214, 190))
    d.text((236, 168), '由此进入', font=font(YA, 74), fill=(248, 244, 238))
    for k in range(6):
        x = 232 + k * 50
        d.ellipse((x, 290, x + 46, 350), outline=(248, 240, 232), width=5)
        d.line([(x + 29, 304), (x + 17, 320), (x + 29, 336)], fill=(248, 240, 232), width=6)
    S['way_in'] = im
    im = Image.new('RGB', (420, 170), (206, 196, 192))                   # 禁止吸烟
    d = ImageDraw.Draw(im)
    d.text((22, 30), '禁止吸烟', font=font(HEI, 58), fill=(40, 40, 40))
    d.rectangle((22, 108, 262, 116), fill=(150, 140, 138))
    d.ellipse((296, 32, 402, 138), outline=(200, 40, 36), width=11)
    d.rectangle((318, 80, 380, 92), fill=(40, 40, 40))
    d.line((312, 48, 386, 122), fill=(200, 40, 36), width=10)
    S['nosmoke'] = im
    im = Image.new('RGB', (420, 420), (150, 152, 154))                   # brushed steel plaque
    a = np.asarray(im).astype(np.float32) + rng.standard_normal((420, 1, 1)) * 5
    im = arr(a)
    d = ImageDraw.Draw(im)
    center(d, (210, 200), '示 范 店', font(XING, 84), (186, 40, 36))
    S['plaque'] = im
    S['plaque_blank'] = arr(a)
    im = Image.new('RGB', (520, 330), (238, 104, 52))                    # price sheets: handwriting not legible
    d = ImageDraw.Draw(im)
    for r in range(6):
        x = 34 + R.randint(0, 20)
        while x < 470:
            w = R.randint(14, 34)
            d.line([(x, 46 + r * 46 + R.randint(-4, 4)), (x + w, 46 + r * 46 + R.randint(-6, 6))], fill=(250, 208, 180), width=7)
            x += w + R.randint(8, 22)
    S['price'] = im
    im = Image.new('RGB', (760, 560), (36, 84, 70))                      # green board
    a = np.asarray(im).astype(np.float32) + (noise(560, 760, 4, 31) * 7)[..., None]
    im = arr(a)
    d = ImageDraw.Draw(im)
    f = font(KAI, 44)
    for i, (x, t) in enumerate(((60, '亲爱的同学们'), (130, '你的校园卡如长时间闲置未使'), (40, '用,或刷脸次数已到上限,或者每日'),
                                (40, '消费已到70元限额,都会造成校园卡'), (130, '请到餐厅二楼充值处'))):
        d.text((x, 44 + i * 96), t, font=f, fill=(226, 232, 226))
    S['greenboard'] = im
    im = Image.new('RGB', (380, 640), (26, 26, 32))                      # drinks board
    d = ImageDraw.Draw(im)
    center(d, (190, 66), '暖冬热饮', font(KAI, 78), (238, 92, 176))
    d.line([(20 + k * 12, 116 + (k % 2) * 6) for k in range(29)], fill=(230, 180, 60), width=4)
    for i, t in enumerate(('提拉米苏', '香蕉奶昔', '椰奶燕麦')):
        center(d, (180, 178 + i * 92), t, font(KAI, 68), (240, 120, 72))
        center(d, (346, 172 + i * 92), '♥', font(r'C:\Windows\Fonts\seguisym.ttf', 34), (232, 60, 60))
    d.line([(10 + k * 6, 440 + 7 * math.sin(k * .8)) for k in range(61)], fill=(170, 90, 220), width=5)
    center(d, (190, 500), '每天19:00后', font(KAI, 56), (130, 190, 236))
    center(d, (190, 574), '现烤面包', font(KAI, 62), (150, 210, 246))
    S['drinks'] = im
    im = Image.new('RGB', (900, 260), (47, 56, 71))                      # notices on the dark wall (not legible)
    d = ImageDraw.Draw(im)
    for k in range(6):
        x = 22 + k * 146
        d.rectangle((x, 24, x + 122, 236), fill=(200, 204, 208))
        d.rectangle((x + 8, 32, x + 114, 104), fill=R.choice(((92, 100, 112), (70, 78, 92), (120, 126, 136))))
        for r in range(7):
            d.line((x + 14, 122 + r * 13, x + R.randint(70, 106), 122 + r * 13), fill=(120, 124, 130), width=4)
        if k in (1, 2):
            d.rectangle((x + 8, 212, x + 114, 228), fill=(206, 74, 70))
    S['notices'] = im
    im = Image.new('RGB', (520, 620), (52, 128, 196))                    # blue notice board by the stairs (blank text)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 520, 84), fill=(30, 84, 170))
    for x0, x1, c in ((22, 250, (190, 214, 232)), (274, 498, (96, 168, 216))):
        d.rectangle((x0, 110, x1, 596), fill=c)
        for r in range(17):
            d.line((x0 + 16, 136 + r * 26, x0 + 16 + R.randint(90, 190), 136 + r * 26), fill=tuple(v - 40 for v in c), width=5)
    S['bluenotice'] = im
    im = Image.new('RGB', (300, 700), (206, 30, 34))                     # drinks machine / fridge header
    d = ImageDraw.Draw(im)
    d.rectangle((26, 120, 274, 660), fill=(28, 22, 22))
    for r in range(5):
        for k in range(6):
            c = R.choice(((190, 30, 34), (220, 120, 30), (60, 140, 60), (200, 200, 205), (90, 40, 30)))
            d.rounded_rectangle((36 + k * 39, 146 + r * 104, 68 + k * 39, 214 + r * 104), 8, fill=c)
        d.rectangle((26, 220 + r * 104, 274, 226 + r * 104), fill=(120, 120, 124))
    S['fridge'] = im
    # shelf packing
    W = 2560
    x = y = row = 0
    place = {}
    for k, im in sorted(S.items(), key=lambda kv: -kv[1].height):
        if x + im.width + 8 > W:
            x, y, row = 0, y + row + 8, 0
        place[k] = (x, y)
        x += im.width + 8
        row = max(row, im.height)
    H = 2048
    assert y + row <= H, (y + row)
    A = Image.new('RGB', (W, H), (128, 128, 128))
    for k, (px, py) in place.items():
        im = S[k]
        A.paste(im.resize((im.width + 6, im.height + 6)), (px - 3, py - 3))     # bleed
        A.paste(im, (px, py))
        UV[k] = ['cin_signs', px / W, 1 - (py + im.height) / H, (px + im.width) / W, 1 - py / H]
    save(A, 'cin_signs')


def band():
    """The red band along the serving counters, repeating every 2.4 m."""
    w, h = 2048, 96
    im = Image.new('RGB', (w, h), (166, 38, 30))
    d = ImageDraw.Draw(im)
    fg = (244, 226, 216)
    im.paste(logo(66, fg, (166, 38, 30)), (70, 15))
    d.text((152, 10), '天 香 百 合', font=font(YA, 36), fill=fg)
    d.text((152, 56), 'FRAGRANT LILY  CREATIVE RESTAURANT', font=font(YA, 15), fill=fg)
    d.text((620, 13), '智慧餐饮文化中心欢迎您', font=font(KAI, 68), fill=fg, stroke_width=1, stroke_fill=fg)
    save(im, 'cin_band')


def lit():
    """Glowing pictures: the light-box signs, the red ticker, the CCTV screen."""
    A = Image.new('RGB', (1536, 1024), (0, 0, 0))
    y = 0
    for i, t in enumerate(('生态时尚', '营养健康', '服务大众')):
        im = Image.new('RGB', (760, 200), (18, 19, 23))
        g = Image.new('RGB', im.size, (18, 19, 23))
        for tgt, sw in ((g, 7), (im, 0)):
            d = ImageDraw.Draw(tgt)
            c = (90, 170, 240) if sw else (250, 252, 255)
            d.rounded_rectangle((36 - sw, 40 - sw, 146 + sw, 160 + sw), 22, fill=c)
            for k, ch in enumerate(t):
                center(d, (228 + k * 134, 100), ch, font(YA, 122), c, stroke_width=sw, stroke_fill=c)
        glow = np.asarray(g.filter(ImageFilter.GaussianBlur(7))).astype(np.float32) * .8
        im = arr(np.maximum(np.asarray(im), glow))
        px, py = (i % 2) * 768, (i // 2) * 208
        A.paste(im, (px, py))
        UV[f'lit{i}'] = ['cin_lit', px / 1536, 1 - (py + 200) / 1024, (px + 760) / 1536, 1 - py / 1024]
    # red LED ticker, dots
    im = Image.new('L', (380, 40), 0)
    ImageDraw.Draw(im).text((190, 20), '三楼晚餐特推出自助小火锅', font=font(HEI, 30), fill=255, anchor='mm')
    a = (np.asarray(im) > 120)
    tick = np.zeros((40 * 4, 380 * 4, 3), np.float32) + 8
    for r, c in zip(*np.nonzero(a)):
        tick[r * 4:r * 4 + 3, c * 4:c * 4 + 3] = (255, 34, 44)
    t = arr(tick)
    A.paste(t, (0, 420))
    UV['ticker'] = ['cin_lit', 0, 1 - 580 / 1024, 1520 / 1536, 1 - 420 / 1024]
    cc = Image.open(os.path.join(REF, 'f1_tree_long_table.webp')).convert('RGB')
    q = [(928, 285), (1033, 270), (1034, 318), (928, 330)]                # the screen's corners in the photo
    w, h = 720, 400
    M = []
    for (X, Yy), (u, v) in zip(((0, 0), (w, 0), (w, h), (0, h)), q):
        M.append([X, Yy, 1, 0, 0, 0, -u * X, -u * Yy])
        M.append([0, 0, 0, X, Yy, 1, -v * X, -v * Yy])
    k = np.linalg.solve(np.array(M, float), np.array([c for p in q for c in p], float))
    cc = cc.transform((w, h), Image.PERSPECTIVE, tuple(k), Image.BICUBIC)
    A.paste(cc, (0, 600))
    UV['cctv'] = ['cin_lit', 0, 1 - 1000 / 1024, 720 / 1536, 1 - 600 / 1024]
    save(A, 'cin_lit')


if __name__ == '__main__':
    for fn in (floor, planks, terrazzo, chevron, reed, ktile, chalkboards, signs, band, lit):
        fn()
    with open(os.path.join(TEX, 'cin_uv.json'), 'w', encoding='utf-8') as f:
        json.dump(UV, f, indent=1)
