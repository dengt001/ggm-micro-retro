# -*- ascii -*-
import pathlib
from PIL import Image
ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "prepared" / "border-extract"
for tag in ("dmg", "gbc"):
    im = Image.open(SRC / ("%s.png" % tag)).convert("RGBA")
    px = im.load()
    w, h = im.size
    opaque = 0; transp = 0; other = 0
    sample = {}
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0: transp += 1
            elif a == 255:
                opaque += 1
                sample[(r,g,b)] = sample.get((r,g,b),0)+1
            else: other += 1
    print(tag, "opaque", opaque, "transparent", transp, "otherA", other)
    print("  top colors:", sorted(sample.items(), key=lambda kv:-kv[1])[:6])
    # corners and center
    for (x,y) in [(0,0),(10,10),(160,120),(40,30),(240,120),(80,47),(239,193)]:
        print("  ", (x,y), px[x,y])
