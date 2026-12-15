# -*- ascii -*-
# Find code sites where screen-size immediates co-occur (288x240, 256x192, 240x180...).
import collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
from capstone.arm import ARM_OP_IMM, ARM_OP_REG

APP = r"prepared\cfw\app"
fh = open(APP, "rb")
data = fh.read()
elf = ELFFile(fh)
t = elf.get_section_by_name('.text')
tstart, tend, toff = t['sh_addr'], t['sh_addr'] + t['sh_size'], t['sh_offset']
code = data[toff:toff + (tend - tstart)]

TARGETS = {0x120: "288", 0xf0: "240", 0x100: "256", 0xc0: "192", 0xa0: "160", 0x90: "144",
           0xb4: "180", 0x11a: "282", 0x1e0: "480", 0x200: "512", 0x1c2: "450"}

def scan(name, mode, step):
    md = Cs(CS_ARCH_ARM, mode | CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    md.skipdata = True
    insns = []
    for i in md.disasm(code, tstart):
        insns.append(i)
    # sliding window: collect immediates
    vals = []
    for i in insns:
        imms = []
        if i.id == 0:
            vals.append((i.address, ".data", "", []))
            continue
        for o in i.operands:
            if o.type == ARM_OP_IMM and o.imm in TARGETS:
                imms.append(TARGETS[o.imm])
        vals.append((i.address, i.mnemonic, i.op_str, imms))
    hits = []
    for k in range(len(vals)):
        window = vals[k:k + 14]
        seen = []
        for a, mn, ops, imms in window:
            for v in imms:
                if v not in seen:
                    seen.append(v)
        if len(seen) >= 2:
            hits.append((vals[k][0], seen, window))
    return hits

for nm, mode in (("ARM", CS_MODE_ARM), ("THUMB", CS_MODE_THUMB)):
    hs = scan(nm, mode, 4 if nm == "ARM" else 2)
    print("===== %s: %d windows =====" % (nm, len(hs)))
    # dedupe overlapping windows
    last = -0x1000
    cnt = 0
    for addr, seen, window in hs:
        if addr - last < 0x30:
            continue
        last = addr
        cnt += 1
        if cnt > 60:
            break
        print("-- 0x%06x  %s" % (addr, ",".join(seen)))
        for a, mn, ops, imms in window[:10]:
            print("     %06x %-7s %s" % (a, mn, ops))