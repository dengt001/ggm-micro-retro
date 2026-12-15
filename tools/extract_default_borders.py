# -*- ascii -*-
# Extract the two embedded default borders from steward defaultborders.h,
# decode the PNG payload, and dump a plain bitmap we can bundle without a
# PNG decoder on the device. ASCII only.
import re, struct, zlib, sys, pathlib
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
HDR = ROOT / "reference-steward" / "gambatte" / "gambatte_sdl_legacy" / "defaultborders.h"
OUT = ROOT / "prepared" / "border-extract"
OUT.mkdir(parents=True, exist_ok=True)

text = HDR.read_text(errors="replace")

def parse_array(name):
    m = re.search(r"static unsigned char %s\[(\d+)\]\s*=\s*\{(.*?)\};" % name, text, re.S)
    if not m:
        raise SystemExit("array %s not found" % name)
    n = int(m.group(1))
    vals = [int(x, 16) for x in re.findall(r"0x[0-9a-fA-F]+", m.group(2))]
    if len(vals) != n:
        print("WARN %s declared %d parsed %d" % (name, n, len(vals)))
    return bytes(vals)

def png_to_rgba(data):
    im = Image.open(__import__("io").BytesIO(data)).convert("RGBA")
    return im

for name, tag in [("border_default_dmg", "dmg"), ("border_default_gbc", "gbc")]:
    raw = parse_array(name)
    (OUT / ("%s.png" % tag)).write_bytes(raw)
    im = png_to_rgba(raw)
    w, h = im.size
    rgba = im.tobytes("raw", "RGBA")
    (OUT / ("%s.rgba" % tag)).write_bytes(rgba)
    colors = len(im.getcolors(maxcolors=1 << 20) or [])
    print("%s %dx%d rgba=%dB colors=%d" % (tag, w, h, len(rgba), colors))

print("done ->", OUT)
