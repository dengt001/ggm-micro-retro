# -*- ascii -*-
# Build compact border bitmaps for the 240x180 visible glass.
# Source: prepared/border-extract/{dmg,gbc}.png (320x240 RGBA, steward default).
#
# Old bug: the whole 320x240 source was LANCZOS-scaled into 240x180, which
# shifted the source window and bottom logo so the carved glass window covered
# the top half of the logo; the frequency palette also merged the dark body
# and the purple bezel into a near-blue purple.
#
# New approach (window-aligned, letterboxed):
#   1. detect the white source window bbox.
#   2. map that window onto the 160x144 glass window by a uniform scale that
#      fits the whole source frame inside the 240x180 glass; center it; any
#      leftover glass margin is black. The frame scales as a whole, so the
#      logo stays below the window and is not clipped by it.
#   3. the glass window (160x144, centered) is forced transparent.
#   4. palette: pick representative colors by hue buckets, keeping the dark
#      body, purple bezel, green, blue, red and white distinct. Index 0 is
#      transparent.
# Usage: python make_border_asset.py [out_header_dir]
#   default: write only bin + palette.json into prepared/border-extract.
# ASCII only.
import os, sys, json, pathlib, colorsys
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "prepared" / "border-extract"
OUT = SRC

GLASS_W, GLASS_H = 240, 180
GAME_W, GAME_H = 160, 144
GX = (GLASS_W - GAME_W) // 2
GY = (GLASS_H - GAME_H) // 2


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def window_bbox(im):
    px = im.load()
    w, h = im.size
    xs, ys = [], []
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a >= 40 and r >= 235 and g >= 235 and b >= 235:
                xs.append(x)
                ys.append(y)
    if not xs:
        return 78, 47, 240, 193
    return min(xs), min(ys), max(xs), max(ys)


def build_frame(im):
    """Return a 240x180 RGBA frame: source window aligned to glass window,
    whole source fit by uniform scale, centered, black margin."""
    sx0, sy0, sx1, sy1 = window_bbox(im)
    sw, sh = sx1 - sx0 + 1, sy1 - sy0 + 1
    # scale source window -> glass window, but also keep the whole source in
    # the glass; the limiting factor is the frame, not the window.
    # uniform scale that fits full source (320x240) into the glass:
    scale = min(GLASS_W / im.size[0], GLASS_H / im.size[1])
    # source center -> glass center mapping
    scx, scy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
    gcx, gcy = GX + GAME_W / 2, GY + GAME_H / 2
    # source pixels per glass pixel
    canvas = Image.new("RGBA", (GLASS_W, GLASS_H), (0, 0, 0, 255))
    # offset: source point maps to glass = gcx + (sx - scx)*scale
    for gy in range(GLASS_H):
        for gx in range(GLASS_W):
            sx = scx + (gx - gcx) / scale
            sy = scy + (gy - gcy) / scale
            xi, yi = int(round(sx)), int(round(sy))
            if 0 <= xi < im.size[0] and 0 <= yi < im.size[1]:
                canvas.putpixel((gx, gy), im.getpixel((xi, yi)))
    return canvas


def palette_for(frame):
    """Bucket opaque non-window pixels by hue; pick most representative color
    per bucket plus darks and white. Up to 15 entries (index 0 transparent)."""
    px = frame.load()
    buckets = {}
    for y in range(GLASS_H):
        for x in range(GLASS_W):
            if GX <= x < GX + GAME_W and GY <= y < GY + GAME_H:
                continue
            r, g, b, a = px[x, y]
            if a < 40:
                continue
            if r > 235 and g > 235 and b > 235:
                key = "white"
            else:
                h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                if v < 0.28:
                    key = "dark"
                elif s < 0.18:
                    key = "gray"
                else:
                    key = "h%02d" % int(h * 12)
            buckets.setdefault(key, []).append((r, g, b))
    pal = [(0, 0, 0)]
    # dark body first, then gray, white, then hue buckets by frequency
    order = []
    if "dark" in buckets:
        order.append("dark")
    if "gray" in buckets:
        order.append("gray")
    if "white" in buckets:
        order.append("white")
    for k, v in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        if k not in order:
            order.append(k)
    for k in order:
        if len(pal) >= 16:
            break
        cols = buckets[k]
        # average the most saturated/representative cluster: median
        cols.sort()
        r = cols[len(cols) // 2][0]
        g = cols[len(cols) // 2][1]
        b = cols[len(cols) // 2][2]
        pal.append((r, g, b))
    while len(pal) < 16:
        pal.append((0, 0, 0))
    return pal[:16]


def nearest(pal565, c):
    return min(range(len(pal565)), key=lambda i:
               abs(((c[0] >> 3) - ((pal565[i] >> 11) & 0x1F))) * 7 +
               abs(((c[1] >> 2) - ((pal565[i] >> 5) & 0x3F))) * 5 +
               abs((c[2] >> 3) - (pal565[i] & 0x1F)))


bin_blobs, pals = {}, {}
for tag in ("dmg", "gbc"):
    src = Image.open(SRC / ("%s.png" % tag)).convert("RGBA")
    frame = build_frame(src)
    pal = palette_for(frame)
    pal565 = [rgb565(*c) for c in pal]
    px = frame.load()
    data = bytearray(GLASS_W * GLASS_H)
    for y in range(GLASS_H):
        for x in range(GLASS_W):
            i = y * GLASS_W + x
            if GX <= x < GX + GAME_W and GY <= y < GY + GAME_H:
                continue
            r, g, b, a = px[x, y]
            if a < 40:
                continue
            data[i] = nearest(pal565, (r, g, b))
    bin_blobs[tag] = bytes(data)
    pals[tag] = pal
    frame.save(OUT / ("%s.align-preview.png" % tag))
    (OUT / ("%s.bmp.bin" % tag)).write_bytes(bytes(data))
    print("%s bmp.bin %dB palette=%s" % (tag, len(data), pal))

(OUT / "palette.json").write_text(json.dumps(pals))

if len(sys.argv) > 1:
    hdr = pathlib.Path(sys.argv[1]) / "border_data.h"
    packed = {}
    for tag, data in bin_blobs.items():
        n = (len(data) + 1) // 2
        pb = bytearray(n)
        for i in range(len(data)):
            if i & 1:
                pb[i >> 1] |= (data[i] & 0x0F) << 4
            else:
                pb[i >> 1] |= data[i] & 0x0F
        packed[tag] = bytes(pb)
    lines = ["/* AUTO-GENERATED by tools/make_border_asset.py. Do not edit by hand.",
             " * 240x180 glass, 16-color RGB565 palette per border, index 0 = transparent.",
             " * Indices packed 2 per byte (even pixel low nibble), GAME window centered. */",
             "#ifndef BORDER_DATA_H", "#define BORDER_DATA_H", "",
             "#define BORDER_W %d" % GLASS_W, "#define BORDER_H %d" % GLASS_H,
             "#define BORDER_GX %d" % GX, "#define BORDER_GY %d" % GY,
             "#define BORDER_GW %d" % GAME_W, "#define BORDER_GH %d" % GAME_H, ""]
    for tag in ("dmg", "gbc"):
        pal565 = [rgb565(*c) for c in pals[tag]]
        lines.append("static const unsigned short border_%s_pal[16] = {" % tag)
        for c5 in pal565:
            lines.append("    0x%04X," % c5)
        lines.append("};")
        data = packed[tag]
        lines.append("static const unsigned char border_%s[%d] = {" % (tag, len(data)))
        for off in range(0, len(data), 16):
            chunk = data[off:off+16]
            lines.append("    " + ",".join("0x%02X" % b for b in chunk) + ",")
        lines.append("};")
    lines += ["#endif", ""]
    hdr.write_text("\n".join(lines), encoding="ascii")
    print("header ->", hdr, "packed per border", len(packed["dmg"]), "B")

print("done")
