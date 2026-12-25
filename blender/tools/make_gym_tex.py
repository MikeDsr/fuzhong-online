"""Textures of the 体育馆's inside (blender/campus/gym_in.py) -> blender/campus/tex/gym_*.png

  python blender/tools/make_gym_tex.py [names]     (deterministic)

Sources: refs/gym_in/. Words copied from the photos: the stage screen's 「文颖理秀 量才择路 德厚品高 聚力育人」 (from_seats.jpg), the
school's name and badge on the north screen's red page (north_screen_curtains.jpg), 金陵体育 on the hoop's base
(north_screen_close.jpg). Left out: what belongs to one event (dates, class years, red cloth banners) and the small print of the
little hanging banners (not legible: they carry their pictures only).
"""
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
TEX = os.path.join(ROOT, 'blender', 'campus', 'tex')
F = 'C:/Windows/Fonts/'


def save(a, name):
    im = a if isinstance(a, Image.Image) else Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im.convert('RGB').save(os.path.join(TEX, f'{name}.png'), optimize=True)
    print(name, im.size)


def noise(n, k0, seed, ax=1.0):
    """Tileable smooth noise, unit variance; ax > 1 stretches it along x."""
    g = np.random.default_rng(seed)
    ky, kx = np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n * ax
    f = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * np.exp(-(np.sqrt(kx * kx + ky * ky) / k0) ** 2), s=(n, n))
    return f / f.std()


def wood(n=2048):
    """Court floor, 2.4 m: narrow maple boards laid along y, each its own tone and grain, satin varnish, tight joints."""
    r = np.random.default_rng(4)
    a = np.zeros((n, n, 3), np.float32)
    nb = 32                                                   # boards of 75 mm
    w = n // nb
    grain = np.stack([noise(n, 150, 10 + i, ax=.05).T for i in range(3)])
    soft = noise(n, 5, 20)
    fine = noise(n, 700, 21, ax=.10).T
    for i in range(nb):
        cuts = np.sort(r.integers(0, n, 2))
        if (cuts[1] - cuts[0]) < 300 or cuts[1] - cuts[0] > n - 300:
            cuts = np.array([(i * 397) % 900, (i * 397) % 900 + 1024])
        for seg in range(2):
            ys = np.arange(cuts[0], cuts[1]) if seg == 0 else np.r_[np.arange(cuts[1], n), np.arange(0, cuts[0])]
            t = r.normal(0, 1)
            base = np.array([203, 160, 108]) * (1 + .035 * t) + np.array([0, -1.5, -4]) * r.normal()
            g = grain[r.integers(0, 3)][:, (i * 53) % (n - w):(i * 53) % (n - w) + w][ys]
            a[ys, i * w:(i + 1) * w] = base * (1 + .030 * g + .018 * fine[ys, i * w:(i + 1) * w])[..., None]
        for c in cuts:
            a[c % n:(c + 2) % n or None, i * w:(i + 1) * w] *= .66
        a[:, i * w] *= .70
        a[:, i * w + 1] *= .90
    a *= (1 + .018 * soft)[..., None]
    save(a, 'gym_wood')


def green(n=1024):
    """The green sports floor round the courts, 2 m: a rolled PVC surface, fine grain, faint scuffs."""
    r = np.random.default_rng(7)
    a = np.zeros((n, n, 3), np.float32)
    a[:] = (52, 134, 106)
    v = .012 * noise(n, 330, 1) + .016 * noise(n, 8, 2) + .010 * noise(n, 60, 3)
    a *= (1 + v)[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    s = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(s)
    for _ in range(70):
        x, y, t, L = r.uniform(0, n), r.uniform(0, n), r.uniform(0, 6.28), r.uniform(8, 60)
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                d.line([(x + ox, y + oy), (x + ox + L * math.cos(t), y + oy + L * math.sin(t))], fill=int(r.uniform(10, 34)), width=int(r.integers(1, 3)))
    s = s.filter(ImageFilter.GaussianBlur(.8))
    im.paste((26, 62, 52), (0, 0), s)
    save(im, 'gym_green')


def acoustic(n=1024):
    """Wall panels, 1.2 m: light grey boards with fine horizontal grooves (north_screen_close.jpg), butt joints."""
    y = np.arange(n)
    p = n / 48                                                # grooves 25 mm apart
    u = (y % p) / p
    prof = np.where(u < .16, .60, np.where(u < .26, .86, np.where(u > .93, 1.05, 1.0)))
    a = np.ones((n, n, 3), np.float32) * np.array([176, 171, 160])
    a *= prof[:, None, None]
    a *= (1 + .012 * noise(n, 300, 5) + .012 * noise(n, 6, 6))[..., None]
    a[:, :2] *= .74
    save(a, 'gym_acou')


def plaster(n=1024):
    """Painted board above the stand and round the booths, 2.4 m."""
    a = np.ones((n, n, 3), np.float32) * np.array([188, 185, 176])
    a *= (1 + .014 * noise(n, 240, 8) + .018 * noise(n, 5, 9))[..., None]
    a[:, :2] *= .80
    a[:2, :] *= .84
    save(a, 'gym_board')


def tile(n=1024):
    """Entrance hall, 1.6 m: brown polished tiles 0.8 m (entrance_steps.jpg)."""
    r = np.random.default_rng(3)
    a = np.zeros((n, n, 3), np.float32)
    q = n // 2
    for i in range(2):
        for j in range(2):
            a[i * q:(i + 1) * q, j * q:(j + 1) * q] = np.array([112, 82, 60]) * r.uniform(.95, 1.05)
    a *= (1 + .022 * noise(n, 14, 1) + .028 * noise(n, 60, 2) + .020 * noise(n, 300, 3))[..., None]
    y, x = np.mgrid[0:n, 0:n]
    d = np.minimum(np.minimum(x % q, q - 1 - x % q), np.minimum(y % q, q - 1 - y % q))
    a[d < 1.5] = (52, 42, 34)
    save(a, 'gym_tile')


def split(n=1024):
    """Tiles beside the entrance, 1.2 m: light grey-brown, brick bond, dark joints (entrance_steps.jpg)."""
    r = np.random.default_rng(6)
    a = np.zeros((n, n, 3), np.float32)
    a[:] = (58, 54, 50)
    rows, cols = 12, 4
    h, w = n / rows, n / cols
    for i in range(rows):
        for j in range(-1, cols + 1):
            x0 = (j + (i % 2) * .5) * w
            v = np.array([176, 166, 154]) * r.uniform(.90, 1.06) if 0 <= x0 < n else None
            y0, y1 = int(i * h + 3), int((i + 1) * h - 3)
            for ox in (-n, 0, n):
                xa, xb = int(x0 + ox + 3), int(x0 + ox + w - 3)
                xa, xb = max(xa, 0), min(xb, n)
                if xb > xa and v is not None:
                    a[y0:y1, xa:xb] = v
    a *= (1 + .035 * noise(n, 200, 4) + .03 * noise(n, 30, 5))[..., None]
    save(a, 'gym_split')


def brick(n=1024):
    """Outside walls, 1.2 m: deep red facing bricks 240 x 60 in running bond, the bed joints showing as fine lines (gym_bridge_nw.png, B_2m01.jpg)."""
    r = np.random.default_rng(12)
    a = np.zeros((n, n, 3), np.float32)
    a[:] = (100, 60, 55)
    rows, cols = 20, 5
    h, w = n / rows, n / cols
    for i in range(rows):
        for j in range(cols):
            x0 = (j + (i % 2) * .5) * w
            v = np.array([139, 62, 55]) * r.uniform(.94, 1.06) * np.array([1, r.uniform(.97, 1.04), r.uniform(.96, 1.05)])
            y0, y1 = int(i * h + 3), int((i + 1) * h - 3)
            for ox in (0, -n):
                xa, xb = max(int(x0 + ox + 1), 0), min(int(x0 + ox + w - 1), n)
                if xb > xa:
                    a[y0:y1, xa:xb] = v
    a *= (1 + .030 * noise(n, 260, 14) + .035 * noise(n, 7, 15))[..., None]
    save(a, 'gym_brick')


def fit(font, text, width):
    s = 10
    while ImageFont.truetype(font, s + 4).getlength(text) < width:
        s += 4
    return ImageFont.truetype(font, s)


def badge(size, colour=None):
    im = Image.open(os.path.join(ROOT, 'web', 'public', 'assets', 'ui', 'badge.png')).convert('RGBA').resize((size, size), Image.LANCZOS)
    m = Image.new('L', (size * 4, size * 4), 0)                 # (its corners are white)
    ImageDraw.Draw(m).ellipse([8, 8, size * 4 - 8, size * 4 - 8], fill=255)
    im.putalpha(m.resize((size, size), Image.LANCZOS))
    return im


def glow_text(im, xy, text, font, fill, shadow=(120, 10, 0)):
    s = Image.new('L', im.size, 0)
    ImageDraw.Draw(s).text((xy[0] + 5, xy[1] + 7), text, font=font, fill=170)
    im.paste(shadow, (0, 0), s.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(im).text(xy, text, font=font, fill=fill)


def stage_screen(W=2048, H=1000):
    """The stage's LED wall (from_seats.jpg): red, the four phrases in gold brush letters, an open shining book, hills."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W, y / H
    a = np.zeros((H, W, 3), np.float32)
    a[:] = (222, 52, 30)
    a += (np.exp(-((u - .42) ** 2 / .10 + (v + .02) ** 2 / .03))[..., None]) * np.array([20, 60, 40])
    a -= (np.clip(v - .55, 0, 1) * 60 + (np.abs(u - .5) * 2) ** 3 * 34)[..., None] * np.array([1, .5, .5])
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))

    def ridge(pts, col, blur=1.2, alpha=255):
        m = Image.new('L', (W, H), 0)
        xs = np.linspace(0, W, 200)
        ys = np.interp(xs, [p[0] * W for p in pts], [p[1] * H for p in pts])
        k = np.ones(13) / 13
        ys = np.convolve(np.pad(ys, 6, 'edge'), k, 'valid')
        ImageDraw.Draw(m).polygon([(0, H), *zip(xs, ys), (W, H)], fill=alpha)
        im.paste(col, (0, 0), m.filter(ImageFilter.GaussianBlur(blur)))
    ridge([(0, .55), (.10, .50), (.20, .66), (.36, .74), (.55, .73), (.72, .58), (.84, .62), (1, .52)], (238, 128, 84))
    ridge([(0, .64), (.12, .62), (.24, .73), (.45, .79), (.62, .74), (.80, .66), (1, .62)], (247, 178, 128))
    ridge([(0, .74), (.15, .72), (.35, .80), (.60, .80), (.82, .73), (1, .72)], (224, 78, 48))
    g = np.exp(-((u - .37) ** 2 / .028 + (v - .72) ** 2 / .010))[..., None]
    b = np.asarray(im, np.float32)
    b = b + (np.array([255, 244, 214]) - b) * np.clip(g * 1.15, 0, 1)
    im = Image.fromarray(np.clip(b, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    cx, cy = .37 * W, .845 * H                                # the open book
    for k, (c, o) in enumerate((((176, 40, 24), 26), ((232, 120, 62), 14), ((255, 214, 168), 5), ((255, 244, 226), 0))):
        for s in (-1, 1):
            t = np.linspace(0, 1, 40)
            top = [(cx + s * p * .30 * W, cy + o - 62 * math.sin(math.pi * min(p * 1.25, 1)) * (1 - .35 * p) - 40 * p) for p in t]
            bot = [(cx + s * p * .30 * W, cy + o + 46 - 52 * math.sin(math.pi * min(p * 1.25, 1)) * (1 - .4 * p) - 46 * p) for p in t[::-1]]
            d.polygon(top + bot, fill=c)
    d.line([(cx, cy - 4), (cx, cy + 44)], fill=(190, 80, 44), width=4)
    gold = (255, 226, 178)
    for (bx, by, sc) in ((.050, .60, 1.0), (.875, .36, 1.2)):  # bamboo: a jointed stem, slim leaves in twos and threes up it
        for k in range(6):
            p, q = (bx * W + 5 * k * sc, by * H - 26 * k * sc), (bx * W + 5 * (k + .86) * sc, by * H - 26 * (k + .86) * sc)
            d.line([p, q], fill=gold, width=6)
        for k, ang, L in ((2, -2.75, 84), (2, 2.95, 66), (3, -.42, 92), (3, .02, 70), (4, -2.5, 80), (5, -.80, 88), (5, -.30, 74), (6, -2.05, 82), (6, -1.35, 70)):
            p0 = np.array([bx * W + 5 * k * sc, by * H - 26 * k * sc])
            e = p0 + np.array([math.cos(ang), math.sin(ang)]) * L * sc
            nn = np.array([-math.sin(ang), math.cos(ang)]) * 5.5 * sc
            m = p0 * .62 + e * .38
            d.polygon([tuple(p0), tuple(m + nn), tuple(e), tuple(m - nn)], fill=gold)
    px, py = .735 * W, .40 * H                                # compasses and set square
    for q in ((px - 118, py + 200), (px + 16, py + 220)):
        d.line([(px, py), q], fill=(255, 236, 204), width=11)
    d.ellipse([px - 17, py - 17, px + 17, py + 17], outline=(255, 236, 204), width=8)
    d.line([(px - 66, py + 112), (px + 40, py + 78)], fill=(255, 236, 204), width=5)
    tr = [(px + 60, py + 190), (px + 246, py + 66), (px + 196, py + 214)]
    d.line(tr + [tr[0], tr[1]], fill=(255, 236, 204), width=12, joint='curve')
    d.ellipse([px + 20, py - 80, px + 200, py + 60], outline=(236, 116, 84), width=3)
    sy = ImageFont.truetype(F + 'times.ttf', 84)
    for t, p in (('π', (.80, .285)), ('Σ', (.895, .35)), ('∞', (.625, .48))):
        d.text((p[0] * W, p[1] * H), t, font=sy, fill=(250, 176, 128))
    f = fit(F + 'STXINGKA.TTF', '文颖理秀 量才择路', .52 * W)
    glow_text(im, (.165 * W, .165 * H), '文颖理秀 量才择路', f, (255, 238, 190))
    glow_text(im, (.150 * W, .335 * H), '德厚品高 聚力育人', f, (255, 238, 190))
    bd = badge(130)
    im.paste(bd, (int(.028 * W), int(.055 * H)), bd)
    save(im, 'gym_led_stage')


def north_screen(W=2048, H=1060):
    """The big screen on the north wall: the school's red page (north_screen_curtains.jpg) without the event's words. The gate
    in it is a flat drawing of the school's own gate (tiled roof, white wall)."""
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    u, v = x / W, y / H
    a = np.zeros((H, W, 3), np.float32)
    a[:] = (226, 6, 34)
    a *= (1 - .16 * v - .10 * (u - .45) ** 2)[..., None]
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    # the gate, pale pink into the red
    g = Image.new('L', (W, H), 0)
    q = ImageDraw.Draw(g)
    X, Y = .60 * W, .50 * H

    def roof(x0, x1, yb, h, al):
        w = x1 - x0
        q.polygon([(x0 - 34, yb - 10), (x0 + .07 * w, yb - h * .55), (x0 + .14 * w, yb - h), (x1 - .14 * w, yb - h), (x1 - .07 * w, yb - h * .55), (x1 + 34, yb - 10), (x1, yb), (x0, yb)], fill=al)
        for i in range(int(w / 15)):
            xx = x0 + i * 15
            t = xx + (x0 + w / 2 - xx) * .16
            q.line([(xx, yb), (t, yb - h * .94)], fill=al - 46, width=3)
        q.rectangle([x0 + .13 * w, yb - h - 9, x1 - .13 * w, yb - h + 3], fill=al + 30)
    roof(X + 60, W + 90, Y + 40, 120, 120)
    roof(X - 20, X + 250, Y + 110, 74, 130)
    q.rectangle([X, Y + 110, X + 226, Y + 300], fill=112)
    q.rectangle([X + 90, Y + 40, W, Y + 120], fill=140)
    for i in range(4):
        q.rectangle([X + 226 + i * 176, Y + 120, X + 262 + i * 176, Y + 330], fill=150)
    for i in range(3):
        for j in range(2):
            q.rectangle([X + 26 + i * 66, Y + 140 + j * 66, X + 64 + i * 66, Y + 180 + j * 66], fill=60)
    im.paste((255, 186, 200), (0, 0), g.filter(ImageFilter.GaussianBlur(.8)))
    # the light sweep at the foot: orange into white, a white rim
    xs = np.linspace(0, W, 240)
    ys = H * (.70 + .055 * np.sin(np.clip(xs / W * 1.7, 0, 1.57)) - .30 * np.clip(xs / W - .52, 0, 1) ** 1.35)
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).polygon([(0, H), *zip(xs, ys), (W, H)], fill=255)
    sweep = np.zeros((H, W, 3), np.float32)
    t = np.clip((u - .05) / .75, 0, 1)[..., None]
    lo, hi = np.array([240, 74, 32]), np.array([255, 250, 238])
    mid = np.array([255, 176, 92])
    sweep[:] = np.where(t < .5, lo + (mid - lo) * t * 2, mid + (hi - mid) * (t * 2 - 1))
    im.paste(Image.fromarray(np.clip(sweep, 0, 255).astype(np.uint8)), (0, 0), m.filter(ImageFilter.GaussianBlur(1)))
    d = ImageDraw.Draw(im)
    d.line(list(zip(xs, ys)), fill=(255, 236, 226), width=9)
    bx, by = .50 * W, .865 * H                                # the blue book
    d.polygon([(bx, by + 34), (bx + 60, by - 40), (bx + 120, by - 34), (bx + 170, by - 78), (bx + 186, by - 12), (bx + 120, by + 24), (bx + 70, by + 20)], fill=(16, 146, 214))
    d.line([(bx, by + 34), (bx + 70, by + 20), (bx + 120, by + 24), (bx + 186, by - 12)], fill=(236, 250, 255), width=5)
    bd = badge(150)
    ring = Image.new('L', bd.size, 0)
    ImageDraw.Draw(ring).ellipse([0, 0, 149, 149], fill=255)
    im.paste((255, 255, 255), (int(.052 * W), int(.075 * H)), ring)
    im.paste(bd, (int(.052 * W), int(.075 * H)), bd)
    f = fit(F + 'STXINGKA.TTF', '西北师大附中', .215 * W)
    d.text((.133 * W, .085 * H), '西北师大附中', font=f, fill=(255, 250, 248))
    d.line([(.133 * W, .198 * H), (.35 * W, .198 * H)], fill=(255, 235, 232), width=4)
    f = fit(F + 'STZHONGS.TTF', '西北师大附中', .50 * W)
    glow_text(im, (.25 * W, .345 * H), '西北师大附中', f, (255, 240, 196), (120, 0, 20))
    save(im, 'gym_led_north')


def banners(n=5, w=256, h=768):
    """The little cloth banners on the wire along the north wall: teal, yellow, blue, red, light blue; brushed colours at the foot.
    Their verses cannot be read in the photos, so they are left out."""
    im = Image.new('RGB', (w * n, h))
    cols = [((44, 150, 190), (90, 200, 210), (246, 236, 200)), ((240, 180, 44), (90, 170, 90), (230, 84, 40)), ((26, 92, 176), (70, 190, 190), (236, 110, 130)),
            ((206, 30, 84), (250, 150, 60), (250, 210, 90)), ((74, 150, 214), (150, 210, 236), (250, 250, 250))]
    for i, (c, c2, c3) in enumerate(cols):
        y, x = np.mgrid[0:h, 0:w].astype(np.float32)
        a = np.ones((h, w, 3), np.float32) * np.array(c)
        s1 = noise(1024, 5, 40 + i, ax=.7)[:h, :w]
        s2 = noise(1024, 9, 60 + i, ax=.5)[:h, :w]
        t = np.clip((y / h - .66) * 5 + s1 * .8, 0, 1)[..., None]
        a = a + (np.array(c2) - a) * t
        t = np.clip((y / h - .80) * 6 + s2 * .9, 0, 1)[..., None]
        a = a + (np.array(c3) - a) * t
        t = np.clip((.10 - y / h) * 14 + s2 * .5, 0, 1)[..., None]
        a = a + (np.array(c2) - a) * t * .7
        im.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)), (i * w, 0))
    save(im, 'gym_banners')


def hoop_pad(W=512, H=512):
    """Front of the hoop's padded base: navy, 金陵体育 (legible in north_screen_close.jpg)."""
    im = Image.new('RGB', (W, H), (20, 28, 62))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(F + 'msyhbd.ttc', 78)
    d.text((W / 2 - f.getlength('金陵体育') / 2, 182), '金陵体育', font=f, fill=(238, 240, 246))
    f = ImageFont.truetype(F + 'arialbd.ttf', 33)
    d.text((W / 2 - f.getlength('JINLING SPORTS') / 2, 286), 'JINLING SPORTS', font=f, fill=(238, 240, 246))
    save(im, 'gym_hoop')


if __name__ == '__main__':
    import sys
    fns = {f.__name__: f for f in (wood, green, acoustic, plaster, tile, split, brick, stage_screen, north_screen, banners, hoop_pad)}
    for k in sys.argv[1:] or fns:                             # (names of the ones to redo)
        fns[k]()
