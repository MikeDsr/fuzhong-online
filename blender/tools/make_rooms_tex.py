"""Textures of the library's and the 科技馆's inside (library_in.py, kejiguan_in.py) -> blender/campus/tex/lib_*.png, kjg_*.png + rooms_uv.json.

  python blender/tools/make_rooms_tex.py            (deterministic)

Sources: refs/library_in/*, refs/kejiguan_in/* (owner photos, a 2017 photo blog, see refs/web_sources.md). Words only where they can be read in
a photo: the storey plates (3F), the K plate on a shelf, 说普通话 / 写规范字 / 做文明人, the door plate 208, 啟迪有方 over the 科技馆's door,
the meeting hall's screen. The scrolls in the corridor are cut out of the photo itself; what is not legible stays pale strokes.
GUESS: the letters on the other shelves (the classes of the Chinese library classification) and the 1F / 2F / 4F plates.
"""
import json
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
TEX = os.path.join(ROOT, 'blender', 'campus', 'tex')
LIB, KJG = (os.path.join(ROOT, 'refs', n) for n in ('library_in', 'kejiguan_in'))
F = r'C:\Windows\Fonts'
HEI, YA, KAI, LI, SONG, HU = (os.path.join(F, n) for n in ('simhei.ttf', 'msyhbd.ttc', 'simkai.ttf', 'SIMLI.TTF', 'STZHONGS.TTF', 'STHUPO.TTF'))
R = random.Random(11)
UV = {}


def font(p, s):
    return ImageFont.truetype(p, int(s))


def save(im, name):
    if isinstance(im, np.ndarray):
        im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
    im.save(os.path.join(TEX, f'{name}.png'), optimize=True)
    print(name, im.size)


def noise(n, k, seed, ax=1, ay=1):
    """Smooth tiling noise, about -1..1; ax, ay stretch it."""
    r = np.random.default_rng(seed)
    kx, ky = max(2, round(k / ax)), max(2, round(k / ay))
    g = np.pad(r.standard_normal((ky, kx)), 2, mode='wrap').astype(np.float32)
    im = np.asarray(Image.fromarray(g).resize((n * (kx + 4) // kx, n * (ky + 4) // ky), Image.BICUBIC))
    oy, ox = 2 * n // ky, 2 * n // kx
    return im[oy:oy + n, ox:ox + n] / 1.6


def veins(n, seed, k=5, w=.05, warp=.35):
    """Thin wandering lines: where a warped noise crosses zero."""
    a = noise(n, k, seed) + warp * noise(n, k * 3, seed + 1) + warp * .4 * noise(n, k * 9, seed + 2)
    return np.exp(-(a / w) ** 2)


def joints(a, n, m, w=1, dark=.72, edge=.92):
    for k in range(m):
        c = n * k // m
        for s in range(-w - 1, w + 2):
            f = dark if abs(s) <= w else edge
            a[(c + s) % n, :] *= f
            a[:, (c + s) % n] *= f


def tiles(name, base, cells, seed, vein=0.0, veincol=(150, 120, 85), cloud=3.0, streak=0.0, tone=.018, dark=.72, n=1024, speck=0.0, jw=1):
    """Polished tiles, `cells` to a side; every tile has its own cut of the marble."""
    s = n // cells
    a = np.zeros((n, n, 3), np.float32)
    big = noise(n, 5, seed) * cloud + noise(n, 21, seed + 1) * cloud * .6
    v = veins(n, seed + 5)
    st = None
    if streak:                                                                 # slanting clouded streaks, fine grain in them
        st = .9 * noise(n, 26, seed + 9, 3.2, .9) + .8 * noise(n, 90, seed + 10, 5, .8) + .6 * noise(n, 180, seed + 11, 5, .9)
        st = np.stack([np.roll(st[:, i], (i * 1) % n) for i in range(n)], 1)
    for i in range(cells):
        for j in range(cells):
            oy, ox = R.randrange(n), R.randrange(n)
            cut = lambda m: np.roll(m, (oy, ox), (0, 1))[:s, :s]           # noqa: E731
            t = np.array(base, np.float32) * (1 + tone * R.uniform(-1, 1)) + cut(big)[..., None]
            if vein:
                w = (cut(v) * vein)[..., None]
                t = t * (1 - w) + np.array(veincol, np.float32) * w
            if streak:
                c = cut(st)
                t = t + (c * streak)[..., None]
            a[i * s:(i + 1) * s, j * s:(j + 1) * s] = t
    r = np.random.default_rng(seed)
    a += r.standard_normal((n, n))[..., None] * (1.0 + speck)
    joints(a, n, cells, jw, dark)
    save(a, name)


def wood(name, base, rows, seed, n=1024, tone=.10, grain=9.0, gap=.55, ends=2):
    """Floor boards along x."""
    a = np.zeros((n, n, 3), np.float32)
    h = n // rows
    g = noise(n, 60, seed, 14, .35) + .7 * noise(n, 120, seed + 1, 18, .4) + .5 * noise(n, 7, seed + 2, 3, 1)
    for i in range(rows):
        off = R.randrange(n)
        cuts = sorted((off + n * k // ends + R.randrange(-60, 60)) % n for k in range(ends))
        row = np.roll(g, (R.randrange(n), R.randrange(n)), (0, 1))[:h]
        t = np.zeros((h, n, 3), np.float32)
        for k in range(ends):
            c = np.array(base, np.float32) * (1 + tone * R.uniform(-1, 1))
            x0, x1 = cuts[k], cuts[(k + 1) % ends]
            idx = np.arange(x0, x1 if x1 > x0 else x1 + n) % n
            t[:, idx] = c
        t += (row * grain)[..., None] * np.array((1.0, .9, .72))
        for c in cuts:
            t[:, c] *= gap
        t[0] *= gap
        t[1] *= .85
        a[i * h:(i + 1) * h] = t
    a = a[:rows * h]                                                        # (rows that do not fill the picture left a black line at its edge)
    if rows * h < n:
        a = np.stack([np.asarray(Image.fromarray(a[..., c]).resize((n, n), Image.BICUBIC)) for c in range(3)], -1)
    save(a + np.random.default_rng(seed).standard_normal((n, n))[..., None] * 1.2, name)


def granite(name, base, seed, n=512, amp=26):
    r = np.random.default_rng(seed)
    a = np.zeros((n, n), np.float32)
    for k, w in ((1, .5), (2, .7), (4, .5)):
        g = r.standard_normal((n // k, n // k)).astype(np.float32)
        a += w * np.asarray(Image.fromarray(g).resize((n, n), Image.BICUBIC if k > 1 else Image.NEAREST))
    a = a * amp / 1.6
    save(np.array(base, np.float32) + a[..., None], name)


def terrazzo(n=1024):
    """The corridor's floor: brown-grey chips in cement, dark dividing lines (corridor_2f.jpg): 1.6 m."""
    r = np.random.default_rng(3)
    im = Image.new('RGB', (n, n), (124, 116, 106))
    d = ImageDraw.Draw(im)
    for _ in range(26000):
        x, y, s = r.uniform(0, n), r.uniform(0, n), r.uniform(.8, 3.4)
        c = np.array([(176, 164, 148), (96, 78, 66), (142, 112, 96), (70, 66, 62), (190, 182, 168)][r.integers(5)]) + r.integers(-10, 10)
        p = [(x + s * np.cos(t) * r.uniform(.6, 1.2), y + s * np.sin(t) * r.uniform(.6, 1.2)) for t in np.linspace(0, 6.28, 6)[:-1]]
        for ox in (0, -n if x > n - 5 else n if x < 5 else 0):
            d.polygon([(a + ox, b) for a, b in p], fill=tuple(int(v) for v in c))
    a = np.asarray(im, np.float32) + (noise(n, 5, 5) * 5)[..., None]
    for s in (-1, 0, 1, 2):
        a[s % n, :] *= .5
        a[:, s % n] *= .5
    save(a, 'kjg_terrazzo')


def ceiling(n=1024):
    """Mineral boards 0.6 m with a dark groove round each (entrance_hall.jpg): 1.2 m."""
    r = np.random.default_rng(8)
    a = np.full((n, n), 224.0, np.float32) + r.standard_normal((n, n)) * 2
    h = r.random((n, n))
    a -= np.asarray(Image.fromarray(((h > .985) * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)), np.float32) * .11
    for k in (0, n // 2):
        for s in range(-5, 6):
            f = .42 if abs(s) < 3 else .8 if abs(s) < 5 else .94
            a[(k + s) % n, :] *= f
            a[:, (k + s) % n] *= f
    save(np.repeat(a[..., None], 3, 2) * np.array((1, .995, .975)), 'kjg_ceil')


def persp(src, quad, size):
    """Cut the quad (tl, tr, br, bl) out of a photo, straightened."""
    im = Image.open(src).convert('RGB')
    w, h = size
    A, b = [], []
    for (x, y), (u, v) in zip([(0, 0), (w, 0), (w, h), (0, h)], quad):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return im.transform(size, Image.PERSPECTIVE, np.linalg.solve(np.array(A, float), np.array(b, float)), Image.BICUBIC)


def mural():
    """The entrance hall's painting (the Yellow River, a school's trees), cut out of the 2017 blog photo."""
    im = persp(os.path.join(LIB, 'blog2017_11.jpg'), [(345, 326), (690, 326), (690, 484), (345, 484)], (1536, 656))
    im = im.filter(ImageFilter.GaussianBlur(1.2)).filter(ImageFilter.UnsharpMask(3, 80, 2))
    save(im, 'lib_mural')


def badge(size):
    im = Image.open(os.path.join(ROOT, 'web', 'public', 'assets', 'ui', 'badge.png')).convert('RGBA').resize((size, size), Image.LANCZOS)
    m = Image.new('L', (size * 4, size * 4), 0)                                # (its corners are white)
    ImageDraw.Draw(m).ellipse([8, 8, size * 4 - 8, size * 4 - 8], fill=255)
    im.putalpha(m.resize((size, size), Image.LANCZOS))
    return im


def atlas(name, cells, W=1024, H=1024):
    """Pictures packed into one texture; the cells go to rooms_uv.json."""
    S = Image.new('RGB', (W, H), (128, 128, 128))
    x = y = row = 0
    for key, im in cells:
        w, h = im.size
        if x + w > W:
            x, y, row = 0, y + row + 4, 0
        assert y + h <= H, (name, key)
        S.paste(im.convert('RGB'), (x, y))
        UV[key] = [name, (x + .5) / W, 1 - (y + h - .5) / H, (x + w - .5) / W, 1 - (y + .5) / H, w / h]
        x, row = x + w + 4, max(row, h)
    save(S, name)


def plate(t, w, h, f=YA, bg=(22, 84, 160), fg=(238, 243, 248), k=.62, rim=True):
    im = Image.new('RGB', (w, h), bg)
    d = ImageDraw.Draw(im)
    if rim:
        d.rectangle((5, 5, w - 6, h - 6), outline=tuple(int(v * .5 + 120) for v in bg), width=2)
    s = h * k
    while d.textlength(t, font(f, s)) > w * .86:
        s *= .94
    d.text((w / 2, h / 2), t, font=font(f, s), fill=fg, anchor='mm')
    return im


def strokes(d, x0, y0, x1, y1, col, rows, w=2):
    """Lines of print that cannot be read in the photo."""
    for i in range(rows):
        y = y0 + (y1 - y0) * (i + .5) / rows
        x = x0
        while x < x1 - 8:
            e = min(x1, x + R.uniform(10, 46))
            d.line((x, y, e, y), fill=col, width=w)
            x = e + R.uniform(5, 14)


def library():
    tiles('lib_marble', (222, 203, 168), 2, 20, vein=.30, veincol=(176, 146, 104), cloud=5.0, dark=.80)
    tiles('lib_greystone', (134, 134, 132), 1, 40, vein=.18, veincol=(90, 92, 95), cloud=5.0, streak=7.0, dark=.86)
    tiles('lib_tile', (216, 203, 180), 2, 60, vein=.10, veincol=(180, 156, 124), cloud=3.0, dark=.66)
    wood('lib_oakfloor', (150, 112, 78), 12, 70, grain=11)
    wood('lib_maple', (222, 192, 150), 1, 80, tone=0, grain=5, gap=1.0, ends=1)
    granite('lib_granite', (158, 160, 160), 90)
    mural()
    cells = [(f'{i}F', plate(f'{i}F', 200, 200)) for i in range(1, 5)]
    cells += [(f'cls_{c}', plate(c, 160, 160)) for c in 'BCDFGHIJKNOPQTXZ']
    for i, (src, box) in enumerate((('refs/gate/gate_2024.jpg', None), ('refs/gate/gate_winter.jpg', None),
                                    ('refs/library_in/blog2017_1.jpg', None), ('refs/library_in/blog2017_4.jpg', None))):
        im = ImageOps.fit(ImageOps.grayscale(Image.open(os.path.join(ROOT, src))), (300, 220), Image.LANCZOS)
        im = ImageOps.colorize(im, (40, 42, 46), (232, 230, 224))
        m = Image.new('RGB', (380, 300), (240, 239, 234))
        m.paste(im, (40, 40))
        cells.append((f'pict{i}', m))
    m = Image.new('RGB', (300, 420), (28, 92, 168))                              # notice by the lift-up counter: not legible
    d = ImageDraw.Draw(m)
    d.rectangle((22, 90, 278, 396), fill=(236, 239, 242))
    strokes(d, 40, 104, 262, 384, (112, 126, 146), 15)
    strokes(d, 60, 34, 240, 66, (226, 236, 246), 1, 9)
    cells.append(('notice', m))
    m = Image.new('RGB', (320, 200), (30, 74, 122))                              # the desk's and the machines' screens
    d = ImageDraw.Draw(m)
    d.rectangle((0, 0, 320, 30), fill=(20, 54, 96))
    for i in range(6):
        d.rounded_rectangle((18 + i % 3 * 98, 48 + i // 3 * 72, 104 + i % 3 * 98, 108 + i // 3 * 72), 8, fill=(74 + i * 18, 140, 196))
    cells.append(('screen', m))
    atlas('lib_signs', cells, 1024, 2048)
    m = Image.new('RGB', (512, 900), (128, 18, 20))                              # red panels with gold writing at the reading room's end
    d = ImageDraw.Draw(m)
    d.rectangle((14, 14, 497, 885), outline=(196, 150, 62), width=5)
    r = random.Random(5)
    for c in range(5):
        for k in range(11):
            x, y = 420 - c * 84, 70 + k * 72
            for _ in range(13):
                a, b = r.uniform(-22, 16), r.uniform(-24, 16)
                d.line((x + a, y + b, x + a + r.uniform(-26, 26), y + b + r.uniform(-12, 22)), fill=(206, 164, 78), width=r.choice((4, 5, 7)))
    save(m.filter(ImageFilter.GaussianBlur(1.6)), 'lib_redpanel')


def poster():
    """entrance_hall.jpg: 说普通话 / 写规范字 / 做文明人."""
    w, h = 768, 560
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (y / h)[..., None]
    a = np.array((24, 122, 176)) * (1 - t) + np.array((70, 170, 206)) * t
    a = a + (np.exp(-(((x - 560) / 260) ** 2 + ((y - 60) / 200) ** 2)) * 34)[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for i in range(5):
        d.arc((60 + i * 46, 460 - i * 9, 330 + i * 70, 640), 190, 330, fill=(150, 214, 236), width=3)
    f = font(HU, 100)
    for i, s in enumerate(('说普通话', '写规范字', '做文明人')):
        d.text((70 + i * 112, 74 + i * 146), s, font=f, fill=(250, 214, 128), stroke_width=3, stroke_fill=(196, 104, 26))
    return im


def escape_plan():
    w, h = 560, 430
    im = Image.new('RGB', (w, h), (126, 192, 214))
    d = ImageDraw.Draw(im)
    strokes(d, 110, 18, 450, 44, (120, 28, 60), 1, 9)
    d.rectangle((46, 70, 514, 250), fill=(206, 206, 196))
    d.rectangle((100, 70, 430, 134), fill=(236, 206, 60))
    d.rectangle((100, 188, 430, 250), fill=(236, 206, 60))
    for k in range(6):
        x = 100 + k * 55
        d.line((x, 70, x, 134), fill=(90, 84, 40), width=3)
        d.line((x, 188, x, 250), fill=(90, 84, 40), width=3)
    for x in (46, 430):
        for y in (70, 188):
            d.rectangle((x, y, x + 54 + (30 if x > 400 else 0), y + 62), fill=(38, 74, 52))
    d.line((120, 161, 420, 161), fill=(30, 140, 70), width=7)
    d.polygon([(440, 161), (414, 146), (414, 176)], fill=(30, 140, 70))
    strokes(d, 60, 276, 500, 400, (60, 84, 104), 6, 3)
    return im


def scrolls():
    """The framed writing in the corridor, cut out of the photo."""
    p = os.path.join(KJG, 'corridor_2f.jpg')
    im = Image.open(p)
    k = im.size[0] / 1279
    return persp(p, [(211 * k, 402 * k), (272 * k, 452 * k), (272 * k, 938 * k), (211 * k, 938 * k)], (300, 1050))


def stage_led(W=2048, H=1000):
    """The meeting hall's screen as in the photos: badge, 招生宣介会 (without the year: owner 2026-12-27), the gate's picture; the small print is not legible."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    t = (y / H)[..., None]
    a = np.array((214, 220, 244)) * (1 - t) + np.array((168, 182, 226)) * t
    im = Image.fromarray(a.astype(np.uint8)).convert('RGBA')
    g = ImageOps.fit(Image.open(os.path.join(ROOT, 'refs/gate/gate_2024.jpg')).convert('RGB'), (1250, 560), Image.LANCZOS)
    m = np.ones((560, 1250), np.float32)
    m *= np.clip(np.arange(1250) / 520, 0, 1)[None, :]
    m *= np.clip(np.arange(560) / 230, 0, 1)[:, None]
    im.paste(g, (W - 1250, H - 560), Image.fromarray((m * 205).astype(np.uint8)))
    d = ImageDraw.Draw(im)
    b = badge(150)
    im.alpha_composite(b, (150, 60))
    d.text((330, 134), '西北师大附中', font=font(KAI, 92), fill=(22, 60, 120), anchor='lm')
    d.text((W / 2, 340), '招生宣介会', font=font(SONG, 190), fill=(176, 28, 30), anchor='mm', stroke_width=5, stroke_fill=(250, 248, 246))
    strokes(d, 170, 480, 1080, 640, (150, 66, 70), 4, 7)
    q = random.Random(2)                                                       # the square code: a pattern that leads nowhere
    for i in range(21):
        for j in range(21):
            corner = (i < 7 or i > 13) and j < 7 or i < 7 and j > 13
            on = (i % 14 in (0, 6) or j % 14 in (0, 6) or 1 < i % 14 < 5 and 1 < j % 14 < 5) if corner else q.random() < .5
            d.rectangle((250 + j * 10, 700 + i * 10, 259 + j * 10, 709 + i * 10), fill=(30, 30, 40) if on else (244, 244, 248))
    save(im.convert('RGB'), 'kjg_led')


def facade(n=1024):
    """The 科技馆's wall panels (front_recent.jpg): dark red, .6 x 1.2 m, thin joints; 2.4 m a side."""
    a = np.zeros((n, n, 3), np.float32)
    cl = noise(n, 6, 211) * 2.2 + noise(n, 40, 212) * 1.2
    w, h = n // 4, n // 2
    for i in range(2):
        for j in range(4):
            a[i * h:(i + 1) * h, j * w:(j + 1) * w] = np.array((127, 66, 65), np.float32) * (1 + .035 * R.uniform(-1, 1))
    a += cl[..., None] + np.random.default_rng(213).standard_normal((n, n))[..., None] * 1.1
    for k in range(4):
        for s, f in ((-2, .93), (-1, .55), (0, .42), (1, .60), (2, 1.05)):
            a[:, (k * w + s) % n] *= f
    for k in range(2):
        for s, f in ((-2, .93), (-1, .55), (0, .42), (1, .60), (2, 1.05)):
            a[(k * h + s) % n, :] *= f
    save(a, 'kjg_facade')


def science():
    tiles('kjg_marble', (160, 160, 160), 2, 120, cloud=5.0, streak=11.0, dark=.66)
    tiles('kjg_floor', (176, 172, 163), 2, 140, cloud=3.0, vein=.06, veincol=(120, 116, 110), dark=.70)
    n = 1024                                                                   # the hall's wall: big matt stone-grey tiles, 1.2 x 0.6 m
    a = np.array((146, 134, 124), np.float32) + (noise(n, 4, 150) * 4 + noise(n, 24, 151) * 3 + noise(n, 80, 152, 4, 1) * 2)[..., None]
    for k in range(2):
        for s in range(-1, 2):
            a[(k * n // 2 + s) % n, :] *= .62
    for s in range(-1, 2):
        a[:, s % n] *= .62
    save(a, 'kjg_walltile')
    terrazzo()
    ceiling()
    granite('kjg_skirt', (134, 124, 110), 160, amp=18)
    facade()
    stage_led()
    s = scrolls()
    m = Image.new('RGB', (320, 260), (214, 172, 104))                          # the wooden plate over a door: 208
    d = ImageDraw.Draw(m)
    for i in range(40):
        y = R.uniform(0, 260)
        d.line((0, y, 320, y + R.uniform(-8, 8)), fill=(200, 156, 88), width=1)
    d.text((160, 130), '208', font=font(YA, 120), fill=(60, 40, 24), anchor='mm')
    b = Image.new('RGB', (300, 420), (58, 128, 176))                           # the blue sheet by the laboratory's door: not legible
    d = ImageDraw.Draw(b)
    strokes(d, 80, 24, 220, 54, (236, 242, 246), 1, 9)
    d.rectangle((20, 70, 280, 400), fill=(178, 210, 226))
    strokes(d, 34, 84, 266, 388, (70, 100, 130), 15)
    atlas('kjg_signs', [('scroll', s), ('poster', poster()), ('p208', m), ('escape', escape_plan()), ('sheet', b)], 1536, 1536)
    w = Image.new('RGB', (1280, 300), (24, 22, 24))                            # 啟迪有方, gold on a dark board (front_recent.jpg)
    d = ImageDraw.Draw(w)
    d.rectangle((14, 14, 1265, 285), outline=(120, 92, 40), width=5)
    d.text((640, 150), '啟迪有方', font=font(LI, 236), fill=(206, 164, 74), anchor='mm')
    save(w, 'kjg_plaque')


if __name__ == '__main__':
    library()
    science()
    json.dump(UV, open(os.path.join(TEX, 'rooms_uv.json'), 'w'), indent=0)
