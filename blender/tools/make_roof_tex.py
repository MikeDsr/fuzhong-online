"""Tileable textures of the 教学楼 wing roofs (refs/teach_old/topdown_*.jpg, drone shots), blender/campus/tex/:
  roof_tile.png  3.0 m: small terracotta tiles, a wide dark joint every 3 m both ways, soot and lichen patches
  roof_felt.png  3.0 m: grey bitumen felt rolls 1 m wide with lapped seams, stains
Deterministic. Tile and roll sizes GUESS (the drone shots show only the 3 m joints and a fine grid).
  python blender/tools/make_roof_tex.py"""
import os
import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'campus', 'tex')
N = 2048
rng = np.random.default_rng(12)
yy, xx = np.mgrid[0:N, 0:N] / N * 3.0                   # metres


def noise(size, power=1.0):
    """Periodic noise in 0..1; size = the largest blotch (m)."""
    f = np.fft.fft2(rng.standard_normal((N, N)))
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N)) / 3.0     # cycles per metre
    a = np.fft.ifft2(f / (1 + (k * size) ** 2) ** power).real
    r = np.argsort(np.argsort(a.ravel())).reshape(N, N) / (N * N)
    return r


def save(name, lin):
    s = np.clip(lin, 0, 1)
    s = np.where(s <= .0031308, s * 12.92, 1.055 * s ** (1 / 2.4) - .055)
    Image.fromarray((s * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name))
    print(name, 'mean linear', lin.mean(axis=(0, 1)).round(3))


# --- terracotta tiles, 100 mm
T = 0.10
ix, iy = (xx / T).astype(int), (yy / T).astype(int)
tone = rng.normal(1.0, .075, (30, 30))[iy % 30, ix % 30]
warm = rng.normal(0, .02, (30, 30))[iy % 30, ix % 30]
base = np.array([.42, .165, .115]) * tone[..., None] * (0.86 + .28 * noise(.03))[..., None]
base[..., 0] += warm
d = np.minimum(np.minimum(xx % T, T - xx % T), np.minimum(yy % T, T - yy % T))
g = np.clip(1 - d / .0035, 0, 1)[..., None]
base = base * (1 - .55 * g) + np.array([.17, .13, .11]) * .55 * g
e = np.minimum(np.minimum(xx, 3 - xx), np.minimum(yy, 3 - yy))                         # the 3 m joints
j = np.clip((.014 - e) / .004, 0, 1)[..., None]
base = base * (1 - j) + np.array([.055, .045, .042]) * j
soot = np.clip((noise(.9, 1.3) * .6 + noise(.06) * .55 - .72) / .22, 0, 1)[..., None]      # speckled dark patches
base = base * (1 - .62 * soot) + np.array([.07, .055, .05]) * .62 * soot
base *= (1 - .18 * np.clip(1 - e / .16, 0, 1) * noise(.1))[..., None]
save('roof_tile.png', base)

# --- grey felt, rolls along x
v = .20 * (.80 + .22 * noise(1.2, 1.3) + .16 * noise(.012))
f = np.stack([v * 1.0, v * .985, v * 1.0], -1)
s = yy % 1.0
f *= (1 - .38 * np.exp(-((s - .03) / .006) ** 2) - .10 * ((s > .03) & (s < .13)))[..., None]
stain = np.clip((noise(.7, 1.4) - .80) / .15, 0, 1)[..., None]
f = f * (1 - .5 * stain) + np.array([.36, .34, .33]) * .5 * stain
save('roof_felt.png', f)

# --- 餐厅 front (refs/canteen_in/front_day.webp): beige split tiles 0.48 x 0.24 m in running bond, thin dark joints, 1.92 m
yt, xt = yy * 1.92 / 3, xx * 1.92 / 3
row = (yt / .24).astype(int) % 8
xo = (xt + .24 * (row % 2)) % 1.92
col = (xo / .48).astype(int) % 4
g_ = np.random.default_rng(5)
t = g_.normal(1.0, .035, (8, 4))[row, col]
warm = g_.normal(0, .010, (8, 4))[row, col]
c = np.array([.64, .535, .43]) * (t * (.93 + .14 * noise(.012)) * (.95 + .10 * noise(.6)))[..., None]
c[..., 0] += warm
dy, dx = np.abs((yt + .12) % .24 - .12), np.abs((xo + .24) % .48 - .24)
m = np.clip((.0055 - np.minimum(dx, dy)) / .002, 0, 1)[..., None]
save('canteen_tile.png', c * (1 - m) + np.array([.115, .095, .08]) * m)

# --- its eave and canopy: small glazed tiles 0.25 x 0.10 m, pink and pale in slanting rows, 1.0 m
yt, xt = yy / 3, xx / 3
row = (yt / .10).astype(int) % 10
half = (row % 2) * .125
xo = (xt + half) % 1.0
col = (xo / .25).astype(int) % 4
pale = ((2 * col + row // 2 + row % 2) % 4 < 2)
c = np.where(pale[..., None], np.array([.52, .335, .30]), np.array([.41, .20, .175]))
c = c * (g_.normal(1.0, .05, (10, 4))[row, col] * (.92 + .16 * noise(.05)))[..., None]
dy, dx = np.abs((yt + .05) % .10 - .05), np.abs((xo + .125) % .25 - .125)
m = np.clip((.0045 - np.minimum(dx, dy)) / .002, 0, 1)[..., None]
save('canteen_eave.png', c * (1 - m) + np.array([.12, .075, .07]) * m)
