from PIL import Image
import sys, os

root = r"C:\Users\dengt\Documents\ChatGPT\gamegaer micro 刷机\prepared\border-extract"
for name in ("dmg", "gbc"):
    p = os.path.join(root, name + ".png")
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    px = im.load()
    # alpha = 0 window, alpha>0 border. Find window bbox (transparent pixels)
    xs, ys = [], []
    colors = {}
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                xs.append(x); ys.append(y)
            else:
                colors[(r, g, b)] = colors.get((r, g, b), 0) + 1
    if xs:
        print(name, "size", im.size, "colors", len(colors),
              "window x", min(xs), max(xs), "y", min(ys), max(ys),
              "w", max(xs)-min(xs)+1, "h", max(ys)-min(ys)+1)
    else:
        print(name, "no transparent window")
