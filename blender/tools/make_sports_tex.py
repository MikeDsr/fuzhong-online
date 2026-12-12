"""Textures for the sports ground, the 主席台 mural, the 五城路 signpost and the library (佳賢圖書館).

  python blender/tools/make_sports_tex.py        (numpy, Pillow; deterministic)

Writes blender/campus/tex/*.png. Tileable surfaces (metres per tile in SIZE) are used as detail_<tex>
materials (sharp texture x baked light, see plaza.py). Painted/printed panels are single images
mapped 0..1 by the models.

Sources: refs/track/*.jpg (natural grass field, terracotta rubber track, stand mural),
refs/wucheng_road/signpost_wucheng.jpg (signpost: every word copied from the photo),
refs/library (photos in chat: brick, split-face stone base, 博學篤志 plaque, sculptures).
GUESSES: the mural's ornaments (wave bands, the yellow gate drawing, the painted figure at the south
end) are simplified; fonts are the nearest installed ones (方正舒体 for the 舒同-style calligraphy,
隶书 for the seal-script plaque — the real one is 篆书).
"""
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'blender', 'campus', 'tex')
SIZE = {'grass_field': 4.0, 'track_rubber': 2.0, 'brick_lib': 2.0, 'stone_base': 2.4, 'gate_stone': 2.4,
        'gym_tower': 3.0}
F_XK = 'C:/Windows/Fonts/STXINGKA.TTF'     # 华文行楷
F_SHU = 'C:/Windows/Fonts/FZSTK.TTF'       # 方正舒体
F_LI = 'C:/Windows/Fonts/SIMLI.TTF'        # 隶书
F_HEI = 'C:/Windows/Fonts/msyhbd.ttc'
F_SERIF = 'C:/Windows/Fonts/timesbd.ttf'
F_SANS = 'C:/Windows/Fonts/arialbd.ttf'
BADGE = os.path.join(ROOT, 'refs', 'school_logo', 'badge_raw.jpg')
rng = np.random.default_rng(23)


def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def s2l(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def noise(n, scale, octaves=4, persist=0.5, m=None):
    """Tileable fractal noise in [-1, 1] (n x m)."""
    m = m or n
    out = np.zeros((n, m))
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(m) * m, indexing='ij')
    r = np.sqrt(fx ** 2 + fy ** 2)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        k0 = scale * 2 ** o
        spec = np.exp(-((r - k0) / (0.6 * k0 + 0.5)) ** 2) * (rng.normal(size=(n, m)) + 1j * rng.normal(size=(n, m)))
        f = np.real(np.fft.ifft2(spec))
        out += amp * f / (np.abs(f).max() + 1e-9)
        tot += amp
        amp *= persist
    return out / tot


def save(name, rgb_lin):
    os.makedirs(OUT, exist_ok=True)
    Image.fromarray((lin2srgb(rgb_lin) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name, rgb_lin.shape[:2])


def save_img(name, im):
    im.convert('RGB').save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name, im.size)


# ---------------------------------------------------------------- tileable surfaces
def grass_field(n=1024):
    """Natural turf of the football field: bright yellow-green, fine blades, soft patches, a few
    dry spots (refs/track/*.jpg, refs/campus/playground.jpg)."""
    blades = noise(n, 300, 2)
    fine = noise(n, 120, 2)
    patch = noise(n, 5, 3)
    clump = noise(n, 18, 3)
    # solved through the web's AgX (exposure 0.76) so the field shows the photo's (110, 125, 50) in the sun
    base = s2l((62, 86, 20))
    g = base[None, None, :] * (1 + 0.16 * patch + 0.12 * clump + 0.18 * blades + 0.08 * fine)[..., None]
    yel = np.clip(noise(n, 7, 3) * 0.9 - 0.25, 0, 1)[..., None] * 0.55
    g = g * (1 - yel) + s2l((92, 94, 26))[None, None, :] * yel
    dark = np.clip(-blades - 0.45, 0, 1)[..., None]
    g = g * (1 - 0.5 * dark)
    save('grass_field', g)


def track_rubber(n=1024):
    """Terracotta polyurethane/EPDM running track: granules + slight wear."""
    gran = noise(n, 420, 1)
    wear = noise(n, 6, 3)
    base = s2l((176, 88, 70))
    v = 1 + 0.12 * gran + 0.06 * wear
    sp = np.clip((noise(n, 380, 1) - 0.55) / 0.45, 0, 1)[..., None]
    rgb = base[None, None, :] * v[..., None]
    rgb = rgb * (1 - 0.35 * sp) + s2l((120, 60, 50))[None, None, :] * 0.35 * sp
    save('track_rubber', rgb)


def brick_lib(n=2048):
    """Library brick: orange-red extruded bricks, running bond, 240 x 53 mm + 10 mm joints.
    Tile = 2.0 m (8 bricks of 250 mm, 32 courses of 62.5 mm)."""
    S = SIZE['brick_lib']
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S
    y = (ys + 0.5) / n * S
    course = np.floor(y / 0.0625).astype(int)
    xo = x + (course % 2) * 0.125
    bi = np.floor(xo / 0.25).astype(int) % 8
    fx = (xo % 0.25)
    fy = (y % 0.0625)
    joint = (fx < 0.010) | (fy < 0.0095)
    rnd = np.random.default_rng(5).uniform(size=(32, 8, 3))
    tone = rnd[course % 32, bi]
    base = np.array(s2l((178, 84, 58)))
    col = base[None, None, :] * (0.82 + 0.36 * tone[..., 0:1])
    col[..., 1:2] *= (0.92 + 0.16 * tone[..., 1:2])
    dark = tone[..., 2:3] > 0.9                                   # a few darker, burnt bricks
    col = np.where(dark, col * 0.72, col)
    grain = noise(n, 160, 2)
    col = col * (1 + 0.08 * grain)[..., None]
    mortar = s2l((176, 140, 118))[None, None, :] * (1 + 0.1 * grain)[..., None]
    col = np.where(joint[..., None], mortar, col)
    save('brick_lib', col)


def stone_base(n=1024):
    """Split-face grey granite blocks of the library base (rusticated, coursed 0.3 m)."""
    S = SIZE['stone_base']
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S
    y = (ys + 0.5) / n * S
    course = np.floor(y / 0.3).astype(int)
    r = np.random.default_rng(9)
    cuts = {c: np.cumsum(r.uniform(0.35, 0.75, 12)) for c in range(8)}
    blk = np.zeros((n, n), int)
    edge = np.zeros((n, n))
    for c in range(8):
        m = course == c
        cs = np.concatenate([[0.0], cuts[c][cuts[c] < S], [S]])
        idx = np.searchsorted(cs, x[m]) - 1
        blk[m] = idx + 13 * c
        d = np.minimum(x[m] - cs[idx], cs[idx + 1] - x[m])
        edge[m] = np.minimum(d, np.minimum(y[m] - 0.3 * c, 0.3 * (c + 1) - y[m]))
    tone = np.random.default_rng(3).uniform(size=200)[blk]
    rough = noise(n, 40, 3)
    v = (0.20 + 0.07 * tone + 0.05 * rough) * np.clip(edge / 0.03, 0.35, 1.0) ** 0.6
    joint = edge < 0.008
    v = np.where(joint, 0.09, v)
    save('stone_base', np.stack([v, v * 0.99, v * 0.97], -1))


# ---------------------------------------------------------------- painted / printed panels
def font(path, px):
    return ImageFont.truetype(path, px)


def badge(px):
    im = Image.open(BADGE).convert('RGBA').resize((px, px), Image.LANCZOS)
    mask = Image.new('L', (px, px), 0)
    ImageDraw.Draw(mask).ellipse((1, 1, px - 2, px - 2), fill=255)
    im.putalpha(mask)
    return im


def text_c(d, xy, s, f, fill, anchor='mm', **kw):
    d.text(xy, s, font=f, fill=fill, anchor=anchor, **kw)


def stand_mural(W=6144, H=660, L=28.0, Hm=3.0):
    """Back wall of the 主席台, seen from the field (refs/track/stand_closeup.jpg): teal wall, wave
    bands along the bottom, 勤 慎 | badge 西北師範大學附屬中學 + English | 誠 勇 in cream calligraphy,
    a yellow line drawing of the old school gate at the north end, a painted figure at the south end.
    Image width W spans L metres, height H spans Hm metres. Left of the image = north end."""
    px = W / L
    im = Image.new('RGB', (W, H), (34, 104, 122))
    d = ImageDraw.Draw(im)
    # soft vertical gradient (lighter near the top)
    for yy in range(H):
        t = yy / H
        d.line([(0, yy), (W, yy)], fill=(int(40 - 10 * t), int(116 - 16 * t), int(132 - 12 * t)))
    # wave bands along the bottom
    xs = np.arange(0, W + 8, 8)

    def band(y0, amp, per, ph, col):
        pts = [(x, y0 + amp * math.sin(2 * math.pi * x / per + ph)) for x in xs]
        d.polygon(pts + [(W, H), (0, H)], fill=col)
    band(H * 0.70, H * 0.07, 9.0 * px, 0.4, (238, 196, 72))
    band(H * 0.78, H * 0.06, 6.5 * px, 2.0, (232, 140, 58))
    band(H * 0.84, H * 0.05, 11.0 * px, 4.1, (64, 150, 132))
    band(H * 0.91, H * 0.03, 7.5 * px, 1.3, (238, 196, 72))
    # south end (image right): orange/yellow swirl with a painted runner (GUESS: simplified figure)
    x0 = int((L - 2.6) * px)
    d.pieslice((x0, -H * 0.2, x0 + int(5.5 * px), H * 1.4), 90, 270, fill=(236, 150, 60))
    d.pieslice((x0 + int(0.6 * px), H * 0.05, x0 + int(4.0 * px), H * 1.3), 90, 270, fill=(244, 206, 86))
    cx, cy = x0 + int(1.4 * px), int(H * 0.45)
    lw = int(0.09 * px)
    for a, b in (((0, -60), (0, 40)), ((0, 40), (-40, 120)), ((0, 40), (45, 115)), ((0, -40), (-45, 0)),
                 ((0, -40), (50, -10))):
        d.line([(cx + a[0], cy + a[1]), (cx + b[0], cy + b[1])], fill=(250, 250, 245), width=lw)
    d.ellipse((cx - 22, cy - 110, cx + 22, cy - 66), fill=(250, 250, 245))
    # north end: yellow outline of the old gate (arched gateway with a small top pavilion)
    gx, gy, gw = int(1.0 * px), int(H * 0.80), int(1.6 * px)
    yl = (236, 200, 70)
    w3 = max(4, int(0.035 * px))
    d.rectangle((gx, gy - int(0.75 * px), gx + gw, gy), outline=yl, width=w3)
    for k in range(3):
        ax = gx + int((0.18 + 0.48 * k) * px)
        d.arc((ax, gy - int(0.55 * px), ax + int(0.28 * px), gy - int(0.2 * px)), 180, 360, fill=yl, width=w3)
        d.line([(ax, gy - int(0.37 * px)), (ax, gy)], fill=yl, width=w3)
        d.line([(ax + int(0.28 * px), gy - int(0.37 * px)), (ax + int(0.28 * px), gy)], fill=yl, width=w3)
    d.rectangle((gx + int(0.45 * px), gy - int(1.05 * px), gx + gw - int(0.45 * px), gy - int(0.75 * px)), outline=yl, width=w3)
    d.arc((gx + int(0.55 * px), gy - int(1.35 * px), gx + gw - int(0.55 * px), gy - int(0.8 * px)), 180, 360, fill=yl, width=w3)
    # calligraphy
    cream = (236, 226, 196)
    big = font(F_SHU, int(1.05 * px))
    for ch, xm in (('勤', 3.6), ('慎', 5.9), ('誠', 21.2), ('勇', 23.6)):
        text_c(d, (int(xm * px), int(H * 0.40)), ch, big, cream)
    bp = int(1.35 * px)
    im.paste(badge(bp), (int(7.6 * px), int(H * 0.40) - bp // 2), badge(bp))
    name = font(F_SHU, int(0.86 * px))
    text_c(d, (int(13.9 * px), int(H * 0.30)), '西北師範大學附屬中學', name, cream)
    eng = font(F_SERIF, int(0.25 * px))
    text_c(d, (int(13.9 * px), int(H * 0.56)), 'The High School Attached to Northwest Normal University', eng, cream)
    save_img('stand_mural', im)


def wucheng_sign():
    """Signpost at the start of 五城路 (refs/wucheng_road/signpost_wucheng.jpg). Two panels in one
    image: blue name post (left half) and orange direction post (right half), 1 px = 2.5 mm.
    Blue post 0.56 x 2.6 m, orange post 0.42 x 2.6 m."""
    k = 400                                                    # px per metre
    bw, ow, h = int(0.56 * k), int(0.42 * k), int(2.6 * k)
    im = Image.new('RGB', (bw + ow, h), (24, 70, 150))
    d = ImageDraw.Draw(im)
    white = (240, 242, 245)
    bp = int(0.42 * k)
    im.paste(badge(bp), ((bw - bp) // 2, int(0.04 * k)), badge(bp))
    big = font(F_HEI, int(0.27 * k))
    for i, ch in enumerate('五城路'):
        text_c(d, (int(bw * 0.62), int((0.70 + 0.32 * i) * k)), ch, big, white)
    # vertical WUCHENG RD. to the left of the characters (rotated, reading top to bottom)
    t = Image.new('RGBA', (int(0.95 * k), int(0.12 * k)), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((0, 0), 'WUCHENG RD.', font=font(F_SANS, int(0.1 * k)), fill=white)
    t = t.rotate(-90, expand=True)
    im.paste(t, (int(bw * 0.12), int(0.58 * k)), t)
    cols = ['1901年11月2日清光绪二十七年九月二十二', '日清政府钦定成立五城学堂，后更名为五城中',
            '学堂。西北师大附中发端于此。五城中学堂是', '中国教育史上第一所独立设置的普通知识学堂，',
            '『中学』一词也由此而来。']
    f = font(F_HEI, int(0.035 * k))
    for j, col in enumerate(cols):
        x = int(bw * 0.88 - j * 0.05 * k)
        for i, ch in enumerate(col):
            text_c(d, (x, int((1.62 + 0.042 * i) * k)), ch, f, white)
    # orange direction post
    d.rectangle((bw, 0, bw + ow, h), fill=(232, 150, 30))
    d.rectangle((bw + int(ow * 0.35), 0, bw + int(ow * 0.65), int(0.4 * k)), fill=(235, 235, 232))
    aw = int(0.05 * k)
    cx = bw + ow // 2
    for y, sgn, label in ((int(0.95 * k), -1, '东 EAST'), (int(1.9 * k), 1, '西 WEST')):
        L = int(0.14 * k)
        d.line([(cx - L, y), (cx + L, y)], fill=white, width=aw // 2)
        tip = cx + sgn * L
        d.line([(tip, y), (tip - sgn * int(0.08 * k), y - int(0.08 * k))], fill=white, width=aw // 2)
        d.line([(tip, y), (tip - sgn * int(0.08 * k), y + int(0.08 * k))], fill=white, width=aw // 2)
        text_c(d, (cx, y + int(0.17 * k)), label, font(F_HEI, int(0.05 * k)), white)
    save_img('sign_wucheng', im)


def library_plaque():
    """Dark plaque under the portal arch: 博學篤志, read right to left (so 志篤學博 left to right), gold.
    2.2 x 0.55 m. GUESS: 隶书 stands in for the real seal script; the small inscription is left blank."""
    W, H = 1100, 275
    im = Image.new('RGB', (W, H), (26, 20, 16))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, W - 7, H - 7), outline=(120, 92, 46), width=4)
    f = font(F_LI, 170)
    gold = (206, 162, 82)
    for i, ch in enumerate('志篤學博'):
        text_c(d, (int(W * (0.30 + 0.19 * i)), H // 2), ch, f, gold)
    save_img('lib_plaque', im)


def science_panels():
    """The 科學 / SCIENCE sculpture by the library (photo): the leaning bar (gold 科學 panel + SCIENCE)
    and the triangular slab with gold text — all words copied from the photo."""
    k = 300
    bar = Image.new('RGB', (int(0.55 * k), int(3.2 * k)), (52, 60, 58))
    d = ImageDraw.Draw(bar)
    gold = (214, 178, 70)
    d.rectangle((int(0.05 * k), int(0.08 * k), int(0.50 * k), int(0.85 * k)), fill=gold)
    f = font(F_SHU, int(0.28 * k))
    text_c(d, (int(0.275 * k), int(0.27 * k)), '科', f, (30, 28, 24))
    text_c(d, (int(0.275 * k), int(0.62 * k)), '學', f, (30, 28, 24))
    t = Image.new('RGBA', (int(2.2 * k), int(0.4 * k)), (0, 0, 0, 0))
    ImageDraw.Draw(t).text((0, 0), 'SCIENCE', font=font(F_SANS, int(0.34 * k)), fill=gold)
    t = t.rotate(-90, expand=True)
    bar.paste(t, (int(0.08 * k), int(0.98 * k)), t)
    save_img('sculpt_science_bar', bar)
    W, H = int(2.6 * k), int(1.6 * k)
    sl = Image.new('RGB', (W, H), (40, 46, 44))
    d = ImageDraw.Draw(sl)
    f = font(F_HEI, int(0.085 * k))
    fe = font(F_SERIF, int(0.075 * k))
    lines = [('“学而时习之，不亦说乎？有朋自远方来，', f), ('不亦乐乎？”', f), ('——《论语·学而篇》', f),
             ('“学而不思则罔，思而不学则殆”', f), ('——《论语·为政篇》', f),
             ('All men by nature desire knowledge', fe), ('求知是所有人的本性', f),
             ('亚里士多德 ARISTOTLE 384-322BC', f)]
    for i, (s, ff) in enumerate(lines):
        text_c(d, (int(W * 0.58), int((0.18 + 0.15 * i) * k)), s, ff, gold)
    save_img('sculpt_science_slab', sl)


def stone_book():
    """Tilted stone book in the lawn (photo 8/9): 知识本身就是力量 in gold; the small lines under it
    are not legible in the photo and are left blank."""
    k = 300
    W, H = int(2.0 * k), int(1.4 * k)
    im = Image.new('RGB', (W, H), (118, 122, 120))
    a = (noise(H, 30, 3, m=W) * 10).astype(int)
    arr = np.array(im).astype(int) + a[..., None]
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    gold = (200, 160, 70)
    text_c(d, (W // 2, int(0.14 * k)), 'KNOWLEDGE ITSELF IS POWER', font(F_SERIF, int(0.06 * k)), gold)
    text_c(d, (W // 2, int(0.33 * k)), '知识本身就是力量', font(F_SHU, int(0.2 * k)), gold)
    save_img('sculpt_stone_book', im)


def flag_cn(W=960, H=640):
    """National flag (GB 12982 construction: 30 x 20 grid, big star r 3, small stars r 1)."""
    im = Image.new('RGB', (W, H), (222, 41, 16))
    d = ImageDraw.Draw(im)
    g = W / 30

    def star(cx, cy, r, rot):
        pts = []
        for i in range(10):
            a = rot + math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.382
            pts.append((cx + rr * math.cos(a), cy - rr * math.sin(a)))
        d.polygon(pts, fill=(255, 222, 0))
    star(5 * g, 5 * g, 3 * g, 0.0)
    for x, y in ((10, 2), (12, 4), (12, 7), (10, 9)):
        rot = math.atan2(-(5 - y), 5 - x) - math.pi / 2       # one point aims at the big star's centre
        star(x * g, y * g, g, rot)
    save_img('flag_cn', im)


# ---------------------------------------------------------------- south gate, gym, garden (owner photos, in chat)
def gate_stone(n=1024):
    """南门 cladding: pinkish-beige granite slabs, 1.2 x 0.6 m stack bond, fine speckle, thin dark joints."""
    S = SIZE['gate_stone']
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S
    y = (ys + 0.5) / n * S
    col, row = np.floor(x / 1.2).astype(int), np.floor(y / 0.6).astype(int)
    tone = np.random.default_rng(31).uniform(-1, 1, 64)[(col * 7 + row * 3) % 64]
    sp = noise(n, 300, 2) * 0.6 + noise(n, 60, 3) * 0.4
    v = 1.0 + 0.06 * tone + 0.10 * (sp - 0.5)
    d = np.minimum(np.minimum(x % 1.2, 1.2 - x % 1.2), np.minimum(y % 0.6, 0.6 - y % 0.6))
    v = np.where(d < 0.006, 0.55, v)
    base = np.array([0.47, 0.31, 0.225])
    save('gate_stone', base[None, None, :] * v[..., None])


def gym_tower(n=1024):
    """体育馆 stair tower: terracotta-red panels pierced by small square holes in sparse staggered rows."""
    S = SIZE['gym_tower']
    ys, xs = np.mgrid[0:n, 0:n]
    x = (xs + 0.5) / n * S
    y = (ys + 0.5) / n * S
    g = 0.25
    row = np.floor(y / g).astype(int)
    xo = x + (row % 2) * g / 2
    col = np.floor(xo / g).astype(int)
    on = np.random.default_rng(5).uniform(size=(64, 64))[row % 64, col % 64] < 0.42
    inside = (np.abs(xo % g - g / 2) < 0.05) & (np.abs(y % g - g / 2) < 0.05)
    v = 1.0 + 0.08 * (noise(n, 20, 3) - 0.5)
    rgb = np.array([0.34, 0.075, 0.04])[None, None, :] * v[..., None]
    rgb = np.where((on & inside)[..., None], np.array([0.02, 0.012, 0.01]), rgb)
    save('gym_tower', rgb)


def manhole():
    """Round cast-iron manhole cover in a frame, seen from above (owner: not a black blob). Mapped 0..1 on a
    disc: an outer frame ring, the cover with a rim, two lifting slots, concentric rings and a grid of
    raised anti-slip studs. No lettering (nothing to copy from a photo). GUESS: the pattern."""
    n = 512
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
    r = np.hypot(x, y)
    base = 0.085 * (1 + 0.18 * noise(n, 6, 4))                     # dark grey iron, worn
    rust = np.clip(noise(n, 3, 3) * 0.5 + 0.5, 0, 1) ** 4
    v = base.copy()
    v = np.where(r > 0.86, 0.13 * (1 + 0.1 * noise(n, 20, 2)), v)  # frame ring (lighter, worn)
    v = np.where((r > 0.84) & (r < 0.87), 0.03, v)                  # gap between frame and cover
    v = np.where((r > 0.78) & (r < 0.82), 0.16, v)                  # raised rim of the cover
    for rr in (0.62, 0.45):                                         # concentric raised rings
        v = np.where(np.abs(r - rr) < 0.018, 0.15, v)
    g = 0.075                                                       # studs in the middle field
    sx, sy = (x / g) % 1.0 - 0.5, (y / g) % 1.0 - 0.5
    stud = (np.abs(sx) < 0.22) & (np.abs(sy) < 0.22) & (r < 0.40)
    stud2 = (np.abs(sx) < 0.22) & (np.abs(sy) < 0.22) & (r > 0.48) & (r < 0.59)
    v = np.where(stud | stud2, 0.155, v)
    for sgn in (-1, 1):                                             # two lifting slots
        slot = (np.abs(x - sgn * 0.70) < 0.035) & (np.abs(y) < 0.09)
        v = np.where(slot, 0.012, v)
    v = np.where(r > 1.0, 0.1, v)
    rgb = v[..., None] * np.array([1.0, 0.98, 0.95])[None, None, :]
    rgb = rgb * (1 - 0.35 * rust[..., None]) + rust[..., None] * np.array([0.09, 0.045, 0.02]) * 0.35
    save('manhole', rgb)


def plaque_hongyu():
    """鸿宇 plaque on the pavilion (photo): gold characters on a dark board. GUESS: the font (行楷)."""
    W, H = 900, 360
    im = Image.new('RGB', (W, H), (22, 16, 12))
    d = ImageDraw.Draw(im)
    d.rectangle((8, 8, W - 9, H - 9), outline=(150, 112, 50), width=10)
    f = font(F_XK, 250)
    gold = (212, 168, 80)
    text_c(d, (int(W * 0.30), H // 2), '鸿', f, gold)
    text_c(d, (int(W * 0.70), H // 2), '宇', f, gold)
    save_img('plaque_hongyu', im)


def school_badge(px=512):
    im = badge(px)
    bg = Image.new('RGB', (px, px), (235, 235, 235))
    bg.paste(im, (0, 0), im)
    save_img('school_badge', bg)


SKIN = (232, 188, 150)


def athlete(d, cx, cy, h, pose, shirt, shorts, shoe=(250, 250, 250), skin=SKIN, extra=None):
    """Flat sports figure (the style of the boards by the 主席台): joints in units of body height,
    x right / y up, hip at (cx, cy). pose: dict of joint -> (x, y)."""
    pose = dict(pose, hip=(0.0, 0.0))
    P = lambda k: (cx + pose[k][0] * h, cy - pose[k][1] * h)
    lw = max(3, int(0.085 * h))

    def limb(a, b, col, w=lw):
        d.line([P(a), P(b)], fill=col, width=w)
        for k in (a, b):
            x, y = P(k)
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=col)
    for side in ('b', 'f'):                       # back limbs first
        limb('hip', f'knee_{side}', shorts if side == 'f' else shorts, int(lw * 1.25))
        limb(f'knee_{side}', f'foot_{side}', skin)
        fx, fy = P(f'foot_{side}')
        d.ellipse((fx - lw * 0.9, fy - lw * 0.55, fx + lw * 0.9, fy + lw * 0.55), fill=shoe)
        if side == 'b':
            limb('neck', 'elb_b', shirt)
            limb('elb_b', 'hand_b', skin)
    limb('hip', 'neck', shirt, int(lw * 2.1))     # torso
    x, y = P('hip')
    d.ellipse((x - lw * 1.15, y - lw * 0.9, x + lw * 1.15, y + lw * 0.9), fill=shorts)
    limb('neck', 'elb_f', shirt)
    limb('elb_f', 'hand_f', skin)
    hx, hy = P('head')
    r = 0.068 * h
    d.ellipse((hx - r, hy - r, hx + r, hy + r), fill=skin)
    d.chord((hx - r, hy - r * 1.05, hx + r, hy + r * 0.6), 160, 380, fill=(40, 30, 25))   # hair
    if extra:
        extra(d, P, h)


POSES = {   # hip at (0, 0); body height ~1
    'sprint': dict(head=(0.2, 0.47), neck=(0.13, 0.36), elb_f=(0.27, 0.24), hand_f=(0.34, 0.37), elb_b=(-0.04, 0.2),
                   hand_b=(-0.12, 0.08), knee_f=(0.24, -0.1), foot_f=(0.14, -0.34), knee_b=(-0.1, -0.2), foot_b=(-0.32, -0.27)),
    'hurdle': dict(head=(0.24, 0.43), neck=(0.16, 0.33), elb_f=(0.33, 0.3), hand_f=(0.48, 0.3), elb_b=(0.0, 0.22),
                   hand_b=(-0.12, 0.16), knee_f=(0.26, 0.02), foot_f=(0.5, 0.04), knee_b=(-0.2, -0.02), foot_b=(-0.24, -0.2)),
    'smash': dict(head=(-0.02, 0.47), neck=(0.0, 0.36), elb_f=(0.1, 0.52), hand_f=(0.06, 0.68), elb_b=(-0.16, 0.32),
                  hand_b=(-0.3, 0.38), knee_f=(0.12, -0.18), foot_f=(0.1, -0.4), knee_b=(-0.14, -0.14), foot_b=(-0.22, -0.36)),
    'run': dict(head=(0.1, 0.48), neck=(0.07, 0.37), elb_f=(0.18, 0.24), hand_f=(0.26, 0.33), elb_b=(-0.06, 0.24),
                hand_b=(-0.14, 0.14), knee_f=(0.17, -0.16), foot_f=(0.1, -0.38), knee_b=(-0.08, -0.2), foot_b=(-0.24, -0.3)),
    'dribble': dict(head=(0.08, 0.42), neck=(0.05, 0.32), elb_f=(0.2, 0.18), hand_f=(0.28, 0.06), elb_b=(-0.1, 0.22),
                    hand_b=(-0.2, 0.2), knee_f=(0.18, -0.18), foot_f=(0.16, -0.4), knee_b=(-0.12, -0.2), foot_b=(-0.2, -0.4)),
    'skate': dict(head=(0.12, 0.4), neck=(0.08, 0.3), elb_f=(0.26, 0.34), hand_f=(0.38, 0.4), elb_b=(-0.14, 0.32),
                  hand_b=(-0.28, 0.4), knee_f=(0.2, -0.14), foot_f=(0.18, -0.36), knee_b=(-0.12, -0.1), foot_b=(-0.16, -0.36)),
}


def _racket(d, P, h):
    x, y = P('hand_f')
    d.line([(x, y), (x + 0.05 * h, y - 0.14 * h)], fill=(60, 60, 60), width=max(2, int(0.02 * h)))
    d.ellipse((x + 0.02 * h, y - 0.24 * h, x + 0.11 * h, y - 0.12 * h), outline=(60, 60, 60), width=max(2, int(0.015 * h)))


def _ball(d, P, h):
    x, y = P('hand_f')
    r = 0.06 * h
    d.ellipse((x - r, y + 0.12 * h - r, x + r, y + 0.12 * h + r), fill=(226, 120, 40))


def _board(d, P, h):
    for k in ('foot_f', 'foot_b'):
        pass
    (x0, y0), (x1, y1) = P('foot_b'), P('foot_f')
    d.line([(x0 - 0.06 * h, y0 + 0.04 * h), (x1 + 0.06 * h, y1 + 0.04 * h)], fill=(40, 40, 60), width=max(3, int(0.03 * h)))
    for x, y in ((x0, y0), (x1, y1)):
        d.ellipse((x - 0.02 * h, y + 0.05 * h, x + 0.02 * h, y + 0.09 * h), fill=(240, 240, 240))


def side_board(name, L, Hm=2.4, south=False, W=None, plain=False):
    """Long display boards either side of the 主席台, along the back of the track (owner photo from the
    west side of the field, refs/stand/boards_from_field_west.jpg): blue with lighter diagonal waves,
    flat sports figures; the north one has a pale disc at its far end, the south one starts with
    peach/yellow. Their slogans and the small text rows are NOT legible in the photo: left out.
    Image left = north end (as seen from the field)."""
    W = W or int(L * 160)
    px = W / L
    H = int(Hm * px)
    im = Image.new('RGB', (W, H), (40, 128, 206))
    d = ImageDraw.Draw(im)
    for yy in range(H):                                   # slight vertical gradient
        t = yy / H
        d.line([(0, yy), (W, yy)], fill=(int(52 - 18 * t), int(140 - 22 * t), int(214 - 14 * t)))
    xs = np.arange(0, W + 8, 8)

    def wave(y0, amp, per, ph, col, slope=0.0):
        pts = [(x, y0 + amp * math.sin(2 * math.pi * x / per + ph) + slope * (x - W / 2)) for x in xs]
        d.polygon(pts + [(W, H), (0, H)], fill=col)
    if plain:                                             # the continuation panels: waves only (GUESS)
        wave(H * 0.62, H * 0.05, 9 * px, 0.6, (60, 150, 222), slope=-0.01)
        wave(H * 0.82, H * 0.04, 7 * px, 2.2, (34, 112, 196))
        wave(H * 0.93, H * 0.015, 5 * px, 1.0, (236, 242, 246))
        figs = []
    elif not south:
        d.ellipse((-1.6 * px, -0.9 * px, 3.6 * px, H + 0.6 * px), fill=(150, 205, 232))    # pale disc, far end
        wave(H * 0.55, H * 0.05, 9 * px, 0.6, (60, 150, 222), slope=-0.025)
        wave(H * 0.80, H * 0.04, 7 * px, 2.2, (34, 112, 196), slope=0.0)
        wave(H * 0.93, H * 0.015, 5 * px, 1.0, (236, 242, 246))
        figs = [(0.47, 'hurdle', (236, 196, 70), (30, 60, 120), None),
                (0.63, 'smash', (236, 196, 70), (30, 60, 120), _racket),
                (0.80, 'sprint', (245, 245, 240), (245, 245, 240), None)]
    else:
        d.rectangle((0, 0, 0.62 * W, H), fill=(226, 164, 116))                    # peach end by the stand
        d.ellipse((0.06 * W, 0.3 * H, 0.5 * W, 2.2 * H), fill=(236, 200, 96))
        sm = lambda t: 0 if t <= 0 else 1 if t >= 1 else t * t * (3 - 2 * t)
        pts = [(x, H * 0.74 - 0.82 * H * sm((x - 0.3 * W) / (0.28 * W)) + H * 0.03 * math.sin(x / (5 * px)))
               for x in xs]
        d.polygon(pts + [(W, H), (0, H)], fill=(44, 134, 212))                      # blue rises to the right
        wave(H * 0.70, H * 0.06, 8 * px, 1.4, (70, 160, 228), slope=-0.01)
        wave(H * 0.90, H * 0.02, 6 * px, 0.3, (236, 242, 246))
        figs = [(0.62, 'run', (245, 245, 240), (40, 70, 150), None),
                (0.78, 'dribble', (245, 245, 240), (245, 245, 240), _ball),
                (0.91, 'skate', (30, 60, 140), (30, 50, 110), _board)]
    for fx, pose, shirt, shorts, extra in figs:
        athlete(d, fx * W, H * 0.58, H * 0.72, POSES[pose], shirt, shorts, extra=extra)
    save_img(name, im)


if __name__ == '__main__':
    flag_cn()
    grass_field()
    track_rubber()
    brick_lib()
    stone_base()
    stand_mural()
    side_board('stand_board_n', 20.0)
    side_board('stand_board_s', 22.0, south=True)
    side_board('stand_board_plain', 20.0, plain=True)
    wucheng_sign()
    library_plaque()
    science_panels()
    stone_book()
    gate_stone()
    gym_tower()
    plaque_hongyu()
    manhole()
    school_badge()
