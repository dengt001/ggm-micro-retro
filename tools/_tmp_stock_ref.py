import struct, sys, re
from elftools.elf.elffile import ELFFile

path = sys.argv[1]
f = open(path, "rb"); e = ELFFile(f); d = open(path, "rb").read()

# sections: map file offset -> vaddr
secs = [(s.name, s['sh_addr'], s['sh_offset'], s['sh_size'])
        for s in e.iter_sections() if s['sh_size']]
def off2va(o):
    for n, a, off, sz in secs:
        if off <= o < off + sz:
            return a + (o - off), n
    return None, None

# find string file offsets for sysfs keywords
keywords = [b"/sys/class/gpio/export", b"/sys/class/gpio/gpio%d/%s",
            b"pwmchip0/export", b"duty_cycle", b"tp_adc/value", b"screen_update"]
str_va = {}
for kw in keywords:
    i = d.find(kw)
    if i >= 0:
        va, n = off2va(i)
        str_va[kw.decode()] = (hex(i), hex(va) if va else "?", n)
print("=== string locations ===")
for k, v in str_va.items():
    print(k, v)

# scan .text literal pools: little-endian word matching any string vaddr
text = [s for s in e.iter_sections() if s.name == ".text"][0]
t0, t1 = text['sh_offset'], text['sh_offset'] + text['sh_size']
targets = {int(v[1], 16): k for k, v in str_va.items() if v[1].startswith("0x")}
print("=== literal pool refs (file off -> vaddr -> string) ===")
for off in range(t0, t1, 4):
    w = struct.unpack_from("<I", d, off)[0]
    if w in targets:
        va, n = off2va(off)
        print(hex(off), "va", hex(va), "->", targets[w])
