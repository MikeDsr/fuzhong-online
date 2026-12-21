"""Textures for the 教学楼 interior (blender/campus/teach_in.py). They are generated here; no photo is copied.

  python blender/tools/make_interior_tex.py

Writes blender/campus/tex/tin_*.png. Tiling surfaces cover SIZE metres (world-space UVs, like the
ground textures in make_textures.py). Colours are read off the Douyin vlog frames in
refs/teach_in/douyin_vlog/ (the camera there has a cold, blue white balance, so the greys are taken a
little warmer than they look in the frames).

  tin_floor_beige  classroom floor: 600 mm cream ceramic tiles (t356, t358)
  tin_floor_grey   corridor floor: 600 mm light grey tiles (t013.5, t113)
  tin_wtile        corridor dado: light grey 600 x 300 wall tiles, 1.2 m high (t113)
  tin_ceil         corridor ceiling: 600 mm mineral fibre tiles in a white T-bar grid (t113)
  tin_marble       1F lobby floor: polished pink-grey speckled granite, 800 mm slabs with fine joints
                   (owner photo refs/teach_in/owner/atrium_down_from_bridge.jpg; vlog2 t118, t120)
  tin_brick        red brick-tile cladding of the lobby and corridor piers (vlog2 t118, grid_5 43 s)
  tin_terrazzo     stair treads and landings: grey terrazzo. GUESS (no photo of the stairs)
  tin_painting     the big picture on the classroom back wall: a PLACEHOLDER of warm mountains under a
                   red sky. The real one (a painted scene with figures and a title) is not copied.
  tin_board        corridor display board: a cork-yellow board with blank notes and photos (the real
                   boards hold class work; their content is not invented)
  tin_clock        wall clock face (generic: ticks and the numbers 1-12)
  tin_warning      the yellow electrical warning label on the corridor box (t113: 有电危险 under a
                   lightning triangle)
  tin_exit         green exit sign (t113: a lit green box with a running figure): pictogram only
  tin_firesign     the label on the stair fire doors (vlog2 grid_3 92 s): 常闭防火门 / 请保持关闭 over a row of
                   pictograms (drawn here as plain icons)
  tin_screen       the atrium LED screen (vlog2 t089): red title bar, white page, a photo block. The real
                   content changes; no text is drawn
  tin_honor        red-framed display panels on the lobby walls (blank: their content is not copied)
  tin_plaques      the row of bronze/gold award plaques high on the lobby wall (blank plates)
  tin_notice       dark notice board with pinned sheets (blank)
  tin_photos       the wall of portrait photos in the rear lobby (owner frame, WeChat vlog 2:45): a grid of
                   small framed photos, drawn as blank grey-toned plates (no faces copied)
  tin_relief       PLACEHOLDER for the carved stone reliefs high on the atrium walls (vlog2 t089, t117): a
                   beige stone panel with soft abstract carving; the real figures are not copied
"""
import json
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'blender', 'campus', 'tex')
SIZE = {'tin_floor_beige': 2.4, 'tin_floor_grey': 2.4, 'tin_wtile': 2.4, 'tin_ceil': 2.4,
        'tin_marble': 3.2, 'tin_terrazzo': 1.0, 'tin_brick': 1.26}
FONT = 'C:/Windows/Fonts/msyhbd.ttc'          # 微软雅黑 Bold, for the warning label
rng = np.random.default_rng(23)


def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def srgb2lin(c):
    c = np.asarray(c, float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def noise(n, scale, octaves=4, persist=0.5, m=None):
    """Tileable fractal noise in [-1, 1] (n x m)."""
    m = m or n
    out = np.zeros((n, m))
    amp, tot = 1.0, 0.0
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(m) * m, indexing='ij')
    r = np.sqrt(fx ** 2 + fy ** 2)
    for _ in range(octaves):
        k0 = scale
        spec = np.exp(-((r - k0) / (0.6 * k0 + 0.5)) ** 2) * (rng.normal(size=(n, m)) + 1j * rng.normal(size=(n, m)))
        f = np.real(np.fft.ifft2(spec))
        f /= np.abs(f).max() + 1e-9
        out += amp * f
        tot += amp
        amp *= persist
        scale *= 2
    return out / tot


def save(name, rgb_lin):
    os.makedirs(OUT, exist_ok=True)
    img = (lin2srgb(rgb_lin) * 255 + 0.5).astype(np.uint8)
    Image.fromarray(img).save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name, img.shape)


def save_img(name, im):
    im.save(os.path.join(OUT, f'{name}.png'), optimize=True)
    print('wrote', name, im.size)


def grid(n, S, pw, ph, gw, phase_v=0.0):
    """Tile grid over an S x S m texture: returns (tile index map, grout mask 0..1).
    pw, ph tile size (m), gw grout width (m), phase_v shifts the rows (m). Row 0 of the image is the TOP
    (v = 1), as Blender maps it."""
    ys, xs = np.mgrid[0:n, 0:n]
    u = (xs + 0.5) / n * S
    v = (1.0 - (ys + 0.5) / n) * S - phase_v
    iu, iv = np.floor(u / pw), np.floor(v / ph)
    du = np.minimum(u - iu * pw, (iu + 1) * pw - u)
    dv = np.minimum(v - iv * ph, (iv + 1) * ph - v)
    d = np.minimum(du, dv)
    g = np.clip(1.0 - (d - gw / 2) / (0.6 * S / n), 0, 1)       # 1 in the joint, soft edge
    return (iu * 131 + iv * 17).astype(int), g


def tiles(name, n, S, pw, ph, base, var, grout, gw, mottle=0.05, phase_v=0.0, sheen=0.0):
    idx, g = grid(n, S, pw, ph, gw, phase_v)
    shade = rng.normal(0, var, size=4096)[idx % 4096]
    m = noise(n, 6, 4) * mottle + noise(n, 60, 2) * mottle * 0.5
    col = np.asarray(base)[None, None, :] * (1 + shade + m)[..., None]
    if sheen:
        col *= (1 + sheen * noise(n, 3, 2))[..., None]
    col = col * (1 - g[..., None]) + np.asarray(grout)[None, None, :] * g[..., None]
    save(name, col)


def floor_beige():
    tiles('tin_floor_beige', 1024, SIZE['tin_floor_beige'], 0.6, 0.6, srgb2lin((214, 204, 186)), 0.025,
          srgb2lin((176, 170, 160)), 0.004, mottle=0.06)


def floor_grey():
    tiles('tin_floor_grey', 1024, SIZE['tin_floor_grey'], 0.6, 0.6, srgb2lin((178, 176, 170)), 0.03,
          srgb2lin((140, 138, 134)), 0.004, mottle=0.05, sheen=0.05)


def wall_tile():
    # rows line up with every floor: Z0 = 0.45 and the storey height 3.6 are multiples of 0.15 / 0.3,
    # so the joints sit at z = 0.15 + 0.3 k (phase 0.15)
    tiles('tin_wtile', 1024, SIZE['tin_wtile'], 0.6, 0.3, srgb2lin((206, 208, 204)), 0.02,
          srgb2lin((160, 162, 160)), 0.004, mottle=0.03, phase_v=0.15)


def ceiling():
    n, S = 1024, SIZE['tin_ceil']
    idx, g = grid(n, S, 0.6, 0.6, 0.018)
    pin = (noise(n, 300, 1) > 0.55).astype(float) * 0.08          # pinholes of the mineral tiles
    v = 0.74 * (1 + 0.03 * noise(n, 8, 3)) - pin
    col = np.stack([v, v * 0.995, v * 0.985], -1)
    bar = srgb2lin((232, 232, 230))
    col = col * (1 - g[..., None]) + bar[None, None, :] * g[..., None]
    save('tin_ceil', col)


def marble():
    n, S = 1024, SIZE['tin_marble']
    idx, g = grid(n, S, 0.8, 0.8, 0.0015)
    shade = rng.normal(0, 0.025, size=4096)[idx % 4096]
    base = srgb2lin((172, 140, 130))
    a = noise(n, 30, 3)
    dark = np.clip((noise(n, 300, 1) - 0.12) / 0.3, 0, 1)
    light = np.clip((noise(n, 260, 1) - 0.25) / 0.3, 0, 1)
    col = base[None, None, :] * (1 + shade + 0.05 * a)[..., None]
    col = col * (1 - 0.55 * dark[..., None]) + srgb2lin((224, 214, 208))[None, None, :] * (0.6 * light[..., None])
    col = col * (1 - g[..., None]) + srgb2lin((130, 110, 104))[None, None, :] * g[..., None]
    save('tin_marble', col)


def terrazzo():
    n = 1024
    a = noise(n, 10, 3)
    chips = np.clip((noise(n, 180, 1) - 0.25) / 0.5, 0, 1)
    dark = np.clip((noise(n, 140, 1) - 0.45) / 0.4, 0, 1)
    v = 0.42 + 0.03 * a + 0.12 * chips - 0.18 * dark
    col = np.stack([v, v * 0.99, v * 0.97], -1)
    save('tin_terrazzo', col)


# ---------------------------------------------------------------- pictures
def painting(W=2048, H=532):
    """PLACEHOLDER for the classroom back-wall picture: a red-orange sky over dark mountains with snow on
    the left (the real one has figures and a title, which are not copied)."""
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    sky = np.stack([0.75 - 0.25 * y + 0 * x, 0.18 + 0.20 * y + 0 * x, 0.08 + 0.05 * y + 0 * x], -1)
    sky = np.broadcast_to(sky, (H, W, 3)).copy()
    sky[..., 0] *= 1 + 0.1 * noise(H, 4, 3, m=W)
    img = (lin2srgb(sky) * 255).astype(np.uint8)
    im = Image.fromarray(img)
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(5)
    for layer, (col, base, amp) in enumerate([((120, 80, 90), 0.45, 0.25), ((70, 40, 45), 0.62, 0.22),
                                              ((40, 25, 30), 0.80, 0.15)]):
        pts = [(0, H)]
        hh = base
        for i in range(0, W + 64, 64):
            hh = np.clip(hh + r.normal(0, 0.05), base - amp, base + amp)
            pts.append((i, int(H * hh)))
        pts.append((W, H))
        d.polygon(pts, fill=col)
        if layer == 0:                                     # snow caps on the far range, left half
            for (px, py) in pts[1:-1]:
                if px < W * 0.45 and py < H * 0.42:
                    d.polygon([(px - 40, py + 30), (px, py), (px + 40, py + 30)], fill=(235, 235, 240))
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W - 1, H - 1), outline=(245, 245, 245), width=10)
    save_img('tin_painting', im)


def board(W=1024, H=427):
    """Corridor display board: yellow cork board, blank notes and photo blocks, a red border."""
    im = Image.new('RGB', (W, H), (214, 178, 96))
    px = np.asarray(im).astype(float)
    px *= (1 + 0.06 * noise(H, 30, 2, m=W))[..., None]
    im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(9)
    for _ in range(26):
        w, h = r.integers(70, 150), r.integers(60, 120)
        x, y = r.integers(20, W - w - 20), r.integers(20, H - h - 20)
        if r.random() < 0.35:                               # photo: a soft colour block
            c = tuple(int(v) for v in r.integers(60, 200, 3))
            d.rectangle((x, y, x + w, y + h), fill=(240, 240, 236))
            d.rectangle((x + 5, y + 5, x + w - 5, y + h - 5), fill=c)
        else:                                               # note: pale paper with faint ruled lines
            c = [(250, 250, 246), (255, 236, 236), (232, 244, 255), (240, 255, 236)][r.integers(0, 4)]
            d.rectangle((x, y, x + w, y + h), fill=c, outline=(200, 196, 180))
            for ly in range(y + 14, y + h - 8, 12):
                d.line((x + 8, ly, x + w - 8, ly), fill=(212, 212, 214), width=1)
    d.rectangle((0, 0, W - 1, H - 1), outline=(176, 40, 32), width=12)
    save_img('tin_board', im)


def clock(N=512):
    im = Image.new('RGB', (N, N), (240, 240, 236))
    d = ImageDraw.Draw(im)
    c = N / 2
    for i in range(60):
        a = math.radians(i * 6)
        r0 = N * (0.40 if i % 5 else 0.36)
        r1 = N * 0.44
        d.line((c + r0 * math.sin(a), c - r0 * math.cos(a), c + r1 * math.sin(a), c - r1 * math.cos(a)),
               fill=(30, 30, 30), width=6 if i % 5 == 0 else 2)
    try:
        f = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 40)
    except OSError:
        f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 40)
    for h in range(1, 13):
        a = math.radians(h * 30)
        r0 = N * 0.29
        d.text((c + r0 * math.sin(a), c - r0 * math.cos(a)), str(h), fill=(20, 20, 20), font=f, anchor='mm')
    # (the hands are 3D now, teach_in.wall_clock: 8:51 as in t004)
    save_img('tin_clock', im)


def warning(W=400, H=460):
    """有电危险 label (t113): yellow card, black lightning triangle, the text under it."""
    im = Image.new('RGB', (W, H), (238, 232, 60))
    d = ImageDraw.Draw(im)
    cx, top, s = W / 2, 40, 230
    tri = [(cx, top), (cx - s / 2, top + s * 0.87), (cx + s / 2, top + s * 0.87)]
    d.polygon(tri, fill=(20, 20, 20))
    inner = [(cx, top + 38), (cx - s / 2 + 34, top + s * 0.87 - 18), (cx + s / 2 - 34, top + s * 0.87 - 18)]
    d.polygon(inner, fill=(238, 232, 60))
    bolt = [(cx + 6, top + 70), (cx - 24, top + 135), (cx - 2, top + 135), (cx - 12, top + 180),
            (cx + 24, top + 112), (cx + 2, top + 112)]
    d.polygon(bolt, fill=(220, 30, 20))
    try:
        f = ImageFont.truetype(FONT, 72)
    except OSError:
        f = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', 72)
    d.text((cx, 360), '有电危险', fill=(20, 20, 20), font=f, anchor='mm')
    save_img('tin_warning', im)


def exit_sign(W=512, H=192):
    """Green exit sign: running figure and an arrow, no text."""
    im = Image.new('RGB', (W, H), (40, 200, 90))
    d = ImageDraw.Draw(im)
    w = (250, 255, 250)
    hx, hy = 130, 52
    d.ellipse((hx - 16, hy - 16, hx + 16, hy + 16), fill=w)
    d.line((hx - 6, hy + 18, hx - 30, hy + 80), fill=w, width=18)           # body
    d.line((hx - 30, hy + 80, hx + 10, hy + 120), fill=w, width=14)         # front leg
    d.line((hx - 30, hy + 80, hx - 70, hy + 110), fill=w, width=14)         # back leg
    d.line((hx - 10, hy + 32, hx + 30, hy + 56), fill=w, width=12)          # arms
    d.line((hx - 12, hy + 34, hx - 50, hy + 40), fill=w, width=12)
    d.rectangle((60, 24, 92, 168), outline=w, width=8)                      # door
    d.polygon([(300, 96), (360, 50), (360, 78), (440, 78), (440, 114), (360, 114), (360, 142)], fill=w)
    save_img('tin_exit', im)


def brick(n=1024):
    """Brick tiles 240 x 53 with 10 mm joints, stretcher bond; 1.26 m = 5 bricks across, 20 courses."""
    S = SIZE['tin_brick']
    ys, xs = np.mgrid[0:n, 0:n]
    u = (xs + 0.5) / n * S
    v = (1.0 - (ys + 0.5) / n) * S
    ch = 0.063
    row = np.floor(v / ch)
    uu = u + (row % 2) * 0.125
    col = np.floor(uu / 0.25)
    du = np.minimum(uu - col * 0.25, (col + 1) * 0.25 - uu)
    dv = np.minimum(v - row * ch, (row + 1) * ch - v)
    g = np.clip(1.0 - (np.minimum(du, dv) - 0.005) / (0.6 * S / n), 0, 1)
    idx = (row * 37 + col * 11).astype(int) % 4096
    shade = rng.normal(0, 0.12, size=4096)[idx]
    base = srgb2lin((150, 62, 44))
    c = base[None, None, :] * (1 + shade + 0.08 * noise(n, 40, 2))[..., None]
    c = c * (1 - g[..., None]) + srgb2lin((176, 168, 156))[None, None, :] * g[..., None]
    save('tin_brick', c)


def _font(size):
    for f in (FONT, '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def firesign(W=400, H=300):
    """Fire door label (vlog2 grid_3, 92 s): yellow card, red border, two lines of red text, icons."""
    im = Image.new('RGB', (W, H), (246, 214, 60))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W - 1, H - 1), outline=(214, 30, 24), width=14)
    f = _font(62)
    d.text((W / 2, 70), '常闭防火门', fill=(214, 30, 24), font=f, anchor='mm')
    d.text((W / 2, 150), '请保持关闭', fill=(214, 30, 24), font=f, anchor='mm')
    for i in range(4):
        x0 = 40 + i * 84
        d.rectangle((x0, 200, x0 + 70, 270), fill=(214, 30, 24))
        d.ellipse((x0 + 20, 215, x0 + 50, 255), outline=(250, 250, 250), width=6)
    save_img('tin_firesign', im)


def screen(W=1024, H=480):
    im = Image.new('RGB', (W, H), (236, 238, 240))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 70), fill=(200, 22, 26))
    d.rectangle((24, 20, 150, 52), fill=(240, 240, 240))
    d.rectangle((40, 100, 300, 440), fill=(150, 160, 175))
    d.ellipse((120, 150, 220, 250), fill=(60, 50, 50))
    d.rectangle((95, 250, 245, 440), fill=(40, 50, 70))
    for y in range(110, 440, 26):
        d.line((340, y, W - 40, y), fill=(160, 164, 172), width=8)
    save_img('tin_screen', im)


def led(W=1024, H=470):
    """The atrium LED screen's picture, copied from the photo (vlog2 t089: refs/teach_in/douyin_vlog2/t89.jpg,
    the screen at x 528-898, y 80-250 of the 1280 x 720 frame): red title bar with the words on it as shown,
    a page of text. The student's photo on it is blurred out (a real person: not reproduced)."""
    src = Image.open(os.path.join(ROOT, 'refs', 'teach_in', 'douyin_vlog2', 't89.jpg')).convert('RGB')
    im = src.crop((528, 80, 898, 250))
    box = (8, 32, 108, 152)                      # the portrait on the screen
    face = im.crop(box).filter(ImageFilter.GaussianBlur(9))
    face = Image.blend(face, Image.new('RGB', face.size, (150, 160, 172)), 0.45)
    im.paste(face, box[:2])
    im = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    save_img('tin_led', im)


def esign(W=512, H=320):
    """Electronic class sign by each classroom door (vlog1 t114: landscape, black bezel, a white page with
    the class name and a blue band at the foot). The name is not readable in the frame and differs per
    room: shown as soft blocks, no words."""
    im = Image.new('RGB', (W, H), (238, 242, 246))
    d = ImageDraw.Draw(im)
    for y in range(H):                           # light blue wash toward the foot
        t = max(0.0, (y / H - 0.55) / 0.45)
        c = tuple(int(a * (1 - t) + b * t) for a, b in zip((238, 242, 246), (120, 178, 226)))
        d.line((0, y, W, y), fill=c)
    d.rectangle((0, 0, W, 34), fill=(30, 96, 170))
    d.rectangle((150, 92, 362, 150), fill=(62, 74, 94))          # the class name (unreadable)
    for i, w in enumerate((260, 200, 230)):
        d.rectangle(((W - w) // 2, 182 + i * 22, (W + w) // 2, 190 + i * 22), fill=(130, 140, 150))
    im = im.filter(ImageFilter.GaussianBlur(3.0))
    save_img('tin_esign', im)


# ---------------------------------------------------------------- class names (owner 2026-12-18)
CLASS_X0 = [22.70, 31.40, 58.14, 66.84]          # teach_in.CLASS_X: the classrooms' east ends, east wing then west


def class_names():
    """Which class is in which room: teach_in.ROOMS order (floor 0-4, side S then N, CLASS_X0). The owner asked
    for 高一24班, 高二24班 and 高三24班, the other numbers are free: 1F-2F 高一, 3F-4F 高二, 5F 高三, numbered up
    to 24, the 24th class in the south room by the east stairs on the grade's top floor. Written to
    blender/campus/classes.json (teach_in.py puts each name on the room's sign and door plate)."""
    grade = {0: '高一', 1: '高一', 2: '高二', 3: '高二', 4: '高三'}
    rooms = [(k, sd, x0) for k in range(5) for sd in ('S', 'N') for x0 in CLASS_X0]
    names = {}
    for g in ('高一', '高二', '高三'):
        mine = [r for r in rooms if grade[r[0]] == g]
        top = max(r[0] for r in mine)
        key24 = (top, 'S', 31.40)
        rest = [r for r in mine if r != key24]
        for i, r in enumerate(rest):
            names[r] = f'{g}{24 - len(rest) + i}班'
        names[key24] = f'{g}24班'
    out = [dict(floor=k, side=sd, x0=x0, name=names[(k, sd, x0)]) for k, sd, x0 in rooms]
    # owner 2026-12-20: the rooms at the corridor ends (both towers and wings, 1F-5F) and the classrooms of the
    # 4F block through the west 连廊 (3F-4F) are classrooms too. Their numbers fill each grade up to 24 (the
    # rooms above keep theirs): ends 1F-2F 高一 1-6, 3F-4F 高二 1-6, 5F 高三 13-15, the 4F block 高三 1-12.
    # (Keys as teach_in.XROOMS: floor, side, the room's east wall line. Two rooms of the 4F block, the small one
    # by its stair and the deep one at its west end, get no class: blank sign, no plate.)
    n = {'高一': 0, '高二': 0, '高三': 12}
    for k in range(5):
        g = grade[k]
        for sd, x0 in (('S', 15.05), ('S', 75.54), ('N', 75.54)):   # (the north-east one: toilets, owner)
            n[g] += 1
            out.append(dict(floor=k, side=sd, x0=x0, name=f'{g}{n[g]}班'))
    i = 0
    for k in (2, 3):
        for sd, x0 in (('N', 94.57), ('N', 103.63), ('S', 85.50), ('S', 93.70), ('S', 100.90), ('S', 108.10)):
            i += 1
            out.append(dict(floor=k, side=sd, x0=x0, name=f'高三{i}班'))
    with open(os.path.join(ROOT, 'blender', 'campus', 'classes.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    return out


def esign_atlas(classes, CW=384, CH=240, COLS=8):
    """The electronic class signs (vlog1 t114): one cell per room, the class name large on the white page,
    a blue bar at the top, soft lines (no words) under the name, the blue wash at the foot."""
    rows = (len(classes) + COLS - 1) // COLS
    at = Image.new('RGB', (CW * COLS, CH * rows), (238, 242, 246))
    f = _font(int(CH * 0.26))
    for i, c in enumerate(classes):
        im = Image.new('RGB', (CW, CH), (238, 242, 246))
        d = ImageDraw.Draw(im)
        for y in range(CH):
            t = max(0.0, (y / CH - 0.62) / 0.38)
            col = tuple(int(a * (1 - t) + b * t) for a, b in zip((238, 242, 246), (120, 178, 226)))
            d.line((0, y, CW, y), fill=col)
        d.rectangle((0, 0, CW, int(CH * 0.11)), fill=(30, 96, 170))
        bb = d.textbbox((0, 0), c['name'], font=f)
        d.text(((CW - (bb[2] - bb[0])) / 2 - bb[0], CH * 0.24 - bb[1]), c['name'], fill=(28, 44, 78), font=f)
        for j, w in enumerate((0.55, 0.42, 0.48)):
            y = int(CH * (0.64 + j * 0.075))
            d.rectangle((int(CW * (1 - w) / 2), y, int(CW * (1 + w) / 2), y + 4), fill=(150, 160, 170))
        im = im.filter(ImageFilter.GaussianBlur(0.7))
        at.paste(im, ((i % COLS) * CW, (i // COLS) * CH))
    save_img('tin_esigns', at)
    return COLS, rows


def plate_atlas(classes, CW=128, CH=176, COLS=8):
    """Blue door plate over each front door: the class name in white, grade over number."""
    rows = (len(classes) + COLS - 1) // COLS
    at = Image.new('RGB', (CW * COLS, CH * rows), (24, 84, 160))
    f = _font(int(CH * 0.27))
    for i, c in enumerate(classes):
        im = Image.new('RGB', (CW, CH), (24, 84, 160))
        d = ImageDraw.Draw(im)
        d.rectangle((5, 5, CW - 6, CH - 6), outline=(210, 225, 240), width=2)
        for j, t in enumerate((c['name'][:2], c['name'][2:])):
            bb = d.textbbox((0, 0), t, font=f)
            d.text(((CW - (bb[2] - bb[0])) / 2 - bb[0], CH * (0.16 + j * 0.40) - bb[1]), t, fill=(248, 250, 252), font=f)
        at.paste(im, ((i % COLS) * CW, (i // COLS) * CH))
    save_img('tin_plates', at)


def honor(W=1024, H=640):
    """Red-framed display panel: red header band, white board, blank photo and text blocks."""
    im = Image.new('RGB', (W, H), (250, 248, 244))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 110), fill=(196, 30, 30))
    d.polygon([(0, 110), (W * 0.6, 110), (W * 0.45, 170), (0, 170)], fill=(220, 120, 60))
    r = np.random.default_rng(3)
    for i in range(6):
        x = 40 + (i % 3) * 330
        y = 200 + (i // 3) * 210
        d.rectangle((x, y, x + 110, y + 150), fill=tuple(int(v) for v in r.integers(110, 190, 3)))
        for k in range(5):
            d.line((x + 125, y + 15 + k * 28, x + 300, y + 15 + k * 28), fill=(170, 170, 170), width=8)
    d.rectangle((0, 0, W - 1, H - 1), outline=(150, 20, 20), width=18)
    save_img('tin_honor', im)


def plaques(W=1024, H=128):
    im = Image.new('RGB', (W, H), (230, 228, 222))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(4)
    x = 8
    while x < W - 60:
        w = int(r.integers(70, 110))
        c = [(176, 140, 70), (150, 104, 60), (120, 40, 36), (196, 170, 110)][int(r.integers(0, 4))]
        d.rectangle((x, 14, x + w, H - 14), fill=c, outline=(90, 70, 40), width=3)
        d.rectangle((x + 12, 34, x + w - 12, H - 34), outline=(220, 200, 150), width=2)
        x += w + 10
    save_img('tin_plaques', im)


def notice(W=1024, H=600):
    im = Image.new('RGB', (W, H), (62, 66, 70))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(6)
    for _ in range(16):
        w, h = int(r.integers(60, 120)), int(r.integers(80, 150))
        x, y = int(r.integers(10, W - w - 10)), int(r.integers(10, H - h - 10))
        d.rectangle((x, y, x + w, y + h), fill=(240, 240, 236))
        for ly in range(y + 12, y + h - 8, 12):
            d.line((x + 8, ly, x + w - 8, ly), fill=(200, 200, 204), width=1)
    d.rectangle((0, 0, W - 1, H - 1), outline=(170, 170, 170), width=12)
    save_img('tin_notice', im)


def photos(W=1024, H=544):
    im = Image.new('RGB', (W, H), (236, 236, 232))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(8)
    cols, rows = 16, 7
    cw, rh = W / cols, H / rows
    for i in range(cols):
        for j in range(rows):
            x0, y0 = i * cw + 5, j * rh + 5
            v = int(r.integers(60, 170))
            d.rectangle((x0, y0, x0 + cw - 10, y0 + rh - 10), fill=(v, v, v + 6), outline=(40, 40, 40), width=2)
            d.ellipse((x0 + cw * 0.3, y0 + rh * 0.15, x0 + cw * 0.62, y0 + rh * 0.55), fill=(v + 40, v + 36, v + 34))
    save_img('tin_photos', im)


def relief(W=1024, H=768):
    """PLACEHOLDER relief: beige stone, soft abstract shapes lit from above (no figures)."""
    n = noise(H, 6, 4, m=W)
    sh = np.clip((n - 0.1) * 3, -1, 1)
    gy = np.gradient(sh, axis=0)
    shade = 1 + 0.9 * gy * 10
    base = srgb2lin((206, 196, 176))
    c = base[None, None, :] * np.clip(shade, 0.7, 1.2)[..., None] * (1 + 0.04 * noise(H, 80, 2, m=W))[..., None]
    save('tin_relief', c)


if __name__ == '__main__':
    floor_beige()
    floor_grey()
    wall_tile()
    ceiling()
    marble()
    terrazzo()
    painting()
    board()
    clock()
    warning()
    exit_sign()
    brick()
    firesign()
    screen()
    led()
    esign()
    cls = class_names()
    esign_atlas(cls)
    plate_atlas(cls)
    honor()
    plaques()
    notice()
    relief()
    photos()
