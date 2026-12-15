# -*- ascii -*-
"""Stage selected GB/GBC roms: validate header, copy ascii slug, gzip.

Manifest lines: <group>\t<slug>\t<source filename>\t<display name>
Groups: gb, gbc.  Reads source from local collection dirs given below.
Writes prepared/rom_stage/<group>/<slug>.<ext>.gz and prints report.
"""
import gzip
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GB_DIR = os.path.join(ROOT, "GB-游戏大全（766个）")
GBC_DIR = os.path.join(ROOT, "GBC-精选合集（194个）")
STAGE = os.path.join(ROOT, "prepared", "rom_stage")

SIZE = {0: "32K", 1: "64K", 2: "128K", 3: "256K", 4: "512K",
        5: "1M", 6: "2M", 7: "4M", 8: "8M"}

LOGO = bytes([0xCE, 0xED, 0x66, 0x66, 0xCC, 0x0D, 0x00, 0x0B,
              0x03, 0x73, 0x00, 0x83, 0x00, 0x0C, 0x00, 0x0D])


def check(b):
    if len(b) < 0x150:
        return None
    title = b[0x134:0x144].split(b"\x00")[0]
    try:
        t = title.decode("ascii").strip()
    except UnicodeDecodeError:
        t = "?"
    logo = b[0x104:0x114] == LOGO
    s = 0
    for i in range(0x134, 0x14D):
        s = (s - b[i] - 1) & 0xFF
    chk = (s == b[0x14D])
    return {"title": t, "cgb": b[0x143], "logo": logo, "chk": chk,
            "rom": SIZE.get(b[0x148], "?%d" % b[0x148])}


def main():
    manifest = sys.argv[1]
    os.makedirs(STAGE, exist_ok=True)
    total_gz = 0
    with open(manifest, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            group, slug, src, disp = line.split("\t")
            src_dir = GB_DIR if group == "gb" else GBC_DIR
            src_path = os.path.join(src_dir, src)
            ext = ".gb" if group == "gb" else ".gbc"
            if not os.path.isfile(src_path):
                print("MISSING\t%s\t%s" % (group, src))
                continue
            raw = open(src_path, "rb").read()
            h = check(raw)
            if h is None:
                print("BADLEN\t%s\t%s\t%d" % (group, slug, len(raw)))
                continue
            ok = h["logo"] and h["chk"]
            out_dir = os.path.join(STAGE, group)
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, slug + ext + ".gz")
            gz = gzip.compress(raw, compresslevel=9, mtime=0)
            with open(out_path, "wb") as fp:
                fp.write(gz)
            total_gz += len(gz)
            print("%s\tlogo=%s\tchk=%s\t%s\t%s\traw=%d\tgz=%d\t%s\tcgb=%02x\t%s\t%s" % (
                "OK" if ok else "BAD", h["logo"], h["chk"], group, slug,
                len(raw), len(gz), h["rom"], h["cgb"], h["title"][:18], disp))
    print("TOTAL_GZ_BYTES=%d" % total_gz)


if __name__ == "__main__":
    main()
