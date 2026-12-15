# -*- coding: ascii -*-
# Dump C++ vtables via RTTI: locate type_info objects, then vtable -1 slot -> method table.
import struct
from elftools.elf.elffile import ELFFile

APP = r"prepared\cfw\app"
fh = open(APP, "rb")
data = fh.read()
elf = ELFFile(fh)
secs = []
for s in elf.iter_sections():
    if s['sh_addr'] and s['sh_size']:
        secs.append((s.name, s['sh_addr'], s['sh_addr'] + s['sh_size'], s['sh_offset']))

def find_sec(addr):
    for n, a, b, off in secs:
        if a <= addr < b:
            return n
    return None

def rd32(addr):
    for n, a, b, off in secs:
        if a <= addr <= b - 4:
            return struct.unpack_from("<I", data, off + (addr - a))[0]
    return None

def rdstr(addr, maxlen=120):
    for n, a, b, off in secs:
        if a <= addr < b:
            p = off + (addr - a)
            out = bytearray()
            while p < len(data) and len(out) < maxlen:
                c = data[p]
                if c == 0:
                    break
                if c < 0x20 or c > 0x7e:
                    return None
                out.append(c)
                p += 1
            return out.decode("ascii") if out else None
    return None

# collect R_ARM_RELATIVE relocations: r_offset -> addend (stored in place, REL format)
relocs = {}
for sname in (".rel.dyn", ".rel.plt"):
    s = elf.get_section_by_name(sname)
    if s is None:
        continue
    raw = data[s['sh_offset']:s['sh_offset'] + s['sh_size']]
    for i in range(0, len(raw), 8):
        r_offset, r_info = struct.unpack_from("<II", raw, i)
        rtype = r_info & 0xFF
        relocs[r_offset] = (rtype, rd32(r_offset))

print("relocs: %d" % len(relocs))

# typeinfo name strings: leading decimal length, e.g. "9SMSDriver"
names = {}
for n, a, b, off in secs:
    if n != ".rodata":
        continue
    st = rdstr(a)
    # scan plausible name starts
    for addr in range(a, b):
        pass

# faster: use reloc addends that point into .rodata and read them as names
cand = {}
for off, (rtype, addend) in relocs.items():
    if addend is None:
        continue
    if rtype != 23:  # R_ARM_RELATIVE
        continue
    if find_sec(addend) != ".rodata":
        continue
    s = rdstr(addend)
    if not s:
        continue
    # validate: leading digits == len(rest)
    k = 0
    while k < len(s) and s[k].isdigit():
        k += 1
    if k == 0 or k > 3:
        continue
    if int(s[:k]) != len(s) - k:
        continue
    cand[off] = (addend, s[k:])

print("typeinfo candidates: %d" % len(cand))

# group: typeinfo object = [vptr][name]. The name pointer sits at +4 (or +8 for 64-bit; 32-bit: +4)
ti = {}
for off, (nameaddr, cls) in cand.items():
    ti_addr = off - 4
    ti[ti_addr] = cls

# vtable detection: word at V-4 == typeinfo addr
vtables = []
for off, (rtype, addend) in relocs.items():
    if rtype != 23 or addend is None:
        continue
    if addend in ti:
        V = off + 4
        vtables.append((V, ti[addend]))
vtables.sort()
print("vtables: %d" % len(vtables))

out = []
for V, cls in vtables:
    fns = []
    p = V
    while True:
        r = relocs.get(p)
        if r is None:
            break
        fns.append(r[1])
        p += 4
        if len(fns) > 80:
            break
    out.append((cls, V, fns))

with open("out_vtables.txt", "w", encoding="ascii") as w:
    for cls, V, fns in out:
        w.write("%-46s vtable=0x%06x n=%d\n" % (cls, V, len(fns)))
        for i, f in enumerate(fns):
            tip = ""
            if f and find_sec(f) == ".text":
                tip = ""
            w.write("    [%2d] 0x%06x %s\n" % (i, f, find_sec(f) or "?"))
        w.write("\n")
print("written out_vtables.txt")
for cls, V, fns in out:
    print("%-46s vtable=0x%06x n=%d" % (cls, V, len(fns)))