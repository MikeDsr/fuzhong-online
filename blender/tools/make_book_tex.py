"""Pictures for the pop-up book of the web's opening (web/src/book.ts) -> web/public/assets/ui/intro/book/*.webp + book.json.

  python blender/tools/make_book_tex.py          (numpy, Pillow, opencv; deterministic)

In: out/book/*.png (blender/tools/make_book_cutouts.py: the campus' buildings and trees) and out/intro/fig_*.jpg (PNG data:
the game's own figures in the school uniform, taken in the page: avatar.ts buildAvatar posed, orthographic 1.8 x 2.4 m).
Out: every cut-out as printed on card and cut with a cream rim; a map of its windows (each window its own grey: the
order they light up); the six double pages (watercolour ground + a line of handwriting); cover, desk, small bits.
"""
import json
import os
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
SRC, FIG = os.path.join(ROOT, 'out', 'book'), os.path.join(ROOT, 'out', 'intro')
OUT = os.path.join(ROOT, 'web', 'public', 'assets', 'ui', 'intro', 'book')
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(11)
KAI = 'C:/Windows/Fonts/STKAITI.TTF'
CREAM = np.array([246, 238, 218], np.float32)
meta = {}
total = 0


def noise(h, w, scale, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng
    g = r.random((int(h / scale) + 3, int(w / scale) + 3)).astype(np.float32)
    return cv2.resize(g, (w + int(scale), h + int(scale)), interpolation=cv2.INTER_CUBIC)[:h, :w]


def fbm(h, w, scale, seed=1, n=4):
    a, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for i in range(n):
        a += amp * noise(h, w, max(1.5, scale / 2 ** i), seed * 31 + i)
        tot += amp
        amp *= .55
    return a / tot


def save(name, arr, q=82):
    global total
    p = os.path.join(OUT, name + '.webp')
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(p, quality=q, method=6, alpha_quality=90)
    total += os.path.getsize(p)


def card(name, src, size_m, px, rim, crop=None, sat=1.12, bright=1.06, warm=(1.02, 1.0, .95), win=None, fill=False):
    """src RGBA -> printed card. size_m: width and height of the picture in metres (its bottom is the ground)."""
    im = Image.open(src).convert('RGBA')
    k = px / im.width
    im = im.resize((px, round(im.height * k)), Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    m = rim + 3
    a = cv2.copyMakeBorder(a, m, 0, m, m, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
    rgb, al = a[..., :3], a[..., 3] / 255
    solid = (al > .45).astype(np.uint8)
    if fill:                                                # close the small holes: one piece of card
        solid = cv2.morphologyEx(np.pad(solid, 20), cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13)))[20:-20, 20:-20]
    d = cv2.distanceTransform(1 - solid, cv2.DIST_L2, 5)
    cut = np.clip(rim + .5 - cv2.GaussianBlur(d, (0, 0), 1.1), 0, 1)
    g = rgb.mean(2, keepdims=True)
    rgb = (g + (rgb - g) * sat) * np.array(warm, np.float32) * bright
    rgb = 255 * (np.clip(rgb / 255, 0, 1) ** .86)             # print: lifted darks
    rgb = 18 + rgb * (237 / 255)
    h, w = al.shape
    rgb = rgb * (1 + .05 * (noise(h, w, 1.6)[..., None] - .5) + .05 * (noise(h, w, 40)[..., None] - .5))
    edge = CREAM * (1 + .05 * (noise(h, w, 2.2)[..., None] - .5))
    out = edge * (1 - al[..., None]) + rgb * al[..., None]
    save(name, np.dstack([out, cut * 255]))
    kx = size_m[0] / px
    meta[name] = {'w': round(w * kx, 3), 'h': round(h * kx, 3)}
    if win:
        W = np.asarray(Image.open(win).convert('RGBA').resize((px, h - m), Image.BOX)).astype(np.float32)
        lit = (W[..., 0] > 110) & (W[..., 3] > 128)
        lit = np.pad(lit, ((m, 0), (m, m)))
        grp = cv2.dilate(lit.astype(np.uint8), np.ones((5, 5), np.uint8))
        n, lab = cv2.connectedComponents(grp)
        order = (50 + 205 * rng.random(n)).astype(np.float32)
        order[rng.random(n) < .12] = 0                        # somebody has gone home already
        order[0] = 0
        v = np.where(lit, order[lab], 0)
        s = cv2.resize(v, (w // 2, h // 2), interpolation=cv2.INTER_NEAREST)
        glow = cv2.GaussianBlur((v > 0).astype(np.float32), (0, 0), px / 90)
        glow = cv2.resize(glow, (w // 2, h // 2))
        save(name + '_win', np.dstack([s, glow / max(glow.max(), 1e-4) * 255, s * 0]), 90)
        print(name, 'windows', n)
    return h, w


B = lambda n: os.path.join(SRC, n + '.png')
card('gate', B('gate'), (30, 10.4), 1300, 6)
card('teach', B('teach'), (82, 31), 1700, 6, win=B('teach_win'))
card('library', B('library'), (44, 14.5), 1200, 6, bright=1.12)
card('stand', B('stand'), (36.6, 11), 1200, 5, bright=1.05)
im = Image.open(B('canteen'))                                 # (its west block belongs to other objects: only the front)
im.crop((round(im.width * (1 - (161 - 124.8) / 50)) - 0, 0, im.width, im.height)).save(os.path.join(SRC, 'canteen_c.png'))
im = Image.open(os.path.join(SRC, 'canteen_c.png'))
card('canteen', os.path.join(SRC, 'canteen_c.png'), (50 * im.width / 1500, 14.2), 1100, 6, bright=1.0)
card('flag', B('flag'), (9.8, 12.34), 420, 3)
for n, w, h, br, sat, warm in (('broad', 10.5, 11.49, 1.55, 1.0, (1.05, 1, .85)), ('ginkgo', 6.92, 10.18, 1.5, 1.35, (1.55, 1.02, .55)),
                               ('cedar', 8.84, 11.69, 1.5, .95, (1, 1, .95)), ('cherry', 11.21, 9.33, 1.25, .85, (1.05, .98, 1.0))):
    card(n, B(n), (w, h), 460, 5, bright=br, sat=sat, warm=warm, fill=True)
# the cedar under snow
c = np.asarray(Image.open(os.path.join(OUT, 'cedar.webp'))).astype(np.float32).copy()
L = c[..., :3].mean(2)
top = np.clip((L - cv2.GaussianBlur(L, (0, 0), 5)) / 16 + .1, 0, 1) * (fbm(*L.shape, 24, 5) > .42)
c[..., :3] = c[..., :3] * (1 - .85 * top[..., None]) + np.array([240, 246, 255]) * .85 * top[..., None]
save('cedar_snow', c)
meta['cedar_snow'] = meta['cedar']
for f in ('walk1', 'walk2', 'run1', 'run2', 'run3', 'back1', 'back2', 'stand_m0', 'stand_m1', 'stand_m2', 'stand_f0', 'stand_f1', 'stand_f2', 'cheer_m', 'cheer_f', 'wave_f'):
    card('fig_' + f, os.path.join(FIG, f'fig_{f}.jpg'), (1.8, 2.4), 240, 5, bright=1.08)

# ---- the double pages: 6.4 x 2.5 units
PW, PH = 2048, 800


def paper(h, w, seed):
    base = np.array([240, 229, 204], np.float32)
    v = 1 + .10 * (fbm(h, w, 260, seed) - .5)[..., None] + .05 * (noise(h, w, 1.7, seed + 9) - .5)[..., None]
    p = base * v
    st = np.clip((fbm(h, w, 90, seed + 3) - .62) * 5, 0, 1)[..., None]      # age spots
    p = p * (1 - .10 * st * np.array([.4, .8, 1.5]))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    e = np.minimum.reduce([xx, w - xx, yy, h - yy]) / 90
    p *= (1 - .16 * np.clip(1 - e, 0, 1) ** 1.6)[..., None] ** np.array([.6, 1, 1.7])
    return p


def wash(p, mask, col, k=.75, seed=1):
    """A watercolour wash: uneven inside, darker where the wet edge dried."""
    h, w = mask.shape
    j = (fbm(h, w, 60, seed) - .5) * 1.1
    m = np.clip((cv2.GaussianBlur(mask.astype(np.float32), (0, 0), 9) + j * .55 - .5) * 9 + .5, 0, 1)
    rim = np.clip(m * (1 - cv2.GaussianBlur(m, (0, 0), 6)) * 2.2, 0, 1)
    d = (k * (.72 + .5 * fbm(h, w, 130, seed + 5)) * m + .28 * rim)[..., None]
    return p * (1 - d + d * np.array(col, np.float32) / 255)


def poly(*pts):
    im = Image.new('L', (PW, PH))
    ImageDraw.Draw(im).polygon([(x * PW, y * PH) for x, y in pts], fill=255)
    return np.asarray(im) / 255.0


def ell(cx, cy, rx, ry):
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    return ((((xx / PW - cx) / rx) ** 2 + ((yy / PH - cy) / ry) ** 2) < 1).astype(np.float32)


def text(p, s, col=(72, 48, 30), size=50, y=.90):
    im = Image.new('L', (PW * 2, PH * 2))
    # half of it on either page ('|'): in the fold it would bend out of shape
    a, b = s.split('|')
    d, f = ImageDraw.Draw(im), ImageFont.truetype(KAI, size * 2)
    d.text((PW * 2 * .478, PH * 2 * y), a, font=f, fill=255, anchor='rm')
    d.text((PW * 2 * .534, PH * 2 * y), b, font=f, fill=255, anchor='lm')
    a = np.asarray(im.resize((PW, PH), Image.LANCZOS)).astype(np.float32) / 255
    a = cv2.dilate(a, np.ones((2, 2), np.uint8)) * (.80 + .3 * fbm(PH, PW, 14, 77))
    a = np.clip(a, 0, 1)[..., None]
    return p * (1 - a) + np.array(col, np.float32) * a


GREEN, PAVE, RED, SNOW, NIGHT = (150, 172, 110), (214, 182, 160), (206, 112, 88), (206, 220, 238), (110, 128, 170)
lawnL, lawnR = poly((0.02, .08), (.36, .08), (.24, .74), (.02, .74)), poly((.64, .08), (.98, .08), (.98, .74), (.76, .74))
path = poly((.38, .06), (.62, .06), (.76, .78), (.24, .78))


def pages():
    p = paper(PH, PW, 1)                                      # 1 the gate in September
    p = wash(wash(wash(p, lawnL, GREEN, .7, 2), lawnR, GREEN, .7, 3), path, PAVE, .6, 4)
    yield text(p, '九月，|你第一次走进这扇门')
    p = paper(PH, PW, 2)                                      # 2 ginkgo leaves
    p = wash(p, poly((.03, .10), (.97, .10), (.97, .72), (.03, .72)), (226, 190, 104), .55, 6)
    r = np.random.default_rng(5)
    im = Image.fromarray(np.clip(p, 0, 255).astype(np.uint8))
    leaf = Image.open(os.path.join(OUT, 'leaf.png'))
    for _ in range(150):
        s = int(r.integers(20, 40))
        q = leaf.resize((s, s), Image.LANCZOS).rotate(float(r.random() * 360), expand=True)
        im.paste(q, (int(r.random() * PW), int(PH * (.08 + .66 * r.random()))), q)
    yield text(np.asarray(im).astype(np.float32), '十月，有一片银杏叶，|还夹在哪本书里')
    p = paper(PH, PW, 3)                                      # 3 a winter evening
    p = wash(p, np.ones((PH, PW), np.float32), (186, 200, 226), .55, 8)
    p = wash(p, ell(.5, .42, .46, .34), SNOW, .3, 9)
    yield text(p, '十二月，晚自习的灯，|一盏一盏亮着', (52, 56, 84))
    p = paper(PH, PW, 4)                                      # 4 spring, the canteen
    p = wash(p, poly((.02, .07), (.98, .07), (.98, .36), (.02, .36)), GREEN, .6, 12)
    p = wash(p, poly((.02, .37), (.98, .37), (.98, .76), (.02, .76)), PAVE, .6, 14)
    s = np.clip((noise(PH, PW, 5, 15) - .86) * 14, 0, 1)[..., None] * (fbm(PH, PW, 160, 16) > .47)[..., None]
    p = p * (1 - s) + np.array([244, 178, 196]) * s
    yield text(p, '四月，下课铃一响，|全世界都在往食堂跑')
    p = paper(PH, PW, 5)                                      # 5 the track in June
    p = wash(p, poly((.02, .06), (.98, .06), (.98, .34), (.02, .34)), GREEN, .75, 17)
    trk = poly((.02, .33), (.98, .33), (.98, .78), (.02, .78))
    p = wash(p, trk, RED, .85, 18)
    for i in range(6):
        y = int(PH * (.36 + .076 * i))
        ln = np.zeros((PH, PW), np.float32)
        cv2.line(ln, (int(.03 * PW), y), (int(.97 * PW), y), 1.0, 5, cv2.LINE_AA)
        a = (ln * (.55 + .5 * fbm(PH, PW, 20, 30 + i)))[..., None].clip(0, 1)
        p = p * (1 - a) + np.array([250, 240, 225]) * a
    yield text(p, '六月，晚霞那么好，|谁都没舍得先走')
    p = paper(PH, PW, 6)                                      # 6 the class photograph
    p = wash(p, path, PAVE, .6, 21)
    p = wash(wash(p, lawnL, GREEN, .6, 22), lawnR, GREEN, .6, 23)
    yield text(p, '拍完这一张，|就真的毕业了')


# ---- small bits, one atlas of 4 x 2 cells: leaf, petal, snow, cloud a | cloud b, sun, moon, star
S = 256


def cell(draw, col, rim=0):
    im = Image.new('L', (S * 4, S * 4))
    draw(ImageDraw.Draw(im))
    a = np.asarray(im.resize((S, S), Image.LANCZOS)).astype(np.float32) / 255
    al = a
    if rim:
        d = cv2.distanceTransform((a < .5).astype(np.uint8), cv2.DIST_L2, 5)
        al = np.clip(rim + .5 - d, 0, 1)
    c = np.array(col, np.float32) * (1 + .12 * (fbm(S, S, 40, int(sum(col))) - .5))[..., None]
    rgb = CREAM * (1 - a[..., None]) + c * a[..., None] if rim else np.broadcast_to(c, (S, S, 3))
    return np.dstack([rgb, al * 255])


def leaf(d):
    u = S * 4
    pts = [(u * .5, u * .72)]
    for k in range(41):
        t = np.pi * (1.02 + .96 * k / 40)
        r = u * (.46 + .018 * np.sin(k * 2.1) - (.13 if k == 20 else .05 if k in (19, 21) else 0))
        pts.append((u * .5 + r * np.cos(t), u * .66 + r * np.sin(t) * 1.12))
    d.polygon(pts, fill=255)
    d.line([(u * .5, u * .70), (u * .53, u * .96)], fill=255, width=u // 34)


def petal(d):
    u = S * 4
    d.polygon([(u * (.5 + .27 * np.sin(np.pi * t) * s), u * (.08 + .84 * t)) for s, r in ((1, 1), (-1, -1)) for t in (np.linspace(0, 1, 30) if r > 0 else np.linspace(1, 0, 30))], fill=255)
    d.polygon([(u * .44, 0), (u * .56, 0), (u * .5, u * .16)], fill=0)


def disc(r):
    return lambda d: d.ellipse([S * 4 * (.5 - r), S * 4 * (.5 - r), S * 4 * (.5 + r), S * 4 * (.5 + r)], fill=255)


def cloud(bl):
    def f(d):
        u = S * 4
        for x, y, r in bl:
            d.ellipse([u * (x - r), u * (y - r), u * (x + r), u * (y + r)], fill=255)
        d.rectangle([u * .14, u * .55, u * .86, u * .66], fill=255)
    return f


def moon(d):
    disc(.36)(d)
    u = S * 4
    d.ellipse([u * .30, u * .06, u * .94, u * .70], fill=0)


def star(d):
    u = S * 4
    d.polygon([(u * (.5 + (.40 if k % 2 == 0 else .17) * np.sin(np.pi * k / 5)), u * (.5 - (.40 if k % 2 == 0 else .17) * np.cos(np.pi * k / 5))) for k in range(10)], fill=255)


cells = [cell(leaf, (232, 176, 52)), cell(petal, (250, 190, 206)), cell(disc(.40), (250, 252, 255)),
         cell(cloud([(.32, .52, .15), (.50, .42, .20), (.68, .52, .14), (.2, .58, .08), (.8, .58, .08)]), (252, 250, 244), 7),
         cell(cloud([(.30, .55, .11), (.44, .47, .15), (.62, .50, .16), (.2, .6, .06), (.8, .6, .06)]), (252, 250, 244), 7),
         cell(disc(.36), (248, 186, 84), 8), cell(moon, (250, 226, 150), 8), cell(star, (250, 214, 120), 8)]
Image.fromarray(np.clip(cells[0], 0, 255).astype(np.uint8)).save(os.path.join(OUT, 'leaf.png'))
save('bits', np.vstack([np.hstack(cells[:4]), np.hstack(cells[4:])]), 88)
for i, p in enumerate(pages()):
    save(f'page{i + 1}', p, 80)
os.remove(os.path.join(OUT, 'leaf.png'))

# ---- cover (dark green cloth, gold), end paper, page block edge, desk
h, w = 800, 1024
weave = .5 + .25 * np.sin(np.arange(w) * 1.9)[None, :] + .25 * np.sin(np.arange(h) * 1.9)[:, None]
cov = np.array([42, 74, 62], np.float32) * (.86 + .16 * weave + .22 * (fbm(h, w, 200, 41) - .5) + .10 * (noise(h, w, 2, 42) - .5))[..., None]
yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
e = np.minimum.reduce([xx, w - xx, yy, h - yy])
wear = np.clip((fbm(h, w, 34, 43) - .42 - e / 60) * 5, 0, 1)[..., None]
cov = cov * (1 - wear * .7) + np.array([150, 140, 112]) * wear * .7
im = Image.new('L', (w * 2, h * 2))
d = ImageDraw.Draw(im)
for k, wd in ((52, 5), (68, 2)):
    d.rectangle([k * 2, k * 2, (w - k) * 2, (h - k) * 2], outline=255, width=wd * 2)
d.text((w, h * .84), '附中', font=ImageFont.truetype('C:/Windows/Fonts/STXINGKA.TTF', 460), fill=255, anchor='mm')
d.text((w, h * 1.46), '十里店南街21号', font=ImageFont.truetype(KAI, 84), fill=255, anchor='mm')
a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32)[..., None] / 255 * np.clip(.62 + .8 * (fbm(h, w, 26, 44)[..., None]), 0, 1)
save('cover', cov * (1 - a) + np.array([226, 186, 108]) * a, 84)
h, w = 1024, 1024
x = np.arange(w, dtype=np.float32)
g = fbm(h, w, 300, 51)
gx = fbm(h, w, 26, 52)
v = np.zeros((h, w), np.float32)
base = cv2.resize(np.random.default_rng(6).random((w // 3, 1)).astype(np.float32), (1, w))[:, 0]
for y in range(0, h):
    v[y] = base[np.clip((y + (g[y] - .5) * 90).astype(int), 0, w - 1)]
fine = cv2.GaussianBlur(np.random.default_rng(7).random((h, w)).astype(np.float32), (0, 0), sigmaX=40, sigmaY=.8)
fine = (fine - fine.mean()) / fine.std()
desk = np.array([104, 66, 40], np.float32) * (.80 + .22 * v + .07 * fine + .25 * (gx - .5))[..., None]
for y in (0, h // 2):
    desk[max(0, y - 2):y + 3] *= .45
save('desk', desk, 80)
json.dump(meta, open(os.path.join(OUT, 'book.json'), 'w'), separators=(',', ':'))
print('total', total // 1024, 'KB', len(os.listdir(OUT)), 'files')

# ---- the blackboard: 2048 x 1152, wiped many times, old lessons still faintly there
h, w = 1152, 2048
bd = np.array([40, 66, 55], np.float32) * (1 + .22 * (fbm(h, w, 500, 61) - .5) + .10 * (noise(h, w, 1.8, 62) - .5))[..., None]
im = Image.new('L', (w, h))
d = ImageDraw.Draw(im)
F = lambda s, f=KAI: ImageFont.truetype(f, s)
TT = 'C:/Windows/Fonts/timesi.ttf'
for x, y, s, f in ((150, 120, 'y = ax² + bx + c', F(66, TT)), (1330, 150, 'F = ma', F(92, TT)), (180, 860, 'sin²α + cos²α = 1', F(70, TT)),
                   (1240, 900, 'E = mc²', F(84, TT)), (760, 90, '2H₂ + O₂ = 2H₂O', F(58, 'C:/Windows/Fonts/cambria.ttc')), (820, 960, '作业：', F(64))):
    d.text((x, y), s, font=f, fill=255)
d.arc([1500, 420, 1900, 820], 0, 360, fill=255, width=4)
d.line([(1500, 620), (1900, 620)], fill=255, width=4)
d.line([(1700, 420), (1850, 752), (1500, 620), (1700, 420)], fill=255, width=4)
gh = np.asarray(im).astype(np.float32) / 255
sm = cv2.GaussianBlur(gh, (0, 0), sigmaX=16, sigmaY=5) * 1.2 + cv2.GaussianBlur(gh, (0, 0), 1.2) * .30
bd += (sm * (.35 + .8 * fbm(h, w, 90, 63)) * 34)[..., None]
sw = np.zeros((h, w), np.float32)
r = np.random.default_rng(8)
for i in range(60):                                          # the wiper's ways
    x0, y0, L, wd = r.random() * w - 200, r.random() * h, w * (.2 + .5 * r.random()), int(50 + 90 * r.random())
    pts = np.array([[x0 + L * t, y0 - 60 * np.sin(np.pi * t) + (r.random() * 2) + 40 * t] for t in np.linspace(0, 1, 24)], np.int32)
    ly = np.zeros((h // 2, w // 2), np.float32)
    cv2.polylines(ly, [pts // 2], False, 1.0, wd // 2, cv2.LINE_AA)
    sw += cv2.resize(cv2.GaussianBlur(ly, (0, 0), 4), (w, h)) * (.4 + r.random())
stre = cv2.GaussianBlur(np.random.default_rng(9).random((h, w)).astype(np.float32), (0, 0), sigmaX=50, sigmaY=1.2)
stre = (stre - stre.mean()) / stre.std()
bd += (np.clip(sw, 0, 5) * (3.4 + 1.5 * stre))[..., None] * np.array([1, 1.02, 1.0])
Image.fromarray(np.clip(bd, 0, 255).astype(np.uint8)).save(os.path.join(OUT, '..', 'board.webp'), quality=84, method=6)
print('board', os.path.getsize(os.path.join(OUT, '..', 'board.webp')) // 1024, 'KB')
