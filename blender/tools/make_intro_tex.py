"""Chalk handwriting for the web's opening (web/src/stage.ts) -> web/public/assets/ui/intro/chalk.webp + chalk.json.

  python blender/tools/make_intro_tex.py          (deterministic; numpy, Pillow, opencv, scipy)

One cell per character. Red = when the chalk gets there (0..254 along the ink, in the true stroke order), green = how
much chalk lies there. chalk.json has every stroke's way (cell units 0..1), so that the piece of chalk can follow it.
STROKES: the middle line of every stroke in writing order, on a 100 x 100 grid over the glyph (STKaiti); each line is
pulled onto the middle of the ink before it is used.
"""
import json
import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import cKDTree

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')
OUT = os.path.join(ROOT, 'web', 'public', 'assets', 'ui', 'intro')
LINE = '十里店南街21号，千山风雪，一灯年少'          # chosen by the owner 2026-12-22
CELL, COLS, SS = 320, 6, 2
STROKES = {
    '十': '17,49 50,43.5 87,41.5|49,18 52.5,50 51.5,90',
    '里': '28,29 34,42 36,56|30,29.5 67,25 74,29 70,42 64,55|41,42 60,39.5|36,54 62,52|50,30 50,55 49,80|33,69.5 65,65|15,84 50,80 87,81',
    '店': '48,15 56,22|35,30 60,27 75,25|32,29 32,45 24,70 9,87|51,36 55,42 53,65|55,48 74,46|37,66 41,73 43,87|41,68 67,64 74,67 69,81|44,83 70,81',
    '南': '35,32.5 66,28|48,13 52,18 45,45|21,46 25,55 24,81|24,47 55,42.5 76,41 82,45 78,75 72,88 65,79|39,49 43,55|54,45 58,48 50,58|36,61 62,57|34,70 65,66|48,60 48,82',
    '街': '34,18 36,23 20,38|33,36 33,43 9,69|31,52 31,70 29,85|42,37 60,33|48,16 53,20 51,45|36,49 63,42.5|40,60 59,55|48,49 52,52 51,68|36,72 62,66.5|66,34 82,29.5|61,49 92,44|71,50 75,55 75,78 71,90 63,80',
    '2': '35,39 38,29 50,25 63,33 62,45 50,60 34,78 60,77.5 66,70',
    '1': '36,36 50,26 52,30 52,78|41,79 59,79',
    '号': '37,23 41,29 43,40|41,24 60,20 69,23 65,35|43,38 65,36|17,51 50,46 87,46|45,49 48,53 39,63 62,58 67,63 62,83 53,90 45,82',
    '，': '27,73 33,78 31,88 23,95',
    '一': '17,56 50,53 87,50',
    '风': '27,30 31,40 28,65 14,87|30,31 50,28 66,24 72,28 67,45 70,72 80,85 89,88 88,73|53,37 57,41 47,62 32,78|38,44 50,58 60,76',
    '千': '64,22 55,27 45,31.5 34,35|18,53 50,49.5 77,47 86,49|50,33 52.5,40 52,70 50.5,94',
    '山': '46,24 51,29 50,50 49.8,70|22,54 27.5,60 28,70 24.5,78 35,75 52,71 74,68.5|75,46 79.5,51 77.5,68 75,83',
    '雪': '37,23.5 50,21.5 64,20|25.5,34 23,43 19,51|28,37.5 50,34 75,31.5 82,35.5 73.5,41|48,25 49.5,35 48.5,57|34,43.5 40,46|33,53.5 39,56|58,41 65,43.5|57.5,50 65,53|29,65 48,62.5 66,61 69.5,65 67,73 65.5,83|34,75 48,73 59,72.5|29,87 48,84.5 68,83.5',
    '灯': '18,42 22,47 24,53|46.5,31 44,36 37.5,41|32,18 36,23 35,45 32,63 24,75 14.5,82.5|35.5,61 41,66 43.5,72|48,41 65,38 80,36 87,37.5|65,41.5 68,46 68,75 65.5,83 55,76.5',
    '年': '43,18 46,21 39,33 28,42.5|42,31 55,30 70,25.5|38,46.5 55,44 73,41|33.5,46 37.5,51 39,59|15,64 40,61 60,58.5 80,57 88,59.5|53.5,33 56,38 55.5,65 54,94',
    '少': '48,18 53,22 52.5,40 51.5,56|31.5,37 31,45 27,56|69.5,34 78,37.5 84,42|65,45 67.5,50 58,66 42,81 20.5,91',
}
font = ImageFont.truetype('C:/Windows/Fonts/STKAITI.TTF', int(CELL * .88) * SS)
rng = np.random.default_rng(3)


def noise(scale, h, w):
    g = rng.random((int(h / scale) + 2, int(w / scale) + 2)).astype(np.float32)
    return cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)


def dense(p, step):
    out = [p[0]]
    for a, b in zip(p, p[1:]):
        n = max(1, int(np.hypot(*(b - a)) / step))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return np.array(out)


def glyph(ch):
    n = CELL * SS
    im = Image.new('L', (n, n))
    ImageDraw.Draw(im).text((n / 2, n / 2), ch, font=font, fill=255, anchor='mm')
    big = np.asarray(im)
    a = cv2.resize(big.astype(np.float32) / 255, (CELL, CELL), interpolation=cv2.INTER_AREA)
    ink = a > .4
    dt = cv2.GaussianBlur(cv2.distanceTransform(ink.astype(np.uint8), cv2.DIST_L2, 5), (0, 0), 1.0)
    lines = []
    for s in STROKES[ch].split('|'):
        p = dense(np.array([[float(v) for v in q.split(',')] for q in s.split()]) * CELL / 100, 3.0)
        for _ in range(3):                                # onto the middle of the ink, across the stroke only
            t = np.gradient(p, axis=0)
            t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-6)[:, None]
            nrm = np.stack([-t[:, 1], t[:, 0]], 1)
            best, bv = np.zeros(len(p)), np.full(len(p), -1.0)
            for o in np.arange(-9, 9.1, 1):
                q = p + nrm * o
                v = dt[np.clip(q[:, 1].round().astype(int), 0, CELL - 1), np.clip(q[:, 0].round().astype(int), 0, CELL - 1)] - abs(o) * .22
                m = v > bv
                best[m], bv[m] = o, v[m]
            k = np.ones(5) / 5
            best = np.convolve(np.pad(best, 2, mode='edge'), k, 'valid')
            p = p + nrm * best[:, None]
        lines.append(p)
    L = [float(np.hypot(*np.diff(p, axis=0).T).sum()) for p in lines]
    tot, at, P, T, spans = sum(L), 0.0, [], [], []
    for p, l in zip(lines, L):
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        P.append(p)
        T.append((at + d) / tot)
        spans.append([round(at / tot, 4), round((at + l) / tot, 4)])
        at += l
    ys, xs = np.mgrid[0:CELL, 0:CELL]
    dist, i = cKDTree(np.concatenate(P)).query(np.stack([xs, ys], -1).reshape(-1, 2))
    time = np.concatenate(T)[i].reshape(CELL, CELL).astype(np.float32)
    off = float(dist.reshape(CELL, CELL)[ink].max())
    # chalk: solid in the middle, breaking up over the board's grain towards the rims, a few dry streaks
    soft = cv2.GaussianBlur(a, (0, 0), 1.0)
    core = np.clip(dt / 7.0, 0, 1)
    g = .55 * noise(1.5, CELL, CELL) + .30 * noise(3.2, CELL, CELL) + .15 * noise(11, CELL, CELL)
    c = np.clip(soft * 1.5 - .2, 0, 1) * np.clip((g - .47 + .42 * core) / .26, .0, 1)
    c = np.maximum(c, .30 * soft * soft)
    c = np.maximum(c, .10 * cv2.GaussianBlur(a, (0, 0), 5) * (g > .5))       # dust beside the stroke
    way = [[[round(float(x) / CELL, 4), round(float(y) / CELL, 4)] for x, y in p[::3].tolist() + [p[-1].tolist()]] for p in lines]
    return np.dstack([np.clip(time * 254, 0, 254), np.clip(c * 255, 0, 255), np.zeros_like(c)]).astype(np.uint8), way, spans, off


chars = list(dict.fromkeys(LINE))
rows = (len(chars) + COLS - 1) // COLS
sheet = np.zeros((rows * CELL, COLS * CELL, 3), np.uint8)
meta = {}
for i, ch in enumerate(chars):
    im, way, spans, off = glyph(ch)
    y, x = divmod(i, COLS)
    sheet[y * CELL:(y + 1) * CELL, x * CELL:(x + 1) * CELL] = im
    meta[ch] = {'at': [x, y], 'way': way, 'ink': spans}
    if off > 17:
        print('check', ch, 'ink', round(off, 1), 'px from any stroke')
os.makedirs(OUT, exist_ok=True)
Image.fromarray(sheet).save(os.path.join(OUT, 'chalk.webp'), lossless=True, method=6)
json.dump({'cell': CELL, 'cols': COLS, 'rows': rows, 'chars': meta}, open(os.path.join(OUT, 'chalk.json'), 'w', encoding='utf8'), ensure_ascii=False, separators=(',', ':'))
print(len(chars), 'characters', sum(len(m['way']) for m in meta.values()), 'strokes', os.path.getsize(os.path.join(OUT, 'chalk.webp')) // 1024, 'KB')
if '--check' in sys.argv:                                 # a picture: colour = order, dots = the chalk's way
    hsv = np.dstack([(sheet[..., 0] * .62).astype(np.uint8), np.full(sheet.shape[:2], 230, np.uint8), sheet[..., 1]])
    v = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    for m in meta.values():
        for s in m['way']:
            q = (np.array(s) + m['at']) * CELL
            cv2.polylines(v, [q.astype(np.int32)], False, (255, 255, 255), 1)
            cv2.circle(v, tuple(int(k) for k in q[0]), 4, (255, 255, 255), -1)
    cv2.imwrite(sys.argv[-1], cv2.resize(v, None, fx=.8, fy=.8, interpolation=cv2.INTER_AREA))
