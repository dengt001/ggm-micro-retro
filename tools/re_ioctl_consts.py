"""Scan the stock app for ioctl-style constants (Allwinner disp / fb)."""
import struct
import sys

from elftools.elf.elffile import ELFFile

PATH = sys.argv[1] if len(sys.argv) > 1 else r"prepared\cfw\app"

with open(PATH, "rb") as fh:
    elf = ELFFile(fh)
    t = elf.get_section_by_name(".text")
    fh.seek(t["sh_offset"])
    code = fh.read(t["sh_size"])
    base = t["sh_addr"]

cands = {}
for off in range(0, len(code) - 4, 4):
    (w,) = struct.unpack_from("<I", code, off)
    # _IOC style: dir<<30 | size<<16 | type<<8 | nr ; type 'D' or 'F'
    ioctype = (w >> 8) & 0xFF
    size = (w >> 16) & 0x3FFF
    direction = (w >> 30) & 0x3
    if ioctype in (0x44, 0x46) and 0 < size < 0x200 and direction in (1, 2, 3):
        cands.setdefault(w, []).append(base + off)
    elif 0x4600 <= w <= 0x4630:          # fb ioctls
        cands.setdefault(w, []).append(base + off)

for w in sorted(cands):
    locs = cands[w]
    print("%#010x  x%-3d  first @ %s" % (w, len(locs), ", ".join(hex(a) for a in locs[:6])))
print("total distinct:", len(cands))