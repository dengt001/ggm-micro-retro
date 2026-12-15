"""Decode a raw /dev/fb0 dump (32bpp, given stride) into PNG for inspection.

Usage:
  python tools/fb2png.py <raw> <width> <height> <stride_bytes> [out.png] [--bgr|--rgb]
"""
import sys

from PIL import Image


def main():
    raw, w, h, stride = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    out = sys.argv[5] if len(sys.argv) > 5 and not sys.argv[5].startswith("--") else "out.png"
    order = "bgr"
    for a in sys.argv[1:]:
        if a == "--rgb":
            order = "rgb"
        if a == "--bgr":
            order = "bgr"
    data = open(raw, "rb").read()
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        base = y * stride
        for x in range(w):
            o = base + x * 4
            b, g, r = data[o], data[o + 1], data[o + 2]
            if order == "rgb":
                r, b = b, r
            px[x, y] = (r, g, b)
    img.save(out)
    print("saved %s  %dx%d  (stride %d, colorspace %s)" % (out, w, h, stride, order))


if __name__ == "__main__":
    main()