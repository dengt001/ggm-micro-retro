# -*- ascii -*-
"""Scan GB/GBC roms and print decoded header title, size code, checksum.

Usage:
  python tools/rom_check.py <dir> [ext]
"""
import os
import struct
import sys

SIZE = {0: "32K", 1: "64K", 2: "128K", 3: "256K", 4: "512K",
        5: "1M", 6: "2M", 7: "4M", 8: "8M"}

LOGO_EXPECT = bytes([
    0xCE, 0xED, 0x66, 0x66, 0xCC, 0x0D, 0x00, 0x0B,
    0x03, 0x73, 0x00, 0x83, 0x00, 0x0C, 0x00, 0x0D,
])


def check(path):
    with open(path, "rb") as f:
        b = f.read()
    if len(b) < 0x150:
        return None
    title = b[0x134:0x144].split(b"\x00")[0]
    try:
        title_s = title.decode("ascii")
    except UnicodeDecodeError:
        title_s = "?"
    cgb = b[0x143]
    code = b[0x148]
    logo_ok = b[0x104:0x114] == LOGO_EXPECT
    s = 0
    for i in range(0x134, 0x14D):
        s = (s - b[i] - 1) & 0xFF
    chk = b[0x14D]
    chk_ok = (s == chk)
    return {
        "size": len(b),
        "title": title_s.strip(),
        "cgb": cgb,
        "rom": SIZE.get(code, "?%d" % code),
        "logo": logo_ok,
        "chk": chk_ok,
    }


def main():
    d = sys.argv[1]
    ext = sys.argv[2] if len(sys.argv) > 2 else ".gb"
    rows = []
    for name in sorted(os.listdir(d)):
        if not name.lower().endswith(ext):
            continue
        p = os.path.join(d, name)
        if not os.path.isfile(p):
            continue
        r = check(p)
        if r is None:
            continue
        rows.append((name, r))
    for name, r in rows:
        flag = "OK " if (r["logo"] and r["chk"]) else "BAD"
        print("%s %-6s cgb=%02x %-8s %8d  %s" % (
            flag, r["rom"], r["cgb"], r["title"][:20], r["size"], name))
    print("total %d" % len(rows))


if __name__ == "__main__":
    main()
