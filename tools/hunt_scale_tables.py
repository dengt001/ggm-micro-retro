# -*- coding: utf-8 -*-
"""Hunt for nearest-neighbour scale lookup tables (dst->src index maps) in the app."""
import struct
from elftools.elf.elffile import ELFFile

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)
img = FL.read() if False else None
FL.seek(0)
RAW = FL.read()


def tgt(n, src, dst):
    return [min(src - 1, int(i * src / dst)) for i in range(n)]


CANDIDATES = [
    ('x 240->160 u8', 240, tgt(240, 160, 240), 1),
    ('y 195->144 u8', 195, tgt(195, 144, 195), 1),
    ('x 240->256 u8', 240, tgt(240, 256, 240), 1),
    ('y 195->192 u8', 195, tgt(195, 192, 195), 1),
    ('x 240->160 u16', 240, tgt(240, 160, 240), 2),
    ('y 195->144 u16', 195, tgt(195, 144, 195), 2),
    ('x 240->160 u32', 240, tgt(240, 160, 240), 4),
]

for name, n, want, w in CANDIDATES:
    pat = b''.join(int(v).to_bytes(w, 'little') for v in want)
    idx = RAW.find(pat)
    # also allow reversed / offset variants: search for first 40 entries only
    pat40 = b''.join(int(v).to_bytes(w, 'little') for v in want[:40])
    idx40 = RAW.find(pat40)
    print('%-16s full=%s  head40=%s' % (name, hex(idx) if idx >= 0 else '-', hex(idx40) if idx40 >= 0 else '-'))

# generic: find any strictly-monotone byte run of length >=180 with span 0..159
print('\n--- generic monotone runs (u8) ---')
i = 0
found = 0
while i < len(RAW) - 200 and found < 20:
    if RAW[i] == 0 and RAW[i + 1] in (0, 1) and RAW[i + 2] in (0, 1, 2):
        j = i
        last = -1
        while j < len(RAW) and RAW[j] >= last and RAW[j] <= 255:
            last = RAW[j]
            j += 1
        ln = j - i
        if ln >= 180 and RAW[j - 1] >= 100:
            print('  run @0x%x len=%d last=%d' % (i, ln, RAW[j - 1]))
            found += 1
        i = max(j, i + 1)
    else:
        i += 1