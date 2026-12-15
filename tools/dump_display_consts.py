# -*- coding: utf-8 -*-
"""Detail dump around display constant hits."""
import struct
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

PATH = 'prepared/cfw/app'
FL = open(PATH, 'rb')
E = ELFFile(FL)


def sec_bytes(name):
    s = E.get_section_by_name(name)
    FL.seek(s['sh_offset'])
    return s, FL.read(s['sh_size'])


T, Tb = sec_bytes('.text')
R, Rb = sec_bytes('.rodata')
ta, ra = T['sh_addr'], R['sh_addr']

INTS = {160: 'i160', 144: 'i144', 240: 'i240', 195: 'i195', 256: 'i256', 192: 'i192', 320: 'i320'}
FLOATS = {160.0: 'f160', 144.0: 'f144', 240.0: 'f240', 195.0: 'f195', 256.0: 'f256',
          192.0: 'f192', 1.5: 'f1.5', 1.3541666: 'f1.354', 0.6666667: 'f0.667', 1.25: 'f1.25'}


def scan(blob, base, label):
    print('=== %s ===' % label)
    for i in range(0, len(blob) - 4, 4):
        v, = struct.unpack_from('<I', blob, i)
        f, = struct.unpack_from('<f', blob, i)
        tag = INTS.get(v) or FLOATS.get(f)
        if tag:
            print('  %08x  %-7s 0x%08x  (%s)' % (base + i, tag, v, v if tag.startswith('i') else round(f, 4)))


scan(Tb, ta, '.text')
scan(Rb, ra, '.rodata')

print('\n--- hexdump .rodata 0x6bd80..0x6be20 ---')
s = 0x6bd80 - ra
for i in range(s, s + 0xa0, 16):
    print('  %08x  %s' % (ra + i, ' '.join('%08x' % struct.unpack_from('<I', Rb, i))))

print('\n--- hexdump .rodata 0x6bcc0..0x6be40 as ints ---')
for a in range(0x6bcc0, 0x6be40, 4):
    v, = struct.unpack_from('<I', Rb, a - ra)
    print('  %08x = %d (0x%x)' % (a, v, v))