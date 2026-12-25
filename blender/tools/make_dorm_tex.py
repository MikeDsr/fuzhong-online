"""Textures of the dormitories' inside (blender/campus/dorm_in.py) -> blender/campus/tex/dorm_*.png

  python blender/tools/make_dorm_tex.py            (deterministic)

Sources: refs/dorm/story_corridor.jpg, refs/dorm/vlog_sheet_*.jpg. The only words are 管道井 (legible on the shaft doors)
and the bed numbers (2 and 3 are seen; 1 and 4 follow). The corridor's framed pictures cannot be made out: soft, wordless
landscapes stand in for them (GUESS).
"""
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
TEX = os.path.join(ROOT, 'blender', 'campus', 'tex')


def save(a, name):
    im = a if isinstance(a, Image.Image) else Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    im.save(os.path.join(TEX, f'{name}.png'), optimize=True)
    print(name, im.size)


def noise(n, k0, seed):
    """Tileable smooth noise, unit variance, features of about n / k0 pixels."""
    g = np.random.default_rng(seed)
    ky, kx = np.fft.fftfreq(n)[:, None] * n, np.fft.rfftfreq(n)[None] * n
    f = np.fft.irfft2(np.fft.rfft2(g.standard_normal((n, n))) * np.exp(-(np.sqrt(kx * kx + ky * ky) / k0) ** 2), s=(n, n))
    return f / f.std()


def tiles(name, n, cells, base, tone, joint, jw, cloud, seed):
    """Polished square tiles, cells x cells in the picture, thin joints."""
    r = np.random.default_rng(seed)
    q = n // cells
    a = np.zeros((n, n, 3), np.float32)
    a[:] = base
    t = r.uniform(-1, 1, (cells, cells))
    a *= (1 + tone * np.kron(t, np.ones((q, q))))[..., None]
    a += (noise(n, 9, seed) * cloud + noise(n, 46, seed + 1) * cloud * 0.5 + r.standard_normal((n, n)) * 1.0)[..., None]
    y, x = np.mgrid[0:n, 0:n]
    d = np.minimum(np.minimum(x % q, q - 1 - x % q), np.minimum(y % q, q - 1 - y % q))
    a = np.where((d < jw)[..., None], np.array(joint, np.float32), a)
    a *= (0.94 + 0.06 * np.clip((d - jw) / 3, 0, 1))[..., None]
    save(a, name)


def stone(n=1024):
    """Stacked-stone wall tiles: flat strips 2-3.5 cm high, 8-28 cm long, dark to mid grey, each with its own streaks and a
    lit upper edge. The picture covers 1.25 m; the tiles (0.6 m wide) show as straight joints."""
    R = random.Random(31)
    a = np.zeros((n, n), np.float32)
    streak = np.asarray(Image.fromarray(noise(n, 60, 5).astype(np.float32)).resize((n * 6, n), Image.BICUBIC))[:, :n]
    y = 0
    rows = []
    while y < n:
        h = R.choice((16, 20, 24, 28))
        if n - (y + h) < 14:
            h = n - y
        rows.append((y, h))
        y += h
    for y, h in rows:
        for t0 in (0, n // 2):                                 # a tile is half the picture wide
            x = t0
            while x < t0 + n // 2:
                w = R.randint(45, 170)
                if t0 + n // 2 - (x + w) < 45:
                    w = t0 + n // 2 - x
                v = R.choice((58, 64, 72, 80, 90, 102, 116, 134)) * R.uniform(0.92, 1.08)
                a[y:y + h, x:x + w] = v
                a[y:y + 2, x:x + w] = v * 1.28                  # catches the light
                a[y + h - 3:y + h, x:x + w] = v * 0.42           # the shadow below it
                a[y:y + h, x:x + 2] = v * 0.62
                x += w
    a *= 1 + 0.10 * streak + 0.05 * noise(n, 200, 8)
    for x in (0, n // 2):
        a[:, x:x + 2] = 38
    save(np.stack([a * 1.005, a, a * 0.985], -1), 'dorm_stone')


def shaft_sign():
    im = Image.new('RGB', (384, 208), (176, 26, 24))
    d = ImageDraw.Draw(im)
    d.text((192, 104), '管道井', font=ImageFont.truetype(r'C:\Windows\Fonts\simhei.ttf', 112), fill=(248, 240, 236), anchor='mm')
    save(im, 'dorm_shaft')


def numbers():
    im = Image.new('RGB', (512, 96), (238, 238, 234))
    d = ImageDraw.Draw(im)
    for i in range(4):
        d.rectangle([i * 128 + 5, 5, i * 128 + 122, 90], outline=(196, 40, 40), width=4)
        d.text((i * 128 + 64, 48), str(i + 1), font=ImageFont.truetype(r'C:\Windows\Fonts\arialbd.ttf', 66), fill=(30, 40, 90), anchor='mm')
    save(im, 'dorm_nums')


def badge():
    """The guard panel's badge: the school badge on the panel's blue."""
    b = Image.open(os.path.join(ROOT, 'web', 'public', 'assets', 'ui', 'badge.png')).convert('RGBA').resize((236, 236), Image.LANCZOS)
    im = Image.new('RGBA', (256, 256), (36, 96, 196, 255))
    m = Image.new('L', (944, 944), 0)                                  # the picture's corners are white: only the round badge
    ImageDraw.Draw(m).ellipse([6, 6, 937, 937], fill=255)
    b.putalpha(m.resize((236, 236), Image.LANCZOS))
    im.alpha_composite(b, (10, 10))
    save(im.convert('RGB'), 'dorm_badge')


def pictures():
    """Four wordless prints side by side (cells of 256 x 384): misty ink-wash mountains over water, painted with rough ridges
    and paper grain."""
    out = Image.new('RGB', (1024, 384), (226, 223, 214))
    pal = [((214, 220, 222), (62, 88, 100)), ((226, 214, 192), (92, 74, 58)), ((210, 220, 210), (48, 76, 62)), ((218, 212, 220), (70, 68, 92))]
    w, h, S = 208, 336, 3
    for i, (sky, ink) in enumerate(pal):
        r = np.random.default_rng(70 + i)
        W, H_ = w * S, h * S
        N = 1024
        wash, fine = noise(N, 7, 300 + i)[:H_, :W], noise(N, 120, 310 + i)[:H_, :W]
        a = np.array(sky, np.float32) * (1 + 0.05 * wash[..., None]) * np.linspace(1.03, 0.97, H_)[:, None, None]
        x = np.arange(W) / W
        yy = np.arange(H_)[:, None]
        for lev, dark, rough in ((0.36, 0.22, 0.10), (0.47, 0.38, 0.085), (0.58, 0.58, 0.07), (0.70, 0.86, 0.05)):
            y, amp, f = np.zeros(W), rough, 1.3
            for _ in range(8):                                 # a ridge: rougher and rougher detail on a few big peaks
                q = np.abs(((x * f + r.uniform(0, 9)) % 2) - 1)
                y += amp * (q if f < 6 else q + 0.3 * np.sin(x * f * 11 + r.uniform(0, 6)))
                amp *= 0.52
                f *= 1.93
            top = H_ * (lev + rough - y)
            d = yy - top[None]                                 # below the ridge: dark at the crest, lost in mist lower down
            k = np.clip(d / 2.5, 0, 1) * dark * (0.25 + 0.75 * np.exp(-np.clip(d, 0, None) / (H_ * 0.10)))
            k = np.clip(k * (1 + 0.28 * fine + 0.18 * wash), 0, 1)[..., None]
            a = a * (1 - k) + np.array(ink, np.float32) * k
        k = np.clip((yy / H_ - 0.80) / 0.2, 0, 1)[..., None] * 0.35      # water
        a = a * (1 - k) + np.array(ink, np.float32) * (1.4 + 0.12 * noise(N, 40, 320 + i)[:H_, :W, None]) * k
        a += fine[..., None] * 2.5
        out.paste(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((w, h), Image.LANCZOS), (i * 256 + 24, 24))
    save(out, 'dorm_prints')


def plaster(n=1024):
    """Painted plaster: the roller's grain shaded from above, faint clouds, a few scuffs and hairline marks (2.4 m)."""
    r = np.random.default_rng(12)
    ht = 0.8 * noise(n, 210, 51) + 0.6 * noise(n, 90, 52) + 0.9 * noise(n, 14, 53)
    sl = np.roll(ht, -1, 0) - np.roll(ht, 1, 0)
    v = 214 + 2.4 * np.clip(sl, -2.5, 2.5) + 1.8 * noise(n, 4, 54) + 1.2 * noise(n, 18, 55)
    im = Image.fromarray(np.clip(v, 0, 255).astype(np.uint8))
    m = Image.new('L', (n, n), 0)
    d = ImageDraw.Draw(m)
    for _ in range(26):                                        # marks
        x, y, l, a = r.uniform(40, n - 90), r.uniform(20, n - 40), r.uniform(6, 46), r.uniform(-0.5, 0.5)
        d.line([(x, y), (x + l, y + l * a)], fill=int(r.uniform(20, 70)), width=int(r.integers(1, 3)))
    k = np.asarray(m.filter(ImageFilter.GaussianBlur(0.8)), np.float32) / 255
    v = np.asarray(im, np.float32) * (1 - 0.22 * k)
    save(np.stack([v * 1.0, v * 0.993, v * 0.975], -1), 'dorm_plaster')


if __name__ == '__main__':
    tiles('dorm_floor', 1024, 2, (176, 180, 184), 0.02, (112, 116, 120), 2, 1.6, 3)      # 1.7 m: two tiles across the corridor
    tiles('dorm_rfloor', 1024, 4, (186, 171, 158), 0.035, (112, 98, 90), 2, 2.6, 9)       # 2.4 m: 600 mm tiles, pinkish beige
    stone()
    shaft_sign()
    numbers()
    badge()
    pictures()
    plaster()
