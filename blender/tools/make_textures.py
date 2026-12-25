"""Tileable ground textures for the campus, generated (no photos are copied).

  python blender/tools/make_textures.py

Writes blender/campus/tex/*.png. Each texture covers a fixed size in metres (SIZE below); Blender
maps it with world-space UVs (plaza.py) and the web client repeats it the same way, so the pattern
is sharp at any distance while the lighting comes from a baked light map.

五彩广场 paving (refs/teach_old/topdown_front.jpg, refs/plaza/plaza_from_north_high.jpg):
30 cm square pavers laid on the diagonal. Seen along the promenade they form columns 0.212 m apart:
every other column is dusty rose, the columns between cycle white, orange, white, lilac grey.
"""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'blender', 'campus', 'tex')
SIZE = {'paving_wucai': 6.784, 'asphalt': 4.0, 'grass': 3.0, 'soil': 3.0, 'granite': 2.0}
rng = np.random.default_rng(11)


def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def noise(n, scale, octaves=4, persist=0.5):
    """Tileable fractal noise in [-1, 1]: band-limited random field built in Fourier space."""
    out = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    f = np.fft.fftfreq(n) * n
    fx, fy = np.meshgrid(f, f)
    r = np.sqrt(fx ** 2 + fy ** 2)
    for o in range(octaves):
        k0 = scale * 2 ** o
        spec = np.exp(-((r - k0) / (0.6 * k0 + 0.5)) ** 2) * (rng.normal(size=(n, n)) + 1j * rng.normal(size=(n, n)))
        fld = np.real(np.fft.ifft2(spec))
        fld /= np.abs(fld).max() + 1e-9
        out += amp * fld
        tot += amp
        amp *= persist
    return out / tot


def save(name, rgb_lin):
    os.makedirs(OUT, exist_ok=True)
    img = (lin2srgb(rgb_lin) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name, img.shape)


def paving(n=2048):
    S = SIZE['paving_wucai']
    t, d = 0.30, 0.30 / np.sqrt(2)                       # paver side; column spacing 0.212
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S                               # u across the promenade
    y = (ys + 0.5) / n * S                               # v along it
    p = (x + y) / np.sqrt(2) / t
    q = (y - x) / np.sqrt(2) / t
    i, j = np.floor(p).astype(int), np.floor(q).astype(int)
    fp, fq = p - i, q - j
    col = i - j                                          # column index (x = col * 0.212)
    row = i + j
    pal = {'rose': (0.45, 0.13, 0.14), 'white': (0.72, 0.68, 0.66), 'orange': (0.70, 0.30, 0.08),
           'lilac': (0.30, 0.27, 0.30)}
    cyc = ['white', 'orange', 'white', 'lilac']
    base = np.zeros((n, n, 3))
    odd = (col % 2) != 0
    base[~odd] = pal['rose']
    k = ((col - 1) // 2) % 4
    for idx, nm in enumerate(cyc):
        base[odd & (k == idx)] = pal[nm]
    # per-paver variation (deterministic from the tile id, periodic over the texture)
    period_c, period_r = int(round(S / d)), int(round(S / d))
    hid = ((col % period_c) * 7919 + (row % (2 * period_r)) * 104729) % 1000003
    h = (np.sin(hid * 12.9898) * 43758.5453) % 1.0
    h2 = (np.sin(hid * 78.233) * 12543.123) % 1.0
    base *= (0.90 + 0.18 * h)[..., None]
    base[..., 0] *= 0.97 + 0.06 * h2
    # surface: fine grit, weathering, dirt in low spots and along the joints
    grit = noise(n, 180, 2)
    wear = noise(n, 6, 4)
    dirt = np.clip(noise(n, 3, 3) * 0.8 + 0.1, 0, 1)
    base *= (1 + 0.06 * grit)[..., None]
    base *= (1 - 0.10 * np.clip(wear, 0, 1))[..., None]
    grime = np.array((0.16, 0.14, 0.12))
    base = base * (1 - 0.32 * dirt[..., None]) + grime * 0.32 * dirt[..., None]
    dust = np.array((0.36, 0.31, 0.27))                 # Lanzhou loess dust dulls every colour
    base = base * 0.85 + dust * 0.15
    # joints: 3 mm sand joints, a slight chamfer shade
    e = np.minimum(np.minimum(fp, 1 - fp), np.minimum(fq, 1 - fq)) * t   # metres to the paver edge
    joint = np.clip(1 - (e - 0.0015) / 0.0015, 0, 1)
    cham = np.clip(1 - (e - 0.003) / 0.006, 0, 1) * 0.25
    base *= (1 - cham)[..., None]
    jc = np.array((0.22, 0.20, 0.18)) * (1 + 0.2 * grit[..., None])
    base = base * (1 - joint[..., None]) + jc * joint[..., None]
    # odd dark spots (gum, oil): small and sparse
    spots = noise(n, 90, 1)
    base *= (1 - 0.35 * np.clip((spots - 0.75) / 0.25, 0, 1))[..., None]
    save('paving_wucai', base)


def asphalt(n=1024):
    g = noise(n, 200, 2)
    m = noise(n, 8, 4)
    v = 0.085 + 0.018 * g + 0.012 * m
    stones = np.clip((noise(n, 120, 1) - 0.55) / 0.45, 0, 1)
    v = v + 0.06 * stones
    rgb = np.stack([v * 1.02, v, v * 0.97], -1)
    save('asphalt', rgb)


def grass(n=1024):
    blades = noise(n, 260, 2)
    clump = noise(n, 14, 3)
    bare = np.clip((noise(n, 4, 3) - 0.35) / 0.4, 0, 1) * 0.35
    g = np.stack([0.055 + 0.03 * clump, 0.12 + 0.05 * clump + 0.04 * blades, 0.028 + 0.012 * clump], -1)
    dry = np.stack([0.20, 0.16, 0.08], -1) * np.ones((n, n, 1))
    yel = np.clip(noise(n, 6, 3) * 0.6 + 0.2, 0, 1)[..., None] * 0.3
    g = g * (1 - yel) + np.array((0.16, 0.17, 0.05)) * yel
    soil = np.stack([0.14, 0.10, 0.07], -1) * (1 + 0.2 * blades[..., None])
    rgb = g * (1 - bare[..., None]) + soil * bare[..., None]
    rgb *= (1 + 0.25 * blades)[..., None]
    rgb = rgb * 0.97 + dry * 0.03
    save('grass', rgb)


def soil(n=1024):
    a = noise(n, 60, 3)
    b = noise(n, 5, 3)
    leaves = np.clip((noise(n, 70, 1) - 0.5) / 0.5, 0, 1)
    rgb = np.stack([0.13 + 0.03 * a, 0.095 + 0.02 * a, 0.065 + 0.015 * a], -1) * (1 + 0.15 * b[..., None])
    rgb = rgb * (1 - 0.5 * leaves[..., None]) + np.array((0.12, 0.14, 0.04)) * 0.5 * leaves[..., None]
    save('soil', rgb)


def granite(n=1024):
    a = noise(n, 300, 1)
    b = noise(n, 20, 3)
    sp = np.clip((noise(n, 400, 1) - 0.4) / 0.6, 0, 1)
    v = 0.36 + 0.04 * b + 0.05 * a - 0.15 * sp
    rgb = np.stack([v, v * 0.98, v * 0.95], -1)
    save('granite', rgb)


if __name__ == '__main__':
    paving()
    asphalt()
    grass()
    soil()
    granite()


# ---------------------------------------------------------------- foliage cards (RGBA, 2 x 2 atlas)
# Each quarter is one cluster of leaves seen face-on; trees.py maps leaf cards onto a random quarter.
from PIL import ImageDraw, ImageFilter


def _srgb(c):
    return tuple(int(255 * float(lin2srgb(np.array(v)))) for v in c)


def _leaf(d, cx, cy, ang, L, W, col, r):
    """Ovate leaf blade polygon, tip toward ang."""
    pts = []
    for k in range(17):
        t = k / 16
        w = W * math.sin(math.pi * t) ** 0.8 * (1 - 0.25 * t)
        pts.append((t * L, w))
    pts += [(t, -w) for t, w in pts[::-1]]
    ca, sa = math.cos(ang), math.sin(ang)
    d.polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts], fill=col)


def _shade(base, r, lo=0.65, hi=1.25):
    k = lo + (hi - lo) * r.random()
    return tuple(int(min(255, c * k)) for c in base) + (255,)


def foliage(name, kind, n=1024, seed=5):
    import random
    r = random.Random(seed)
    S = 2                                         # supersample
    big = Image.new('RGBA', (n * S, n * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    q = n * S // 2
    for qi in range(4):
        ox, oy = (qi % 2) * q, (qi // 2) * q
        c = (ox + q / 2, oy + q / 2)
        if kind == 'pinnate':                     # 国槐 / 白蜡: compound leaves with small leaflets
            base = _srgb((0.06, 0.13, 0.035))
            twig = _srgb((0.10, 0.08, 0.05))
            for _ in range(14):
                a = r.uniform(0, 2 * math.pi)
                L = q * r.uniform(0.26, 0.44)
                x0, y0 = c[0] + r.uniform(-0.08, 0.08) * q, c[1] + r.uniform(-0.08, 0.08) * q
                x1, y1 = x0 + L * math.cos(a), y0 + L * math.sin(a)
                d.line([(x0, y0), (x1, y1)], fill=twig + (255,), width=max(2, S * 2))
                m = r.randint(5, 7)
                for k in range(m):
                    t = (k + 0.6) / (m + 0.3)
                    px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    for s in (-1, 1):
                        _leaf(d, px, py, a + s * r.uniform(0.9, 1.3), q * 0.075, q * 0.022, _shade(base, r), r)
                _leaf(d, x1, y1, a, q * 0.08, q * 0.024, _shade(base, r), r)
        elif kind in ('huai', 'purple'):          # 五城路 (owner 2026-12-23): light, airy sprays with the sun coming through;
            # 'purple' = the purple-red leaved small trees between them, a few green leaves among them
            base = _srgb((0.13, 0.245, 0.048) if kind == 'huai' else (0.105, 0.030, 0.034))
            other = _srgb((0.215, 0.34, 0.075) if kind == 'huai' else (0.21, 0.052, 0.050))
            twig = _srgb((0.10, 0.085, 0.05) if kind == 'huai' else (0.07, 0.035, 0.03))
            for _ in range(13):
                a = r.uniform(0, 2 * math.pi)
                L = q * r.uniform(0.22, 0.38)
                x0, y0 = c[0] + r.uniform(-0.07, 0.07) * q, c[1] + r.uniform(-0.07, 0.07) * q
                x1, y1 = x0 + L * math.cos(a), y0 + L * math.sin(a)
                d.line([(x0, y0), (x1, y1)], fill=twig + (255,), width=max(2, S))
                col = other if r.random() < 0.3 else base
                m = r.randint(6, 8)
                for k in range(m):
                    t = (k + 0.6) / (m + 0.3)
                    px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    for s in (-1, 1):
                        _leaf(d, px, py, a + s * r.uniform(0.85, 1.25), q * 0.068, q * (0.021 if kind == 'huai' else 0.027),
                              _shade(col, r), r)
                _leaf(d, x1, y1, a, q * 0.07, q * 0.024, _shade(col, r), r)
        elif kind == 'fan':                       # 银杏: fan-shaped leaves
            base = _srgb((0.16, 0.20, 0.03))
            for _ in range(70):
                a = r.uniform(0, 2 * math.pi)
                rr = q * 0.40 * math.sqrt(r.random())
                x, y = c[0] + rr * math.cos(a), c[1] + rr * math.sin(a)
                L = q * r.uniform(0.07, 0.1)
                b = r.uniform(0, 2 * math.pi)
                d.line([(x, y), (x + L * 0.6 * math.cos(b), y + L * 0.6 * math.sin(b))], fill=(60, 60, 30, 255), width=S)
                d.pieslice([x + L * 0.6 * math.cos(b) - L, y + L * 0.6 * math.sin(b) - L,
                            x + L * 0.6 * math.cos(b) + L, y + L * 0.6 * math.sin(b) + L],
                           math.degrees(b) - 40, math.degrees(b) + 40, fill=_shade(base, r, 0.7, 1.3))
        elif kind == 'needle':                    # 雪松: tufts of short needles on drooping twigs
            base = _srgb((0.035, 0.075, 0.055))
            twig = _srgb((0.10, 0.08, 0.06)) + (255,)
            for _ in range(8):
                a = r.uniform(-0.4, 0.4) + (0 if r.random() < 0.5 else math.pi)
                x0, y0 = c[0] - 0.42 * q * math.cos(a), c[1] - 0.1 * q + r.uniform(-0.25, 0.25) * q
                pts = [(x0 + 0.84 * q * t * math.cos(a), y0 + 0.84 * q * t * math.sin(a) + 0.12 * q * t * t)
                       for t in np.linspace(0, 1, 12)]
                d.line(pts, fill=twig, width=S * 2)
                for (px, py) in pts[1:]:
                    for _ in range(4):
                        tx, ty = px + r.uniform(-0.05, 0.05) * q, py + r.uniform(-0.04, 0.06) * q
                        col = _shade(base, r, 0.75, 1.5)
                        for _ in range(28):
                            b = r.uniform(0, 2 * math.pi)
                            L = q * r.uniform(0.025, 0.05)
                            d.line([(tx, ty), (tx + L * math.cos(b), ty + L * math.sin(b))], fill=col, width=S + 1)
        elif kind == 'bamboo':                    # 竹: drooping sprays of long narrow leaves on thin twigs
            base = _srgb((0.07, 0.13, 0.03))
            twig = _srgb((0.12, 0.14, 0.05)) + (255,)
            for _ in range(7):
                a = r.uniform(0.25, 0.75) * math.pi + r.uniform(-0.3, 0.3)    # pointing down-ish (image y down)
                x0, y0 = c[0] + r.uniform(-0.25, 0.25) * q, oy + q * r.uniform(0.08, 0.3)
                L = q * r.uniform(0.3, 0.45)
                x1, y1 = x0 + L * math.cos(a), y0 + L * math.sin(a)
                d.line([(x0, y0), (x1, y1)], fill=twig, width=S + 1)
                for k in range(r.randint(4, 7)):
                    t = r.uniform(0.25, 1.0)
                    px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    b = a + r.uniform(-0.7, 0.7)
                    _leaf(d, px, py, b, q * r.uniform(0.13, 0.2), q * 0.017, _shade(base, r, 0.65, 1.35), r)
        elif kind in ('box', 'boxy'):             # clipped 小叶黄杨 / 金叶女贞: a dense mat of tiny leaves
            base = _srgb((0.04, 0.085, 0.022) if kind == 'box' else (0.20, 0.19, 0.03))
            tip = _srgb((0.11, 0.17, 0.035) if kind == 'box' else (0.36, 0.30, 0.04))
            for _ in range(1400):
                x, y = c[0] + r.uniform(-0.47, 0.47) * q, c[1] + r.uniform(-0.47, 0.47) * q
                if ((abs(x - c[0]) / (0.47 * q)) ** 4 + (abs(y - c[1]) / (0.47 * q)) ** 4) > r.uniform(0.55, 1.0):
                    continue                      # ragged rounded-square outline
                col = _shade(tip if r.random() < 0.16 else base, r, 0.55, 1.3)
                _leaf(d, x, y, r.uniform(0, 2 * math.pi), q * r.uniform(0.03, 0.045), q * 0.017, col, r)
        elif kind == 'blossom':                   # 樱花 in full bloom (owner photos 2026-12-20, east end of the
            # 教学楼): thin dark twigs carrying dense clusters of five-petal flowers, pale pink to white with a
            # deeper pink eye; a few small bronze young leaves
            twig = (78, 54, 50, 255)
            pinks = [(242, 156, 194), (236, 140, 184), (247, 178, 208), (230, 132, 176), (251, 200, 222)]
            spots = []
            for _ in range(4):                    # twigs across the card; flower clusters all along them
                a = r.uniform(0, 2 * math.pi)
                L = q * r.uniform(0.55, 0.8)
                x0, y0 = c[0] - 0.5 * L * math.cos(a) + r.uniform(-0.1, 0.1) * q, \
                    c[1] - 0.5 * L * math.sin(a) + r.uniform(-0.1, 0.1) * q
                x1, y1 = x0 + L * math.cos(a), y0 + L * math.sin(a)
                d.line([(x0, y0), (x1, y1)], fill=twig, width=S * 2)
                for _k in range(r.randint(6, 9)):
                    t = r.uniform(0.0, 1.0)
                    spots.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            for _ in range(6):                    # a few young bronze leaves
                x, y = r.choice(spots)
                _leaf(d, x + r.uniform(-0.05, 0.05) * q, y + r.uniform(-0.05, 0.05) * q, r.uniform(0, 2 * math.pi),
                      q * 0.08, q * 0.03, _shade((118, 74, 52), r, 0.8, 1.2), r)
            for sx, sy in spots:
                for _ in range(r.randint(5, 10)):
                    x, y = sx + r.gauss(0, 0.05) * q, sy + r.gauss(0, 0.05) * q
                    if abs(x - c[0]) > 0.46 * q or abs(y - c[1]) > 0.46 * q:
                        continue
                    R_ = q * r.uniform(0.034, 0.05)
                    col = r.choice(pinks)
                    k = r.uniform(0.88, 1.03)
                    col = tuple(int(min(255, v * k)) for v in col) + (255,)
                    b0 = r.uniform(0, 2 * math.pi)
                    for p_ in range(5):           # five round petals round the eye
                        b = b0 + p_ * 2 * math.pi / 5
                        px, py = x + R_ * 0.55 * math.cos(b), y + R_ * 0.55 * math.sin(b)
                        d.ellipse([px - R_ * 0.52, py - R_ * 0.52, px + R_ * 0.52, py + R_ * 0.52], fill=col)
                    e = R_ * 0.26
                    d.ellipse([x - e, y - e, x + e, y + e], fill=(200, 104, 140, 255))
        else:                                     # 'small': dense small leaves (privet / boxwood shrubs)
            base = _srgb((0.05, 0.11, 0.03))
            for _ in range(260):
                a = r.uniform(0, 2 * math.pi)
                rr = q * 0.45 * math.sqrt(r.random())
                _leaf(d, c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), r.uniform(0, 2 * math.pi),
                      q * 0.05, q * 0.022, _shade(base, r, 0.6, 1.35), r)
    img = big.resize((n, n), Image.LANCZOS)
    a = np.asarray(img).astype(np.float32)
    # bleed colour into transparent texels so mip-maps do not fringe dark/white
    rgb, al = a[..., :3], a[..., 3:] / 255
    blur = np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)
    w = blur[..., 3:] / 255 + 1e-4
    fill = blur[..., :3] / w
    rgb = rgb * al + np.clip(fill, 0, 255) * (1 - al)
    out = np.concatenate([rgb, a[..., 3:]], -1).astype(np.uint8)
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray(out, 'RGBA').save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name)


def tile_block(n=1024):
    """Light grey ceramic block tiles, 300 x 150 mm in running bond, thin pale joints (the base walls and the
    stair walls at the east end of the 教学楼, owner photos 2026-12-20). The texture covers 1.2 m."""
    S = 1.2
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S
    y = (ys + 0.5) / n * S
    row = np.floor(y / 0.15).astype(int)
    xo = x + np.where(row % 2 == 1, 0.15, 0.0)
    col = np.floor(xo / 0.30).astype(int) % 4
    fx = xo / 0.30 - np.floor(xo / 0.30)
    fy = y / 0.15 - np.floor(y / 0.15)
    tone = np.random.default_rng(23).uniform(size=(8, 4))[row % 8, col]
    v = 0.40 + 0.05 * tone + 0.015 * noise(n, 30, 3)
    edge = np.minimum(np.minimum(fx, 1 - fx) * 0.30, np.minimum(fy, 1 - fy) * 0.15)
    v = v * (0.93 + 0.07 * np.clip(edge / 0.01, 0, 1))
    v = np.where(edge < 0.0035, 0.55, v)
    save('tile_block', np.stack([v * 0.99, v, v * 1.01], -1))


def tile_dorm(n=2048):
    """The big split-faced tiles of the buildings along 五城路 (refs/dorm/story_dorm2_front.jpg, refs/wucheng_road/), 400 x 200
    mm in running bond: warm light grey, every tile its own tone and its own rough face (shaded from above, as the sky lights a
    wall), deep dark joints, rain streaks and grime over it all. The texture covers 3.2 m. (Warmer than on the photos: these
    fronts lie in the shade all day and the blue sky light takes the warmth out again.)"""
    S = 3.2
    ys, xs = np.mgrid[0:n, 0:n]
    x, y = (xs + 0.5) / n * S, (ys + 0.5) / n * S
    row = np.floor(y / 0.20).astype(int)
    xo = x + np.where(row % 2 == 1, 0.20, 0.0)
    col = np.floor(xo / 0.40).astype(int) % 8
    fx, fy = xo / 0.40 - np.floor(xo / 0.40), y / 0.20 - np.floor(y / 0.20)
    g = np.random.default_rng(41)
    tone, hue, tilt = (g.uniform(-1, 1, size=(16, 8))[row % 16, col] for _ in range(3))
    ky, kx = np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n

    def noise(w):                                             # tileable, unit variance; w: weight over the cycles per tile
        f = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * w, s=(n, n))
        return f / f.std()
    k = np.sqrt(kx * kx + ky * ky)
    edge = np.minimum(np.minimum(fx, 1 - fx) * 0.40, np.minimum(fy, 1 - fy) * 0.20)
    edge = edge + 0.0012 * noise(np.exp(-((k - 90) / 50) ** 2))         # chipped, not ruled
    # height of the split face (mm): lumps, chips, fine grain; rounded off towards the joint
    ht = 1.5 * noise(np.exp(-((k - 26) / 16) ** 2)) + 0.9 * noise(np.exp(-((k - 75) / 40) ** 2)) + 0.28 * noise(np.exp(-((k - 260) / 130) ** 2))
    ht = ht * np.clip((edge - 0.006) / 0.03, 0.15, 1) + 5.0 * np.clip((edge - 0.005) / 0.010, 0, 1) ** 0.6
    mm = S * 1000 / n
    slope = (np.roll(ht, -1, 0) - np.roll(ht, 1, 0)) / (2 * mm)          # > 0: facing up, to the sky
    side = (np.roll(ht, -1, 1) - np.roll(ht, 1, 1)) / (2 * mm)
    v = 0.46 * (1 + 0.085 * tone + 0.03 * tilt * (fy - 0.5))
    v = v * np.clip(1 + 0.55 * np.clip(slope, -0.9, 0.7) + 0.12 * np.clip(side, -1, 1), 0.35, 1.35)
    v = v * (1 + 0.025 * noise(np.exp(-((k - 420) / 200) ** 2)))
    joint = np.clip((0.0065 - edge) / 0.0025, 0, 1)
    v = v * (1 - joint) + joint * (0.085 + 0.02 * noise(np.exp(-((k - 200) / 120) ** 2)))
    v = v * (1 - 0.30 * np.exp(-(((1 - fy) * 0.20 - 0.004) / 0.006) ** 2) * (1 - joint))   # dirt on the lower lip
    streak = noise(np.exp(-(ky / 2.2) ** 2) * np.exp(-((np.abs(kx) - 26) / 22) ** 2))        # rain, running down
    cloud = noise(np.exp(-((k - 3.5) / 2.0) ** 2))
    v = v * (1 - 0.055 * np.clip(streak, 0, 2.5) + 0.03 * cloud)
    grime = np.clip(0.5 + 0.35 * cloud + 0.35 * streak, 0, 1)
    warm = 0.075 + 0.014 * hue
    save('tile_dorm', np.clip(np.stack([v * (1.0 + warm), v * (0.985 + 0.004 * hue), v * (0.885 - 0.014 * hue - 0.02 * grime)], -1), 0, 1))
    # the pink ones of the 国际教育中心's middle (refs/dorm/story_wucheng_colonnade.jpg)
    save('tile_pink', np.clip(np.stack([v * 0.98, v * (0.63 - 0.02 * hue), v * (0.60 - 0.02 * grime)], -1), 0, 1))


def bark(n=512):
    ys, xs = np.mgrid[0:n, 0:n]
    fur = noise(n, 40, 3)
    v = 0.075 + 0.03 * fur + 0.02 * np.sin(xs / n * 2 * np.pi * 14 + 3 * noise(n, 6, 2))
    rgb = np.stack([v * 1.1, v, v * 0.85], -1)
    save('bark', rgb)


import math
if __name__ == '__main__':
    foliage('leaf_pinnate', 'pinnate', seed=5)
    foliage('leaf_fan', 'fan', seed=6)
    foliage('leaf_needle', 'needle', seed=7)
    foliage('leaf_small', 'small', seed=8)
    foliage('leaf_bamboo', 'bamboo', seed=9)
    foliage('leaf_box', 'box', n=512, seed=10)          # small cards: 512 px is enough
    foliage('leaf_boxy', 'boxy', n=512, seed=11)
    bark()
    foliage('leaf_blossom', 'blossom', seed=12)           # (after the others: the shared noise rng is unchanged)
    tile_block()
    foliage('leaf_huai', 'huai', seed=13)
    foliage('leaf_purple', 'purple', n=512, seed=14)
    tile_dorm()
