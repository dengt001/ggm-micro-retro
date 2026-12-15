# -*- coding: utf-8 -*-
"""Locate code referencing the GOT slots that point at key strings."""
import struct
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
STR = {'/dev/fb0': 0x6b768, '/dev/disp': 0x6b75c, '/dev/fb0?': 0x6b620, 'TMR SEGA': 0x6b090}

slots = {}
for rsec in E.iter_sections():
    if rsec.header.sh_type not in ('SHT_REL', 'SHT_RELA'):
        continue
    symtab = E.get_section(rsec.header.sh_link)
    for r in rsec.iter_relocations():
        addend = r['r_addend'] if r.is_RELA() else None
        if addend is None:
            # REL: addend stored at the target location
            off = r['r_offset']
            for s in E.iter_sections():
                if s['sh_addr'] <= off < s['sh_addr'] + s['sh_size'] and s['sh_type'] == 'SHT_PROGBITS':
                    FL.seek(s['sh_offset'] + (off - s['sh_addr']))
                    addend = int.from_bytes(FL.read(4), 'little')
                    break
        if addend is None:
            continue
        for name, a in STR.items():
            if addend == a:
                slots.setdefault(name, []).append(r['r_offset'])

for k, v in slots.items():
    print('%-14s slots: %s' % (k, [hex(x) for x in v]))

# find pc-relative refs landing on those slots
want = set()
for v in slots.values():
    for x in v:
        want.add(x)

print('\ncode refs:')
hits = 0
for i in range(0, len(Tb) - 4, 4):
    w, = struct.unpack_from('<I', Tb, i)
    a = ta + i
    # ARM: ldr rX, [pc, #imm] -> pool at a+8+imm ; pool holds word w
    if w in want:
        print('  pool@%08x -> slot %08x' % (a, w))
        hits += 1
    # ARM add rX, pc, #imm style (rotated imm) handled by decoding below
print('pool hits:', hits)