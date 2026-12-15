# -*- coding: utf-8 -*-
"""Locate the LCD area in a palm-held photo and print an ASCII map for orientation."""
import sys
import numpy as np
from PIL import Image, ImageFilter

p = sys.argv[1]
im = Image.open(p).convert('RGB')
a = np.asarray(im).astype(np.float32)
h, w, _ = a.shape
print('image', w, 'x', h)

mx = a.max(axis=2)
mn = a.min(axis=2)
sat = (mx - mn)
bright = mx > 90

# LCD content: bright and (saturated or very bright); bezel is dark
mask = bright & ((sat > 55) | (mx > 150))
cols = mask.sum(axis=0)
rows = mask.sum(axis=1)
thr_c = h * 0.12
thr_r = w * 0.12
xs = np.where(cols > thr_c)[0]
ys = np.where(rows > thr_r)[0]
print('col span', xs.min(), xs.max(), 'row span', ys.min(), ys.max())

x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
print('bbox  x %d..%d (%d)  y %d..%d (%d)  aspect %.3f' % (x0, x1, x1 - x0, y0, y1, y1 - y0,
                                                           (x1 - x0) / (y1 - y0)))

# ASCII map of the bbox
crop = mask[y0:y1, x0:x1]
gh, gw = 44, 96
img = Image.fromarray((crop * 255).astype(np.uint8)).resize((gw, gh), Image.BILINEAR)
arr = np.asarray(img)
chars = ' .:-=+*#%@'
print('\nASCII map (masked content):')
for r in range(gh):
    line = ''.join(chars[min(9, arr[r, c] // 26)] for c in range(gw))
    print('  ' + line)

# row profile of brightness inside bbox to find text bands
gray = (0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2])
sub = gray[y0:y1, x0:x1]
prof = (sub > 170).sum(axis=1)
print('\nrow profile (bright pixel count per row, every 4th row):')
for i in range(0, len(prof), 4):
    print('  y=%4d %s' % (y0 + i, '#' * int(prof[i] / 12)))