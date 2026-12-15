# -*- coding: utf-8 -*-
"""Recover PIC references to rodata strings via GOT-offset histogram."""
import struct
import collections
from elftools.elf.elffile import ELFFile

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)


def sec(n):
    s = E.get_section_by_name(n)
    FL.seek(s['sh_offset'])
    return s, FL.read(s['sh_size'])


T, Tb = sec('.text')
ta = T['sh_addr']
STR = {'/dev/fb0': 0x6b768, '/dev/disp': 0x6b75c, 'screen_update': 0x6b620,
       'TMR SEGA': 0x6b090, 'machine_sms': 0x6b20c, 'src_size_incorrect': 0x6d060}

words = []
for i in range(0, len(Tb) - 4, 4):
    w, = struct.unpack_from('<I', Tb, i)
    if 0x100 < w < 0x100000:
        words.append((ta + i, w))

hist = collections.Counter()
for name, s in STR.items():
    for a, w in words:
        d = s - w
        if 0 < d < 0x200000:
            hist[d] += 1

print('top base candidates:')
for d, c in hist.most_common(10):
    print('  0x%06x  hits=%d' % (d, c))

best = hist.most_common(1)[0][0]
print('\nassuming got/rodata base = 0x%x' % best)
for name, s in STR.items():
    hits = [(a, w) for a, w in words if s - w == best]
    print('  %-20s refs=%d %s' % (name, len(hits), [(hex(a), hex(w)) for a, w in hits[:6]]))