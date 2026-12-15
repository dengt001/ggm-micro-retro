# -*- ascii -*-
# Reconstruct a preview PNG from the packed border bitmap + palette, so the
# crop/quantize result can be checked on Windows before porting to the VM.
import pathlib
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "prepared" / "border-extract"
W, H = 240, 180

import json
pals = json.loads((SRC / "palette.json").read_text())

for tag in ("dmg", "gbc"):
    idx = (SRC / ("%s.bmp.bin" % tag)).read_bytes()
    pal = [tuple(c) for c in pals[tag]]
    out = Image.new("RGB", (W, H), (18, 18, 26))
    op = out.load()
    for y in range(H):
        for x in range(W):
            i = y * W + x
            if idx[i] == 0:
                continue
            op[x, y] = pal[idx[i]]
    out.save(SRC / ("%s.preview.png" % tag))
    print(tag, "preview saved")
