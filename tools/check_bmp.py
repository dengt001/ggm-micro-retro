# -*- ascii -*-
import pathlib
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "prepared" / "border-extract"
im = Image.open(SRC / "gbc.png").convert("RGBA")
px = im.load()
for y in range(205, 230):
    cols = [(x, px[x, y]) for x in range(320) if px[x, y][3] >= 40]
    if cols:
        xs = [c[0] for c in cols]
        print(y, "x", min(xs), max(xs), "n", len(cols), "sample", cols[len(cols)//2][1])
